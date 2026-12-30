# -*- coding: utf-8 -*-
"""确认集电池 v2（150 题 = 5 族×30）：与所有 dev/训练股票、日期严格不重叠；口径钉死。

用法：
  python -X utf8 scripts/_mc4_battery_v2.py --date 2026-12-10 --seed 20261220 --n-per 30 \
      --out logs/tmp/_mc4/_battery_confirm.jsonl
排除股票：dev 电池 40、dev 电池训练 125、quote 评测 30、v1 训练 248、开卷题集 149 中出现的全部 code。
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
TMP = pathlib.Path("logs/tmp/_mc4")


def load_codes(paths):
    out = set()
    for p in paths:
        try:
            for l in pathlib.Path(p).read_text(encoding="utf-8").splitlines():
                if not l.strip():
                    continue
                r = json.loads(l)
                if "code" in r and r["code"]:
                    out.add(r["code"])
                for s in r.get("sources", []) or []:
                    if s.get("code") and len(str(s["code"])) == 6:
                        out.add(s["code"])
                it = r.get("_item")
                if it:
                    out.add(it["code"])
                    for c in it.get("cands", []):
                        if len(str(c.get("code", ""))) == 6:
                            out.add(c["code"])
        except Exception:
            pass
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-12-10")
    ap.add_argument("--seed", type=int, default=20261220)
    ap.add_argument("--n-per", type=int, default=30)
    ap.add_argument("--out", default="logs/tmp/_mc4/_battery_confirm.jsonl")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    d = a.date
    dates = [r[0] for r in cur.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=? ORDER BY date DESC", (d,))]
    if len(dates) < 25:
        raise SystemExit("⛔ 日期前不足 25 个交易日")
    d20 = dates[20]
    rows = cur.execute(
        "SELECT code,close,pe_ttm,pb FROM stock_daily_qfq WHERE date=? AND close>0 "
        "AND pe_ttm IS NOT NULL AND pb IS NOT NULL ORDER BY code", (d,)).fetchall()
    ind = dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    fin = {}
    for code, roe, nm, npg, dta in cur.execute(
            "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators "
            "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)"):
        fin[code] = (roe, nm, npg, dta)
    excl = load_codes([
        TMP / "_calc_battery.jsonl", TMP / "_quote_battery_train.jsonl",
        TMP / "_quote_train.jsonl", TMP / "_quote_eval.jsonl",
        TMP / "_openbook_tasks.jsonl", TMP / "_battery_confirm.jsonl",
        TMP / "_quote_battery_eval.jsonl", TMP / "_fresh50.jsonl",
    ])
    pool = [r[0] for r in rows if r[0] not in excl and r[0] in fin]
    by_code = {r[0]: r for r in rows}
    med = {}
    for c in pool:
        i = ind.get(c)
        if i:
            med.setdefault(i, []).append(by_code[c][2])
    med = {i: sorted(v)[len(v) // 2] for i, v in med.items() if len(v) >= 5}
    rng = random.Random(a.seed)
    rng.shuffle(pool)
    data = {r[0]: r for r in rows}
    out = []
    ci = 0

    def close_at(code, date):
        r = cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",
                        (code, date)).fetchone()
        return None if not r else r[0]

    def add(kind, code, q, gold, src):
        if gold is None:
            return
        out.append({"id": f"bc_{kind}_{len(out):03d}", "kind": kind, "code": code,
                    "date": d, "question": q, "gold": gold, "sources": src})

    need = a.n_per
    # ret20
    got = 0
    while got < need and ci < len(pool):
        c = pool[ci]; ci += 1
        p0, p1 = close_at(c, d20), close_at(c, d)
        if not p0 or not p1:
            continue
        gold = round((p1 / p0 - 1) * 100, 2)
        add("ret20", c,
            f"{c} 在 {d} 相对 20 个交易日前（{d20}）的涨跌幅（%）是多少？"
            f"口径：((今收/20日前收)−1)×100，保留 2 位小数；只答数值。", gold,
            [{"table": "stock_daily_qfq", "code": c, "date": d, "field": "close", "value": p1},
             {"table": "stock_daily_qfq", "code": c, "date": d20, "field": "close", "value": p0}])
        got += 1
    # vol（口径钉死：简单收益、ddof=1、sqrt252）
    got = 0
    while got < need and ci < len(pool):
        c = pool[ci]; ci += 1
        ds = dates[:20]
        ps = [close_at(c, x) for x in ds]
        if any(p is None for p in ps):
            continue
        rets = [ps[i] / ps[i + 1] - 1 for i in range(len(ps) - 1)]
        mu = sum(rets) / len(rets)
        sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1))
        gold = round(sd * math.sqrt(252) * 100, 2)
        src = [{"table": "stock_daily_qfq", "code": c, "date": x, "field": "close", "value": p}
               for x, p in zip(ds, ps)]
        add("vol", c,
            f"{c} 过去 20 个交易日（{ds[-1]}~{ds[0]}）收盘价的年化波动率（%）是多少？"
            f"口径：日收益 r_t=P_t/P_(t−1)−1（简单收益）；日收益的样本标准差（分母 n−1）；"
            f"年化=日标准差×sqrt(252)×100；保留 2 位小数；只答数值。", gold, src)
        got += 1
    # 行业 PE 溢价
    got = 0
    while got < need and ci < len(pool):
        c = pool[ci]; ci += 1
        i = ind.get(c)
        if not i or i not in med:
            continue
        pe = data[c][2]
        gold = round((pe / med[i] - 1) * 100, 2)
        add("pe_premium", c,
            f"{c} 的 PE_TTM 相对其所属行业（{i}）PE_TTM 中位数的溢价（%）是多少？"
            f"口径：((个股PE/行业中位PE)−1)×100，保留 2 位小数；只答数值。", gold,
            [{"table": "stock_daily_qfq", "code": c, "date": d, "field": "pe_ttm", "value": pe},
             {"table": "derived", "code": i, "date": d, "field": "pe_ttm_median", "value": med[i]}])
        got += 1
    # PEG
    got = 0
    while got < need and ci < len(pool):
        c = pool[ci]; ci += 1
        f = fin.get(c)
        if not f or f[2] is None or f[2] <= 0:
            continue
        pe = data[c][2]
        gold = round(pe / f[2], 2)
        add("peg", c,
            f"{c} 的 PEG（PE_TTM ÷ 净利同比增速）是多少？口径：增速以百分数数值代入"
            f"（如 22.15 表示 22.15%），保留 2 位小数；只答数值。", gold,
            [{"table": "stock_daily_qfq", "code": c, "date": d, "field": "pe_ttm", "value": pe},
             {"table": "fundamental_indicators", "code": c, "field": "profit_growth", "value": f[2]}])
        got += 1
    # 杜邦周转
    got = 0
    while got < need and ci < len(pool):
        c = pool[ci]; ci += 1
        f = fin.get(c)
        if not f or None in f or f[1] == 0:
            continue
        roe, nm, npg, dta = f
        gold = round((roe / nm) * (1 - dta / 100), 2)
        add("dupont_turn", c,
            f"用杜邦分解求 {c} 的总资产周转率（ROE=净利率×周转率×权益乘数，"
            f"权益乘数=1/(1−资产负债率)）。ROE {roe}%、净利率 {nm}%、资产负债率 {dta}%"
            f"（均为百分数数值，如 {dta} 表示 {dta}%）；保留 2 位小数；只答数值。", gold,
            [{"table": "fundamental_indicators", "code": c, "field": "roe", "value": roe},
             {"table": "fundamental_indicators", "code": c, "field": "net_margin", "value": nm},
             {"table": "fundamental_indicators", "code": c, "field": "debt_to_asset", "value": dta}])
        got += 1
    pathlib.Path(a.out).write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    # 自检：从 sources 独立复算
    import collections
    bad = 0
    for x in out:
        k, s = x["kind"], x["sources"]
        if k == "ret20":
            v = round((s[0]["value"] / s[1]["value"] - 1) * 100, 2)
        elif k == "vol":
            ps = [y["value"] for y in s]
            rets = [ps[i] / ps[i + 1] - 1 for i in range(len(ps) - 1)]
            mu = sum(rets) / len(rets)
            sd = math.sqrt(sum((y - mu) ** 2 for y in rets) / (len(rets) - 1))
            v = round(sd * math.sqrt(252) * 100, 2)
        elif k == "pe_premium":
            v = round((s[0]["value"] / s[1]["value"] - 1) * 100, 2)
        elif k == "peg":
            v = round(s[0]["value"] / s[1]["value"], 2)
        else:
            v = round((s[0]["value"] / s[1]["value"]) * (1 - s[2]["value"] / 100), 2)
        if abs(v - x["gold"]) > 1e-9:
            bad += 1
            if bad <= 5:
                print("SELFCHECK_BAD", x["id"], v, x["gold"])
    print("battery", len(out), collections.Counter(x["kind"] for x in out), "selfcheck_bad", bad)
    print("codes", len({x["code"] for x in out}), "date", d, "excluded", len(excl))
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
