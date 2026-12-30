# -*- coding: utf-8 -*-
"""计算面 quote 语料：5 个真实多步算子（ret20/vol20/pe_premium/peg/dupont_turn）。

- eval = _calc_battery.jsonl 的 40 题（金标已在电池里复算过）；
- train = 其他股票、2026-11-28 截面（与 eval 股票/日期都不重叠）；
- 候选 = 金标行 + 4 条硬负例（异股同形）；20% 弃答样本。
输出：_quote_battery_train.jsonl / _quote_battery_eval.jsonl
"""
from __future__ import annotations

import json
import math
import pathlib
import random
import sqlite3
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _mc4_quote_common import compute  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
TMP = HERE.parent / "logs/tmp/_mc4"


def mk(rng, kind, code, q, pos, neg, op, ans, abstain=False):
    cands = list(neg if abstain else pos + neg)
    idx = list(range(len(cands)))
    rng.shuffle(idx)
    shuffled = [cands[i] for i in idx]
    for cid, c in enumerate(shuffled):
        c["cid"] = cid
    remap = {old: new for new, old in enumerate(idx)}
    return {"kind": kind, "code": code, "question": q, "cands": shuffled,
            "gold_spans": [] if abstain else sorted(remap[i] for i in range(len(pos))),
            "gold_op": "abstain" if abstain else op,
            "gold_answer": None if abstain else ans}


def mk_full(rng, kind, code, q, cands, gold_idx, op, ans, abstain=False):
    """gold_idx = 打乱前要选的行号（可只选 1 行；算子自行按实体取全序列）。"""
    idx = list(range(len(cands)))
    rng.shuffle(idx)
    shuffled = [cands[i] for i in idx]
    for cid, c in enumerate(shuffled):
        c["cid"] = cid
    remap = {old: new for new, old in enumerate(idx)}
    return {"kind": kind, "code": code, "question": q, "cands": shuffled,
            "gold_spans": [] if abstain else sorted(remap[i] for i in gold_idx),
            "gold_op": "abstain" if abstain else op,
            "gold_answer": None if abstain else ans}


def row(table, code, date, field, value, unit=""):
    return {"table": table, "code": code, "date": date, "field": field, "unit": unit, "value": value}


