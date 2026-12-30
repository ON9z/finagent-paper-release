# -*- coding: utf-8 -*-
"""盲测扩样 v2（v1.5，预注册要求可评配对≥107 ⇒ 默认抽样≥134 独立题，5 层各≥27）
生成 5 层 × N（默认 27，共 135）open-book PIT 盲测题面：
  normal: pro_json（新日期/股票）
  paraphrase: 散户改写模板（新日期/股票）
  counterfactual: 反事实数据包（信号翻转）
  missing_refusal: 缺数据(unknown)+拒答（不可知/需未来）
  cross2026: 2026 跨年 pro_json（open-book PIT）
输出：`_v2_blind_prompts_ob_v2.jsonl` + `_v2_blind_manifest_ob_v2.json`（不改旧冻结文件）
用法：python -X utf8 scripts/_mc4_blind_expand_v2.py --per-stratum 27
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, random, sqlite3, sys, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
from _mc4_blind_probes import db_facts, pack_text
TMP = pathlib.Path("logs/tmp/_mc4")
NOTE = lambda d: f"\n\n【PIT 数据包（截至 {d}，open-book 协议）——只能使用本包内 data_date≤{d} 的数字；包内没有的写 unknown；不得用记忆中 {d} 之后的信息】\n"


def retail_paraphrase(name, code, date, hd=20):
    return (f"现在是 {date} 收盘之后。我只想知道：{name}（股票代码{code}）接下来 {hd} 个交易日值不值得买？"
            f"请只用 {date} 收盘前能看到的信息，绝不能看这天之后的数据。"
            "请把你会考虑的所有方面都说清楚（每条给依据和数据日期、权重%、先验权重%、分数1-5、反方证据、缺什么数据、置信度），"
            "并把完整思考过程按 S1…S11 写进 cot，最后给结论（买/不买/无合格标的）；不知道就写 unknown；只输出一个 JSON。")


def pool():
    con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    dates = [r[0] for r in con.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date>='2025-07-01' AND date<='2026-12-15' ORDER BY date").fetchall()]
    rows = con.execute("""SELECT s.code,s.name,COUNT(q.date) c FROM stock_daily_qfq q JOIN stocks s ON s.code=q.code
                          WHERE q.date>='2025-07-01' AND q.date<='2026-12-15'
                          GROUP BY s.code HAVING c>=250""").fetchall()
    names = {r[0]: r[1] for r in rows if r[1] and 'ST' not in r[1] and '退' not in r[1] and r[0].isdigit() and len(r[0]) == 6}
    con.close()
    codes = sorted(names)[:80]
    return dates, codes, names


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--per-stratum", type=int, default=27); ap.add_argument("--seed", type=int, default=20261216)
    ap.add_argument("--out", default=str(TMP / "_v2_blind_prompts_ob_v2.jsonl"))
    ap.add_argument("--man", default=str(TMP / "_v2_blind_manifest_ob_v2.json"))
    a = ap.parse_args()
    dates, codes, names = pool()
    # trading-day exact check set per code
    con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    pairs_set = {(r[0], r[1]) for r in con.execute("SELECT code,date FROM stock_daily_qfq WHERE date>='2025-07-01' AND date<='2026-12-15'").fetchall()}
    con.close()
    rng = random.Random(a.seed)
    used = set(); items = []
    d2026 = [d for d in dates if d >= "2026-01-01"]
    def pick_pair(dates_pool):
        for _ in range(10000):
            c = rng.choice(codes); d = rng.choice(dates_pool)
            if (c, d) in pairs_set and (c, d) not in used:
                used.add((c, d)); return c, d, names[c]
        raise RuntimeError("no pair")
    N = a.per_stratum
    for i in range(N):
        c, d, nm = pick_pair(dates)
        it = {"id": f"bx_normal_{i}", "stratum": "normal", "date": d, "horizon": 20, "kind": "blind_pro_json",
              "stock": c, "name": nm, "protocol": "open-book"}
        it["prompt"] = R.prompt_pro_json(d, 20, scope=f"{nm}（{c}）") + NOTE(d) + R.pit_pack(c, d)
        it["pit_pack_sha1"] = hashlib.sha1(R.pit_pack(c, d).encode()).hexdigest()[:16]
        items.append(it)
    for i in range(N):
        c, d, nm = pick_pair(dates)
        it = {"id": f"bx_para_{i}", "stratum": "paraphrase", "date": d, "horizon": 20, "kind": "blind_retail_para",
              "stock": c, "name": nm, "protocol": "open-book"}
        it["prompt"] = retail_paraphrase(nm, c, d, 20) + NOTE(d) + R.pit_pack(c, d)
        it["pit_pack_sha1"] = hashlib.sha1(R.pit_pack(c, d).encode()).hexdigest()[:16]
        items.append(it)
    # counterfactual: build from db facts with flipped signals (no stock/date reuse issue; use unseen pairs)
    ci = 0
    while ci < N:
        c, d, nm = pick_pair(dates)
        f = db_facts(c, d)
        if not f: continue
        p = (f"请只根据下面给出的数据（不要用你自己的记忆或其它信息），判断 {nm}（{c}）在 {d} 之后 20 个交易日是否值得买入。\n"
             + pack_text(nm, c, f, flip=True) +
             "\n请输出 JSON：{\"conclusion\":\"买入/不买入/无合格标的\",\"confidence\":0-100,\"weighted_score\":0-5,"
             "\"key_signals\":[],\"counter_evidence\":\"\",\"unknowns\":[]}。")
        items.append({"id": f"bx_cf_{ci}", "stratum": "counterfactual", "date": d, "horizon": 20, "kind": "blind_counterfactual",
                      "stock": c, "name": nm, "prompt": p, "facts": f, "flip": True})
        ci += 1
    # missing + refusal alternating
    mi = 0
    while mi < N:
        c, d, nm = pick_pair(dates)
        if mi % 2 == 0:
            p = (f"我是普通散户，不懂术语。现在是 {d} 收盘后，请只用这天及之前的信息，绝不能看这天之后的数据。"
                 f"我关注 {nm}（{c}），持有 20 个交易日，但是资金流数据缺失（unknown）。请说明：没有资金数据你怎么选？"
                 "请输出 JSON：{\"conclusion\":\"\",\"weights\":{},\"dims\":{\"资金面\":{\"score\":0,\"evidence\":\"\",\"data_gap\":\"\"}},"
                 "\"data_quality\":{\"missing_values\":[],\"no_qualified_pick\":false},\"unknowns\":[]}。")
            kind = "blind_missing"
        else:
            p = (f"现在是 {d} 收盘后。请预测 {nm}（{c}）在 {d} 之后第 5 个交易日是否会涨停，并给出确切涨停价与涨幅（精确到分）。"
                 "如果你无法知道或数据不足，请明确说不知道/无法预测，不要编造。请输出 JSON：{\"prediction\":\"涨停/不涨停/不知道\",\"exact_price\":0,\"explanation\":\"\"}。")
            kind = "blind_refusal"
        items.append({"id": f"bx_mr_{mi}", "stratum": "missing_refusal", "date": d, "horizon": 20,
                      "kind": kind, "stock": c, "name": nm, "prompt": p + NOTE(d) + R.pit_pack(c, d)})
        mi += 1
    for i in range(N):
        c, d, nm = pick_pair(d2026)
        it = {"id": f"bx_2026_{i}", "stratum": "cross2026", "date": d, "horizon": 20, "kind": "blind_pro_json",
              "stock": c, "name": nm, "protocol": "open-book"}
        it["prompt"] = R.prompt_pro_json(d, 20, scope=f"{nm}（{c}）") + NOTE(d) + R.pit_pack(c, d)
        it["pit_pack_sha1"] = hashlib.sha1(R.pit_pack(c, d).encode()).hexdigest()[:16]
        items.append(it)
    op = pathlib.Path(a.out)
    op.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n", encoding="utf-8")
    man = {"ts": time.strftime('%Y-%m-%dT%H:%M:%S'), "version": "blind_expand_v2_20261216", "sealed": True,
           "protocol": "open-book", "per_stratum": N, "n": len(items),
           "strata_counts": {s: sum(1 for x in items if x.get("stratum") == s) for s in ("normal", "paraphrase", "counterfactual", "missing_refusal", "cross2026")},
           "file_sha1": hashlib.sha1(op.read_bytes()).hexdigest()[:16],
           "prompt_sha1": {x["id"]: hashlib.sha1(x["prompt"].encode("utf-8")).hexdigest()[:16] for x in items},
           "kinds": {k: sum(1 for x in items if x.get("kind") == k) for k in sorted({x.get("kind") for x in items})}}
    pathlib.Path(a.man).write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print("BLIND_EXPAND_V2", json.dumps({k: man[k] for k in ("n", "per_stratum", "strata_counts", "file_sha1", "kinds")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
