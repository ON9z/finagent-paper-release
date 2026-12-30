# -*- coding: utf-8 -*-
"""T7 回归：`RiskManager.check_market_breadth` 的窗口必须是【真实交易日】。

⚠ 为什么要这个测试（2026-10-01 一手实测）：
  原实现有两处**互相独立**的成因，各自都能单独造出「恒 panic」：
    ① 用 "%Y%m%d" 比 `stock_daily.date`，而该列 11,630,145 行**全部**是 ISO ⇒ 恒查不到
       ⇒ up=total=0 ⇒ ratio 0.0 < 0.20。
    ② ⚠⚠ **只把格式改成 ISO 仍然不够** —— 日历偏移会撞上周末/假期那种 total=0 的天，
       而 `up / max(total, 1) == 0.0` 同样判「below」。
  在最近 21 个日历日上实测：原实现误报 **21/21 (100%)**，只改格式仍误报 **8/21 (38%)**，
  按交易日取窗 **0/21 (0%)**。

  ⇒ ⭐ 所以本测试的**核心断言**是 `test_weekend_gap_does_not_count_as_a_panic_day`：
    它专门构造出「今天有数据、但昨天/前天没有」的缺口 —— 这正是【只修格式】会红、
    【按交易日】才绿的那个判别点。⛔ 没有它，这个测试对 ①② 里更隐蔽的 ② 是失明的。

⚠ 本测试**自建小库**，⛔ 绝不拷生产库（参见 `tests/conftest.py` 顶部那条 2026-09-20 实伤）。
"""
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

import pytest

from src.agent.risk_manager import RiskManager
from src.utils.global_state import global_state


def _make_db(root: Path, days: dict) -> None:
    """`days` = {ISO 日期串: up_ratio}；造一个只有 date/open/close 的 stock_daily。

    每行 = 10 只票，按 up_ratio 决定几只 close>open（分母固定 10，便于精确控制比值）。
    """
    import sqlite3

    d = root / "database"
    d.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(d / "market_data.db"))
    # ⚠ 幂等：同一个 tmp_path 上可能要造两次库（见 test_flag_is_released_when_panic_ends）
    conn.execute("DROP TABLE IF EXISTS stock_daily")
    conn.execute("CREATE TABLE stock_daily (code TEXT, date TEXT, open REAL, close REAL)")
    for ds, ratio in days.items():
        n_up = round(ratio * 10)
        for i in range(10):
            close = 11.0 if i < n_up else 9.0
            conn.execute("INSERT INTO stock_daily VALUES (?,?,?,?)",
                         ("%06d" % i, ds, 10.0, close))
    conn.commit()
    conn.close()


def _call(root: Path) -> dict:
    """在 `root` 被当作数据目录的前提下调一次 check_market_breadth。"""
    with mock.patch("src.utils.config_loader.get_data_dir", return_value=root):
        return RiskManager.check_market_breadth()


@pytest.fixture(autouse=True)
def _reset_flag():
    """每条用例前后都把闩锁复位 —— ⛔ 不让测试之间互相污染。"""
    global_state.panic_mode = False
    yield
    global_state.panic_mode = False


def _iso_back(n: int) -> str:
    return (date.today() - timedelta(days=n)).isoformat()


def test_normal_market_does_not_trigger_panic(tmp_path):
    """连着 3 个交易日都在 20% 以上 ⇒ ⛔ 不许 panic。

    ⚠ 这一条对【原实现】就会红：它查 "%Y%m%d" ⇒ 恒 0.0 ⇒ panic。
    """
    _make_db(tmp_path, {_iso_back(0): 0.5, _iso_back(1): 0.6, _iso_back(2): 0.5})
    r = _call(tmp_path)
    assert r["panic"] is False, r
    assert r["days_below_20"] == 0, r
    assert global_state.panic_mode is False


def test_weekend_gap_does_not_count_as_a_panic_day(tmp_path):
    """⭐⭐ **判别点**：今天有数据，但昨天/前天【库里没有】（周末/假期）。

    ⚠ 「只把格式改成 ISO」的写法在这里会红 —— 它会去查 today-1 / today-2，
      查不到 ⇒ total=0 ⇒ ratio 0.0 ⇒ 算成 2 个「below」⇒ panic=True（假阳性）。
    ⭐ 按【真实交易日】取窗才绿：它取的是库里那 3 个真日期。
    """
    _make_db(tmp_path, {_iso_back(0): 0.5, _iso_back(3): 0.5, _iso_back(4): 0.5})
    r = _call(tmp_path)
    assert r["panic"] is False, r
    assert r["days_below_20"] == 0, r
    # 窗口里必须全是【库里存在的】日期 —— ⛔ 不许混进 total=0 的虚日
    assert r["up_ratio"] == pytest.approx(0.5), r


