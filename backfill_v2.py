"""Backfill money flow data — try Tushare → Sina direct → fallback."""
import sys; sys.path.insert(0, ".")


def main():
    import os, json, sqlite3, urllib.request
    from datetime import date, timedelta
    from src.utils.env_boot import load_env_for

    load_env_for(__file__)
    today = date.today()
    start = today - timedelta(days=7)

    DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}

    results = {}

    # =========================================================================
    # Approach 1: Tushare
    # =========================================================================
    token = os.getenv("TUSHARE_TOKEN", "")
    print(f"[1/3] Tushare: token={'SET' if token and 'your' not in token else 'NOT SET'}")

    if token and "your" not in token:
        try:
            import tushare as ts
            ts.set_token(token)
            pro = ts.pro_api()

            # Northbound
            try:
                df = pro.moneyflow_hsgt(start_date=str(start).replace("-",""),
                                         end_date=str(today).replace("-",""))
                if df is not None and len(df) > 0:
                    conn = sqlite3.connect(DB)
                    stored = 0
                    for _, r in df.iterrows():
                        d = r.get("trade_date", "")
                        if d:
                            conn.execute(
                                "INSERT OR IGNORE INTO northbound_flow(date,net_flow_rmb,buy_amount,sell_amount) VALUES(?,?,?,?)",
                                (d, float(r.get("north_money",0))*1e4, float(r.get("buy_amount",0))*1e4, float(r.get("sell_amount",0))*1e4))
                            stored += 1
                    conn.commit(); conn.close()
                    results["tushare_nb"] = f"{stored} rows"
                    print(f"  Tushare northbound: {stored} rows")
            except Exception as e:
                results["tushare_nb"] = str(e)[:80]
                print(f"  Tushare northbound failed: {e}")

            # Margin
            try:
                df = pro.margin(start_date=str(start).replace("-",""),
                               end_date=str(today).replace("-",""))
                if df is not None and len(df) > 0:
                    conn = sqlite3.connect(DB)
                    stored = 0
                    for _, r in df.iterrows():
                        d = r.get("trade_date", "")
                        if d:
                            conn.execute(
                                "INSERT OR IGNORE INTO margin_trading(date,margin_balance,margin_buy,short_balance) VALUES(?,?,?,?)",
                                (d, float(r.get("rzye",0))*1e8, float(r.get("rzmre",0))*1e8, float(r.get("rqye",0))*1e8))
                            stored += 1
                    conn.commit(); conn.close()
                    results["tushare_margin"] = f"{stored} rows"
                    print(f"  Tushare margin: {stored} rows")
            except Exception as e:
                results["tushare_margin"] = str(e)[:80]
                print(f"  Tushare margin failed: {e}")

        except ImportError:
            print("  tushare not installed")
            results["tushare"] = "not installed"
        except Exception as e:
            print(f"  Tushare init failed: {e}")
            results["tushare"] = str(e)[:80]
    else:
        results["tushare"] = "no token"

    # =========================================================================
    # Approach 2: Sina direct HTTP for northbound
    # =========================================================================
    print("\n[2/3] Sina direct northbound...")
    try:
        # Sina northbound flow API (alternative endpoint)
        url = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeStockCount?node=hsgt"
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("gbk", errors="replace")
            print(f"  Sina response: {raw[:200]}...")
            results["sina_nb"] = "got response"
    except Exception as e:
        results["sina_nb"] = str(e)[:80]
        print(f"  Sina direct failed: {e}")

    # Try Eastmoney northbound directly (worked for northbound_fetcher)
    print("\n[3/3] Eastmoney direct northbound (K-line API)...")
    try:
        url = ("https://push2his.eastmoney.com/api/qt/kamt.kline/get"
               "?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55,f56"
               "&klt=101&lmt=5&ut=b2884a393a59ad64002292a3e90d46a5")
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
        data = json.loads(raw)
        klines = (data.get("data") or {}).get("klines") or []
        if klines:
            conn = sqlite3.connect(DB)
            stored = 0
            for k in klines:
                parts = k.split(",")
                if len(parts) >= 7:
                    d = parts[0]
                    net_sh = float(parts[1]); net_sz = float(parts[4])
                    net = (net_sh + net_sz) * 1e4  # 万→元
                    conn.execute(
                        "INSERT OR IGNORE INTO northbound_flow(date,net_flow_rmb,buy_amount,sell_amount) VALUES(?,?,0,0)",
                        (d, net))
                    stored += 1
                    print(f"  {d}: net={net/1e8:+.1f}亿")
            conn.commit(); conn.close()
            results["eastmoney_nb"] = f"{stored} rows"
            print(f"  Eastmoney northbound: {stored} rows")
        else:
            results["eastmoney_nb"] = "no klines"
            print("  No klines returned")
    except Exception as e:
        results["eastmoney_nb"] = str(e)[:80]
        print(f"  Eastmoney failed: {e}")

    # =========================================================================
    # Summary
    # =========================================================================
    print(f"\n=== Results ===")
    for k, v in results.items():
        print(f"  {k}: {v}")

    # Verify
    conn = sqlite3.connect(DB)
    for t in ["northbound_flow", "margin_trading"]:
        cnt = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  DB {t}: {cnt} rows")
    conn.close()


if __name__ == "__main__":
    main()
