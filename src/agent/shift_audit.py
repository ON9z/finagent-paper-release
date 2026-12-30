"""shift(h) 消费方自动化审计 (#214).

动机: param_tuner 曾有一个 look-ahead 漏洞 —— `net[t]` 是「前向 h 日超额收益」(入场 t+1,
离场 t+h, 在 t 时**尚未实现**), 但旧版 `_prep_inputs` 用 `.shift(1)` 派生 roll_*(近期均值/方差/
累计边), 等于在 t 时偷看了 net[t-1](其实现在 t-1+h)。5 个因子自身态干预(kelly/own_vol_target/
own_dd_off/own_ma/shrink_kelly)全被污染, 死因子被 own_ma 翻成 +0.3~0.6 的幻觉。已修 shift(h)。

本模块做两件事, 让这类 bug 无法静默回归:
  1. **消费方枚举**: 把所有读 forward 序列(excess_net/net)的地方分类为
     conditioning(条件化决策, 须 shift(h)) / evaluation(净收益评估, 无需 shift) /
     record-only(事后描述, 允许看全样本但禁 gate)。每个都点到文件:行 + 判决。
  2. **前视泄漏探针**: 对 12 干预逐一注入「未来尖峰」, 断言尖峰只影响 t≥t0+h 的权重,
     绝不影响 t<t0+h。probe 自身有 power 自检(会故意造一个 shift(1) 版, 证明它能抓到 bug)。

铁律(与 factor_backtester/param_tuner 注释一致):
  前向 h 日序列在「t 时已实现」的最近可用元素是 net[t-h] —— 任何用它条件化 t 时刻决策的
  代码必须 shift(h); shift(1) 是 look-ahead。evaluation(net·w 全样本)与 record-only 除外。

用法:
  python -m src.agent.shift_audit            # 打印消费方枚举 + 12 干预探针报告
  python -m src.agent.shift_audit --self-test
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import param_tuner as pt

H = 20
SPIKE = 10.0          # 未来尖峰幅度(相对 0.001 漂移, 巨大)
PROBE_N = 600         # 合成序列长度
PROBE_WIN = 60        # roll_* 窗口


# ── 消费方枚举(手工维护, 每个都点验过) ─────────────────────────────────────
CONSUMERS = [
    # (文件:行, 消费方式, 类别, 判决)
    ("param_tuner.py:210", "_prep_inputs: s=net.shift(h) → roll_mean/var/std/sum/var_long",
     "conditioning", "✅ shift(h) 正确(12 干预统一入口)"),
    ("param_tuner.py:224-267", "_weight: 5 own 读 roll_* / 7 market 只读 market+dd",
     "conditioning", "✅ 消费方; own 走 shift(h) 后的 roll_*, market 不碰 net"),
    ("constraint_judge.py:89", "_weight_series → pt._prep_inputs + pt._weight",
     "conditioning", "✅ 继承 _prep_inputs 的 shift(h)"),
    ("constraint.py:117", "constraint 干预 action → pt._prep_inputs",
     "conditioning", "✅ 继承 _prep_inputs(见 constraint.py:227 注释)"),
    ("constraint_robustness.py:202", "_weight_series 条件化; net 另作 net·w 评估",
     "conditioning+evaluation", "✅ 条件化走 _weight_series; 评估无需 shift"),
    ("constraint_judge.py:461", "net = excess_net → net·w 评估(block bootstrap/sharpe)",
     "evaluation", "✅ 评估用全样本 net·w, 无 look-ahead"),
    ("constraint_judge.py:386-388", "r_fc excess_net → check_multiaxis(诊断)",
     "evaluation", "✅ 诊断, 非决策"),
    ("factor_env_map.py:82-86", "check_multiaxis / 单轴平台(诊断)",
     "evaluation", "✅ 诊断, 非决策"),
    ("factor_env_map.py:359-361", "secular: rolling 500d mean + full-sample peak/decay",
     "record-only", "⚠ 允许看全样本(事后描述), 但绝不可接 gate(decay 用了全样本 peak)"),
    ("factor_backtester.py:1078", "excess_net → neutralize 对照(评估)",
     "evaluation", "✅ 评估"),
]


def _synthetic(h: int = H, n: int = PROBE_N, seed: int = 0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-02", periods=n)
    market = pd.Series(np.cumsum(rng.normal(0, 0.008, n)) + 10.0, index=dates)
    net = rng.normal(0.001, 0.02, n)  # 正漂移 → own 干预权重非平凡
    return net, dates, market


def probe_intervention(name: str, h: int = H, n: int = PROBE_N, seed: int = 0) -> dict:
    """对单个干预跑前视泄漏探针。返回 {dim, unchanged_before, changed_after, verdict}。"""
    spec = pt.INTERVENTIONS[name]
    dim = spec["dim"]
    p = (spec["lo"] + spec["hi"]) / 2.0
    if name in ("ma_filter", "own_ma", "ema_filter", "state_switch"):
        p = float(int(p) or 1)

    net, dates, market = _synthetic(h, n, seed)
    t0 = n // 2

    w_base = pt._weight(name, p, pt._prep_inputs(net, dates, market, h))

    net2 = net.copy()
    net2[t0] += SPIKE
    w_probe = pt._weight(name, p, pt._prep_inputs(net2, dates, market, h))

    w_base = np.asarray(w_base, dtype=float)
    w_probe = np.asarray(w_probe, dtype=float)
    unchanged_before = np.allclose(w_base[:t0 + h], w_probe[:t0 + h], equal_nan=True)

    if dim == "own":
        # 尖峰 net[t0] 在 t0+h 才实现 → 只影响 t≥t0+h 的 roll_* → 权重在 [t0+h, t0+h+win) 必变
        changed_after = not np.allclose(w_base[t0 + h:t0 + h + PROBE_WIN],
                                        w_probe[t0 + h:t0 + h + PROBE_WIN], equal_nan=True)
        ok = unchanged_before and changed_after
    else:  # market: 不消费 net → 尖峰应完全不改变权重
        changed_after = np.allclose(w_base, w_probe, equal_nan=True)
        ok = unchanged_before and changed_after

    verdict = "PASS" if ok else "FAIL"
    return {"name": name, "dim": dim, "unchanged_before": bool(unchanged_before),
            "changed_after": bool(changed_after), "verdict": verdict}


def audit(h: int = H) -> dict:
    return [probe_intervention(name, h) for name in pt.INTERVENTIONS]


def render(results: list[dict]) -> str:
    L = ["## 消费方枚举(forward 序列: excess_net / net)", ""]
    L.append("| 位置 | 消费方式 | 类别 | 判决 |")
    L.append("|---|---|---|---|")
    for loc, how, cat, verdict in CONSUMERS:
        L.append(f"| `{loc}` | {how} | {cat} | {verdict} |")
    L.append("")
    L.append("## 前视泄漏探针(12 干预, 未来尖峰 net[t0]+=10)")
    L.append("")
    L.append("> 铁律: 尖峰在 t0 时尚未实现(其窗口 t0+1..t0+h 走完于 t0+h), 只应影响 t≥t0+h 的权重。")
    L.append("> own=自身态(消费 net, 须 shift(h)); market=市场态(不消费 net, 尖峰应零影响)。")
    L.append("")
    L.append("| 干预 | 维度 | t<t0+h 不变 | t≥t0+h 传播/隔离 | 判决 |")
    L.append("|---|---|---|---|---|")
    for r in results:
        L.append(f"| `{r['name']}` | {r['dim']} | {'✅' if r['unchanged_before'] else '❌'} "
                 f"| {'✅' if r['changed_after'] else '❌'} | {r['verdict']} |")
    n_pass = sum(1 for r in results if r["verdict"] == "PASS")
    L.append("")
    L.append(f"**{n_pass}/{len(results)} 干预无前视泄漏。**")
    return "\n".join(L)


def _self_test():
    """probe 自身 power 检验: 故意造 shift(1) 版 _prep_inputs, 断言探针能抓到 look-ahead。"""
    orig = pt._prep_inputs

    def buggy(net, dates, market, h=H):
        out = orig(net, dates, market, h)
        # 用 shift(1) 重新派生 roll_*(模拟旧 bug), 保持其余字段
        s = pd.Series(net, index=dates).shift(1)
        out["roll_mean"] = s.rolling(60, min_periods=20).mean().values
        out["roll_var"] = s.rolling(60, min_periods=20).var().values
        out["roll_std"] = s.rolling(60, min_periods=20).std().values
        out["roll_sum"] = s.rolling(60, min_periods=20).sum().values
        out["roll_var_long"] = s.rolling(250, min_periods=60).var().values
        return out

    pt._prep_inputs = buggy
    try:
        caught = [r["name"] for r in audit() if r["verdict"] == "FAIL" and r["dim"] == "own"]
        # 旧 bug 下, 自身态应全部 FAIL(尖峰在 t0 就漏到 t0+1 的权重)
        assert len(caught) == 5, f"探针应抓到 5 个自身态 look-ahead, 实抓 {len(caught)}: {caught}"
    finally:
        pt._prep_inputs = orig

    # 恢复后: 全部 PASS
    res = audit()
    assert all(r["verdict"] == "PASS" for r in res), \
        f"修复后应全 PASS, 实: {[r['name'] for r in res if r['verdict']!='PASS']}"
    print("✅ shift_audit 自检过: 探针有 power(抓得到 shift(1) 旧 bug 的 5 个自身态) + 修复后 12/12 PASS")


def main():
    ap = argparse.ArgumentParser(description="shift(h) 消费方自动化审计")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        _self_test()
        return
    print(render(audit()))


if __name__ == "__main__":
    main()
