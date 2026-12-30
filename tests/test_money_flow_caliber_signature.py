# -*- coding: utf-8 -*-
"""`money_flow_daily` **口径签名**回归锁（`#102` / `A97` 的后续）。

## 这个文件守什么（守**类别**，⛔ 不是守形状）

    > `money_flow_daily` 里**同时存着两种口径的行**，而消费者分不出某一行是哪一种。
    > ⇒ 只要「一行属于哪种口径」可判，下游就能把混口径序列**切开**或**显式标注**；
    >   一旦这个判据被改坏（或边界移动后没人重算），**判决就静默错**。

判据的**唯一实现** = `src/data/money_flow.py::money_flow_caliber`
（⛔ 本文件不复制判据 —— 本仓 `work-style-flip-same-caliber`：两份判据必然漂移）。

## 两种口径

| 口径 | 特征 | 窗口（2026-09-26 实测） |
|---|---|---|
| `whole_pct_quantized` | 三列皆整数 ∧ `medium=small=0` ∧ `main=super+large` | `2016-01-01..2026-01-31` **100%** |
| `decimal_pct` | **出现了真实小数**（⇒ 确定不是整百分点） | `2026-02` 起渐进，`2026-05` 后 >99.7% |
| `unknown` | 两种签名都不符 ⇒ **默认拒绝** | —— |

**根因**（逐行读到代码）：`scripts/backfill_money_flow_sina.py::fetch_history`
逐字 `main = _f(d.get("ratioamount")) * 100.0`，而 `_f = round(float(v), 2)`
—— ⚠ **先 2 位小数舍入、再 ×100** ⇒ 结果恒为 **1.0 的整数倍**（整百分点量化）。
同处 `large = round(main - super_large, 2)`、`medium = small = 0.0`
⇒ 三条结构特征同时出现，正是本判据。

## ⛔ 本文件同时把一条【已被推翻的读法】钉在墙上

账本 `A97`/`#102` 曾把 `main_net = ±1.0` 的 ~47 万行读成「**100 倍错值**」，
依据是「邻域 8 个 0.01 格各 ~350，而 `±1.0` 有 ~23 万」。
⚠ **盲区：只量了 `±1.0` 一格** —— 实测 **`±2.0` 也是 ~23 万**
（`2.0` = 227,058 · `-2.0` = 241,626）。若真是「raw `±1` 被原样放过」，
`±2.0` **不可能同样高**。⇒ 真相 = **整个窗口都是整百分点**，`±1.0` 就是「1 个百分点」。

`KNOWN_BAD` 里那两条坏判据就是这条错读法的两种写法，**它们必须被本文件判错**。

## 双向自证（缺一不可）

1. **正向**：契约表逐条判对（含 `±2.0`、含真 `0.01%`）。
2. ⭐ **反向（准则 10）**：把**已知坏**的判据喂**同一张表** ⇒ 必须 FAIL，
   且**打印**它错在哪几条（⛔ 不是「我 grep 了」）。
3. **默认拒绝**：判不了的一律 `unknown`（⛔ 不许猜一个最像的）。
4. **边界不许腐烂**：`MONEY_FLOW_CALIBER_LEGACY_LAST_CLEAN_DATE` 是**实测快照**，
   下面那条 DB 测试按该常量抽日期复核 ⇒ 常量过期即变红（⛔ 不靠人记得重算）。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.data import money_flow as M

DB_RO_URI = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

LEGACY = M.MONEY_FLOW_CALIBER_LEGACY
DECIMAL = M.MONEY_FLOW_CALIBER_DECIMAL
UNKNOWN = M.MONEY_FLOW_CALIBER_UNKNOWN
MISSING = M.MONEY_FLOW_CALIBER_MISSING          # 2026-10-07 新增
EXOTIC = M.MONEY_FLOW_CALIBER_EXOTIC            # 2026-10-07 新增


# ── 契约表（行 = (main_net, super_large, large, medium, small, 期望口径)）──────
# ⚠ 前 5 条是**生产库原始样本**（2026-09-26 只读读出，⛔ 不是构造的）。
CALIBER_TABLE = [
    # —— whole_pct_quantized：2016-01-04 的真实行 ——
    ((1.0, 28.0, -27.0, 0.0, 0.0), LEGACY),    # 000736：main = super + large
    ((1.0, 0.0, 1.0, 0.0, 0.0), LEGACY),       # 000801
    ((1.0, 10.0, -9.0, 0.0, 0.0), LEGACY),     # 000952
    ((-2.0, 4.0, -6.0, 0.0, 0.0), LEGACY),     # 000025
    ((0.0, 0.0, 0.0, 0.0, 0.0), LEGACY),       # 全零行同样符合签名
    # ⭐ **`±2.0` 也是 LEGACY** —— 这正是「±1.0 是 100 倍错值」那条读法的反例
    ((2.0, 1.0, 1.0, 0.0, 0.0), LEGACY),
    ((-2.0, -1.0, -1.0, 0.0, 0.0), LEGACY),
    # —— decimal_pct：出现真实小数 ⇒ 确定不是整百分点 ——
    ((1.37, 0.5, 0.87, 0.0, 0.0), DECIMAL),
    ((1.0, 0.5, 0.5, 0.0, 0.0), DECIMAL),      # ⭐ main 是整数, 但 super 带小数
    ((0.01, 0.0, 0.01, 0.0, 0.0), DECIMAL),    # ⭐ **真 0.01% 长这样**（⛔ 不是 1.0）
    ((2.0, 1.0, 0.5, 0.0, 0.0), DECIMAL),      # large 带小数
    # —— exotic：主力三列 0、中/小非 0（2026-10-07 用户逐字定义的外延）——
    ((0.0, 0.0, 0.0, 3.0, 4.0), EXOTIC),       # 全整数，正是那个形状
    ((0.0, 0.0, 0.0, 3.5, 4.2), EXOTIC),       # ⭐ 同形状但【带小数】⇒ 证明 EXOTIC 排在 DECIMAL 之前
    # —— missing：五值里有缺值（2026-10-07 新增；⛔ 与下面的 unknown 是【两件事】）——
    ((None, 0.0, 0.0, 0.0, 0.0), MISSING),     # 「没值」—— SQLite NULL 经 sqlite3 直读
    # —— unknown：**默认拒绝**，⛔ 不猜 ——
    ((2.0, 1.0, 1.0, 1.0, -1.0), UNKNOWN),     # 全整数但 medium≠0 ⇒ 两种签名都不符
    ((2.0, 2.0, 2.0, 0.0, 0.0), UNKNOWN),      # 全整数但 main ≠ super+large
    (("abc", 0.0, 0.0, 0.0, 0.0), UNKNOWN),    # ⭐「我传错了」—— ⛔ 不是「数据缺了」，见下条
]


#: ⭐ `MISSING` 的**第二条读通路**：`pandas.read_sql_query` 把 NULL 给成 `np.float64(nan)`
#: （2026-10-07 实测，`trainer.py:393` 逐字读法 dtype=float64）⇒ ⛔ 只喂 `None`
#: 就证明不了「真实消费通路上也会判 MISSING」。
def test_missing_fires_on_the_pandas_read_path_too():
    """⭐ 两条读通路各喂一次 —— 只测 `None` 的那半是**假保证**（准则 09：接线≠生效）。"""
    import numpy as np
    assert M.money_flow_caliber(np.float64("nan"), 0.0, 0.0, 0.0, 0.0) == MISSING
    assert M.money_flow_caliber(float("nan"), 0.0, 0.0, 0.0, 0.0) == MISSING
    # ⛔ 反向：0 是【一个值】，不许被当成缺值
    assert M.money_flow_caliber(0, 0, 0, 0, 0) != MISSING
    # ⛔ 反向：「传错了」不许被当成「没值」
    assert M.money_flow_caliber("abc", 0, 0, 0, 0) == UNKNOWN


def test_caliber_enumeration_is_pinned_by_name():
    """⭐ **反向断言**：新口径枚举（⛔ 不是「喂数据看会不会红」）。

    上面那条契约表只能证明「**已经在表里的**值判对了」——
    ⚠ 若有人新增第 6 个口径常量而表里恰好没这种行，**上面全绿而枚举已经漂了**。
    ⇒ 本条直接钉**名字**：任何 `MONEY_FLOW_CALIBER_*`（非 `_DATE` 后缀）的增删都变红。
    """
    import re
    names = {n for n in vars(M)
             if re.fullmatch(r"MONEY_FLOW_CALIBER_[A-Z][A-Z0-9_]*", n)
             and not n.endswith("_DATE")}
    assert names == {
        "MONEY_FLOW_CALIBER_LEGACY", "MONEY_FLOW_CALIBER_DECIMAL",
        "MONEY_FLOW_CALIBER_MISSING", "MONEY_FLOW_CALIBER_EXOTIC",
        "MONEY_FLOW_CALIBER_UNKNOWN",
    }, ("⛔ 口径枚举变了（现有 %r）⇒ 上面那张契约表 + `A97` 的处方都要跟着重写"
        "（⛔ 不许静默通过）" % sorted(names))
    assert {getattr(M, n) for n in names} == {LEGACY, DECIMAL, MISSING, EXOTIC, UNKNOWN}, (
        "⛔ 有一个常量的【值】与其余重复或对不上 ⇒ 枚举被写坏了")


def _bad_integer_only(main_net, super_large, large, medium, small):
    """坏判据①「只要三列是整数就算整百分点」—— ⛔ 不看 `medium`/不验 `main=super+large`。"""
    try:
        vals = [float(x) for x in (main_net, super_large, large)]
    except (TypeError, ValueError):
        return UNKNOWN
    if all(abs(v - round(v)) < 1e-9 for v in vals):
        return LEGACY
    return DECIMAL


def _bad_pm1_is_100x(main_net, super_large, large, medium, small):
    """坏判据②「`main_net == ±1.0` ⇒ 它是 100 倍错值」—— 被推翻的那条读法。

    ⛔ 它把「1 个百分点」误读成「被打错的两个百分点」；且**对 `±2.0` 完全失明**
    （准则 18：照你见过的那一次失败造的守卫，只在那个方向上有效）。
    """
    try:
        v = float(main_net)
    except (TypeError, ValueError):
        return UNKNOWN
    if abs(abs(v) - 1.0) < 1e-9:
        return "SUSPECT_100X"
    return LEGACY


def _bad_three_state(main_net, super_large, large, medium, small):
    """坏判据③「**改动 2 之前的那一版**」（2026-10-07 从 `git show HEAD:src/data/money_flow.py` 抄下）。

    ⭐ 它**不是**「想想会怎样」，是我上一版的**逐字实现** ——
    ⚠ 用它喂同一张契约表，就是要证明：新增的 `MISSING`/`EXOTIC` 两态**真的被守住**，
    ⛔ 而不是「表里加了两行、恰好没人判错」。
    """
    try:
        m = float(main_net)
        s = float(super_large)
        lg = float(large)
        md = float(medium)
        sm = float(small)
    except (TypeError, ValueError):
        return UNKNOWN

    def _is_int(x):
        return abs(x - round(x)) < 1e-9

    ints = _is_int(m) and _is_int(s) and _is_int(lg)
    zero_ms = abs(md) < 1e-9 and abs(sm) < 1e-9
    additive = abs(m - (s + lg)) < 1e-9
    if ints and zero_ms and additive:
        return LEGACY
    if not ints:
        return DECIMAL
    return UNKNOWN


KNOWN_BAD = [
    ("三列皆整数即判 LEGACY（不看 medium / 不验 main=super+large）", _bad_integer_only),
    ("main_net == ±1.0 即判 100 倍错值（A97 的旧读法）", _bad_pm1_is_100x),
    ("改动 2 之前的三态版（无 MISSING / 无 EXOTIC）", _bad_three_state),
]


# ── ① 正向：契约表逐条判对 ────────────────────────────────────────────
def _table_ids():
    """⭐ 用例 id 由**期望值自己**派生（`口径-N`）—— ⛔ 不手写 `range(7)+range(4)+...`：
    手写的份数会在增删样本时**静默错位**（本仓准则：两份手打副本必然分叉）。"""
    per, out = {}, []
    for _, exp in CALIBER_TABLE:
        out.append("%s-%d" % (exp, per.get(exp, 0)))
        per[exp] = per.get(exp, 0) + 1
    return out


@pytest.mark.parametrize("row,expect", CALIBER_TABLE, ids=_table_ids())
def test_caliber_contract_table(row, expect):
    got = M.money_flow_caliber(*row)
    assert got == expect, "行 %r 期望 %s，实测 %s" % (row, expect, got)


# ── ② ⭐ 自证：已知坏的判据喂同一张表 ⇒ 必须错 ─────────────────────────
@pytest.mark.parametrize("name,bad", KNOWN_BAD, ids=["integer-only", "pm1-100x", "three-state"])
def test_known_bad_criterion_is_rejected(name, bad, capsys):
    """⚠ 若这条**不成立**，说明本文件分辨不出好判据与坏判据 ⇒ 上面的契约表等于没在守。"""
    wrong = [(row, exp, bad(*row)) for row, exp in CALIBER_TABLE if bad(*row) != exp]
    with capsys.disabled():
        print("\n[自证] 坏判据「%s」在契约表上判错 %d / %d 条：" % (name, len(wrong), len(CALIBER_TABLE)))
        for row, exp, got in wrong:
            print("       行 %-32r 期望 %-20s 坏判据给 %s" % (row, exp, got))
    assert wrong, ("⚠ 坏判据「%s」在契约表上【一条都没判错】⇒ 本文件分辨不出好坏（自证失败）" % name)


def test_bad_integer_only_is_blind_to_medium():
    """⭐ 指名坏判据①的**具体盲区**：它分不出「整百分点行」与「恰好凑成整数的东财行」。"""
    row = (2.0, 1.0, 1.0, 1.0, -1.0)          # medium/small 非 0 ⇒ 正确口径是 UNKNOWN
    assert M.money_flow_caliber(*row) == UNKNOWN
    assert _bad_integer_only(*row) == LEGACY, "⚠ 坏判据①在这条上没盲 ⇒ 换一条样本重挑"


def test_bad_pm1_reading_is_blind_to_pm2_and_to_legit_pm1():
    """⭐ 指名旧读法（A97）的**两个**盲区（准则 18：单向守卫）。

    ① 它对 `±2.0` **完全失明**（`±2.0` 与 `±1.0` 同样高，实测各 ~23 万行）；
    ② 它把**合法的**整百分点 `±1.0` 一律当错值 —— 而 `±1.0` 就是「1 个百分点」。
    """
    pm2 = (2.0, 1.0, 1.0, 0.0, 0.0)
    pm1 = (1.0, 28.0, -27.0, 0.0, 0.0)
    assert M.money_flow_caliber(*pm2) == LEGACY
    assert M.money_flow_caliber(*pm1) == LEGACY
    assert _bad_pm1_is_100x(*pm2) == LEGACY, "⚠ 对 ±2.0 失明 ⇒ 旧读法看不见这一格"
    assert _bad_pm1_is_100x(*pm1) == "SUSPECT_100X", "⚠ 它把合法的 ±1.0 当错值"


# ── ③ 默认拒绝：判不了的一律 unknown，⛔ 不猜 ─────────────────────────
def test_ambiguous_rows_are_refused_not_guessed():
    """⚠ 一个「猜一个最像的」判据比没有判据更坏（本仓准则）。"""
    assert M.money_flow_caliber(2.0, 2.0, 2.0, 0.0, 0.0) == UNKNOWN   # main ≠ super+large
    assert M.money_flow_caliber(2.0, 1.0, 1.0, 1.0, -1.0) == UNKNOWN  # medium 非 0
    assert M.money_flow_caliber(1.0, 1.0, 0.0, 0.0, 0.001) == UNKNOWN  # small 非 0


# ── ④ 边界不许腐烂：常量是实测快照 ⇒ 按它抽日期复核 ────────────────────
def _db_available() -> bool:
    return Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db").exists()


def _legacy_rate_on(conn, date: str):
    rows = conn.execute(
        "SELECT main_net, super_large, large, medium, small FROM money_flow_daily "
        "WHERE date=?", (date,)).fetchall()
    if not rows:
        return None
    n_legacy = sum(1 for r in rows if M.money_flow_caliber(*r) == LEGACY)
    return n_legacy, len(rows)


@pytest.mark.skipif(not _db_available(), reason="生产库不在本机(只读复核对不上时就跳过)")
def test_era_boundary_constant_still_holds():
    """⭐ `MONEY_FLOW_CALIBER_LEGACY_LAST_CLEAN_DATE` 是**实测快照**：
    该日(含)之前应 **100%** 是整百分点。⚠ 边界一旦移动（新回补/重写历史），本条变红
    ⇒ ⛔ 不靠人记得去重算（重算通路：`scripts/money_flow_caliber_audit.py`）。
    """
    cutoff = M.MONEY_FLOW_CALIBER_LEGACY_LAST_CLEAN_DATE
    conn = sqlite3.connect(DB_RO_URI, uri=True)
    try:
        dates = [r[0] for r in conn.execute(
            "SELECT DISTINCT date FROM money_flow_daily WHERE date<=? "
            "ORDER BY date DESC LIMIT 3", (cutoff,)).fetchall()]
        assert dates, "⚠ 边界日 %s 之前一行都没有 ⇒ 常量与库对不上" % cutoff
        for d in dates:
            got = _legacy_rate_on(conn, d)
            assert got is not None, "⚠ 抽到空日期 %s" % d
            n_legacy, n = got
            assert n_legacy == n, (
                "⚠ 边界常量已腐烂：%s 有 %d/%d 行符合整百分点签名（期望 %d/%d = 100%%）"
                " —— 跑 scripts/money_flow_caliber_audit.py 重算边界" % (d, n_legacy, n, n, n))
    finally:
        conn.close()


@pytest.mark.skipif(not _db_available(), reason="生产库不在本机")
def test_current_dates_are_not_whole_percent():
    """反向夹逼（准则 05）：**最新交易日**必须基本**不是**整百分点 ——
    ⚠ 若这条也「全绿」，说明判据可能在所有输入上都返回 LEGACY（恒真）。"""
    conn = sqlite3.connect(DB_RO_URI, uri=True)
    try:
        d = conn.execute("SELECT MAX(date) FROM money_flow_daily").fetchone()[0]
        got = _legacy_rate_on(conn, d)
        assert got is not None, "⚠ 最新日 %s 没有行" % d
        n_legacy, n = got
        assert n_legacy < 0.25 * n, (
            "⚠ 最新交易日 %s 有 %d/%d 行被判整百分点（期望 <25%%）—— "
            "判据可能恒返回 LEGACY，或口径又变回去了" % (d, n_legacy, n))
    finally:
        conn.close()
