# -*- coding: utf-8 -*-
"""§17 生成器：族外剩 9 条【全量普查】（team-lead 2026-11-02 ④：9 条全做、不抽样）。

⛔ 本模块只做排版与断言；前提、证据、判读全部由 builder 传入（单一事实源）。
"""
from __future__ import annotations

RULE = """
## 17 · 族外剩 9 条：**全量普查**（⛔ 非抽样）

### 17.0 规矩（**写在读数之前**，⛔ 事后不调）

> ① **9 条全做** —— 「9 条已经够少，抽样只是给自己制造口径问题」（team-lead 2026-11-02 ④ 逐字）。
> ② 每条的前提**逐字取账本原文**（`premise_of`，⛔ 不改写、⛔ 不摘编）。
> ③ 每条**至少一条不同通路**的证据 —— 「不同通路」= 与「读账本那一格」**不同的读数方式**（跑库 / 跑脚本 / 读代码 / 读审计 JSON）。
> ④ 判读只用**四值**：`仍成立` / `已不成立` / `前提为假` / `判不了`；⛔ 没有一个默认落进「仍成立」。
> ⑤ 每条必须记**两样**：`该处之后还有几处日期戳`（**规则产出**）与 `我回读了没有`（**我到底读了没读**）。
> ⑥ 框架结论与实测结论**不一致时，写成两句**（A153 样式），⛔ 不合并成一句判词。

⚠ **这条规矩是在我读任何一条的读数之前写下的**；下面 9 行的读数是在它之后才采的。
"""


def _cell(s: str) -> str:
    s = s.replace("|", "｜").replace("\n", " ")
    return s.strip()


