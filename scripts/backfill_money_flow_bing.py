# -*- coding: utf-8 -*-
"""丙类(529 行/19 代码)回补：把【整数签名行】换成新浪 lscjfb 的真值。

背景(2026-10-07 一手实测)：
  · 窗内 money_flow_daily 出处 = 新浪 lscjfb（10 只全 D 股票 1040/1040 行逐列精确复现）
  · A 档 18,147 行里，甲/乙/全0 三桶「新浪复算会改 = 0 行」（甲 125/125 行新浪今日仍返 r0_net='0.0000'）
  · 只有丙桶(三整数 ∧ 中/小=0 ∧ 非全0)复算会改 —— 本脚本只动它
⛔ 硬规矩（沿用 scripts/backfill_money_flow_a97.py）：新值口径必须变成 DECIMAL 才写，
   否则跳过；绝不用更差的值覆盖。⛔ 不打印凭据（本脚本无凭据）。
用法: python -X utf8 scripts/backfill_money_flow_bing.py [--apply]
"""
from __future__ import annotations
import argparse, json, sqlite3, sys, time, urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.data.money_flow import money_flow_caliber, MONEY_FLOW_CALIBER_DECIMAL

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
URL = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
       "MoneyFlow.ssl_qsfx_lscjfb?page=1&num=140&sort=opendate&asc=0&daima={daima}")
BACKUP = ROOT / "logs" / "tmp" / "_345" / "bing_backup.json"
TOL = 0.011


def fetch(code: str) -> dict:
    # 北交所（4xxxxx=43 · 8xxxxx=83/87/88 · 92xxxx）—— 判据与 src/agent/attribution.py 同。
    # ⚠ 2026-10-14 实测：新浪**支持** `bj`（bj833874 → 真数据；sz833874 → `[]` 空）
    #   ⇒ 旧写法把北交所码发成 `sz…` 会**静默取到空**。
    if code[0] in ("4", "8") or code[:2] == "92":
        daima = "bj" + code
    else:
        daima = ("sh" if code[0] in "56" else "sz") + code
    req = urllib.request.Request(URL.format(daima=daima),
                                 headers={"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.loads(r.read().decode("gbk", errors="replace"))
    out = {}
    for row in (data if isinstance(data, list) else []):
        try:
            out[str(row.get("opendate", ""))[:10]] = tuple(
                float(row.get(k, 0) or 0) for k in ("r0_net", "r1_net", "r2_net", "r3_net"))
        except (ValueError, TypeError):
            continue
    if not out:
        raise RuntimeError("空响应 ⇒ 视为封禁信号")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真写库(默认 dry-run)")
    args = ap.parse_args()

    ro = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = ro.execute(
        "SELECT symbol,date,main_net,super_large,large,medium,small FROM money_flow_daily "
        "WHERE date>='2026-05-01'").fetchall()
    amt = {(r[0], r[1]): r[2] for r in ro.execute(
        "SELECT code,date,amount FROM stock_daily WHERE amount>0")}
    ro.close()

    bing = [r for r in rows
            if money_flow_caliber(r[2], r[3], r[4], r[5], r[6]) != MONEY_FLOW_CALIBER_DECIMAL
            and r[5] == 0.0 and r[6] == 0.0
            and float(r[2]).is_integer() and float(r[3]).is_integer() and float(r[4]).is_integer()
            and not (r[2] == 0.0 and r[3] == 0.0 and r[4] == 0.0)]
    codes = sorted({r[0] for r in bing})
    byc = defaultdict(list)
    for r in bing:
        byc[r[0]].append(r)
    print("丙行 = %d  代码 = %d | 备份目标 = %s" % (len(bing), len(codes), BACKUP))

    plan, skip = [], defaultdict(int)
    for i, code in enumerate(codes, 1):
        try:
            sd = fetch(code)
        except Exception as e:
            print("  ⛔ %s %s ⇒ 停止(封禁/空响应)" % (code, str(e)[:70]))
            return 3
        for r in byc[code]:
            _, d, m, sl, l, md, sm = r
            v, a = sd.get(d), amt.get((code, d))
            if v is None:
                skip["无sina日期"] += 1; continue
            if not a or a <= 0:
                skip["无amount"] += 1; continue
            nm = round((v[0] + v[1]) / a * 100, 2)
            ns = round(v[0] / a * 100, 2)
            nl = round(v[1] / a * 100, 2)
            nmd = round(v[2] / a * 100, 2)
            nsm = round(v[3] / a * 100, 2)
            if all(abs(x - y) <= TOL for x, y in ((nm, m), (ns, sl), (nl, l), (nmd, md), (nsm, sm))):
                skip["值相同"] += 1; continue
            if money_flow_caliber(nm, ns, nl, nmd, nsm) != MONEY_FLOW_CALIBER_DECIMAL:
                skip["新值仍非DECIMAL"] += 1; continue
            plan.append((code, d, (m, sl, l, md, sm), (nm, ns, nl, nmd, nsm)))
        time.sleep(1.2)
        if i % 5 == 0:
            print("  已取 %d/%d" % (i, len(codes)))

    print("\n计划写回 %d 行 | 跳过 %s" % (len(plan), dict(skip)))
    for c, d, old, new in plan[:12]:
        print("   %s %s  旧 %s → 新 %s" % (c, d, tuple(round(x, 2) for x in old), new))
    if not args.apply:
        print("\n[dry-run] 未写库。加 --apply 执行。")
        return 0
    if not plan:
        print("无行可写。"); return 0

    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    BACKUP.write_text(json.dumps(
        {"created": datetime.now().isoformat(timespec="seconds"), "db": DB,
         "rows": [{"symbol": c, "date": d, "old": list(o)} for c, d, o, _ in plan]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("已备份 %d 行 → %s" % (len(plan), BACKUP))

    con = sqlite3.connect(DB)
    n = 0
    for c, d, _o, new in plan:
        con.execute("UPDATE money_flow_daily SET main_net=?,super_large=?,large=?,medium=?,small=? "
                    "WHERE symbol=? AND date=?", (*new, c, d))
        n += 1
    con.commit()
    con.close()
    print("✅ 已写回 %d 行" % n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
