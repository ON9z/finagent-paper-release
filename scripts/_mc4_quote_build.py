# -*- coding: utf-8 -*-
"""quote-first 语料：候选证据池 + 最小证据集 + 算子（⛔ 模型不算数）。

训练集：train 股票（与评测股票不重叠）× train 日期；20% 弃答（证据不足→abstain）。
评测集：_openbook_tasks.jsonl 每类前 10 条（数值 lookup；与开卷评测同题同金标）。
输出：logs/tmp/_mc4/_quote_train.jsonl / _quote_eval.jsonl
"""
from __future__ import annotations

import json
import pathlib
import random
import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
EVAL_TASKS = pathlib.Path("logs/tmp/_mc4/_openbook_tasks.jsonl")
OUT_TRAIN = pathlib.Path("logs/tmp/_mc4/_quote_train.jsonl")
OUT_EVAL = pathlib.Path("logs/tmp/_mc4/_quote_eval.jsonl")
UNIT = {"close": "元", "pe_ttm": "倍", "pb": "倍", "roe": "%", "net_margin": "%",
        "revenue_growth": "%", "profit_growth": "%", "debt_to_asset": "%"}
DAILY_FIELDS = ("close", "pe_ttm", "pb")


def row(table, code, date, field, value):
    return {"table": table, "code": code, "date": date, "field": field,
            "unit": UNIT.get(field, ""), "value": value}


class Builder:
    def __init__(self, cur, rng, codes, data, fin, dates):
        self.cur, self.rng, self.codes = cur, rng, codes
        self.data, self.fin, self.dates = data, fin, dates

    def _daily(self, code, d, field):
        col = {"close": "close", "pe_ttm": "pe_ttm", "pb": "pb"}[field]
        r = self.cur.execute(
            f"SELECT {col} FROM stock_daily_qfq WHERE code=? AND date=?", (code, d)).fetchone()
        return None if not r else r[0]

    def _other(self, code):
        while True:
            o = self.rng.choice(self.codes)
            if o != code and o in self.data:
                return o

    def daily_negs(self, code, field, d, val, k=4):
        out, seen = [], set()
        # 1) 同股异期
        for d2 in self.rng.sample(self.dates, min(8, len(self.dates))):
            if d2 == d:
                continue
            v = self._daily(code, d2, field)
            if v is not None and v != val:
                out.append(row("stock_daily_qfq", code, d2, field, v))
                seen.add((code, d2, field))
                break
        # 2) 异股同期
        for _ in range(20):
            o = self._other(code)
            v = self._daily(o, d, field)
            if v is not None and v != val and (o, d, field) not in seen:
                out.append(row("stock_daily_qfq", o, d, field, v))
                seen.add((o, d, field))
                break
        # 3) 数值相近异股（±10%）
        if isinstance(val, (int, float)) and val:
            lo, hi = sorted((val * 0.9, val * 1.1))
            col = field
            rr = self.cur.execute(
                f"SELECT code,{col} FROM stock_daily_qfq WHERE date=? AND {col} BETWEEN ? AND ? "
                f"AND code!=? ORDER BY ABS({col}-?) LIMIT 5", (d, lo, hi, code, val)).fetchall()
            for o, v in rr:
                if o != code and (o, d, field) not in seen:
                    out.append(row("stock_daily_qfq", o, d, field, v))
                    seen.add((o, d, field))
                    break
        # 4) 同股同期异字段（口径混淆）
        for f2 in DAILY_FIELDS:
            if f2 != field:
                v = self._daily(code, d, f2)
                if v is not None:
                    out.append(row("stock_daily_qfq", code, d, f2, v))
                    seen.add((code, d, f2))
                    break
        # 兜底补足
        while len(out) < k:
            o = self._other(code)
            v = self._daily(o, d, field)
            if v is not None and (o, d, field) not in seen and v != val:
                out.append(row("stock_daily_qfq", o, d, field, v))
                seen.add((o, d, field))
            else:
                d2 = self.rng.choice(self.dates)
                v2 = self._daily(code, d2, field)
                if v2 is not None:
                    out.append(row("stock_daily_qfq", code, d2, field, v2))
        return out[:k]

    def fund_negs(self, code, rpt, need, k=4):
        out, seen = [], set()
        fields = ("roe", "net_margin", "revenue_growth", "profit_growth", "debt_to_asset")
        rowmap = lambda c, f, d: row("fundamental_indicators", c, d, f, self.fin[c][fields.index(f) + 1])
        for _ in range(30):
            o = self._other(code)
            fo = self.fin.get(o)
            if not fo or fo[0] != rpt:
                continue
            f = need[len(out) % len(need)]
            if (o, f) not in seen:
                out.append(rowmap(o, f, rpt))
                seen.add((o, f))
            if len(out) >= 2:
                break
        # 同股同报告期、非必需字段（口径混淆）
        for f in ("net_margin", "profit_growth", "revenue_growth", "roe"):
            if f not in need and (code, f) not in seen:
                if self.fin[code][fields.index(f) + 1] is not None:
                    out.append(rowmap(code, f, rpt))
                    seen.add((code, f))
                break
        # 异股异期
        for _ in range(30):
            o = self._other(code)
            fo = self.fin.get(o)
            if not fo or fo[0] == rpt:
                continue
            f = need[0]
            if fo[fields.index(f) + 1] is not None:
                out.append(rowmap(o, f, fo[0]))
                break
        while len(out) < k:  # 兜底
            o = self._other(code)
            fo = self.fin.get(o)
            if fo:
                f = fields[len(out) % len(fields)]
                if fo[fields.index(f) + 1] is not None:
                    out.append(rowmap(o, f, fo[0]))
            else:
                out.append(rowmap(code, fields[len(out) % len(fields)], rpt))
        return out[:k]


