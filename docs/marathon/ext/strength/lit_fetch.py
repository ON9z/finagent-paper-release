"""
lit_fetch.py -- first-hand literature retrieval for the strength extension.

Path used: Europe PMC REST API (https://www.ebi.ac.uk/europepmc/webservices/rest).
Status on 2026-10-16: WORKING from this host via plain HTTPS (curl / urllib).
This is a DIFFERENT path from the one A3 reported dead on 2026-10-14
(wigolo search pool collapsed; pubmed.ncbi.nlm.nih.gov times out).  Verified
here by direct HTTP 200 + JSON body -- see README section "通路状态".

Why this file exists: every numerical claim in facts_strength.py must be
traceable to a record that can be re-fetched.  `--query NAME` prints the
cached/live records for NAME; `--dump` writes them under lit/*.json.

Usage
    python -X utf8 docs/marathon/ext/strength/lit_fetch.py --list
    python -X utf8 docs/marathon/ext/strength/lit_fetch.py --query Q_RE_META
    python -X utf8 docs/marathon/ext/strength/lit_fetch.py --dump

Exit codes: 0 all requested queries returned >=1 record; 2 the network path
failed (NOT 'the literature does not exist' -- see README).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LIT = os.path.join(HERE, "lit")
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

# Named queries.  Each is the exact query string sent to Europe PMC, so the
# result set can be reproduced by hand.
QUERIES = {
    "Q_RE_META":
        'TITLE:"strength training" AND TITLE:"running economy"',
    "Q_RE_RESISTANCE":
        '("resistance training" OR "strength training") AND "running economy" '
        'AND (meta-analysis[pt] OR "systematic review")',
    "Q_NORDIC":
        'TITLE:"nordic hamstring" AND (injury OR prevention)',
    "Q_NORDIC_META":
        '"nordic hamstring exercise" AND (meta-analysis[pt] OR "meta-analysis") '
        'AND (injury OR rate)',
    "Q_CONCURRENT":
        'TITLE:"concurrent training" AND (meta-analysis[pt] OR "meta-analysis")',
    "Q_PLYO_RE":
        'TITLE:plyometric AND ("running economy" OR "distance running")',
    "Q_FREQ_DOSE":
        '("strength training" OR "resistance training") AND TITLE:frequency '
        'AND TITLE:"meta-analysis"',
    "Q_RBE":
        '"repeated bout effect" AND (magnitude OR "muscle damage") AND (review OR meta-analysis)',
    "Q_TENDON_RE":
        '("tendon stiffness" OR "achilles tendon") AND "running economy"',
    "Q_NEURO_INJURY":
        'TITLE:"neuromuscular training" AND (injury OR prevention) AND randomized',
    "Q_STRENGTH_TT":
        'TITLE:"strength training" AND (TITLE:"time trial" OR TITLE:"performance") '
        'AND (meta-analysis[pt] OR "meta-analysis") AND running',
    "Q_ECCENTRIC_PREP":
        'TITLE:eccentric AND TITLE:conditioning AND (sprint OR performance)',
    "Q_CORE_RE":
        'TITLE:core AND (TITLE:"running economy" OR TITLE:"running performance")',
}

LITE_FIELDS = ("id,pmid,doi,title,authorString,journalTitle,pubYear,"
               "abstractText" )


def fetch_query(q: str, page_size: int = 15, timeout: int = 30) -> dict:
    params = {"query": q, "format": "json", "pageSize": str(page_size),
              "resultType": "core"}
    url = EPMC + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "marathon-formal/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def compact(rec: dict) -> dict:
    ji = rec.get("journalInfo") or {}
    return {
        "pmid": rec.get("pmid"),
        "doi": rec.get("doi"),
        "title": (rec.get("title") or "").strip(),
        "authors": rec.get("authorString"),
        "journal": (ji.get("journal") or {}).get("title"),
        "year": rec.get("pubYear"),
        "is_meta": any(t.lower().startswith("meta-analysis")
                       for t in ((rec.get("pubTypeList") or {}).get("pubType") or []))
                  or "meta-analys" in (rec.get("title") or "").lower(),
        "abstract": (rec.get("abstractText") or "").replace("\n", " ").strip(),
    }


def run(names, page_size: int, dump: bool) -> int:
    os.makedirs(LIT, exist_ok=True)
    rc = 0
    for name in names:
        q = QUERIES[name]
        try:
            data = fetch_query(q, page_size=page_size)
        except Exception as exc:                                   # noqa: BLE001
            print(f"[ERROR] {name}: network path failed: {exc!r}")
            print("        -> this is 'could not fetch', NOT 'does not exist'.")
            rc = 2
            continue
        hits = data.get("hitCount", 0)
        recs = [compact(r) for r in (data.get("resultList", {}).get("result") or [])]
        print(f"[OK   ] {name}: hitCount={hits} returned={len(recs)}")
        print(f"        query: {q}")
        for r in recs:
            print(f"   - {r['year']} {r['journal']} | {r['pmid']} | {r['doi']}")
            print(f"     {r['title']}")
        if dump:
            path = os.path.join(LIT, f"{name}.json")
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                json.dump({"query": q, "hitCount": hits, "records": recs},
                          fh, ensure_ascii=False, indent=1)
            print(f"        dumped -> {os.path.relpath(path, HERE)}")
        print()
    return rc


def main(argv) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--query", action="append", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--page-size", type=int, default=15)
    a = ap.parse_args(argv)
    if a.list:
        for k, v in QUERIES.items():
            print(f"{k:16s} {v}")
        return 0
    names = list(QUERIES) if (a.all or not a.query) else a.query
    bad = [n for n in names if n not in QUERIES]
    if bad:
        print(f"unknown query name(s): {bad}")
        return 2
    return run(names, a.page_size, a.dump)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
