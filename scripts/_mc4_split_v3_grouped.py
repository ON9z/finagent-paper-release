# -*- coding: utf-8 -*-
"""D17 修复：v3 schema/CoT 按 stock/date 分组的零重叠 split（只建新目录，不改旧 pilot split）。
规则：
- 取最新日期组(2023-01-30)的股票作为 dev 股票集合；dev = 这些股票在最新日期的记录；
- train = 非 dev 股票在较早日期的记录；
- 被丢弃 = dev 股票在较早日期的记录（防止同 stock 泄漏；明确记录不静默丢）。
断言：train/dev 的 stock/date/pair 重叠均为 0；record/question 重叠为0。
用法: python -X utf8 scripts/_mc4_split_v3_grouped.py --selftest | --run
"""
from __future__ import annotations
import argparse, json, pathlib, re, sys, collections, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
PAIRS = [
    ("schema", TMP / "v3_d1_schema_raw/raw.jsonl", "record", "v3_d1_schema_raw_train_grouped", "v3_d1_schema_raw_dev_grouped"),
    ("cot", TMP / "v3_d1_cot_raw/raw.jsonl", "question_id", "v3_d1_cot_raw_train_grouped", "v3_d1_cot_raw_dev_grouped"),
]
MAN = TMP / "_v3_d1_grouped_split.json"


def parse_id(x):
    m = re.search(r"(\d{6})_(\d{4}-\d{2}-\d{2})", str(x or ""))
    return (m.group(1), m.group(2)) if m else None


def plan_split(records_keys):
    """records_keys: list[str] → dict train/dev/dropped + group sets."""
    parsed = {}
    for rid in sorted(set(records_keys)):
        p = parse_id(rid)
        if not p: raise ValueError("no stock/date in id: %s" % rid)
        parsed[rid] = p
    latest = max(d for _, d in parsed.values())
    dev_stocks = {s for s, d in parsed.values() if d == latest}
    train, dev, dropped = [], [], []
    for rid, (s, d) in parsed.items():
        if d == latest and s in dev_stocks:
            dev.append(rid)
        elif s not in dev_stocks and d < latest:
            train.append(rid)
        else:
            dropped.append(rid)
    return train, dev, dropped, parsed, latest


def _groups(ids, parsed):
    return {parsed[i] for i in ids}


def check_split(train, dev, dropped, parsed):
    tr, dv = _groups(train, parsed), _groups(dev, parsed)
    st = {s for s, _ in tr}; sd = {s for s, _ in dv}
    dt = {d for _, d in tr}; dd = {d for _, d in dv}
    info = {
        "train_records": len(train), "dev_records": len(dev), "dropped_records": len(dropped),
        "train_stocks": sorted(st), "dev_stocks": sorted(sd),
        "train_dates": sorted(dt), "dev_dates": sorted(dd),
        "stock_overlap": len(st & sd), "date_overlap": len(dt & dd), "pair_overlap": len(tr & dv),
        "record_overlap": len(set(train) & set(dev)),
    }
    if info["stock_overlap"] or info["date_overlap"] or info["pair_overlap"] or info["record_overlap"]:
        raise AssertionError("split overlap: %s" % info)
    return info


def selftest():
    recs = [f"x_{s}_{d}_json" for s, d in [
        ("000001", "2023-01-03"), ("000001", "2023-01-12"),
        ("000333", "2023-01-03"), ("000333", "2023-01-30"),
        ("600519", "2023-01-12"),
    ]]
    tr, dv, dr, parsed, latest = plan_split(recs)
    info = check_split(tr, dv, dr, parsed)
    assert info["stock_overlap"] == 0 and info["date_overlap"] == 0 and info["pair_overlap"] == 0
    assert latest == "2023-01-30" and dv == ["x_000333_2023-01-30_json"]
    # 已知坏样本：同 stock 跨 split 必红
    bad_parsed = {"a": ("000333", "2023-01-03"), "b": ("000333", "2023-01-30")}
    try:
        check_split(["a"], ["b"], [], bad_parsed)
        raise SystemExit("bad overlap not caught")
    except AssertionError:
        pass
    print("GROUPED_SPLIT_SELFTEST PASS", info)


def run():
    out = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "d17_grouped_split_v1_20261217",
           "rule": "dev_stocks=latest_date stocks; dev=those stocks@latest; train=other stocks@earlier dates; older records of dev stocks dropped",
           "note": "pilot grouped split only; old pilot split preserved; do not treat as formal corpus; stock/date zero-overlap enforced", "datasets": {}}
    for name, raw, keyfield, train_dir, dev_dir in PAIRS:
        rows = [json.loads(l) for l in raw.read_text(encoding="utf-8").splitlines() if l.strip()]
        ids = [r.get(keyfield) for r in rows]
        tr, dv, dr, parsed, latest = plan_split(ids)
        info = check_split(tr, dv, dr, parsed)
        out["datasets"][name] = {**info, "raw": str(raw), "latest_date": latest}
        for sub, sel_ids in [(train_dir, set(tr)), (dev_dir, set(dv))]:
            d = TMP / sub; d.mkdir(parents=True, exist_ok=True)
            sel_rows = [r for r in rows if r.get(keyfield) in sel_ids]
            (d / "raw.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in sel_rows) + "\n", encoding="utf-8")
            out["datasets"][name].setdefault("files", {})[sub] = {"path": str(d / "raw.jsonl"), "n": len(sel_rows)}
    MAN.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("GROUPED_SPLIT_DONE", json.dumps({k: {kk: v[kk] for kk in ("train_records", "dev_records", "dropped_records", "stock_overlap", "date_overlap", "pair_overlap", "record_overlap")} for k, v in out["datasets"].items()}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if a.run: return run()
    ap.error("--selftest or --run required")


if __name__ == "__main__":
    raise SystemExit(main())
