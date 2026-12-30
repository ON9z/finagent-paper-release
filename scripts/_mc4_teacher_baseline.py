# -*- coding: utf-8 -*-
"""E4：老师同信息基线（读既有 DeepSeek 工件，⛔ 不新调 API）。

面：
- 方向 predict_v1：`_predict_teacher.json`（600 条，gold up/down/flat）
- 波动 predict_v2：`_predict_v2_teacher.json`（600 条，gold 高/中/低）
  + `_predict_v2_vol_staging.json`（9164 条，含 past_label 持续基线）

判据：
- 方向：accuracy ≥ 多数类+5pp 且 McNemar p<0.05；BSS 作辅助。
- 波动：BSS≥0.05 或 accuracy > 持续基线+5pp 且 McNemar p<0.05。
- 老师输出 label-only ⇒ ECE 只报退化值；⛔ 不假装有概率。
- 自检：重算 n_correct 必须与 meta.n_ok 一致；否则本件红。
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys
from datetime import datetime

import numpy as np

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MC4 = ROOT / "logs" / "tmp" / "_mc4"
CONTRACT_HASH = "2bea312d74e72e0503ab51608d1266fc151dd402a7af1b3a7a8b2affbad61f2b"

DIR_CLASSES = ("up", "down", "flat")
VOL_CLASSES = ("高", "中", "低")
EPS = 1e-3


def _load(name: str) -> dict:
    return json.loads((MC4 / name).read_text(encoding="utf-8"))


def _parse_label(content: str):
    if not content or not str(content).strip():
        return None
    s = str(content).strip()
    try:
        d = json.loads(s)
        if isinstance(d, dict) and "label" in d:
            return str(d["label"]).strip()
    except Exception:  # noqa: BLE001
        pass
    m = re.search(r'"label"\s*:\s*"([^"]+)"', s)
    return m.group(1).strip() if m else None


def _norm_dir(x):
    return str(x).strip().lower() if x is not None else None


def _onehot(label, classes):
    return np.array([1.0 if label == c else 0.0 for c in classes], dtype=float)


def _uniform(classes):
    return np.ones(len(classes), dtype=float) / len(classes)


def _q(label, classes):
    return _uniform(classes) if label is None else _onehot(label, classes)


def _brier2(y_true, q, classes):
    return float(np.sum((q - _onehot(y_true, classes)) ** 2))


def _logq(label, classes, eps=EPS):
    if label is None:
        return _uniform(classes)
    q = np.full(len(classes), eps / max(1, len(classes) - 1), dtype=float)
    q[classes.index(label)] = 1.0 - eps
    return q


def _logscore(y_true, q, classes):
    i = classes.index(y_true)
    return float(np.log(max(float(q[i]), 1e-12)))


def _mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2.0 * p)


def _stage_id(tid: str) -> str:
    for suf in ("_高", "_中", "_低"):
        if tid.endswith(suf):
            return tid[: -len(suf)]
    return tid


def _gold_from_id(tid: str):
    for suf in VOL_CLASSES:
        if tid.endswith("_" + suf):
            return suf
    return None


def _dist(labels, classes):
    return {c: int(sum(1 for x in labels if x == c)) for c in classes}


def direction_face(rec: dict) -> dict:
    recs = rec["recs"]
    meta = rec.get("meta", {})
    n = len(recs)
    gold = [_norm_dir(r.get("gold")) for r in recs]
    pred = [_norm_dir(_parse_label(r.get("content"))) for r in recs]
    ok = [bool(r.get("ok")) for r in recs]
    parseable = [p is not None for p in pred]
    correct = [(p is not None and p == g) for p, g in zip(pred, gold)]
    n_correct = int(sum(correct))
    n_parseable = int(sum(parseable))
    acc_all = n_correct / n if n else None
    acc_parse = (n_correct / n_parseable) if n_parseable else None
    # 自检：重算 n_correct 必须与 meta.n_ok 一致
    meta_ok = meta.get("n_ok")
    parse_consistency = int(sum(1 for c, o in zip(correct, ok) if c == o))
    gold_dist = _dist(gold, DIR_CLASSES)
    maj = max(DIR_CLASSES, key=lambda c: gold_dist[c])
    maj_acc = gold_dist[maj] / n if n else None
    maj_q = _onehot(maj, DIR_CLASSES)
    brier_t = float(np.mean([_brier2(g, _q(p, DIR_CLASSES), DIR_CLASSES)
                             for g, p in zip(gold, pred)])) if n else None
    brier_maj = float(np.mean([_brier2(g, maj_q, DIR_CLASSES) for g in gold])) if n else None
    brier_uni = float(np.mean([_brier2(g, _uniform(DIR_CLASSES), DIR_CLASSES)
                               for g in gold])) if n else None
    bss_maj = (1.0 - brier_t / brier_maj) if (brier_t is not None and brier_maj) else None
    bss_uni = (1.0 - brier_t / brier_uni) if (brier_t is not None and brier_uni) else None
    # McNemar: teacher vs majority
    b = int(sum(1 for c, g in zip(correct, gold) if c and g != maj))
    c = int(sum(1 for c, g in zip(correct, gold) if (not c) and g == maj))
    p_mcn = _mcnemar(b, c)
    # log score (smoothed one-hot; non-answer uniform)
    ls_t = float(np.mean([_logscore(g, _logq(p, DIR_CLASSES), DIR_CLASSES)
                          for g, p in zip(gold, pred)])) if n else None
    ls_maj = float(np.mean([_logscore(g, _logq(maj, DIR_CLASSES), DIR_CLASSES)
                            for g in gold])) if n else None
    bss_log = (1.0 - ls_t / ls_maj) if (ls_t is not None and ls_maj) else None
    ece = ((n_parseable / n) * abs((acc_parse or 0) - 1.0)
           + ((n - n_parseable) / n) * abs(0.0 - 1.0 / len(DIR_CLASSES))) if n else None
    skill = bool(acc_all is not None and maj_acc is not None
                 and acc_all >= maj_acc + 0.05 and p_mcn < 0.05)
    return {
        "n_total": n, "n_correct": n_correct, "accuracy_all": acc_all,
        "n_parseable": n_parseable, "accuracy_parseable": acc_parse,
        "n_trunc": int(sum(1 for r in recs if r.get("trunc"))),
        "meta_n_ok": meta_ok,
        "meta_consistency": (n_correct == meta_ok) if meta_ok is not None else None,
        "parse_consistency": parse_consistency,
        "gold_dist": gold_dist,
        "majority_class": maj, "majority_accuracy": maj_acc,
        "brier_teacher": brier_t, "brier_majority": brier_maj,
        "brier_uniform": brier_uni,
        "bss_majority": bss_maj, "bss_uniform": bss_uni,
        "mcnemar_vs_majority": {"b": b, "c": c, "p": p_mcn},
        "log_score_teacher": ls_t, "log_score_majority": ls_maj,
        "bss_log_majority": bss_log,
        "ece_degenerate_label_only": ece,
        "confidence_output": False,
        "skill": skill,
        "why": ("accuracy≥多数类+5pp 且 McNemar p<0.05" if skill else
                "未过：accuracy 未超多数类+5pp 或 McNemar p≥0.05"),
    }


def volatility_face(rec: dict, stage: dict) -> dict:
    recs = rec["recs"]
    meta = rec.get("meta", {})
    items = stage.get("items", [])
    stage_by_id = {str(x.get("id")): x for x in items}
    n = len(recs)
    gold, pred, past, stage_labels = [], [], [], []
    have_stage = 0
    for r in recs:
        tid = str(r.get("id", ""))
        g = _gold_from_id(tid)
        p = _parse_label(r.get("content"))
        sid = _stage_id(tid)
        it = stage_by_id.get(sid)
        if it is not None:
            have_stage += 1
        gold.append(g)
        pred.append(p)
        past.append(str(it.get("past_label")).strip()
                    if it and it.get("past_label") is not None else None)
        stage_labels.append(str(it.get("label")).strip()
                            if it and it.get("label") is not None else None)
    ok = [bool(r.get("ok")) for r in recs]
    correct = [(p is not None and p == g) for p, g in zip(pred, gold)]
    n_correct = int(sum(correct))
    n_parseable = int(sum(1 for p in pred if p is not None))
    acc_all = n_correct / n if n else None
    acc_parse = (n_correct / n_parseable) if n_parseable else None
    meta_ok = meta.get("n_ok")
    parse_consistency = int(sum(1 for c, o in zip(correct, ok) if c == o))
    label_consistency = int(sum(1 for g, sl in zip(gold, stage_labels)
                                if g is not None and sl == g))
    n_gold_missing = int(sum(1 for g in gold if g is None))
    gold_dist = _dist(gold, VOL_CLASSES)
    maj = max(VOL_CLASSES, key=lambda c: gold_dist[c])
    maj_acc = gold_dist[maj] / n if n else None
    # paired subset (has past_label)
    idx_pairs = [i for i, pst in enumerate(past) if pst is not None]
    pairs = [(gold[i], past[i]) for i in idx_pairs]
    pers_acc = (sum(1 for g, pst in pairs if g == pst) / len(pairs)) if pairs else None
    acc_pairs = (sum(1 for i in idx_pairs if correct[i]) / len(idx_pairs)) if idx_pairs else None
    mid_acc = (sum(1 for g in gold if g == "中") / n) if n else None
    # Brier / log score
    brier_t = float(np.mean([_brier2(g, _q(p, VOL_CLASSES), VOL_CLASSES)
                             for g, p in zip(gold, pred)])) if n else None
    brier_t_pairs = (float(np.mean([
        _brier2(gold[i], _q(pred[i], VOL_CLASSES), VOL_CLASSES)
        for i in idx_pairs])) if idx_pairs else None)
    brier_pers = (float(np.mean([_brier2(g, _onehot(pst, VOL_CLASSES), VOL_CLASSES)
                                 for g, pst in pairs])) if pairs else None)
    brier_mid = (float(np.mean([_brier2(g, _onehot("中", VOL_CLASSES), VOL_CLASSES)
                                for g in gold])) if n else None)
    bss_pers = (1.0 - brier_t_pairs / brier_pers) if (brier_t_pairs is not None and brier_pers) else None
    bss_mid = (1.0 - brier_t / brier_mid) if (brier_t is not None and brier_mid) else None
    # McNemar vs persistence on paired subset
    b_p = int(sum(1 for i in idx_pairs if correct[i] and past[i] != gold[i]))
    c_p = int(sum(1 for i in idx_pairs if (not correct[i]) and past[i] == gold[i]))
    p_mcn_pers = _mcnemar(b_p, c_p)
    # McNemar vs always-mid
    b_m = int(sum(1 for c, g in zip(correct, gold) if c and g != "中"))
    c_m = int(sum(1 for c, g in zip(correct, gold) if (not c) and g == "中"))
    p_mcn_mid = _mcnemar(b_m, c_m)
    ls_t = float(np.mean([_logscore(g, _logq(p, VOL_CLASSES), VOL_CLASSES)
                          for g, p in zip(gold, pred)])) if n else None
    ls_t_pairs = (float(np.mean([
        _logscore(gold[i], _logq(pred[i], VOL_CLASSES), VOL_CLASSES)
        for i in idx_pairs])) if idx_pairs else None)
    ls_pers = (float(np.mean([_logscore(g, _logq(pst, VOL_CLASSES), VOL_CLASSES)
                              for g, pst in pairs])) if pairs else None)
    bss_log = (1.0 - ls_t_pairs / ls_pers) if (ls_t_pairs is not None and ls_pers) else None
    ece = ((n_parseable / n) * abs((acc_parse or 0) - 1.0)
           + ((n - n_parseable) / n) * abs(0.0 - 1.0 / len(VOL_CLASSES))) if n else None
    skill = bool((bss_pers is not None and bss_pers >= 0.05) or
                 (acc_pairs is not None and pers_acc is not None
                  and acc_pairs >= pers_acc + 0.05 and p_mcn_pers < 0.05))
    return {
        "n_total": n, "n_correct": n_correct, "accuracy_all": acc_all,
        "n_parseable": n_parseable, "accuracy_parseable": acc_parse,
        "n_pairs": len(idx_pairs), "accuracy_pairs": acc_pairs,
        "meta_n_ok": meta_ok,
        "meta_consistency": (n_correct == meta_ok) if meta_ok is not None else None,
        "parse_consistency": parse_consistency,
        "label_consistency": label_consistency,
        "n_gold_missing": n_gold_missing,
        "n_stage_matched": have_stage,
        "gold_dist": gold_dist,
        "majority_class": maj, "majority_accuracy": maj_acc,
        "persistence_accuracy_subset": pers_acc,
        "persistence_accuracy_full": stage.get("persistence"),
        "always_mid_accuracy": mid_acc,
        "always_mid_full": stage.get("always_mid"),
        "brier_teacher": brier_t, "brier_teacher_pairs": brier_t_pairs,
        "brier_persistence": brier_pers,
        "brier_always_mid": brier_mid,
        "bss_persistence": bss_pers, "bss_always_mid": bss_mid,
        "mcnemar_vs_persistence": {"b": b_p, "c": c_p, "p": p_mcn_pers},
        "mcnemar_vs_always_mid": {"b": b_m, "c": c_m, "p": p_mcn_mid},
        "log_score_teacher": ls_t, "log_score_teacher_pairs": ls_t_pairs,
        "log_score_persistence": ls_pers,
        "bss_log_persistence": bss_log,
        "ece_degenerate_label_only": ece,
        "confidence_output": False,
        "skill": skill,
        "why": ("BSS≥0.05 或 accuracy>持续+5pp 且 McNemar p<0.05" if skill else
                "未过：BSS<0.05 且 accuracy 未超持续基线"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="logs/tmp/_mc4/_teacher_baseline_20261213.json")
    a = ap.parse_args()
    drec = _load("_predict_teacher.json")
    vrec = _load("_predict_v2_teacher.json")
    stage = _load("_predict_v2_vol_staging.json")
    dface = direction_face(drec)
    vface = volatility_face(vrec, stage)
    meta_ok = bool(dface.get("meta_consistency") is not False
                   and vface.get("meta_consistency") is not False
                   and dface.get("parse_consistency") == dface.get("n_total")
                   and vface.get("parse_consistency") == vface.get("n_total")
                   and vface.get("label_consistency") == vface.get("n_total"))
    overall_skill = bool(dface.get("skill") or vface.get("skill"))
    out = {
        "ok": meta_ok,
        "experiment": "E4_teacher_baseline",
        "contract_hash": CONTRACT_HASH,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "interpreter": sys.executable,
        "sources": {
            "direction": str(MC4 / "_predict_teacher.json"),
            "volatility": str(MC4 / "_predict_v2_teacher.json"),
            "staging": str(MC4 / "_predict_v2_vol_staging.json"),
            "note": "既有 deepseek-flash 工件；⛔ 未新调 API；label-only ⇒ ECE 退化值",
        },
        "direction": dface,
        "volatility": vface,
        "overall": {
            "teacher_has_skill": overall_skill,
            "teacher_is_negative_control": (not overall_skill),
            "g0_pass": overall_skill,
            "note": ("老师至少一面有技能" if overall_skill else
                     "老师两面均未过基线 ⇒ 只作负控/弱基线；赢老师不作成功判据"),
        },
    }
    path = pathlib.Path(a.json)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({
        "ok": meta_ok, "json": str(path),
        "direction_acc": dface.get("accuracy_all"),
        "direction_majority": dface.get("majority_accuracy"),
        "direction_p": dface.get("mcnemar_vs_majority", {}).get("p"),
        "vol_acc": vface.get("accuracy_all"),
        "vol_persistence": vface.get("persistence_accuracy_subset"),
        "vol_p": vface.get("mcnemar_vs_persistence", {}).get("p"),
        "teacher_has_skill": overall_skill,
        "teacher_is_negative_control": (not overall_skill),
    }, ensure_ascii=False))
    return 0 if meta_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
