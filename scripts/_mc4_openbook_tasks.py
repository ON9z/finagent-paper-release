# -*- coding: utf-8 -*-
"""A 股开卷题集（150 条）：lookup / multi-hop / calc，金标全部来自 DB、可复算。

每类 50 条；同一批股票/日期；输出 logs/tmp/_mc4/_openbook_tasks.jsonl
{schema: id, kind, question, gold, sources:[{table,code,date,field,value}]}
⛔ 不用老师答案当金标；检索源 = DB 行（评测时渲染成上下文）。
"""
from __future__ import annotations

import json
import pathlib
import random
import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT = pathlib.Path("logs/tmp/_mc4/_openbook_tasks.jsonl")


def main() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    d = "2026-12-11"
    rows = cur.execute(
        "SELECT code,close,pe_ttm,pb,total_mv FROM stock_daily_qfq WHERE date=? AND close>0 "
        "AND amount>5e7 ORDER BY code", (d,)).fetchall()
    # 加行业/ROE
    ind = dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    fin = {}
    for code, roe, nm, rev, npg, dta in cur.execute(
            "SELECT code,roe_avg,net_margin,revenue_growth,profit_growth,debt_to_asset "
            "FROM fundamental_indicators WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)"):
        fin[code] = (roe, nm, rev, npg, dta)
    # ⚠ 2026-12-13 修：multi-hop 的金标是「谁 PE 高 / PB÷PE」，若 pe/pb 为 NULL，
    #   `(x or 0)` 会把缺失读成 0 并判出错误金标 ⇒ 采样前先剔除。
    rows = [r for r in rows if r[0] in fin and r[2] is not None and r[3] is not None]
    rng = random.Random(20261213)
    codes = rng.sample([r[0] for r in rows], 50)
    data = {r[0]: r for r in rows}
    out = []
    # lookup 50：字段查询
    for i, c in enumerate(codes):
        r = data[c]
        field = ["close", "pe_ttm", "pb", "roe", "industry"][i % 5]
        val = {"close": r[1], "pe_ttm": r[2], "pb": r[3], "roe": fin[c][0],
               "industry": ind.get(c)}[field]
        name = {"close": "收盘价", "pe_ttm": "PE_TTM", "pb": "PB", "roe": "ROE(%)",
                "industry": "申万一级行业"}[field]
        out.append({"id": f"ob_l{i:02d}", "kind": "lookup", "code": c,
                    "question": f"{c}（{ind.get(c,'')}）在 {d} 的{name}是多少？只答数值/名称。",
                    "gold": val, "sources": [{"table": "stock_daily_qfq/fundamental_indicators",
                                              "code": c, "date": d, "field": field, "value": val}]})
    # multi-hop 50：比较/比率
    for i in range(50):
        a, b = codes[2 * i % 50], codes[(2 * i + 7) % 50]
        kind = i % 2
        if kind == 0:
            q = f"{a} 与 {b} 在 {d} 的 PE_TTM 谁更高？答代码。"
            gold = a if (data[a][2] or 0) > (data[b][2] or 0) else b
        else:
            q = f"{a} 在 {d} 的 PB 与 PE_TTM 的比值（PB/PE，保留4位）是多少？"
            gold = round((data[a][3] or 0) / (data[a][2] or 1), 4) if data[a][2] else None
            if gold is None:
                q = f"{a} 与 {b} 在 {d} 的 ROE 谁更高？答代码。"
                gold = a if (fin[a][0] or 0) > (fin[b][0] or 0) else b
        # ⚠ 2026-12-13 修：原先只写字段名不写值 ⇒ 开卷臂拿不到证据（评测假阴性）。
        #   证据必须含两边的真实取值（开卷 = 检索到了 DB 行）。
        if kind == 0:
            src = [{"table": "stock_daily_qfq", "code": a, "date": d, "field": "pe_ttm", "value": data[a][2]},
                   {"table": "stock_daily_qfq", "code": b, "date": d, "field": "pe_ttm", "value": data[b][2]}]
        else:
            src = [{"table": "stock_daily_qfq", "code": a, "date": d, "field": "pb", "value": data[a][3]},
                   {"table": "stock_daily_qfq", "code": a, "date": d, "field": "pe_ttm", "value": data[a][2]}]
        out.append({"id": f"ob_m{i:02d}", "kind": "multi-hop", "code": a,
                    "question": q, "gold": gold, "sources": src})
    # calc 50：复算
    for i in range(50):
        c = codes[i % 50]
        roe, nm, rev, npg, dta = fin[c]
        kind = i % 3
        if kind == 0:
            q = (f"{c} 的净利同比 {npg}%、营收同比 {rev}%，求净利率的相对变化（%）"
                 f"（((1+净利/100)/(1+营收/100)-1)*100，保留2位）。")
            gold = round(((1 + (npg or 0) / 100) / (1 + (rev or 0) / 100) - 1) * 100, 2) if rev is not None else None
        elif kind == 1:
            q = f"{c} 的 ROE 为 {roe}%、资产负债率 {dta}%，求 ROE/负债率（保留2位）。"
            gold = round(roe / dta, 2) if dta else None
        else:
            # ⚠ 2026-12-13 实伤：原句「求两者之差」未写死顺序 ⇒ 老师给 +10.74、金标 -10.74
            #   （ROE−净利率），被误判为错。v2 起题面写死方向。
            q = f"{c} 的净利率 {nm}% 与 ROE {roe}%，求 ROE − 净利率（百分点，保留2位）。"
            gold = round(roe - nm, 2) if (roe is not None and nm is not None) else None
        out.append({"id": f"ob_c{i:02d}", "kind": "calc", "code": c,
                    "question": q, "gold": gold,
                    "sources": [{"table": "fundamental_indicators", "code": c, "field": "roe", "value": roe},
                                {"table": "fundamental_indicators", "code": c, "field": "net_margin", "value": nm},
                                {"table": "fundamental_indicators", "code": c, "field": "revenue_growth", "value": rev},
                                {"table": "fundamental_indicators", "code": c, "field": "profit_growth", "value": npg},
                                {"table": "fundamental_indicators", "code": c, "field": "debt_to_asset", "value": dta}]})
    out = [x for x in out if x["gold"] is not None]
    OUT.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n",
                   encoding="utf-8")
    import collections
    print("tasks", len(out), collections.Counter(x["kind"] for x in out))
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
