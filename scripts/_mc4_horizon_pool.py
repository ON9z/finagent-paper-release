# -*- coding: utf-8 -*-
"""多 horizon PIT-ledger 候选题池（零 API/GPU，不训练）：
按 (stock,date,horizon) 逐项检查 as-of 数据 + 未来 H 个交易日标签是否可得；输出 prompt/ledger_hash/未来标签可用性。
仅作扩样候选，不是合格语料；不含老师输出/训练目标。
用法: python -X utf8 scripts/_mc4_horizon_pool.py --build
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, random, sqlite3, sys, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
import _mc4_audit_prompts as AP

TMP = pathlib.Path("logs/tmp/_mc4")
OUT_P = TMP / "_v3_horizon_pool_pit.jsonl"
OUT_M = TMP / "_v3_horizon_pool_pit_manifest.json"
HORIZONS = [1, 5, 10, 20, 60, 250]
PER_H = 6


def existing_ids():
    stocks, dates = set(), set()
    for p in [TMP / "v3_d1_cot_raw_train/raw.jsonl", TMP / "v3_d1_cot_raw_dev/raw.jsonl"]:
        if not p.exists(): continue
        for l in p.read_text(encoding="utf-8").splitlines():
            if not l.strip(): continue
            r = json.loads(l)
            if r.get("date"): dates.add(str(r["date"]))
            q = str(r.get("question_id") or r.get("record") or "")
            parts = q.split("_")
            if len(parts) >= 2 and parts[1].isdigit(): stocks.add(parts[1])
    return stocks, dates


def build(seed=2026121603):
    ex_stocks, ex_dates = existing_ids()
    con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    rows = con.execute("""SELECT s.code,s.name,COUNT(q.date) c FROM stock_daily q JOIN stocks s ON s.code=q.code
                          WHERE q.date>='2022-01-01' AND q.date<='2024-06-30'
                            AND s.market IN ('SH','SZ') AND s.total_shares IS NOT NULL AND s.total_shares > 0
                            AND s.name NOT LIKE '%ETF%' AND s.name NOT LIKE '%基金%' AND s.name NOT LIKE '%LOF%'
                          GROUP BY s.code HAVING c>=250""").fetchall()
    names = {r[0]: r[1] for r in rows if r[1] and 'ST' not in r[1] and '退' not in r[1] and r[0].isdigit() and len(r[0]) == 6 and r[0] not in ex_stocks}
    dates = [r[0] for r in con.execute("SELECT DISTINCT date FROM stock_daily WHERE date>='2023-03-01' AND date<='2023-06-30' ORDER BY date").fetchall() if r[0] not in ex_dates]
    codes = sorted(names)
    if len(codes) < 20 or len(dates) < 20:
        raise RuntimeError(f"pool too small codes={len(codes)} dates={len(dates)}")
    # precompute future closes quickly per code/date query (small count)
    rng = random.Random(seed)
    used = set()
    items = []
    for h in HORIZONS:
        got = 0; tries = 0
        while got < PER_H and tries < 20000:
            tries += 1
            c = rng.choice(codes); d = rng.choice(dates)
            if (c, d) in used: continue
            # need current row and h future rows
            cur = con.execute("SELECT close FROM stock_daily WHERE code=? AND date=?", (c, d)).fetchone()
            if not cur: continue
            fut = con.execute("SELECT date,close FROM stock_daily WHERE code=? AND date>? ORDER BY date LIMIT ?", (c, d, h)).fetchall()
            if len(fut) < h: continue
            fd, fc = fut[-1]
            # as-of ledger must exist with at least 1 EID
            led = AP.pit_ledger(c, d)
            if not led.get("ledger"): continue
            used.add((c, d, h)); used.add((c, d))
            nm = names[c]
            core = (f"现在是 {d} 收盘后。请以买方投研流程，只根据 PIT 证据台账分析 {nm}（{c}）在之后 {h} 个交易日是否值得关注/买入；"
                    "每个数字写 数值+单位[EID@日期]；无证据写 unknown；输出 S1–S11 可审计摘要（不是收益预测，不构成投资建议）。")
            prompt = core + f"\n\n【PIT 证据台账（截至 {d}，open-book；只能引用以下 EID 中 available_at≤{d} 的事实；无 EID/unknown 写 unknown）】\n" + led["pack"]
            it = {"id": f"hpit_{h}_{got}", "horizon": h, "stock": c, "name": nm, "date": d,
                  "pit_version": "raw_v1_ledger", "ledger_hash": led["hash"], "pit_hash": led["hash"],
                  "prompt_sha1": hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16],
                  "prompt": prompt,
                  "future_label_available": True, "future_trade_date": fd,
                  "future_close_raw": fc, "future_return_raw_pct": round((fc / cur[0] - 1) * 100, 4) if cur[0] else None,
                  "future_label_note": "future_* stored for eval/label availability only; NOT shown in prompt; raw close no adjustment",
                  "split_group": f"{c}_{d}"}
            items.append(it); got += 1
    con.close()
    return items


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", action="store_true"); a = ap.parse_args()
    if not a.build: ap.error("--build required")
    t0 = time.time()
    items = build()
    OUT_P.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n", encoding="utf-8")
    man = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "horizon_pool_pit_20261216",
           "status": "CANDIDATE_POOL_NOT_TRAINING_DATA_NO_TEACHER_OUTPUTS",
           "n": len(items), "horizons": HORIZONS, "per_horizon": {str(h): sum(1 for x in items if x["horizon"] == h) for h in HORIZONS},
           "prompts_sha256": hashlib.sha256(OUT_P.read_bytes()).hexdigest(),
           "note": "local DB only; each row has PIT ledger + future H-day raw close availability; not a corpus; needs teacher/audit/split before training/eval; excluded existing v3 stocks/dates; no API/GPU used.",
           "elapsed_s": round(time.time() - t0, 1)}
    OUT_M.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("HORIZON_POOL", json.dumps(man, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
