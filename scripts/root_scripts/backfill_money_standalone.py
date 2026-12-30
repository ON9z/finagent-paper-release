"""Standalone backfill: Eastmoney northbound + Sina margin/dragontiger.

⚠ 2026-09-27 订正（账本 `W3`）：原文逐字写「Run daily at 08:30 via Windows Task
Scheduler or manually」—— ⛔ 那是**错的**，实测如后：
  · `Get-ScheduledTask` 里 money/backfill 相关**只有 `FinAgent_BackfillIdle`**，
    ⭐ **没有任何计划任务指向本脚本**（⭐ 也没有指向 `backfill_task.bat`）。
  · 唯一的入口是一个包装：`backfill_task.bat`（⭐ 它第 3 行调本脚本）。
  · ⚠ **谁调 `backfill_task.bat` —— 我未核**（⛔ 不写成「不存在」，⭐ 只标未核）。
⇒ ⭐ **准确说法**：本脚本**没有每日 08:30 的调度**；它由 `backfill_task.bat` 包装，
  ⚠ 而那个 bat 的触发方未核 ⇒ ⭐ **读的人不要以为它每天自动跑**。
"""
import sys; sys.path.insert(0, ".")


def main():
    import json, sqlite3, urllib.request
    from datetime import date, datetime

    HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com"}
    DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    today = str(date.today())
    now = datetime.now().strftime("%H:%M:%S")
    print(f"=== Backfill {today} {now} ===")

    # 1. Eastmoney Northbound (K-line API — works during market hours)
    try:
        url = ("https://push2his.eastmoney.com/api/qt/kamt.kline/get"
               "?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55,f56"
               "&klt=101&lmt=365&ut=b2884a393a59ad64002292a3e90d46a5")
        req = urllib.request.Request(url, headers=HEADERS)
        raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
        data = json.loads(raw)
        klines = (data.get("data") or {}).get("klines") or []
        if klines:
            conn = sqlite3.connect(DB)
            n = 0
            for k in klines:
                parts = k.split(",")
                if len(parts) >= 7:
                    net = (float(parts[1]) + float(parts[4])) * 1e4  # 万→元
                    buy = (float(parts[2]) + float(parts[5])) * 1e4
                    sell = (float(parts[3]) + float(parts[6])) * 1e4
                    conn.execute(
                        "INSERT OR IGNORE INTO northbound_flow(date,net_flow_rmb,buy_amount,sell_amount) VALUES(?,?,?,?)",
                        (parts[0], net, buy, sell))
                    n += 1
                    print(f"  {parts[0]}: net={net/1e8:+.1f}亿")
            conn.commit(); conn.close()
            print(f"  Northbound: {n} rows ✅")
        else:
            print(f"  Northbound: no klines (API may need market hours)")
    except Exception as e:
        print(f"  Northbound failed: {e}")

    # 2. Sina news scraper
    try:
        from src.data.news.scraper import scrape_all_sources
        articles = scrape_all_sources(max_per_source=10)
        if articles:
            from src.data.news.nlp_pipeline import extract_keywords
            conn = sqlite3.connect(DB)
            stored = 0
            skipped = 0
            for a in articles[:20]:
                keywords = extract_keywords(a.get("title", ""), top_k=3)
                kw_str = ",".join(k.get("word", str(k)) if isinstance(k, dict) else str(k) for k in keywords)
                try:
                    # ⚠ 2026-09-25 修（普查 CENSUS-SCHEMA-DRIFT 的 P1，我读码+活库 DDL 复核过）：
                    #   ① 必须点名 `is_analyzed`：它在活库是 `INTEGER NOT NULL` 且 **无 SQL DEFAULT**
                    #      （ORM 侧 `default=0` 只作用于 ORM，手写 SQL 得自己给）。
                    #   ② 计数不能用「execute 没抛异常」：`INSERT OR IGNORE` 遇 NOT NULL/UNIQUE
                    #      违约是**静默跳过、不抛异常** ⇒ 原实现 `stored += 1` 照跑，
                    #      于是打印「N stored ✅」而**实际入 0 行**。
                    #      ⇒ 判据取 `cursor.rowcount`（实际写入行数）。
                    cur = conn.execute(
                        "INSERT OR IGNORE INTO news_articles(source,title,summary,url,category,publish_time,is_analyzed) VALUES(?,?,?,?,?,?,?)",
                        (a.get("source","?"), a.get("title","")[:200], a.get("content","")[:500],
                         a.get("url",""), "market", datetime.now().isoformat(), 0))
                    if cur.rowcount and cur.rowcount > 0:
                        stored += cur.rowcount
                    else:
                        skipped += 1
                except Exception:
                    skipped += 1
            conn.commit(); conn.close()
            # ⚠ 只在实际写入 >0 时才打 ✅；否则如实报「跳过」。
            if stored > 0:
                print(f"  News: {len(articles)} scraped, {stored} stored ✅"
                      + (f" ({skipped} skipped: 重复或约束未过)" if skipped else ""))
            else:
                print(f"  News: {len(articles)} scraped, **0 stored** "
                      f"(全部 {skipped} 条被跳过：重复或约束未过 —— 这不是成功)")
        else:
            print(f"  News: no articles (network limited)")
    except Exception as e:
        print(f"  News failed: {e}")

    # 3. Daily pipeline data fetch
    try:
        from src.data.pipeline import DailyPipeline
        with DailyPipeline(use_sina_primary=True) as pl:
            result = pl.run(target_date=date.today(), stages=["market_data"])
        print(f"  Stock daily: pipeline run ✅")
    except Exception as e:
        print(f"  Stock daily failed: {e}")

    print(f"\n=== Done {datetime.now().strftime('%H:%M:%S')} ===")


if __name__ == "__main__":
    main()
