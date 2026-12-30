"""今日(8/13)全维度检查: 交易/信号/决策/分析/数据。"""
import sqlite3, urllib.request, json
from datetime import datetime, date

today = str(date.today())
print(f"=== 今日全维度检查 {datetime.now().strftime('%H:%M:%S')} ===\n")

# 1. 服务器 + 守护进程
try:
    d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/daemon', timeout=5).read())
    print(f"[守护进程] status={d['status']} trades={d.get('trades_today',0)} signals={d.get('signals_today',0)} mode={d.get('hunter_mode','?')}")
    print(f"  safe={d.get('safe_mode')} panic={d.get('panic_mode')} margin={d.get('margin_change_5d','?')} overnight={d.get('overnight_sentiment','?')}")
except Exception as e:
    print(f"[守护进程] ❌ {e}")

# 2. 今日交易
print(f"\n[今日交易]")
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
trades = c.execute("""
    SELECT t.direction, t.symbol, t.quantity, t.price, t.executed_at, p.name, o.notes
    FROM sim_trades t JOIN sim_portfolios p ON t.portfolio_id = p.id
    JOIN sim_orders o ON t.order_id = o.id
    WHERE t.executed_at LIKE ?
    ORDER BY t.executed_at
""", (today + "%",)).fetchall()
print(f"  共 {len(trades)} 笔")
for t in trades:
    print(f"  {t[4][11:19]} {t[5][:3]} {t[0]} {t[1]} qty={int(t[2])} @ {t[3]:.2f} | {(t[6] or '')[:50]}")
c.close()

# 3. 决策记忆
print(f"\n[决策记录]")
c = sqlite3.connect(r"C:/Users/<USER>\finagent\agent_memory.db")
mem = c.execute("""
    SELECT category, substr(content,1,100), importance FROM agent_memories
    WHERE date=? ORDER BY importance DESC LIMIT 10
""", (today,)).fetchall()
if mem:
    for m in mem:
        print(f"  [{m[0]}] imp={m[2]:.1f} {m[1]}")
else:
    print(f"  今日无持久化记忆(可能未到15:05盘后流水线)")
c.close()

# 4. 简报
print(f"\n[简报]")
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
brief = c.execute("SELECT llm_model, generated_at FROM daily_briefings WHERE date=? ORDER BY generated_at", (today,)).fetchall()
if brief:
    for b in brief:
        print(f"  {b[1][11:19]} {b[0]}")
else:
    print(f"  今日无简报")
c.close()

# 5. 数据源状态
print(f"\n[数据源]")
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
for tname, label in [("northbound_flow","北向"),("margin_trading","融资"),("money_flow_daily","资金流")]:
    r = c.execute(f"SELECT COUNT(*), MAX(date) FROM {tname}").fetchone()
    print(f"  {label}: {r[0]} 行, 最新 {r[1] or '空'}")
c.close()

# 6. 持仓状态
print(f"\n[持仓]")
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
for pn, label in [("main_paper","猎豹"),("portfolio_2","鳄鱼")]:
    pf = c.execute("SELECT id, cash FROM sim_portfolios WHERE name=?", (pn,)).fetchone()
    if pf:
        pos = c.execute("SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pf[0],)).fetchone()[0]
        print(f"  {label}: 现金{pf[1]:,.0f} 持仓{pos}只")
c.close()

print(f"\n=== 检查完成 ===")