def test_real_panic_still_triggers(tmp_path):
    """双向夹逼的另一半：真恐慌（2/3 天低于 20%）**必须**照样触发。

    ⛔ 少了这一条，把函数改成「永远返回 False」也能全绿 —— 那是恒真断言的镜像。
    """
    _make_db(tmp_path, {_iso_back(0): 0.1, _iso_back(1): 0.1, _iso_back(2): 0.9})
    r = _call(tmp_path)
    assert r["panic"] is True, r
    assert r["days_below_20"] == 2, r
    assert global_state.panic_mode is True


def test_flag_is_released_when_panic_ends(tmp_path):
    """闩锁必须能【松开】：原实现只置 True、全仓无一处置回 False ⇒ 一旦触发永久锁存。"""
    _make_db(tmp_path, {_iso_back(0): 0.1, _iso_back(1): 0.1, _iso_back(2): 0.9})
    assert _call(tmp_path)["panic"] is True
    assert global_state.panic_mode is True

    # 数据变成健康 ⇒ 同一次调用之后闩锁应松开
    _make_db(tmp_path, {_iso_back(0): 0.5, _iso_back(1): 0.5, _iso_back(2): 0.5})
    assert _call(tmp_path)["panic"] is False
    assert global_state.panic_mode is False, "闩锁必须能松开，⛔ 不许只置 True"


def test_single_day_of_data_is_not_a_panic(tmp_path):
    """只有 1 天数据 ⇒ 谈不上「连续 2 天」⇒ ⛔ 不许 panic（⛔ 也别抛）。"""
    _make_db(tmp_path, {_iso_back(0): 0.05})
    r = _call(tmp_path)
    assert r["panic"] is False, r


def test_missing_db_does_not_clear_the_flag(tmp_path):
    """库不存在 ⇒ 返回保守默认值，且 ⛔ **不动**闩锁（不知道 ≠ 解除）。"""
    global_state.panic_mode = True
    r = _call(tmp_path / "nope")
    assert r["panic"] is False and r["up_ratio"] == 0.5, r
    assert global_state.panic_mode is True, "读不到数据时⛔不许把闩锁当成解除"


def test_three_causes_are_distinguishable(tmp_path):
    """⭐ T7 收口的最后一块：`panic=False` 的**三种成因**必须在返回值上可区分。

    ⚠ 存在理由（2026-10-30）：本函数之前的返回值只有 up_ratio/panic/days_below，
      ⇒「正常未触发」「数据不足」「内部异常」三者**逐字相同**，
      而 `trading_daemon` 的日志只打 `panic_mode` ⇒ 生产上「保护已生效」与
      「保护静默失效」**不可区分**。这正是 T7 原缺陷的另一半（换了个方向）。

    ⭐ 双向夹逼 + 负控（准则05/10）：
      ① 三者**两两**必须在 (n_days, error) 上分得开；
      ② 负控：**旧的判别量 `panic` 在三者上完全相同** ⇒ 证明新字段不是装饰。
    """
    # ① 正常：3 天真实数据、未达阈值
    _make_db(tmp_path, {_iso_back(0): 0.5, _iso_back(1): 0.5, _iso_back(2): 0.5})
    normal = _call(tmp_path)
    # ② 数据不足：只有 1 天
    _make_db(tmp_path, {_iso_back(0): 0.05})
    thin = _call(tmp_path)
    # ③ 内部异常：库不存在
    broken = _call(tmp_path / "nope")

    sig = [(r["n_days"], r["error"]) for r in (normal, thin, broken)]
    assert len(set(sig)) == 3, "三种成因必须两两可分，实测 %r" % (sig,)

    # 形状断言（⛔ 只判「不等」会让三个都变成 None 也过）
    assert normal["n_days"] == 3 and normal["error"] is None, normal
    assert thin["n_days"] == 1 and thin["error"] is None, thin
    assert broken["n_days"] == 0 and isinstance(broken["error"], str), broken

    # ② 负控：旧判别量在三者上**完全相同** ⇒ 新字段确实承担了区分
    assert normal["panic"] == thin["panic"] == broken["panic"] is False, \
        "负控失效：若 panic 本身已能区分，本条测试证明不了 n_days/error 的必要性"
