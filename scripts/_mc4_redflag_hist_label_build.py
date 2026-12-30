# -*- coding: utf-8 -*-
"""把 CNINFO 历史公告关键词采集结果聚合成 2.16 严格事件标签。

用法:
  python -X utf8 scripts/_mc4_redflag_hist_label_build.py --selftest
  python -X utf8 scripts/_mc4_redflag_hist_label_build.py --src logs/tmp/_mc4/_cninfo_ann_hist_keyword_raw.jsonl --out logs/tmp/_mc4/_redflag_hist_events.jsonl --summary logs/tmp/_mc4/_redflag_hist_label_summary.json
"""
from __future__ import annotations

import argparse
import collections
import datetime as _dt
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _mc4_redflag_data_audit import EVENT_RULES, classify_title  # noqa: E402


def build(rows: list[dict]) -> tuple[list[dict], dict]:
    # dedupe raw rows by announcementId (keep first)
    uniq = {}
    for r in rows:
        aid = str(r.get("announcementId") or "")
        if not aid:
            continue
        if aid not in uniq:
            uniq[aid] = r
    events = {}
    unmatched = 0
    for aid, r in uniq.items():
        title = r.get("title") or ""
        hits = classify_title(title)
        strict = [h for h in hits if next(x for x in EVENT_RULES if x["key"] == h)["strict"]]
        if not strict:
            unmatched += 1
            continue
        code = str(r.get("secCode") or "").strip()
        d = r.get("date_cst") or ""
        for cat in strict:
            key = (code, d, cat)
            if key in events:
                continue
            events[key] = {
                "symbol": code, "secName": r.get("secName") or "",
                "event_date": d, "event_datetime": r.get("datetime_cst") or "",
                "category": cat, "title": title, "announcementId": aid,
                "keyword": r.get("matched_keyword") or "",
                "adjunctUrl": r.get("adjunctUrl") or "",
            }
    evs = sorted(events.values(), key=lambda x: (x["symbol"], x["category"], x["event_date"]))
    # episode dedup：同公司+同类别，间隔 <= gap 归同一 episode，只标 first
    gap_days = {"investigation": 365, "penalty": 90, "risk_warning": 365,
                "delisting": 365, "audit_opinion": 365, "correction": 365}
    groups = collections.defaultdict(list)
    for e in evs:
        groups[(e["symbol"], e["category"])].append(e)
    episode_first_events = []
    for (sym, cat), arr in groups.items():
        arr.sort(key=lambda x: x["event_date"])
        gap = gap_days.get(cat, 365)
        prev = None; ep_start = None
        for e in arr:
            d = _dt.date.fromisoformat(e["event_date"])
            new_ep = prev is None or (d - prev).days > gap
            if new_ep:
                ep_start = e["event_date"]
            e["episode_id"] = f"{sym}|{cat}|{ep_start}"
            e["episode_first"] = bool(new_ep)
            if new_ep:
                episode_first_events.append(e)
            prev = d
    evs = sorted(evs, key=lambda x: (x["event_date"], x["symbol"], x["category"]))
    first_evs = sorted(episode_first_events, key=lambda x: (x["event_date"], x["symbol"], x["category"]))
    by_cat = collections.Counter(e["category"] for e in evs)
    by_cat_first = collections.Counter(e["category"] for e in first_evs)
    by_year = collections.Counter(e["event_date"][:4] for e in evs)
    by_symbol = collections.Counter(e["symbol"] for e in evs)
    union_cd = {(e["symbol"], e["event_date"]) for e in evs}
    union_sym = {e["symbol"] for e in evs}
    first_cd = {(e["symbol"], e["event_date"]) for e in first_evs}
    first_sym = {e["symbol"] for e in first_evs}
    summary = {
        "raw_rows": len(rows), "unique_announcements": len(uniq),
        "strict_events": len(evs), "strict_unique_company_dates": len(union_cd),
        "strict_unique_symbols": len(union_sym),
        "episode_first_events": len(first_evs),
        "episode_first_company_dates": len(first_cd),
        "episode_first_symbols": len(first_sym),
        "strict_by_category": dict(by_cat.most_common()),
        "episode_first_by_category": dict(by_cat_first.most_common()),
        "strict_by_year": dict(sorted(by_year.items())),
        "top_symbols": by_symbol.most_common(15),
        "unmatched_titles": unmatched,
        "date_min": evs[0]["event_date"] if evs else None,
        "date_max": evs[-1]["event_date"] if evs else None,
    }
    return evs, summary


def selftest() -> int:
    rows = [
        {"announcementId": "1", "secCode": "000001", "secName": "A", "title": "关于收到中国证监会立案告知书的公告", "date_cst": "2020-01-02", "datetime_cst": "2020-01-02 00:00:00"},
        {"announcementId": "1", "secCode": "000001", "secName": "A", "title": "关于收到中国证监会立案告知书的公告", "date_cst": "2020-01-02", "datetime_cst": "2020-01-02 00:00:00"},
        {"announcementId": "2", "secCode": "000002", "secName": "B", "title": "2020年半年度业绩预告的修正公告", "date_cst": "2020-01-03", "datetime_cst": "2020-01-03 00:00:00"},
        {"announcementId": "3", "secCode": "000003", "secName": "C", "title": "关于撤销其他风险警示的公告", "date_cst": "2020-01-04", "datetime_cst": "2020-01-04 00:00:00"},
        {"announcementId": "4", "secCode": "000004", "secName": "D", "title": "2020年度审计报告（标准无保留意见）", "date_cst": "2020-01-05", "datetime_cst": "2020-01-05 00:00:00"},
        {"announcementId": "5", "secCode": "000005", "secName": "E", "title": "2020年度审计报告（无法表示意见）", "date_cst": "2020-01-06", "datetime_cst": "2020-01-06 00:00:00"},
    ]
    evs, s = build(rows)
    cats = {e["category"] for e in evs}
    assert s["unique_announcements"] == 5
    assert "investigation" in cats and "correction" in cats and "audit_opinion" in cats
    assert "risk_warning" not in cats, "撤销风险警示不应算正例"
    assert s["strict_events"] == 3, s
    assert s["strict_unique_company_dates"] == 3
    print("REDFLAG_HIST_LABEL_SELFTEST PASS", json.dumps(s, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--src", default="logs/tmp/_mc4/_cninfo_ann_hist_keyword_raw.jsonl")
    ap.add_argument("--out", default="logs/tmp/_mc4/_redflag_hist_events.jsonl")
    ap.add_argument("--summary", default="logs/tmp/_mc4/_redflag_hist_label_summary.json")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    p = pathlib.Path(a.src)
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []
    # keep only first occurrence per announcementId for speed
    evs, summary = build(rows)
    outp = pathlib.Path(a.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in evs) + ("\n" if evs else ""), encoding="utf-8")
    pathlib.Path(a.summary).write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
