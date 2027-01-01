#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Assert that assets/overview.svg numbers match the claim ledger JSONL (stdlib only)."""
import json, re, sys, xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def main():
    raw = (ROOT / "assets" / "overview.svg").read_text(encoding="utf-8")
    ET.fromstring(raw)
    text = " ".join(t.strip() for t in re.findall(r">([^<]*)<", raw) if t.strip())
    rows = [json.loads(l) for l in (ROOT / "docs" / "mc4-conclusion-ledger-20261214.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    claims = [r for r in rows if str(r.get("id", "")).startswith("C")]
    defects = [r for r in rows if not str(r.get("id", "")).startswith("C")]
    c = Counter(r.get("verdict_norm") for r in claims)
    assert len(rows) == 29 and len(claims) == 28 and len(defects) == 1, (len(rows), len(claims), len(defects))
    assert c == {"retained": 23, "instrument_confounded": 2, "retracted": 1, "unverified": 2}, c
    for s in ["Retained (stated scope) 23", "Instrument-confounded 2", "Retracted 1", "Unverified 2",
              "Total claims: 23 + 2 + 1 + 2 = 28.", "D24 is a defect entry, not a claim"]:
        assert s in text, s
    print("overview.svg matches ledger: 23 retained / 2 instrument-confounded / 1 retracted / 2 unverified")
    return 0

if __name__ == "__main__":
    sys.exit(main())