def main() -> int:
    rng = random.Random(20261215)
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    d = "2026-12-11"
    dates = [r[0] for r in cur.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=? ORDER BY date DESC", (d,))]
    train_d = "2026-11-27"  # ⚠ 11-28 是周六（无数据）
    tdays = [x for x in dates if x <= train_d][:21]
    ind = dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    fin = {}
    for code, roe, nm, npg, dta in cur.execute(
            "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators "
            "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)"):
        fin[code] = (roe, nm, npg, dta)
    cross = {r[0]: r for r in cur.execute(
        "SELECT code,close,pe_ttm,pb FROM stock_daily_qfq WHERE date=? AND close>0 "
        "AND pe_ttm IS NOT NULL", (d,))}
    tcross = {r[0]: r for r in cur.execute(
        "SELECT code,close,pe_ttm,pb FROM stock_daily_qfq WHERE date=? AND close>0 "
        "AND pe_ttm IS NOT NULL", (train_d,))}
    bat = [json.loads(l) for l in (TMP / "_calc_battery.jsonl").read_text(encoding="utf-8").splitlines()]
    bat_codes = {b["code"] for b in bat}
    qev = [json.loads(l) for l in (TMP / "_quote_eval.jsonl").read_text(encoding="utf-8").splitlines()]
    qev_codes = {x["code"] for x in qev}
    train_codes = [c for c in tcross if c not in bat_codes and c not in qev_codes]
    rng.shuffle(train_codes)

    def close_at(code, date):
        r = cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",
                        (code, date)).fetchone()
        return None if not r else r[0]

    def med_pe(cross_d, exclude=None):
        by = {}
        for c, r in cross_d.items():
            i = ind.get(c)
            if i and c != exclude:
                by.setdefault(i, []).append(r[2])
        return {i: sorted(v)[len(v) // 2] for i, v in by.items() if len(v) >= 5}

    med_d = med_pe(cross)
    med_t = med_pe(tcross)

    def other_codes(code, k=6):
        out = []
        for c in train_codes:
            if c != code:
                out.append(c)
            if len(out) >= k:
                break
        return out

    # ---------- 评测 ----------
    ev = []
    for b in bat:
        kind, code = b["kind"], b["code"]
        pos = [dict(x) for x in b["sources"]]
        fields = [x["field"] for x in pos]
        negs = []
        oc = other_codes(code)
        if kind == "ret20":
            for o in oc[:2]:
                for s in pos:
                    v = close_at(o, s["date"])
                    if v:
                        negs.append(row("stock_daily_qfq", o, s["date"], "close", v))
        elif kind == "vol20":
            for o in oc[:1]:
                for s in pos[:4]:
                    v = close_at(o, s["date"])
                    if v:
                        negs.append(row("stock_daily_qfq", o, s["date"], "close", v))

        elif kind == "pe_premium":
            o = oc[0]
            if o in tcross:
                negs.append(row("stock_daily_qfq", o, d, "pe_ttm", tcross[o][2]))
            for i2, m in list(med_d.items()):
                if i2 != ind.get(code):
                    negs.append(row("derived", i2, d, "pe_ttm_median", m))
                    break
        elif kind == "peg":
            o = oc[0]
            if o in tcross and fin.get(o) and fin[o][2] is not None:
                negs.append(row("stock_daily_qfq", o, d, "pe_ttm", tcross[o][2]))
                negs.append(row("fundamental_indicators", o, "", "profit_growth", fin[o][2]))
        else:
            o = oc[0]
            if fin.get(o) and None not in fin[o]:
                for f, idx in (("roe", 0), ("net_margin", 1), ("debt_to_asset", 3)):
                    negs.append(row("fundamental_indicators", o, "", f, fin[o][idx]))
        if kind == "vol20":
            cands = pos + negs[:4]
            newest = max(pos, key=lambda s: s["date"])
            ev.append(mk_full(rng, kind, code, b["question"], cands,
                              [cands.index(newest)], "vol", b["gold"]))
            continue
        ev.append(mk(rng, kind, code, b["question"], pos, negs[:4], {
            "ret20": "ret20", "pe_premium": "pe_premium",
            "peg": "peg", "dupont_turn": "dupont_turn"}[kind], b["gold"]))

    # ---------- 训练 ----------
    tr = []
    need = 25
    for kind in ("ret20", "vol20", "pe_premium", "peg", "dupont_turn"):
        made = 0
        ci = 0
        while made < need and ci < len(train_codes):
            c = train_codes[ci]; ci += 1
            abstain = rng.random() < 0.2
            if kind == "ret20":
                p1, p0 = close_at(c, tdays[0]), close_at(c, tdays[-1])
                if not p1 or not p0:
                    continue
                gold = round((p1 / p0 - 1) * 100, 2)
                q = (f"{c} 在 {tdays[0]} 相对 20 个交易日前（{tdays[-1]}）的涨跌幅（%）是多少？"
                     f"（(今收/20日前收-1)*100，保留2位）")
                pos = [row("stock_daily_qfq", c, tdays[0], "close", p1),
                       row("stock_daily_qfq", c, tdays[-1], "close", p0)]
                negs = []
                for o in other_codes(c, 4):
                    v1, v0 = close_at(o, tdays[0]), close_at(o, tdays[-1])
                    if v1 and v0:
                        negs += [row("stock_daily_qfq", o, tdays[0], "close", v1),
                                 row("stock_daily_qfq", o, tdays[-1], "close", v0)]
                    if len(negs) >= 4:
                        break
                op = "ret20"
            elif kind == "vol20":
                # ⭐ 训练样本改用 5 日（短上下文）：模型只学「选该股票一行 + op=vol」，
                #   代码按 code 取全部 close 行；评测仍是 20 日。
                ds = tdays[:5]
                ps = [close_at(c, x) for x in ds]
                if any(p is None for p in ps):
                    continue
                rets = [ps[i] / ps[i + 1] - 1 for i in range(len(ps) - 1)]
                mu = sum(rets) / len(rets)
                sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1))
                gold = round(sd * math.sqrt(252) * 100, 2)
                q = (f"{c} 过去 5 个交易日（{ds[-1]}~{ds[0]}）的收盘价年化波动率（%）是多少？"
                     f"（日收益样本标准差×sqrt(252)*100，保留2位）")
                posall = [row("stock_daily_qfq", c, x, "close", p) for x, p in zip(ds, ps)]
                negs = []
                for o in other_codes(c, 3):
                    for x in ds[-3:]:
                        v = close_at(o, x)
                        if v:
                            negs.append(row("stock_daily_qfq", o, x, "close", v))
                    if len(negs) >= 4:
                        break
                if abstain:
                    tr.append(mk_full(rng, kind, c, q, negs[:4], [], "abstain", None, True))
                else:
                    tr.append(mk_full(rng, kind, c, q, posall + negs[:4], [0], "vol", gold))
                made += 1
                continue
            elif kind == "pe_premium":
                i = ind.get(c)
                if not i or i not in med_t or c not in tcross:
                    continue
                pe = tcross[c][2]
                gold = round((pe / med_t[i] - 1) * 100, 2)
                q = (f"{c} 的 PE_TTM 相对其所属行业（{i}）PE_TTM 中位数的溢价（%）是多少？"
                     f"（(个股PE/行业中位PE-1)*100，保留2位）")
                pos = [row("stock_daily_qfq", c, train_d, "pe_ttm", pe),
                       row("derived", i, train_d, "pe_ttm_median", med_t[i])]
                negs = []
                for o in other_codes(c, 2):
                    if o in tcross:
                        negs.append(row("stock_daily_qfq", o, train_d, "pe_ttm", tcross[o][2]))
                for i2, m in med_t.items():
                    if i2 != i:
                        negs.append(row("derived", i2, train_d, "pe_ttm_median", m))
                        break
                op = "pe_premium"
            elif kind == "peg":
                f = fin.get(c)
                if not f or f[2] is None or f[2] <= 0 or c not in tcross:
                    continue
                pe = tcross[c][2]
                gold = round(pe / f[2], 2)
                q = f"{c} 的 PEG（PE_TTM ÷ 净利同比增速）是多少？（保留2位）"
                pos = [row("stock_daily_qfq", c, train_d, "pe_ttm", pe),
                       row("fundamental_indicators", c, "", "profit_growth", f[2])]
                negs = []
                for o in other_codes(c, 3):
                    fo = fin.get(o)
                    if o in tcross and fo and fo[2] is not None:
                        negs += [row("stock_daily_qfq", o, train_d, "pe_ttm", tcross[o][2]),
                                 row("fundamental_indicators", o, "", "profit_growth", fo[2])]
                    if len(negs) >= 4:
                        break
                op = "peg"
            else:
                f = fin.get(c)
                if not f or None in f or f[1] == 0:
                    continue
                roe, nm, npg, dta = f
                gold = round((roe / nm) * (1 - dta / 100), 2)
                q = (f"用杜邦分解求 {c} 的总资产周转率（ROE=净利率×周转率×权益乘数，"
                     f"权益乘数=1/(1-资产负债率)），ROE {roe}%、净利率 {nm}%、资产负债率 {dta}%，保留2位。")
                pos = [row("fundamental_indicators", c, "", "roe", roe),
                       row("fundamental_indicators", c, "", "net_margin", nm),
                       row("fundamental_indicators", c, "", "debt_to_asset", dta)]
                negs = []
                for o in other_codes(c, 3):
                    fo = fin.get(o)
                    if fo and None not in fo:
                        negs += [row("fundamental_indicators", o, "", "roe", fo[0]),
                                 row("fundamental_indicators", o, "", "net_margin", fo[1])]
                    if len(negs) >= 4:
                        break
                op = "dupont_turn"
            tr.append(mk(rng, kind, c, q, pos, negs[:4], op, gold, abstain))
            made += 1

    for i, x in enumerate(tr):
        x["id"] = f"qb_{i:03d}_{x['kind']}"
    for i, x in enumerate(ev):
        x["id"] = f"qc_{i:02d}_{x['kind']}"
    (TMP / "_quote_battery_train.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in tr) + "\n", encoding="utf-8")
    (TMP / "_quote_battery_eval.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in ev) + "\n", encoding="utf-8")
    # 自检：金标必须能由算子从金标 span 复算出来
    bad = 0
    for x in ev:
        if x["gold_op"] == "abstain":
            continue
        ok, v = compute(x, x["gold_spans"], x["gold_op"])
        if not ok or abs(float(v) - float(x["gold_answer"])) > 0.011:
            bad += 1
            if bad <= 5:
                print("SELFCHECK_BAD", x["id"], v, x["gold_answer"])
    import collections
    print("train", len(tr), collections.Counter(x["kind"] for x in tr),
          "abstain", sum(1 for x in tr if x["gold_op"] == "abstain"))
    print("eval", len(ev), collections.Counter(x["kind"] for x in ev), "selfcheck_bad", bad)
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
