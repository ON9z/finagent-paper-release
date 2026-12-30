"""gate5 fail-closed 回归 + gate4 软闸设计锁定（09-17 修 #109，09-20 补测试）。

#109 原始描述是「`constraint_judge` 三处异常 → `pass:True`」。**09-17 复核定性为
「2 合法软闸 + 1 真绕过」**，本文件把两者**分别锁死**，防止将来把设计当缺陷「修」掉、
或把缺陷当设计留着：

| 位置 | 定性 | 依据 | 本文件的锁 |
|---|---|---|---|
| `_gate4_pbo` `except` → `pass:True` | ✅ **设计如此**（软闸 observe-first） | 其 docstring 明写「降级理由(#218 审计): 0.5 是任意硬切点… 所以这里**不 fail**任何候选(always pass)」 | 断言**依旧** pass=True + 有 note |
| `_gate4_pbo` `res is None` → `pass:True` | ✅ **设计如此**（同一软闸） | 同上 docstring | 同上 |
| `_gate5_signflip` `except` → `pass:True` | ❌ **真绕过，已修** → `pass:False, skipped=True` | 其自身 docstring 写「<60=insufficient_data 须**显式暴露**(不静默当 pass)」，而原代码静默放行 —— **docstring 与代码自相矛盾** | 断言 pass=False + skipped=True + 端到端 status 落 T0 |

⚠ 判据（本层铁律）：判「设计 vs 缺陷」查**四处**——代码注释 / docstring / 设计文档 / 记忆库。
gate4 在该查的四处的**第一处（docstring）**就写明「不 fail 任何候选」，且理由（阈值任选、
无校准 null 分布）成立 ⇒ 判**设计如此，不动**。gate5 则相反：docstring 要求「须显式暴露」，
代码却静默 pass ⇒ 判**缺陷**。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.agent import constraint_judge as cj


@pytest.fixture()
def isolated_registry(tmp_path, monkeypatch):
    """把试验/预注册登记簿指到临时文件 —— 绝不写生产审计轨迹。"""
    monkeypatch.setattr(cj, "_trials_path", str(tmp_path / "trials.json"))
    monkeypatch.setattr(cj, "_prereg_path", str(tmp_path / "prereg.json"))
    return tmp_path


@pytest.fixture()
def no_db(monkeypatch):
    """屏蔽所有真实数据访问（不碰 10.85 GB 生产库）。"""
    n = 400
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    monkeypatch.setattr(cj, "_weight_series", lambda *a, **k: np.ones(n))
    monkeypatch.setattr(cj, "_load_daily", lambda *a, **k: (
        pd.DataFrame({"date": dates, "excess_net": np.full(n, 0.002)}),
        pd.Series(np.full(n, 0.001), index=dates)))
    return n


# ── 1. gate5: 异常必须 fail-closed（#109 真绕过，已修） ───────────────────────
def test_gate5_exception_is_fail_closed(monkeypatch):
    """环境分解抛异常 ⇒ 必须 pass=False + skipped=True，**不得**静默当通过。"""
    def _boom(*a, **k):
        raise RuntimeError("市场数据缺失(simulated)")

    monkeypatch.setattr(cj.ri, "check_multiaxis", _boom)
    g = cj._gate5_signflip(pd.date_range("2024-01-01", periods=200), np.ones(200), 20)
    assert g["pass"] is False, (
        f"gate5 环境分解失败却判通过 —— #109 绕过复发（docstring 明写「须显式暴露」）: {g}"
    )
    assert g.get("skipped") is True, "未标 skipped=True ⇒ 报告无法区分「判失败」与「没跑成」"
    assert "未判" in g["note"] or "失败" in g["note"]


def test_gate5_normal_path_still_passes(monkeypatch):
    """对照组: 正常路径不得被 fail-closed 改动误伤。"""
    monkeypatch.setattr(cj.ri, "check_multiaxis", lambda *a, **k: {
        "axes": {"env_a": {"verdict": "ok", "per_regime": [{"label": "x", "n": 200,
                                                            "insufficient_data": False}]}}})
    g = cj._gate5_signflip(pd.date_range("2024-01-01", periods=200), np.ones(200), 20)
    assert g["pass"] is True and not g.get("skipped")


def test_gate5_signflip_still_fails(monkeypatch):
    """对照组: 真出现 sign_flip 时仍须判负（别把 fail-closed 顺手改成了恒 fail）。"""
    monkeypatch.setattr(cj.ri, "check_multiaxis", lambda *a, **k: {
        "axes": {"env_a": {"verdict": "sign_flip", "per_regime": []}}})
    g = cj._gate5_signflip(pd.date_range("2024-01-01", periods=200), np.ones(200), 20)
    assert g["pass"] is False and not g.get("skipped")
    assert g["signflip_axes"] == ["env_a"]


# ── 2. gate5 端到端: skipped 必须落到 status=T0 ─────────────────────────────
def test_skipped_gate5_drives_status_to_t0(isolated_registry, no_db, monkeypatch):
    """端到端: gate5 未跑成 ⇒ 该候选不得判 T1（fail-closed 必须体现在 status 上）。"""
    def _boom(*a, **k):
        raise RuntimeError("市场数据缺失(simulated)")

    monkeypatch.setattr(cj.ri, "check_multiaxis", _boom)
    n = no_db
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    daily = pd.DataFrame({"date": dates, "excess_net": np.full(n, 0.002)})
    res = cj.judge("ma_filter", "dt_inst_net", "high", param=115.0, horizon=20, daily=daily)
    g5 = [g for g in res["gates"] if g["gate"] == "5_signflip"][0]
    assert g5["pass"] is False and g5.get("skipped") is True
    assert res["status"] == "T0", f"gate5 未判却给了 {res['status']} —— fail-closed 未贯彻"
    assert "5_signflip" in res["failed_gates"]


# ── 3. gate4: 软闸是**设计**，锁住不许被当缺陷改掉 ──────────────────────────
def test_gate4_exception_stays_soft_pass(monkeypatch):
    """`_gate4_pbo` 的 except→pass:True 是**声明过的设计**（observe-first），不得改成硬闸。"""
    import src.agent.backtest_overfit as bo

    def _boom(*a, **k):
        raise ValueError("pbo 算不出来(simulated)")

    monkeypatch.setattr(bo, "pbo_single", _boom)
    g = cj._gate4_pbo(np.ones(200))
    assert g["pass"] is True and g["pbo"] is None, (
        "gate4 软闸被改成硬 fail —— 其 docstring 明写「这里不 fail 任何候选(always pass)」"
        "(#218 设计); 若确实要升硬闸, 须同步改 docstring 与设计文档, 不是顺手改代码"
    )
    assert "跳过" in g["note"]


def test_gate4_none_result_stays_soft_pass(monkeypatch):
    """样本不足 ⇒ `res is None` 同样按设计放行（不得静默也不得硬 fail）。"""
    import src.agent.backtest_overfit as bo
    monkeypatch.setattr(bo, "pbo_single", lambda *a, **k: None)
    g = cj._gate4_pbo(np.ones(200))
    assert g["pass"] is True and g["pbo"] is None
    assert g["note"] == "样本不足, PBO 不参与判决"


def test_gate4_high_pbo_warns_not_fails(monkeypatch):
    """PBO>0.5 只给 warning，不 fail（软闸的核心承诺）。"""
    import src.agent.backtest_overfit as bo
    monkeypatch.setattr(bo, "pbo_single", lambda *a, **k: {
        "pbo": 0.83, "n_paths": 15, "oos_pos_frac": 0.2})
    g = cj._gate4_pbo(np.ones(200))
    assert g["pass"] is True and g["soft"] is True
    assert "warning" in g and "0.83" in g["warning"]


# ── 4. 守卫自证: 拿「已知坏版本」喂一遍必须 FAIL ─────────────────────────────
def _gate5_signflip_KNOWN_BAD(dates, net_w, h) -> dict:
    """**修前实现**（逐字复刻 `except` 分支）—— 只用于证明本套判据有区分度。

    修前: `except Exception as e: return {"pass": True, "gate": "5_signflip",
                                          "note": f"环境分解失败: {e}"}`
    """
    try:
        r_fc = pd.DataFrame({"date": list(dates), "excess_net": net_w})
        ma = cj.ri.check_multiaxis(r_fc, lags=h, excess_col="excess_net")
        sig = [ax for ax, a in ma["axes"].items() if a and a.get("verdict") == "sign_flip"]
        return {"pass": not sig, "gate": "5_signflip"}
    except Exception as e:  # noqa: BLE001
        return {"pass": True, "gate": "5_signflip", "note": f"环境分解失败: {e}"}


def _core_assertion(g: dict) -> None:
    """本文件针对 #109 的**核心判据** —— 与 test_gate5_exception_is_fail_closed 同一条。"""
    assert g["pass"] is False, "环境分解失败却判通过 —— #109 绕过复发"
    assert g.get("skipped") is True, "未标 skipped=True"


def test_known_bad_gate5_fails_core_assertion(monkeypatch):
    """证明本套判据真能抓到 #109: 修前实现喂进**同一条核心判据**必须 FAIL。

    若这条不红, 说明核心判据没有区分度 —— 上面那些「已修」的绿灯就是假的。
    """
    def _boom(*a, **k):
        raise RuntimeError("市场数据缺失(simulated)")

    monkeypatch.setattr(cj.ri, "check_multiaxis", _boom)
    d = pd.date_range("2024-01-01", periods=200)
    bad = _gate5_signflip_KNOWN_BAD(d, np.ones(200), 20)
    assert bad["pass"] is True, "坏版本在此场景应静默通过(这正是缺陷本体)"
    with pytest.raises(AssertionError):
        _core_assertion(bad)


def test_shipped_gate5_passes_core_assertion(monkeypatch):
    """对照组: 出货实现喂进同一条核心判据必须通过。"""
    def _boom(*a, **k):
        raise RuntimeError("市场数据缺失(simulated)")

    monkeypatch.setattr(cj.ri, "check_multiaxis", _boom)
    d = pd.date_range("2024-01-01", periods=200)
    _core_assertion(cj._gate5_signflip(d, np.ones(200), 20))
