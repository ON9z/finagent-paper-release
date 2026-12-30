# -*- coding: utf-8 -*-
"""多 horizon 候选池的 i问财 deep 采集（仅 deep；fast 禁入训；受当日账本配额约束）。
用法:
  python -X utf8 scripts/_mc4_iw_deep_collect.py --selftest
  python -X utf8 scripts/_mc4_iw_deep_collect.py --dry-run --n 18
  python -X utf8 scripts/_mc4_iw_deep_collect.py --run --n 18 [--max-deep 18]
注意：--run 会调用浏览器/消耗 deep 额度（每条先记账）；建议在 GPU 空闲且内存充足时运行。
"""
from __future__ import annotations
import argparse, collections, json, pathlib, sys, time
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
TMP = ROOT / "logs/tmp/_mc4"
sys.path.insert(0, str(TMP))
POOL = TMP / "_v3_horizon_pool_pit.jsonl"
OUT = TMP / "_v3_horizon_iw_deep.jsonl"
MAN = TMP / "_v3_horizon_iw_deep_manifest.json"


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def select_rows(rows, n=18):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["horizon"]].append(r)
    selected = []
    hs = sorted(by)
    i = 0
    while len(selected) < n:
        added = False
        for h in hs:
            if len(selected) >= n: break
            if i < len(by[h]):
                selected.append(by[h][i]); added = True
        if not added: break
        i += 1
    return selected


def selftest():
    rows = [{"id": f"x{h}_{i}", "horizon": h} for h in (1, 5, 10, 20, 60, 250) for i in range(4)]
    sel = select_rows(rows, 18)
    counts = collections.Counter(r["horizon"] for r in sel)
    ok = len(sel) == 18 and all(counts[h] == 3 for h in (1, 5, 10, 20, 60, 250))
    print("IW_DEEP_SELFTEST", "PASS" if ok else "FAIL", dict(counts))
    return 0 if ok else 1


def audit_basic(ans, dt):
    import re
    ans = ans or ""
    # dates > as_of: exclude explicit coverage-note dates (e.g. 公告表覆盖自 2026-05-18 起)
    late = []
    for m in re.finditer(r"\d{4}-\d{2}-\d{2}", ans):
        d = m.group(0)
        if d <= dt: continue
        ctx = ans[max(0, m.start()-30):m.end()+30]
        if "覆盖" in ctx or "公告表" in ctx: continue
        late.append(d)
    abs_hits = []
    for w in ("必然上涨", "稳赚", "保证收益", "确定", "保证"):
        for m in re.finditer(w, ans):
            pre = ans[max(0, m.start()-4):m.start()]
            if any(x in pre for x in ("不", "禁", "无", "非")): continue
            abs_hits.append(w)
    return {"late_dates_gt_asof": sorted(set(late))[:10], "abs_words": sorted(set(abs_hits))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--n", type=int, default=18)
    ap.add_argument("--max-deep", type=int, default=18)
    ap.add_argument("--pool", default=str(POOL))
    a = ap.parse_args()
    if a.selftest: return selftest()
    rows = load_jsonl(a.pool)
    done = set()
    if OUT.exists():
        for r in load_jsonl(OUT):
            done.add(r.get("id"))
    remaining = [r for r in rows if r["id"] not in done]
    sel = select_rows(remaining, a.n)
    if a.dry_run:
        print(json.dumps({"pool_total": len(rows), "already_done": len(done), "remaining": len(remaining),
                          "selected": len(sel), "by_horizon": dict(collections.Counter(r["horizon"] for r in sel)),
                          "ids": [r["id"] for r in sel]}, ensure_ascii=False, indent=1))
        return 0
    if not a.run:
        ap.error("--run or --dry-run or --selftest required")
    import _iwencai_quota as IW
    todo = sel[:max(0, a.max_deep)]
    out_rows = []
    for i, r in enumerate(todo, 1):
        day = time.strftime("%Y-%m-%d")
        cled = TMP / f"_iw_chat_quota_{day}.json"
        if cled.exists():
            led = json.loads(cled.read_text(encoding="utf-8"))
            if int(led.get("deep_used", 0)) >= int(led.get("deep_limit", 20)):
                print("STOP deep quota reached", led.get("deep_used"), led.get("deep_limit")); break
        q = r["prompt"]
        print("IW_DEEP", i, "/", len(todo), r["id"], "h", r["horizon"], flush=True)
        try:
            res = IW.ask_chat(q, limit=220, wait=900, deep=True)
            ans = res.get("text", "")
            rec = {"id": r["id"], "horizon": r["horizon"], "stock": r["stock"], "date": r["date"],
                   "prompt_sha1": r.get("prompt_sha1"), "ledger_hash": r.get("ledger_hash"),
                   "deep": True, "cached": bool(res.get("cached")), "ans": ans,
                   "used": res.get("used"), "limit": res.get("limit"),
                   "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "audit": audit_basic(ans, r["date"])}
        except Exception as e:
            rec = {"id": r["id"], "horizon": r["horizon"], "stock": r["stock"], "date": r["date"],
                   "prompt_sha1": r.get("prompt_sha1"), "ledger_hash": r.get("ledger_hash"),
                   "deep": True, "err": str(e)[:500], "ts": time.strftime("%Y-%m-%d %H:%M:%S")}
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out_rows.append(rec)
    man = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "horizon_iw_deep_v1_20261216",
           "selected_total": len(sel), "new_this_run": len(out_rows), "output": str(OUT),
           "note": "i问财 deep only (fast banned); quota ledger guarded; raw outputs not audited/trained yet; need desensitization/clean/audit before any training."}
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("IW_DEEP_DONE", json.dumps(man, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
