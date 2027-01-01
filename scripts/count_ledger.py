# -*- coding: utf-8 -*-
"""Count normalized verdicts in the FinAgent conclusion ledger (stdlib only)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "mc4-conclusion-ledger-20261214.jsonl"
CATS = ["retained", "instrument_confounded", "retracted", "unverified"]
EXPECTED = {"retained": 23, "instrument_confounded": 2, "retracted": 1, "unverified": 2, "claims": 28, "defects": 1}

def counts():
    rows = [json.loads(l) for l in LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]
    out = {k: [] for k in CATS}
    defects = []
    claims = 0
    for r in rows:
        if r.get("verdict_norm") == "defect" or str(r.get("id", "")).startswith("D"):
            defects.append(r["id"])
            continue
        claims += 1
        for c in r.get("counts_as") or [r.get("verdict_norm")]:
            if c in out:
                out[c].append(r["id"])
    return {"claims": claims, "defects": len(defects), "defect_ids": defects,
            "counts": {k: len(v) for k, v in out.items()},
            "ids": {k: sorted(v) for k, v in out.items()}}

def main():
    d = counts()
    flat = {"claims": d["claims"], "defects": d["defects"], **d["counts"]}
    print(json.dumps(flat, ensure_ascii=False, indent=2))
    ok = flat == EXPECTED
    if not ok:
        print("MISMATCH expected", EXPECTED, file=sys.stderr)
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
