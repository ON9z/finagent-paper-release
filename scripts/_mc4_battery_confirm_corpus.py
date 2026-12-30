# -*- coding: utf-8 -*-
"""确认集（150）转成 quote 评测题：候选池 = 金标行 + 4 条异股负例；vol 只选 1 行（代码取全窗）。"""
from __future__ import annotations

import json
import pathlib
import random
import sqlite3
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "evals"))
from run import build_prompt  # noqa: E402
from _mc4_quote_common import compute, render_user  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
TMP = REPO / "logs/tmp/_mc4"
UNIT = {"close": "元", "pe_ttm": "倍", "pb": "倍", "roe": "%", "net_margin": "%",
        "revenue_growth": "%", "profit_growth": "%", "debt_to_asset": "%", "pe_ttm_median": "倍"}


def row(s):
    f = s.get("field", "")
    return {"table": s.get("table", ""), "code": s.get("code", ""), "date": s.get("date", ""),
            "field": f, "unit": UNIT.get(f, ""), "value": s.get("value")}


def mk(rng, item_id, kind, code, q, cands, gold_idx, op, ans):
    idx = list(range(len(cands)))
    rng.shuffle(idx)
    shuffled = [cands[i] for i in idx]
    for cid, c in enumerate(shuffled):
        c["cid"] = cid
    remap = {old: new for new, old in enumerate(idx)}
    return {"id": item_id, "kind": kind, "code": code, "question": q, "cands": shuffled,
            "gold_spans": sorted(remap[i] for i in gold_idx), "gold_op": op, "gold_answer": ans}


def main() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    rng = random.Random(20261221)
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--battery", default="logs/tmp/_mc4/_battery_confirm.jsonl")
    ap.add_argument("--out", default="logs/tmp/_mc4/_battery_confirm_tasks.jsonl"); a = ap.parse_args()
    items = [json.loads(l) for l in pathlib.Path(a.battery).read_text(encoding="utf-8").splitlines()]
    allc = [r[0] for r in cur.execute("SELECT code FROM stock_daily_qfq WHERE date='2026-12-10'")]
    ind = dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    med = {}
    for c in allc:
        i = ind.get(c)
        if i:
            pe = cur.execute("SELECT pe_ttm FROM stock_daily_qfq WHERE code=? AND date='2026-12-10'",
                             (c,)).fetchone()
            if pe and pe[0] is not None:
                med.setdefault(i, []).append(pe[0])
    med = {i: sorted(v)[len(v) // 2] for i, v in med.items() if len(v) >= 5}
    fin = {}
    for c, roe, nm, ng, dta in cur.execute(
            "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators "
            "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)"):
        fin[c] = (roe, nm, ng, dta)

    def close_at(c, d):
        r = cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?", (c, d)).fetchone()
        return None if not r else r[0]

    def others(code, k=6):
        out = []
        for c in allc:
            if c != code:
                out.append(c)
            if len(out) >= k:
                break
        return out

    tasks = []
    for it in items:
        kind, code = it["kind"], it["code"]
        pos = [row(s) for s in it["sources"]]
        oc = others(code)
        if kind == "vol":
            cands = list(pos)
            for o in oc[:1]:
                for s in pos[:4]:
                    v = close_at(o, s["date"])
                    if v:
                        cands.append({"table": "stock_daily_qfq", "code": o, "date": s["date"],
                                      "field": "close", "unit": "元", "value": v})
            newest = max(pos, key=lambda s: s["date"])
            tasks.append(mk(rng, it["id"], kind, code, it["question"], cands,
                            [cands.index(newest)], "vol", it["gold"]))
        elif kind == "ret20":
            cands = list(pos)
            for o in oc[:2]:
                for s in pos:
                    v = close_at(o, s["date"])
                    if v:
                        cands.append({"table": "stock_daily_qfq", "code": o, "date": s["date"],
                                      "field": "close", "unit": "元", "value": v})
            tasks.append(mk(rng, it["id"], kind, code, it["question"], cands, [0, 1], "ret20", it["gold"]))
        elif kind == "pe_premium":
            cands = list(pos)
            for o in oc[:3]:
                pe = cur.execute("SELECT pe_ttm FROM stock_daily_qfq WHERE code=? AND date='2026-12-10'",
                                 (o,)).fetchone()
                if pe and pe[0] is not None:
                    cands.append({"table": "stock_daily_qfq", "code": o, "date": "2026-12-10",
                                  "field": "pe_ttm", "unit": "倍", "value": pe[0]})
                    if len(cands) - len(pos) >= 2:
                        break
            for i2, m in med.items():
                if i2 != pos[1]["code"]:
                    cands.append({"table": "derived", "code": i2, "date": "2026-12-10",
                                  "field": "pe_ttm_median", "unit": "倍", "value": m})
                    break
            tasks.append(mk(rng, it["id"], kind, code, it["question"], cands, [0, 1], "pe_premium", it["gold"]))
        elif kind == "peg":
            cands = list(pos)
            for o in oc[:4]:
                if o in fin and fin[o][2] is not None:
                    pe = cur.execute("SELECT pe_ttm FROM stock_daily_qfq WHERE code=? AND date='2026-12-10'",
                                     (o,)).fetchone()
                    if pe and pe[0] is not None:
                        cands.append({"table": "stock_daily_qfq", "code": o, "date": "2026-12-10",
                                      "field": "pe_ttm", "unit": "倍", "value": pe[0]})
                        cands.append({"table": "fundamental_indicators", "code": o, "date": "",
                                      "field": "profit_growth", "unit": "%", "value": fin[o][2]})
                if len(cands) - len(pos) >= 4:
                    break
            tasks.append(mk(rng, it["id"], kind, code, it["question"], cands, [0, 1], "peg", it["gold"]))
        else:
            cands = list(pos)
            for o in oc[:4]:
                if o in fin and None not in fin[o]:
                    for f, vi in (("roe", 0), ("net_margin", 1), ("debt_to_asset", 3)):
                        cands.append({"table": "fundamental_indicators", "code": o, "date": "",
                                      "field": f, "unit": "%", "value": fin[o][vi]})
                if len(cands) - len(pos) >= 4:
                    break
            tasks.append(mk(rng, it["id"], kind, code, it["question"], cands, [0, 1, 2],
                            "dupont_turn", it["gold"]))

    bad = 0
    for t in tasks:
        ok, v = compute(t, t["gold_spans"], t["gold_op"])
        if not ok or abs(float(v) - float(t["gold_answer"])) > 1e-9:
            bad += 1
            if bad <= 5:
                print("SELFCHECK_BAD", t["id"], v, t["gold_answer"])
    out = []
    for t in tasks:
        tt = {"id": t["id"], "type": "format", "input": render_user(t), "criteria": {},
              "skeleton_id": "sk_quote", "slots": {"kind": t["kind"]}}
        tt["_item"] = t
        tt["_prompt"] = build_prompt(tt)
        out.append(tt)
    pathlib.Path(a.out).write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    print("tasks", len(out), "selfcheck_bad", bad)
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
