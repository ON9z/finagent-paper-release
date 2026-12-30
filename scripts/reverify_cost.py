"""成本口径重跑（`#362` / 账本行 `24`）—— 三口径里【成本】那一支。

为什么需要它
------------
`docs/factor-flip-abc-rules.md` §6「判决口径优先级（写死）」把 **成本** 列为
「1（最终 verdict）—— 最严，含 ILLIQ 非线性 + 印花税分档，**最终判决**」；
§99 逐字「成本口径的 B/C 数据尚未重跑（`#362` 未落地），『成本层』现在**不可用**」。
NW-t 与 0.7 split 两支各有脚本（`reverify_nw_t.py` / `reverify_split_0.7.py`），
⭐ **成本这一支没有** —— 本脚本补上它。

⚠ 为什么不能直接用 `bt.backtest()`
--------------------------------
`FactorBacktester.backtest()` 的签名里**没有 `dynamic_cost`** ⇒ **换不了成本口径**。
`reverify_nw_t.py` 逐字警告「将来真要跑成本敏感性(`#260`)，必须**同时**改这里和
`bt.backtest(...)` 的调用」。本脚本改走 `_backtest_series` **直接调用**
（本仓 `*_readonly.py` 既有范式）⇒ 把「两处」化成**一处**。

⚠ 只读契约：⛔ 不写 `factor_trial_count.json`
------------------------------------------
`bt.backtest()` 会调 `_increment_trial_count()` 写一个**只增不减**的计数器。
⚠ 该计数器**已不再驱动任何判决**（`DSR_N_TRIALS` 是常量），但本仓既有**四个**只读脚本
都逐字复刻 `backtest()` 的调用序列、**只删掉那一步** ⇒ 本脚本照做（`trial_index=None`）。

═══ 三层结构（⚠ 2026-10-05 依外部复核改形状，⛔ 别把三层揉成一行）═══
   ① measurement —— 一个配置点跑出来的一条**观测**（⛔ 不含任何翻转标记）
   ② comparison  —— 拿 candidate 去比 baseline，才谈 A/B/C / `zero_object` / 同口径
   ③ blocker     —— 任务完成 / 下游闸 / 第二阻塞，单独记
⚠ 旧版把 ①②③ 塞进一行 —— ⭐ 顾问指出：**单点测量没有「符号翻转」**，B/C 是
*成对比较*的结果；`zero_object` 同理。故落**两张表**（`.measurements.jsonl` / `.comparisons.jsonl`）。

═══ 同口径判定：fail-closed（⚠ 这是本脚本最容易出错的地方）═══
⭐ 规则（文档 §0 + 外复核一致）：**同口径不能只看 `caliber_family='cost'`**；
必须逐字段比对 **成本规则版本 / `dynamic_cost` / `cost_scale` / 测量定义**。
· 字段齐全且全同  ⇒ `same_caliber_baseline`（**唯一**能进 A/B/C 真翻转的档）
· 同规则、参数不同 ⇒ `parameter_change`（⚠ 敏感性/参数扰动，⛔ **不是翻转**）
· 规则或测量定义不同 ⇒ `caliber_change`（§0：口径变化，⛔ 不是翻转）
· **字段缺** ⇒ ⛔ **不许猜** ⇒ 保守返回 `zero_object:no_same_caliber_baseline`
  （⚠ 不得因为旧记录标签写着「成本」就自动升级为同口径）

用法
----
  python -X utf8 scripts/reverify_cost.py --probe              # 只跑 1 条，量单条耗时
  python -X utf8 scripts/reverify_cost.py --calibers production # ⭐ 默认：只跑生产点（基线）
  python -X utf8 scripts/reverify_cost.py --calibers all --factors live
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_backtester as fb
from src.agent import factor_flip as ff
from src.agent import factor_library as fl
from src.agent.factor_backtester import FactorBacktester

JSONL_MEAS = "scripts/_cost_rerun_measurements.jsonl"
JSONL_CMP = "scripts/_cost_rerun_comparisons.jsonl"
JSON = "scripts/_cost_rerun_results.json"

H_LIST = (5, 10, 20)
LIVE = ["size", "analyst_upside", "dt_inst_net", "insider_net", "smart_analyst"]
SELECTION = 0.10
CALIBER_FAMILY = "cost"

# ── 跑点（⚠ 这是一把【挑好的点】，⛔ 不是 scale × dynamic 的全交叉 × 积）─────
# label 只允许三值：production / sensitivity / static（外复核要求分开标，⛔ 不混）。
CALIBERS = [
    {"dynamic_cost": True,  "cost_scale": 1.0, "label": "production"},
    {"dynamic_cost": True,  "cost_scale": 0.5, "label": "sensitivity"},
    {"dynamic_cost": True,  "cost_scale": 1.5, "label": "sensitivity"},
    {"dynamic_cost": False, "cost_scale": 1.0, "label": "static"},
]

# 数出来的闸必须断言【下界】（否则它塌到 1 也全绿）
N_MIN_ROWS = 1

# ⚠ 比较所需的**必填元数据**（缺一 ⇒ fail-closed ⇒ zero_object）
REQUIRED_META = ("cost_model_rule_version", "dynamic_cost", "cost_scale",
                 "horizon", "universe_id", "nw_lag_rule")


def _f(v, nd=6):
    return None if v is None else round(float(v), nd)


def _rule_hash() -> tuple:
    """成本**规则**签名（⛔ 不含调用参数）—— 由常量组成 ⇒ 规则一变它就变。"""
    return tuple(getattr(fb, k) for k in fb.COST_CALIBER_FIELDS)


def _rule_version() -> str:
    return hashlib.sha256(repr(_rule_hash()).encode()).hexdigest()[:8]


def _config_hash(factor, h, dyn, scale, rule_v) -> str:
    """规则 × 参数 × 测量定义 ⇒ 一次运行的**完整配置指纹**。"""
    blob = repr((rule_v, bool(dyn), float(scale), factor, int(h),
                 SELECTION, CALIBER_FAMILY))
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def _code_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True,
            stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


# ═══════════════ ① measurement ═══════════════
def measure(bt, df, factor, direction, h, dyn, scale, tag,
            code_commit, data_version, exploratory):
    """逐字复刻 `FactorBacktester.backtest()`，⛔ 只删 `_increment_trial_count()`。

    ⚠ 返回的是**一条观测**：⛔ 无 sign_flip / significance_flip / zero_object
    （那些是 ② comparison 的字段）。
    """
    since = fl.FACTORS[factor]["available_since"]
    fv = fl.compute_factor(df, factor, None)
    r, raw, audit, contract = bt._backtest_series(
        df, fv, since, direction, SELECTION, h,
        sellable_exit=True, dynamic_cost=dyn,
        entry_lag=1, neutralize=fb.DEFAULT_NEUTRALIZE, cost_scale=scale,
    )
    base = {
        "run_id": uuid.uuid4().hex[:12],
        "caliber_family": CALIBER_FAMILY,
        "caliber_label": tag,
        "factor_id": factor, "direction": direction, "horizon": h,
        "dynamic_cost": bool(dyn), "cost_scale": float(scale),
        "cost_model_rule_version": _rule_version(),
        "cost_model_rule_hash": fb.cost_caliber_hash(dyn, scale),
        "config_hash": _config_hash(factor, h, dyn, scale, _rule_version()),
        "selection": SELECTION, "horizon_days": h,
        "universe_id": "market_data.db/qfq",       # 数据源标识（写死见 _data()）
        "nw_lag_rule": f"h={h}",                   # NW lag = horizon（见 _summ）
        "gate_version": "factor_backtester._verdict",
        "code_commit": code_commit, "data_version": data_version,
        "exploratory": bool(exploratory),
        "run_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": "ok",
    }
    if len(r) == 0:
        return dict(base, status="failed", reason="无足够样本(数据覆盖太短?)")
    res = bt._finalize(r, raw, {
        "factor": factor, "params": {}, "direction": direction,
        "selection": SELECTION, "horizon_days": h, "available_since": since,
        "trial_index": None,       # ⛔ 不调 _increment_trial_count()（本脚本存在理由）
        "neutralize": fb.DEFAULT_NEUTRALIZE,
    }, audit=audit, contract=contract)
    te = res.get("test", {}) or {}
    fu = res.get("full", {}) or {}
    vd = res.get("verdict", {}) or {}
    rs = res.get("regime_stability", {}) or {}
    return dict(base,
                net_excess=_f(te.get("excess_net_per_horizon"), 8),
                t_nw=_f(te.get("excess_net_t"), 4),
                t_naive=_f(te.get("excess_net_t_naive"), 4),
                gross_excess=_f(te.get("excess_per_horizon"), 8),
                gross_t=_f(te.get("excess_t"), 4),
                verdict=vd.get("verdict"),
                dsr=_f(vd.get("dsr"), 6),
                failed_gates_json=vd.get("failed_gates", []),
                regime_worst_json=rs.get("worst_verdict"),
                regime_results_json={k: rs.get(k) for k in
                                     ("verdicts", "worst_verdict", "n_regimes")
                                     if k in rs},
                coverage=_f(fu.get("coverage"), 6),
                n_days=fu.get("n_dates"))


# ═══════════════ ② comparison（⚠ 唯一的 A/B/C 入口）═══════════════
def _missing_meta(m) -> list:
    return [k for k in REQUIRED_META if m.get(k) in (None, "")]


def compare(cand, all_meas):
    """拿 candidate 去比同 (factor, horizon, caliber_family) 的**更早**一条观测。"""
    older = [m for m in all_meas
             if m.get("factor_id") == cand.get("factor_id")
             and m.get("horizon") == cand.get("horizon")
             and m.get("caliber_family") == cand.get("caliber_family")
             and m.get("run_timestamp", "") < cand.get("run_timestamp", "")
             and m.get("run_id") != cand.get("run_id")
             and m.get("status") == "ok"]
    base = {
        "comparison_id": uuid.uuid4().hex[:12],
        "candidate_run_id": cand.get("run_id"),
        "baseline_run_id": None,
        "same_caliber_family": None, "same_cost_rule": None,
        "same_cost_params": None, "same_measurement_definition": None,
        "A_verdict_flip": None, "B_sign_flip": None, "C_sig_flip": None,
        "policy_version": "factor-flip-abc-rules §0",
    }
    if not older:
        return dict(base, equivalence_status=ff.ZERO_NO_BASELINE,
                    comparison_type="none", reason="无更早的同族观测（本条即首测）")
    b = max(older, key=lambda m: m.get("run_timestamp", ""))
    base["baseline_run_id"] = b.get("run_id")

    miss = _missing_meta(b)
    if miss:   # ⛔ fail-closed：缺字段【不许】猜
        return dict(base, equivalence_status=ff.ZERO_NO_BASELINE,
                    comparison_type="none",
                    reason=f"baseline 缺必填元数据 {miss} ⇒ 保守判非同一口径")

    same_family = b.get("caliber_family") == cand.get("caliber_family")
    same_rule = (b.get("cost_model_rule_version") == cand.get("cost_model_rule_version"))
    same_params = (b.get("dynamic_cost") == cand.get("dynamic_cost")
                   and b.get("cost_scale") == cand.get("cost_scale"))
    same_meas = (b.get("universe_id") == cand.get("universe_id")
                 and b.get("nw_lag_rule") == cand.get("nw_lag_rule")
                 and b.get("gate_version") == cand.get("gate_version")
                 and b.get("selection") == cand.get("selection"))
    base.update(same_caliber_family=same_family, same_cost_rule=same_rule,
                same_cost_params=same_params,
                same_measurement_definition=same_meas)

    if same_family and same_rule and same_params and same_meas:
        bn, cn = b.get("net_excess"), cand.get("net_excess")
        bt_, ct = b.get("t_nw"), cand.get("t_nw")
        return dict(base, equivalence_status=ff.CLASS_SAME,
                    comparison_type="flip_test",
                    A_verdict_flip=(b.get("verdict") != cand.get("verdict")),
                    B_sign_flip=(None if bn is None or cn is None
                                 else (bn > 0) != (cn > 0)),
                    C_sig_flip=(None if bt_ is None or ct is None
                                else (abs(bt_) >= ff.T_SIG) != (abs(ct) >= ff.T_SIG)),
                    reason="同族+同规则+同参数+同测量定义 ⇒ 唯一可进真翻转的档")
    if same_family and same_rule and not same_params:
        return dict(base, equivalence_status="not_same_caliber_baseline",
                    comparison_type="parameter_change",
                    reason="同成本规则但 dynamic_cost/cost_scale 不同 ⇒ 参数扰动，⛔ 非翻转")
    return dict(base, equivalence_status="not_same_caliber_baseline",
                comparison_type=ff.CLASS_CALIBER,
                reason="成本规则版本或测量定义变了 ⇒ 口径变化(§0)，⛔ 非翻转")


# ═══════════════ 驱动 ═══════════════
def _load(path):
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    return out


def _key(m):
    return (m.get("factor_id"), m.get("direction"), m.get("horizon"),
            m.get("dynamic_cost"), m.get("cost_scale"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibers", default="production",
                    help="production(默认) | all | 逗号分隔标签(production,sensitivity,static)")
    ap.add_argument("--factors", choices=["live", "all"], default="live")
    ap.add_argument("--horizons", default="5,10,20")
    ap.add_argument("--probe", action="store_true", help="只跑 1 条并报耗时")
    a = ap.parse_args()

    if a.calibers == "all":
        cals = CALIBERS
    else:
        want = {x.strip() for x in a.calibers.split(",")}
        cals = [c for c in CALIBERS if c["label"] in want]
    if not cals:
        print(f"⛔ --calibers={a.calibers} 没匹配到任何跑点", file=sys.stderr)
        return 2

    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    df = bt._data()["df"]
    data_version = f"{df['date'].max()}|rows={len(df)}"
    code_commit = _code_commit()
    print(f"== 数据载入 {time.time()-t0:.0f}s | 行 {len(df)} | "
          f"{df['date'].min()} ~ {df['date'].max()} | commit {code_commit} ==", flush=True)
    print(f"== 跑点 {[c['label'] for c in cals]} | 规则版本 {_rule_version()} ==", flush=True)

    horizons = [int(x) for x in a.horizons.split(",") if x.strip()]
    factors = LIVE if a.factors == "live" else list(fl.FACTORS)
    exploratory = (a.factors == "live")     # ⚠ 只跑子集 ⇒ 标 exploratory

    jobs = [(fac, fl.factor_direction(fac), h, c)
            for fac in factors for h in horizons for c in cals]
    if a.probe:
        jobs = jobs[:1]
        print("\n== PROBE: 只跑 1 条 ==", flush=True)
    else:
        done = {_key(m) for m in _load(JSONL_MEAS) if m.get("status") == "ok"}
        jobs = [j for j in jobs
                if (j[0], j[1], j[2], j[3]["dynamic_cost"], j[3]["cost_scale"]) not in done]
        print(f"\n== 待跑 {len(jobs)} 条（已跑的同配置跳过）==", flush=True)

    print(f"{'factor':16s} {'dir':4s} {'h':>2s} {'label':12s} {'净超额':>12s} "
          f"{'net_t':>8s} {'判决':>5s} {'耗时':>7s}", flush=True)

    n_new, n_cmp, t_start = 0, 0, time.time()
    all_meas = _load(JSONL_MEAS)
    with open(JSONL_MEAS, "a", encoding="utf-8") as mf, \
            open(JSONL_CMP, "a", encoding="utf-8") as cf:
        for (fac, d, h, c) in jobs:
            t1 = time.time()
            try:
                m = measure(bt, df, fac, d, h, c["dynamic_cost"],
                            c["cost_scale"], c["label"], code_commit,
                            data_version, exploratory)
            except Exception as e:
                m = {"run_id": uuid.uuid4().hex[:12], "factor_id": fac,
                     "direction": d, "horizon": h,
                     "dynamic_cost": c["dynamic_cost"], "cost_scale": c["cost_scale"],
                     "caliber_label": c["label"], "status": "failed",
                     "reason": f"{type(e).__name__}: {e}",
                     "run_timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
                print(f"{fac:16s} {d:4s} {h:>2d} {c['label']:12s}  异常 {m['reason']}",
                      flush=True)
                mf.write(json.dumps(m, ensure_ascii=False) + "\n"); mf.flush()
                continue
            mf.write(json.dumps(m, ensure_ascii=False) + "\n"); mf.flush()
            n_new += 1
            all_meas.append(m)
            if m["status"] == "ok":
                cmp_ = compare(m, all_meas)
                cf.write(json.dumps(cmp_, ensure_ascii=False) + "\n"); cf.flush()
                n_cmp += 1
            print(f"{fac:16s} {d:4s} {h:>2d} {c['label']:12s} "
                  f"{str(m.get('net_excess')):>12s} {str(m.get('t_nw')):>8s} "
                  f"{str(m.get('verdict')):>5s} {time.time()-t1:>6.1f}s", flush=True)

    # ── 汇总 ──
    meas = [m for m in _load(JSONL_MEAS) if m.get("status") == "ok"]
    cmps = _load(JSONL_CMP)
    by_status = {}
    for c in cmps:
        by_status[c.get("equivalence_status")] = by_status.get(c.get("equivalence_status"), 0) + 1
    print(f"\n== measurements {len(meas)}（本次新增 {n_new}）| comparisons {len(cmps)} ==",
          flush=True)
    print(f"== 比较分档: {by_status} ==", flush=True)
    flips = [c for c in cmps if c.get("equivalence_status") == ff.CLASS_SAME
             and (c.get("A_verdict_flip") or c.get("B_sign_flip") or c.get("C_sig_flip"))]
    print(f"⭐ 真翻转（仅 same_caliber_baseline 档）: {len(flips)} 条", flush=True)
    for c in flips[:40]:
        print(f"   {c['candidate_run_id']} vs {c['baseline_run_id']}  "
              f"A={c['A_verdict_flip']} B={c['B_sign_flip']} C={c['C_sig_flip']}", flush=True)

    # ═══ ③ blocker / status（⚠ 外复核要求：⛔ 不写「成本层可用」）═══
    out = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "code_commit": code_commit, "data_version": data_version,
        "calibers_run": [c["label"] for c in cals],
        "exploratory": exploratory,
        "n_measurements": len(meas), "n_comparisons": len(cmps),
        "comparison_status_counts": by_status,
        "true_flips": len(flips),
        "task": {
            "task_id": "cost_caliber_rerun_script",
            "state": "DONE" if n_new > 0 else "NO_NEW_RUNS",
            "deliverable": ["scripts/reverify_cost.py",
                            JSONL_MEAS, JSONL_CMP],
            "claim": ("脚本已补；已跑口径 = %s；因子集 = %s"
                      % ([c["label"] for c in cals],
                         "5 live(exploratory)" if exploratory else "all")),
            "NOT_claimed": "成本层 B/C 数据【完整】重跑（⚠ 仅跑了上述范围）",
        },
        "blockers": [
            {"id": "cost_caliber_rerun_script_missing",
             "state": "RESOLVED" if n_new > 0 else "OPEN",
             "resolved_by": "scripts/reverify_cost.py"},
            {"id": "capacity_min_amount_falsified(C13)",
             "state": "OPEN", "note": "与成本口径无关的第二阻塞"},
        ],
        "downstream_gate_W59": {
            "state": False,
            "false_due_to": ["capacity_min_amount_falsified(C13)"],
            "not_due_to": ["cost_caliber_rerun_script_missing"],
        },
    }
    with open(JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\n落盘 {JSONL_MEAS} / {JSONL_CMP} / {JSON} | 总耗时 {time.time()-t_start:.0f}s",
          flush=True)
    if len(meas) < N_MIN_ROWS:
        print(f"⛔ 有效观测 {len(meas)} < 下界 {N_MIN_ROWS} ⇒ 成本层未落地", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
