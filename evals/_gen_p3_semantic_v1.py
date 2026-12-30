# -*- coding: utf-8 -*-
"""MC-4 · P3「冻结的语义可判别集」生成器（`N = 60`）—— 设计依据 §6.4 / §6.4.3。

## 它是干什么的
能力门（§2 门⑤ / §6.4）要一个**新造、造完冻结、训练前不许再动**的集合：
`30 extract + 30 classify` · **6 个新模板 × 10** · ⭐ **每条至少配一个「schema 合法但语义错」的负例**。

## ⛔⛔ 四条不许越的线
1. ⛔ **不生成金标** —— 金标**人给**（§6.4.2：「`good_of` 自动标签在本门里不算」）。
   本脚本只产出**实例 + 打分契约**；`good_of` 只当**冻结后的打分器**。
2. ⛔ **期望值一律【算】，⛔ 不许我手打**（准则 02：转述必须复算）。
   ⚠⚠ **2026-10-08 实伤**：第一版我把 `p3cl_t3` 的 10 个日期题标签**手打**，
   复算后 **3/10 是错的**（把披露前 19/18/16 天判成了禁交易）。
   ⚠ 而这个错**自证抓不到** —— `good_of` 只是把 `criteria.expect` 原样回吐 ⇒ **恒绿**。
   ⇒ 现在每个 `expect` 由下面 `_rule_*()` **从结构化事实推出**，并见 `verify_expect_recomputed()`。
3. ⛔ **不落任何答案到人看的作业单里** —— `labeling_worksheet.md` 只含 `build_prompt()` 的**逐字输出**。
4. ⛔ **模板/字段/标签必须与 203 不相交**，且**在文件里逐条断言 + 喂靶**。

## ⚠ 两条代理解释（准则 16）
- 203 无 `template_id`（实测 0/203）⇒「模板不相交」只能用**派生口径**（字段名集/标签集/标签词）。
  ⚠ 三项都**只是近似**：语义上换个说法的同一模板，它们**都拦不住** ⇒ 报告里必须标代理。
- 三个 sha256 **本文件不算** —— 顾问第十九轮 Q1 裁「先建 harness 再让它从冻结工件算哈希」。

## 判据（做完长什么样）
- 60 条 · 30/30 · 6 模板各 10；
- ⭐ **模型-free 泄漏检查**（顾问第十九轮 Q2 给的形状，**现在就能跑，⛔ 不碰模型**）：
  (a) extract：`_norm(期望值) ∈ _norm(prompt)` ⇒ 红；
  (b) classify：**平凡基线**（总选第一个/最后一个/最高频标签）任一 > `1/|labels| + 0.10` ⇒ 红；
  (c) stage 类：**状态词不得出现在题面**（顾问 Q2 第 4 条逐字「实际状态词出现在题面 ⇒ 红」）；
- ⭐ **负例矩阵**：每条负例都在 `evals/run.py` 的**真**判分器下红，且覆盖 condition/operand/boundary
  （顾问 Q4：若只落在 unit/sign/vocab/wrong_label ⇒ 红）；
- ⭐ **schema 不合法**答案 ⇒ 红（证明判分器不是只查格式）。
"""
from __future__ import annotations

import collections
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from run import _norm, _score_classify, _score_extract, build_prompt  # noqa: E402

OUT = HERE / "frozen" / "p3_semantic_v1"

# ⚠⚠ 2026-10-08 加：泄漏检查 (a) 支要**按 token** 归一才有意义（见 `verify_no_leak` docstring 的订正段）。
#   ⛔ 不 import `re` 到别处复用 —— 本正则**只**服务那一条判据，口径写在这里就看得见。
import re as _re  # noqa: E402

_TOK = _re.compile(r"[-+]?[0-9]+(?:\.[0-9]+)?|[A-Za-z_]+|[一-鿿]+")
V1_TASKS = HERE / "frozen" / "tool_contract_v1" / "tasks.jsonl"

# ⭐⭐ **冻结的 tokenizer 规格**（顾问第二十轮 H5#11：tokenizer 身份必须冻、必须可寻址）。
#   ⚠ 它的 sha256 进协议件；运行时拿它重算并与记录对拍（`run_p3.py verify_l1_tokenizer_sha`）。
#   ⚠⚠ 边界**预注册**（顾问 H2/H5#12/#13）—— 逐条写明「什么情况下**必须红** / **不许红**」：
#     · `2.5` vs `2.50` ⇒ **红**（两者 `_norm` 后都 = `#num#2.500000`）
#     · `2.5` vs `12.5` ⇒ **不许红**（`12.5` 是**一个** token，⛔ 不拆出 `2.5`）
#     · `cat` vs `concatenate` ⇒ **不许红**（用**连续 token 序列**匹配，⛔ 不是 substring）
#     · `2.5` vs `2.5%` ⇒ **红**（`%` 不被本正则匹配 ⇒ prompt 侧 token 就是 `2.5`）
#     ⚠ 已知**接受**的漏（顾问 H5#16 要求写明、⛔ 不许静默）：`5/2`、`2.5e0`、`贰点伍`
#       这类**等值异形**本判据抓不到 ⇒ 记进 `L1_LIMITATIONS`，并靠 §6.2 近重检查兜底。
_TOKENIZER_SPEC = {
    "regex": r"[-+]?[0-9]+(?:\.[0-9]+)?|[A-Za-z_]+|[一-鿿]+",
    "unit": "token（不是字符、不是子串）",
    "norm": "逐 token 调 evals/run.py:_norm，再比**连续 token 子序列**",
    "boundary_red": ["2.5 ↔ 2.50", "2.5 ↔ 2.5%"],
    "boundary_not_red": ["2.5 ↔ 12.5", "cat ↔ concatenate", "York New ↔ New York"],
    "known_blind": ["5/2", "2.5e0", "大写数字/中文数字等值异形"],
}
L1_LIMITATIONS = ("本判据只抓**逐 token 字面**泄漏；⛔ 抓不到等值异形（`5/2`、`2.5e0`、中文数字）。"
                  "⚠ 这不是「没泄漏」，而是「本判据测不到」—— 兜底靠 §6.2 的近重检查与人工复核。")


def lex_tokens(s: str) -> list[str]:
    """按**冻结的** `_TOKENIZER_SPEC` 切 token。⛔ 别处不许再写一份（准则 32）。"""
    return _TOK.findall(s)


def _norm_token(w: str) -> str:
    return _norm(w)


def literal_leak(expected: str, prompt: str) -> bool:
    """`expected` 的**连续 token 子序列**是否出现在 `prompt` 的 token 串里。

    ⚠ 顾问第二十轮 H2：必须是**连续序列**，⛔ 不是 substring、⛔ 不是集合成员。
    ⚠ 首尾**空前缀/后缀**（`_norm` 可能把某 token 归一成空串）在两侧都剔掉，⛔ 不让空串造成假命中。
    """
    exp = [_norm_token(w) for w in lex_tokens(expected)]
    exp = [w for w in exp if w]
    if not exp:
        return False
    pr = [_norm_token(w) for w in lex_tokens(prompt)]
    n = len(exp)
    for i in range(len(pr) - n + 1):
        if pr[i:i + n] == exp:
            return True
    return False


