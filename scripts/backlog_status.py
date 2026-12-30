# -*- coding: utf-8 -*-
"""总账状态机 —— 把 docs/backlog-master-20260917.md 解析成「全部未收口项」清单。

**为什么要它**：2026-09-17 反复遗漏 A2/E1/D1/B1 —— 根因是「以本轮提问为工作集」而非
「以总账为工作集」，且从未做「旧项 → 已完成/仍开」的反向核对。本脚本把这件事机器化。

用法:
    python scripts/backlog_status.py            # 全部项（分组）
    python scripts/backlog_status.py --open     # 只列未收口项（默认高亮）
    python scripts/backlog_status.py --json     # JSON 输出（供 hook / 分身消费）

约定（见总账 §十 表头）:
    状态 `开` = 未处理 / `修` = 已修未验证 / `完` = 已收口 / `设计` = 有意如此非缺陷
    另见 A 项状态含 ✅ 已完成 / ⏳ 待做 / ⛔ 未授权 / 🚧 进行中

**硬规矩**：任何「收口/完成」的结论前，先跑本脚本并把输出贴出来。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
BACKLOG = ROOT / "docs" / "backlog-master-20260917.md"

# 已收口的状态标记（出现即视为不需要再跟）
# ⚠ 2026-09-24 起【加了一个前置条件】：**状态格的【首标记】若是在办类，则不予采信** ——
#   理由与实测见 `_is_done` 的 docstring。⛔ 「出现即视为不需要再跟」不再是充分条件。
DONE_MARKS = ("✅", "完", "已修", "已收口", "划掉")
# ⚠ 2026-09-24 补 5 个【日常用词】—— 这是 `work-style-guard-shape-default-deny` §7
#   「**闸门的触发词表也是名单**」的第 3 个介质：**白名单守卫对名单外的词永远沉默。**
#   病：`unknown` 的条目里，**格内明明写着状态词，而那个词不在本表** ⇒ 被规则 3 兜成
#   「已收口」⇒ 一条都读不出来。缺的词：`待裁` · `待办`（⚠ 而 `待做` 在、`待办` 不在
#   —— **一字之差**）· `未做` · `待用户` · `等你点头`。
#   ⇒ 用户 2026-09-24 点名：「给 `OPEN_MARKS` 加 5 个词（待裁/待办/未做/待用户/等你点头）」。
#
#   ## 改前量 / 改后量（口径 = `scripts/_verify_open_marks_add5.py`：
#   ##   猴补丁换本常量，跑【真】`parse()` / `_is_done` / `_state_of`，⛔ 不另写副本）
#   · 总条目 **418**（前后相等 ⇒ 没换对象）
#   · 未收口 **210 → 226（+16）** · `unknown` **152 → 136（-16）**
#   · 翻转 **16 条，全部 `done → open`；`open → done` = 0 条**（反向那一半也夹住了）
#   ⚠ **不是「+19」** —— 格内含这些词的共 **19** 处，但其中 **3 条**（`A9`/`A10`/`A13`，
#     格首是 `⏳`）**早已**被 `_LEAD_OPEN` 判成 `open` ⇒ 加词对它们**零判决变化**。
#     ⭐ 教训：**「词出现次数」是代理量，「判决变化数」才是判据**（准则 16）。
#   ⚠ 本注释早先草稿写「410 条 / 210→229（+19）/ 152→133」= **未复算的推断**，**已作废**。
#
#   ## 安全性（为什么⛔不可能把 done 翻成 open）
#   `_is_done` **先查 `DONE_MARKS` 并提前 `return`**，`_state_of` 同序
#   ⇒ 加本表**只可能 `unknown → open`**。喂靶含**反向那一半**：
#   `'✅ 已完成待裁'` → `done` · `'已修 待办'` → `done` · `'🚧 做到一半待办'` → `open`（14/14 过）。
OPEN_MARKS = ("⏳", "⛔", "🚧", "开", "进行中", "待做", "待排期", "未授权",
              "待裁", "待办", "未做", "待用户", "等你点头",
              # ⚠ 2026-09-24 23:3x 用户拍板再补 5 个【否定词】—— 上面那批是「在办」类，
              #   这批是 «**方向相反**» 的一类：`未修` 的意思与「已完成」**相反**，
              #   而规则 3（既不命中 DONE 也不命中 OPEN ⇒ 判已完成）把它读成了**已完成**。
              #   发现路径：查 `T1`（嵌套 BEGIN，代码层已确认未修）时，它的状态格写着「未修」，
              #   而 `_is_done('未修')` 返回 **True** ⇒ ⭐ **「明确说没修」被读成「已完成」**。
              "未修", "未接线", "未评估", "未处理", "未接")
#   ## 为什么 451 条 unknown 【不能】一刀切（本次实测，⛔ 别把规则 3 废掉）
#   `unknown` 状态格共 **520** 个，其中 **451 条根本不是状态列** —— 它们是表头、
#   `---` 分隔行、commit 号表（`:358` `A2 → 98d265c`）、「决定」类表（`:71` 选 B）……
#   规则 3 恰好**保护了它们**。⇒ ⭐ 所以本批**只加具体的否定词**，⛔ 不改成「unknown ⇒ open」。
#
#   ## 改前量 / 改后量（口径 = 猴补丁换本常量跑【真】`parse()`；⛔ 不另写副本）
#   · 总条目 **426**（前后相等 ⇒ 没换对象）
#   · 未收口 **220 → 245（+25）** · `unknown` **136 → 111（-25）**
#   · 翻转 **25 条，全部 `done → open`；`open → done` = 0 条**（反向那一半也夹住了）
#   · 翻转分布：🔴 **交易/执行路径专项 12** · 🔴 **守护/调度专项 8** · O.其他 3 · H.健康监控 2
#   ⚠ 而安全性不靠举例、靠**顺序**：`_is_done` **先查 `DONE_MARKS` 并提前 `return`**
#     ⇒ 加本表**只可能 `unknown → open`，⛔ 不可能 `done → open`**（实测反向 = 0 ✔）

# 状态格的【首标记】——表格的既有约定是「格首那个 emoji 就是裁决」
_LEAD_OPEN = ("⏳", "⛔", "🚧")

# ⚠⚠ 2026-09-25 加（用户点头的 D12 批，`docs/audit-staleness-20260925/D12-PLAN.md`）：
#   **「不是待办」≠「做完了」** —— 这是**两件事**，而旧的符号表里**只有 `✅` 能表达前者**，
#   于是 `✅` 被迫一符二义（既「做完」又「不是待办」），与本仓准则「**状态符号一义**」直接冲突
#   （该准则的实伤就是 A7/A8：一符二义 ⇒ 两个消费者同时误报）。⇒ 新造**两枚登记标记**：
#     · `🧊` = **已裁决（设计如此）** —— 是作过的决定，没有「做完」这一天
#     · `📝` = **记录（非待办）** —— 时点记录 / 方法论局限登记 / 自查归档
#   ⇒ 语义：**它们不进「未收口」**（因为根本不是待办），⛔ 也**不许**被读成「任务已完成」。
#
# ⛔⛔ 只认【首标记】（`_lead_mark`），**绝不做子串** —— 本仓实测过同族实伤：
#   `DONE_MARKS` 里有个单字「完」，而**首标记不在 `_LEAD_OPEN` 的行**会拿**整格**去做子串判定
#   ⇒ 我往格里追加一句解释就把 6 条悄悄翻成了已收口（未收口 190→184）。
#   ⛔ 那一次的教训是：**往状态格里写解释是有代价的**。故本表**只在格首生效**。
NOT_TODO_MARKS = ("🧊", "📝")

# ⭐⭐ 2026-11-08：**「同节撞号的追加行」的单一判据来源**（⚠ 本表是唯一来源，⛔ 别在别处再写一份）。
#
# 用户 2026-11-05 裁决（逐字）：「追加行 = 描述首词 ∈ 固定白名单；⛔ 禁止按时间戳判追加行。」
# 白名单的字**取自账本 `A177` (c) 自己那句**「描述须以『追加/复核/回执』类字样开头」
# （准则 19：先读对象自己声明的规矩，⛔ 不自己发明一组词）。
# ⇒ 用在两处：`tests/test_backlog_no_duplicate_ids_within_a_section.py`（全表口径）
#   与 `tests/test_new_ledger_rows_have_id_shape.py`（提交闸 · 只看新增行）。
#
# ⚠⚠ 一条**实测反例**（2026-11-08 03:0x）：账本现存 5 组同节重号 / 10 条，
#   其描述首词是 `🔴🔴` / `*（P0-1` / `researcher` / `:811` / `DSR` / `factor_backtester.py:150` /
#   `migrate_357_bridge.py:147` / `三分映射已在` / `换成派生` / `⚠` —— **一个都不在本表内**，
#   这 10 行**全部格子**以这三个词开头的 = 0 格。
#   ⇒ `A177` (c) 那句「今天 5 例全部符合 ⇒ 存量需改 = 0 例」**在它自己给的判据下不成立**；
#   那 5 组仍靠 `KNOWN_DUPES` 逐组点名赦免（⛔ 不是因为它们合规）。
APPEND_ROW_DESC_PREFIXES = ("追加", "复核", "回执")

# ⭐⭐ 2026-09-28：**「歧义首标记」的单一判据来源**（⚠ 本表是唯一来源，⛔ 别在别处再写一份）。
#
# 形状：状态格**首标记是完成类，而紧跟一个「还要做事」的词** ——
#   `✅ 待办 …` / `✅ 待做 …` / `✅ 待裁 …`
# ⇒ ⚠ 而 `_is_done` **只看首标记** ⇒ ⭐ 这些行被算成【已收口】⇒
#   **它们在「未收口」里是【隐形】的**，而格内文字说「还有事要做」。
#
# ⛔ 本仓的设计方向（提交 `3acfa9c` 逐字）：引入 `🧊`(已裁决) / `📝`(记录)
#   **就是为了让 `✅` 不再兼表「不是待办」** ⇒ ⭐ **别再用 `✅ 待办`**。
#
# ⚠⚠ 为什么要把它放在【共享模块】里：本判据原先**只在测试文件里有一份**
#   ⇒ 而 `_ledger_edit.py`（**制造这个形状的那个工具**）不知道它 ⇒
#   ⭐ 2026-09-28 我一晚上**两次**用它造出这个形状（`A112` 与 `A76`，
#   两次都被测试拦下、两次都要人工回头修）⇒ ⭐ **教训落到机制 = 让工具自己拒绝制造它** ✓
PENDING_AFTER_DONE_MARK = re.compile(
    r"^\s*(?:✅|完|🧊|📝|已修|已收口|划掉)\s*(待办|待做|待裁|待核|待用户|待)")
# ⚠⚠ 2026-09-28 加宽：**原来只认 `✅`**。⇒ ⭐ 而我当天就撞上了盲区 ——
#   我把 `A128` 的首标记设成 `📝`（= **记录 / 非待办**），而它的格首写着「待办」⇒
#   ⭐ **同一形状（完成类标记 + 待办词），只是那张脸不是 `✅`** ⇒ 我那道闸**看不见它**。
#   ⚠ 实测：这一族另有 **6 行**（`A54`/`A28`/`A78`/`A72`/`A69`/`A128`）⇒ ⛔ 不在旧判据视野里。
#   ⭐ 教训（准则 23）：**我造了一条判据，但没有枚举它该用在哪几处** ——
#     我当时看到的实例全是 `✅`，就把判据写成了 `✅` ⇒ ⭐ **照【看见过的那一次】造的守卫，
#     只在那个方向上有效**（准则 18）✓
#   ⚠ 而 `🧊`(已裁决) 与 `📝`(记录) **都在 `NOT_TODO_MARKS` 里** ⇒ 它们**同样**会让行变 done
#     ⇒ ⭐ 所以「完成类」必须取 **`DONE_MARKS + NOT_TODO_MARKS` 的并集**，⛔ 不是只取 `✅`。


def creates_ambiguous_head(cell: str) -> bool:
    """⭐ 这个状态格是不是「完成类首标记 + 待办词」那个歧义形状（⚠ 覆盖全部完成类标记）。"""
    return bool(PENDING_AFTER_DONE_MARK.match(cell or ""))


def _lead_mark(status: str) -> str:
    """取状态格的**首标记**（剥掉空白 / `*` / `~` / `<br>`）。"""
    return re.sub(r"^(?:\s|\*|~|<br\s*/?>)+", "", status or "")[:1]


def _cells(line: str) -> list[str]:
    s = line.strip()
    if not s.startswith("|"):
        return []
    return [c.strip() for c in s.strip("|").split("|")]


def _clean(txt: str) -> str:
    txt = re.sub(r"<br\s*/?>", " ", txt)
    txt = re.sub(r"\*\*|__|~~|`", "", txt)
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def _is_sep(cells: list[str]) -> bool:
    """markdown 表格的**分隔行**（`|---|:--:|`）。

    ⚠ `all([]) == True` ⇒ **必须显式挡空表**，否则「空行」会被判成分隔行。
    """
    return bool(cells) and all(set(c) <= set("-: ") for c in cells)


# ⚠⚠ 2026-10-31（账本 `A136` 落地）：下面两个函数是**表头判据的唯一实现**。
#   ⭐ 存在理由：`_ledger_edit._guards()` 过去只用 `cells[-1]`（末格），而 `parse()` 按
#     **表头点名的状态列**取 ⇒ **同一份账本两个口径**，且**双向都错**：
#     ① 多报 —— 在三列表 `# | 状态 | 证据` 上，往**证据格**写字会被判成「翻转收口判定」；
#     ② 漏报 —— 往那 6 行的**真状态格**（`--col 2`）写字，`_guards` 比的是没变的末格 ⇒ **静默放行**。
#   ⇒ 抽成唯一实现，`parse()` 与 `_ledger_edit` 都调它（⛔ 不许各写一份）。
#   ⚠ 实测（2026-10-31）：账本 1,079 个表格数据行里，`header` 467 / `fallback` 612；
#     **状态格 ≠ 末格的只有 6 行**，全部是那张三列表。
_HDR_FIRST = ("ID", "#", "优先级", "陷阱")


def _is_header_row(cells: list[str], next_cells: list[str]) -> bool:
    """markdown 表格的**表头行**。⚠ 与 `parse()` 原先的内联判据**逐字一致**。"""
    return bool(cells) and (cells[0] in _HDR_FIRST or _is_sep(next_cells))


def _header_status_col(cells: list[str]) -> int | None:
    """表头行里**点名「状态」的那一列**的下标；没点名 ⇒ `None`。

    ⚠ 归一化后才认：账本里实际出现过 `状态` / `状态 / 判据` / `状态/建议` / `状态 · 建议`。
    """
    for j, c in enumerate(cells):
        if _clean(c).replace(" ", "").startswith("状态"):
            return j
    return None


def status_index_for_line(text: str, line_idx: int) -> tuple[int, str]:
    """给 `text.split("\\n")` 的第 `line_idx` 行，返回 `(状态格下标, 'header'|'fallback')`。

    ⚠ **下标口径 = `_cells()` 口径**（已 strip 首尾空串）；`_ledger_edit` 用的是
      `line.split("|")` 口径，**要 +1 换算**。

    ⭐ 它是 `parse()` 表头状态机的**回放版**：从第 0 行走到 `line_idx`，逐行复刻
      「`## ` / `### ` 重置 · 表头记列号与格数 · 其余行用 `_status_index`」。
    ⚠ **为什么要回放而不是「向上找最近表头」**：`parse()` 只在**标题行**重置，**空行不重置**
      ⇒ 同节内两张表之间隔一个空行时，后一张若没有表头会**继承前一张**的列号。
      向上找 + 遇空行停，会与 `parse()` 给出**不同**答案。

    ⭐ 防漂移：`tests/test_ledger_status_cell_caliber.py` 逐行对拍 `parse()`（⛔ 不靠人看）。
    """
    lines = text.split("\n")
    if not (0 <= line_idx < len(lines)):
        return 0, "fallback"
    hdr_idx: int | None = None
    hdr_n: int | None = None
    for k in range(0, line_idx + 1):
        s = lines[k].rstrip()
        # ⚠ 与 `parse()` 的三处 `hdr_* = None, None` 逐字对齐（`## ` 分支同时覆盖 `## 🚧 …`）
        if s.startswith("## ") or s.startswith("### "):
            hdr_idx, hdr_n = None, None
            continue
        cells = _cells(s)
        if not cells or _is_sep(cells):
            continue
        nxt = _cells(lines[k + 1]) if k + 1 < len(lines) else []
        if _is_header_row(cells, nxt):
            hdr_idx = _header_status_col(cells)
            hdr_n = len(cells)
        if k == line_idx:
            return _status_index(cells, hdr_idx, hdr_n)
    return _status_index(_cells(lines[line_idx]), None, None)


# ⚠⚠ 2026-10-08 落地 `A93`（外部顾问 2026-09-30 判决 · 用户 2026-10-08 点头「批准整片」）：
#   ⭐ 顾问逐字：「**动，但只动【状态格定位】，⛔ 不动【状态词义】**」——
#     第三条路 = **按【表头列名】定位状态列，异常行回退旧规则并计入「无状态格」**。
#   ⛔ **它逐字警告**：「若改成『末格无标记 ⇒ 未收口』或『⚠ ⇒ 未收口』，**那就是 `125` 判过的候选，不许**」；
#     ⭐ 且「`125` 的判决仍算数：这次点名**只解冻 A 的【列区分】**，⛔ ≠ 恢复 B 的判据改法」。
#   ⇒ ⭐ 所以本函数**只回答「哪一格是状态格」**，⛔ 一个字都不碰 `_is_done` / `OPEN_MARKS` /
#     `DONE_MARKS` / `_LEAD_OPEN` / `NOT_TODO_MARKS`（`A93` 的「状态词义」那一半**仍归用户裁**）。
#
# ## 存在理由（`A93` 的两个【已确认的活样本】）
#   本文件原先**无条件**把每一行的**最后一格**当状态格（`:325` / `:336` 的 `cells[-1]`）。
#   而账本里有些表的**末格是「出处 / 证据 / 说明」** ⇒ ⭐ 在那些行上，判据读的是**别的那一格**：
#   · `A5` 行（`clean_test_orders.py` 删全部 live 挂单）**长期被判「已收口」**，
#     而它末格只有说明（首标记是 `跑`，⛔ 格内无任何 `OPEN_MARKS` 词）⇒ **规则 3 兜底**；
#   · `W23` 行 —— 我在它的**出处格**里追加订正、随手用 `⛔` 当强调符 ⇒ **判定被静默翻回「未收口」**。
#   ⚠ 两个方向的翻都发生过（兜成已收口 / 强调符翻成未收口）⇒ 这不是「偏向一边」的偏。
#
# ## 回退条件（= 顾问说的「**异常行**」）
#   ① 该表**没有点名**任何状态列；② 本行格数 **≠** 表头格数（错行）；③ 点名列号 ≥ 本行格数。
#   ⇒ 三者任一成立 ⇒ **逐字回退旧规则**（末格），并**计入「无状态格」**（`status_from="fallback"`）。
#   ⭐⭐ 2026-10-31 用户裁决（账本 `A93` 逐字）：
#     「A93 —— 裁：无状态格单列第三态（不计已收口、也不计未收口）；id1/id5 按『补完成证据』处置。」
#   ⇒ ⭐ 「无状态格」**不再是【待用户裁】**：它是**第三态**，既**不计入 `done`**、也**不计入 `open`**，
#     单列 `unknown_no_status_cell`（见 `three_state_counts()`）。
#   ⛔ 但「怎么读状态格里的词」**一个字没变** —— 禁区仍是
#     `_is_done` / `OPEN_MARKS` / `DONE_MARKS` / `_LEAD_OPEN` / `NOT_TODO_MARKS` / `_state_of`。
def _status_index(cells: list[str], hdr_idx: int | None,
                  hdr_n: int | None) -> tuple[int, str]:
    """⭐ 返回 `(状态格列号, 'header' | 'fallback')`。**只定【哪一格】，⛔ 不定词义。**"""
    if hdr_idx is not None and hdr_n == len(cells) and hdr_idx < len(cells):
        return hdr_idx, "header"
    return len(cells) - 1, "fallback"


def _is_done(status: str) -> bool:
    """⚠ **2026-09-24 修：先看首标记，再看旧口径（子串 + DONE 优先）。**

    ## 为什么（实测，2026-09-24）
    旧实现「任一 `DONE_MARKS` 子串命中即 `True`，且**提前 return**」，
    而状态格是**自然语言** ⇒ **格内叙述里**出现的「完」/「已修」
    （如「部分**完**成」「①已修…②待办…」）会把一条**首标记是 `🚧`/`⏳`（进行中/待裁）**的行
    判成**已收口** ⇒ 它从 `--open` 注入清单里【消失】。

    ## 证据（全量测量 + 喂靶）
    ⚠ **下列数字是【当时的实测快照】（总表 410 项时），⛔ 不是当前基线** ——
      当前总表 **418** 项。复跑：`scripts/_verify_open_marks_add5.py`（会把两个口径并排打出来）。
    · **单向**：最小变体（`_LEAD_OPEN` ⇒ 未收口，其余**逐字走旧逻辑**）在 410 条上
      **未收口 187 → 202（+15）**，**15 条全部是 `false-done → open`，零反向**；
    · **302 条**用【文字】写状态的行（`开` / `进行中` / `设计·待排期` …）**完全不受影响**；
    · ⚠ **被藏掉的行里有 `C3` / `C8`**：「⏳ **等用户本人授权**」—— ⚠ **被权限分类器拦下、
      正在等人**的项，正因这个口径从未进入注入清单 —— 这是它最坏的一次副作用。
    · ⛔ **另一条已【被否决】的方案（记录以免重犯）**：把口径整体换成「只读首标记」⇒
      实测 **未收口 65 / 无标记 302** ⇒ **两个方向都是灾难**（算完成则藏掉真项）。
    · ⚠ 这**不是**全局口径变更，是**一个条件**：首标记不在 `_LEAD_OPEN` 时，**行为与旧版逐字相同**。
    · ⛔⛔ **第三条已【被否决】的方案（⭐ 账本 `125`，2026-09-30 量完后记入以免重犯）**：
      把 `OPEN_MARKS` **加上 `⚠`**（即「格内出现警示符就不算完成」）⇒ ⭐ **出处 = 本仓账本 `125` 的复算**
      （方法：猴补丁换常量 · 跑**真** `parse()` · 基线 `total=517 · open=195` ⇒ **`open=223`，delta=+28**）✓
      ⚠⚠ **归因订正（2026-09-30 02:2x 定期自查）**：⭐ **上面这组数是【账本 `125` 记的】，⛔ 不是本笔复跑的** ——
      ⚠ 本笔**当轮把它写成了「实测」**（那会让读者以为是我测的）⇒ ⭐ 已改成标明出处 ✓
      ⚠ **且本条自己就对这组数标了未核**：⭐ 账本原文写「移动头条数 **226**」而它自己复算是 **+28**
      ⇒ ⭐ **两个数并存、成因未核** ✓ ⇒ ⚠ **要用它请先复跑那个猴补丁脚本** ✓
      ⚠ **单向**（28 条 `false-done → open`，**零**反向）⇒ ⚠ **而翻出来的 28 条大半是【记录/说明型】**
      （「⚠ 接受长期无值」·「⚠ …不能当兜底」·「⚠ 总账 `#32` 已记 ⇒ 不是孤儿」）
      ⇒ ⭐ **翻出来就是把【非待办】灌进未收口** ⇒ ⛔ **否决** ✓
      ⚠ **口径照实摆两个数**（⛔ 不宣布谁对）：账本 `125` 原文写「改它会整体移动头条数 **226**」，
      而本笔实测是 **+28** ⇒ ⚠ **可能是另一个变体或另一套口径**（⛔ **未核**它怎么算的）✓
      ⇒ ⭐⭐ **结论（`125` 的处置）= 保留现状 + 本条【已知边界】而不是待办**：
      ⭐ **子串匹配会让「正文写着『仍留』」的行被判完成**（⚠ 与「状态列说开但正文已完」是**相反方向**，
      那条使未收口**偏高**、这条使它**偏低**）⇒ ⚠ **净方向未知** ⇒ ⭐ **两个候选各走一个极端，故不改** ✓
    """
    if not (status or "").strip():
        # ⚠ 2026-09-24 补：**默认拒绝** —— 无信息 ≠ 已完成。
        #   旧版对【空状态格】返回 True（`not any(... in '' ...)` = `not False` = True）
        #   ⇒ 任何**缺状态格的行会被静默算成已收口**。
        #   ⚠ 实测（2026-09-24）：**当前 410 条里 0 条空状态格** ⇒ 本行**今日零行为变更**；
        #   它是**潜伏洞**（准则20：要区分「它不存在」与「它存在但被一个默认值挡住」），
        #   ⭐ 由 `_is_done` 的双向喂靶第 10 例抓出。
        return False
    if _lead_mark(status) in _LEAD_OPEN:
        return False
    # ⚠ 2026-09-25：**「不是待办」不进未收口**（⛔ 语义上**不是**「做完了」，见 `NOT_TODO_MARKS` 的注释）。
    #   ⛔ 只认首标记 —— 故「格内提到 `🧊`」**不会**翻状态（防那次「单字『完』翻 6 条」的同族事故）。
    if _lead_mark(status) in NOT_TODO_MARKS:
        return True
    # ⚠⚠ **2026-09-26 修（用户裁决「修④保⑤」）**：原为
    #   `if any(m in status for m in DONE_MARKS): return True` —— ⭐ **扫【全文】**，
    #   于是**格内叙述**里的一个「完」字就能把一条首标记是 `⏳` 的行判成已收口
    #   （⚠ 本 docstring 自己把这机制记为「最坏的一次副作用」，实例 = `C3`/`C8`「⏳ 等用户本人授权」被藏掉）。
    #   ⭐ 上一行 `:148` 的注释其实**已经说过**「⛔ 只认首标记」，⛔ 但**规则④没照它做**。
    # ⇒ **收窄为「只在【首标记】上判」**，与紧邻的规则②③ 同构（`_lead_mark(...) in ...`）。
    #
    # ⭐ **影响面（在临时副本上实测量得，⛔ 非推断）**：
    #   · 未收口 **195 → 199**（**+4**）—— ⭐ 只把【格内叙述命中】的 4 项放回未收口。
    #   · 反向对照：若**整条删掉**规则④ ⇒ **269**（+74）⚠ —— ⭐ 即 74 里只有 4 项是叙述命中，
    #     另 70 项命中的是**开头**（那些本就该算已收口）⇒ ⛔ **不是删掉它，是收窄它**。
    #   · ⭐ **无损性实测**：`DONE_MARKS` 五词中作为【首标记】出现过的是 `✅` **150 次**
    #     与 `完` **1 次**；而 `已修` / `已收口` / `划掉` **各 0 次**
    #     ⇒ **它们的唯一用法就是子串** ⇒ 收窄它们**零损失** ✓
    #   · ⛔ **未动规则⑤**（下一行 `OPEN_MARKS` 那条）—— 实测把它改成「只看开头」会让
    #     **36 项真项**从未收口翻成已收口（⚠ 其中 9 项是刚被独立分类判为「仍开/不确定」的 `U` 系列）
    #     ⇒ ⭐ 那正是本 docstring 记的「**纯首标记 ⇒ 两个方向都是灾难**」。
    if _lead_mark(status) in DONE_MARKS:
        return True
    return not any(m in status for m in OPEN_MARKS)


# ⚠ 2026-09-24 【三值】：`_is_done` 是**二值**，而它的规则 3（既不命中 DONE 也不命中 OPEN ⇒ True）
#   把**格内根本没有标记**的条目**一律兜成「已收口」**。实测后果（2026-09-24）：
#   ・全表 `NEITHER` = **152 条**；
#   ・用户台账 A 类里那 **29 个"100% 收口"的小节 / 144 项**，用**首标记口径**复核
#     得 **0 节真收口** —— 它们"收口"是**规则 3 兜的，⛔ 不是事实**（⛔ 差点据此归档 676 行）。
#   ⚠ 而**另一个方向的偏同时存在**（`_body_done_ids` 的 docstring `:187-197` 逐字）：
#     「状态列永远停在『开』⇒ **未收口数系统性偏高**」 ⇒ **两个相反方向的偏混在一起，净方向未知**。
#   ⇒ ⭐ 所以**处置照抄本项目自己选过的策略**（`_body_done_ids`：**报出来让人看，⛔ 不自动改**）：
#     **`_is_done` 保持不变（⛔ 不动判决数）**，另**单列** `unknown` 的条数 ⇒ 既不藏、也不把噪数搅进决策数。
STATE_DONE, STATE_OPEN, STATE_UNKNOWN = "done", "open", "unknown"
# ⚠ 2026-09-25 加第四值：**不是待办**（记录 / 已裁决）—— 与「做完了」分开报，
#   否则 `✅` 又要一符二义（准则「状态符号一义」）。⛔ 它**不进**未收口，也**不算**「已做」。
STATE_NOT_TODO = "not_todo"


def _state_of(status: str) -> str:
    """**四值**：`done` / `open` / `not_todo` / `unknown`。⚠ `unknown` = 格内**没有任何标记**（含空格）。

    ⚠ 2026-09-25 订正：原文写「⛔ 本函数**不改变任何判决** —— `_is_done` 一字未动」——
    **那句已不成立**：同日为 D12 批加了 `NOT_TODO_MARKS`，`_is_done` 也加了同一条【只认首标记】的判断
    （两处口径必须一致，否则「状态」与「判决」会各说各话）。
    """
    if not (status or "").strip():
        return STATE_UNKNOWN
    if _lead_mark(status) in _LEAD_OPEN:
        return STATE_OPEN
    # ⚠ 排在 `DONE_MARKS` **之前**：登记标记优先于「做完」（同一格不会两者兼具，但顺序要定死）
    if _lead_mark(status) in NOT_TODO_MARKS:
        return STATE_NOT_TODO
    # ⭐ 2026-09-27 修：原为 `any(m in status for m in DONE_MARKS)`（**扫全文**），
    #   ⛔ 而 `_is_done`(`:168`) 早在 09-26 就收窄成 `_lead_mark(status) in DONE_MARKS`
    #   ⇒ ⭐ **本函数违反了自己 docstring 的「两处口径必须一致，否则「状态」与「判决」会各说各话」**。
    #   ⚠ 实测分歧：全表 **40 条**是 `_is_done=False` 而 `_state_of='done'`（⚠ 典型形状：
    #   格内正文里出现「已修/已收口」这类**子串**，而**首标记**是 `⏳`/`开`/无）。
    #   ⇒ 改成与 `_is_done` 同口径 ✓（⚠ 只影响 `state_of` 这个**报告值**；
    #     「未收口」数由 `_is_done` 驱动（`:276`/`:288`），**不受影响** —— 已实测 184 → 184）。
    #   ⚠ 副作用（**有意**）：`_ledger_edit.py:240` 的 `--expect` 走本函数 ⇒ 它从此按**首标记**判，
    #     与账本的裁决口径一致 ✓。
    if _lead_mark(status) in DONE_MARKS:
        return STATE_DONE
    if any(m in status for m in OPEN_MARKS):
        return STATE_OPEN
    return STATE_UNKNOWN


# ⭐⭐ 2026-10-31 用户裁决（账本 `A93`，逐字）：
#   「A93 —— 裁：无状态格单列第三态（不计已收口、也不计未收口）；id1/id5 按『补完成证据』处置。」
#   ⇒ 「无状态格」= `parse()` 里 `status_from == "fallback"` 的那些（回退旧规则读末格的行）。
#   ⇒ 它们是**第三态**：既**不计入** `done`，也**不计入** `open`，单列 `unknown_no_status_cell`。
#   ⛔ 禁区**一个字未动**：`_is_done` / `OPEN_MARKS` / `DONE_MARKS` / `_LEAD_OPEN` /
#      `NOT_TODO_MARKS` / `_state_of` —— 本次只动**聚合计数与显示**，⛔ 不动**判决词义**。
#   ⚠ 与四值 `_state_of` 的 `unknown`（格内**没有任何标记**）是**两个量**，⛔ 勿相减
#     （前者今天 = 132 条 fallback，后者 = 128 条「格内无标记」；两者来源不同）。
def _is_third_state(item: dict) -> bool:
    """⭐ 这条是不是「无状态格」（第三态）？ —— 判据**只有** `status_from == "fallback"`。

    ⚠ 刻意**不**复用 `done` / `_state_of`：第三态说的是「**哪一格被读了**」，⛔ 不是「读了什么词」。
    """
    return item.get("status_from") == "fallback"


def is_open_item(item: dict) -> bool:
    """⭐⭐ **未收口的唯一判据**（与 `parse()['open']` 同一把尺子）：不是第三态 且 不 done。

    ⚠ 2026-10-31 新增（`A93` 落地后的**接线**那一半）：用户裁决把 132 条无状态格单列第三态，
    `parse()['open']` 因此**扣掉**了 fallback；而全仓有 6 处消费方自己写了 `if not it["done"]`
    ⇒ 它们的「未收口」会比权威**多出 12~13 条**，且两处（`triage_open_items` / `backlog_auth_unlock_probe`）
    会直接**变红**。⇒ ⭐ 判据只留这一个定义，消费方一律 `is_open_item(it)`，⛔ 不许再手写 `not it["done"]`。
    ⚠ 第三态仍需**被看见**：它们在 `parse()['unknown_no_status_cell']` 与 `--open` 列表里以 `❓` 列出，
    ⛔ 不是从报表里消失。
    """
    return (not _is_third_state(item)) and not item.get("done")


def three_state_counts(items: list[dict]) -> dict:
    """⭐ 把条目分成 **done / open / 无状态格（第三态）** 三桶，并给出覆盖闭合结果。

    ⚠ 两条断言可**双向**证伪（见 `tests/test_backlog_status_parser.py`）：
      · `done + open + unknown_no_status_cell == total` —— 第三态若被**漏计**（两边都不算 ⇒ 和偏小）
        或**重复计**（同时算进 done/open ⇒ 和偏大），**两个方向都会红**；
      · `unknown_no_status_cell` 必须等于**独立**数出来的 fallback 数（两份尺子）。

    ⛔ 本函数**不读也不改**任何状态词义：`done` 直接取条目上已有的 `_is_done` 结果。
    """
    third = sum(1 for i in items if _is_third_state(i))
    done = sum(1 for i in items if (not _is_third_state(i)) and i.get("done"))
    open_ = sum(1 for i in items if (not _is_third_state(i)) and not i.get("done"))
    return {"total": len(items), "done": done, "open": open_,
            "unknown_no_status_cell": third,
            "closure_ok": done + open_ + third == len(items)}


def parse() -> dict:
    if not BACKLOG.exists():
        return {"error": f"总账不存在: {BACKLOG}", "sections": []}
    lines = BACKLOG.read_text(encoding="utf-8", errors="replace").splitlines()

    sections: list[dict] = []
    cur_sec = None
    in_a_block = False
    # ⚠ 2026-10-08（`A93`）：当前**表头点名**的状态列号 / 表头格数。⚠ 换节必须**清空**
    #   （否则新节的头几行会**继承上一张表**的列号）—— 三个 `continue` 分支各自清一次。
    hdr_status_idx: int | None = None
    hdr_n: int | None = None
    n_fallback = 0

    for _li, ln in enumerate(lines):
        s = ln.rstrip()
        if s.startswith("## 🚧 活动挂起项"):
            in_a_block = True
            cur_sec = {"title": "🚧 活动挂起项", "items": []}
            sections.append(cur_sec)
            hdr_status_idx, hdr_n = None, None
            continue
        if s.startswith("## ") and not s.startswith("## 🚧"):
            in_a_block = False
            # 09-17 修: 原版置 `cur_sec = None` ⇒ **`## ` 级标题下的表格(无 `### ` 子节)整段丢失**
            # —— 我新加的「十四、新增编号」8 行就没被收录。改为**为 `## ` 也建一个节**,
            # 使「标题下直接放表」的章节也能被扫到(总账里这种写法很多)。
            cur_sec = {"title": _clean(s[3:]), "items": []}
            sections.append(cur_sec)
            hdr_status_idx, hdr_n = None, None
            continue
        if s.startswith("### "):
            # 无条件建新节 —— 此前写 `and cur_sec is not None`, 而 `## ` 刚把 cur_sec 置 None,
            # 导致每个 `## ` 之后的**第一个 `### ` 子节永远建不出来**(编号总表的 P0/P1/P2 全丢)。
            cur_sec = {"title": _clean(s[4:]), "items": []}
            sections.append(cur_sec)
            hdr_status_idx, hdr_n = None, None
            continue

        cells = _cells(s)
        if not cells:
            continue
        # 分隔行
        if _is_sep(cells):
            continue
        # 表头
        # ⚠ 2026-10-08（`A93`）：**原判据一字未动**（`cells[0] in (...) ⇒ continue`），
        #   另外**只记**「本表有没有点名状态列」——⛔ 不改任何一行数据的判决。
        #   ⭐ 表头的 markdown 定义 = 「**下一行是分隔行**」⇒ 用它兜住 `cells[0]` 不在元组里的表头
        #     （如 `| 编号 | 项 | 状态 |`）。⚠ 这类行**今天本来就被下面两条 regex 丢弃**，
        #     所以给它们记列号**不新增/不丢失任何条目**。
        # ⚠ 2026-10-31（`A136`）：判据抽到 `_is_header_row` / `_header_status_col` ——
        #   ⛔ **不再内联**。理由：`_ledger_edit._guards()` 也要用同一套 ⇒ 两份副本必漂移。
        _is_hdr_first = cells[0] in _HDR_FIRST
        _next_sep = _li + 1 < len(lines) and _is_sep(_cells(lines[_li + 1]))
        if _is_hdr_first or _next_sep:
            hdr_status_idx = _header_status_col(cells)
            hdr_n = len(cells)
            if _is_hdr_first:
                continue

        if in_a_block:
            # ⚠ 09-19 修（**静默丢弃**，与 work-style-silent-drop-confident-total 同族）：
            #   原写 `~~?\*?\*?([A-Z]\d+)\*?\*?~~?` —— `~~?` 展开是「**必须**有 1 或 2 个 `~`」，
            #   即**只匹配被划掉的行**。而本块的约定是「**完成一项就划掉**」
            #   ⇒ 正则恰好只命中**已完成的**，**所有在盘面项一个都进不来**。
            #   实测（09-19 12:4x，`scripts/_selfproof_mech_fixes.py` 可复跑）：
            #   本块只解析出 A1/A4/A5/A6 四项，`未收口 0/4`
            #   —— 四个全是 `~~...~~` 已划掉的 ⇒ 该块对 SessionStart 注入**贡献 0**，
            #   而全部 13 项里 6 项真未收口（A3/A9-A13）。这正是本脚本**存在理由**里
            #   写着的那个失败（「反复遗漏 A2/E1/D1/B1」）在机制内部复发。
            #   修法：`~~?` → `~{0,2}`（**0/1/2 个 `~` 都算**），与 `\*?\*?` 口径对称。
            # ⚠ **已知副作用（不自行裁定语义，交用户）**：本块 A7/A8 的状态是 `✅ **已授权**`。
            #   本块之外的口径 `_is_done` 把 `✅` 记在 `DONE_MARKS` 里 ⇒ 修完正则后
            #   **A7/A8 会被判成「已完成」而从 `--open` 里消失**。
            #   但「**已授权 ≠ 已完成**」—— 已授权只是拿到许可，工作尚未做。
            #   ⇒ 本处**只修正则，不动 `DONE_MARKS`**（改 DONE_MARKS 会影响本文件
            #     全部其它章节的状态判定，属于全局口径变更，需单独裁决）。
            m = re.match(r"^(✅|⏳|⛔|🚧)?\s*~{0,2}\*?\*?([A-Z]\d+)\*?\*?~{0,2}", cells[0])
            if not m:
                continue
            # ⚠ 2026-10-08（`A93`）：原为 `cells[-1]`。改走 `_status_index` ——
            #   表头点名了状态列且行宽匹配 ⇒ 取**那一列**；否则**逐字回退** `cells[-1]`。
            _si, _src = _status_index(cells, hdr_status_idx, hdr_n)
            if _src == "fallback":
                n_fallback += 1
            status = cells[_si] if len(cells) > 1 else ""
            # ⚠ 2026-10-08（`A93`）：**旧口径读作「状态」的那一格**（末格），只在**它与新状态格不同**时记。
            #   ⭐ 让消费者（如 `tests/test_closed_rows_have_evidence.py` 的「格内无锚点」）
            #     能看见这一行的**证据格** —— 否则「改的是哪一格」这件事会被下游**看成一个新缺陷**。
            #   ⚠ 不变式：`evidence` 非空的条数 **==** 「旧口径与新口径不一致」的条数（可独立复核）。
            evidence = cells[-1] if _si != len(cells) - 1 else ""
            desc = cells[1] if len(cells) > 2 else ""
            trigger = cells[2] if len(cells) > 3 else ""
            cur_sec["items"].append({
                "id": m.group(2), "desc": _clean(desc)[:110],
                "trigger": _clean(trigger)[:40], "status": _clean(status),
                "done": _is_done(status), "kind": "A", "status_from": _src,
                "evidence": _clean(evidence),
            })
        # ⚠ cells[0] 可能是 `**#139**`（新表用 `**` 加粗）⇒ 必须**先剥 markdown 再匹配**,
        # 否则整张表静默丢失（现有表恰好是裸 `| 1 |` 才没暴露这个洞）。
        elif cur_sec is not None and re.match(r"^#?[A-Z]?\d+$", _clean(cells[0])):
            # ⚠ 2026-10-08（`A93`）：同上。⚠ 回退支路**保持原写法**（裸 `cells[-1]`，无 `len>1` 守卫）
            #   ⇒ 在回退的那 100% 路径上，本函数产出的 `status` **逐字节**与改动前相同。
            _si, _src = _status_index(cells, hdr_status_idx, hdr_n)
            if _src == "fallback":
                n_fallback += 1
            status = cells[_si]
            evidence = cells[-1] if _si != len(cells) - 1 else ""
            desc = cells[1] if len(cells) > 2 else ""
            cur_sec["items"].append({
                # ⚠ id 也要 `_clean` —— 匹配时剥了 markdown 但存的时候没剥,
                # 会让下游看到 `**#139**` 而非 `#139`（本文件自己的测试抓到的）。
                "id": _clean(cells[0]), "desc": _clean(desc)[:110],
                "trigger": "", "status": _clean(status),
                "done": _is_done(status), "kind": "N", "status_from": _src,
                "evidence": _clean(evidence),
            })

    sections = [s for s in sections if s["items"]]
    # ⚠⚠ 2026-09-25：给每条一个【自动动作可用的唯一地址】`uid`（后置 pass，只此一处）。
    #
    # ## 存在理由（实测，2026-09-25）
    # 账本 **493 条 / 399 个不同 id** ⇒ **44 个 id 重号（涉 138 条）**，其中 **15 个「一开一闭」**，
    # 且 **(节, id) 也仍有 5 组重复（涉 10 条）** ⇒ 「这条收口了吗」**没有唯一含义**。
    # 任何「按 id」的自动动作（去重/普查/匹配）都会**静默串味**。
    #
    # ## ⛔ 为什么【不改账本、不加节前缀】
    # 加节前缀会让**所有已写下的引用**（文档 / 提交信息 / 404 个记忆文件）**全部失效**；
    # 改成 `(节,id)` 复合键则要改**每一个消费者**。两者都动到【数据或全链路】。
    # ✅ 本方案**只加不减**：现有拼写一个字节不动，只多出一个**供工具用**的地址。
    #
    # ## ⛔⛔ 它【不是】引用标识符 —— 带出现序 ⇒ 插入一行会让后面的序号漂移
    # **引用请照旧写「节名 + id（+ 正文锚点）」**；`uid` 只用于**同一次运行内**寻址。
    # ⚠ 这是本仓在【不动 schema】约束下能拿到的最好形状，⛔ 不要把它当稳定主键。
    #
    # 实测唯一性：**493/493**（由 `tests/test_backlog_uid_is_unique.py` 守）。
    _seen: dict[tuple[str, str], int] = {}
    for _s in sections:
        for _it in _s["items"]:
            _k = (_s["title"], _it["id"])
            _seen[_k] = _seen.get(_k, 0) + 1
            _it["uid"] = ("%s#%s" % _k if _seen[_k] == 1
                          else "%s#%s.%d" % (_k[0], _k[1], _seen[_k]))
    _items = [i for s in sections for i in s["items"]]
    _three = three_state_counts(_items)
    return {"sections": sections,
            "total": _three["total"],
            # ⭐⭐ 2026-10-31 用户裁决（账本 `A93`）：`done` / `open` **都不计**「无状态格」。
            #   ⚠ 改前 `open` = 全量 `not i["done"]`（把回退行也算了进去）；裁决后把它逐条扣除。
            #   ⛔ 改的只是**聚合口径**——每条的 `done` 仍是 `_is_done(status)` 原值，**一字未动**。
            "open": _three["open"],
            "done": _three["done"],
            "unknown_no_status_cell": _three["unknown_no_status_cell"],
            # ⚠ 向后兼容：`no_status_cell` 是旧名，它走的是**另一条计数路径**
            #   （`parse()` 两个分支里的 `n_fallback += 1`），与上面的 `three_state_counts()`
            #   **互相独立** ⇒ 两个数必须相等（测试会抓它们分歧 = `status_from` 被漏标/改坏）。
            "no_status_cell": n_fallback,
            # ⚠ 下面两个只是**可读性拆解**（它们都落在 `done` 内，⛔ 不参与三态闭合，
            #   否则会把 `not_todo` 重复计一次）：四值 `_state_of` 的两个「非 open」细分。
            "not_todo": sum(1 for i in _items
                            if (not _is_third_state(i))
                            and _state_of(i["status"]) == STATE_NOT_TODO),
            "unknown_status_cell": sum(1 for i in _items
                                       if (not _is_third_state(i))
                                       and _state_of(i["status"]) == STATE_UNKNOWN)}


def _body_done_ids() -> set[str]:
    """**正文里**标了已完成的编号 —— 只用于**报不一致**，**绝不自动改状态**（2026-09-20）。

    ## 存在理由（用户 09-20 实测，我因此**派了已完成的活**）
    `backlog_status` 的「未收口」只读**条目定义处的状态列**。而做完活的人常常只更新
    **正文/执行记录章节**（如「十一、P0 判决级修复执行记录（2026-09-17）」的 `✅ 完` 表），
    **没回头改状态列** ⇒ 状态列永远停在「开」⇒ **未收口数系统性偏高**。
    实测 12 条派工里有 2 条实际已完成（`#111` 标「✅ 完（4 项测试）」、`#109` 标「已改未验」）。
    ⚠ 这个数字被 SessionStart 钩子**每次注入** ⇒ 它污染**每一轮**的判断 ⇒ 属总账自己的 P0 判据。

    ## 为什么只报不改
    正文格式不统一（表格行 / 删除线 / 脚注各有写法）。我 09-20 试图用自制正则做全量普查，
    **失败**（短编号匹配到不相干的行，当天在「口径/抽取」上错了 5 次）。⇒ **报出来让人看**是安全的，
    自动改会误判。根治见记忆 `work-style-status-vs-body-desync`。
    """
    try:
        text = BACKLOG.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return set()
    out: set[str] = set()
    # ⚠ 2026-09-20 首版正则**漏了**：我写成「`**#N**` + 两列 + ✅ 完」，而真实行是**四列**
    #   `| **#109** | 修复 | 验证 | ✅ 完 |`（`**#N**` 本身就是第 1 列）⇒ 返回空集 = **假绿**。
    #   ⇒ 改成 `**#N**` 后跟**任意数量**的列，只要**最后一列**是 `✅ 完`。
    #   （这正是「守卫必须拿已知坏版本喂一遍」的价值 —— 它差点被我当成"没有不一致"。）
    for m in re.finditer(r"^\|\s*\*\*#?(\d+)\*\*\s*\|.*\|\s*✅\s*完\s*\|", text, re.M):
        out.add(m.group(1))
    # 撤回 / 已定案（正文里的加粗编号 + 撤回字样）
    for m in re.finditer(r"\*\*#?(\d+)\*\*[^\n]{0,200}?((?:⛔|❌)\s*已?撤回|已定案)", text):
        out.add(m.group(1))
    return out


def _slice_cmd(argv: list) -> int:
    """⭐ `--slice <片名>` —— **从「片名」一步到「id 清单 + 每条的账本行」**。

    ## 为什么（⚠ 2026-09-29）
    ⭐ 注入块已经给出「**9 片 / 76 条**」的判定式片名，但**从片名到 id 还差一步**
    （⚠ 原话只说「片定义在 `docs/anchor/slices.json`」）⇒ ⭐ 本命令把那一步补上，
    ⚠ 让**可达链从注入开始就是一步**（本仓记忆：可达链必须从注入开始）✓

    ⚠ **找不到就必须响亮**（⛔ 不静默成功）：匹配 0 个 ⇒ 列出**全部可用片名** + rc=2；
      匹配多个 ⇒ 列出候选项 + rc=2（⛔ 不猜）
    """
    sp = BACKLOG.parent / "anchor" / "slices.json"
    if not sp.is_file():
        print("⛔ 找不到 %s ⇒ ⚠ **这不等于「没有片」**，去确认那个路径" % sp, file=sys.stderr)
        return 2
    d = json.loads(sp.read_text(encoding="utf-8"))
    sl = d.get("slices") or []
    i = argv.index("--slice")
    if i + 1 >= len(argv):
        print("⛔ `--slice` 后面要跟片名（⚠ 加引号）"); return 2
    want = argv[i + 1]
    hit = [s for s in sl if want in str(s.get("name", ""))]
    if len(hit) != 1:
        print("⛔ `--slice %r` 命中 %d 片 ⇒ ⚠ **不猜**（⚠ 用更长的片段）" % (want, len(hit)))
        for s in sl:
            print("     %-50s %2d 条" % (str(s.get("name", ""))[:50], len(s.get("ids") or [])))
        return 2
    s = hit[0]
    ids = [str(x) for x in (s.get("ids") or [])]
    print("═" * 72)
    print("片：%s" % s.get("name", ""))
    print("  一次点头要做的**那一个**动作：%s" % s.get("one_action", ""))
    print("  注意力：%s   ·   %d 条   ·   来源：%s" % (s.get("effort", "?"), len(ids),
                                                  d.get("source", "?")))
    print("═" * 72)
    # ⚠ 逐条落到账本行：⛔ 不去装饰后什么都找不到（⛔ 不静默）
    by = {}
    for sec in parse()["sections"]:
        for it in sec["items"]:
            by.setdefault(re.sub(r"[\s*~]", "", str(it["id"])), it)
    missing = []
    for x in ids:
        it = by.get(re.sub(r"[\s*~]", "", x))
        if it is None:
            missing.append(x); continue
        print("  %-6s [%s] %s" % (x, str(it.get("status", ""))[:26], str(it.get("desc", ""))[:96]))
    if missing:
        print("\n  ⛔⛔ **%d 条在本账本里找不到**：%s ⇒ ⚠ **别信这张片表**"
              % (len(missing), ", ".join(missing[:10])))
        return 1
    print("\n  ⭐ %d/%d 条全部落到账本行 ✓" % (len(ids), len(ids)))
    return 0


def main() -> int:
    if "--slice" in sys.argv:
        return _slice_cmd(sys.argv)
    # ⭐ 2026-11-05：`--ledger PATH`（⚠ 不带它时行为与从前**逐字相同**）。
    #   唯一用途 = 让测试能把【同一个解析器】跑在临时账本副本上（准则 32：量到的和写下的
    #   必须是同一函数），⛔ 不是让任何消费方换账本。
    global BACKLOG
    if "--ledger" in sys.argv:
        BACKLOG = Path(sys.argv[sys.argv.index("--ledger") + 1])
    only_open = "--open" in sys.argv
    data = parse()
    if "error" in data:
        print(data["error"])
        return 1

    if "--json" in sys.argv:
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return 0

    print("=" * 78)
    print(f"📋 总账状态机 —— {data['total']} 项 / 已收口 {data['done']} / "
          f"未收口 {data['open']} / 无状态格(第三态) {data['unknown_no_status_cell']}"
          f"   ({BACKLOG.name})")
    # ⚠ 2026-09-24 三值 → 09-25 起是**四值**（`_state_of`）：**单列 `unknown`（格内无标记）**
    #   —— ⛔ **不改上面那行的判决数**。
    #   ⭐ 2026-10-31 订正（账本 `A93` 用户裁决）：**本块与下面那条「无状态格」是两个量，⛔ 勿相减** ——
    #      · 本块 = 四值 `_state_of == unknown`（格内**没有任何标记**）；
    #      · 下面 = `status_from == fallback`（**回退读了末格**）。
    #   ⭐ 用户 2026-10-31 的裁决处理的是**后者**（第三态）；⛔ **不是**本块 ⇒ 本块口径**未变**。
    _unk = [it for s in data["sections"] for it in s["items"]
            if _state_of(str(it.get("status", ""))) == STATE_UNKNOWN]
    _unk_open = [it for it in _unk if not it["done"]]
    if _unk:
        print(f"⚠ 四值 unknown（格内无任何标记）= {len(_unk)} 条"
              f"（其中【按旧判据仍算未收口】的 {len(_unk_open)} 条）")
        print("   ⚠ 这些条目的状态格**没有任何标记** ⇒ 旧判据的规则 3 把它们【一律兜成「已收口」】。")
        print("   ⚠ **另一条已知的偏同时存在**（状态列停在「开」⇒ 系统性偏高，见 `:187-197`）")
        print("      ⇒ **两个相反方向的偏混在一起，净方向未知** —— ⛔ 别把任一个数当真相。")
        print("   ⚠ **本条口径未变**：用户 2026-10-31 裁决（账本 `A93`）处理的是【无状态格】，"
              "⛔ 不是本块。")
    # ⭐⭐ 2026-10-31 用户裁决（账本 `A93`）：**无状态格 = 第三态**，单列，且
    #   **不计入 `done`、也不计入 `open`**（`parse()` 的聚合已按此实现）。
    _hdr_rows = sum(1 for s in data["sections"] for i in s["items"]
                    if i.get("status_from") == "header")
    _fb_rows = sum(1 for s in data["sections"] for i in s["items"]
                   if i.get("status_from") == "fallback")
    _n_items = sum(len(s["items"]) for s in data["sections"])
    _fb_done = sum(1 for s in data["sections"] for i in s["items"]
                   if i.get("status_from") == "fallback" and i["done"])
    print(f"⭐ A93 第三态（用户 2026-10-31 裁决 · 账本 `A93`）：无状态格 = {_fb_rows} 条"
          f" —— 既**不计入 done**、也**不计入 open**，单列。")
    print(f"   状态格定位：按【表头点名的状态列】取 {_hdr_rows} 条 / "
          f"回退旧规则（末格）{_fb_rows} 条（= 无状态格）　共 {_n_items} 条")
    if _hdr_rows + _fb_rows != _n_items:
        print(f"   ⛔⛔ **口径塌了**：{_hdr_rows} + {_fb_rows} ≠ {_n_items} "
              f"⇒ ⚠ **本行不可信**（`status_from` 有第三种值 / 有条目没被标）")
    if _fb_rows == 0 or _hdr_rows == 0:
        print("   ⚠ **有一侧是 0** —— 判据可能塌成常量（⚠ 恒真的检查看不出来），**别当好消息**")
    _closure = data["done"] + data["open"] + data["unknown_no_status_cell"]
    print(f"   覆盖闭合：done {data['done']} + open {data['open']} + "
          f"无状态格 {data['unknown_no_status_cell']} = {_closure}（总项 {_n_items}）"
          + (" ✓" if _closure == _n_items else " ⛔ **不闭合**"))
    if _closure != _n_items:
        print("   ⛔⛔ **覆盖没闭合** ⇒ ⚠ 本行不可信（有态被漏计或重复计）")
    # ⚠ 这条**必须打出来**：第三态里本来有多少条会被旧口径算 done / open ——
    #   裁决是「两样都不计」，但**不是**「它们不存在」，⛔ 不许因此看不见。
    print(f"   ⚠ 其中按旧判据 `_is_done` 本会算 {_fb_done} done / {_fb_rows - _fb_done} open"
          f" ⇒ 裁决后这 {_fb_rows} 条【两样都不计】")
    print("=" * 78)
    for sec in data["sections"]:
        items = [i for i in sec["items"]
                 if (not i["done"]) or _is_third_state(i) or (not only_open)]
        if not items:
            continue
        n_open = sum(1 for i in sec["items"]
                     if (not i["done"]) and not _is_third_state(i))
        print(f"\n【{sec['title']}】 未收口 {n_open}/{len(sec['items'])}")
        for i in items:
            if only_open and i["done"] and not _is_third_state(i):
                continue
            # ⚠ `❓` = 第三态（无状态格）：**列出来**（⛔ 不藏），但**不计入未收口**。
            mark = "❓" if _is_third_state(i) else ("  " if i["done"] else "❗")
            print(f" {mark} {i['id']:<4} [{i['status'][:14]:<14}] {i['desc']}")
    print("\n   ⚠ 标记：`❗` = 未收口 · `❓` = 无状态格（第三态，⛔ 不计入未收口）· 空白 = 已收口")
    # ★ 状态列 ↔ 正文 不一致（2026-09-20 接线；**只报不改**，见 `_body_done_ids`）
    body_done = _body_done_ids()
    # ⚠ 2026-11-01：判据由 `not i["done"]` 换成 `is_open_item` —— 本文件 `:391` 自己写着
    #   「消费方一律 `is_open_item(it)`，⛔ 不许再手写 `not it["done"]`」，而**这里正是**违反它的那一处
    #   （全仓普查：带 fallback 守卫的有 `audit_actions_queue.py:105` 与 `tests/test_closed_rows_have_evidence.py:227`，
    #     唯独本处没有 ⇒ 不是「大家都这么写」，是这一格漏了）。
    #   实伤（当场量）：第三态行 `#6`（`status_from=fallback`）的**状态列从未被读过**，
    #   却被算成「状态列说『开』」⇒ 那条告警**恒假**，而它读起来像一条待办。改后 inconsist 1 → 0。
    #   ⚠ 第三态**仍然被看见**：`--open` 列表里以 `❓` 列出（`:745`-`:746`），⛔ 不是从报表里消失。
    open_ids = {str(i["id"]).lstrip("#") for sec in data["sections"]
                for i in sec["items"] if is_open_item(i)}
    inconsist = sorted(open_ids & body_done,
                       key=lambda x: (0, int(x)) if x.isdigit() else (1, 0))
    if inconsist:
        print()
        print("⚠ " + "=" * 74)
        print(f"⚠ **状态列 ↔ 正文不一致** {len(inconsist)} 条 —— 状态列说「开」，"
              f"但正文/执行记录里已标「✅ 完 / 已撤回」：")
        print(f"    {', '.join('#' + i for i in inconsist)}")
        print("    ⇒ **别据此派工**（我 09-20 就因此派了已完成的活，12 条里 2 条）。")
        print("    ⇒ 逐条核：`grep -n '<编号>' docs/backlog-master-20260917.md`")
        print("    ⇒ 根治见记忆 `work-style-status-vs-body-desync`（正文格式不统一⇒只报不改）")

    print()
    print("=" * 78)
    print("⛔ 硬规矩：任何「收口/完成」结论前，先跑本脚本并贴出输出。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
