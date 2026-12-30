# -*- coding: utf-8 -*-
"""守卫 —— **每个 LLM 调用点都必须带 `task=`**（账本 `A131`，默认拒绝 + 显式白名单）。

## 出处（⛔ 不是我发明的规矩）
`docs/backlog-master-20260917.md` 的 `A131` 格③**逐字**给了这条反向判据：
  > ⭐ **反向（⚠ 更重要）**：⭐ **新加的 `LLMClient` 调用点必须带 `task=`**
  > ⇒ ⭐ 建议加**源码级守卫**（扫 `.chat(` 调用点，⛔ 白名单外的必须带 `task=`）
  > —— ⚠ 否则本条会「**修一次又长回来**」✓
⚠ 一手实测（2026-10-01）：`llm_calls` 里 `task IS NULL` 占 **44%**，而根因**不是老代码**，
  是**现在仍在用的代码**（🌰 `memory.py::consolidate_weekly` 逐字
  `llm_client.chat(prompt, max_tokens=200, temperature=0.3)`）✓

## ⚠⚠ 仪器订正：`task=` 原本只在【构造客户端】时传
`llm_router`/`#163` 格尾已记过这个坑（「我换的是正则，⛔ 没换我瞄的那个对象」）：
全仓 `LLMClient(` 构造点里带 `task=` 的有 6 处，**而 `.chat(` 调用点里带 `task=` 的是 0 处**。
⇒ ⭐ 所以本守卫守的**不是**「一个从来没被用过的形参」——本笔同时给
  `LLMClient.chat / chat_with_tools / chat_with_context` 补上了**按次** `task=` 形参
  （⚠ 它只落 `llm_calls.task`，⛔ 不改 provider/model/成本，见那里的 docstring）。
  ⚠ 理由：**被多个任务共用的客户端**（🌰 `orchestrator.self.llm` 同时服务
  think/复盘/周总结）在构造期**表达不了**按次归属 ⇒ 只靠构造期 `task=` 修不干净。
  ⭐⚠ **但那一类不在本守卫的「待修」面上**（2026-10-05 外部复核判**停手**）：
  `orchestrator._task_llm` 的 docstring 逐字说 self.llm 是「供 orchestrator 自身推理/工具调用」
  的共享客户端 ⇒ ⭐ 它**按设计**不归属任何登记任务，`task` 列落 `NULL` 是**诚实**。
  ⇒ 详见下面 `ALLOW` 顶部的四类判据（`todo` / `design_unowned` / `dead_code` / `exempt_offline`）。

## ⚠ 为什么连 `chat_with_tools(` / `chat_structured(` 一起守
⭐ 它们是 `_completion` 的**另外两个调用者** ⇒ 与 `chat` **同一个 `task` 落点**、同一道不变量。
- `chat_with_tools(`：实测有**活的调用点** —— `orchestrator.py` 在**没有 `task=` 的**
  `self.llm` 上调它（那两条在 `ALLOW` 里按 `design_unowned` 保留）。
- `chat_structured(`（⭐ 2026-10-06 新增）：`announcement_parser::parse_pending` **已迁移**到它
  （A129 第 1 步）⇒ ⚠ 若这里不跟着扩面，那一处会**从普查里消失** ⇒ 恰好就是下面这条病。
⛔ 只守 `.chat(` = 把看得见的缺口换成看不见的那个（[[work-style-fix-class-then-regrep]]）。
⚠⚠ **这条不是「预防性加一个词」，是【已经发生的迁移】留下的**：判据 = 把它加进
  `CHAT_METHODS` 后重扫 ⇒ 得 **26 处（+1 = 迁移后的那一处）、0 条新增违规**（2026-10-06 实测）。

⚠ **后注（2026-10-06 尾 · 复扫订正 —— ⛔ 上面那两句原文一字未动）**：
上面那个 **26** 与下面 `MIN_SITES` 那两处 **26**，都是**各自那一笔的快照**，⛔ 不是当前值。
- **第一处错：当时就不准。** 在本行所指那笔 `9321eaf6` 的树上建 worktree 重扫 ⇒ 实测 **27 处**
  （`chat` 23 · `chat_with_tools` 2 · `chat_structured` **2**；按目录 `src` 23 · **`scripts` 1** ·
  `evals` 1 · 仓根 2）⇒ ⚠ 那句的「+1」与「按目录」两处**都**对不上（同一口径下 27 ≠ 26）。
  ⚠ 而同笔那句「**0 条新增违规**」✔ 实测为真（`violations = 0`）—— ⭐ **结论真 ≠ 那个计数真**。
- **第二处错：此后继续烂。** `6e7c9fda`（10-06 22:14）新增 `scripts/offline_shadow_local_repro.py`
  与探针 `scripts/probe_a117_wired_path.py` 各一个调用点 ⇒ 今天实测 **29 处**（`chat` 24 ·
  `chat_with_tools` 2 · `chat_structured` 3；按目录 `src` 23 · `scripts` 3 · `evals` 1 · 仓根 2），
  其中不带 `task=` 的 **10** 处 ⇒ 白名单 9 + **1 处未列**（本轮已补进 `ALLOW`）。
- ⭐ **它为什么腐烂（机制，⛔ 不是「下次记得」）**：这个数**只由人手在改 `CHAT_METHODS` / 白名单时重扫写入**，
  而闸**只检查违规、从不算这个数、也从不拿它做任何断言** ⇒ ⛔ **一条不在自动通路上的数 = 不存在**：
  新增一个调用点**不会**让它变红，只会让它**悄悄变假**。
- ⇒ ⭐ 引用本行时以**当场跑一遍**为准（导入本文件调 `scan_repo()`；例件
  `logs/tmp/_s1/census_llm_sites.py`），⛔ **别抄这里的数**。

## 判据形状（照 `tests/test_dead_is_st_column_readers_are_allowlisted.py` 抄）
① **默认拒绝**：白名单外任何一处不带 `task=` 的调用点 ⇒ 红；
② **下界**：扫出的调用点数不得少于 `MIN_SITES`（⛔ 防扫描塌了还全绿）；
③ **反向（白名单不腐烂）**：白名单里每条必须**仍然存在**，**且仍然没带 `task=`**
   —— ⭐ 有人把它修好了却忘了删条目 ⇒ 红（⛔ 否则白名单会慢慢变成一份不反映现实的名单）；
④ **喂靶自证**：拿合成样本喂进扫描器，必须红；好写法必须绿；注释里的 `.chat(` ⛔ 不算调用点。

## 声明的作用面（⛔ 不含的也写明）
`src/` · `scripts/` · `evals/` · 仓根 `*.py`（⭐ 两个 `llm_event_reader_*` 探针在仓根）。
⛔ **不含** `tests/`（那里是 mock/fake，不发真请求）· ⛔ **不含** `logs/`（⚠ 实测
`logs/tmp/_ap_new.py` / `_attr_backup*.py` 是三份**旧代码备份**，不是任何执行路径）。
⚠ 这两个排除是**有意的边界**，⛔ 不是「忘了扫」。
"""
from __future__ import annotations

