# -*- coding: utf-8 -*-
"""2.16 历史风险事件面板：规则 + 逻辑回归 + XGBoost 强基线（时间外 test）。

用法:
  python -X utf8 scripts/_mc4_redflag_baseline.py --selftest
  python -X utf8 scripts/_mc4_redflag_baseline.py --run
"""
from __future__ import annotations

import argparse
import json
import pathlib
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"


def metrics(y, p) -> dict:
    import numpy as np
    from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve, brier_score_loss

    y = np.asarray(y, dtype=int); p = np.asarray(p, dtype=float)
    out = {"n": int(len(y)), "pos": int(y.sum()), "pos_rate": round(float(y.mean()), 4) if len(y) else None}
    if len(set(y.tolist())) < 2:
        out["note"] = "single_class"
        return out
    out.update({
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "brier": round(float(brier_score_loss(y, np.clip(p, 0, 1))), 4),
    })
    fpr, tpr, _ = roc_curve(y, p)
    for q in (0.01, 0.05):
        idx = np.where(fpr <= q)[0]
        out[f"recall_at_fpr_{q:.0%}"] = round(float(tpr[idx].max()), 4) if len(idx) else None
    # 10-bin ECE
    bins = np.linspace(0, 1, 11)
    ece = 0.0
    for i in range(10):
        m = (p >= bins[i]) & (p < bins[i + 1] if i < 9 else p <= 1.0)
        if m.sum():
            ece += (m.mean()) * abs(y[m].mean() - p[m].mean())
    out["ece10"] = round(float(ece), 4)
    return out


def rule_score(r: dict) -> float:
    f = r.get("features", {})
    s = 0.0
    def g(k):
        v = f.get(k)
        return float(v) if v is not None else None
    if g("debt_ratio") is not None and g("debt_ratio") > 0.7: s += 1
    if g("ocf_to_np") is not None and g("ocf_to_np") < 0: s += 1
    if g("ar_to_rev") is not None and g("ar_to_rev") > 0.3: s += 1
    if g("inv_to_rev") is not None and g("inv_to_rev") > 0.3: s += 1
    if g("goodwill_to_equity") is not None and g("goodwill_to_equity") > 0.3: s += 1
    if g("roe") is not None and g("roe") < 0: s += 1
    if g("np_yoy") is not None and g("np_yoy") < -50: s += 1
    if g("net_margin") is not None and g("net_margin") < 0: s += 1
    if float(r.get("prior_major_365d") or 0) > 0: s += 1
    return s


def run(panel_path: pathlib.Path, out_path: pathlib.Path, label: str = "label_first_180d") -> int:
    import numpy as np
    import pandas as pd
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    import xgboost as xgb

    rows = [json.loads(l) for l in panel_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    recs = []
    for r in rows:
        f = dict(r.get("features") or {})
        f["prior_major_365d"] = r.get("prior_major_365d", 0)
        f["prior_any_365d"] = r.get("prior_any_365d", 0)
        recs.append({"split": r["split"], "symbol": r.get("symbol"), "y": int(r.get(label, 0) or 0),
                     "y_any": int(r.get("label_major_180d", 0) or 0), **{k: f.get(k) for k in f}})
    df = pd.DataFrame(recs)
    base_cols = [c for c in df.columns if c not in ("split", "symbol", "y", "y_any")]
    feat_cols = [c for c in base_cols if pd.api.types.is_numeric_dtype(df[c])]
    df[feat_cols] = df[feat_cols].apply(pd.to_numeric, errors="coerce")
    tr = df[df.split == "train"]; ca = df[df.split == "calib"]; te = df[df.split == "test"]
    res = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "panel": str(panel_path),
           "n_rows": int(len(df)), "by_split": {s: int((df.split == s).sum()) for s in ("train", "calib", "test")},
           "label": label, "features": feat_cols, "baselines": {}, "ablations": {}}
    if len(tr) < 20 or len(te) < 20 or tr["y"].nunique() < 2:
        res["error"] = "insufficient_train_or_test"
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("BASELINE_SKIP", res); return 0
    # rules (use symbol-free row; rule_score expects features)
    for sp_name in ("train", "calib", "test"):
        rs = [r for r in rows if r["split"] == sp_name]
        score = np.array([rule_score(r) for r in rs], dtype=float)
        y = np.array([int(r.get(label, 0) or 0) for r in rs])
        if len(y):
            res["baselines"].setdefault("rules", {})[sp_name] = metrics(y, score)
    # baseline models and ablations
    feature_sets = {
        "full": feat_cols,
        "fin_only": [c for c in feat_cols if c not in ("prior_major_365d", "prior_any_365d")],
        "prior_only": [c for c in feat_cols if c in ("prior_major_365d", "prior_any_365d")],
    }
    for fs_name, cols in feature_sets.items():
        if not cols:
            continue
        logit = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced"))
        logit.fit(tr[cols], tr["y"])
        for sp_name, ds in (("calib", ca), ("test", te)):
            if len(ds) and ds["y"].nunique() >= 2:
                p = logit.predict_proba(ds[cols])[:, 1]
                res["ablations"].setdefault(fs_name, {}).setdefault("logistic", {})[sp_name] = metrics(ds["y"], p)
        clf = xgb.XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.9,
                                colsample_bytree=0.9, eval_metric="logloss", random_state=20261218,
                                n_jobs=4, scale_pos_weight=max(1.0, float((tr["y"] == 0).sum()) / max(1, int(tr["y"].sum()))))
        clf.fit(tr[cols], tr["y"])
        for sp_name, ds in (("calib", ca), ("test", te)):
            if len(ds) and ds["y"].nunique() >= 2:
                p = clf.predict_proba(ds[cols])[:, 1]
                res["ablations"].setdefault(fs_name, {}).setdefault("xgboost", {})[sp_name] = metrics(ds["y"], p)
        if fs_name == "full":
            try:
                imp = sorted(zip(cols, clf.feature_importances_.tolist()), key=lambda x: -x[1])[:15]
                res["xgb_feature_importance_top15"] = [[k, round(float(v), 4)] for k, v in imp]
            except Exception:
                pass
    res["baselines"] = res["ablations"].get("full", {})
    out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("BASELINE_RESULTS", json.dumps(res, ensure_ascii=False))
    return 0


def selftest() -> int:
    m = metrics([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9])
    assert m["roc_auc"] == 1.0 and m["pr_auc"] == 1.0, m
    assert rule_score({"features": {"debt_ratio": 0.8}, "prior_major_365d": 0}) == 1
    print("REDFLAG_BASELINE_SELFTEST PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--panel", default=str(TMP / "_redflag_panel_grouped.jsonl"))
    ap.add_argument("--out", default=str(TMP / "_redflag_baseline_grouped_results.json"))
    ap.add_argument("--label", default="label_first_180d")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if a.run:
        return run(pathlib.Path(a.panel), pathlib.Path(a.out), a.label)
    ap.print_help(); return 0


if __name__ == "__main__":
    raise SystemExit(main())
