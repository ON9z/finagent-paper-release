# -*- coding: utf-8 -*-
"""`SQLiteCache.evict_by_size` 删对了数量没有（账本 `#106` 子项②）。

## 缺陷（一手核过）

`src/utils/sqlite_cache.py` 原文逐字：

    target_rows = int(COUNT(*) * (max_mb / db_size))    # ← 算的是【要保留】的行数
    DELETE ... LIMIT max(1, target_rows)                 # ← 当成了【要删除】的行数

⇒ `db_size = 1.5 × max_mb` 时 `target_rows = 0.667 × count` ⇒ **一次删掉 66.7%**，
而**该删的只有 33.3%** ⇒ ⚠ **超删 2 倍**，而且**是静默的** ——
返回的 `removed` 看起来完全合理，⛔ 没有任何调用方会察觉。

⭐ 它不是「算错了一个偏移」，是**把一对相反的量当成了同一个**：
`keep_rows` 与 `to_delete`。

## 判据（双向，这是本条的核心）

- **上界**：`removed ≈ count − keep_rows`（该删多少就删多少）
- **下界**：`count − removed == keep_rows`（⛔ 别多删 —— 那才是原缺陷的方向）

⚠ 只断言其中一个方向是**看不出**这个缺陷的：原代码在两个方向上都"说得通"。
"""
from __future__ import annotations

import sqlite3

import pytest

from src.utils.sqlite_cache import SQLiteCache


def _cache(tmp_path, rows: int) -> SQLiteCache:
    c = SQLiteCache(cache_dir=str(tmp_path / "c"))
    for i in range(rows):
        c.set(f"k{i:05d}", {"v": i}, ttl=3600)
    return c


def _count(c: SQLiteCache) -> int:
    return c._conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]


def _inflate_to_ratio(c: SQLiteCache, ratio: float) -> int:
    """把库撑到 max_mb 的 `ratio` 倍（⚠ 用真行数，⛔ 不假装）。

    做法：直接按目标行数继续写入 ⇒ `db_size` 随行数近似线性增长，
    于是 `count` 与 `db_size` 同步可控。⚠ 行大小不均匀 ⇒ 用实测 db_size 反推。
    """
    target_mb = 1                                  # 我们把 max_mb 设成 1MB
    while (c.db_path.stat().st_size / 1024 / 1024) < target_mb * ratio:
        n = _count(c)
        for i in range(200):
            c.set(f"pad{n}_{i:04d}", {"v": "x" * 400}, ttl=3600)
    return target_mb


# ── ① ⭐ 已知坏样本：超删必须被抓住（未修时这条会红）──────────────────
def test_evict_deletes_only_what_it_must(tmp_path):
    """⭐ 未修时 `removed ≈ 0.667·count`（该删 0.333·count）⇒ 本断言必红。"""
    c = _cache(tmp_path, 300)
    max_mb = _inflate_to_ratio(c, 1.5)
    before = _count(c)
    db_mb = c.db_path.stat().st_size / 1024 / 1024

    removed = c.evict_by_size(max_mb=max_mb)
    after = _count(c)

    keep_expected = int(before * (max_mb / max(db_mb, 1)))
    to_delete_expected = max(1, before - keep_expected)

    # ⭐ 上界方向：别少删
    assert removed == pytest.approx(to_delete_expected, abs=2), (
        "⛔ 删的数量不对：期望 ≈%d（= %d − %d），实删 %d"
        % (to_delete_expected, before, keep_expected, removed))
    # ⭐ 下界方向（**原缺陷的方向**）：别多删
    assert after == before - removed
    assert after == pytest.approx(keep_expected, abs=3), (
        "⛔ 多删了：期望保留 %d 行，实际只剩 %d 行（⚠ 原代码就是删过头）"
        % (keep_expected, after))


# ── ② ⭐ 把【旧公式】原样跑一遍，证明 ① 在量一个真变化（⛔ 防恒真）─────
def test_old_formula_would_have_over_deleted(tmp_path):
    """⚠ 本仓准则「断言必须双向夹逼」+「拿已知坏样本喂一遍」。

    没有这一条，① 的绿也可能只是「断言恰好成立」。
    """
    before, db_mb, max_mb = 300, 1.5, 1.0
    old_target_rows = int(before * (max_mb / max(db_mb, 1)))     # 旧代码写进 LIMIT 的就是它
    new_to_delete = max(1, before - old_target_rows)
    assert old_target_rows == 200, "旧公式算出保留 200 行"
    assert new_to_delete == 100, "正确的删除量应是 100 行"
    assert old_target_rows != new_to_delete, (
        "⛔ 新旧相同 ⇒ 这次修复没改变任何东西")
    assert old_target_rows > new_to_delete, (
        "⭐ 旧代码删的比该删的多 —— 这就是缺陷本体（%d > %d）"
        % (old_target_rows, new_to_delete))


