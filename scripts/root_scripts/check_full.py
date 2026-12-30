import json, urllib.request, sqlite3, sys

BASE = "http://127.0.0.1:8888"

def api(path):
    try:
        return json.loads(urllib.request.urlopen(BASE + path, timeout=8).read())
    except Exception as e:
        return {"_err": str(e)}

print("=" * 70)
print("1. 服务器健康 (health)")
print("=" * 70)
h = api("/api/health")
print(json.dumps(h, ensure_ascii=False, indent=2)[:800])

print("\n" + "=" * 70)
print("2. 守护进程 (daemon)")
print("=" * 70)
d = api("/api/daemon")
print(json.dumps(d, ensure_ascii=False, indent=2)[:800])

print("\n" + "=" * 70)
print("3. 双账户持仓")
print("=" * 70)
for name in ("main_paper", "portfolio_2"):
    p = api(f"/api/portfolio?portfolio={name}")
    if "_err" in p:
        print(f"  {name}: ERR {p['_err']}")
    else:
        print(f"  {name}: 现金={p.get('cash',0):.0f} 总市值={p.get('total_value',0):.0f} "
              f"收益率={p.get('return_pct',0):+.2f}% 持仓数={p.get('num_positions',0)}")
        for pos in (p.get("positions") or [])[:6]:
            print(f"     - {pos.get('symbol')} {pos.get('name','')} qty={pos.get('quantity',0)} "
                  f"盈亏={pos.get('unrealized_pnl',0):+.0f}")

print("\n" + "=" * 70)
print("4. 调度器 (scheduler)")
print("=" * 70)
s = api("/api/scheduler")
print(json.dumps(s, ensure_ascii=False, indent=2)[:600])

print("\n" + "=" * 70)
print("5. 数据新鲜度")
print("=" * 70)
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
for tbl, col in [("stock_daily","date"), ("index_daily","date"), ("daily_briefings","date"),
                 ("margin_trading","date"), ("money_flow_daily","date"), ("policy_events","publish_date")]:
    try:
        r = c.execute(f"SELECT MAX({col}), COUNT(*) FROM {tbl}").fetchone()
        print(f"  {tbl:20s} 最新={r[0]}  行数={r[1]}")
    except Exception as e:
        print(f"  {tbl:20s} ERR {e}")
c.close()

m = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
try:
    n = m.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
    mx = m.execute("SELECT MAX(timestamp) FROM minute_bars").fetchone()[0]
    print(f"  minute_bars      最新={mx}  行数={n}")
except Exception as e:
    print(f"  minute_bars      ERR {e}")
m.close()

print("\n" + "=" * 70)
print("6. 今日交易/信号")
print("=" * 70)
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
for q, label in [
    ("SELECT COUNT(*) FROM sim_orders WHERE date(created_at)=date('now','localtime') OR date(executed_at)=date('now','localtime')", "今日订单"),
    ("SELECT COUNT(*) FROM sim_trades", "累计成交"),
]:
    try:
        print(f"  {label}: {c.execute(q).fetchone()[0]}")
    except Exception as e:
        print(f"  {label}: ERR {e}")
c.close()
