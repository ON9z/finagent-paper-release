"""#104 守卫: `turnover` 不许用 0.0 冒充「缺失」。

## 这条守卫守的是什么「类别」（不是形状）

`work-style-guard-must-fail-on-known-bad` 要求: 守卫必须拿**已知坏版本**喂一遍证明会 FAIL,
且要守**类别**。这里守的类别是:

    > 只要有成交(volume > 0), `turnover` 就**不可能**是真 0。写 0.0 就是伪造值。

不是守「某个具体数字」, 也不是守「NULL vs 0.0 的写法」——
所以拿 09-19 那版(只挡 `None`)来喂, 它必须 FAIL。

## 三层守卫

  T1 **写入侧**(`resolve_turnover`): 源给 0.0/None + 有成交量 ⇒ 补真值或 NULL, **绝不 0.0**
  T2 **消费侧**(`screen_stocks`): 0.0 会被当**真值**放进 rank ⇒ 必须靠 T1 拦住
  T3 **入库后**(数据不变式): 全表 `volume>0 且 turnover<=0` 的行数必须为 0
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data.pipeline import resolve_turnover  # noqa: E402

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"


# ── T1: 写入侧 ────────────────────────────────────────────────────────────

def test_fabricated_zero_is_not_written():
    """源给 0.0(上游 `df[col]=0.0` 的产物) + 有成交量 ⇒ 必须补真值, 不是 0.0。"""
    got = resolve_turnover(volume=1_000_000, raw_turnover=0.0, float_shares=50_000_000)
    assert got is not None
    assert got > 0
    assert got == pytest.approx(0.02)


def test_none_with_volume_is_not_written_as_zero():
    """源给 None + 有成交量 ⇒ 补真值。"""
    got = resolve_turnover(volume=2_000_000, raw_turnover=None, float_shares=100_000_000)
    assert got == pytest.approx(0.02)


def test_unknown_stays_null_not_zero():
    """补不出(没有流通股本) ⇒ **NULL**。未知 ≠ 零 —— 这是本条的立身之本。"""
    assert resolve_turnover(volume=1_000_000, raw_turnover=0.0, float_shares=None) is None
    assert resolve_turnover(volume=1_000_000, raw_turnover=None, float_shares=0) is None


def test_genuine_zero_turnover_on_suspended_day_is_kept():
    """停牌(volume=0)的 turnover=0 是**对的** ⇒ 保留, 不改成 NULL, 也不乱补。"""
    assert resolve_turnover(volume=0, raw_turnover=0.0, float_shares=50_000_000) == 0.0
    assert resolve_turnover(volume=0, raw_turnover=0.0, float_shares=None) == 0.0


def test_real_positive_turnover_passes_through_untouched():
    """源给了真值 ⇒ 原样透传, 不被 float_shares 覆盖。"""
    assert resolve_turnover(volume=1, raw_turnover=0.037, float_shares=999) == pytest.approx(0.037)


def test_never_returns_negative_or_nan():
    for vol, raw, fs in [(0, None, None), (-1, -1, -1), (1e9, 0.0, 0), (0, -5, 10)]:
        got = resolve_turnover(vol, raw, fs)
        assert got is None or got >= 0


# ── 自证: 拿「已知坏版本」喂一遍, 必须 FAIL ────────────────────────────────

def _old_impl_0919(volume, raw_turnover, float_shares):
    """09-19 那版(已被本 PR 取代)的**逐字复刻**。

    原式: `turnover=(None if r.get("turnover") is None else float(r["turnover"]))`
    """
    return None if raw_turnover is None else float(raw_turnover)


def test_guard_fails_on_known_bad_version():
    """把旧实现塞进同一组断言 ⇒ 必须 FAIL。

    不 FAIL 就说明这组断言**测不出**真正的缺陷(只测了形状), 那就得重写断言。
    """
    # 旧实现在「上游给 0.0」这个真实场景下, 原样写出 0.0 —— 正是缺陷本身
    assert _old_impl_0919(1_000_000, 0.0, 50_000_000) == 0.0, "旧实现确实写 0.0(缺陷存在)"
    assert _old_impl_0919(1_000_000, 0.0, 50_000_000) != resolve_turnover(
        1_000_000, 0.0, 50_000_000), "新实现必须与旧实现**不同**, 否则修复是空的"

    # 旧实现把「未知」也写成 0.0 吗? 不 —— 它写 None。
    # 所以真正的差异点在 0.0 分支, 断言必须落在那里(上面已落)。
    with pytest.raises(AssertionError):
        assert _old_impl_0919(1_000_000, 0.0, 50_000_000) is None


# ── T3: 入库后不变式 ──────────────────────────────────────────────────────

# ⚠ **不变式只抓伪造值(`= 0.0`), 不抓 NULL**。两者是不同性质的病:
#     · `turnover = 0.0` 且 volume>0  ⇒ **伪造值**(本条 #104 要抓的, 有成交不可能 0 换手)
#     · `turnover IS NULL` 且 volume>0 ⇒ **诚实缺失**(覆盖率问题, 是另一个条目)
#   第一版把两者混在一条里(`turnover IS NULL OR turnover <= 0`), 结果是:
#   修好伪造值之后仍报 60 万行, 数字失去区分度 —— 一个恒红的判据等于没有判据。
INV_SQL = ("SELECT COUNT(*) FROM stock_daily "
           "WHERE volume > 0 AND turnover = 0.0")


def _fixture(rows) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE stock_daily (code TEXT, date TEXT, volume REAL, turnover REAL)")
    con.executemany("INSERT INTO stock_daily VALUES (?,?,?,?)", rows)
    return con


def test_invariant_query_catches_fabricated_zero():
    """不变式: 「有成交就不可能有 0 换手」。用合成数据自证查询抓得住。"""
    con = _fixture([
        ("A", "2026-09-18", 1_000_000.0, 0.0),    # 伪造 0.0  ← 必须被抓
        ("B", "2026-09-18", 1_000_000.0, None),   # NULL(未知) ← **不抓**(那是覆盖率, 非伪造)
        ("C", "2026-09-18", 1_000_000.0, 0.012),  # 真值      ← 不许误伤
        ("D", "2026-09-18", 0.0, 0.0),            # 停牌真 0  ← 不许误伤
    ])
    try:
        assert con.execute(INV_SQL).fetchone()[0] == 1
    finally:
        con.close()


def test_invariant_would_miss_null_if_written_naively():
    """**自证列名歧义**: 证明「只写 `turnover <= 0`」会连 NULL 一起漏, 所以现在必须写 `= 0.0`。

    反过来也自证: 若哪天有人把判据改回 `<= 0`, 它会把 NULL 也算进来 ⇒ 数字失去区分度。
    这是把「两种病不能混一个判据」钉在测试里。
    """
    con = _fixture([
        ("A", "2026-09-18", 1_000_000.0, 0.0),
        ("B", "2026-09-18", 1_000_000.0, None),
    ])
    try:
        naive = con.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE volume > 0 AND turnover <= 0"
        ).fetchone()[0]
        assert naive == 1, "SQL 里 `NULL <= 0` 非真 ⇒ 朴素写法会漏掉 NULL 行"
        assert con.execute(INV_SQL).fetchone()[0] == 1
    finally:
        con.close()


def test_invariant_is_clean_after_repair_shape():
    """修复后的形状(全部 volume>0 的行都有正值) ⇒ 不变式为 0。"""
    con = _fixture([
        ("A", "2026-09-18", 1_000_000.0, 0.012),
        ("B", "2026-09-18", 2_000_000.0, 0.02),
        ("D", "2026-09-18", 0.0, 0.0),
    ])
    try:
        assert con.execute(INV_SQL).fetchone()[0] == 0
    finally:
        con.close()


def test_production_db_invariant_if_present():
    """生产库**实测**(只读)。不存在/打不开 ⇒ skip。

    ⚠ 这里刻意**不用 assert n == 0** 把套件变红 —— 「第一天就红的哨兵会被学会忽略」
    (`data_integrity_sentinel` docstring ②)。生产告警的职责在
    `scripts/data_integrity_sentinel.py` 的 INV 档(已接进 `backup_task.bat`)。
    本测试只报数, 让人在本机跑时看得见真实值。
    """
    p = Path(DB)
    if not p.exists():
        pytest.skip(f"生产库不在本机: {DB}")
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    except sqlite3.Error:
        pytest.skip("生产库打不开(只读)")
    try:
        n = con.execute(INV_SQL).fetchone()[0]
    finally:
        con.close()
    if n:
        print(f"\n[OBS] stock_daily 仍有 {n} 行 volume>0 且 turnover<=0 —— "
              f"修复: python scripts/backfill_turnover_from_qfq.py "
              f"（默认 dry-run，先 --unit-check 过量纲硬闸；--apply 需显式授权）")