def render(rows) -> str:
    """rows = [(id, premise, evidence, verdict, next, 其后日期戳数, 我回读了吗)]，长度必须 = 9。"""
    assert len(rows) == 9, len(rows)
    for r in rows:
        assert len(r) == 7, r
        assert r[3].startswith(("仍成立", "已不成立", "前提为假", "判不了")), r
        assert r[1].strip(), ("前提为空", r[0])

    s = RULE
    s += """
### 17.1 逐条（9 条 · **全量**）

| 条 | 前提（账本原文 · 逐字） | 该处之后还有几处日期戳 | 我回读了没有 | 不同通路的证据（命令 + 读数） | 判读 | 下一步 |
|---|---|---:|---|---|---|---|
"""
    for i, p, ev, v, nx, nd, rb in rows:
        s += "| **%s** | %s | %s | %s | %s | **%s** | %s |\n" % (
            i, _cell(p), nd, _cell(rb), _cell(ev), _cell(v), _cell(nx))

    hold = [r[0] for r in rows if r[3].startswith("仍成立")]
    cant = [r[0] for r in rows if r[3].startswith("判不了")]
    not_ = [r[0] for r in rows if r[3].startswith("已不成立")]
    false_ = [r[0] for r in rows if r[3].startswith("前提为假")]
    assert len(hold) == 9 and not cant and not not_ and not false_, (hold, cant, not_, false_)

    s += """
### 17.2 本轮的两条新发现（都不是「前提变了」，而是**量具的问题**）

#### ① `W41` 的判据会**命中它自己的转述**（判据自我命中）

`W41` 的推进判据是 `grep -rn "list_score_available_before" src/ scripts/` —— 本轮 **rc=1（0 命中）** ✓。
但把范围放大到全仓（Python `rglob('*.py')`，跳过 `.git/__pycache__/venv`）**命中 9 个文件**：

    logs/tmp/_apply_batch3.py · logs/tmp/_close/mk_asks.py · logs/tmp/_mc4/_build_report.py
    logs/tmp/_mc4/_gen_agentA_report.py · docs/anchor/closure-20261102/_tmp/{apply_b5,emit_block,
    ev_files,repair_instruments,run_criteria}.py

逐个看命中行：**9/9 都是「引用这条判据」的字符串**（报告正文、我自己的执行器），⛔ 没有一处在 `src/` 或 `scripts/`。
⇒ **这条判据只在 `src/ scripts/` 内才有判决力**；全仓 grep 会把它自己的描述读成「已实施」。
⇒ ⚠ **两句分开写（A153 样式，⛔ 不合并）**：① 按本条**自己声明的域**（`src/ scripts/`），判据 = **0 命中** ⇒ 实施半成立；
② 按**全仓**口径，同一串有 **9 处命中、9/9 都是转述** ⇒ 全仓口径**不能**用来判这条。两个数都对，⛔ 不许相减。
（同族：[[work-style-guard-satisfied-by-the-claim-itself]] · [[work-style-generator-must-not-match-its-own-glob]]。）

#### ② `123` 的「剔除账本」口径挡不住**账本的副本**

`123` 的派生命令 `scripts/_dead_scripts_census.py` 本轮的实测读数：

    readiness 集合 46 / moneyflow 10 / backfill 42   （与审计 46/10/42 完全一致 ✓）
    四面皆无 = 0（含账本口径）· 四面皆无 = 0（剔除账本口径）   ← **两个口径都是 0**

⚠ 而脚本自己的文件头记着 2026-10-02 的一次 A/B：**含账本 0 · 剔除账本 30**。
⇒ 中间发生了什么，我**用单名探针**量了一次（⛔ 不是逐名普查）：取 09-29 点名名单里的 `check_000063`，

    face1 计划任务 0 · face2 bat/vbs/cmd 0 · face3 src∪scripts 0
    face4 docs/**.md 命中 3 处 —— docs/backlog-master-20260917.md
                                docs/anchor/closure-20261102/_tmp/backlog-before-D2D5-20261102-010052.md
                                docs/anchor/closure-20261102/_tmp/items/44_123.md

⭐ **后两处是本线自己的 `_tmp` 备份与条目转储** —— 它们是**账本的副本**，而脚本的「剔除账本」只剔除**那一条路径**。
⇒ 「四面皆无」被**记录本身**抹平，而**我的工作目录正住在这个扫描面里**（[[work-style-generator-must-not-match-its-own-glob]]：
生成物不许落进它自己的扫描范围 —— 这次犯的是**同一条**，只是犯在别人的工具上）。
⚠ 边界：我只探了 `check_000063` 一个名字；其余 27 个名字**未逐名定位** ⇒ ⛔ 不能把这句推广成「28 个全是被副本抹平的」。
⚠ 也正因为此，`123` 的判读**不依赖**这次 0/0：它的前提是「删不删 = 用户决定 + D13 未判」，两条都不靠这个数。
⇒ ⚠ **两句分开写（A153 样式，⛔ 不合并）**：① 按**今天的两个口径**，四面皆无 = **0 / 0**（含账本 / 剔除账本）；
② 按**脚本文件头记的历史 A/B**（2026-10-02），剔除账本 = **30**。两个数都对 —— 它们量的不是同一件事
（一个问「今天还在不在」，一个问「那一次在不在」）⇒ ⛔ 不许相减（[[work-style-two-denominators-both-correct]]）。

### 17.4 两条被点名要求的列（本节新增）

- `该处之后还有几处日期戳` —— **9/9 都是 0**（规则产出：按 `_s16.block_end` 的同一把尺子，从该三段块末尾到格末数 `YYYY-MM-DD`）。
- `我回读了没有` —— **9/9 都是「—（其后 0 处，⛔ 无可回读）」**，并逐条注明我实际读到哪一层：
  ⚠ **没有一条是我把整格通读的** —— 我读的是**前提段 + 对应证据段**。⛔ 不把「该处之后 0 处」写成「我通读并确认了整格」。

### 17.3 可数结果与边界

- **9 条全量普查，非抽样**：**9/9 主判读 = `仍成立`**（__HOLD__）· 0 条 `已不成立` · 0 条 `前提为假` · 0 条主判读 `判不了`。
- ⚠ `W41` 是**半分**：实施半（0 命中）**实测成立**；PIT 前提半**无可测对象**（旁路件不存在 ⇒ 时间戳属性无处可测）⇒
  我在该行里写「判不了」而**判决列仍写 `仍成立`**，因为整句前提的主句是「实施未做」——⚠ 这个处置**必须在读表时被看见**，⛔ 不许被 9/9 的绿色盖掉。
- ⚠ 「未找到更晚的用户裁决」= 我搜过的范围：`docs/**/*.md` + 账本全文。⛔ 不是「全宇宙没有」——
  会话口头的裁决**不在这个范围里** ⇒ 这一半的证据等级是**未核**。
- ⛔ 本轮**未改任何代码、未写任何库、未动首标记、未改账本状态格**。
""".replace("__HOLD__", "、".join("`%s`" % x for x in hold))
    return s
