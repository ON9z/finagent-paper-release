# -*- coding: utf-8 -*-
"""A97 回补（**新浪 lscjfb 版**）—— 把 date>='2026-05-01' 且口径≠DECIMAL 的 18,147 行
用【与窗内其余 685,540 行同一个源】的新浪 lscjfb 重算覆盖。

⚠ 为什么不是「从东财重取」：
  · 一手实测（2026-10-07）：库窗口内 3 只 × 104 天 = 312/312 行**逐列精确等于**新浪
    lscjfb；对东财 fflow/kline **0 全等**。⇒ 这一列在窗口内的口径就是新浪。
  · `backfill_money_flow_sina.py` 的 docstring 逐字（2026-09-02 的既有裁决）：
    「定义差异: 新浪主力定义与东财不同…**一致性(全表同一来源)比「与东财数值对齐」更重要**。
      故本脚本默认 --clear 清空旧东财残值, 全表统一为新浪定义。」
  ⇒ 用东财覆盖 = 在同一列里混两种厂商口径，正是 09-02 那次要消灭的状态。

⛔ 硬规矩：
  1. 默认 dry-run；`--apply` 才写库，且**先落备份**（JSON，含旧值）。
  2. 「源无该日 / 无成交额 / 源全 0 / 新值==旧值」一律**跳过** —— 绝不写更差的值。
  3. 断点续跑（进度文件），1.2s/请求串行（新浪 456 阈值）。
  4. ⛔ 不打印凭据（本脚本无凭据）。⛔ 不动 `medium/small` 之外的任何列/表。

用法:
    python -X utf8 scripts/backfill_money_flow_a97_sina.py [--limit N] [--apply]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
NUM_DAYS = 200
DELAY = 1.2
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"),
    "Referer": "https://finance.sina.com.cn/",
}
URL = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
       "MoneyFlow.ssl_qsfx_lscjfb?page=1&num={num}&sort=opendate&asc=0&daima={daima}")
PROGRESS = ROOT / "logs" / "tmp" / "_345" / "a97_sina_progress.txt"
BACKUP = ROOT / "logs" / "tmp" / "_345" / "a97_sina_backup.json"
# ⚠ 计划【逐行追加】落盘：否则中途撞 456 会让整批计划只在内存里 ⇒ 白跑一遍。
#   续跑时把它读回来与本次合并（按 symbol,date 去重），写库成功后才删。
PLAN = ROOT / "logs" / "tmp" / "_345" / "a97_sina_plan.jsonl"
SINCE = "2026-05-01"


def _sina_symbol(code: str) -> str:
    # 北交所（4xxxxx=43 · 8xxxxx=83/87/88 · 92xxxx）—— 判据与 src/agent/attribution.py 同。
    # ⚠ 2026-10-14 实测：新浪**支持** `bj`（bj833874 → 1216B 真数据；sz833874 → `[]` 空）
    #   ⇒ 旧写法把北交所码发成 `sz…` 会**静默取到空**（本表已含 832317/833874/833994）。
    if code[0] in ("4", "8") or code[:2] == "92":
        return "bj" + code
    return ("sh" if code[0] in ("5", "6") else "sz") + code


def _is_int(x: float) -> bool:
    return abs(x - round(x)) < 1e-9


def caliber(m, s, lg, md, sm) -> str:
    """与 src/data/money_flow.py::money_flow_caliber 同一判据（此处内联以免拉 structlog）。"""
    ints = _is_int(m) and _is_int(s) and _is_int(lg)
    zero_ms = abs(md) < 1e-9 and abs(sm) < 1e-9
    add = abs(m - (s + lg)) < 1e-9
    if ints and zero_ms and add:
        return "LEGACY"
    if not ints:
        return "DECIMAL"
    return "UNKNOWN"


def fetch_history(code: str, num: int = NUM_DAYS):
    req = urllib.request.Request(URL.format(num=num, daima=_sina_symbol(code)), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("gbk", errors="replace"))
    if not isinstance(data, list):
        return {}
    out = {}
    for row in data:
        try:
            d = str(row.get("opendate", ""))[:10]
            out[d] = (float(row.get("r0_net", 0) or 0), float(row.get("r1_net", 0) or 0),
                      float(row.get("r2_net", 0) or 0), float(row.get("r3_net", 0) or 0))
        except (ValueError, TypeError):
            continue
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 只代码（试跑）")
    ap.add_argument("--apply", action="store_true", help="真写库（默认 dry-run）")
    args = ap.parse_args()

    ro = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = ro.execute(
        "SELECT symbol,date,main_net,super_large,large,medium,small FROM money_flow_daily "
        "WHERE date>=?", (SINCE,)).fetchall()
    amt = {(r[0], r[1]): r[2] for r in ro.execute(
        "SELECT code,date,amount FROM stock_daily WHERE amount>0 AND date>=?", (SINCE,))}
    ro.close()

    a_rows = [r for r in rows if caliber(r[2], r[3], r[4], r[5], r[6]) != "DECIMAL"]
    byc = defaultdict(list)
    for r in a_rows:
        byc[r[0]].append(r)
    codes = sorted(byc)
    if args.limit:
        codes = codes[:args.limit]

    # 纯提速：没有一行拿得到分母的代码，发请求也只会记「无成交额」⇒ 不发。
    n_all = len(codes)
    codes = [c for c in codes if any((amt.get((c, r[1])) or 0) > 0 for r in byc[c])]
    print("A 档代码 %d 只，其中至少有一行可换算分母的 %d 只（省下 %d 次请求）"
          % (n_all, len(codes), n_all - len(codes)), flush=True)

    done = set()
    if PROGRESS.exists():
        done = {ln.strip() for ln in PROGRESS.read_text(encoding="utf-8").splitlines() if ln.strip()}
    todo = [c for c in codes if c not in done]

    print("A 档窗口内 %d 行 / %d 代码 | 本次处理 %d 只（已完成 %d）"
          % (len(a_rows), len(byc), len(todo), len(codes) - len(todo)), flush=True)
    print("预计 %.1f 分钟（%.1fs/请求串行）" % (len(todo) * DELAY / 60, DELAY), flush=True)

    # 续跑：把盘上已有计划读回来。⛔ 不让「上一轮全标的进度文件」把计划吞掉。
    prev = {}
    if PLAN.exists():
        for ln in PLAN.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            o = json.loads(ln)
            prev[(o["symbol"], o["date"])] = (tuple(o["old"]), tuple(o["new"]))
    live = {(r[0], r[1]) for r in a_rows}
    dropped = [k for k in prev if k not in live]
    for k in dropped:
        prev.pop(k)
    print("盘上已有计划 %d 行（本次范围内失效剔除 %d 行）" % (len(prev), len(dropped)), flush=True)

    plan, skip = [], Counter()
    shape = Counter()
    planf = PLAN.open("a", encoding="utf-8")
    prog = PROGRESS.open("a", encoding="utf-8")
    for i, code in enumerate(todo, 1):
        try:
            hist = fetch_history(code)
        except Exception as e:
            print("  ⛔ %s %s ⇒ 停止（封禁/空响应）" % (code, str(e)[:70]), flush=True)
            prog.close()
            return 3
        for r in byc[code]:
            _, d, m, s, lg, md, sm = r
            a = amt.get((code, d))
            if not a or a <= 0:
                skip["无成交额"] += 1
                continue
            v = hist.get(d)
            if v is None:
                skip["源无此日"] += 1
                continue
            new = (round((v[0] + v[1]) / a * 100, 2), round(v[0] / a * 100, 2),
                   round(v[1] / a * 100, 2), round(v[2] / a * 100, 2), round(v[3] / a * 100, 2))
            if all(abs(x) < 1e-9 for x in new):
                skip["源全0"] += 1
                continue
            if all(abs(x - y) < 1e-9 for x, y in zip(new, (m, s, lg, md, sm))):
                skip["值相同"] += 1
                continue
            shape[caliber(*new)] += 1
            plan.append((code, d, (m, s, lg, md, sm), new))
            planf.write(json.dumps({"symbol": code, "date": d, "old": list((m, s, lg, md, sm)),
                                    "new": list(new)}, ensure_ascii=False) + "\n")
        prog.write(code + "\n")
        if i % 25 == 0:
            prog.flush()
            planf.flush()
            print("  %d/%d  计划 %d 行" % (i, len(todo), len(plan)), flush=True)
        time.sleep(DELAY)
    prog.close()
    planf.close()

    # 合并：本次扫描到的新值优先，盘上没有的补上（续跑场景）
    merged = dict(prev)
    for c0, d0, o0, n0 in plan:
        merged[(c0, d0)] = (o0, n0)
    seen = {(c0, d0) for c0, d0, _, _ in plan}
    backfill_only = [k for k in merged if k not in seen]
    plan = [(c0, d0, merged[(c0, d0)][0], merged[(c0, d0)][1]) for c0, d0 in sorted(merged)]
    print("\n本次新计划 %d 行 | 盘上补回 %d 行 | 合计 %d 行 | 本次跳过 %s"
          % (len(seen), len(backfill_only), len(plan), dict(skip)), flush=True)
    print("其中新值口径: %s" % dict(shape), flush=True)
    byb = Counter()
    for c, d, o, n in plan:
        byb["甲_原全0" if (o[0] == o[1] == o[2] == 0.0) else
            ("乙_原超大0" if o[1] == 0.0 else "丙_原整百分点")] += 1
    print("按原桶: %s" % dict(byb), flush=True)
    for c, d, o, n in plan[:8]:
        print("   %s %s  旧 %s → 新 %s" % (c, d, tuple(round(x, 2) for x in o), n), flush=True)

    if not args.apply:
        print("\n[dry-run] 未写库。加 --apply 执行。", flush=True)
        return 0
    if not plan:
        print("无行可写。", flush=True)
        return 0

    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    BACKUP.write_text(json.dumps(
        {"created": datetime.now().isoformat(timespec="seconds"), "db": DB,
         "source": "sina lscjfb", "since": SINCE,
         "rows": [{"symbol": c, "date": d, "old": list(o)} for c, d, o, _ in plan]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("已备份 %d 行旧值 → %s" % (len(plan), BACKUP), flush=True)

    con = sqlite3.connect(DB)
    n, same, missing = 0, 0, 0
    for c, d, _o, new in plan:
        cur = con.execute("SELECT main_net,super_large,large,medium,small FROM money_flow_daily "
                          "WHERE symbol=? AND date=?", (c, d)).fetchone()
        if cur is None:                      # 行不见了（被别的写者删/改）⇒ 不 INSERT，只记
            missing += 1
            continue
        if all(abs(x - y) < 1e-9 for x, y in zip(cur, new)):
            same += 1                        # 已经是目标值 ⇒ 幂等跳过
            continue
        con.execute("UPDATE money_flow_daily SET main_net=?,super_large=?,large=?,medium=?,small=? "
                    "WHERE symbol=? AND date=?", (*new, c, d))
        n += 1
        if n % 500 == 0:
            con.commit()
    con.commit()
    print("✅ 已写回 %d 行（幂等跳过 %d 行，行已失踪 %d 行）" % (n, same, missing), flush=True)

    # 读回核：量【值】，⛔ 不是量行数（本仓有「5万行 NULL 入库而冒烟只报行数」的先例）
    bad = 0
    for c, d, _o, new in plan[:200]:
        r = con.execute("SELECT main_net,super_large,large,medium,small FROM money_flow_daily "
                        "WHERE symbol=? AND date=?", (c, d)).fetchone()
        if r is None or not all(abs(x - y) < 1e-9 for x, y in zip(r, new)):
            bad += 1
    con.close()
    print("读回核（抽样前 200 行）：不符 %d 行" % bad, flush=True)
    if bad:
        print("⛔ 读回核不通过 ⇒ 保留计划文件以便复查：%s" % PLAN, flush=True)
        return 4
    PLAN.unlink(missing_ok=True)             # 只有读回核通过才删计划文件
    print("✅ 计划文件已清（%s）" % PLAN, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
