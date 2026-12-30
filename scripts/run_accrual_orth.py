"""accrual_bs 的【正交性 + 组合边际】测量 (2026-09-24 分片作业, 只读诊断)。

⛔ 本脚本**不产出任何二值判决**(dead/死/没用)——作业定义要求三栏: 长处/缺点/正交性。
⛔ 不改因子定义(直接调用 `fl._accrual_bs`, 不复制不重写); ⛔ 不写库(market_data 只读打开)。
⛔ 不登记 FACTORS 到磁盘: accrual_bs 的登记只发生在**本进程内存**里(为让既有组合机制
   `backtest_composite` / `CompositeDefiner` 能按名引用它), 进程结束即消失。

三件事:
  A. 正交性(主产出): accrual_bs 与 `fl.FACTORS` 全集的 rank 相关。
     · 口径1(横截面, 决策相关): 逐日 Spearman, 取跨日**中位数**(组合是横截面用的, 这个口径
       才是「组合里有没有独立信息」的直接读数)。
     · 口径2(池化, 与既有仪器同口径): `factor_units._domination` 用的就是池化 rank 相关
       (concatenate 后 dropna 再算), 本脚本**逐字复用该函数**做交叉核对 + 在同一样本上另算
       池化值做对照。
     ⚠ 两个口径会给出不同的数(池化把「跨日水平差」也算进相关) ⇒ 报告里两个都出, 不混为一谈。
  B. 组合测试: 把 accrual_bs 加进 `scripts/run_combination.py` 的三个**既有**组合,
     走既有 `FactorBacktester.backtest_composite`(含 vs_best_single), 权重 ±1 两个方向都跑
     (避免单向断言), 并报**同口径**基线。
     ⚠ 口径陷阱已处理: accrual_bs 属 fundamental(available_since=2016-04-30), 而 C1/C2/C3 的
       分量都是 2016-01-04 ⇒ 加了 accrual 的组合起点自动后移到 2016-04-30。故基线**同时**跑
       自然 since 与 2016-04-30 两个口径, 两者的差只能叫「口径变化」, 不能叫「改善」。
  C. 喂靶(自证判据会红也会绿): 见 `_targets()`。

运行(重活, 与 run_combination 同惯例: 用 detached bat 起, 见 _run_accrual_orth_detached.bat):
  python -m scripts.run_accrual_orth --out generated_factors/accrual_orth.json
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.agent import factor_units as fu
from src.agent.factor_backtester import FactorBacktester

# 支配阈值 —— 与 `factor_units._domination` 逐字一致(不另立阈值)
DOMINANCE_R = 0.95
# 正交读数分档(作业单 §3: |r|>=0.95 被支配; |r|<0.5 有正交性; 中间照实说)
ORTHO_R = 0.50
# 逐日横截面相关的**最小当日可用样本**(与 factor_units 支配测试的 len(both)<30 同阈值)
MIN_XS_N = 30

# 既有组合(逐字取自 scripts/run_combination.py 的 COMBOS)
SIZE = {"factor": "size", "params": {}}
ANALYST = {"factor": "analyst_upside", "params": {}}
DTINST = {"factor": "dt_inst_net", "params": {"days": 10}}
H = 20
SELECTION = 0.10
NAN_ZERO = True  # 与 run_combination.py 一致(稠密+稀疏可叠加); ⛔ 别改成 False, 否则口径变
ACC = {"factor": "accrual_bs", "params": {}}

COMBOS = [
    ("C1_size+analyst+dtinst", [SIZE, ANALYST, DTINST], [-1, 1, 1]),
    ("C2_analyst+dtinst", [ANALYST, DTINST], [1, 1]),
    ("C3_size+analyst", [SIZE, ANALYST], [-1, 1]),
]

ACC_ENTRY = {
    "description": "应计(资产负债表口径) —— 内存登记, ⛔ 不落盘、不提交",
    "available_since": fl.AVAILABLE_SINCE["fundamental"],   # 2016-04-30
    "params": {},
    "compute": fl._accrual_bs,
    "unit": "ratio",
    "inputs": ["deducted_net_profit", "total_assets", "cfo_to_assets"],
}
ACC_SINCE = fl.AVAILABLE_SINCE["fundamental"]


# ── 口径1: 逐日横截面 Spearman ──────────────────────────────────────────────

def xs_rank_corr(a: np.ndarray, b: np.ndarray, dcodes: np.ndarray,
                 ndates: int) -> dict | None:
    """逐日横截面 Spearman, 返回跨日分布的摘要。dcodes=全局日期编码(与 a/b 同长)。"""
    m = np.isfinite(a) & np.isfinite(b)
    n_pairs = int(m.sum())
    if n_pairs < MIN_XS_N:
        return None
    aa, bb, c = a[m], b[m], dcodes[m]
    t = pd.DataFrame({"a": aa, "b": bb, "c": c})
    g = t.groupby("c", sort=True)
    ra = g["a"].rank().to_numpy()
    rb = g["b"].rank().to_numpy()
    cnt = np.bincount(c, minlength=ndates).astype(float)
    sa = np.bincount(c, weights=ra, minlength=ndates)
    sb = np.bincount(c, weights=rb, minlength=ndates)
    saa = np.bincount(c, weights=ra * ra, minlength=ndates)
    sbb = np.bincount(c, weights=rb * rb, minlength=ndates)
    sab = np.bincount(c, weights=ra * rb, minlength=ndates)
    with np.errstate(invalid="ignore", divide="ignore"):
        cov = sab - sa * sb / cnt
        va = saa - sa * sa / cnt
        vb = sbb - sb * sb / cnt
        r = cov / np.sqrt(va * vb)
    ok = (cnt >= MIN_XS_N) & np.isfinite(r)
    rr = r[ok]
    if len(rr) == 0:
        return None
    return {
        "caliber": "xs_daily_median",
        "r_median": round(float(np.median(rr)), 4),
        "r_mean": round(float(np.mean(rr)), 4),
        "r_p10": round(float(np.quantile(rr, 0.10)), 4),
        "r_p90": round(float(np.quantile(rr, 0.90)), 4),
        "r_abs_median": round(float(np.median(np.abs(rr))), 4),
        "frac_abs_ge_0.95": round(float((np.abs(rr) >= DOMINANCE_R).mean()), 4),
        "n_dates_used": int(len(rr)),
        "n_pairs": n_pairs,
        "is_constant_on_some_date": bool(((va == 0) | (vb == 0)).any()),
    }


def pooled_rank_corr(a: np.ndarray, b: np.ndarray) -> dict | None:
    """池化 Spearman(concatenate 后整体 rank, 与 factor_units._domination 同口径)。"""
    m = np.isfinite(a) & np.isfinite(b)
    n = int(m.sum())
    if n < MIN_XS_N:
        return None
    ra = pd.Series(a[m]).rank().to_numpy()
    rb = pd.Series(b[m]).rank().to_numpy()
    if ra.std() == 0 or rb.std() == 0:
        return None
    r = float(np.corrcoef(ra, rb)[0, 1])
    return {"caliber": "pooled", "r": round(r, 4), "n_pairs": n}


# ── 喂靶: 判据会红也会绿 ────────────────────────────────────────────────────

def _targets(fdf: pd.DataFrame, acc: pd.Series, rng: np.random.Generator,
             dates: np.ndarray) -> dict:
    """拿已知好/坏样本喂 `factor_units._domination`(既有仪器, 逐字复用), 贴出它真的红/绿。

    ⚠ `dates` 必须由调用方显式传入: `fl.compute_all_factors()` 只返回因子列(**无 date**),
      喂给 `_domination` 的 DataFrame 若自己塞一列 date, date 会参与「谁支配谁」的角逐
      (跨日水平结构让它可能拿高 rank 相关) ⇒ 污染喂靶结论。故 date 只走独立入参。

    T1(**应红**): accrual 的严格单调变换 ⇒ rank 相关 1.0 ⇒ 必须被判「被支配」。
    T2(**应绿**): 白噪声 ⇒ |r|≈0 ⇒ 必须**不**被判支配。
    T3(**口径分辨力**): 把 accrual **逐日内打乱**(值域与日期水平全保留, 只毁日内次序)
        ⇒ 逐日横截面相关必≈0; 而池化相关若显著>0, 说明池化吃的是「跨日水平结构」,
        **不是**横截面信息 ⇒ 两个口径确实不是同一件事(否则我没必要报两个)。
        ⚠ 这是我实测定下的构造: 先前一版用「日期水平偏移」猜错了方向(测得池化也≈0),
        见本分片喂靶输出, 故改成这个无需猜参数、且两个方向都能自证的构造。
    """
    out = {}
    t = fdf.copy()
    t["T1_dup"] = t["accrual_bs"] * 2.0 + 1.0
    t["T2_noise"] = rng.standard_normal(len(t))
    s = t["accrual_bs"].to_numpy(float).copy()
    dc0 = pd.factorize(dates)[0]
    for d in np.unique(dc0):
        sl = np.where(dc0 == d)[0]
        if len(sl) > 1:
            s[sl] = rng.permutation(s[sl])
    t["T3_dayshuffle"] = s

    dom_map = {d[0]: (d[1], d[2])
               for d in fu._domination(t, ["T1_dup", "T2_noise", "T3_dayshuffle"])}
    out["T1_dup_flagged"] = "T1_dup" in dom_map
    out["T1_dup_detail"] = dom_map.get("T1_dup")
    out["T2_noise_flagged"] = "T2_noise" in dom_map
    out["T2_noise_detail"] = dom_map.get("T2_noise")
    # T3: 池化 vs 逐日横截面
    nd = int(dc0.max()) + 1
    av = t["accrual_bs"].to_numpy(float)
    p3 = pooled_rank_corr(t["T3_dayshuffle"].to_numpy(float), av)
    x3 = xs_rank_corr(t["T3_dayshuffle"].to_numpy(float), av, dc0, nd)
    out["T3_pooled_r"] = p3["r"] if p3 else None
    out["T3_xs_median_r"] = x3["r_median"] if x3 else None
    out["T3_calibers_differ"] = bool(
        p3 is not None and x3 is not None
        and abs(x3["r_median"]) < 0.05 and abs(p3["r"]) > 0.30)
    return out


# ── 主流程 ─────────────────────────────────────────────────────────────────

def _dump(path: str, payload: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=str)


def main() -> int:
    ap = argparse.ArgumentParser(description="accrual_bs 正交性 + 组合边际")
    ap.add_argument("--out", default="generated_factors/accrual_orth.json")
    ap.add_argument("--skip-combos", action="store_true")
    ap.add_argument("--sample-days", type=int, default=300,
                    help="池化口径/喂靶用的尾部窗口(与 factor_units._load_sample 同默认)")
    ap.add_argument("--reuse-a", action="store_true",
                    help="若 --out 里已有 A 阶段结果则直接复用(省钱, 用于修复下游 bug 后重启)")
    ap.add_argument("--only-combo", default="C1",
                    help="只跑名字含该串的组合(默认 C1)。⚠ 一次 backtest_composite ≈10min"
                         "(含 vs_best_single 的单因子回测), 三个全跑要 ~3h ⇒ 默认只跑作业单点名的「一个组合」")
    args = ap.parse_args()

    rep: dict = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "stages": {}}
    if args.reuse_a and os.path.exists(args.out):
        with open(args.out, "r", encoding="utf-8") as f:
            old = json.load(f)
        if (old.get("stages") or {}).get("A_orthogonality_full"):
            rep["stages"]["A_orthogonality_full"] = old["stages"]["A_orthogonality_full"]
            rep["reused_from"] = args.out
            print(f"[orth] 复用 A 阶段 {len(rep['stages']['A_orthogonality_full'])} 行", flush=True)

    t0 = time.time()
    bt = FactorBacktester()
    data = bt._data()
    df = data["df"]
    n = len(df)
    print(f"[orth] df shape={df.shape}  load={time.time()-t0:.0f}s", flush=True)
    rep["df_shape"] = list(df.shape)
    rep["date_min"] = str(df["date"].min())
    rep["date_max"] = str(df["date"].max())
    rep["n_dates"] = int(df["date"].nunique())

    acc = fl._accrual_bs(df)
    accv = acc.to_numpy(dtype=float, na_value=np.nan)
    print(f"[orth] accrual_bs 非空={int(np.isfinite(accv).sum())}/{n} "
          f"median={np.nanmedian(accv):.6f}", flush=True)
    rep["accrual_nonnull"] = int(np.isfinite(accv).sum())
    rep["accrual_median"] = float(np.nanmedian(accv))

    dc, du = pd.factorize(df["date"], sort=True)
    nd = len(du)

    # ── A. 正交性: 全 44 因子 ───────────────────────────────────────────
    names = list(fl.FACTORS)
    rows = rep["stages"].get("A_orthogonality_full") or []
    done = {r.get("factor") for r in rows}
    for i, name in enumerate(names, 1):
        if name in done:
            continue
        ts = time.time()
        try:
            fv = fl.compute_factor(df, name).to_numpy(dtype=float, na_value=np.nan)
        except Exception as e:
            rows.append({"factor": name, "error": str(e)[:200]})
            print(f"  [{i:2d}/{len(names)}] {name:28s} ERROR {str(e)[:80]}", flush=True)
            continue
        x = xs_rank_corr(accv, fv, dc, nd)
        p = pooled_rank_corr(accv, fv)
        rows.append({"factor": name, "unit": fl.FACTORS[name].get("unit"),
                     "direction": fl.FACTOR_DIRECTION.get(name),
                     "coverage": round(float(np.isfinite(fv).mean()), 4),
                     "xs": x, "pooled_full": p})
        msg = f"  [{i:2d}/{len(names)}] {name:28s}"
        if x:
            msg += f" xs_med={x['r_median']:+.3f} p10={x['r_p10']:+.3f} p90={x['r_p90']:+.3f}"
        if p:
            msg += f" pooled={p['r']:+.3f}"
        print(msg + f"  ({time.time()-ts:.0f}s)", flush=True)
        del fv
        gc.collect()
    rep["stages"]["A_orthogonality_full"] = rows
    _dump(args.out, rep)
    print(f"[orth] A 阶段完成({len(rows)} 行), 已落盘 {args.out}", flush=True)

    # ── A2. 尾部窗口(既有仪器口径) + 喂靶 ────────────────────────────────
    all_dates = pd.Series(df["date"].unique()).sort_values().reset_index(drop=True)
    cut = all_dates.iloc[-args.sample_days]
    sub = df[df["date"] >= cut].copy()
    print(f"[orth] 尾部窗口 date>={cut} rows={len(sub)}", flush=True)
    fdf = fl.compute_all_factors(sub)
    fdf["accrual_bs"] = fl._accrual_bs(sub)
    sub_dates = sub["date"].to_numpy()
    rng = np.random.default_rng(20260924)
    rep["stages"]["targets"] = _targets(fdf, fdf["accrual_bs"], rng, sub_dates)
    print(f"[orth] 喂靶: {rep['stages']['targets']}", flush=True)

    # 既有仪器逐字复用: 把 accrual_bs 当「多输入因子」喂 _domination
    inst = fu._domination(fdf, ["accrual_bs"])
    rep["stages"]["instrument_domination_tail"] = inst
    print(f"[orth] 仪器 _domination(尾部{args.sample_days}日, 池化口径): {inst}", flush=True)

    # 同一样本上重算池化 + 逐日, 供与仪器交叉核对
    sac = fdf["accrual_bs"].to_numpy(float)
    sdc, sdu = pd.factorize(sub_dates, sort=True)
    tail_rows = []
    for name in names:
        if name not in fdf:
            continue
        fv = fdf[name].to_numpy(float)
        tail_rows.append({"factor": name,
                          "pooled": pooled_rank_corr(sac, fv),
                          "xs": xs_rank_corr(sac, fv, sdc, len(sdu))})
    rep["stages"]["A2_orthogonality_tail"] = tail_rows
    # 交叉核对: 我对 accrual_bs 算的池化 |r| 最大值 vs 仪器的报数
    best = max((r for r in tail_rows if r["pooled"]),
               key=lambda r: abs(r["pooled"]["r"]), default=None)
    rep["stages"]["xcheck_my_pooled_max"] = best
    if inst and best:
        same = (best["factor"] == inst[0][1]
                and abs(abs(best["pooled"]["r"]) - abs(inst[0][2])) < 0.005)
        rep["stages"]["xcheck_match"] = bool(same)
        print(f"[orth] 交叉核对(我的池化 vs 仪器): match={same} "
              f"我的max={best['factor']}@{best['pooled']['r']} 仪器={inst[0]}", flush=True)
    _dump(args.out, rep)
    del sub, fdf
    gc.collect()

    if args.skip_combos:
        print("[orth] --skip-combos, 结束", flush=True)
        return 0

    # ── B. 组合测试 ─────────────────────────────────────────────────────
    fl.FACTORS["accrual_bs"] = ACC_ENTRY          # ← 仅内存登记
    fl.FACTOR_DIRECTION["accrual_bs"] = "low"     # Sloan 原假设: 高应计→未来负收益
    print(f"[orth] 内存登记 accrual_bs (available_since={ACC_SINCE}); "
          f"FACTORS 现 {len(fl.FACTORS)} 条(进程退出即消失)", flush=True)

    def _run(comps, ws, since=None, tag=""):
        t = time.time()
        try:
            r = bt.backtest_composite(comps, ws, direction="high", selection=SELECTION,
                                      horizon=H, nan_zero=NAN_ZERO)
        except TypeError:
            # 该版本 backtest_composite 无 nan_zero 形参 ⇒ 照实标注并退回默认口径
            r = bt.backtest_composite(comps, ws, direction="high", selection=SELECTION, horizon=H)
            r["_nan_zero_note"] = "该调用未传 nan_zero(形参不存在)"
        te = r.get("test") or {}
        fu_ = r.get("full") or {}
        v = r.get("verdict") or {}
        rec = {
            "tag": tag, "components": [c["factor"] for c in comps], "weights": ws,
            "since_used": r.get("available_since"),
            "test_excess": te.get("excess_per_horizon"),
            "test_t": te.get("excess_t"),
            "test_net": te.get("excess_net_per_horizon"),
            "test_net_t": te.get("excess_net_t"),
            "train_net": (r.get("train") or {}).get("excess_net_per_horizon"),
            "train_net_t": (r.get("train") or {}).get("excess_net_t"),
            "ic_ir": te.get("ic_ir"),
            "dsr": v.get("dsr"),
            "pbo": (r.get("overfit") or {}).get("pbo"),
            "coverage": fu_.get("coverage"),
            "capacity_med_amount": fu_.get("capacity_med_amount"),
            "verdict": v.get("verdict"), "failed_gates": v.get("failed_gates"),
            "vs_best_single": r.get("vs_best_single"),
            "n_test_dates": te.get("n_dates"),
            "seconds": round(time.time() - t, 1),
        }
        print(f"  [{tag}] since={rec['since_used']} net={rec['test_net']} net_t={rec['test_net_t']} "
              f"t={rec['test_t']} dsr={rec['dsr']} cov={rec['coverage']} "
              f"verdict={rec['verdict']} ({rec['seconds']}s)", flush=True)
        if rec["vs_best_single"]:
            vb = rec["vs_best_single"]
            print(f"      vs_best_single: best={vb['best_factor']}({vb['best_direction']}) "
                  f"{vb['best_test_excess']} → composite {vb['composite_test_excess']} "
                  f"increment={vb['increment']}", flush=True)
        return rec

    combo_res = {"baselines_natural_since": {}, "null_arm_same_since": {},
                 "extended": {}, "drop_one": {}}
    rep["stages"]["B_combos"] = combo_res
    _dump(args.out, rep)

    sel = [(n, c, w) for n, c, w in COMBOS if args.only_combo in n]
    print(f"[orth] B 阶段只跑 {[n for n, _, _ in sel]} (--only-combo={args.only_combo})", flush=True)

    for name, comps, ws in sel:
        # ① 基线·自然 since(分量 max = 2016-01-04) —— 只用于**量窗口差本身**
        print(f"\n[orth] === 基线(自然 since=分量max) {name} ===", flush=True)
        combo_res["baselines_natural_since"][name] = _run(comps, ws, tag=f"{name}|base")
        _dump(args.out, rep)
        # ② **同口径空臂**: 分量表里带上 accrual 但**权重=0**。
        #    compute_composite 跳过 w=0 分量 ⇒ 组合序列与 ① 逐位相同;
        #    而 composite_available_since 遍历 components **不看权重** ⇒ since 被顶到 2016-04-30。
        #    ⇒ 这是与扩展臂**同起点、同组合、只差 accrual tilt**的干净对照, ⛔ 不是另一套机制。
        print(f"\n[orth] === 同口径空臂 {name}+accrual(w=0) ===", flush=True)
        combo_res["null_arm_same_since"][name] = _run(
            comps + [ACC], ws + [0], tag=f"{name}+accrual(w=0)|same_since")
        _dump(args.out, rep)
    for name, comps, ws in sel:
        for w in (-1, 1):
            tag = f"{name}+accrual(w={w:+d})"
            print(f"\n[orth] === 扩展 {tag} ===", flush=True)
            combo_res["extended"][tag] = _run(comps + [ACC], ws + [w], tag=tag)
            _dump(args.out, rep)

    # drop-one: 在「选中的第一个组合 + accrual(w=-1)」上, 去掉 accrual 的边际
    print(f"\n[orth] === drop-one marginal ({sel[0][0]} + accrual w=-1) ===", flush=True)
    c1c, c1w = sel[0][1] + [ACC], sel[0][2] + [-1]
    full = bt.backtest_composite(c1c, c1w, direction="high", selection=SELECTION,
                                 horizon=H, nan_zero=NAN_ZERO)
    full_net = ((full.get("test") or {}).get("excess_net_per_horizon"))
    drows = {"full_net": full_net}
    for i, (c, w) in enumerate(zip(c1c, c1w)):
        sub = bt.backtest_composite(c1c[:i] + c1c[i + 1:], c1w[:i] + c1w[i + 1:],
                                    direction="high", selection=SELECTION, horizon=H,
                                    nan_zero=NAN_ZERO)
        sn = ((sub.get("test") or {}).get("excess_net_per_horizon"))
        m = None if (full_net is None or sn is None) else round(full_net - sn, 6)
        drows[c["factor"]] = {"weight": w, "drop_net": sn, "marginal": m}
        print(f"  drop {c['factor']:20s} w={w:+d}: 去掉后 net={sn} → 边际={m}", flush=True)
    combo_res["drop_one"] = drows
    _dump(args.out, rep)

    try:
        import src.agent.factor_backtester as fbmod
        with open(fbmod._TRIAL_COUNT_PATH, "r", encoding="utf-8") as f:
            rep["trial_counter_after"] = json.load(f)
    except Exception:
        pass
    rep["elapsed_s"] = round(time.time() - t0, 1)
    _dump(args.out, rep)
    print(f"\n[orth] 全部完成 {rep['elapsed_s']}s → {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