import ast
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCOPE_DIRS = ("src", "scripts", "evals")
SCAN_ROOT_FILES = True        # 仓根 *.py（两个探针）
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__",
             ".pytest_cache", "logs", "tests", "build", "dist"}

# ⭐ **三个** LLM 入口（⚠ 都落 `llm_calls.task`；见 `llm_client._completion`）
#   ⚠ `chat_structured` 2026-10-06 加入：它把 `task` 逐字转发给 `_completion(payload, task=...)`
#     （`llm_client.py` 里那一行）⇒ 与 `chat` **同一列**，⛔ 不是新口径。
#   ⚠ 加它的**触发因**：`announcement_parser::parse_pending` 已迁到它 ⇒ 不加就从普查里漏掉。
CHAT_METHODS = ("chat", "chat_with_tools", "chat_structured")

# ⭐ 白名单：`"<相对路径>::<限定函数名>[#n]"` → **该处仍未带 `task=` 的理由**
# ⚠ 键里写**限定函数名**（⛔ 不写行号 —— 本仓明训：引用只写行号，复核自己会歧义）
# ⚠ `#n` 只用于「同一个函数里有多个调用点」的情形（实测只有 `_stage_think` 一处是 2 个）
# ⚠⚠ 本白名单 = **分好类的债务台账**，⛔ 不是「允许」，也 ⛔ **不是「待办清单」**。
#   ⭐ 只有 `todo` 类会在后续一轮里被修掉；其余类的**正确动作就是保持本条原样**。
#   ⚠ 把它们读成待办会让下一个读的人**反复重开同一件事**（本仓旧病：一条错的「不做」理由
#   比错的「做」理由活得久 —— 因为没人会去执行它，也就没人撞上它）。
#   ⭐ 四类的判据（每条都能被重跑复核，⛔ 不是措辞）：
#     · `todo`           存在**已登记**的 task 名可用，只是还没接上 ⇒ 该修。
#     · `design_unowned` **设计如此**：该客户端按源码自述就不属于任何单一任务
#                        ⇒ ⛔ 不复用已有名、⛔ 不给路由表新增名。
#     · `dead_code`      该函数**零调用者** ⇒ 「缺 task=」是**死代码的症状**，
#                        归死代码那一笔（账本里那条「`analyze_sentiment_llm` 零调用者」），
#                        ⛔ 不是本条该修的。
#     · `exempt_offline` 不在任何自动通路上（无调度器 / CI / 入口引用）⇒ 保留条目 + 写明豁免理由。
ALLOW = {
    # ── A 组：2026-10-05 修掉 13 处后**剩下的 9 条**（⚠ 逐条核过：一条都不是 `todo`）──
    # ⚠ 2026-10-05 已修 13 处并删条目（briefing×4 / strategist / deep_thinker / reflector /
    #   review_system / learning_officer×2 / attribution / announcement_parser / factor_researcher）
    # ⭐⚠ 对本组「再补 task=」这条路的判决 —— **停手**（外部复核 2026-10-05，全文
    #   `docs/audit-20261005/deepseek-a131-naming-20261005.md`）。判据：答不出「补上之后
    #   **哪个被消费输出**会不同」；动作只改变测试红绿 / 白名单长度 / `task` 非空数
    #   ⇒ 那是机制自我服务，⛔ 不是任务面。⚠ 所以本组 **9 条不是待办**：
    #   下面每条写的是**它为什么不该被修**，⛔ 不是「留给下一轮」。
    "src/agent/orchestrator.py::AgentOrchestrator._stage_think":
        "design_unowned · 共享 self.llm（按设计**无** task=）· 全 tier 日那条",
    "src/agent/orchestrator.py::AgentOrchestrator._stage_think#2":
        "design_unowned · 同上 · light tier 那条",
    "src/agent/orchestrator.py::AgentOrchestrator._generate_post_decision_analysis":
        "design_unowned · 同为共享 self.llm",
    "src/agent/orchestrator.py::AgentOrchestrator._run_tool_loop":
        "design_unowned · ⚠ **`chat_with_tools` 入口**（`.chat(` 普查看不见的那条）· 共享 self.llm",
    "src/agent/orchestrator.py::AgentOrchestrator._run_tool_loop#2":
        "design_unowned · 同上 · 回退到无工具那条",
    #   ⭐ design_unowned 的**权威判据**（源码自己的声明，⛔ 不是我的判断）：
    #     `orchestrator.py::AgentOrchestrator._task_llm` 的 docstring 逐字 ——
    #     「与 `self.llm`（共享 deepseek, 供 orchestrator 自身推理/工具调用）分离」
    #     ⇒ ⭐ 本组**按设计**不归属任何登记任务 ⇒ `task` 列落 NULL 是**诚实**，⛔ 不是缺口。
    "src/data/news/sentiment.py::analyze_sentiment_llm":
        "dead_code · ⭐ **零调用者**（全仓只有定义行 + 本条）⇒ 缺 task= 是死代码的症状，归死代码那一笔",
    "evals/run.py::run_live":
        "exempt_offline · 离线评估入口，**人手动跑**（`--replay` 不花钱已实跑；`--live` 花钱、⛔ 不自动跑）"
        " · ⛔ 无精确匹配的登记名 ⇒ 不新增路由名",
    "llm_event_reader_probe.py::probe":
        "exempt_offline · 仓根**一次性研究探针**（自述是「可行性探针」，结论已落盘）· 无调度/CI 引用",
    "llm_event_reader_v2.py::main":
        "exempt_offline · 同上（v2 = 扩样本复核 v1）· ⛔ 非生产路径",
    # ── B 组：2026-10-06 尾**复扫**新现的 1 条（⭐ 迁移/新增调用点**不会**让这个数自动更新）──
    "scripts/probe_a117_wired_path.py::_FakeLLM.chat_structured":
        "exempt_offline · ⭐ 扫到的是**假客户端自己内部**那一行：`_FakeLLM.chat_structured` 的"
        "首行 `raw = self.chat()`（⛔ 不是对真 client 的调用）。该类自述逐字（类 docstring）："
        "「⛔ 不打网络（零件照抄 `tests/test_reparse_two_phase_keeps_summary.py` 的 `_FakeLLM`）」"
        "· 模型名逐字 `\"fake-model\"` ⇒ ⛔ 不打网络 · ⛔ 不写库 · ⛔ 不落 `llm_calls`。"
        "⚠ 宿主文件自述逐字（文件头）：「**只读探针**（⛔ 不是闸、⛔ 不接线、⛔ 不进 tests/、"
        "**不计入任何自动通路**）」；跑法逐字：「`python -X utf8 scripts/probe_a117_wired_path.py`」"
        "⇒ **人手动跑**，⛔ 无调度器/CI/入口引用。"
        "⇒ ⭐ ⛔ **无 `task=` 可补**（补了也不会多出任何被消费的输出）：这一处**根本不存在那次"
        "真调用** —— 真调用点是生产那一个（`announcement_parser::parse_pending`，已带 `task=`），"
        "本探针用假客户端把它替掉，专门量「不该被动的行有没有被动」。",
    # ── C 组：2026-10-10 复扫新现的 4 条（⚠ 2026-10-09 另一个会话提交的 `llm_adversary*`）──
    # ⚠ 它们是**本轮**（2026-10-10）把守卫扫红的那 4 条；判据见下面每条自己的理由。
    # ⭐ 为什么是 `exempt_offline` 而不是 `todo`：上面 `ALLOW` 顶部对 `todo` 的定义逐字 =
    #   「存在**已登记**的 task 名可用，只是还没接上」；`src/agent/llm_router.py::TASK_TIERS`
    #   实测的登记名只有 factor_researcher/deep_thinker/strategist/briefing/attribution/
    #   review_system/learning_officer/reflector/weekly_summary/announcement_parser/
    #   factor_generator（`DEFAULT_TIER` 是「**未登记**任务，安全回退旗舰」）⇒ **无已登记名可用**
    #   ⇒ 按同一条尺子归 `exempt_offline`（与 `evals/run.py::run_live`、两个仓根探针同族：
    #   「⛔ 无精确匹配的登记名 ⇒ 不新增路由名」）。
    "scripts/llm_adversary.py::main":
        "exempt_offline · 仓内**一次性**「LLM 魔鬼代言人」探针（宿主 docstring 逐字：「⭐ 让 LLM "
        "攻击我的结论」「⚠️ 复用 FinAgent 的基础设施（⚠️ ⛔ 不重造）」）· ⭐ 全仓引用数 = **0**"
        "（2026-10-10 实测 `grep -rn llm_adversary` 除自身外零命中）⇒ ⛔ 无调度器 / ⛔ 无 CI / "
        "⛔ 无入口引用 · **人手动跑**（⚠ 跑起来会花 DeepSeek 的钱）",
    "scripts/llm_adversary2.py::main":
        "exempt_offline · 同上（v2 = v1 的「逐问独立调用」重写，宿主 docstring 逐字「⭐ 改成"
        "【逐问独立调用】」）· ⛔ 无调度/CI/入口引用 · 人手动跑",
    "scripts/llm_adversary3.py::main":
        "exempt_offline · 同上（v3，攻击「能源系专一化」假设）· ⛔ 无调度/CI/入口引用 · 人手动跑",
    "scripts/llm_adversary4.py::main":
        "exempt_offline · 同上（v4，攻击 vol target 与实测成本）· ⛔ 无调度/CI/入口引用 · 人手动跑",
    # ── D 组：2026-10-31 复扫新现的 2 条（⚠ 2026-10-23 另一个会话新增的离线评测件）──
    # ⚠ 它们**不是**本轮引入的：文件 mtime 2026-10-23 01:46、unix `??`（未跟踪），
    #   而本闸从它落地那天起就一直是红的 —— 我这条线没碰过 `evals/`。
    # 判据同上 C 组：`TASK_TIERS` 里**没有**「契约形态评测」这一档 ⇒ 无已登记名可用
    #   ⇒ 按同一把尺子归 `exempt_offline`（与 `evals/run.py::run_live` 完全同族：
    #   同一个 `evals/` 目录、同样是**人手动跑**、同样花钱）。
    # ⭐ 宿主文件自述逐字（文件头「## 用法」）：「`python -X utf8 evals/contract_shape_eval.py
    #   --provider deepseek …`」；且自述「⛔ 本脚本**不改** `evals/run.py`、任何 `criteria`、
    #   任何冻结件」⇒ ⛔ 非生产路径 · ⛔ 无调度器/CI 引用。
    "evals/contract_shape_eval.py::main":
        "exempt_offline · 离线评测件（跑 `mc4_contract_shape_v1`），**人手动跑**、跑起来花 API 钱"
        " · 宿主自述「⛔ 不改 evals/run.py / criteria / 冻结件」· ⛔ 无调度/CI/入口引用"
        " · ⛔ 无精确匹配的登记名（`TASK_TIERS` 无「契约形态评测」档）⇒ 不新增路由名",
    "evals/contract_shape_eval.py::main#2":
        "exempt_offline · 同上（同一函数里的第二次调用 = 正控那条）",
}