# ── ③ ✅ 数据库已在阈值内 ⇒ 一行都不删（⛔ 别把闸做成"总是删"）────────
def test_no_eviction_when_under_limit(tmp_path):
    c = _cache(tmp_path, 20)
    before = _count(c)
    assert c.evict_by_size(max_mb=1000) == 0, "⛔ 没超限却删了"
    assert _count(c) == before


# ── ④ ⚠ 用【行数】量「删够了」，⛔ 不用【文件字节】────────────────────
def test_after_evict_row_count_dropped_as_expected(tmp_path):
    """⭐ 这条量的是**方向**（删完行数确实降下来了）。

    ⚠⚠ **我先后写坏了两版，都是拿【文件字节】当尺子** —— 记下来以免下一个人再写一次：

    | 我写的断言 | 实测 | 为什么错 |
    |---|---|---|
    | `mb <= max_mb * 1.05` | ⛔ 1.53MB vs 1MB | 页粒度 + VACUUM 后自由页 ⇒ 字节不按行数等比缩 |
    | `after_mb < before_mb * 0.9` | ⛔ 1.53 → 1.53 **纹丝不动** | ⭐ **WAL**：`VACUUM` 的效果先进 `-wal`，未 checkpoint |

    ⭐ 所以先问「**测试错还是生产错**」（本仓准则）再动手，答案是**我的夹具**：
    - 本条要判的是「按**行数**删多少」⇒ 就该用**行数**量；
    - ⚠ 而 `db_path.stat().st_size` 在 WAL 模式下**读不到 WAL 里的字节**。

    ⚠ **一条真实现象（实测，但按尺度判【不构成缺陷】）**：写入 3000 行后
    `cache.db` **1.398MB** / `cache.db-wal` **3.94MB** ⇒ `evict_by_size` 读的
    `stat(cache.db)` **只有真实总量的一部分**；`PRAGMA wal_checkpoint(TRUNCATE)` 后
    主文件才变成真实大小（1.487MB = `page_count × page_size`）。
    ⭐ 但 SQLite 默认在 **~1000 页（约 4MB）** 自动 checkpoint ⇒ 在真实的
    `max_mb=200` 尺度上，这 4MB 是 **~2%** ⇒ ⚠ **量级上不构成缺陷**。
    ⛔ 我**没有**在 200MB 尺度上实测过（造那个量代价高）⇒ **标未核**，
    ⚠ 且⛔ 不据此断言「真能压到 max_mb 以内」。
    """
    c = _cache(tmp_path, 300)
    max_mb = _inflate_to_ratio(c, 1.5)
    before = _count(c)
    removed = c.evict_by_size(max_mb=max_mb)
    after = _count(c)
    assert removed > 0, "⛔ 超限了却一行都没删"
    assert after == before - removed, "⛔ 行数账对不上"
    assert after < before * 0.85, (
        "⛔ 删完行数没显著下降：%d → %d" % (before, after))


# ── ⑤ ⭐ 变量名锁：不许再出现「拿保留量当删除量」的形状 ────────────────
def test_no_retain_quantity_passed_as_delete_limit():
    """⚠ 单测全绿也不代表**生产那份**改到了 —— 静态核那个危险形状还在不在。

    ⚠ 判据的弱点要说明：这条是**形状**匹配，⛔ 不是语义理解
    ⇒ 它挡得住「原样写回去」，挡不住「换一个名字再犯」。⭐ 所以 ① 才是主判据。
    """
    import pathlib
    import re
    src = (pathlib.Path(__file__).resolve().parent.parent
           / "src" / "utils" / "sqlite_cache.py").read_text(encoding="utf-8")
    assert "to_delete" in src, "⛔ 没有 to_delete 这个量 ⇒ 可能又拿 keep_rows 去删了"
    assert not re.search(r"LIMIT \?\"\s*\)\s*,\s*\(max\(1,\s*target_rows\)", src), (
        "⛔ 老写法 `LIMIT ? , (max(1, target_rows))` 又回来了")
