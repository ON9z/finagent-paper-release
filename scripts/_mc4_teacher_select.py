# -*- coding: utf-8 -*-
"""选股服务（标准化数据源）：NL 问法 → 妙想/i问财 → 名单 + 字段 + 审计。

⛔ 不用自建因子；数据来自 `query_iwencai_stocks`（问财，空则妙想回落）。
输出 logs/tmp/_mc4/_teacher_select.jsonl（逐条 query + rows + 来源 + 时间）。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, r"C:/Users/<USER>\finagent")
from src.agent.tools.iwencai_query import query_iwencai_stocks  # noqa: E402

OUT = pathlib.Path("logs/tmp/_mc4/_teacher_select.jsonl")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", action="append", default=[])
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    qs = a.query or [
        "近5日主力净流入为正、ROE>15、PE<30 的股票，按主力净流入降序取20只",
        "近5日有负面新闻、且近5日主力净流入为正的股票",
        "PE<15、ROE>10、近20日涨幅为正的股票，按ROE降序取20只",
    ]
    for q in qs:
        t0 = time.time()
        rows = query_iwencai_stocks(q, limit=a.limit)
        rec = {"query": q, "n": len(rows), "rows": rows,
               "sources": sorted({r.get("source_label") for r in rows if r.get("source_label")}),
               "latency_s": round(time.time() - t0, 2),
               "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("Q:", q)
        print(" n", len(rows), "sources", rec["sources"], "latency", rec["latency_s"], "s")
        for r in rows[:5]:
            print(" ", r.get("code"), r.get("name"), r.get("source_label"),
                  str(r.get("extra", {}))[:120])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