MIN_SITES = 20   # ⚠ 下界：2026-10-01 实测 **26** 处（src 23 · evals 1 · 仓根 2）
# ⚠ 2026-10-06 实测仍 **26**，而**成分变了**：`chat` 23 · `chat_with_tools` 2 ·
#   `chat_structured` 1（按目录：`src` 23 · `evals` 1 · 仓根 2 个探针）。
#   ⇒ ⚠ 同一个 26、不同分母 —— 上一行那个 26 当时**不含** `chat_structured`（该入口还不存在）
#     ⇒ ⭐ 别拿这两个 26 互相佐证。⚠ `chat+chat_with_tools` 现在是 **25**（少的那处已迁走）。
#   ⚠ 下界保持 20（⛔ 不往上顶到 26 —— 它会在一次**合法**的调用点合并里误红）。
# ⚠ **后注（2026-10-06 尾 · 复扫订正 —— ⛔ 上面四行原文一字未动）**：那两处 **26**
#   同 docstring 那条，都是**各自那一笔的快照**。今日实测 **29**（成分见 docstring 后注）。
#   ⭐ 订正**成对做**（准则 17：半个修复比没有修复更误导）—— 因为同一份过期数在这一个文件里
#   出现两处，只改一处会把「看得见的旧数」换成「看不见的旧数」。
#   ⭐ 下界 20 **不动**：它守的是「扫描器还在工作」这个类别，⛔ 不是「今天的调用点数」这个量。


