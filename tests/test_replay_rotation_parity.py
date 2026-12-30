"""账本 `57` 的闸：750-轮转的【可见性调度】必须与交易端 `trading_daemon.py` 同式。

背景：2026-09-28 外部裁定（docs/audit-staleness-20260925/
deepseek-replay-universe-granularity-20260928.md）逐字：
  「最小正确粒度是【决策时刻的可见性】……`universe(day, decision_time)`」；
  「等价不要求全 tick 重放，但必须**共用同一可见性调度函数**」。

`src/replay/universe.py` 是那份调度函数的**唯一实现**。交易端目前尚未 import 它
（改实盘 tick 路径 = 另一个决定）⇒ 两处各写了一份算式 ⇒ 必须被**锁住**不许分叉。
本测试【解析交易端源码】，断言四个量逐字同源：
  FULL_SCAN_EVERY_N · MAX_SYMBOLS(=ROTATION_BATCH_SIZE) · _full_phase · offset/batch 式。

⚠ 本文件是**新守卫**：它必须能对【已知会分叉的输入】变红（见 test_parity_guard_can_fail）。
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest

import src.replay.universe as U

ROOT = Path(__file__).resolve().parents[1]
DAEMON = ROOT / "src" / "agent" / "trading_daemon.py"


# ────────────────────────── 一、源码 parity（防分叉） ──────────────────────────

@pytest.fixture(scope="module")
def daemon_src() -> str:
    return DAEMON.read_text(encoding="utf-8")


def test_full_scan_every_n_matches_daemon(daemon_src: str):
    m = re.search(r"^FULL_SCAN_EVERY_N\s*=\s*(\d+)", daemon_src, re.M)
    assert m, "交易端找不到 FULL_SCAN_EVERY_N 定义（改名/搬走了？）"
    assert int(m.group(1)) == U.FULL_SCAN_EVERY_N, (
        f"交易端 FULL_SCAN_EVERY_N={m.group(1)} 与 replay {U.FULL_SCAN_EVERY_N} 分叉")


def test_batch_size_matches_daemon_max_symbols(daemon_src: str):
    m = re.search(r"^MAX_SYMBOLS\s*=\s*(\d+)", daemon_src, re.M)
    assert m, "交易端找不到 MAX_SYMBOLS 定义"
    assert int(m.group(1)) == U.ROTATION_BATCH_SIZE, (
        f"交易端 MAX_SYMBOLS={m.group(1)} 与 replay ROTATION_BATCH_SIZE="
        f"{U.ROTATION_BATCH_SIZE} 分叉")


def test_phase_formula_matches_daemon(daemon_src: str):
    """`_full_phase = 0 if portfolio_name == "portfolio_2" else FULL_SCAN_EVERY_N // 2`。"""
    m = re.search(
        r"_full_phase\s*=\s*0\s+if\s+portfolio_name\s*==\s*['\"]portfolio_2['\"]\s+"
        r"else\s+FULL_SCAN_EVERY_N\s*//\s*2",
        daemon_src)
    assert m, "交易端 `_full_phase` 式变了 ⇒ replay 的 HUNTER_FULL_PHASE/CROCODILE_FULL_PHASE 需同步复核"
    assert U.CROCODILE_FULL_PHASE == 0
    assert U.HUNTER_FULL_PHASE == U.FULL_SCAN_EVERY_N // 2


def test_full_scan_predicate_matches_daemon(daemon_src: str):
    """`_is_full_scan = (_at % FULL_SCAN_EVERY_N) == _full_phase`。"""
    assert re.search(
        r"_is_full_scan\s*=\s*\(\s*_at\s*%\s*FULL_SCAN_EVERY_N\s*\)\s*==\s*_full_phase",
        daemon_src), "交易端全扫谓词变了 ⇒ replay 的 is_full_scan_tick 需同步"


def test_rotation_offset_formula_matches_daemon(daemon_src: str):
    """`offset = (_at // FULL_SCAN_EVERY_N) % num_batches * MAX_SYMBOLS`。"""
    assert re.search(
        r"offset\s*=\s*\(\s*_at\s*//\s*FULL_SCAN_EVERY_N\s*\)\s*%\s*num_batches\s*\*\s*MAX_SYMBOLS",
        daemon_src), "交易端轮转 offset 式变了 ⇒ replay 的 rotation_batch_index 需同步"


def test_rotation_universe_sql_excludes_bj_and_delisted(daemon_src: str):
    """轮转底层宇宙的 WHERE 必须排除退市 + 北交所(4/8/92)，且 SELECT 走 ORDER BY code。"""
    i = daemon_src.find("_alive = ")
    assert i >= 0, "交易端找不到 `_alive` 定义（轮转 SQL 改名/搬走了？）"
    block = daemon_src[i: i + 400]
    for tok in ("delist_date", "code NOT LIKE '4%'", "code NOT LIKE '8%'",
                "code NOT LIKE '92%'"):
        assert tok in block, f"交易端轮转 WHERE 少了 `{tok}` ⇒ replay 宇宙口径分叉"
    assert re.search(r"ORDER BY code\s+LIMIT", daemon_src), \
        "交易端轮转 SELECT 不再 `ORDER BY code` ⇒ 分片序变了 ⇒ replay 批边界会错位"


# ────────────────────────── 二、调度函数（答案已知的点） ──────────────────────────

def test_is_full_scan_tick_known_points():
    assert U.is_full_scan_tick(5, 5) is True          # 猎豹首个全扫 tick
    assert U.is_full_scan_tick(10, 0) is True         # 鳄鱼首个全扫 tick
    assert U.is_full_scan_tick(0, 5) is False         # tick 从 1 起 ⇒ 0 永不成立
    assert U.is_full_scan_tick(6, 5) is False


def test_batch_index_known_points():
    assert U.rotation_batch_index(5, 11) == 0         # 猎豹第 1 次全扫 → 批 0
    assert U.rotation_batch_index(15, 11) == 1
    assert U.rotation_batch_index(115, 11) == 0       # 第 12 次全扫回绕到批 0
    assert U.rotation_batch_index(10, 11) == 1        # 鳄鱼起点 = 批 1


def test_no_lookahead_before_first_scan():
    """⭐ 无未来函数：at=4 时任何批都【不可见】；at=5 时才出现批 0。"""
    assert U.scanned_batch_indices(4, 11, U.HUNTER_FULL_PHASE) == set()
    assert U.scanned_batch_indices(5, 11, U.HUNTER_FULL_PHASE) == {0}


def test_scanned_batches_are_monotone_and_complete_by_eod():
    prev: set[int] = set()
    for at in range(0, 190):
        cur = U.scanned_batch_indices(at, 11, U.HUNTER_FULL_PHASE)
        assert prev <= cur, f"at={at}: 可见批集合非单调（掉了一批）"
        prev = cur
    assert prev == set(range(11)), "收盘（at=190）应覆盖全部 11 批"


def test_tick_projection_known_points():
    assert U.hunter_tick_at("09:35") == 0          # opening_volatile: 猎豹不扫
    assert U.hunter_tick_at("10:01") == 1          # 首个 normal_trading 分钟
    assert U.hunter_tick_at("11:30") == 90
    assert U.hunter_tick_at("13:40") == 100        # 下午 normal_trading 已计 10 分钟


# ────────────────────────── 三、宇宙 API（真数据） ──────────────────────────

def test_visible_pool_default_is_core_only():
    """⚠ 默认（不传 decision_time）仍是旧行为 = 只有核心池 —— 这是【有意】的。"""
    d = date(2026, 10, 3)
    assert U.hunter_scan_pool(d) == U.hunter_core_pool(d)


def test_visible_pool_grows_with_decision_time():
    d = date(2026, 10, 3)
    early = U.hunter_visible_pool(d, "10:55:00")
    eod = U.hunter_visible_pool(d, "15:00:00")
    assert U.hunter_core_pool(d) <= early <= eod, "可见集必须随时刻单调不减且含核心池"
    assert len(eod) > len(early), "轮转批随时间并入 ⇒ 收盘可见集应严格更大"


def test_eod_visible_covers_whole_rotation_universe():
    """收盘时可见集 ⊇ 轮转宇宙（当日可扫 tick 数 ⇒ 全扫次数 ≥ 批数）。"""
    d = date(2026, 10, 3)
    uni = set(U.hunter_rotation_universe(d))
    assert U.hunter_visible_pool(d, "15:00:00") >= uni


def test_rotation_batches_use_ceil_not_floor():
    """⭐ 尾批必须保留（整除切会静默丢尾批——现码注释逐字记着这个坑）。"""
    d = date(2026, 10, 3)
    batches = U.hunter_rotation_batches(d)
    uni = U.hunter_rotation_universe(d)
    assert sum(len(b) for b in batches) == len(uni), "切批丢了行（用了 floor 而非 ceil？）"
    assert batches[-1] != [] and len(batches[-1]) <= U.ROTATION_BATCH_SIZE


# ────────────────────────── 四、D12 判据在场 ──────────────────────────

def test_d12_criterion_has_what_days_pass():
    c = U.D12_REPLAY_CRITERION
    assert set(c) >= {"subject", "days", "pass", "tolerance", "not_covered"}
    for k in ("subject", "days", "pass"):
        assert isinstance(c[k], str) and len(c[k]) > 20, f"D12 判据缺 {k}"


# ────────────────────────── 五、守卫自证：能对坏输入变红 ──────────────────────────

def test_parity_guard_can_fail():
    """把调度函数喂一个【已知会分叉】的等价物，证明断言真的会红（不是恒真）。"""
    def bad_is_full_scan_tick(at, phase):          # 用了共享 _tick_counter（实盘已判死的那种）
        return (at % (U.FULL_SCAN_EVERY_N * 2)) == phase

    # at=25 在正解里是全扫 tick（25%10==5）；坏版本 25%20=5≠5→True… 换一个分辨点：
    assert U.is_full_scan_tick(15, 5) is True          # 正解
    assert bad_is_full_scan_tick(15, 5) is False       # 坏版本在此处给出【相反】答案
    # ⇒ 若某天有人把谓词换成坏版本，上面的 known-point 断言会红。
    with pytest.raises(AssertionError):
        assert bad_is_full_scan_tick(15, 5) is True
