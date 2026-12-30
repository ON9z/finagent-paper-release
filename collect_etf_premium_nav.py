# -*- coding: utf-8 -*-
"""ETF 溢价率 **NAV 口径** 采集器 —— 写新表 `etf_premium_nav_daily`（决策② 收敛方案的第 2 件）。

## ⚠ 它替代谁 / ⛔ 不碰谁
- ✅ 它写 **新表** `etf_premium_nav_daily`（口径恒为 `NAV`）
- ⛔ **它绝不写旧表** `etf_premium_daily` —— 旧表**冻结为 IOPV 口径的沉积层**
  （理由逐字见 `scripts/migrate_etf_premium_nav_table.py` 的 docstring：
   「即使加 basis，**旧审计脚本不读标记**」⇒ 同表混口径 = 重犯 91.68% 那类错）

## ⭐ 两个源、各司其职（⚠ 这是我对 DeepSeek 处方的**一处有意偏离**，理由在下面）
DeepSeek 逐字：「**主用源④；源③只做旁路监控/交叉校验，不双写、不驱动 F**」。
⚠ 我量到的**成本事实**：源④（`api.fund.eastmoney.com/f10/lsjz`）**按基金查** ⇒ 全表 ~1700 只
   就是 **~1700 次请求/天**（约 14 分钟持续打一个基金站）；而源③（同花顺 ETF 列表）
   **一次请求给全表 1728 行、0.6s** 且 **逐行带 `最新-交易日`**。
⇒ ⭐ 我的选择：**每日用源③（1 次请求）**，**回补/校验用源④**。
   ⚠ 这与 DeepSeek 的「主/旁」互换，**理由是成本**，而它给的主源条件（逐日、日期明确、
   覆盖靶 20/20）源③**也满足**；源④ 唯一不可替代的是**逐日历史**（回补那 4 天）。
   ⛔ **这是一个可被推翻的决定** —— 若你（用户）或 DeepSeek 认为必须源④做主，
   加 `--source lsjz` 即可，**两套都在同一个文件里**，⛔ 不是两套口径。

## 用法
    python collect_etf_premium_nav.py                          # 今日（源③，1 次请求）
    python collect_etf_premium_nav.py --source lsjz            # 今日（源④，逐只请求）
    python collect_etf_premium_nav.py --source lsjz --days 5   # ⭐ 回补近 5 个交易日
    python collect_etf_premium_nav.py --dry-run                # 只打印不写
    python collect_etf_premium_nav.py --limit 30               # 只做前 N 只（冒烟）

## ⚠ 三条硬约束（每一条都对应本仓一次实伤）
1. ⭐ **`price_date` 必须 == `asof`** —— 拼源最隐蔽的失效是「**用今天的最新价配 2 天前的净值**」，
   它在数字上看起来完全正常。⇒ 本脚本的 SQL **把两者绑在同一条 WHERE 上**，
   并且**写前断言**（见 `_assert_rows`）。
2. ⭐ **净值只按字段名取**（`DWJZ` / `最新-单位净值`）—— ⛔ 绝不做位置解包。
   ⚠ 实伤出处：akshare 的 `fund_etf_fund_info_em` 正是**位置解包**，
   上游加了一列就 `ValueError: Expected axis has 14 elements, new values have 13`
   （本轮实测，三个代码全崩）。⚠⚠ 而更坏的是**不报错的那种**：源③ 的
   `当前-单位净值` 紧邻 `当前-累计净值`，模糊匹配会**静默取到累计净值**（量级不同、不报错）。
3. ⭐ **响亮失败** —— 落 0 行必须**非零退出**（本仓实伤：三条 `return 0` 让某表断更 5 天而无人知）。

## ⚠ 落库前的质量门（⚠ 违反即为 0 行，⛔ 不写半截）
`asof == date` · `price_date == asof` · `basis == 'NAV'` · `nav > 0` · `price > 0` ·
`|premium_rate| < 60`（量级哨兵：⛔ 防「累计净值」那类混入）
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = __import__("pathlib").Path(__file__).resolve().parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TABLE = "etf_premium_nav_daily"
UNIV_FROM = "etf_premium_daily"      # ⭐ 宇宙 = 旧表的 symbol 集合（⇒ 覆盖面对齐，⛔ 不静默缩水）
UA = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")}


# ────────────────────────────── 源③ 同花顺（每日，1 次请求） ──────────────────────────────

def fetch_ths() -> dict[tuple[str, str], float]:
    """返回 **{(code, asof): nav}**（⚠ 键是二元组，见 `_assemble` 的说明）。

    ⚠⭐ **逐字精确列名**（⛔ 不用 `in` / 模糊匹配 —— 旁边就是「累计净值」）：
       `最新-单位净值`（净值）· `最新-交易日`（⭐ asof：**它自己说了这个净值属于哪天**）
    ⚠ 列名**不含日期** ⇒ ⛔ 不许硬编码日期；本函数也不需要。
    """
    import akshare as ak
    df = ak.fund_etf_spot_ths()
    df.columns = [str(c) for c in df.columns]
    NAV_C, ASOF_C, CODE_C = "最新-单位净值", "最新-交易日", "基金代码"
    for need in (NAV_C, ASOF_C, CODE_C):
        if need not in df.columns:
            raise RuntimeError("⛔ 源③ 的列名变了，缺 %r；现有 = %s" % (need, list(df.columns)))
    out: dict[tuple[str, str], float] = {}
    for _, r in df.iterrows():
        code = str(r[CODE_C]).strip().zfill(6)
        asof = str(r[ASOF_C]).strip()[:10]
        try:
            nav = float(r[NAV_C])
        except (TypeError, ValueError):
            continue
        if len(code) == 6 and code.isdigit() and nav > 0 and re.match(r"^\d{4}-\d{2}-\d{2}$", asof):
            out[(code, asof)] = nav
    return out


# ────────────────────────────── 源④ 东财历史净值（回补，逐只） ──────────────────────────────

def fetch_lsjz(code: str, start: str, end: str) -> dict[str, float]:
    """返回 {净值日期: 单位净值}（⚠ 只取 `DWJZ`，⛔ 不是 `LJJZ` 累计净值）。"""
    u = "https://api.fund.eastmoney.com/f10/lsjz?" + urllib.parse.urlencode({
        "fundCode": code, "pageIndex": "1", "pageSize": "50",
        "startDate": start, "endDate": end, "_": round(time.time() * 1000)})
    h = dict(UA)
    h["Referer"] = "https://fundf10.eastmoney.com/jjjz_%s.html" % code
    req = urllib.request.Request(u, headers=h)
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    out: dict[str, float] = {}
    for row in ((d.get("Data") or {}).get("LSJZList") or []):
        v, dt_ = row.get("DWJZ"), row.get("FSRQ")
        if v in (None, "", "--") or not dt_:
            continue
        try:
            out[str(dt_)[:10]] = float(v)
        except (TypeError, ValueError):
            continue
    return out


# ────────────────────────────── 组装 + 质量门 ──────────────────────────────

def _assemble(conn: sqlite3.Connection, navmap: dict[tuple[str, str], float],
              source: str) -> tuple[list[tuple], dict]:
    """⭐ 把「净值」与「**同一交易日**的市价」绑起来（⚠ 这一步是拼源的全部风险所在）。

    ⚠ `navmap` 的键是 **`(code, asof)` 二元组**，⛔ **不是 `code`** ——
       回补要的正是「一个 code 的**多个** asof」，按 code 做键会把它们**塌成一天**
       （我第一版就是这个错，写在 `--days` 分支的收尾那行）。
    """
    rows, rej = [], {"无市价": 0, "净值为0": 0, "溢价量级异常": 0, "未在宇宙内": 0}
    codes = [r[0] for r in conn.execute(
        "SELECT DISTINCT symbol FROM %s" % UNIV_FROM)]
    univ = set(codes)
    for (code, asof), nav in navmap.items():
        if code not in univ:
            rej["未在宇宙内"] += 1
            continue
        if nav <= 0:
            rej["净值为0"] += 1
            continue
        # ⭐⭐ price_date 与 asof 【在同一条 WHERE 上】—— ⛔ 不许分两步查（那才会配错日期）
        r = conn.execute("SELECT close FROM stock_daily WHERE code=? AND date=? AND close>0",
                         (code, asof)).fetchone()
        if r is None:
            rej["无市价"] += 1
            continue
        px = float(r[0])
        prem = (px - nav) / nav * 100.0
        if abs(prem) >= 60.0:
            rej["溢价量级异常"] += 1
            continue
        rows.append((code, asof, asof, nav, px, asof, round(prem, 4),
                     "NAV", source, "stock_daily(unadj)", datetime.now().isoformat(timespec="seconds")))
    return rows, rej


def _assert_rows(rows: list[tuple]) -> None:
    """⭐ 落库前的机械断言（⚠ 任一条不成立 ⇒ 整批不写，⛔ 不写半截）。"""
    bad = [r[0] for r in rows if not (r[1] == r[2] == r[5])]
    assert not bad, "⛔ date/asof/price_date 不一致: %s" % bad[:5]
    assert all(r[7] == "NAV" for r in rows), "⛔ basis 不是 NAV"
    assert all(r[3] > 0 and r[4] > 0 for r in rows), "⛔ nav/price 非正"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=("ths", "lsjz"), default="ths",
                    help="ths=每日(1 次请求) · lsjz=逐只(可回补历史)")
    ap.add_argument("--days", type=int, default=0, help="lsjz 专用：回补近 N 个交易日")
    ap.add_argument("--codes", type=str, default="",
                    help="只做这些 code（逗号分隔；⚠ 小步验证/单票重拉用）")
    ap.add_argument("--sleep", type=float, default=0.2,
                    help="lsjz 逐只请求之间的礼貌间隔秒（⚠ 默认 0.2 ⇒ ⛔ 不要连打）")
    ap.add_argument("--limit", type=int, default=0, help="只做前 N 只（冒烟）")
    ap.add_argument("--dry-run", action="store_true")
    # ⚠ 只为可测而留的覆盖点（本仓先例：`backfill_qfq_daily.py` 的 `FINAGENT_QFQ_DB`）；
    #   ⛔ 不传时行为逐字不变 ⇒ 生产零影响。
    ap.add_argument("--db", default=DB, help=argparse.SUPPRESS)
    a = ap.parse_args()

    if not __import__("pathlib").Path(a.db).exists():
        print("⛔ 库不存在: %s" % a.db)
        return 1
    conn = sqlite3.connect(a.db, timeout=30)
    t0 = time.time()
    try:
        # ⚠ 只在【真要写】时要求新表存在 —— dry-run 不该被「目标表还没建」挡住
        #   （⭐ 否则永远没法在落库前彩排：`--dry-run` 正是用来量「会落多少行、拒多少」的）
        if not a.dry_run and conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (TABLE,)).fetchone() is None:
            print("⛔ 新表 %s 不存在 ⇒ 先跑 scripts/migrate_etf_premium_nav_table.py --apply" % TABLE)
            return 1

        navmap: dict[tuple[str, str], float] = {}
        if a.source == "ths":
            navmap = fetch_ths()
            src = "ths:fund_etf_spot_ths(最新-单位净值)"
            print("  源③ 取到 %d 只（%.1fs）" % (len(navmap), time.time() - t0))
        else:
            codes = sorted({r[0] for r in conn.execute("SELECT DISTINCT symbol FROM %s" % UNIV_FROM)})
            if a.codes:
                want = [x.strip().zfill(6) for x in a.codes.split(",") if x.strip()]
                codes = [x for x in want if x in set(codes)]     # ⭐ 仍按宇宙过滤（⛔ 不越界）
                print("  ⚠ --codes 指定 %d 只（其中在宇宙内的 %d 只）" % (len(want), len(codes)))
            if a.limit:
                codes = codes[:a.limit]
            end = date.today()
            # ⚠ 窗口按【日历日】放宽（trading day ≠ calendar day）：
            #   days=5 ⇒ 窗口 22 天，足以覆盖近 5 个交易日 + 前面一个重叠日（⭐ 重叠日是口径校验要用的）
            start = end - timedelta(days=max(a.days, 1) * 3 + 7)
            print("  源④ 逐只拉 %d 只，窗口 %s ~ %s，间隔 %.2fs" % (len(codes), start, end, a.sleep))
            for i, code in enumerate(codes, 1):
                try:
                    for d, v in fetch_lsjz(code, str(start), str(end)).items():
                        if v > 0:
                            navmap[(code, d)] = v     # ⭐ 键 = (code, asof)，⛔ 不是 code
                except Exception as e:                          # noqa: BLE001
                    print("    %s 取净值失败 %s" % (code, str(e)[:60]))
                if a.sleep:
                    time.sleep(a.sleep)          # ⭐ 礼貌间隔（⛔ 不连打基金站）
                if i % 200 == 0:
                    print("    ... %d/%d  %.0fs" % (i, len(codes), time.time() - t0))
            src = "eastmoney:api.fund.eastmoney.com/f10/lsjz(DWJZ)"
            print("  源④ 取到 %d 个 (code,净值日) 对（%.1fs）" % (len(navmap), time.time() - t0))

        rows, rej = _assemble(conn, navmap, src)
        print("  可落库 = %d 行；被拒 = %s" % (len(rows), rej))
        if a.limit or a.dry_run:
            for r in rows[:10]:
                print("     %s  asof=%s  nav=%.4f  price=%.4f  premium=%+.2f%%"
                      % (r[0], r[1], r[3], r[4], r[6]))
        if a.dry_run:
            print("\n  ⇒ dry-run，未写任何东西。")
            return 0
        if not rows:
            print("⛔ 一行都没落（⚠ 0 与失败都算「没落」）", file=sys.stderr)
            return 2
        _assert_rows(rows)
        conn.executemany(
            "INSERT INTO %s(symbol,date,asof,nav,price,price_date,premium_rate,"
            "basis,source,price_source,collect_ts) VALUES(?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(symbol,date) DO UPDATE SET asof=excluded.asof, nav=excluded.nav, "
            "price=excluded.price, price_date=excluded.price_date, "
            "premium_rate=excluded.premium_rate, source=excluded.source, "
            "collect_ts=excluded.collect_ts" % TABLE, rows)
        conn.commit()
        n_all = conn.execute("SELECT COUNT(*) FROM %s" % TABLE).fetchone()[0]
        print("\n  ✅ 落 %d 行，新表累计 %d 行（%.1fs）" % (len(rows), n_all, time.time() - t0))
        for d, k in conn.execute("SELECT date, COUNT(*) FROM %s GROUP BY date "
                                 "ORDER BY date DESC LIMIT 6" % TABLE):
            print("     %s  %d 只" % (d, k))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
