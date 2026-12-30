# -*- coding: utf-8 -*-
"""路线 B：CNINFO 历史公告元数据采集器（只读公开披露；不碰凭据/cookie）。

目标：补充 2.16 历史公告/事件标签；按严格风险关键词做全市场历史检索（先事件、后对照），
写入 append-only JSONL + progress，断点续跑，幂等去重；不改生产表。

用法:
  python -X utf8 scripts/_mc4_cninfo_ann_hist_collect.py --selftest
  python -X utf8 scripts/_mc4_cninfo_ann_hist_collect.py --smoke
  python -X utf8 scripts/_mc4_cninfo_ann_hist_collect.py --run --start-year 2018 --end-year 2026
可选: --keywords "立案,行政处罚,..." --sleep 0.5 --max-pages 500
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
OUT_DEFAULT = TMP / "_cninfo_ann_hist_keyword_raw.jsonl"
PROG_DEFAULT = TMP / "_cninfo_ann_hist_keyword_progress.json"
SUMMARY_DEFAULT = TMP / "_cninfo_ann_hist_keyword_summary.json"

BASE = "http://www.cninfo.com.cn"
QUERY = BASE + "/new/hisAnnouncement/query"
TOP = BASE + "/new/information/topSearch/query"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# 先覆盖严格事件类别；宽口径（问询/资金占用等）可后续追加。
DEFAULT_KEYWORDS = [
    "立案", "行政处罚", "监管措施", "警示函", "风险警示", "退市",
    "业绩预告修正", "业绩快报修正", "更正公告", "会计差错更正",
    "保留意见", "无法表示意见", "否定意见", "非标准审计意见",
]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def clean_title(s: str) -> str:
    return re.sub(r"</?em>", "", s or "")


def ms_to_cst(ms) -> tuple[str, str]:
    """announcementTime 毫秒 -> (YYYY-MM-DD, YYYY-MM-DD HH:MM:SS) Asia/Shanghai (UTC+8).

    源多为东八区零点或带时分；这里不做「精确到秒一定可信」的承诺，只原样转换并保留 ms。
    """
    try:
        ms_i = int(ms)
    except Exception:
        return "", ""
    dt = _dt.datetime(1970, 1, 1) + _dt.timedelta(milliseconds=ms_i) + _dt.timedelta(hours=8)
    return dt.strftime("%Y-%m-%d"), dt.strftime("%Y-%m-%d %H:%M:%S")


def _request_json(data: dict, retries: int = 3, timeout: int = 35) -> dict:
    body = urllib.parse.urlencode(data).encode("utf-8")
    headers = {
        "User-Agent": UA, "Referer": BASE + "/",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
    }
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(QUERY, data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode("utf-8", "replace")
            return json.loads(raw)
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (403, 429):
                raise RuntimeError(f"CNINFO HTTP {e.code}（限流/拒绝）；停止，不绕过") from e
            time.sleep(1.5 * (attempt + 1))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"CNINFO 请求失败（{type(last).__name__}: {str(last)[:160]}）")


def _norm_row(a: dict, keyword: str, year: int) -> dict:
    date_cst, datetime_cst = ms_to_cst(a.get("announcementTime"))
    return {
        "announcementId": str(a.get("announcementId") or ""),
        "secCode": str(a.get("secCode") or "").zfill(6) if str(a.get("secCode") or "").isdigit() else str(a.get("secCode") or ""),
        "secName": a.get("secName") or "",
        "title": clean_title(a.get("announcementTitle") or ""),
        "title_raw": a.get("announcementTitle") or "",
        "announcementTime_ms": a.get("announcementTime"),
        "date_cst": date_cst,
        "datetime_cst": datetime_cst,
        "adjunctUrl": a.get("adjunctUrl") or "",
        "adjunctSize": a.get("adjunctSize"),
        "column": a.get("column") or "",
        "category": a.get("category") or "",
        "matched_keyword": keyword,
        "query_year": year,
        "fetched_at": _now(),
    }


def smoke(keyword: str = "立案", year: int = 2024) -> int:
    """实时小样：打印响应计数与样例，不写历史文件。"""
    data = {
        "pageNum": "1", "pageSize": "30", "column": "sse", "tabName": "fulltext",
        "plate": "", "stock": "", "searchkey": keyword, "secid": "", "category": "",
        "trade": "", "seDate": f"{year}-01-01~{year}-12-31",
        "sortName": "time", "sortType": "desc", "isHLtitle": "true",
    }
    j = _request_json(data)
    ann = j.get("announcements") or []
    print("CNINFO_SMOKE", json.dumps({
        "keyword": keyword, "year": year, "totalRecordNum": j.get("totalRecordNum"),
        "hasMore": j.get("hasMore"), "page_n": len(ann),
        "sample": [_norm_row(a, keyword, year) for a in ann[:2]],
    }, ensure_ascii=False, indent=1))
    return 0


def query_keyword_year(keyword: str, year: int, sleep_s: float = 0.5, max_pages: int = 500):
    """分页拉取 keyword×year 的全部公告；返回 (rows, meta)。"""
    rows, page = [], 1
    total = None
    while page <= max_pages:
        data = {
            "pageNum": str(page), "pageSize": "30", "column": "sse", "tabName": "fulltext",
            "plate": "", "stock": "", "searchkey": keyword, "secid": "", "category": "",
            "trade": "", "seDate": f"{year}-01-01~{year}-12-31",
            "sortName": "time", "sortType": "desc", "isHLtitle": "true",
        }
        j = _request_json(data)
        ann = j.get("announcements") or []
        t = j.get("totalRecordNum")
        if total is None:
            total = int(t) if str(t).isdigit() else None
        for a in ann:
            rows.append(_norm_row(a, keyword, year))
        if not ann or not j.get("hasMore"):
            break
        if total is not None and page * 30 >= total:
            break
        page += 1
        time.sleep(sleep_s)
    return rows, {"keyword": keyword, "year": year, "totalRecordNum": total,
                  "pages": page, "rows": len(rows), "ts": _now()}


def run(out_path: pathlib.Path, prog_path: pathlib.Path, summary_path: pathlib.Path,
        start_year: int, end_year: int, keywords: list[str], sleep_s: float, max_pages: int):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prog = json.loads(prog_path.read_text(encoding="utf-8")) if prog_path.exists() else {"done": [], "counts": {}}
    done = set(prog.get("done", []))
    seen = set()
    if out_path.exists():
        for l in out_path.read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            try:
                r = json.loads(l)
                seen.add((r.get("announcementId"), r.get("matched_keyword"), r.get("query_year")))
            except Exception:
                pass
    for year in range(start_year, end_year + 1):
        for kw in keywords:
            key = f"{kw}|{year}"
            if key in done:
                continue
            rows, meta = query_keyword_year(kw, year, sleep_s=sleep_s, max_pages=max_pages)
            new = []
            with out_path.open("a", encoding="utf-8") as f:
                for r in rows:
                    k = (r.get("announcementId"), r.get("matched_keyword"), r.get("query_year"))
                    if k in seen:
                        continue
                    seen.add(k)
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                    new.append(r)
            prog.setdefault("counts", {})[key] = {"totalRecordNum": meta["totalRecordNum"],
                                                   "pages": meta["pages"], "rows_fetched": meta["rows"],
                                                   "rows_new": len(new), "ts": meta["ts"]}
            done.add(key)
            prog["done"] = sorted(done)
            prog["updated_at"] = _now()
            tmp = prog_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(prog, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(prog_path)
            print(f"KW_DONE {key} total={meta['totalRecordNum']} pages={meta['pages']} rows={meta['rows']} new={len(new)}", flush=True)
    # aggregate summary
    rows = [json.loads(l) for l in out_path.read_text(encoding="utf-8").splitlines() if l.strip()] if out_path.exists() else []
    by_kw = {}
    for r in rows:
        k = r.get("matched_keyword")
        by_kw.setdefault(k, {"rows": 0, "unique_ids": set(), "min_date": None, "max_date": None})
        by_kw[k]["rows"] += 1
        by_kw[k]["unique_ids"].add(r.get("announcementId"))
        d = r.get("date_cst") or ""
        if d:
            by_kw[k]["min_date"] = min(by_kw[k]["min_date"] or d, d)
            by_kw[k]["max_date"] = max(by_kw[k]["max_date"] or d, d)
    summary = {
        "ts": _now(), "out": str(out_path), "rows_total": len(rows),
        "unique_announcement_ids": len({r.get("announcementId") for r in rows}),
        "by_keyword": {k: {"rows": v["rows"], "unique_ids": len(v["unique_ids"]),
                           "min_date": v["min_date"], "max_date": v["max_date"]}
                       for k, v in sorted(by_kw.items())},
        "queries_done": len(done),
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SUMMARY", json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


def selftest() -> int:
    # title cleaning
    assert clean_title("关于<em>立案</em>的公告") == "关于立案的公告"
    # ms -> CST: 2024-12-06 10:42:16 CST = 2024-12-06 02:42:16 UTC
    ts = int(_dt.datetime(2024, 12, 6, 2, 42, 16, tzinfo=_dt.timezone.utc).timestamp() * 1000)
    d, dt = ms_to_cst(ts)
    assert d == "2024-12-06" and dt == "2024-12-06 10:42:16", (d, dt)
    # norm row
    r = _norm_row({"announcementId": "1", "secCode": "600519", "secName": "贵州茅台",
                   "announcementTitle": "关于<em>立案</em>公告", "announcementTime": ts,
                   "adjunctUrl": "x.PDF", "adjunctSize": 1}, "立案", 2024)
    assert r["title"] == "关于立案公告" and r["date_cst"] == "2024-12-06"
    # dedupe key stability
    assert (r["announcementId"], r["matched_keyword"], r["query_year"]) == ("1", "立案", 2024)
    print("CNINFO_COLLECT_SELFTEST PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    ap.add_argument("--progress", default=str(PROG_DEFAULT))
    ap.add_argument("--summary", default=str(SUMMARY_DEFAULT))
    ap.add_argument("--start-year", type=int, default=2018)
    ap.add_argument("--end-year", type=int, default=2026)
    ap.add_argument("--keywords", default=",".join(DEFAULT_KEYWORDS))
    ap.add_argument("--sleep", type=float, default=0.5)
    ap.add_argument("--max-pages", type=int, default=500)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.smoke:
        return smoke()
    if a.run:
        kws = [x.strip() for x in a.keywords.split(",") if x.strip()]
        return run(pathlib.Path(a.out), pathlib.Path(a.progress), pathlib.Path(a.summary),
                   a.start_year, a.end_year, kws, a.sleep, a.max_pages)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
