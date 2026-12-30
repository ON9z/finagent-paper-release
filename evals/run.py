# -*- coding: utf-8 -*-
"""L0 评估集运行器 —— **判据在前，模型在后**。

存在理由（`docs/decision-llm-distillation-20260919.md` §二 L0）：
  在那份立案文档之前，项目里**没有任何一个 LLM 输出质量的评估集**（`evals/` 不存在）。
  于是「换个模型会不会更好」「蒸馏出来的小模型够不够格当辅助」**都无法回答** ——
  只能凭感觉说"它更聪明了"。而 alpha 类目标有回测当裁判，**机械任务没有天然裁判**，
  所以判据必须**先写死**。

设计要点：
  · **判据确定性**（文档 `:102` 要求 ≥50%）：字段精确匹配 / 标签相等 / schema 校验 /
    工具名 + 参数匹配。**不引入 LLM 当裁判**（那会把"没有判据"换成"有判据但判据也不确定"）。
  · **判据先于模型接入**。顺序反过来 = 永远在事后找理由。
  · **喂靶**（准则 10）：`--replay` 用录制的回答离线打分 ⇒ **已知坏答案可以当场证明会红**，
    不必花钱调 API。

用法::

    python evals/run.py --replay evals/replays/known_good.jsonl   # 应全绿
    python evals/run.py --replay evals/replays/known_bad.jsonl    # 应报 FAIL（喂靶）
    python evals/run.py --live                            # 真调模型（**花钱**；已接线）

退出码: 0 = 全过；1 = 有 FAIL；2 = 运行器自身出错（**不是"通过"** —— 准则 10）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
TASKS = HERE / "tasks.jsonl"


# ────────────────────────────────────────────────────────────── 判据（确定性）
def _norm(s) -> str:
    """字符串归一：去空白、去全角空格、统一大小写、**剥掉单位/百分号后缀**、
    **数值按数比而不是按字面比**。

    ⚠ 2026-09-21 加「剥 %」：首跑实测 `turnover_pct` 期望 `2.31`、模型答 `2.31%`。
    **那不是错，是我没在契约里说清"只填数字"**（已在 prompt 补上），且判据本身也该容忍。
    ⚠ 只剥**纯符号后缀**（% ％ 个百分点），**不剥数字/字母** —— 免得把 `12` 和 `12x` 判成同一个。

    ⚠⚠ 2026-09-21 再加「**数值归一**」：二跑实测 `change_pct` 期望 `'10.00'`、模型答 `10.0`
    ⇒ **字面比就判错，而它俩在数值上是同一个数**。判据不该因为"小数位写法"或"字符串 vs 数字"
    而判错 —— 那测的是格式巧合，不是能力。
    **⇒ 只对「两边都能解析成数」的情形做数值归一**；任一边不是数 ⇒ 退回字面比
      （⇒ `12` 与 `12x` 仍不等，`abc` 与 `abc` 仍相等）。
    """
    t = str(s).strip().strip("　").strip().replace(" ", "").lower()
    for suf in ("%", "％", "个百分点"):
        if t.endswith(suf) and len(t) > len(suf):
            t = t[: -len(suf)]
    # ⚠⚠ 2026-09-21 三跑暴露的第 7 个缺陷：`index_code` 期望 `000300`、模型答 `000300.SH`
    #   —— **它答得比我更精确**（带市场后缀才无歧义），却被判错。
    #   ⇒ 同一类：**记号变体 ≠ 做错**。剥掉 6 位代码后的市场后缀（`.sh/.sz/.bj/.hk`）。
    m = re.match(r"^(\d{6})\.(sh|sz|bj|hk)$", t)
    if m:
        t = m.group(1)
    # ⚠ 2026-09-21 四跑又一种记号变体：`sector` 期望 `半导体`、模型答 `半导体板块`
    #   —— 同一个东西加了量词后缀。与 `%` / `.SH` 同类：**记号变体 ≠ 做错**。
    #   ⚠ 只剥**末尾**的「板块/行业/指数」这类纯量词后缀，且**剥完不能为空**。
    for suf in ("板块", "行业"):
        if t.endswith(suf) and len(t) > len(suf):
            t = t[: -len(suf)]
    try:
        return f"#num#{float(t):.6f}"      # 数值归一到固定小数位，避免 10.0 / 10.00 差异
    except (TypeError, ValueError):
        return t                            # 不是数 ⇒ 保持字面


def _exec_check(crit: dict, args: dict) -> tuple[bool, str]:
    """可执行性（**可选**判据）：模型**实得**的那个取值，在建尺时是否真能取到数据。

    ⚠ 2026-10-23 加（用户 2026-10-22 夜明确授权「改尺：给 args_any 加可执行性判据」）。
      动机（实测）：`hard_ruler_v3` 的 `args_any` 同时接受
      「口语名 `白酒`（工具返回 **0 行**）」与「申万一级 `食品饮料`（返回 30 行）」——
      ⇒ 尺子奖励「照抄题面」，而真正做对语义归一的那一侧**不多拿一分**。
    ⚠ **只有题面自己声明了 `exec_check` 才生效** ⇒ v3 的 240 题行为**逐字不变**（零回归）；
      口径随**冻结的题面文件**走，⛔ 不随运行时的开关走（避免事后挑口径）。
    ⚠ 白名单是**建尺时离线算好冻结进题面**的（`_build_ruler_v4_exec_20261023.py`），
      ⛔ 不在打分时现调工具：库一断就会把所有人的分打成 0，且会把**题**的缺陷伪装成**模型**的失败。
    """
    ex = crit.get("exec_check")
    if not ex:
        return True, ""
    arg = ex.get("arg")
    val = args.get(arg)
    if not isinstance(val, str) or not val:
        return False, f"可执行性：没给出参数 {arg!r}（实得 {args}）"
    if _norm(val) not in {_norm(x) for x in (ex.get("allowed") or [])}:
        return False, f"参数 {arg}={val!r} 不可执行（不在建尺白名单内 ⇒ 真工具对该取值返回 0 行）"
    return True, ""


def _score_tool_call(resp: dict, crit: dict) -> tuple[bool, str]:
    """模型是否调了**对的工具**、且**必填参数对**。

    ⚠ 2026-09-21 加「**接受多个合法工具**」：首跑实测 `search_news` 与 `get_recent_news`
      对「今天有什么新闻」**都是对的**，而我原来只认一个 ⇒ **判据不唯一 = 我的题错**。
      ⇒ criteria 可用 `tools: [a, b]` 声明等价集合（`tool` 仍支持，向后兼容）。
    """
    tool = resp.get("tool")
    # ⚠⚠ 2026-10-08 **纯追加**（⛔ 不改动任何既有判据）：**「不调用」边界**。
    #   动机：冻结工具契约集要能测「该不该调工具」。旧判据只认「调了哪个」——
    #   `accepted = crit.get("tools") or [crit["tool"]]` 会在**没有这两个键**时 KeyError，
    #   ⇒ 「本来就不需要工具」这类题**结构性无法表达**（不是答错，是判不了）。
    #   ⚠ 判据方向（不许松）：`no_tool` 为真 ⇒ **只有** `tool` 缺失/为 None 才算对；
    #     一旦给出了工具名 ⇒ **红**（哪怕那个工具名在别处是"对的"）。
    #   ⚠ 这条分支必须在取 `crit["tool"]` **之前**，否则这类题 KeyError（= 运行器自身故障）。
    if crit.get("no_tool"):
        if tool is None:
            return True, "未调用工具（符合 no_tool 期望）"
        return False, f"期望不调用工具，实得 tool={tool!r}"
    accepted = crit.get("tools") or [crit["tool"]]
    if not isinstance(tool, str):
        return False, f"response 里没有字符串 tool（实为 {type(tool).__name__}）"
    if _norm(tool) not in {_norm(x) for x in accepted}:
        return False, f"工具错: 期望 {accepted!r} 之一 实得 {tool!r}"
    args = resp.get("args") or {}
    if not isinstance(args, dict):
        return False, f"args 不是对象（实为 {type(args).__name__}）"
    # ⚠ 2026-09-21 加 `args_any`：**允许多组合法参数组**（任一命中即算对）。
    #   动机（第 8 个缺陷）：`tc-07` 期望 `industry='白酒'`，而 `stocks.industry_sw_l1` 的实际取值
    #   是**申万一级**（实测无「白酒」）⇒ **正确解是把「白酒」映射到 `食品饮料`**，
    #   模型答 `食品饮料` **比我更对**，却被判错。
    combos = crit.get("args_any") or []
    if combos:
        for combo in combos:
            if all(k in args and _norm(args[k]) == _norm(v) for k, v in combo.items()):
                ok_e, why_e = _exec_check(crit, args)
                if not ok_e:
                    return False, why_e
                return True, f"工具与参数都对（命中 args_any 之一: {combo}）"
        # ⚠ **默认拒绝**：写了 `args_any` 却一个都没命中 ⇒ **就是错**。
        #   若在此"落到下面的空 args 检查" ⇒ 那条断言恒真（`known_bad` 的注入错误会漏掉）。
        return False, f"参数不匹配 args_any 任何一个: {combos}（实得 {args}）"
    for k, v in (crit.get("args") or {}).items():
        if k not in args:
            return False, f"缺必填参数 {k!r}"
        if _norm(args[k]) != _norm(v):
            return False, f"参数 {k!r} 值错: 期望 {v!r} 实得 {args[k]!r}"
    for k in crit.get("forbid_args") or []:
        if k in args:
            return False, f"出现了禁止参数 {k!r}"
    ok_e, why_e = _exec_check(crit, args)
    if not ok_e:
        return False, why_e
    return True, "工具与参数都对"


def _score_extract(resp: dict, crit: dict) -> tuple[bool, str]:
    """抽取：每个期望字段**精确匹配**（归一后）。"""
    fields = crit["fields"]
    got = resp.get("fields")
    if not isinstance(got, dict):
        return False, "response 里没有 fields 对象"
    for k, v in fields.items():
        if k not in got:
            return False, f"缺字段 {k!r}"
        if _norm(got[k]) != _norm(v):
            return False, f"字段 {k!r}: 期望 {v!r} 实得 {got[k]!r}"
    # ⚠ 默认**拒绝多余字段**（default-deny）。理由：判据的**危险方向是放松** ——
    #   若默认放过多余字段，那么"模型开始瞎编字段"这件事**永远不会红**，
    #   而它恰恰是抽取类任务最常见的退化形态（见 work-style-one-sided-assertion-blind-to-loosening）。
    #   ⇒ 想允许额外字段的任务，必须**显式**写 `"allow_extra": true`。
    if not crit.get("allow_extra", False):
        extra = sorted(set(got) - set(fields))
        if extra:
            return False, f"多了不该有的字段: {extra}（要允许需在 criteria 里显式 allow_extra）"
    return True, "字段全对"


def _score_classify(resp: dict, crit: dict) -> tuple[bool, str]:
    """分类：标签**相等**，且必须来自给定标签集。"""
    label = resp.get("label")
    allowed = crit["labels"]
    if label not in allowed:
        return False, f"标签不在允许集内: {label!r}（允许 {allowed}）"
    if _norm(label) != _norm(crit["expect"]):
        return False, f"标签错: 期望 {crit['expect']!r} 实得 {label!r}"
    return True, "标签对"


def _score_format(resp: dict, crit: dict) -> tuple[bool, str]:
    """格式：JSON 必须具备必填键且类型正确（不校验语义）。"""
    schema = crit["schema"]
    if not isinstance(resp, dict):
        return False, "顶层的输出不是 JSON 对象"
    for k, t in schema.items():
        if k not in resp:
            return False, f"缺必填键 {k!r}"
        pyok = {"string": str, "number": (int, float), "array": list,
                "object": dict, "boolean": bool}.get(t)
        if pyok is None:
            return False, f"schema 里未知类型 {t!r}（运行器自身问题）"
        if t == "number" and isinstance(resp[k], bool):
            return False, f"键 {k!r} 应为 number，实得 bool"
        if not isinstance(resp[k], pyok):
            return False, f"键 {k!r} 类型错: 期望 {t} 实得 {type(resp[k]).__name__}"
    return True, "结构合规"


SCORERS = {"tool_call": _score_tool_call, "extract": _score_extract,
           "classify": _score_classify, "format": _score_format}


# ────────────────────────────────────────────────────────────── L1：真调模型
SYSTEM = (
    "你是 FinAgent 的机械任务执行器。**只输出一个 JSON 对象**："
    "不要解释、不要客套、不要 markdown 代码围栏、不要在 JSON 前后加任何字。"
)

# ⚠ 每个类型都必须**把输出契约写进 prompt**。否则测的是「它能不能猜中我们的格式」，
#   而不是「它会不会做这件事」—— 那样比出来的数没有意义。
CONTRACTS = {
    "tool_call": '{"tool": "<工具名>", "args": {<参数名>: <值>}}',
    "extract":   '{"fields": {<字段名>: <值>}}',
    "classify":  '{"label": "<标签>"}',
    "format":    '{"<键>": <值>, ...}',
    # ⭐ 2026-12-11 追加：自由文本（金融分析/判断）——⛔ 不影响上面四种的既有字节输出
    "freeform":  '直接输出分析正文（可用标题、要点、表格），不要输出 JSON。',
}

# ⚠⚠ 2026-09-21 修（**首跑暴露的判据缺陷**）：原来这里只给**工具名清单**，却按**参数名**判对错。
#   实测：两家模型都选对了工具，但把参数写成别的名字 ⇒ 双双报「缺必填参数 'symbol'」。
#   **⇒ 我让它们猜一个我从未展示过的契约，然后按猜不中扣分。** 那不是能力差异，是我的题错。
#   ⇒ 改成**把真实 schema（含参数名）喂进 prompt**；工具与参数都取自 registry，不手写。
_TOOLS_HINT_CACHE: str | None = None


def tools_hint() -> str:
    """真实工具 schema（名 + 参数名 + 必填），取自 registry，**不手写**。"""
    global _TOOLS_HINT_CACHE
    if _TOOLS_HINT_CACHE is not None:
        return _TOOLS_HINT_CACHE
    try:
        sys.path.insert(0, str(HERE.parent))
        from src.agent.tools.registry import get_tool_registry
        arr = get_tool_registry().schemas()
        lines = []
        for s in arr:
            fn = (s or {}).get("function") or {}
            name = fn.get("name")
            if not name:
                continue
            params = fn.get("parameters") or {}
            req = set(params.get("required") or [])
            props = params.get("properties") or {}
            args = ", ".join(
                f"{k}{'*' if k in req else ''}" for k in props)
            lines.append(f"  - {name}({args})   # {fn.get('description','')[:60]}")
        _TOOLS_HINT_CACHE = ("可用工具（`*` = 必填参数；**参数名必须与这里一致**）：\n"
                             + "\n".join(sorted(lines)))
    except Exception as e:                      # 取不到就明说，不静默给个假清单
        _TOOLS_HINT_CACHE = f"（取工具 schema 失败：{e}）"
    return _TOOLS_HINT_CACHE


def build_prompt(task: dict) -> str:
    """**同一份 prompt 喂两个模型** —— 否则差异不来自模型。"""
    crit = task["criteria"]
    parts = [task["input"], "", f"输出契约（必须严格遵守）：{CONTRACTS[task['type']]}"]
    if task["type"] == "classify":
        parts.append(f"label 只能取以下之一：{' / '.join(crit['labels'])}")
    if task["type"] == "tool_call":
        parts.append(tools_hint())
        # ⚠⚠ 2026-10-08 **纯追加**：把「可以不调用工具」这条契约**显式写进 prompt**。
        #   动机：`no_tool` 类题若不说明这个出口，测的就是「模型能不能猜中我们还允许它不调工具」，
        #   而不是「它判不判得出该不该调」——**那是我的题错**（与 `direction` 映射契约同一个坑）。
        #   ⚠ 它**只对带 `no_tool_contract` 的任务生效**：原 `evals/tasks.jsonl` 的 32 题
        #   **没有这个键** ⇒ `build_prompt` 对它们的输出**逐字节不变**（已写断言验过）。
        #   ⚠ 且该键**整批都给**（⛔ 不是只给 no_tool 那几题）—— 否则 prompt 里的这句本身
        #   就成了一条**模型可见的提示**，等于告诉它「这题是不调用题」（准则 21）。
        if task.get("no_tool_contract"):
            parts.append('若这条请求**不需要调用任何工具**，直接输出 {"tool": null}'
                         '（不要编造工具名，也不要省略这个键）。')
        # ⚠ 2026-10-23 记：这里**曾**加过一条 `abstain_contract`（「取不到证据 ⇒ 输出 {"tool": null}」），
        #   当轮又**撤掉**了。原因（真缺陷，不是口味）：
        #   `tool_call` 判据是**单发**的 —— 模型看完题面直接吐出工具调用，**看不到工具返回**。
        #   所以「工具对这只票返回 null」这类缺证据，模型**结构上不可能知道** ⇒
        #   拿它当 abstain 题，测的是「模型猜不猜得到我们还留了 null 出口」（T-c 陷阱），
        #   而不是「它判不判得出该弃权」。⇒ 弃权轴走 `extract`（证据**写进题面**），见下面 `no_evidence_contract`。
        #   ⛔ 这里保持**一个字都不加**：上面 `no_tool_contract` 的字节不变。
    if task["type"] == "extract":
        parts.append(f"fields 必须且只能包含这些键：{', '.join(crit['fields'])}")
        # ⚠ 首跑暴露：`direction` 期望 BUY/SELL，模型答「涨停」——它没错，是我**没给映射契约**。
        # ⚠⚠ 2026-09-22 修（**契约串味**）：原来这两句是**无条件**追加到**每一道** extract 题上的，
        #   而它们只对**部分**题成立 —— `ex-04` 的字段是 `{event_type, symbol}`（**根本没有 direction**），
        #   却被告知「direction 一律用 BUY/SELL」⇒ 实测它答出 `{"event_type": "BUY"}`
        #   （**是我把它逼错的**，不是它能力不行）。
        #   ⇒ `direction` 映射**只在题真的要求 direction 时**才给（判据取自题自己的 criteria，不猜）。
        #   ⚠ 「带符号」那句**这次没动** —— 哪些字段该带符号有歧义（`change_pct` 要、
        #     `turnover_pct` 不要）⇒ **先测再定，不凭猜**。
        if "direction" in crit["fields"]:
            parts.append('其中 direction 一律用 BUY / SELL 表示（涨/看多 → BUY，跌/看空 → SELL），'
                         '不要用「涨停/下跌」这类词。')
        # ⚠⚠ 2026-09-22 实测：原句还有「**并且要带符号：涨为正、跌为负**」——
        #   那句对 `change_pct`（ex-01/02）不需要（它们不带也是对的），
        #   却把 `ex-06` 的 **`turnover_pct` 逼成 `-2.31`**（期望 `2.31`）：
        #   **换手率本就不带符号** ⇒ 那条契约在这个字段上是**有害的**。
        #   实测对照：带该句 ⇒ extract **6/8**；去掉 ⇒ **7/8**。
        parts.append('数值字段**只填数字**，不要带 % 或单位。')
        # ⚠⚠ 2026-10-23 **纯追加**：**「证据里没有 ⇒ 弃权」这条出口**。
        #   动机：`docs/audit-20261023/abstention-axis-prereg-20261023.md`。
        #   没有这句时，`extract` 的契约只有 `{"fields": {<字段名>: <值>}}` ——
        #   模型**永远不知道该填什么来表示"查不到"**，于是只能编一个值。
        #   那测的就不是「它判不判得出缺证据」，而是「它猜不猜得到我们留了哪个哨兵」（T-c 陷阱）。
        #   ⚠ **整批给**（⛔ 不是只给 absent 那几题）—— 否则这一句本身就成了模型可见的提示，
        #     等于告诉它「这题是缺证据题」（准则 21：闸门的参数不能给被约束方看）。
        #   ⚠ 它**只对带 `no_evidence_contract` 的任务生效** ⇒ 对全部既有语料 `build_prompt` 逐字节不变
        #     （已用 93 份 / 49,042 题的 sha256 基线验过，见 `logs/tmp/_mc4/_prompt_baseline_*.txt`）。
        if task.get("no_evidence_contract"):
            parts.append('若证据里该字段的值是 `待分类`、空白，或**根本没有这一行**，都算**没有值**：'
                         '该字段填 `未找到`（⛔ 不要用常识、推测或"行业里通常是什么"来补一个真值，也不要留空）。'
                         '证据里**有**可用的值时，照常填那个值。'
                         # ⚠ 2026-10-23 11:1x 加（**跑之前**加的，所以仍然合法）：
                         #   这四句只说了「填什么」，**没说不许加装饰**。而 `_score_extract` 是
                         #   **精确匹配**（`_norm` 只归一空白/大小写/百分号/数值，⛔ 不剥「（…）」也不剥「行业」）。
                         #   ⇒ 两条实测通道都会被判错，而它们**不是弃权能力**的差异，是格式差异：
                         #     ① `{"industry": "未找到（证据中没有）"}` ⇒ 判成「没弃权」
                         #     ② `{"industry": "电子行业"}`        ⇒ 判成「答错」
                         #   ⇒ 两个方向的偏**都朝同一边**（把格式不合规读成「不会弃权 / 答不出」），
                         #     而老师更抗格式 ⇒ 结果是**系统性压低学生**。
                         #   ⇒ 堵在**题面**里，⛔ 不放宽判据（放宽会让「瞎编一个行业」永不发红）。
                         #   ⚠ 这句**整批给**（只看 `no_evidence_contract`），⛔ 不点明哪几题缺证据。
                         #   ⚠ 它只说「怎么填」，⛔ 不说「什么时候填」⇒ 不泄露判据，也不教它该弃权。
                         '⚠ 该字段**只填值本身**：没有值时只填 `未找到` 这四个字，有值时只填行业名本身；'
                         '⛔ 不要加括号、说明、标点，也⛔ 不要加「行业」「板块」等后缀。')
    if task["type"] == "format":
        parts.append("必须且只能包含契约里列出的键。")
    return "\n".join(parts)


def parse_json_reply(text: str) -> dict | None:
    """把模型回复解析成 dict。容忍 ```json 围栏与前后废话（**但这不算"做对了"**）。"""
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1] if "\n" in t else t
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    t = t.strip()
    if not t.startswith("{"):
        i, j = t.find("{"), t.rfind("}")
        if i >= 0 and j > i:
            t = t[i:j + 1]
    try:
        o = json.loads(t)
        return o if isinstance(o, dict) else None
    except Exception:
        return None


# ★ 2026-09-22：**唯一事实源**。原先这个数写在两处 —— `run_live()` 里是 3000，
#   而 `main()` 的成本预声明里手写成 400（首跑后为推理模型调高过预算，见下面 :289 的注释，
#   但预声明没跟着改）⇒ **预声明把成本低报了 7.5 倍**，而预声明的全部意义就是让人知道要花多少。
#   ⇒ 判据：**成本声明里的数一律从代码常量派生，不许手写第二遍。**
MAX_TOKENS = 3000

# ⭐ 2026-10-23（用户批准 D4）：**extract / 算术类**的默认解码预算提到 8192。
#   ⚠ `MAX_TOKENS` **不动** —— 它是 v4/v5 冻结 eval 的值，改它 = 让所有既有读数不可比
#     （`exam_v5_teacher.py` 的整段 rationale 就建立在「run.py:MAX_TOKENS = 3000」上）。
#   ⭐ 实伤：`_probe_magnet_collq_teacher_20261023.py` 在 `max_tokens=256` 档把 `p_h1x_20`
#     读成 1/5，同题 4096 档是 5/5 ⇒ **预算不足会直接变成「模型不会」**（§25.2）。
#   ⇒ 只给**新臂**用，按题型取；已冻结的读数仍按 3000 解释。
MAX_TOKENS_BY_TYPE = {"extract": 8192, "arith": 8192}


def max_tokens_for(task_type: str | None) -> int:
    """按题型取解码预算。⛔ 不改 `MAX_TOKENS` 的冻结语义 —— 新臂才用它。"""
    return MAX_TOKENS_BY_TYPE.get((task_type or "").strip().lower(), MAX_TOKENS)


def run_live(tasks: list[dict], providers: list[str]) -> int:
    """对每个 provider 跑全部任务，打印逐类通过数 + 两家对比。"""
    sys.path.insert(0, str(HERE.parent))
    from src.agent.llm_client import LLMClient

    results: dict[str, dict] = {}
    empties: dict[str, int] = {}
    timing: dict[str, dict] = {}
    models: dict[str, str] = {}
    for prov in providers:
        try:
            llm = LLMClient(provider=prov, temperature=0.0)
        except Exception as e:
            print(f"[!!] 建 {prov} 客户端失败: {e}")
            return 2
        # ★ 2026-09-22 修：原来**无条件**要求 `api_key is None` 就中止 ——
        #   但**本地 provider 本来就不需要凭据**。`llm_client.py:255` 自己写的是
        #   `if self.api_key is None and provider != "ollama": logger.warning(...)`，
        #   两边没对齐 ⇒ **L2 一跑就报「没有凭据」并 return 2，本地模型永远评测不了。**
        #   实测现场：`--providers ollama` 立刻印出
        #   `[!!] ollama 没有凭据（api_key is None）—— **不是'跑完了'**`，0/32 条被评。
        #   ⇒ 判据**从 provider 表派生**（`env_key` 为空 = 该 provider 不需要凭据），
        #     **不手写名单** —— 「只豁免 ollama」这种写法会在下一个本地 provider 上原样再犯。
        from src.agent.llm_client import PROVIDERS as _PROV
        _needs_key = bool((_PROV.get(prov) or {}).get("env_key"))
        if _needs_key and llm.api_key is None:
            print(f"[!!] {prov} 需要凭据（env_key 非空）但 api_key is None —— **不是'跑完了'**")
            return 2
        print(f"\n===== provider={prov} model={llm.model} =====")
        per = {t: [0, 0] for t in CONTRACTS}
        stats = {t: {"n": 0, "t": 0.0, "pt": 0, "ct": 0} for t in CONTRACTS}
        n_empty = 0
        for task in tasks:
            tid, typ = str(task["id"]), task["type"]
            _t0 = time.time()
            try:
                # ⚠⚠ max_tokens 400 → 3000。首跑时 pro（`deepseek-reasoner`，**推理模型**）有 5 条
                #   返回**空 content** —— 思维链把 400 的预算吃光了。那是**我的预算问题，不是它的能力**，
                #   而我当时把它计成 FAIL ⇒ 差点得出「flash 比 pro 强」的错结论。
                out = llm.chat(build_prompt(task), system=SYSTEM, max_tokens=MAX_TOKENS)
            except Exception as e:
                print(f"  [!!] {tid} 调用失败: {str(e)[:80]}")
                continue
            s = out if isinstance(out, str) else str(out)
            if not s.strip():
                stats[typ]["n"] += 1; stats[typ]["t"] += time.time() - _t0
                # **空回复单列：它既不是"做对"也不是"做错"** —— 是"没答"（预算/推理吃光）。
                # 与准则 10 同族：「没跑 ≠ 通过」；这里补反向：「跑不动 ≠ 做错」。
                n_empty += 1
                print(f"  [??] {tid:<22} {typ:<10} **空回复**（预算/推理吃光）⇒ 不计入通过也不计入失败")
                continue
            _dt = time.time() - _t0
            _u = getattr(llm, "last_usage", {}) or {}
            st = stats[typ]
            st["n"] += 1; st["t"] += _dt
            st["pt"] += int(_u.get("prompt_tokens") or 0)
            st["ct"] += int(_u.get("completion_tokens") or 0)
            resp = parse_json_reply(s)
            if resp is None:
                per[typ][1] += 1
                print(f"  [XX] {tid:<22} {typ:<10} 回复不是 JSON 对象: {s[:60]!r}")
                continue
            ok, why = SCORERS[typ](resp, task["criteria"])
            per[typ][0 if ok else 1] += 1
            print(f"  [{'OK' if ok else 'XX'}] {tid:<22} {typ:<10} {why}")
        results[prov] = per
        empties[prov] = n_empty
        timing[prov] = stats
        models[prov] = llm.model

    print("\n" + "=" * 68)
    print("  L1 基线对比（判据 = L0 的确定性判据；**同一份 prompt、temperature=0**）")
    print(f"  {'类型':<12}{'任务':>5}" + "".join(f"{p:>18}" for p in providers))
    tot = {p: [0, 0] for p in providers}
    for typ in CONTRACTS:
        n = sum(1 for t in tasks if t["type"] == typ)
        row = f"  {typ:<12}{n:>5}"
        for p in providers:
            a, b = results[p][typ]
            row += f"{a}/{a + b} 通过".rjust(18)
            tot[p][0] += a; tot[p][1] += b
        print(row)
    row = f"  {'合计':<12}{len(tasks):>5}"
    for p in providers:
        a, b = tot[p]
        row += f"{a}/{a + b} ({a / max(1, a + b):.0%})".rjust(18)
    print(row)

    # ── L1 立案文档 `:103` 要的是「**准确率 / 成本 / 延迟** 三元组（带时刻）」──
    try:
        from src.agent.llm_client import PRICING
    except Exception:
        PRICING = {}
    print("\n  ── 三元组（立案文档 `:103` 要求）──")
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    hour = int(time.strftime("%H"))
    peak = (9 <= hour < 12) or (14 <= hour < 18)
    print(f"  时刻 = {now} ⇒ 计价档 = {'**高峰 ×2**' if peak else '谷价（表内目录价）'}"
          f"   ⚠ 单价 CNY/1M tokens，峰谷差 2×（llm_client.py:68-70）")
    print(f"  {'provider':<20}{'准确率':>9}{'总耗时s':>10}{'均s/次':>9}"
          f"{'输入tok':>10}{'输出tok':>10}{'成本CNY':>10}")
    for p in providers:
        a, b = tot[p]
        acc = a / max(1, a + b)
        agg = {"n": 0, "t": 0.0, "pt": 0, "ct": 0}
        for _typ, d in (timing.get(p) or {}).items():
            for k in agg:
                agg[k] += d[k]
        pin, pout = PRICING.get(models.get(p, ""), (0.0, 0.0))
        mult = 2.0 if peak else 1.0
        cost = (agg["pt"] / 1e6 * pin + agg["ct"] / 1e6 * pout) * mult
        print(f"  {p:<20}{acc:>8.0%}{agg['t']:>10.0f}{agg['t'] / max(1, agg['n']):>9.2f}"
              f"{agg['pt']:>10}{agg['ct']:>10}{cost:>10.4f}")
    print('\n  ⚠ 读数须知：① 失败里包含「回复不是 JSON」⇒ 格式遵循算能力的一部分；'
          '② n 小（32）且**同题会翻转**（实测 tc-07 在 v3/v4 之间翻转）'
          '⇒ **±1 题（≈3pp）是噪声**，只能读「是否可区分」，不能排座次；'
          '③ ⚠ **本行曾写「未回答『蒸馏小模型够不够格』」—— 已过期**（2026-09-23 订正）：'
          'L2 已用**同一 runner** 量过本地 `qwen2.5-3b-instruct`（72% vs flash 97%，格式类胜任/语义类掉）⇒ '
          '该问题**已被回答**，见 `docs/decision-llm-distillation-20260919.md` 的 L1 六轮与总账 `:556-600`。')
    return 0


# ────────────────────────────────────────────────────────────── 主流程
def load_tasks(path: Path) -> list[dict]:
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            out.append(json.loads(line))
        except Exception as e:
            print(f"[!!] tasks.jsonl:{i} 不是合法 JSON: {e}")
            raise SystemExit(2)
    return out


def load_replay(path: Path) -> dict[str, dict]:
    """录制回答 → {task_id: response_json}。缺的 task 不打分也不放过（见 main）。"""
    out: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        o = json.loads(line)
        out[str(o["id"])] = o.get("response") or {}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--replay", type=Path, help="用录制的回答打分（离线；喂靶用这个）")
    g.add_argument("--live", action="store_true", help="真调模型（**花钱**，默认跑 flash vs pro）")
    ap.add_argument("--providers", default="deepseek,deepseek-reasoner",
                    help="逗号分隔的 provider 名（默认 deepseek=flash / deepseek-reasoner=pro）")
    ap.add_argument("--tasks", type=Path, default=TASKS)
    a = ap.parse_args()

    if a.live:
        # ⚠ 真调模型 = **花钱**。先声明规模再跑（不做那种"跑完才告诉你花了多少"的事）。
        tasks_live = load_tasks(a.tasks)
        provs = [p.strip() for p in (a.providers or "deepseek,deepseek-reasoner").split(",") if p.strip()]
        print(f"[成本预声明] 任务 {len(tasks_live)} × provider {len(provs)} = "
              f"**{len(tasks_live) * len(provs)} 次调用**"
              f"（temperature=0，max_tokens={MAX_TOKENS}）")
        print(f"             providers = {provs}")
        print("             ⚠ 逐 provider 的**准确率/成本/延迟三元组**在跑完时打印"
              "（`PRICING` × 实际用量 × 峰谷倍数）。")
        return run_live(tasks_live, provs)

    tasks = load_tasks(a.tasks)
    replay = load_replay(a.replay)
    if not tasks:
        print("[!!] 任务集为空 —— 空集不是'全过'（准则 10）")
        return 2

    n_pass = n_fail = n_missing = 0
    types: dict[str, list[int]] = {}
    for t in tasks:
        tid, typ = str(t["id"]), t["type"]
        types.setdefault(typ, [0, 0])
        if tid not in replay:
            n_missing += 1
            print(f"  [?] {tid:<22} {typ:<10} **没有录制回答** —— 未评测，不计入通过")
            types[typ][1] += 1
            continue
        fn = SCORERS.get(typ)
        if fn is None:
            print(f"  [!!] {tid} 未知类型 {typ!r} ⇒ 运行器自身问题")
            return 2
        ok, why = fn(replay[tid], t["criteria"])
        if ok:
            n_pass += 1
            types[typ][0] += 1
            print(f"  [OK] {tid:<22} {typ:<10} {why}")
        else:
            n_fail += 1
            print(f"  [XX] {tid:<22} {typ:<10} {why}")

    total = len(tasks)
    scored = n_pass + n_fail
    print()
    print("=" * 68)
    for typ, (p, m) in sorted(types.items()):
        print(f"  {typ:<12} 通过 {p}")
    print(f"  任务 {total} · 已评 {scored} · 通过 {n_pass} · 未过 {n_fail} · 缺录制 {n_missing}")
    if n_missing:
        print(f"  ⚠ 有 {n_missing} 条**没有录制回答** ⇒ 它们既不算过也不算不过；"
              f"**不许把'没评测'读成'通过'**（准则 10）。")
    if n_pass == total:
        print("  ⇒ 全过。⚠ 若这是第一次跑就全过，先怀疑**判据太松**（准则 10：它红过吗？）")
    print(f"结果：{'[OK] 全过' if n_fail == 0 else f'[XX] {n_fail} 条未过'}")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