# ── 扫描器（⚠ 纯 AST：注释/docstring 里的 `.chat(` ⛔ 不算调用点） ────────────────

def _qualnames(tree: ast.AST) -> dict:
    """`{函数节点: 限定名}`（含外层类名）。"""
    parents = {}
    for p in ast.walk(tree):
        for c in ast.iter_child_nodes(p):
            parents[c] = p
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            parts = [n.name]
            cur = parents.get(n)
            while cur is not None:
                if isinstance(cur, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    parts.append(cur.name)
                cur = parents.get(cur)
            out[n] = ".".join(reversed(parts))
    return out, parents


def _enclosing(node, qmap, parents) -> str:
    cur = parents.get(node)
    while cur is not None:
        if cur in qmap:
            return qmap[cur]
        cur = parents.get(cur)
    return "<module>"


def scan_source(src: str, relpath: str = "<memory>") -> list[dict]:
    """扫一段源码，返回每个 LLM 调用点的 `{key, line, receiver, has_task}`。

    ⭐ 这就是**喂靶**要用的那个纯函数（⛔ 不碰磁盘）。
    """
    tree = ast.parse(src)
    qmap, parents = _qualnames(tree)
    sites: list[dict] = []
    seen: dict[str, int] = {}
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
            continue
        if n.func.attr not in CHAT_METHODS:
            continue
        q = _enclosing(n, qmap, parents)
        base = f"{relpath}::{q}"
        k = seen.get(base, 0)
        seen[base] = k + 1
        sites.append({
            "key": base if k == 0 else f"{base}#{k + 1}",
            "line": n.lineno,
            "receiver": ast.unparse(n.func.value),
            "method": n.func.attr,
            "has_task": any(kw.arg == "task" for kw in n.keywords),
        })
    return sorted(sites, key=lambda s: s["line"])


def scan_repo() -> list[dict]:
    """扫声明的作用面（⛔ 不含 tests/ 与 logs/，理由见文件头）。

    ⚠ 结果**进程内缓存**：本文件有 7 条测试都要这份普查，而全量 AST 解析实测 ~2.5s
      ⇒ ⛔ 不缓存就是「同一个数扫 7 遍」（⚠ 而缓存**不会**掩盖源码改动：pytest 一次运行内
      源码不变；⚠ 且下面每条测试都只读它、⛔ 不写）。
    """
    return list(_scan_repo_cached())


@lru_cache(maxsize=1)
def _scan_repo_cached() -> tuple[dict, ...]:
    files: list[Path] = []
    for d in SCOPE_DIRS:
        files += sorted((ROOT / d).rglob("*.py"))
    if SCAN_ROOT_FILES:
        files += sorted(ROOT.glob("*.py"))
    out: list[dict] = []
    for p in files:
        if any(part in SKIP_DIRS for part in p.relative_to(ROOT).parts[:-1]):
            continue
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(src)
        except (SyntaxError, OSError):
            continue
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        out += scan_source(src, rel)
    return tuple(out)


def violations(sites: list[dict], allow: dict = ALLOW) -> list[dict]:
    """⭐ 默认拒绝：白名单外、且**没带** `task=` 的调用点。"""
    return [s for s in sites if not s["has_task"] and s["key"] not in allow]


# ── ② 下界 ────────────────────────────────────────────────────────────────────

def test_census_is_not_vacuous():
    """⚠ 下界（准则：数出来的闸必须断言下界，否则塌到 1 也全绿）。"""
    sites = scan_repo()
    assert len(sites) >= MIN_SITES, (
        f"⛔ 只扫出 {len(sites)} 个 LLM 调用点（下界 {MIN_SITES}）"
        f"⇒ 要么扫描器坏了、要么调用点真被清空了（⚠ 后者请连同下界一起下调，⛔ 别让它空着）")


# ── ① 默认拒绝 ────────────────────────────────────────────────────────────────

def test_no_call_site_omits_task_beyond_the_allowlist():
    """⭐ 本体：白名单外出现任何一处不带 `task=` 的 LLM 调用点 ⇒ 红。"""
    bad = violations(scan_repo())
    assert not bad, (
        "⛔⛔ 这些 LLM 调用点会在 `llm_calls.responsible` 上落 `task = NULL`"
        "（实测全表 44% 为 NULL ⇒ 账本 `#163`「按 task 聚合」直接不可执行）：\n"
        + "\n".join(f"      {s['key']}:{s['line']}  ({s['receiver']}.{s['method']})" for s in bad)
        + "\n    ⭐ 正确做法：`client.chat(..., task=\"<TASK_TIERS 里登记的名字>\")`"
          "（⚠ 按次传**只**落审计列，⛔ 不改路由/模型/成本）。\n"
          "    ⚠ 若这一处**暂时不能改**（不在你的写面里/等裁决），就把它加进本文件的 `ALLOW`"
          " **并写明理由** —— ⭐ 那等于公开承认「这一处的归属还是空的」。")


# ── ③ 反向：白名单不许腐烂（⚠ 两个方向） ───────────────────────────────────────

def test_allowlist_entries_still_exist():
    """⚠ 反向之一：白名单里的每一条**必须仍然存在**（⛔ 防它腐烂成一份空名单）。"""
    keys = {s["key"] for s in scan_repo()}
    stale = [k for k in ALLOW if k not in keys]
    assert not stale, (
        "⚠ 白名单里这些调用点【已经不存在了】（被改名/删除/挪进别的函数）：\n"
        + "\n".join(f"      {k}（原注：{ALLOW[k]}）" for k in stale)
        + "\n    ⇒ ⭐ 请把它们从白名单删掉 —— ⛔ 否则白名单会慢慢变成一份【不反映现实】的名单。")


def test_allowlist_entries_are_still_missing_task():
    """⚠⚠ 反向之二（**更重要的那个方向**）：条目若**已经被修好**，必须从白名单删掉。

    ⚠ 为什么必须守这个方向：只守「条目还在不在」对**放松方向**失明 ——
      修好一处却留着白名单条目，会让**下一个人**以为那里还是坏的（本仓
      `test_llm_router_registry.py` 的 docstring 记的是同一件事：死条目正是放松方向）。
    """
    sites = {s["key"]: s for s in scan_repo()}
    already_ok = [k for k in ALLOW if k in sites and sites[k]["has_task"]]
    assert not already_ok, (
        "⭐ 白名单里这些调用点【已经带上 `task=` 了】—— 请把它们从 `ALLOW` 里删掉：\n"
        + "\n".join(f"      {k}" for k in already_ok)
        + "\n    ⚠ 留着条目 = 让后来人以为这里还是坏的（而且它会掩盖「这个守卫还能不能红」）。")


# ── ④ 喂靶自证（准则 10） ─────────────────────────────────────────────────────

BAD_SAMPLE = """
def _probe(llm):
    return llm.chat(prompt="x", max_tokens=200, temperature=0.3)
"""
GOOD_SAMPLE = """
def _probe(llm):
    return llm.chat(prompt="x", max_tokens=200, task="weekly_summary")
"""
BAD_TOOLS_SAMPLE = """
def _probe(llm):
    return llm.chat_with_tools([{"role": "user"}], tools=None, max_tokens=800)
"""
# ⚠ 第三个入口（2026-10-06）：`chat_structured` 已迁入真实调用点 ⇒ 它也必须被喂过靶。
BAD_STRUCTURED_SAMPLE = """
def _probe(llm):
    return llm.chat_structured(prompt="x", schema={"type": "object"})
"""
GOOD_STRUCTURED_SAMPLE = """
def _probe(llm):
    return llm.chat_structured(prompt="x", schema={"type": "object"}, task="announcement_parser")
"""
COMMENT_ONLY = """
# 旧写法：llm.chat(prompt="x", max_tokens=200)  ← 注释里的不算调用点
def _probe():
    return 1
"""


def test_guard_goes_red_on_a_known_bad_sample():
    """⭐ 喂靶：合成一处**已知违规** ⇒ 必须被识别（⛔ 否则本守卫是哑的）。"""
    sites = scan_source(BAD_SAMPLE, "src/agent/_synthetic_probe.py")
    assert sites, "⛔ 扫描器对已知坏样本零命中 ⇒ 它是哑的"
    assert not sites[0]["has_task"]
    bad = violations(sites)
    assert bad and bad[0]["key"] == "src/agent/_synthetic_probe.py::_probe", \
        f"⛔ 坏样本没被判违规：{sites}"


def test_guard_goes_green_on_a_known_good_sample():
    """⚠ 反向喂靶：带上 `task=` 的好写法 ⛔ 不许被误判（⚠ 否则闸会退化成仪式）。"""
    sites = scan_source(GOOD_SAMPLE, "src/agent/_synthetic_probe.py")
    assert sites and sites[0]["has_task"]
    assert not violations(sites), f"⚠ 好写法被误判 ⇒ 判据太宽：{sites}"


def test_guard_covers_the_second_entry_point_chat_with_tools():
    """⭐ `chat_with_tools(` 是**第二个 LLM 入口**（实测 `orchestrator.py` 有活调用点）。"""
    sites = scan_source(BAD_TOOLS_SAMPLE, "src/agent/_synthetic_probe.py")
    assert sites and sites[0]["method"] == "chat_with_tools" and not sites[0]["has_task"]
    assert violations(sites), "⛔ 第二个入口漏守 ⇒ 只修了一半"


def test_guard_covers_the_third_entry_point_chat_structured():
    """⭐ **第三个入口** `chat_structured(` —— ⚠ 加它的触发因是**真实迁移**，不是预防。

    `announcement_parser::parse_pending`（A129 第 1 步）已从 `chat(` 迁到 `chat_structured(`
    ⇒ ⚠ 若本守卫的 `CHAT_METHODS` 不跟着扩，那一处**会从普查里静默消失**
      = `[[work-style-fix-class-then-regrep]]` 那条「看得见的缺口换成看不见的那个」。

    ⚠ **两个方向都喂**（[[work-style-one-sided-assertion-blind-to-loosening]]）：
      缺 `task=` ⇒ 红；带了 ⇒ ⛔ 不许误判（"扩面"最常见的事故是**过度触发**）。
    """
    bad = scan_source(BAD_STRUCTURED_SAMPLE, "src/agent/_synthetic_probe.py")
    assert bad and bad[0]["method"] == "chat_structured" and not bad[0]["has_task"], \
        f"⛔ 第三个入口没被扫到 ⇒ 扩面是空的：{bad}"
    assert violations(bad), "⛔ 第三个入口漏守 ⇒ 加进 `CHAT_METHODS` 只是装饰"
    good = scan_source(GOOD_STRUCTURED_SAMPLE, "src/agent/_synthetic_probe.py")
    assert good and good[0]["has_task"] and not violations(good), \
        f"⚠ 带 `task=` 的 `chat_structured(` 被误判 ⇒ 判据太宽：{good}"


def test_comment_mentions_are_not_call_sites():
    """⚠ 用 **AST 不用 grep**：注释/docstring 里的 `.chat(` ⛔ 不算调用点（本仓 A16 的教训）。"""
    assert scan_source(COMMENT_ONLY, "src/agent/_synthetic_probe.py") == []


# ── ⑤ 本笔已修的那几处：显式点名（⭐ 让「修了什么」在源码层面看得见） ──────────────

def test_the_fixed_call_sites_really_do_pass_task():
    """⭐ 本轮（`A131`）在**写面内**修好的调用点，必须真的带上 `task=`。"""
    sites = {s["key"]: s for s in scan_repo()}
    fixed = {
        "src/agent/memory.py::AgentMemory.consolidate_weekly": "weekly_summary",
        "src/agent/memory.py::AgentMemory._reflect_with_llm": "reflector",
        "src/agent/factor_generator.py::FactorGenerator._llm_propose": "factor_generator",
        "src/agent/llm_client.py::LLMClient.chat_with_context": "转发形参",
        # ⭐ 2026-10-05 修（13 处；条目的删除由上面那条反向测试守）
        "src/agent/briefing.py::BriefingGenerator.generate": "briefing",
        # ⛔ 2026-10-15 删：`generate_quick_briefing` 零调用者（用户裁定「动作是删不是修」，
        #   见 `docs/audit-20261014/chat-empty-audit-20261014.md` §3）。
        #   ⚠ 本条（`assert key in sites`）就是**它当初该被删**的守卫 —— 函数一没，这行必红。
        "src/agent/briefing.py::BriefingGenerator.generate_morning_briefing": "briefing",
        "src/agent/briefing.py::BriefingGenerator.generate_midday_briefing": "briefing",
        "src/agent/strategist.py::Strategist._generate_reasoning": "strategist",
        "src/agent/deep_thinker.py::DeepThinker._generate_skeptic_arguments": "deep_thinker",
        "src/agent/reflector.py::Reflector._weekly_deep_reflection": "reflector",
        "src/agent/review_system.py::ReviewSystem.weekly_review": "review_system",
        "src/agent/learning_officer.py::LearningOfficer._self_critique": "learning_officer",
        "src/agent/learning_officer.py::LearningOfficer._ask_mentor": "learning_officer",
        "src/agent/attribution.py::synthesize_review": "attribution",
        "src/agent/announcement_parser.py::parse_pending": "announcement_parser",
        "src/agent/factor_researcher.py::propose": "factor_researcher",
    }
    for key, why in fixed.items():
        assert key in sites, f"⚠ 调用点被改名/搬走了 ⇒ 本测试要跟着改：{key}"
        assert sites[key]["has_task"], f"⛔ {key} 又少了 `task=`（应带：{why}）"


def test_forward_rule_goes_red_on_REAL_repo_data():
    """⭐⭐ 喂靶（**真数据版**）：从白名单里**抽掉一条**，前向判据必须**当场报它**。

    ⚠ 为什么值得单独立一条：上面那条喂靶喂的是**合成字符串**；这一条证明
      「默认拒绝」在**本仓当前这份真实源码**上**确实会红** ——
      ⛔ 否则可能整条判据都在空满足（⚠ 「闸是哑的」正是本仓反复记过的那一族）。
    """
    sites = scan_repo()
    # ⚠ 2026-10-05：原 victim 是 `briefing.py::BriefingGenerator.generate`
    #   —— ⭐ 它**已被修好**（带上 `task="briefing"`）⇒ 抽掉它**不再产生违规**，
    #   本喂靶会假绿/失败。换成一个**当前仍在 ALLOW 里**的调用点。
    #   ⭐ 判据：victim 必须满足「在 ALLOW 里」且「仍未带 `task=`」—— 上面那条反向测试守它。
    victim = "src/agent/orchestrator.py::AgentOrchestrator._stage_think"
    assert victim in {s["key"] for s in sites}, "⚠ 抽靶失败：那条调用点不在了"
    assert not violations(sites), "⚠ 前置：当前全仓应当已经是干净的（⛔ 否则本喂靶无意义）"
    shrunk = {k: v for k, v in ALLOW.items() if k != victim}
    bad = violations(sites, allow=shrunk)
    assert [s["key"] for s in bad] == [victim], (
        f"⛔ 抽掉一条白名单后，前向判据没有报出它 ⇒ 判据是哑的（实得 {[s['key'] for s in bad]}）")


# ── ⑤ 机制锁：`task=` 必须**真的进** `llm_calls.task`（⛔ 不是个空形参） ────────────

class _FakeConn:
    """`sqlite3` 连接的替身 —— ⛔ **绝不碰真库**（`_CALLS_DB` 指向生产 `market_data.db`）。"""

    def __init__(self):
        self.inserts: list[tuple] = []
        # ⭐ 每次 INSERT 自己的**列名表** —— ⛔ 别再靠位置猜列（见 `_val`）
        self.insert_cols: list[list] = []

    def execute(self, sql, params=None):
        s = str(sql)
        if "PRAGMA table_info" in s:      # ⚠ `_ensure_calls_columns` 用它判缺列
            # ⚠ 这里必须与 `_CALLS_DDL` 的列**同集**，否则替身在**撒谎**：
            #   少一列 ⇒ `_ensure_calls_columns` 以为缺列、每次都去 ALTER（实测无害但不真实）。
            return [(0, c, "TEXT", 0, None, 0)
                    for c in ("ts", "provider", "model", "ok", "task", "account", "origin")]
        if s.strip().upper().startswith("INSERT"):
            self.inserts.append(tuple(params))
            try:                          # ⭐ 解析出列名 ⇒ 断言可以按名字取，⛔ 不按位置
                seg = s[s.index("(") + 1: s.upper().index("VALUES")]
                self.insert_cols.append([c.strip() for c in seg.rstrip(") ").split(",")])
            except Exception:
                self.insert_cols.append([])
        return self

    def commit(self):
        pass

    def close(self):
        pass


def _val(conn: "_FakeConn", i: int, col: str):
    """⭐ 从第 `i` 条 INSERT 里按【列名】取值。

    ⚠⚠ 2026-10-10 实伤：本文件原先用**负下标**（`payloads[0][-2]` = "从后数第二个参数"）
      来取 `task`，它**只在 `account` 恰好是最后一列时**成立。那天给 `llm_calls` 加了
      `origin`（挂到最后）⇒ 同一个下标**静默改指到别的列**，而断言读起来完全正常
      ⇒ 三条断言一起变红（⚠ 这次是**红**才被发现；若新列恰好也是 NULL，它会**静默转绿**）。
    ⭐ 修法：把列名从 INSERT 语句本身**读出来**，⛔ 不写第二遍列序。
    """
    cols = conn.insert_cols[i]
    if col not in cols:
        raise AssertionError("⛔ INSERT 里没有列 %r（实得 %r）—— 替身与 `_record_llm_call` 脱节了"
                             % (col, cols))
    return conn.inserts[i][cols.index(col)]


def _capture_insert(monkeypatch) -> _FakeConn:
    import sqlite3
    from src.agent import llm_client as lc
    conn = _FakeConn()
    monkeypatch.setattr(sqlite3, "connect", lambda *a, **k: conn)
    # ⚠ 这两个全局标志会被置位 ⇒ 用 monkeypatch 记原值，测试结束自动还原
    monkeypatch.setattr(lc, "_calls_ready", False)
    monkeypatch.setattr(lc, "_calls_cols_ready", False)
    return conn


class _FakeResp:
    """HTTP 响应替身（⚠ 只桩到 `requests` 那一层，`_completion` 本体照跑）。"""

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}], "usage": {}}


