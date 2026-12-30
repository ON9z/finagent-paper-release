# -*- coding: utf-8 -*-
"""每日状态检查 — 写入 UTF-8 文件避免 GBK stdout 乱码。"""
import json, urllib.request, sqlite3, datetime, traceback

OUT = r"C:/Users/<USER>\finagent\scripts\_daily_check_out.txt"
L = []
def p(s=""):
    L.append(str(s))

def api(path):
    try:
        return json.loads(urllib.request.urlopen(f"http://127.0.0.1:8888{path}", timeout=6).read())
    except Exception as e:
        return {"_error": str(e)}

now = datetime.datetime.now()
p(f"=== 检查时间: {now.strftime('%Y-%m-%d %H:%M:%S')} (周{['一','二','三','四','五','六','日'][now.weekday()]}) ===")

# 1. Health
d = api("/api/health")
if "_error" in d:
    p(f"[1] Health: 请求失败 {d['_error']}")
else:
    p(f"[1] Health: score={d.get('score')}/100 issues={d.get('issues')}")

# 2. Daemon
d = api("/api/daemon")
if "_error" in d:
    p(f"[2] Daemon: 请求失败 {d['_error']}")
else:
    p(f"[2] Daemon: status={d.get('status')} last_scan={d.get('last_scan')} "
      f"trades_today={d.get('trades_today',0)} signals_today={d.get('signals_today',0)} "
      f"last_tick={d.get('last_tick')}")

# 3. Scheduler
d = api("/api/scheduler")
if "_error" in d:
    p(f"[3] Scheduler: 请求失败 {d['_error']}")
else:
    p(f"[3] Scheduler: running={d.get('running')} events_today={d.get('events_today',{})} "
      f"next={d.get('next_event',{}).get('event','?')}")

# 4. Trades today
d = api("/api/trades")
if "_error" in d:
    p(f"[4] Trades: 请求失败 {d['_error']}")
elif isinstance(d, list):
    buys = [x for x in d if x.get('direction') == 'BUY']
    sells = [x for x in d if x.get('direction') == 'SELL']
    p(f"[4] Trades: {len(d)} total ({len(buys)} buys / {len(sells)} sells)")
    for x in d:
        p(f"    {x.get('symbol')} {x.get('name','')} {x.get('direction')} "
          f"qty={x.get('quantity')} price={x.get('price')} {x.get('reason','')[:40]}")
else:
    p(f"[4] Trades: 非列表 {type(d)}")

# 5. Data freshness
try:
    c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    r = c.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()
    latest = str(r[0])
    dt = datetime.date.fromisoformat(latest)
    days = (datetime.date.today() - dt).days
    cnt = c.execute(f"SELECT COUNT(DISTINCT code) FROM stock_daily WHERE date='{latest}' AND close>0").fetchone()[0]
    p(f"[5a] Stock daily: latest={latest} ({days}d old) 当日{cnt}只")
    idx = c.execute("SELECT COUNT(*), MAX(date) FROM index_daily").fetchone()
    p(f"[5b] Index daily: {idx[0]} rows, latest={idx[1]}")
    c.close()
    c2 = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
    today = datetime.date.today().strftime("%Y-%m-%d")
    mb = c2.execute("SELECT COUNT(*), COUNT(DISTINCT code) FROM minute_bars WHERE timestamp LIKE ?", (today+"%",)).fetchone()
    p(f"[5c] Minute bars today({today}): {mb[0]} bars, {mb[1]} stocks")
    # 今日逐小时分布(排查盘中宕机)
    hourly = c2.execute("SELECT substr(timestamp,12,2), COUNT(*) FROM minute_bars WHERE timestamp LIKE ? GROUP BY substr(timestamp,12,2) ORDER BY 1", (today+"%",)).fetchall()
    p(f"    hourly: {dict(hourly)}")
    c2.close()
except Exception as e:
    p(f"[5] Data: 异常 {e}")
    traceback.print_exc()

# 6. Briefings
d = api("/api/briefing")
if "_error" in d:
    p(f"[6] Briefings: 请求失败 {d['_error']}")
else:
    p(f"[6] Briefings: morning={bool(d.get('morning'))} midday={bool(d.get('midday'))} evening={bool(d.get('evening'))}")

# 7. Portfolios
try:
    p1 = api("/api/portfolio?portfolio=main_paper")
    p2 = api("/api/portfolio?portfolio=portfolio_2")
    if "_error" not in p1:
        p(f"[7a] Hunter(main_paper): value={p1.get('total_value',0):.0f} ret={p1.get('return_pct',0):+.1f}% "
          f"pos={p1.get('num_positions',0)} source={p1.get('source','?')}")
    else:
        p(f"[7a] Hunter: 请求失败 {p1['_error']}")
    if "_error" not in p2:
        p(f"[7b] Validator(portfolio_2): value={p2.get('total_value',0):.0f} ret={p2.get('return_pct',0):+.1f}% "
          f"pos={p2.get('num_positions',0)} source={p2.get('source','?')}")
    else:
        p(f"[7b] Validator: 请求失败 {p2['_error']}")
except Exception as e:
    p(f"[7] Portfolio: 异常 {e}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
