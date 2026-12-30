# -*- coding: utf-8 -*-
"""把 Hy4（WorkBuddy web）的答案转成统一 run 记录（arm=hy4）。

输入：logs/tmp/_mc4/_soft_hy4_out.jsonl（{id:<date>_<set>, answer,...}）
输出：追加到 logs/tmp/_mc4/_soft_runs.jsonl
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

from _mc4_soft_run import extract_json, validate  # noqa: E402

T = pathlib.Path("logs/tmp/_mc4/_soft_tables")
IN = pathlib.Path("logs/tmp/_mc4/_soft_hy4_out.jsonl")
OUT = pathlib.Path("logs/tmp/_mc4/_soft_runs.jsonl")


def main() -> int:
    if not IN.exists():
        print("no hy4 output yet")
        return 1
    done = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                if r.get("arm") == "hy4":
                    done.add((r["date"], r["set"]))
            except Exception:
                pass
    n = 0
    for line in IN.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        date, s = rec["id"].split("_", 1)
        if (date, s) in done:
            continue
        tab = json.loads((T / f"{date}_{s}.json").read_text(encoding="utf-8"))
        anons = {r["anon"] for r in tab["rows"]}
        picks, reason = validate(extract_json(rec.get("answer", "")), anons)
        out = {"date": date, "set": s, "arm": "hy4", "picks": picks,
               "valid": bool(picks), "reason": reason, "retries": 0,
               "prompt_hash": tab["prompt_hash"], "table_hash": tab["table_hash"],
               "raw": (rec.get("answer") or "")[:6000], "usage": {},
               "latency_s": None, "at": rec.get("at")}
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(out, ensure_ascii=False) + "\n")
        n += 1
        print("INGEST", date, s, "valid", bool(picks), reason, flush=True)
    print("done", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