def test_chat_forwards_task_to_the_audit_row(monkeypatch):
    """⭐ 机制：`chat(task=…)` 必须**真的**把该值带到落库那一层；缺省 ⇒ 回退客户端级。

    ⚠ 桩打在**最外层那一跳**（`requests` 的 `session.post`），⛔ **不是**打在
      `_completion` 上 —— 因为 `_record_llm_call` 就在 `_completion` **里面**：
      桩错一层，落库那一段就整个**绕过去了**（⚠ 而测试会「绿」—— 我第一版正是这样，
      被 `len(payloads) == 0` 当场抓住）。
    """
    from src.agent import llm_client as lc
    conn = _capture_insert(monkeypatch)
    c = lc.LLMClient(provider="deepseek", api_key="dummy-not-used", task="client_level")
    monkeypatch.setattr(c._session, "post", lambda *a, **k: _FakeResp())

    assert c.chat("p", task="weekly_summary") == "ok"
    assert c.chat("p") == "ok"
    payloads = conn.inserts
    assert len(payloads) == 2, f"⛔ 应落 2 行（实得 {len(payloads)}）"
    # ⭐ 2026-10-10：改为**按列名**取（⛔ 不用 `[-2]` 那种靠位置的写法 —— 加一列就会静默改指）
    assert _val(conn, 0, "task") == "weekly_summary", (
        f"⛔ 按次 `task=` 没进 llm_calls.task（实得 {_val(conn, 0, 'task')!r}）")
    assert _val(conn, 1, "task") == "client_level", (
        f"⛔ 不传按次值时没有回退到客户端级 task（实得 {_val(conn, 1, 'task')!r}）")


def test_record_llm_call_keeps_None_when_nobody_knows_the_task(monkeypatch):
    """⚠ 反向：**谁都不知道**归属时**照旧落 NULL**（⛔ 不许猜一个默认值填空）。"""
    from src.agent import llm_client as lc
    conn = _capture_insert(monkeypatch)
    c = lc.LLMClient(provider="deepseek", api_key="dummy-not-used")   # ⚠ 无 task=
    lc._record_llm_call(c, {"messages": [{"role": "user", "content": "x"}]}, ok=False,
                        error=RuntimeError("boom"))
    assert conn.inserts and _val(conn, 0, "task") is None, (
        f"⛔ 无归属时应落 NULL（`llm_client` 自己的注释：**NULL 是诚实，不是错误**）："
        f"{_val(conn, 0, 'task')!r}")
