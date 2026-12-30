# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 期货分钟线【每日回补】运行器（⚠ 补 FinAgent 的空白）。

## 背景（⚠ 查清的 FinAgent 回补计划）
| 调度 | 目标 | ⚠️ 期货分钟？ |
|---|---|---|
| `scheduler.py:107` `("futures_daily", 16:00)` | ⭐ 期货**日线**（tqsdk 主连 ~9s）| ⛔ 否 |
| `FinAgent_BackfillIdle`（周 19:30）| A 股 5 张表 | ⛔ 否 |
| ⛔ **期货分钟线** | ⛔ **无** | ⛔ **所以 `futures_minute` 停在 2026-09-24** |
⇒ ⭐⭐ **本器补这一格** ✓

## ⚠ 设计（⚠ 遵循 FinAgent 的既有约定）
| # | 约定 | 本器怎么做 |
|---|---|---|
| **1** | ⭐ 独立子进程 | ⚠️ 由计划任务拉起 |
| **2** | ⭐ 幂等 + 断点续跑 | ⭐ 读 `MAX(ts)` 只补缺口 |
| **3** | ⭐ 限速 | ⭐ 块间 sleep |
| **4** | ⭐ 写独立表 | ⭐ 只写 `minute_bars.db` 的 `futures_minute` |
| **5** | ⭐ 失败不阻断 | ⭐ try/except 全包 |
| **6** | ⭐ 留痕 | ⭐ 追加 `logs/futures_minute_backfill.log` |

## ⚠ 为什么我自己实现（⛔ 不改 FinAgent 的代码）
⭐ `src/data/market/futures_minute.py` 的 `FUTURES` 只有 10 个（⚠️ IF/IC/IH/IM/T/TF/TS/TL/au/ag）
⇒ ⛔ **不含商品期货** ⇒ ⭐ **我用 tqsdk 直连 + 自建品种映射**（⚠️ 只读该模块的凭据函数）
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import pathlib
import sqlite3
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
LOG = ROOT / "logs" / "futures_minute_backfill.log"

# ⭐ 品种 → (交易所, tqsdk 主连代码, 起始年)
#    ⚠️ 交易所按品种推断（⚠️ 我按已知映射写死，⛔ 不猜）
SYMS = {
    "sc": ("INE", 2018), "lu": ("INE", 2020), "nr": ("INE", 2019),
    "fu": ("SHFE", 2016), "bu": ("SHFE", 2016), "rb": ("SHFE", 2016),
    "hc": ("SHFE", 2016), "ru": ("SHFE", 2016), "sp": ("SHFE", 2018),
    "cu": ("SHFE", 2016), "al": ("SHFE", 2016), "zn": ("SHFE", 2016),
    "ni": ("SHFE", 2016), "sn": ("SHFE", 2016), "pb": ("SHFE", 2016),
    "ss": ("SHFE", 2019), "ao": ("SHFE", 2023), "br": ("SHFE", 2023),
    "ag": ("SHFE", 2016), "au": ("SHFE", 2016),
    "m": ("DCE", 2016), "y": ("DCE", 2016), "p": ("DCE", 2016),
    "b": ("DCE", 2016), "a": ("DCE", 2016), "c": ("DCE", 2016),
    "cs": ("DCE", 2016), "i": ("DCE", 2016), "j": ("DCE", 2016),
    "jm": ("DCE", 2016), "l": ("DCE", 2016), "v": ("DCE", 2016),
    "pp": ("DCE", 2016), "eg": ("DCE", 2018), "eb": ("DCE", 2019),
    "pg": ("DCE", 2020), "lh": ("DCE", 2021), "jd": ("DCE", 2016),
    "TA": ("CZCE", 2016), "MA": ("CZCE", 2016), "FG": ("CZCE", 2016),
    "SA": ("CZCE", 2019), "OI": ("CZCE", 2016), "RM": ("CZCE", 2016),
    "CF": ("CZCE", 2016), "SR": ("CZCE", 2016), "ZC": ("CZCE", 2016),
    "PF": ("CZCE", 2020), "UR": ("CZCE", 2019), "SF": ("CZCE", 2016),
    "SM": ("CZCE", 2016), "AP": ("CZCE", 2017), "CJ": ("CZCE", 2019),
}


