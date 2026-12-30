# -*- coding: utf-8 -*-
"""G-7 守卫：PASS / NARROW 判决**自动**进 `factor_pnl_tracker` 观察名单。

用户 2026-10-18 批准逐字：「把 PASS/NARROW 的结果自动写入 factor_pnl_tracker 观察名单
（纸面账本，隔离执行轨）」。

## 为什么本文件必须存在
`add_observation(..., trigger="PASS")` 这条通路**早就存在**，但在 2026-10-18 之前
**没有任何自动调用者** —— 唯一入口是 `factor_pnl_tracker.py` 自己的 CLI。
即「接了线、没人打火」。G-7 的桥落在 `factor_registry.record_verdict()`
（它是**唯一**的判决落库入口，CLI `verdict` 也走它），因此本文件守的是
**判决 → 观察名单**这一跳，⛔ 不是 `add_observation` 本身（那由 test_add_observation.py 守）。

## 四个方向都必须喂（准则 18：只挡住踩过的那一脚的守卫是单向的）
1. PASS  **有** direction ⇒ 真的写进去了（并且写入的 `trigger` 就是 PASS）
2. NARROW 有 direction ⇒ 也写，且 `trigger` 是 NARROW（两源可分辨 —— 缺陷③）
3. FAIL   ⇒ **不写**（反向夹逼：否则「自动进观察名单」会变成「所有判决都进」）
4. PASS **缺** direction ⇒ `ok=False` + 理由里点名 direction，且**确实没写**
   （⛔ 不猜方向，也⛔ 不静默跳过 —— 判不了 ≠ 通过）

## ⚠ 全部跑在 tmp 副本上（代理 config + 代理空库）—— 生产零写。
⚠⚠ **绝不拷生产库**：`fr.DB` 就是 `market_data.db`，实测 10.85 GB。
   见 `tests/test_add_observation.py` 的同一条血泪（第一版拷真库 ⇒ 把 C 盘写到 0 字节）。
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from src.agent import factor_pnl_tracker as t
from src.agent import factor_registry as fr

_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def proxy(monkeypatch, tmp_path):
    """CONFIG 与 registry DB 都指到 tmp。⚠ 空库 `_init_db()` 建表，⛔ 不拷生产。"""
    cfg = tmp_path / "obs-config.json"
    shutil.copy2(_ROOT / t.CONFIG, cfg)      # config 只有 7 KB, 拷它无害
    db = tmp_path / "reg.db"
    monkeypatch.setattr(fr, "DB", str(db))
    fr._init_db().close()
    monkeypatch.setattr(t, "CONFIG", str(cfg))
    # G-6：有效期日志也必须指到 tmp —— 否则每跑一次测试就往生产 `docs/` 追加一行
    monkeypatch.setattr(fr, "EXPIRY_LOG", str(tmp_path / "verdict-expiry.jsonl"))
    return cfg


def _obs(cfg: Path, name: str) -> dict | None:
    """从**盘上**读回那条观察条目 —— ⛔ 不读返回值自证（准则 32：量到的=写下的）。"""
    for e in json.loads(cfg.read_text(encoding="utf-8"))["factors"]:
        if e["name"] == name:
            return e
    return None


def _n_obs(cfg: Path) -> int:
    return len(json.loads(cfg.read_text(encoding="utf-8"))["factors"])


# ── 方向 1：PASS 真的写了 ──────────────────────────────────────────────────
def test_pass_with_direction_is_written(proxy):
    r = fr.record_verdict("probe_g7_pass", fr.VERDICT_PASS, "pytest", "probe",
                          direction="high", horizon=5)
    obs = r["observation"]
    assert obs["attempted"] is True and obs["ok"] is True, obs
    e = _obs(proxy, "probe_g7_pass")          # ⭐ 从盘上读回，⛔ 不信返回值
    assert e is not None, "判决 PASS 了，观察名单里却没有这条"
    assert e["trigger"] == "PASS"
    assert e["direction"] == "high"
    assert e["horizon"] == 5
    assert e["added_by"] == "pytest"
    # 判决上下文必须带过去（缺陷⑥：OOS 对账要看得见当初怎么被选进来的）
    assert e["is_context"]["verdict"] == "PASS"


# ── 方向 2：NARROW 也写，且 trigger 可分辨 ────────────────────────────────
def test_narrow_is_written_with_its_own_trigger(proxy):
    r = fr.record_verdict("probe_g7_narrow", fr.VERDICT_NARROW, "pytest", "probe",
                          direction="low")
    assert r["observation"]["ok"] is True, r["observation"]
    e = _obs(proxy, "probe_g7_narrow")
    assert e is not None and e["trigger"] == "NARROW", e


# ── 方向 3（反向夹逼）：FAIL 一条都不许写 ────────────────────────────────
def test_fail_writes_nothing(proxy):
    before = _n_obs(proxy)
    r = fr.record_verdict("probe_g7_fail", fr.VERDICT_FAIL, "pytest", "probe",
                          direction="high")     # ⚠ 连 direction 都给了，仍然不许写
    assert r["observation"]["attempted"] is False, r["observation"]
    assert r["observation"]["ok"] is None
    assert _n_obs(proxy) == before, "FAIL 竟然进了观察名单"
    assert _obs(proxy, "probe_g7_fail") is None


# ── 方向 4：缺 direction ⇒ 明说没写，且确实没写 ───────────────────────────
def test_missing_direction_is_explicit_and_does_not_guess(proxy):
    before = _n_obs(proxy)
    r = fr.record_verdict("probe_g7_nodir", fr.VERDICT_PASS, "pytest", "probe")
    obs = r["observation"]
    assert obs["attempted"] is True, obs
    assert obs["ok"] is False, f"缺 direction 竟然报成功: {obs}"
    assert "direction" in (obs["reason"] or ""), obs["reason"]
    # ⭐ 双向：不是「报了失败但其实写进去了」
    assert _n_obs(proxy) == before
    assert _obs(proxy, "probe_g7_nodir") is None
    # ⚠ 判决本身仍然落库（观察层缺失 ⛔ 不许回滚判决）
    assert r["state"] == fr.VERDICT_TO_STATE[fr.VERDICT_PASS]


# ── 异常必须被记录，⛔ 不许吞掉 ───────────────────────────────────────────
def test_exception_is_recorded_not_swallowed(proxy, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("模拟观察层写失败")
    monkeypatch.setattr(t, "add_observation", boom)
    r = fr.record_verdict("probe_g7_boom", fr.VERDICT_PASS, "pytest", "probe",
                          direction="high")
    obs = r["observation"]
    assert obs["attempted"] is True and obs["ok"] is False, obs
    assert "RuntimeError" in (obs["reason"] or ""), obs["reason"]
    # 判决已落库（桥失败不连坐判决）
    assert r["state"] == fr.VERDICT_TO_STATE[fr.VERDICT_PASS]


# ── 自证：写入是**经过桥**发生的，⛔ 不是别处默认行为 ─────────────────────
def test_bridge_calls_add_observation_exactly_once(proxy):
    """一次 PASS 判决 ⇒ `add_observation` **恰好被调用一次**。

    若把 `record_verdict` 里的桥整段删掉，这个计数是 **0** ⇒ 本条变红。
    ⚠ 它证的是「写入的**发起者在 `record_verdict` 内**」，⛔ 不是「本文件的断言恒成立」。

    ── 自证实测（2026-10-18，Python 3.11.9）──
    真版：`6 passed`。
    已知坏版（`PYTHONPATH=logs/tmp … -p _knownbad_g7`，把 `record_verdict` 换成一个
    **不调桥**的包装）⇒ `4 failed, 2 passed`（红的是 PASS/NARROW 三条 + 异常一条；
    仍绿的正是本条与 `test_fail_writes_nothing` —— 后者本来就不该触发桥）。
    ⚠ 该坏样本是**函数级替换**，不是逐字删块 ⇒ 本条在这版坏样本下仍绿（计数仍走真函数）。
    """
    import src.agent.factor_pnl_tracker as mod

    real = mod.add_observation
    calls = {"n": 0}

    def counting(*a, **k):
        calls["n"] += 1
        return real(*a, **k)

    mod.add_observation = counting
    try:
        fr.record_verdict("probe_g7_count", fr.VERDICT_PASS, "pytest", "probe",
                          direction="high")
        assert calls["n"] == 1, f"桥应恰好调用一次 add_observation，实际 {calls['n']}"
    finally:
        mod.add_observation = real