def mk(rng, kind, code, q, pos, neg, op, ans, abstain=False):
    cands = list(neg if abstain else pos + neg)
    idx = list(range(len(cands)))
    rng.shuffle(idx)
    shuffled = [cands[i] for i in idx]
    for cid, c in enumerate(shuffled):
        c["cid"] = cid
    remap = {old: new for new, old in enumerate(idx)}
    gold_spans = [] if abstain else sorted(remap[i] for i in range(len(pos)))
    return {"kind": kind, "code": code, "question": q, "cands": shuffled,
            "gold_spans": gold_spans, "gold_op": "abstain" if abstain else op,
            "gold_answer": None if abstain else ans}


def main() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    rng = random.Random(20261213)
    eval_date = "2026-12-11"
    dates = [r[0] for r in cur.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE date>=?", (eval_date,))]
    train_dates = [r[0] for r in cur.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE date<'2026-12-11' AND date>='2026-09-01' "
        "ORDER BY date")]
    rows = cur.execute(
        "SELECT code,close,pe_ttm,pb FROM stock_daily_qfq WHERE date=? AND close>0 "
        "AND pe_ttm IS NOT NULL AND pb IS NOT NULL AND amount>5e7 ORDER BY code",
        (eval_date,)).fetchall()
    fin = {}
    for code, rpt, roe, nm, rev, npg, dta in cur.execute(
            "SELECT code,report_date,roe_avg,net_margin,revenue_growth,profit_growth,debt_to_asset "
            "FROM fundamental_indicators WHERE report_date=(SELECT MAX(report_date) "
            "FROM fundamental_indicators)"):
        fin[code] = (rpt, roe, nm, rev, npg, dta)
    allc = [r[0] for r in rows if r[0] in fin]
    data = {r[0]: r for r in rows}

    # ---- 评测集（先定，train 股票必须排除它们）----
    tasks = [json.loads(l) for l in EVAL_TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    ev_tasks, seen_k = [], {}
    for t in tasks:
        k = t["kind"]
        if len([x for x in ev_tasks if x["kind"] == k]) >= 10:
            continue
        if k == "lookup" and t["sources"][0]["field"] == "industry":
            continue  # quote 语料只做数值题
        ev_tasks.append(t)
    ev_codes = {t["code"] for t in ev_tasks} | {s["code"] for t in ev_tasks for s in t["sources"]}
    train_codes = [c for c in allc if c not in ev_codes]
    B = Builder(cur, rng, train_codes, data, fin, train_dates)

    # ---- 训练集 ----
    tr = []
    for i in range(260):
        if not train_codes:
            break
        code = rng.choice(train_codes)
        d = rng.choice(train_dates)
        v = data.get(code)
        if v is None:
            continue
        kind = ("lookup", "multi-hop", "calc")[i % 3]
        abstain = rng.random() < 0.2
        if kind == "lookup":
            field = DAILY_FIELDS[i % 3]
            val = B._daily(code, d, field)  # ⚠ 必须取【该日期】的真值（不是 eval_date 的值）
            if val is None or val == 0:
                continue
            q = f"{code} 在 {d} 的 {field} 是多少？只答数值。"
            pos = [row("stock_daily_qfq", code, d, field, val)]
            neg = B.daily_negs(code, field, d, val)
            tr.append(mk(rng, kind, code, q, pos, neg, "read", val, abstain))
        elif kind == "multi-hop":
            # ⚠ 2026-12-13 修：原训练只有 compare、没有 ratio:pb,pe_ttm ⇒ 评测的
            #   「PB/PE 比值」族是 OOD（实测 v1 适配器 qe_11 失败）。按 i%2 轮流补上。
            if i % 2 == 0:
                other = rng.choice([c for c in train_codes if c != code and c in data])
                va = B._daily(code, d, "pe_ttm")
                vb = B._daily(other, d, "pe_ttm")
                if va is None or vb is None or va == vb:
                    continue
                gold_code = code if va > vb else other
                q = f"{code} 与 {other} 在 {d} 的 PE_TTM 谁更高？答代码。"
                pos = [row("stock_daily_qfq", code, d, "pe_ttm", va),
                       row("stock_daily_qfq", other, d, "pe_ttm", vb)]
                neg = B.daily_negs(code, "pe_ttm", d, va, k=3)
                tr.append(mk(rng, kind, code, q, pos, neg,
                             "compare_max:pe_ttm", gold_code, abstain))
            else:
                pb = B._daily(code, d, "pb")
                pe = B._daily(code, d, "pe_ttm")
                if pb is None or pe is None or pe == 0:
                    continue
                gold = round(pb / pe, 4)
                q = f"{code} 在 {d} 的 PB 与 PE_TTM 的比值（PB/PE，保留4位）是多少？"
                pos = [row("stock_daily_qfq", code, d, "pb", pb),
                       row("stock_daily_qfq", code, d, "pe_ttm", pe)]
                neg = B.daily_negs(code, "pe_ttm", d, pe, k=3)
                tr.append(mk(rng, kind, code, q, pos, neg,
                             "ratio:pb,pe_ttm", gold, abstain))
        else:
            rpt, roe, nm, rev, npg, dta = fin[code]
            if None in (roe, nm, rev, npg, dta):
                continue
            # ⚠ 2026-12-13 修：calc 仅在 i%3==2 时产生 ⇒ i%3 恒为 2，rel_change/
            #   ratio(roe,负债) 从未进训练。改用 (i//3)%3 轮换。
            op3 = (i // 3) % 3
            if op3 == 0:
                gold = round(((1 + npg / 100) / (1 + rev / 100) - 1) * 100, 2)
                q = (f"{code} 净利同比 {npg}%、营收同比 {rev}%，求净利率的相对变化（%）"
                     f"（((1+净利/100)/(1+营收/100)-1)*100，保留2位）。")
                need = ["profit_growth", "revenue_growth"]
                op = "rel_change"
            elif op3 == 1:
                if not dta:
                    continue
                gold = round(roe / dta, 2)
                q = f"{code} 的 ROE 为 {roe}%、资产负债率 {dta}%，求 ROE/负债率（保留2位）。"
                need = ["roe", "debt_to_asset"]
                op = "ratio:roe,debt_to_asset"
            else:
                gold = round(roe - nm, 2)
                q = f"{code} 的净利率 {nm}% 与 ROE {roe}%，求两者之差（百分点，保留2位）。"
                need = ["roe", "net_margin"]
                op = "diff"
            fields = ("roe", "net_margin", "revenue_growth", "profit_growth", "debt_to_asset")
            pos = [row("fundamental_indicators", code, rpt, f, fin[code][fields.index(f) + 1])
                   for f in need]
            neg = B.fund_negs(code, rpt, need, k=3)
            tr.append(mk(rng, kind, code, q, pos, neg, op, gold, abstain))
    for i, x in enumerate(tr):
        x["id"] = f"qt_{i:03d}_{x['kind']}"

    # ---- 评测集 ----
    ev = []
    for t in ev_tasks:
        kind = t["kind"]
        srcs = t["sources"]
        if kind == "lookup":
            s = srcs[0]
            op = "read"
            if s["field"] == "roe":  # 财报字段（report_date 是期间）
                rpt = fin[t["code"]][0]
                pos = [row("fundamental_indicators", t["code"], rpt, "roe", s["value"])]
                neg = B.fund_negs(t["code"], rpt, ["roe"], k=4)
            else:
                pos = [row(s["table"], s["code"], s["date"], s["field"], s["value"])]
                neg = B.daily_negs(t["code"], s["field"], eval_date, s["value"])
        elif kind == "multi-hop":
            pos = [row(s["table"], s["code"], s["date"], s["field"], s["value"]) for s in srcs]
            op = "compare_max:pe_ttm" if "谁更高" in t["question"] else "ratio:pb,pe_ttm"
            neg = B.daily_negs(t["code"], "pe_ttm", eval_date, srcs[0]["value"], k=3)
        else:
            if "相对变化" in t["question"]:
                need, op = ["profit_growth", "revenue_growth"], "rel_change"
            elif "ROE/负债率" in t["question"]:
                need, op = ["roe", "debt_to_asset"], "ratio:roe,debt_to_asset"
            else:
                need, op = ["roe", "net_margin"], "diff"
            rpt = fin[t["code"]][0]
            pos = [row("fundamental_indicators", t["code"], rpt, f,
                       s["value"]) for f in need
                   for s in srcs if s.get("field") == f]
            neg = B.fund_negs(t["code"], rpt, need, k=3)
        ev.append(mk(rng, kind, t["code"], t["question"], pos, neg, op, t["gold"]))
    for i, x in enumerate(ev):
        x["id"] = f"qe_{i:02d}_{x['kind']}"

    OUT_TRAIN.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in tr) + "\n",
                         encoding="utf-8")
    OUT_EVAL.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in ev) + "\n",
                        encoding="utf-8")
    import collections
    print("train", len(tr), collections.Counter(x["kind"] for x in tr),
          "abstain", sum(1 for x in tr if x["gold_op"] == "abstain"))
    print("eval", len(ev), collections.Counter(x["kind"] for x in ev))
    # 自检：每条 gold 用算子回算必须等于 gold_answer
    from _mc4_quote_common import compute
    bad = 0
    for x in tr + ev:
        if x["gold_op"] == "abstain":
            continue
        ok, v = compute(x, x["gold_spans"], x["gold_op"])
        if not ok or not (str(v) == str(x["gold_answer"]) or
                          (isinstance(v, (int, float)) and isinstance(x["gold_answer"], (int, float))
                           and abs(float(v) - float(x["gold_answer"])) <= 0.011)):
            bad += 1
            if bad <= 5:
                print("SELFCHECK_BAD", x["id"], x["gold_op"], "computed", v, "gold", x["gold_answer"])
    print("selfcheck_bad", bad)
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
