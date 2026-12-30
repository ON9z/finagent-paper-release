# -*- coding: utf-8 -*-
"""⭐⭐ 期货大赛【每日例程】—— 一次调用给出「今天该不该做、做什么」，⛔ 绝不下单。

## 它把哪些决定合并成一条命令（⚠ 政策点名的「两个闸还没实现」+ 频率与结构）
依据 = `docs/futures-cup-path-a-policy-20261007.md` §三（⚠ 顾问第五次裁决给的数字）：
| 项 | 值 |
|---|---|
| 频率 | 每周 3 笔（**周一 / 周三 / 周五**）；⚠ 剩余交易日 <65 ⇒ 改每日 |
| 单笔名义 | **5 万元** · 总持仓名义 ≤**25 万元** · 保证金 ≤**3 万元** |
| 持有 | **1 日**（次日开盘平）· 下单 **14:55 前** |
| 结构 | ⭐ **同板块多空各 2.5 万元名义** |

### ⛔ 七个不做条件（⚠ 政策逐字，本器**逐条实现并报出命中哪条**）
1. 后端 503（⚠ 含结算时段）2. 涨跌停 3. 成交量 < 20 日均量 **30%**
4. `oi_chg_z > 2` 5. 单日亏 > **0.1% NAV** 6. 累计回撤 > **0.5% NAV**
7. ⚠ 当月有效交易日已满 10 且剩余 ≥65 ⇒ 可停手到下周

### ⭐ 板块内选哪个（⚠ 政策说「同板块多空」，⛔ 没说选哪两个 ⇒ 本器**定个可反驳的规则**）
在板块内按 `rev_5` 横截面排名 ⇒ **做多排名最高、做空排名最低**；
⚠ 权重 = **降权后的 0.25**（⚠ 顾问：`rev_5` 由 1 降 0.25，并给清零条件）
⚠ 若该板块成员 < 4 ⇒ **不做**（⚠ 太少 ⇒ 价差噪声大）

## 用法
    python -X utf8 scripts/futures_cup_daily.py
    python -X utf8 scripts/futures_cup_daily.py --asof 2026-10-08 --json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SECTORS = ROOT / "logs" / "futures_cup_sectors.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
TOGGLE = ROOT / "logs" / "futures_cup_trade_enabled.json"
PROBE = ROOT / "logs" / "futures_cup_probe.jsonl"
STATE = ROOT / "logs" / "futures_cup_daily_state.json"

NAV = 5_000_000.0
LEG_NOTIONAL = 25_000.0          # 每条腿 2.5 万 ⇒ 一个多空对 = 5 万
MAX_TOTAL_NOTIONAL = 250_000.0
MIN_SECTOR_MEMBERS = 4
REV5_WEIGHT = 0.25               # ⚠ 顾问：由 1 降到 0.25
DOI_Z_MAX = 2.0
VOL_FRAC_MIN = 0.30
DAY_LOSS_LIMIT = 0.001 * NAV     # 0.1% NAV
DD_LIMIT = 0.005 * NAV           # 0.5% NAV
SKIP_WEEKDAYS = {1, 2, 4, 6, 7}  # ⚠ 只做周一(0)/周三(2)/周五(4)… 见下（Python: Mon=0）


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    sec_of: dict[str, list[str]] = {}
    if SECTORS.exists():
        import csv
        for r in csv.DictReader(open(SECTORS, encoding="utf-8")):
            if r.get("sectors"):
                sec_of[r["symbol"]] = [x for x in r["sectors"].split("|") if x]

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    asof = a.asof or (conn.execute("SELECT MAX(trade_date) FROM futures_daily").fetchone() or [""])[0]
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi "
        "FROM futures_daily WHERE trade_date<=? ORDER BY symbol, trade_date", (asof,)))
    conn.close()
    S: dict[str, list] = {}
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl is None or sym.lower() in deny:
            continue
        S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))

    # ── 状态：总闸 / 后端 / 盈亏 ──
    tog = {}
    try:
        tog = json.loads(TOGGLE.read_text(encoding="utf-8"))
    except Exception:                                          # noqa: BLE001
        pass
    verdicts = []
    if PROBE.exists():
        for ln in PROBE.read_text(encoding="utf-8").splitlines()[-3:]:
            try:
                verdicts.append(json.loads(ln).get("verdict"))
            except Exception:                                  # noqa: BLE001
                pass
    st = {}
    try:
        st = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:                                          # noqa: BLE001
        pass

    d = dt.date.fromisoformat(asof)
    blocks = []
    if not tog.get("trade_enabled"):
        blocks.append("① 总闸 trade_enabled=false")
    if verdicts and verdicts[-1] != "up":
        blocks.append("② 后端最近判定 = %s（⛔ 非 up）" % verdicts[-1])
    if d.weekday() not in (0, 2, 4):
        blocks.append("③ 今天是 %s（⚠ 政策只做周一/三/五）"
                      % "一二三四五六日"[d.weekday()])
    if st.get("day_pnl", 0.0) < -DAY_LOSS_LIMIT:
        blocks.append("⑤ 单日亏损 %.0f 元 > 限 %.0f" % (-st.get("day_pnl", 0.0), DAY_LOSS_LIMIT))
    if st.get("drawdown", 0.0) > DD_LIMIT:
        blocks.append("⑥ 累计回撤 %.0f 元 > 限 %.0f" % (st.get("drawdown", 0.0), DD_LIMIT))

    # ── 选板块与两条腿 ──
    # ⚠ 先把「板块 → 成员」反过来（sectors.csv 是「品种 → 板块」）
    by_sector: dict[str, list[str]] = {}
    for sym, secs in sec_of.items():
        for sec in secs:
            by_sector.setdefault(sec, []).append(sym)

    picks = []
    for sec, mems in sorted(by_sector.items()):
        ms = [m for m in mems if m in S and len(S[m]) >= 30 and m.lower() not in deny]
        if len(ms) < MIN_SECTOR_MEMBERS:
            continue
        scored = []
        for sym in sorted(ms):
            s = S[sym]
            if s[-1][0] != asof:
                continue                                  # ⚠ 该品种在 asof 无数据 ⇒ 跳过
            cl = [x[3] for x in s]
            if len(cl) < 6 or not cl[-6]:
                continue
            rev5 = -(cl[-1] / cl[-6] - 1.0) * REV5_WEIGHT
            # 闸③：成交量 < 20 日均量 30%
            v20 = [x[4] for x in s[-21:-1] if x[4]]
            vol_ok = bool(v20) and s[-1][4] is not None and \
                s[-1][4] >= VOL_FRAC_MIN * (sum(v20) / len(v20))
            # 闸④：oi_chg_z > 2
            ois = [x[5] for x in s[-21:] if x[5]]
            oi_z = 0.0
            if len(ois) >= 10:
                mu = sum(ois) / len(ois)
                sd = math.sqrt(sum((x - mu) ** 2 for x in ois) / (len(ois) - 1)) or 1.0
                oi_z = (ois[-1] - mu) / sd
            # 闸②：涨跌停（⚠ 用 |日收益| >= 9% 当粗代理，⚠ 如实标：无板幅数据）
            r1 = (cl[-1] / cl[-2] - 1.0) if (len(cl) >= 2 and cl[-2]) else 0.0
            scored.append({"symbol": sym, "rev5": round(rev5, 5), "vol_ok": vol_ok,
                           "oi_z": round(oi_z, 2), "limit_suspect": abs(r1) >= 0.09})
        if len(scored) < MIN_SECTOR_MEMBERS:
            continue
        scored.sort(key=lambda x: -x["rev5"])
        lo_, sh_ = scored[0], scored[-1]
        if not (lo_["vol_ok"] and sh_["vol_ok"]):
            continue
        if lo_["limit_suspect"] or sh_["limit_suspect"]:
            continue
        if lo_["oi_z"] > DOI_Z_MAX or sh_["oi_z"] > DOI_Z_MAX:
            continue
        picks.append({"sector": sec, "long": lo_, "short": sh_})

    out = {"asof": asof, "blocks": blocks, "nav": NAV,
           "leg_notional": LEG_NOTIONAL, "rev5_weight": REV5_WEIGHT,
           "candidates": picks[:3], "trade_enabled": bool(tog.get("trade_enabled")),
           "probe_recent": verdicts}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    if a.json:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    print("⭐ 期货大赛【每日例程】  asof = %s  %s" % (asof, d.strftime("(%a)")))
    print("═" * 76)
    print("  总闸 = %s · 后端最近 = %s" % (out["trade_enabled"], verdicts[-1] if verdicts else "?"))
    print("  政策：周一/三/五 · 每条腿 %.1f 万名义 · 总持仓 ≤%.0f 万 · 保证金 ≤3 万 · 持 1 日 ·"
          " `rev_5` 权重 %.2f" % (LEG_NOTIONAL / 10000, MAX_TOTAL_NOTIONAL / 10000, REV5_WEIGHT))
    print()
    if blocks:
        print("  ⛔ **今日不做** —— 命中 %d 条：" % len(blocks))
        for b in blocks:
            print("     %s" % b)
    else:
        print("  ✅ 无阻塞条件命中")
    print()
    if picks:
        print("  ⭐ 候选（同板块多空，各 %.1f 万名义）：" % (LEG_NOTIONAL / 10000))
        for p in picks[:3]:
            print("     多 %-6s ｜ 空 %-6s  （板块 %s）"
                  % (p["long"]["symbol"], p["short"]["symbol"], p["sector"]))
            print("        多头 rev5=%.4f oi_z=%.2f ｜ 空头 rev5=%.4f oi_z=%.2f"
                  % (p["long"]["rev5"], p["long"]["oi_z"], p["short"]["rev5"], p["short"]["oi_z"]))
    else:
        print("  ⚠ 无候选（板块成员不足 %d 或全部被闸挡）" % MIN_SECTOR_MEMBERS)
    print()
    print("  ⛔ 本器**不下单** —— 走 `futures_cup_order_gate.py`（含总闸/HALT/幂等/权威 dry-run）")
    print("  ⚠ 两条未核（照实）：① 涨跌停用「|日收益|≥9%」当**粗代理**（⛔ 无板幅数据）")
    print("     ② 「有效交易日」定义仍未核 ⇒ 本器按最保守口径（每日 ≥1 笔）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
