"""检查双账户无买入的原因。"""
import sqlite3, urllib.request, json
from datetime import datetime, time, date

print(f"=== 无买入原因检查 {datetime.now().strftime('%H:%M:%S')} ===\n")

# 1. 守护进程 + 时间窗口
try:
    d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/daemon', timeout=5).read())
    print(f"[守护进程] status={d['status']} trades={d.get('trades_today',0)} signals={d.get('signals_today',0)} mode={d.get('hunter_mode','?')}")
except Exception as e:
    print(f"[守护进程] ❌ {e}")

now = datetime.now().time()
print(f"[当前时间] {now}")
# 防守模式时间窗口
print(f"[交易窗口] 防守模式: 09:30-10:00 + 14:30-15:00")
in_window = (time(9,30) <= now <= time(10,0)) or (time(14,30) <= now <= time(15,0))
print(f"[窗口判断] {'✅ 在窗口内' if in_window else '❌ 空窗期(13:00-14:30防守模式不交易)'}")

# 2. 双账户资金和持仓
print(f"\n[双账户状态]")
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
for pn, label, cap, maxp in [("main_paper","猎豹",50000,5),("portfolio_2","鳄鱼",500000,8)]:
    pf = c.execute("SELECT id, cash, initial_capital FROM sim_portfolios WHERE name=?", (pn,)).fetchone()
    if pf:
        pos = c.execute("SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pf[0],)).fetchone()[0]
        print(f"  {label}: 现金{pf[1]:,.0f} 持仓{pos}/{maxp} 总资产≈{pf[1]:,.0f}")
        # 今日买入
        buys = c.execute("SELECT COUNT(*) FROM sim_trades t JOIN sim_orders o ON t.order_id=o.id WHERE t.portfolio_id=? AND t.direction='BUY' AND t.executed_at LIKE '2026-08-13%'", (pf[0],)).fetchone()[0]
        print(f"    今日买入: {buys} 笔")
c.close()

# 3. 今日交易时间分布
print(f"\n[今日交易时间分布]")
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
trades = c.execute("SELECT executed_at, direction FROM sim_trades WHERE executed_at LIKE '2026-08-13%' ORDER BY executed_at").fetchall()
for t, d in trades:
    print(f"  {t[11:19]} {d}")
c.close()

# 4. 信号情况
print(f"\n[信号分析]")
try:
    d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/memories', timeout=5).read())
    signals = [m for m in d if 'signal' in m.get('content','').lower() or 'BUY' in m.get('content','')]
    if signals:
        for s in signals[:5]:
            print(f"  {s['content'][:120]}")
    else:
        print(f"  今日无信号记忆")
except Exception as e:
    print(f"  {e}")

print(f"\n=== 结论 ===")