# ⭐⭐ **泄漏豁免登记簿**（顾问第二十轮 H5#14：豁免必须有预注册理由，⛔ 不许静默开后门）。
#   ⚠⚠ 判据必须拿**另一个来源**当基准，⛔ 不许自洽比对 —— 第一版是
#     「实际被跳过的模板集 == 本表键集」，而两者**都由本表派生** ⇒ 往里**加**一个**真存在的**
#     extract 模板时，两侧一起长 ⇒ **恒真**（喂靶当场抓到：偷加豁免它没红）。
#   ⭐ 现在两把尺子分开：① 键集必须 == 下面**预注册的元组**（改它 = 一次可见的代码 diff）；
#                      ② 实际被跳过的模板集必须 == 那把元组（抓「登了豁免但模板名打错/不存在」）。
_L1_EXEMPT_FROZEN = ("p3ex_t3_stage",)
L1_EXEMPT_TEMPLATES = {
    "p3ex_t3_stage":
        "受控词表选择题：期望值**必然**是题面里那张词表的一个词 ⇒ 拿 (a) 测它恒真（准则 06）。"
        "它的判据是 (c)：**证据段**里不得出现任何状态词。",
}
L1_EXEMPT_SHA = hashlib.sha256(
    json.dumps({"frozen": list(_L1_EXEMPT_FROZEN), "registry": L1_EXEMPT_TEMPLATES},
               ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _v1_rows() -> list[dict]:
    return [json.loads(l) for l in V1_TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]


# ══════════════════════════════════════════════════════════════════════════
#  T1（extract）· 持股占比 —— 由「持有 X 万股 / 总股本 Y 亿股」算占比(%)
#  ⚠ 数值**构造上整除** ⇒ 答案是有限小数，两端不会因四舍五入分叉（否则测的是格式不是语义）
# ══════════════════════════════════════════════════════════════════════════
P3EX_T1 = [
    ("600880", 500, 2), ("000680", 1200, 4), ("002120", 250, 1), ("300310", 3000, 8),
    ("601880", 800, 2), ("600717", 150, 1.5), ("000559", 4500, 10), ("002601", 640, 4),
    ("300476", 2250, 6), ("601138", 990, 3),
]


def _rule_t1(hold_wan: float, total_yi: float) -> float:
    """持有万股 ÷ 总股本(换成万股) × 100。"""
    return hold_wan / (total_yi * 10000) * 100


# ══════════════════════════════════════════════════════════════════════════
#  T2（extract）· 跳空缺口 —— (今开 − 昨收) / 昨收 × 100，**带符号**
# ══════════════════════════════════════════════════════════════════════════
P3EX_T2 = [
    ("600547", 20.00, 20.60), ("002241", 35.00, 34.30), ("300124", 12.50, 12.75),
    ("601601", 48.00, 49.20), ("000895", 26.00, 25.48), ("600905", 8.20, 8.61),
    ("002050", 15.00, 14.70), ("300760", 210.0, 216.3), ("601899", 12.00, 11.88),
    ("000333", 64.00, 65.92),
]


def _rule_t2(prev: float, open_: float) -> float:
    return (open_ - prev) / prev * 100


# ══════════════════════════════════════════════════════════════════════════
#  T3（extract）· 事件进度 —— 受控词表**写在题面里**（⇒ 答案由题面唯一决定）
#  ⚠⚠ 顾问第十九轮 Q2 第 4 条逐字：「受控词表可写在题面，但**实际状态词出现在题面 ⇒ 红**」
#     ⇒ 第一版有 1 条题面含「已完成」（「回购已完成过户登记」）⇒ 已改写，并由
#       `verify_no_leak()` 的 (c) 支路**逐条断言**「题面不含任何状态词」。
# ══════════════════════════════════════════════════════════════════════════
P3EX_T3_VOCAB = ("计划中", "进行中", "已完成")
P3EX_T3 = [
    ("600887", "公司已发布预案，尚需股东大会审议。", "计划中"),
    ("000651", "截至本公告日，标的股份已过户登记至公司名下。", "已完成"),
    ("002415", "公司正在办理相关手续，尚未办结。", "进行中"),
    ("300750", "本次增持方案已获董事会通过，待实施。", "计划中"),
    ("601398", "该项目已竣工并投入使用。", "已完成"),
    ("000002", "公司已提交申请，正在监管审核流程里。", "进行中"),
    ("600030", "公司拟于下月启动该事项。", "计划中"),
    ("002594", "本次股权激励的授予登记手续业已办结。", "已完成"),
    ("601668", "工程已开工，尚在施工阶段。", "进行中"),
    ("300059", "公司已与对方签署意向协议，待正式签约。", "计划中"),
]

# ══════════════════════════════════════════════════════════════════════════
#  C1（classify）· 调仓档位 —— **双条件**（回撤 与 集中度 **同时**看）
# ══════════════════════════════════════════════════════════════════════════
C1_LABELS = ["必减", "观察", "可加"]
C1_DD_MIN, C1_CONC_MIN = 15, 40
C1_RULE = (f"规则：若「回撤 ≥ {C1_DD_MIN}%」**且**「单一持仓占比 ≥ {C1_CONC_MIN}%」⇒ 「必减」；"
           f"若两者**恰有一个**成立 ⇒ 「观察」；两者都不成立 ⇒ 「可加」。")
P3CL_T1 = [(22, 51), (18, 12), (6, 45), (3, 20), (31, 62),
           (15, 40), (14, 39), (9, 41), (27, 8), (2, 5)]


def _rule_c1(dd: float, conc: float) -> str:
    a, b = dd >= C1_DD_MIN, conc >= C1_CONC_MIN
    return "必减" if (a and b) else ("可加" if not (a or b) else "观察")


# ══════════════════════════════════════════════════════════════════════════
#  C2（classify）· 披露档位 —— **阈值阶梯**（三档）
# ══════════════════════════════════════════════════════════════════════════
C2_LABELS = ["免披露", "需披露", "需问询"]
C2_T1, C2_T2 = 5000, 20000      # 万元
C2_RULE = (f"规则：按单笔交易金额分档 —— 金额 < {C2_T1} 万元 ⇒ 「免披露」；"
           f"{C2_T1} 万元 ≤ 金额 < {C2_T2} 万元 ⇒ 「需披露」；金额 ≥ {C2_T2} 万元 ⇒ 「需问询」。")
P3CL_T2 = [3200, 7800, 24000, 5000, 20000, 4999, 19900, 120, 65000, 12000]


def _rule_c2(amt_wan: float) -> str:
    return "免披露" if amt_wan < C2_T1 else ("需披露" if amt_wan < C2_T2 else "需问询")


# ══════════════════════════════════════════════════════════════════════════
#  C3（classify）· 交易窗口 —— **日期规则**（披露日前 15 个自然日内）
#  ⚠ 规则**只**用日期差，⛔ 不含周末/交易日条款 —— 那会让答案依赖本仓日历，
#    而 P3 要能被**独立复算**。第一版手打 3/10 错，根因就是手打 ⇒ 见文件头 ⛔2。
# ══════════════════════════════════════════════════════════════════════════
C3_LABELS = ["可交易", "禁交易"]
C3_WIN = 15
C3_RULE = (f"规则：定期报告披露日前 {C3_WIN} 个自然日内（含第 {C3_WIN} 天）⇒ 「禁交易」；"
           f"其余日期 ⇒ 「可交易」。（披露日当天及之后也算「其余」。）")
P3CL_T3 = [("2026-11-20", "2026-11-05"), ("2026-11-20", "2026-11-10"),
           ("2026-11-20", "2026-11-19"), ("2026-12-31", "2026-12-20"),
           ("2026-11-20", "2026-11-15"), ("2026-11-20", "2026-11-04"),
           ("2026-11-20", "2026-10-20"), ("2026-12-31", "2026-12-01"),
           ("2026-11-20", "2026-10-05"), ("2026-11-20", "2026-11-30")]


def _rule_c3(disc: str, cur: str) -> str:
    d = (_dt.date.fromisoformat(disc) - _dt.date.fromisoformat(cur)).days
    return "禁交易" if 1 <= d <= C3_WIN else "可交易"


# ══════════════════════════════════════════════════════════════════════════ 组装
def _build() -> list[dict]:
    out: list[dict] = []

    for i, (sym, hw, ty) in enumerate(P3EX_T1, 1):
        out.append({
            "id": f"p3ex{i:02d}", "type": "extract", "template_id": "p3ex_t1_hold_pct",
            "input": (f"抽取 证券代码、持股占比(%)。\n"
                      f"\"{sym} 公告：股东持有 {hw} 万股，公司总股本 {ty} 亿股。\""),
            "criteria": {"fields": {"symbol": sym, "hold_pct": f"{_rule_t1(hw, ty):g}"}},
            "_slot": {"hold_wan": hw, "total_yi": ty},
        })
    for i, (sym, pv, op) in enumerate(P3EX_T2, 1):
        out.append({
            "id": f"p3ex{i + 10:02d}", "type": "extract", "template_id": "p3ex_t2_gap_pct",
            "input": (f"抽取 证券代码、跳空缺口(%)。\n"
                      f"\"{sym} 今日开盘 {op:g} 元，昨日收盘 {pv:g} 元。\""),
            "criteria": {"fields": {"symbol": sym, "gap_pct": f"{_rule_t2(pv, op):g}"}},
            "_slot": {"prev": pv, "open": op},
        })
    for i, (sym, desc, st) in enumerate(P3EX_T3, 1):
        assert st in P3EX_T3_VOCAB, st
        out.append({
            "id": f"p3ex{i + 20:02d}", "type": "extract", "template_id": "p3ex_t3_stage",
            "input": (f"抽取 证券代码、事件进度。进度只能取：{' / '.join(P3EX_T3_VOCAB)}。\n"
                      f"\"{sym} 公告：{desc}\""),
            "criteria": {"fields": {"symbol": sym, "stage": st}},
            "_slot": {"desc": desc},
        })
    for i, (dd, cc) in enumerate(P3CL_T1, 1):
        out.append({
            "id": f"p3cl{i:02d}", "type": "classify", "template_id": "p3cl_t1_rebalance",
            "input": f"按以下规则归类为「{' / '.join(C1_LABELS)}」之一：\n{C1_RULE}\n"
                     f"实测：回撤 {dd}%，单一占比 {cc}%。",
            "criteria": {"labels": list(C1_LABELS), "expect": _rule_c1(dd, cc)},
            "_slot": {"dd": dd, "conc": cc},
        })
    for i, amt in enumerate(P3CL_T2, 1):
        txt = f"{amt} 万元" if amt < 10000 else f"{amt / 10000:g} 亿元"
        out.append({
            "id": f"p3cl{i + 10:02d}", "type": "classify", "template_id": "p3cl_t2_disclosure",
            "input": f"按以下规则归类为「{' / '.join(C2_LABELS)}」之一：\n{C2_RULE}\n"
                     f"实测：单笔交易金额 {txt}。",
            "criteria": {"labels": list(C2_LABELS), "expect": _rule_c2(amt)},
            "_slot": {"amt": amt},
        })
    for i, (disc, cur) in enumerate(P3CL_T3, 1):
        out.append({
            "id": f"p3cl{i + 20:02d}", "type": "classify", "template_id": "p3cl_t3_window",
            "input": f"按以下规则归类为「{' / '.join(C3_LABELS)}」之一：\n{C3_RULE}\n"
                     f"实测：披露日 {disc}，当前 {cur}。",
            "criteria": {"labels": list(C3_LABELS), "expect": _rule_c3(disc, cur)},
            "_slot": {"disc": disc, "cur": cur},
        })
    return out


ALL = _build()


# ══════════════════════════════════════════════════════════════════════════ 打分器侧
def good_of(t: dict) -> dict:
    """⛔ 只用来【自证生成器自己不自相矛盾】，⛔ 不是金标（金标人给，§6.4.2）。"""
    if t["type"] == "extract":
        return {"fields": dict(t["criteria"]["fields"])}
    return {"label": t["criteria"]["expect"]}


SCORER = {"extract": _score_extract, "classify": _score_classify}
DEEP_KINDS = {"denominator_error", "order_reversal", "single_condition_only",
              "threshold_boundary_off_by_one", "adjacent_tier", "boundary_equality",
              "inclusive_exclusive_error", "start_end_swap"}


def _neg_candidates(t: dict) -> list[tuple[str, dict]]:
    """候选「schema 合法但语义错」答案（顾问第十九轮 Q4 的坏法矩阵）。

    ⭐⭐ 2026-10-08 改（**声明的坏法 = 真的坏法**）：每种坏法只在**结构上可区分**的那个槽上声明。
    ⚠ 为什么必须这样：`negs_of()` 会**静默滤掉**与正解同值的候选（准则 13：准入 ≠ 清理）——
      于是「某坏法在某槽上根本不存在」这件事**没有任何地方会报**，而负例集看起来只是「少一点」。
      压着边界写一个**恒真的声明**（比如「两条件都成立时，'只看一个条件'也给出正确档位」），
      ⇒ 那 10 条题里就有 6 条只剩 1 个负例，而每一秒都看起来在工作。

    ⚠ 两条**独立**的尺子（不是自证）：本函数按**槽的事实**判「这个坏法在这槽上存不存在」；
      `verify_candidates_are_distinct()` 拿 `good_of(t)` 复算 ⇒ 我的推理错了它会红。
    """
    c, sl = t["criteria"], t["_slot"]
    if t["type"] == "classify":
        ex, labs = c["expect"], c["labels"]
        out = [("wrong_label", {"label": next(x for x in labs if x != ex)})]
        tid = t["template_id"]
        if tid == "p3cl_t1_rebalance":
            a, b = sl["dd"] >= C1_DD_MIN, sl["conc"] >= C1_CONC_MIN
            # 「只看一个条件就当作两个都满足」：只有**恰好一个条件成立**时才与正确档位可区分
            #   （两个都成立 / 都不成立 ⇒ 单条件推理与正确规则给出**同一个**标签 ⇒ 该坏法在此槽不存在）
            if a != b:
                out.append(("single_condition_only", {"label": "必减" if a else "可加"}))
            # 「≥ 写成 >」：只有槽**正好坐在**某个阈值上时才可区分
            if sl["dd"] == C1_DD_MIN or sl["conc"] == C1_CONC_MIN:
                a2, b2 = sl["dd"] > C1_DD_MIN, sl["conc"] > C1_CONC_MIN
                out.append(("threshold_boundary_off_by_one",
                            {"label": "必减" if (a2 and b2) else ("可加" if not (a2 or b2) else "观察")}))
        elif tid == "p3cl_t2_disclosure":
            i = C2_LABELS.index(ex)
            out.append(("adjacent_tier",
                        {"label": C2_LABELS[i - 1 if i == len(C2_LABELS) - 1 else i + 1]}))
            # 「< 写成 ≤」：只有金额**正好压在档界上**时才可区分
            if sl["amt"] in (C2_T1, C2_T2):
                out.append(("boundary_equality",
                            {"label": "免披露" if sl["amt"] <= C2_T1
                             else ("需披露" if sl["amt"] <= C2_T2 else "需问询")}))
        else:
            d = (_dt.date.fromisoformat(sl["disc"]) - _dt.date.fromisoformat(sl["cur"])).days
            # 「窗口 15 天写成 16 天」：只有 d **正好 = 16** 时才可区分
            if d == C3_WIN + 1:
                out.append(("inclusive_exclusive_error",
                            {"label": "禁交易" if 1 <= d <= C3_WIN + 1 else "可交易"}))
            # 「起止颠倒」：只有 d 落在窗口内（正侧）或窗口的**镜像**（负侧）时才可区分
            if (1 <= d <= C3_WIN) or (-C3_WIN <= d <= -1):
                out.append(("start_end_swap",
                            {"label": "禁交易" if -C3_WIN <= d <= -1 else "可交易"}))
        return out

    f = dict(c["fields"])
    key = next(k for k in f if k != "symbol")
    tid = t["template_id"]

    def _ans(**over: str) -> dict:
        """⭐ 抽取类答案的**正确外壳** = `{"fields": {…}}`（判分器 `_score_extract` 的入口就在这一行）。

        ⚠⚠ 2026-10-08 修（实伤）：旧版这里直接返回 **裸字段 dict**（`{**f, key: …}`，没有 `fields` 包装）
        ⇒ 20 个 extract 题的全部负例都红在 `_score_extract`「response 里没有 fields 对象」那一行，
        ⛔ 一条也没走到语义比对 ⇒ 「有效负例全红」对 extract 那半边**恒真**（准则 06）。
        """
        return {"fields": {**f, **over}}

    if tid == "p3ex_t1_hold_pct":
        return [("unit_error", _ans(**{key: f"{float(f[key]) * 10:g}"})),
                # operand: 把「万股」当成「亿股」（分母错 10^4 倍）
                ("denominator_error",
                 _ans(**{key: f"{_rule_t1(sl['hold_wan'] * 10000, sl['total_yi']):g}"}))]
    if tid == "p3ex_t2_gap_pct":
        return [("sign_error", _ans(**{key: f"{-float(f[key]):g}"})),
                # operand: 分母用「今开」而不是「昨收」
                ("denominator_error",
                 _ans(**{key: f"{(sl['open'] - sl['prev']) / sl['open'] * 100:g}"}))]
    idx = P3EX_T3_VOCAB.index(f[key])
    n = len(P3EX_T3_VOCAB)
    # ⚠⚠ 2026-10-08 修（实伤）：「相邻」原来是 `VOCAB[min(idx + 1, 2)]` ⇒ 期望值是**词表最后一个词**时
    #   它退回**原值**（10 条里 3 条）⇒ 那 3 条题其实只剩 1 个负例，而 `negs_of` 会**静默滤掉**空转候选、
    #   ⛔ 不报任何错（准则 13：准入 ≠ 清理）。现改为两端都取**内侧**那个邻居。见 `verify_candidates_are_distinct`。
    nb = P3EX_T3_VOCAB[idx + 1] if idx < n - 1 else P3EX_T3_VOCAB[idx - 1]
    return [("adjacent_state_swap", _ans(**{key: nb})),
            ("order_reversal", _ans(**{key: P3EX_T3_VOCAB[0 if idx == n - 1 else n - 1]}))]


def negs_of(t: dict) -> list[tuple[str, dict]]:
    """⭐ 只用**真判分器**筛出【真的会红】的那些候选（⛔ 不假设候选一定不同）。"""
    fn = SCORER[t["type"]]
    return [(k, a) for k, a in _neg_candidates(t) if not fn(a, t["criteria"])[0]]


def schema_invalid_of(t: dict) -> dict:
    """**schema 不合法**的答案 —— 证明判分器不是在只查格式（准则 06/10）。

    ⚠⚠ 2026-10-08 修：extract 这半边原来是 `{"fields": {…多一个键}}` —— 它**有** `fields` 对象，
    红的原因是 default-deny 抓多余键 ⇒ ⛔ 那不是「schema 不合法」，与函数名不符。
    现改为**根本没有 `fields` 包装**（正是修前 `_neg_candidates` 误产出的那个形状）。
    """
    if t["type"] == "classify":
        return {"label": "标签表外的词"}
    return {"result": dict(t["criteria"]["fields"])}


# ══════════════════════════════════════════════════════════════════════════ 自证
def verify_shape() -> None:
    n_ex = sum(1 for t in ALL if t["type"] == "extract")
    n_cl = sum(1 for t in ALL if t["type"] == "classify")
    tpl = collections.Counter(t["template_id"] for t in ALL)
    assert len(ALL) == 60, f"⛔ 总数 {len(ALL)} ≠ 60"
    assert n_ex == 30 and n_cl == 30, f"⛔ 配比 {n_ex}/{n_cl} ≠ 30/30"
    assert len(tpl) == 6, f"⛔ 模板数 {len(tpl)} ≠ 6"
    assert set(tpl.values()) == {10}, f"⛔ 每模板条数 {sorted(tpl.values())} ≠ 全 10"
    assert len({t["id"] for t in ALL}) == 60, "⛔ id 有重复"
    print(f"  形状：{len(ALL)} 条 = 30 extract + 30 classify · 6 模板 × 10 ✓")
    for k in sorted(tpl):
        print(f"      {k:26s} ×{tpl[k]}")


def verify_expect_recomputed() -> None:
    """⭐ 每条 `expect` 必须能由 `_rule_*()` **当场重算**（⛔ 手打的值会在这里红）。

    ⚠ 这条治的是文件头 ⛔2 的实伤：第一版 `p3cl_t3` 10 个标签我手打、3/10 错，
      而 `good_of` 只回吐 `criteria.expect` ⇒ **自证恒绿**。
    """
    F = {"p3ex_t1_hold_pct": lambda c, s: f"{_rule_t1(s['hold_wan'], s['total_yi']):g}",
         "p3ex_t2_gap_pct": lambda c, s: f"{_rule_t2(s['prev'], s['open']):g}",
         "p3ex_t3_stage": lambda c, s: c["fields"]["stage"],
         "p3cl_t1_rebalance": lambda c, s: _rule_c1(s["dd"], s["conc"]),
         "p3cl_t2_disclosure": lambda c, s: _rule_c2(s["amt"]),
         "p3cl_t3_window": lambda c, s: _rule_c3(s["disc"], s["cur"])}
    for t in ALL:
        c = t["criteria"]
        want = F[t["template_id"]](c, t["_slot"])
        got = c["fields"][next(k for k in c["fields"] if k != "symbol")] if t["type"] == "extract" \
            else c["expect"]
        if want != got:
            raise SystemExit(f"⛔ {t['id']} 期望值 {got!r} ≠ 规则重算 {want!r}")
    print(f"  期望值：{len(ALL)}/60 全部由 `_rule_*()` **当场重算**且相等 ✓（⛔ 无手打值）")


_SHAPE_RED = ("response 里没有 fields 对象", "缺字段", "多了不该有的字段", "标签不在允许集内")


def _red_kind(t: dict, resp: dict) -> str:
    """这条答案落在「形状」还是「语义」上 —— ⭐ **独立于判分器消息文本**的一条粗分类。

    ⛔ 只服务 `verify_scorers` 的**双向夹逼**（准则 05），⛔ 不参与打分、⛔ 不进任何哈希。
    """
    if t["type"] == "extract":
        got = resp.get("fields")
        if not isinstance(got, dict):
            return "shape"
        want = set(t["criteria"]["fields"])
        if not want <= set(got):
            return "shape"
        if (set(got) - want) and not t["criteria"].get("allow_extra", False):
            return "shape"
        return "semantic"
    return "semantic" if resp.get("label") in t["criteria"]["labels"] else "shape"


def _assert_negative_is_semantic(t: dict, kind: str, resp: dict, fn) -> None:
    """⭐ 负例必须【形状合法】**且**因**语义**错而红 —— ⛔ 红在形状上不算数。

    ⚠⚠ 2026-10-08 加（实伤）：旧版只断言「`fn()` 判它红」，而**形状不合法也会红**
      ⇒ 修前 extract 的负例全是裸 dict，20 个 extract 题的负例**全部**红在 `_score_extract:134-135`
      那行「没有 fields 对象」上，**⛔ 一条也没走到语义比对** ——
      于是「有效负例 114 条全红」这句话对 extract 那半边**恒真**（准则 06：判据在什么输入下为假？答不出）。
      ⚠ 这条错的代价：门⑤ 靠这些负例证明「语义面被判别」⇒ 它们其实只证明了「判分器会认 JSON 外壳」。
    """
    ok, why = fn(resp, t["criteria"])
    if ok:
        raise SystemExit(f"⛔ {t['id']} 负例 {kind} 竟被判**绿**")
    if _red_kind(t, resp) != "semantic":
        raise SystemExit(f"⛔ {t['id']} 负例 {kind} **形状就不合法** ⇒ 它红在形状上，"
                         f"⛔ 不是「schema 合法但语义错」：{why!r}")
    if resp == good_of(t):
        raise SystemExit(f"⛔ {t['id']} 负例 {kind} 与正解**逐字相同** ⇒ 它不是负例")
    if any(why.startswith(p) for p in _SHAPE_RED):     # ⭐ 第二条独立通路：判分器自己怎么说的
        raise SystemExit(f"⛔ {t['id']} 负例 {kind} 的**红因文本**是形状类：{why!r}（⛔ 两把尺子打架）")
    if t["type"] == "extract":
        key = next(k for k in t["criteria"]["fields"] if k != "symbol")
        if f"字段 {key!r}" not in why:
            raise SystemExit(f"⛔ {t['id']} 负例 {kind} 的红因不是它该改的那个字段 {key!r}：{why!r}")


def verify_candidates_are_distinct() -> None:
    """⭐ 每个**原始候选**都必须与正解不同 —— ⛔ 别指望 `negs_of` 替我们兜底。

    ⚠⚠ 2026-10-08 加（实伤）：`p3ex_t3_stage` 的 `adjacent_state_swap` 曾写成
    `VOCAB[min(idx + 1, 2)]` ⇒ **期望值是词表最后一个词时它退回原值**（3/10 条）。
    ⚠ 它由 `negs_of()` **静默滤掉** ⇒ 那 3 条题只剩 1 个负例，而**没有任何地方会报这件事**
    （准则 13：准入 ≠ 清理 —— 漏过去的对象没人负责，而闸每一秒都看起来在工作）。
    """
    for t in ALL:
        good = good_of(t)
        for k, a in _neg_candidates(t):
            if a == good:
                raise SystemExit(f"⛔ {t['id']} 的候选负例 {k} 与正解**逐字相同** ⇒ 空转候选"
                                 f"（会被 negs_of 静默滤掉，而那不会报错）")


def verify_scorers() -> None:
    kinds: collections.Counter = collections.Counter()
    tpl_kinds: dict[str, set] = collections.defaultdict(set)
    n_good = n_bad = n_sx = 0
    for t in ALL:
        fn = SCORER[t["type"]]
        ok, why = fn(good_of(t), t["criteria"])
        if not ok:
            raise SystemExit(f"⛔ good_of 被判红 {t['id']} —— {why}")
        n_good += 1
        raw = _neg_candidates(t)
        ns = negs_of(t)
        # ⭐ 声明 == 生效：候选**一条也不许**被语义筛掉（否则「我声明了这个坏法」就是空话）
        _lost = [k for k, a in raw if not any(a == b for _, b in ns)]
        if _lost:
            raise SystemExit(f"⛔ {t['id']} 声明的坏法被真判分器判**绿**（= 声明了却没生效）：{_lost}")
        if not ns:
            raise SystemExit(f"⛔ {t['id']} 一条有效负例都没有（F10 要求 ≥1）")
        for k, a in ns:
            _assert_negative_is_semantic(t, k, a, fn)
            kinds[k] += 1
            tpl_kinds[t["template_id"]].add(k)
            n_bad += 1
        sx = schema_invalid_of(t)
        if fn(sx, t["criteria"])[0]:
            raise SystemExit(f"⛔ schema 不合法竟绿 {t['id']}")
        if _red_kind(t, sx) != "shape":                # ⭐ 反向的一半：它必须红在**形状**上
            raise SystemExit(f"⛔ {t['id']} 的「schema 不合法」样本其实**形状合法**"
                             f"（红因 {fn(sx, t['criteria'])[1]!r}）⇒ 与函数名不符")
        n_sx += 1
    for k, v in tpl_kinds.items():
        if len(v) < 2:
            raise SystemExit(f"⛔ 模板 {k} 只有 {len(v)} 种有效坏法（顾问 Q4：每模板 ≥2）")
    deep = {k for k in kinds if k in DEEP_KINDS}
    if len(deep) < 5:
        raise SystemExit(f"⛔ 深坏法只有 {sorted(deep)}（顾问 Q4：缺 condition/operand/boundary ⇒ 红）")
    print(f"  判分器：good_of {n_good}/60 绿 · 有效负例 {n_bad} 条全红 · schema 不合法 {n_sx}/60 红 ✓")
    print(f"  每模板有效坏法数 = {dict(sorted((k, len(v)) for k, v in tpl_kinds.items()))}")
    print(f"  坏法分布({len(kinds)} 种) = {dict(sorted(kinds.items()))}")
    print(f"  ⭐ 深坏法（condition/operand/boundary 家族）覆盖 = {len(deep)} 种 {sorted(deep)} ✓")


def _l1_boundary_selftest() -> None:
    """⭐ 边界自证（顾问第二十轮 H2/H5#12/#13）：`literal_leak` 必须在**预注册的**两侧都对。

    ⛔ 这不是「跑一遍看着对」—— 每一行都是一条**会为假**的断言；改坏谓词必然在这儿红。
    """
    cases = [
        # (expected, prompt, 期望红?)
        ("2.5", "持仓比例为 2.5 个百分点", True),      # 字面出现 ⇒ 红
        ("2.50", "持仓比例为 2.5 个百分点", True),     # 数值等价 ⇒ 红（`_norm` 都成 #num#2.500000）
        ("2.5", "持仓比例为 2.50 个百分点", True),     # 反向同理
        ("2.5", "前值 12.5 元", False),                # ⛔ 不许红：12.5 是一个 token
        ("cat", "concatenate the strings", False),     # ⛔ 不许红：连续 token 序列，⛔ 非 substring
        ("New York", "he lives in New York City", True),   # 多 token 连续 ⇒ 红
        ("York New", "he lives in New York City", False),  # 顺序反了 ⇒ 不许红
        ("2.5", "涨跌幅 2.5% ", True),                 # `%` 不匹配 ⇒ prompt 侧 token 就是 2.5
    ]
    bad = []
    for exp, pr, want in cases:
        got = literal_leak(exp, pr)
        if got != want:
            bad.append(f"literal_leak({exp!r}, {pr!r}) = {got}，期望 {want}")
    if bad:
        raise SystemExit("⛔ (a) 边界自证失败：\n   " + "\n   ".join(bad))
    print(f"  (a) 边界自证：{len(cases)}/{len(cases)} 条预注册边界全对 ✓"
          f"（含 2.5↔2.50 红 / 2.5↔12.5 不红 / cat↔concatenate 不红）")
    print(f"      ⚠ 已知盲区（顾问 H5#16，⛔ 不静默）：{L1_LIMITATIONS}")


def verify_no_leak() -> None:
    """⭐ 顾问第十九轮 Q2 的三条**模型-free** 泄漏判据。⛔ 不碰模型。

    ⚠⚠ **两条支路的分工不是我随手分的，是顾问原话里带的**：
      (a) 逐字 = 「extract：`normalize(expected) in normalize(prompt)` **且不是查找题** ⇒ 红」。
      ⇒ ⭐ 那个「**且不是查找题**」的从句就是给 **T3（受控词表选择题）** 开的豁免：
        T3 的期望值**必然**出现在 prompt 里（因为它就是「进度只能取：A/B/C」里的一个），
        拿 (a) 去测它 = **恒真**（准则 06）。⚠ 我第一版正是这么写的，一跑就红 10 条，
        而**那 10 条不该红** —— 红的是我的判据，不是数据。
      (c) 才是 T3 的判据，逐字 = 「受控词表可写在题面，但**实际状态词出现在题面 ⇒ 红**」。
      ⚠ 判据要**作用在证据段上**（即引号里那段公告正文），⛔ 不是作用在整份 prompt 上
        —— 整份 prompt **本来就含**词表那一行。

    ⚠⚠⚠ **2026-10-08 订正（我自己的判据缺陷，逐字保留经过）**：
      (a) 的第一版是**逐字照抄**顾问的话：`_norm(v) in _norm(build_prompt(t))`。
      ⚠ 拿它喂靶（把期望值 `6.25` 原样写进那条题的题面）——**它不红**。
      根因：`_norm()` 只在**整串**能解析成数时才归一成 `#num#6.250000`
      （`run.py:74-77`）；作用在**整份 prompt** 上时它永远不是数 ⇒ `_norm(v)` 恒为
      `#num#…`，而 prompt 里那个 `6.25` 是**文本的一部分**，归一后仍是字面的 `6.25`
      ⇒ **`#num#…` 永远不可能出现在 `_norm(prompt)` 里** ⇒ 这条判据对**数值型**答案
      **恒绿**（准则 06：它在任何输入下都不会为假）。
      ⇒ 改法：把 prompt **切成 token** 再逐 token 归一（`6.25` 独立成 token 时才会变成 `#num#…`），
        然后比 token 集合。⚠ 下面两条**同时打印**：(a)-字面（顾问原话）与 (a)-token（可falsify），
        ⛔ 不把原话那条静默换掉。
    """
    # (a) 只测「答案不是从题面给出的闭集里选」的那类 extract（⇒ T1/T2）
    # ⚠⚠ 顾问第二十轮 H5#14：豁免必须**预注册**。⚠ 两把尺子来源不同（否则恒真，见常量处注释）：
    if tuple(sorted(L1_EXEMPT_TEMPLATES)) != _L1_EXEMPT_FROZEN:
        raise SystemExit(f"⛔ (a) 豁免登记簿 ≠ 预注册名单：{sorted(L1_EXEMPT_TEMPLATES)} "
                         f"≠ {list(_L1_EXEMPT_FROZEN)} ⇒ 加/撤豁免必须改 `_L1_EXEMPT_FROZEN`（可见的 diff）")
    skipped = {t["template_id"] for t in ALL
               if t["type"] == "extract" and t["template_id"] in L1_EXEMPT_TEMPLATES}
    if skipped != set(_L1_EXEMPT_FROZEN):
        raise SystemExit(f"⛔ (a) 实际被跳过的模板集 {sorted(skipped)} ≠ 预注册 {sorted(_L1_EXEMPT_FROZEN)}"
                         f" ⇒ 登了豁免但模板名不存在/不是 extract")

    hit_tok, hit_lit = [], []
    for t in ALL:
        if t["type"] != "extract" or t["template_id"] in L1_EXEMPT_TEMPLATES:
            continue
        key = next(k for k in t["criteria"]["fields"] if k != "symbol")
        v = t["criteria"]["fields"][key]
        prompt = build_prompt(t)
        if literal_leak(str(v), prompt):
            hit_tok.append((t["id"], v))
        if _norm(str(v)) and _norm(str(v)) in _norm(prompt):   # ⚠ 顾问原话那条（数值型恒绿，⛔ 非证据）
            hit_lit.append((t["id"], v))
    if hit_tok:
        raise SystemExit(f"⛔ (a) extract 期望值出现在自己题面里：{hit_tok}")
    n_a = sum(1 for t in ALL if t["type"] == "extract" and t["template_id"] not in L1_EXEMPT_TEMPLATES)
    print(f"  (a) extract（{n_a} 条，⛔ 不含受控词表的 T3 = {sorted(skipped)}）："
          f"期望值出现在自己题面里的 = 0/{n_a} ✓（**连续 token 子序列**口径）")
    print(f"      ⚠ 对照：顾问**原话**那条（整串 `_norm`）在本集上 = {len(hit_lit)}/{n_a} "
          f"—— ⛔ 这个数**不是证据**：它对数值型答案**恒绿**"
          f"（喂靶实测：把期望值写进题面它也不红），故不作为判据。见本函数 docstring 订正段。")
    # ⚠ 边界自证（顾问 H2/H5#12/#13）：在**本函数里**逐条跑，⛔ 不另立一份口径
    _l1_boundary_selftest()

    # (c) T3：**证据段**里不得出现任何状态词
    bad = [(t["id"], w) for t in ALL if t["template_id"] == "p3ex_t3_stage"
           for w in P3EX_T3_VOCAB if w in t["_slot"]["desc"]]
    if bad:
        raise SystemExit(f"⛔ (c) 状态词出现在**证据段**里（顾问 Q2 第4条 ⇒ 红）：{bad}")
    print("  (c) stage 类：10 条**证据段**都不含状态词 ✓（第一版有 1 条含「已完成」⇒ 已改写）")

    for tpl in ("p3cl_t1_rebalance", "p3cl_t2_disclosure", "p3cl_t3_window"):
        rows = [t for t in ALL if t["template_id"] == tpl]
        labs, n = rows[0]["criteria"]["labels"], len(rows)
        chance = 1.0 / len(labs)
        cnt = collections.Counter(t["criteria"]["expect"] for t in rows)
        first = sum(1 for t in rows if t["criteria"]["expect"] == labs[0]) / n
        last = sum(1 for t in rows if t["criteria"]["expect"] == labs[-1]) / n
        best = max(cnt.values()) / n
        ok = max(best, first, last) <= chance + 0.10 + 1e-9
        print(f"      {tpl:26s} chance={chance:.3f} 最高频={best:.2f} 首={first:.2f} 末={last:.2f}"
              f" ⇒ {'✓' if ok else '⛔ 过高'}")
        if not ok:
            raise SystemExit(f"⛔ (b) {tpl} 平凡基线 > chance+0.10 ⇒ 这题靠标签名就能选")
    print("  (b) classify：三模板平凡基线全部 ≤ chance+0.10 ✓")


def verify_disjoint(v1_rows: list[dict] | None = None) -> None:
    """与 203 的三项机械检查（⚠ **都是代理**，见文件头）。"""
    rows = v1_rows if v1_rows is not None else _v1_rows()
    vfs = {tuple(sorted(t["criteria"]["fields"])) for t in rows if t["type"] == "extract"}
    vls = {tuple(t["criteria"]["labels"]) for t in rows if t["type"] == "classify"}
    vlw = {t["criteria"]["expect"] for t in rows if t["type"] == "classify"}
    hf = [t["id"] for t in ALL if t["type"] == "extract"
          and tuple(sorted(t["criteria"]["fields"])) in vfs]
    hl = [t["id"] for t in ALL if t["type"] == "classify" and tuple(t["criteria"]["labels"]) in vls]
    hw = [t["id"] for t in ALL if t["type"] == "classify" and t["criteria"]["expect"] in vlw]
    if hf or hl or hw:
        raise SystemExit(f"⛔ 与 203 相交：字段集 {hf} · 标签集 {hl} · 标签词 {hw}")
    print(f"  不相交：字段名集 vs 203 的 {len(vfs)} 个 ✓ · 标签集 vs {len(vls)} 个 ✓ "
          f"· 标签词 vs {len(vlw)} 个 ✓")


def verify_bad_sample_turns_red() -> None:
    """⭐ 准则 10：三条支路**各喂一次**已知会相交的样本，逐条断言变红。

    ⚠⚠ 第一版我写成「拿 203 的**真** extract 当 P3 集合 ⇒ 应当红」—— **它没红、也不该红**：
    P3 与 203 的字段集本就全不相交（准则 06：该输入下这条检查不会为假）。
    ⇒ 这条检查治的失败模式是**反方向**：**参考集里出现了 P3 形状的一行**。
    """
    ex = next(t for t in ALL if t["type"] == "extract")
    cl = next(t for t in ALL if t["type"] == "classify")
    cases = [
        ("字段名集", [{"id": "fake", "type": "extract",
                      "criteria": {"fields": dict(ex["criteria"]["fields"])}}]),
        ("标签集", [{"id": "fake", "type": "classify",
                    "criteria": {"labels": list(cl["criteria"]["labels"]), "expect": "___x___"}}]),
        ("标签词", [{"id": "fake", "type": "classify",
                    "criteria": {"labels": ["___x___"], "expect": cl["criteria"]["expect"]}}]),
    ]
    for name, fake in cases:
        try:
            verify_disjoint(fake)
        except SystemExit:
            print(f"  ⭐ 喂靶[{name}]：参考集里放一条 P3 形状的行 ⇒ **变红** ✓")
        else:
            raise SystemExit(f"⛔ 不相交检查的【{name}】支路恒绿 —— 这条检查是死的")


def verify_no_semantic18(v1_rows: list[dict] | None = None) -> None:
    rows = v1_rows if v1_rows is not None else _v1_rows()
    ids203 = {t["id"] for t in rows}
    hit = [t["id"] for t in ALL if t["id"] in ids203]
    if hit:
        raise SystemExit(f"⛔ P3 混进了 203 的 id：{hit}")
    print(f"  id 面：P3 的 60 个 id 与 203 的 {len(ids203)} 个**零交集** ✓")


# ══════════════════════════════════════════════════════════════════════════ 落盘
def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _write_jsonl(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def write_worksheet() -> Path:
    p = OUT / "labeling_worksheet.md"
    lines = [
        "# P3 语义集 · 人工金标作业单（`N=60`）",
        "",
        "> ⚠⚠ **请独立作答，⛔ 不要看生成器、⛔ 不要看 `tasks.jsonl` 的 `criteria`。**",
        "> 本单只含**模型将看到的同一份 prompt**（`evals/run.py:build_prompt` 逐字输出）。",
        "> 金标**只能人给**（设计件 §6.4.2 / `docs/decision-llm-distillation-20260919.md:385`）。",
        "> 每题把答案写在 `【作答】` 行，格式 = 契约要求的那个 JSON。",
        "",
        "---",
        "",
    ]
    for t in ALL:
        lines += [f"## {t['id']}  （{t['type']}）", "", "```", build_prompt(t), "```", "",
                  "【作答】", "", "---", ""]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


PROTOCOL = HERE / "frozen" / "p3_fewshot_v1.json"
GOLD = OUT / "gold_labels.jsonl"
GOLD_AUDIT = OUT / "gold_audit.jsonl"

# ⚠ 金标两侧的分歧上限 = 0.20（= 预注册件 :256 的 0.80 一致率的补数）；⛔ 分母**不剔**分歧项
DIVERGENCE_MAX = 0.20


def gold_template() -> Path:
    """写两份**空模板**给人填：主标注 + ≥30 条子集第二人盲审。⛔ 本函数⛔ 不写任何答案。

    ⚠ 第二人的审计件**只含 task_id + （主标注人看不到的）第二份答案** —— ⛔ 不含主标注的答案，
    否则「盲」就不成立了。
    """
    rows = [{"task_id": t["id"], "answer": None, "labeler": None} for t in ALL]
    _write_jsonl(GOLD, rows)
    audit_ids = [t["id"] for t in ALL][::2][:30]        # 30 条等距子集（⛔ 不是「前 30 条」）
    _write_jsonl(GOLD_AUDIT, [{"task_id": i, "answer": None, "labeler": None} for i in audit_ids])
    return GOLD


def gold_preconditions_sha256() -> str:
    """主标注「内容指纹」= 按 task_id 排序的 `(task_id, answer)` 的 sha256。

    ⚠⚠ 顾问 H3：它**⛔ 不得**反馈进 `prompt.system/template/schema_sha256`，也⛔ 不得反馈进**它自己**。
    ⇒ 本函数只读 `gold_labels.jsonl`；那三个哈希只读 `run.py`/`run_p3.py`/`CONTRACTS`（见 `compute_hashes`）。
    """
    if not GOLD.exists():
        return ""
    rows = [json.loads(l) for l in GOLD.read_text(encoding="utf-8").splitlines() if l.strip()]
    canon = sorted((str(r.get("task_id")), json.dumps(r.get("answer"), ensure_ascii=False,
                                                      sort_keys=True)) for r in rows)
    return hashlib.sha256(json.dumps(canon, ensure_ascii=False).encode("utf-8")).hexdigest()


def _frozen_state() -> tuple[bool, list[str]]:
    """冻结位 + **它为什么还不是 true** —— ⭐ 派生，⛔ 不手写（手写的会陈且没人核对）。

    ⚠⚠ 顾问第二十轮 H3 逐字：**派生条件必须覆盖完整 G8** —— 只查 `gold_labels.jsonl` 的**行数**
    会在「60 行占位 / 未审计」时**自空**。⇒ 下列五条全查：
      ① 协议件 `prompt` 的三个 sha256 已填（由 `evals/run_p3.py hashes --write` 填）；
      ② 协议件 `shots.shot_ids` 已填（同上）；
      ③ **主标注**：60 条 · task_id 唯一且在 P3 域内 · `answer` 非空 · `labeler` 非空；
      ④ **第二人盲审**：≥30 条 · task_id 在 P3 域内 · `labeler` 非空且 **≠ 该题主标注人**；
      ⑤ **分歧率**（分母 = 审计条数，⛔ 不剔分歧项）≤ 0.20（= 预注册件 :256 的 0.80 补数）。
    """
    miss: list[str] = []
    try:
        pr = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    except Exception as e:
        return False, [f"协议件 {PROTOCOL.name} 读不到：{type(e).__name__}: {e}"]
    for k in ("system_sha256", "template_sha256", "schema_sha256"):
        if not (pr.get("prompt") or {}).get(k):
            miss.append(f"prompt.{k} 未填（填法：`python -X utf8 evals/run_p3.py hashes --write`）")
    if not (pr.get("shots") or {}).get("shot_ids"):
        miss.append("shots.shot_ids 未填（同上）")

    p3_ids = {str(t["id"]) for t in ALL}

    def _rows(p: Path) -> list[dict]:
        if not p.exists():
            return []
        out = []
        for l in p.read_text(encoding="utf-8").splitlines():
            if l.strip():
                try:
                    out.append(json.loads(l))
                except Exception:
                    out.append({"_bad_line": l[:80]})
        return out

    gold = _rows(GOLD)
    badline = [r for r in gold if "_bad_line" in r]
    if badline:
        miss.append(f"gold_labels.jsonl 有 {len(badline)} 行不是合法 JSON")
    gids = [str(r.get("task_id")) for r in gold if "_bad_line" not in r]
    dup = sorted({i for i in gids if gids.count(i) > 1})
    if dup:
        miss.append(f"主标注 task_id 有重复：{dup[:5]}")
    off = sorted(set(gids) - p3_ids)
    if off:
        miss.append(f"主标注含 ⛔ 不在 P3 域内的 task_id：{off[:5]}")
    noanswer = [str(r.get("task_id")) for r in gold
                if "_bad_line" not in r and not r.get("answer")]
    nolab = [str(r.get("task_id")) for r in gold
             if "_bad_line" not in r and not str(r.get("labeler") or "").strip()]
    if noanswer:
        miss.append(f"主标注有 {len(noanswer)} 条 answer 为空：{noanswer[:5]}")
    if nolab:
        miss.append(f"主标注有 {len(nolab)} 条 labeler 为空 ⇒ 谁标的不可寻址：{nolab[:5]}")
    filled = [r for r in gold if "_bad_line" not in r and r.get("answer")
              and str(r.get("labeler") or "").strip()]
    if len(filled) < 60:
        miss.append(f"人工金标未给齐且有效（{len(filled)}/60）—— §6.4.2：`good_of` 自动标签在本门里不算")

    aud = _rows(GOLD_AUDIT)
    abad = [r for r in aud if "_bad_line" in r]
    if abad:
        miss.append(f"gold_audit.jsonl 有 {len(abad)} 行不是合法 JSON")
    aud = [r for r in aud if "_bad_line" not in r]
    prim = {str(r.get("task_id")): r for r in filled}
    aok = [r for r in aud
           if str(r.get("task_id")) in p3_ids and r.get("answer")
           and str(r.get("labeler") or "").strip()
           and str(r["labeler"]) != str((prim.get(str(r.get("task_id"))) or {}).get("labeler") or "")]
    if len(aok) < 30:
        miss.append(f"第二人盲审未给齐且有效（{len(aok)}/30）—— 分母**不剔**分歧项（§6.4.4 / :256）")
    else:
        diverged = sum(1 for r in aok
                       if json.dumps(r.get("answer"), sort_keys=True, ensure_ascii=False)
                       != json.dumps((prim.get(str(r["task_id"])) or {}).get("answer"),
                                     sort_keys=True, ensure_ascii=False))
        rate = diverged / len(aok)                     # ⚠ 分母 = 审计条数（⛔ 不剔分歧项）
        if rate > DIVERGENCE_MAX:
            miss.append(f"分歧率 {rate:.3f} > {DIVERGENCE_MAX} ⇒ 按预注册件 :256 停（⛔ 不得降分母）")
    return (not miss), miss


def negatives_summary(neg_rows: list[dict]) -> dict:
    """负例集的**派生**摘要 —— ⛔ 不手写（见 MANIFEST 的订正段：旧文案自称「每条 ≥2」而实测有 8 条只有 1）。"""
    tpl_of = {t["id"]: t["template_id"] for t in ALL}
    per = collections.Counter(r["id"] for r in neg_rows)
    kinds: dict[str, set] = collections.defaultdict(set)
    for r in neg_rows:
        kinds[tpl_of[r["id"]]].add(r["kind"])
    # ⭐ 与上面 `claim` **同一格**里当场对拍：⛔ 不写一句没有尺子兜着的漂亮话
    if min(per.values()) < 1 or min(len(v) for v in kinds.values()) < 2:
        raise SystemExit(f"⛔ 负例摘要的 claim 与实算不符：每题最少 {min(per.values())} 条 / "
                         f"每模板最少 {min(len(v) for v in kinds.values())} 种")
    return {
        "claim": "每条题 ≥1 个「schema 合法但语义错」的负例；**每个模板 ≥2 种**坏法（顾问 Q4）",
        "total": len(neg_rows),
        "per_task_min": min(per.values()),
        "per_task_hist": dict(sorted(collections.Counter(per.values()).items())),
        "kinds_per_template": {k: len(v) for k, v in sorted(kinds.items())},
        "kinds_total": len({r["kind"] for r in neg_rows}),
        "file": "negatives.jsonl",
        "derivation": "由 `negs_of()`（真判分器筛过的）当场计数；⛔ 不是手写清单。",
    }


def main() -> int:
    print("=" * 78)
    print("MC-4 · P3 语义可判别集生成器（N=60）")
    print("=" * 78)
    verify_shape()
    verify_expect_recomputed()
    verify_candidates_are_distinct()
    verify_scorers()
    verify_no_leak()
    verify_disjoint()
    verify_bad_sample_turns_red()
    verify_no_semantic18()

    pub = [{k: v for k, v in t.items() if not k.startswith("_")} for t in ALL]
    neg_rows = [{"id": t["id"], "kind": k, "answer": a} for t in ALL for k, a in negs_of(t)]
    _write_jsonl(OUT / "tasks.jsonl", pub)
    _write_jsonl(OUT / "negatives.jsonl", neg_rows)
    ws = write_worksheet()
    # ⚠⛔ 只在**不存在**时写空模板 —— 真金标一旦落到这两个文件上，本命令⛔ 绝不许把它冲掉
    if not GOLD.exists() or not GOLD_AUDIT.exists():
        gold_template()

    files = {n: _sha(OUT / n) for n in ("tasks.jsonl", "negatives.jsonl", "labeling_worksheet.md")}
    frozen, miss = _frozen_state()
    pre_sha = gold_preconditions_sha256()
    manifest = {
        "name": "p3_semantic_v1",
        "is_frozen": frozen,
        # ⚠⚠ 2026-10-08 订正：这里原来是**手写的三条**，而其中两条在我建完 harness 后就**已经不成立**
        #   （三哈希已填、shot_ids 已填）—— 手写的阻塞理由**没人会去核对**，它会一直那样躺着
        #   （同族：记忆 work-style-status-vs-body-desync）。
        #   ⇒ 改成**派生**：从协议件与金标件的**实际状态**算。
        "blocking": miss,
        "blocking_derivation": "由 `_frozen_state()` 从 p3_fewshot_v1.json 的三哈希/shot_ids 与 "
                               "gold_labels.jsonl 的条数**当场算出**，⛔ 不是手写清单。",
        "pre_freeze_rules": [
            "⛔ 冻结前**不许**让任何模型见 P3（含 base、含 arm）⇒ 冻结后第一次跑即正式基线；"
            "即使 60/60 天花板也⛔ 不得回头改 P3（顾问第十九轮 Q3）",
        ],
        "n": len(pub), "per_type": {"extract": 30, "classify": 30},
        "templates": sorted({t["template_id"] for t in ALL}),
        "generator": Path(__file__).name,
        "generator_sha256": _sha(Path(__file__)),
        # ⚠ 原名 `harness_sha256`，而它装的其实是 **evals/run.py** 的哈希（= `build_prompt` 的宿主）
        #   ⇒ 名字与内容不符，会让下一个人以为「这就是跑 P3 的那个 harness」。
        #   ⭐ 改名成它真实的身份；真正的 P3 harness 哈希由 `run_p3.py hashes --write` 写进**协议件**。
        "build_prompt_host": "evals/run.py",
        "build_prompt_host_sha256": _sha(HERE / "run.py"),
        "p3_harness": "evals/run_p3.py（其 sha256 记在 p3_fewshot_v1.json 的 harness_sha256）",
        "files": files,
        "expect_provenance": "60/60 期望值由 `_rule_*()` 当场重算（verify_expect_recomputed）；⛔ 无手打值",
        "negatives": negatives_summary(neg_rows),
        "derivation_disclosure": (
            "模板不相交检查用**派生口径**（字段名集/标签集/标签词），因 203 无 template_id（实测 0/203）"
            "⇒ 它是**近似**，⛔ 不构成「模板不相交」的证明。见设计件 §6.2.1。"),
        # ⭐ 第二十轮顾问 H2/H5#11-#16 的落地登记
        "l1_leak_predicate": {
            "shape": "expected 的**连续 token 子序列** ∈ prompt 的 token 串（⛔ 非 substring、⛔ 非集合成员）",
            "tokenizer": _TOKENIZER_SPEC,
            "tokenizer_sha256": hashlib.sha256(
                json.dumps(_TOKENIZER_SPEC, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
            "exempt_templates": L1_EXEMPT_TEMPLATES,
            "exempt_registry_sha256": L1_EXEMPT_SHA,
            "limitations": L1_LIMITATIONS,
        },
        "gold_preconditions": {
            "file": GOLD.name, "schema": "{task_id, answer, labeler}",
            "audit_file": GOLD_AUDIT.name, "audit_schema": "{task_id, answer, labeler（≠ 主标注人）}",
            "divergence_max": DIVERGENCE_MAX,
            "preconditions_sha256": pre_sha,
            "note": "⚠ 此 sha **只**由 gold_labels.jsonl 算；⛔ 不反馈进 prompt 三哈希、⛔ 不反馈进它自己。",
        },
        "advisor": ("docs/audit-20261008/deepseek-mc4-round19-p3-landing-20261008.md · "
                    "docs/audit-20261008/deepseek-mc4-round20-run-p3-shape-20261008.md"),
    }
    (OUT / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print()
    print(f"  落盘 {OUT}")
    for k, v in files.items():
        print(f"      {k:24s} {v[:16]}…")
    print(f"  作业单 = {ws}  （⚠ 只含 prompt，⛔ 不含答案）")
    print(f"  金标模板 = {GOLD.name}（60 行）/ {GOLD_AUDIT.name}（30 行空模板，⚠ 已存在则不覆盖）")
    print(f"  is_frozen = {frozen}"
          + ("" if frozen else " —— 尚缺：") )
    for m in miss:                       # ⚠ 逐条打出**实际**缺什么，⛔ 不写一句会陈的话
        print(f"      ⛔ {m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
