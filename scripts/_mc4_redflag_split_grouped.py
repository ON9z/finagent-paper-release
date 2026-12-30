# -*- coding: utf-8 -*-
"""D32 修复：2.16 风险事件面板的 company-grouped + 日期块不重叠切分。

规则:
- 日期块: train(as_of<=2022) -> group_idx 0；calib(2023) -> 1；test(2024-2025) -> 2。
- 公司组: bucket = int(sha1(symbol)[:8],16) % 3；只保留 bucket == 对应日期块 group_idx 的行。
  => 同一公司不会跨 split，日期块也不重叠；代价是丢弃约 2/3 行，必须报告实际行/正例数。
- 若某 split 正例不足，manifest 标记 insufficient，不自动放宽/换 hash；由预注册闸决定停/降级。

用法:
  python -X utf8 scripts/_mc4_redflag_split_grouped.py --selftest
  python -X utf8 scripts/_mc4_redflag_split_grouped.py --run
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"


def bucket(symbol: str) -> int:
    return int(hashlib.sha1(str(symbol).encode("utf-8")).hexdigest()[:8], 16) % 3


def expected_split(as_of: str) -> tuple[str, int]:
    y = int(str(as_of)[:4])
    if y <= 2022:
        return "train", 0
    if y == 2023:
        return "calib", 1
    return "test", 2


def split_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        sp, b = expected_split(r["as_of"])
        if bucket(r["symbol"]) != b:
            continue
        rr = dict(r)
        rr["split"] = sp
        rr["stock_bucket"] = b
        out.append(rr)
    return out


def check_split(rows: list[dict]) -> list[str]:
    errs = []
    by = collections.defaultdict(list)
    for r in rows:
        sp, b = expected_split(r["as_of"])
        if r.get("split") != sp:
            errs.append(f"split_mismatch:{r.get('id')}:split={r.get('split')} expected={sp}")
        if bucket(r["symbol"]) != b:
            errs.append(f"bucket_mismatch:{r.get('id')}")
        by[r.get("split")].append(r)
    splits = ["train", "calib", "test"]
    for i, a in enumerate(splits):
        for b in splits[i + 1:]:
            sa = {r["symbol"] for r in by.get(a, [])}
            sb = {r["symbol"] for r in by.get(b, [])}
            da = {r["as_of"] for r in by.get(a, [])}
            db = {r["as_of"] for r in by.get(b, [])}
            if sa & sb:
                errs.append(f"stock_overlap:{a}-{b}:{len(sa & sb)}")
            if da & db:
                errs.append(f"date_overlap:{a}-{b}:{len(da & db)}")
    return errs


def manifest(rows: list[dict]) -> dict:
    by = collections.defaultdict(list)
    for r in rows:
        by[r.get("split")].append(r)
    out = {"n_total": len(rows), "by_split": {}, "overlap_errors": check_split(rows)}
    for sp in ("train", "calib", "test"):
        rs = by.get(sp, [])
        pos_first = sum(1 for r in rs if r.get("label_first_180d"))
        pos_any = sum(1 for r in rs if r.get("label_major_180d"))
        out["by_split"][sp] = {
            "n": len(rs), "stocks": len({r["symbol"] for r in rs}),
            "dates": sorted({r["as_of"] for r in rs}),
            "pos_first": pos_first, "pos_any": pos_any,
            "insufficient_first_lt_150": pos_first < 150,
        }
    return out


def selftest() -> int:
    # good synthetic: 3 different stocks from each bucket at dates in their matching blocks
    syms = {}
    i = 0
    while len(syms) < 3:
        s = f"{i:06d}"
        b = bucket(s)
        if b not in syms:
            syms[b] = s
        i += 1
    good = []
    for b, s in syms.items():
        d = {0: "2020-06-30", 1: "2023-06-30", 2: "2024-06-28"}[b]
        good.append({"id": f"g{b}", "symbol": s, "as_of": d, "split": ["train", "calib", "test"][b],
                     "label_first_180d": b == 2, "label_major_180d": b == 2})
    assert check_split(good) == [], check_split(good)
    # bad: same stock across split
    tr = next(r for r in good if r["split"] == "train")
    bad = list(good) + [{"id": "bad1", "symbol": tr["symbol"], "as_of": "2023-06-30", "split": "calib"}]
    errs = check_split(bad)
    assert any(e.startswith("stock_overlap") for e in errs), errs
    bad2 = list(good) + [{"id": "bad2", "symbol": syms.get(1, "999999"), "as_of": "2020-06-30", "split": "calib"}]
    errs2 = check_split(bad2)
    assert any(e.startswith("date_overlap") or e.startswith("split_mismatch") for e in errs2), errs2
    print("REDFLAG_SPLIT_GROUPED_SELFTEST PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--src", default=str(TMP / "_redflag_panel.jsonl"))
    ap.add_argument("--out", default=str(TMP / "_redflag_panel_grouped.jsonl"))
    ap.add_argument("--manifest", default=str(TMP / "_redflag_panel_grouped_manifest.json"))
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.run:
        ap.print_help(); return 0
    rows = [json.loads(l) for l in pathlib.Path(a.src).read_text(encoding="utf-8").splitlines() if l.strip()]
    out = split_rows(rows)
    p = pathlib.Path(a.out); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + ("\n" if out else ""), encoding="utf-8")
    man = manifest(out)
    pathlib.Path(a.manifest).write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print("REDFLAG_SPLIT_GROUPED", json.dumps(man, ensure_ascii=False, indent=1))
    return 0 if not man["overlap_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
