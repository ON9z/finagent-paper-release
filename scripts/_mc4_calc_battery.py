# -*- coding: utf-8 -*-
"""真实多步计算电池（40 题，5 族 × 8）：20日收益 / 20日年化波动 / 行业PE溢价 /
PEG / 杜邦总资产周转率。金标全部由 DB 复算；题面给公式与保留位数。

用途：测老师（LLM）在真实多步算术上的错误率；学生侧 = quote 选证据 + 代码算子
（算子在 _mc4_quote_common 同一口径）。⛔ 不是末位数字把戏：全部是估值/风控常用量。
"""
from __future__ import annotations

import json
import math
import pathlib
import random
import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT = pathlib.Path("logs/tmp/_mc4/_calc_battery.jsonl")


def main() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    d = "2026-12-11"
    dates = [r[0] for r in cur.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=? ORDER BY date DESC", (d,))]
    d20 = dates[20]
    rows = cur.execute(
        "SELECT code,close,pe_ttm,pb FROM stock_daily_qfq WHERE date=? AND close>0 "
        "AND pe_ttm IS NOT NULL ORDER BY code", (d,)).fetchall()
    ind = dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    fin = {}
    for code, roe, nm, npg, dta in cur.execute(
            "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators "
            "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)"):
        fin[code] = (roe, nm, npg, dta)
    # 行业中位 PE
    by_ind = {}
    for c, close, pe, pb in rows:
        i = ind.get(c)
        if i:
            by_ind.setdefault(i, []).append(pe)
    med = {i: sorted(v)[len(v) // 2] for i, v in by_ind.items() if len(v) >= 5}
    codes = [r[0] for r in rows]
    rng = random.Random(20261214)
    rng.shuffle(codes)
    data = {r[0]: r for r in rows}
    out = []

    def close_at(code, date):
        r = cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",
                        (code, date)).fetchone()
        return None if not r else r[0]

    def add(kind, code, q, gold, src):
        if gold is None:
            return
        out.append({"id": f"cb_{kind}_{len(out):03d}", "kind": kind, "code": code,
                    "question": q, "gold": gold, "sources": src})

    n_each = 8
    ci = 0
    # 1) ret20
    got = 0
    while got < n_each and ci < len(codes):
        c = codes[ci]; ci += 1
        p0, p1 = close_at(c, d20), close_at(c, d)
        if not p0 or not p1:
            continue
        gold = round((p1 / p0 - 1) * 100, 2)
        add("ret20", c, f"{c} 在 {d} 相对 20 个交易日前（{d20}）的涨跌幅（%）是多少？"
                        f"（(今收/20日前收-1)*100，保留2位）",
            gold, [{"table": "stock_daily_qfq", "code": c, "date": d, "field": "close", "value": p1},
                   {"table": "stock_daily_qfq", "code": c, "date": d20, "field": "close", "value": p0}])
        got += 1
    # 2) vol20
    got = 0
    while got < n_each and ci < len(codes):
        c = codes[ci]; ci += 1
        ds = dates[1:21]  # 20 个交易日（不含 d? 用含 d 的连续 20 个收盘）
        ds = dates[0:20]
        ps = [close_at(c, x) for x in ds]
        if any(p is None for p in ps):
            continue
        rets = [ps[i] / ps[i + 1] - 1 for i in range(len(ps) - 1)]
        mu = sum(rets) / len(rets)
        sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1))
        gold = round(sd * math.sqrt(252) * 100, 2)
        src = [{"table": "stock_daily_qfq", "code": c, "date": x, "field": "close", "value": p}
               for x, p in zip(ds, ps)]
        add("vol20", c, f"{c} 过去 20 个交易日（{ds[-1]}~{ds[0]}）的收盘价年化波动率（%）是多少？"
                        f"（日收益样本标准差×sqrt(252)*100，保留2位）", gold, src)
        got += 1
    # 3) pe_premium
    got = 0
    while got < n_each and ci < len(codes):
        c = codes[ci]; ci += 1
        i = ind.get(c)
        if not i or i not in med:
            continue
        pe = data[c][2]
        gold = round((pe / med[i] - 1) * 100, 2)
        add("pe_premium", c,
            f"{c} 的 PE_TTM 相对其所属行业（{i}）PE_TTM 中位数的溢价（%）是多少？"
            f"（(个股PE/行业中位PE-1)*100，保留2位）", gold,
            [{"table": "stock_daily_qfq", "code": c, "date": d, "field": "pe_ttm", "value": pe},
             {"table": "derived", "code": i, "date": d, "field": "pe_ttm_median", "value": med[i]}])
        got += 1
    # 4) PEG
    got = 0
    while got < n_each and ci < len(codes):
        c = codes[ci]; ci += 1
        f = fin.get(c)
        if not f or f[2] is None or f[2] <= 0:
            continue
        pe = data[c][2]
        gold = round(pe / f[2], 2)
        add("peg", c, f"{c} 的 PEG（PE_TTM ÷ 净利同比增速）是多少？（保留2位）", gold,
            [{"table": "stock_daily_qfq", "code": c, "date": d, "field": "pe_ttm", "value": pe},
             {"table": "fundamental_indicators", "code": c, "field": "profit_growth", "value": f[2]}])
        got += 1
    # 5) 杜邦周转率
    got = 0
    while got < n_each and ci < len(codes):
        c = codes[ci]; ci += 1
        f = fin.get(c)
        if not f or None in (f[0], f[1], f[3]) or f[1] == 0:
            continue
        roe, nm, dta = f[0], f[1], f[3]
        gold = round((roe / nm) * (1 - dta / 100), 2)
        add("dupont_turn", c,
            f"用杜邦分解求 {c} 的总资产周转率（ROE=净利率×周转率×权益乘数，权益乘数=1/(1-资产负债率)），"
            f"ROE {roe}%、净利率 {nm}%、资产负债率 {dta}%，保留2位。", gold,
            [{"table": "fundamental_indicators", "code": c, "field": "roe", "value": roe},
             {"table": "fundamental_indicators", "code": c, "field": "net_margin", "value": nm},
             {"table": "fundamental_indicators", "code": c, "field": "debt_to_asset", "value": dta}])
        got += 1
    OUT.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    import collections
    print("battery", len(out), collections.Counter(x["kind"] for x in out))
    for k in ("ret20", "vol20", "pe_premium", "peg", "dupont_turn"):
        xs = [x for x in out if x["kind"] == k]
        if xs:
            print(k, "sample gold", xs[0]["gold"], "|", xs[0]["question"][:80])
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