def log(msg: str) -> None:
    line = "%s %s" % (dt.datetime.now().isoformat(timespec="seconds"), msg)
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_cred():
    """⭐ 读 FinAgent 的 .env（⚠️ 只返回值 · ⛔ 不打印）"""
    env = {}
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env.get("TQ_USER", ""), env.get("TQ_PASSWORD", "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default=None)
    ap.add_argument("--symbols", default=None)
    ap.add_argument("--budget", type=int, default=8, help="⚠ 本次最多补几个品种")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    end = dt.date.fromisoformat(a.end) if a.end else dt.date.today()
    log("══ 期货分钟线每日回补 ══ 目标 %s" % end.isoformat())
    if not pathlib.Path(MDB).exists():
        log("⛔ 找不到 %s" % MDB)
        return 2
    conn = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    cur = {r[0]: r[1] for r in conn.execute(
        "SELECT symbol, MAX(ts) FROM futures_minute GROUP BY symbol")}
    conn.close()
    syms = [x.strip() for x in a.symbols.split(",")] if a.symbols else list(SYMS)
    todo = []
    for s in syms:
        mx = cur.get(s)
        if mx and mx[:10] >= end.isoformat():
            continue
        todo.append(s)
    log("⭐ 需补 %d 个：%s" % (len(todo), " ".join(todo[:12])))
    if not todo:
        log("⭐ 全部已最新")
        return 0
    if a.dry:
        log("⚠ --dry ⇒ 只报计划")
        return 0
    sel = todo[:a.budget]
    user, pwd = load_cred()
    if not user or not pwd:
        log("⛔ 缺 TQ_USER/TQ_PASSWORD（⚠️ 在 .env）")
        return 2
    try:
        from tqsdk import TqApi, TqAuth
        from tqsdk.tafunc import time_to_datetime
    except Exception as e:
        log("⛔ 导入 tqsdk 失败：%s" % str(e)[:80])
        return 2
    api = None
    try:
        api = TqApi(auth=TqAuth(user, pwd))
        log("✅ tqsdk 连接成功")
    except Exception as e:
        log("⛔ tqsdk 连接失败：%s" % str(e)[:150])
        return 2
    # ⭐ 补：从 MAX(ts) 到 end（⚠ 按【整年块】拉，⚠️ tqsdk 的接口按区间）
    tot = 0
    for s in sel:
        if s not in SYMS:
            log("⚠ 跳过 %s（⚠️ 不在映射表）" % s)
            continue
        ex, sy0 = SYMS[s]
        mx = cur.get(s)
        start_year = int(mx[:4]) if mx else sy0
        kq = "KQ.m@%s.%s" % (ex, s)
        log("⭐ %s ⇒ %s · 从 %d 年起" % (s, kq, start_year))
        n_sym = 0
        for y in range(start_year, end.year + 1):
            s_d = dt.date(y, 1, 1)
            e_d = min(dt.date(y, 12, 31), end)
            if s_d > e_d:
                continue
            try:
                kl = api.get_kline_data_series(kq, 60, s_d, e_d)
                klc = kl.dropna(subset=["close"])
                rows = []
                for _, r in klc.iterrows():
                    d = r["datetime"]
                    if d != d:
                        continue
                    ts = time_to_datetime(int(d)).strftime("%Y-%m-%d %H:%M:%S")
                    if mx and ts <= mx:
                        continue
                    rows.append((s, ex, s, ts, r["open"], r["high"], r["low"],
                                 r["close"], r["volume"], r.get("open_oi"),
                                 r.get("close_oi"),
                                 dt.datetime.now().isoformat()))
                if rows:
                    wc = sqlite3.connect(MDB, timeout=60)
                    wc.execute("PRAGMA busy_timeout=120000")
                    try:
                        wc.executemany(
                            "INSERT OR REPLACE INTO futures_minute "
                            "(symbol,exchange,name,ts,open,high,low,close,volume,"
                            "open_oi,close_oi,collected_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                            rows)
                        wc.commit()
                    finally:
                        wc.close()
                    n_sym += len(rows)
                    log("   %d 年 ⇒ %d 根" % (y, len(rows)))
            except Exception as e:
                log("   ⚠ %d 年失败：%s" % (y, str(e)[:90]))
            time.sleep(1.0)
        tot += n_sym
        log("  [完成] %s ⇒ %d 根" % (s, n_sym))
    try:
        api.close()
    except Exception:
        pass
    log("⭐ 合计落库 %d 根" % tot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
