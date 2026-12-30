"""诊断信号过滤: 用当前行情跑信号生成+分级, 看是过滤过严还是市场无信号。"""
import sys; sys.path.insert(0, ".")
from src.data.sources.sina_client import SinaClient
from src.agent.trading_daemon import TradingDaemon
from src.agent.hunter_strategy import HunterStrategy

print("=== 信号过滤诊断 ===\n")

# 1. 拉取当前行情(活跃池)
sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
hs = HunterStrategy()
pool = hs.build_activity_pool(0)
print(f"活性池: {len(pool)} 只")
if not pool:
    pool = ["000001","600519","000858","300750","601318","600036","000333","002415",
            "601012","603259","300059","688981","600276","601888","002594","300015",
            "000568","600887","300124","600030","000063","002230","601398","600900",
            "000725","300274","600585","000338","002142","601857"]
print(f"实际拉取: {len(pool)} 只")

quotes = sc.get_stock_quotes(pool[:60])
if quotes is None or len(quotes) == 0:
    print("❌ 无法获取行情")
    sys.exit(1)
print(f"行情: {len(quotes)} 只\n")

# 2. 信号生成
daemon = TradingDaemon()
regime = "WEAK_BULL"
signals = daemon._scan_signals(quotes, regime, "normal_trading")
print(f"=== _scan_signals 生成 {len(signals)} 个信号 ===")
for s in signals:
    print(f"  {s['direction']} {s['symbol']} conf={s.get('confidence',0):.2f} | {s.get('reason','')[:40]}")

# 3. 信号分级
print(f"\n=== _grade_signals 分级 ===")
graded = daemon._grade_signals(signals)
print(f"A级信号: {len(graded)} 个")
for s in graded:
    print(f"  {s['direction']} {s['symbol']} conf={s.get('confidence',0):.2f} grade={s.get('grade','?')}")

# 4. 置信度分布
print(f"\n=== 置信度分布 ===")
confs = [s.get('confidence', 0) for s in signals]
if confs:
    print(f"  最高: {max(confs):.2f}, 最低: {min(confs):.2f}, 平均: {sum(confs)/len(confs):.2f}")
    above_07 = sum(1 for c in confs if c >= 0.7)
    between_05_07 = sum(1 for c in confs if 0.5 <= c < 0.7)
    below_05 = sum(1 for c in confs if c < 0.5)
    print(f"  ≥0.7(A级门槛): {above_07} 个")
    print(f"  0.5-0.7(B级): {between_05_07} 个")
    print(f"  <0.5(C级丢弃): {below_05} 个")

# 5. 市场涨跌结构
print(f"\n=== 市场涨跌结构 ===")
changes = [float(r.change_pct) for r in quotes.itertuples() if r.change_pct is not None]
if changes:
    up = sum(1 for c in changes if c > 0)
    down = sum(1 for c in changes if c < 0)
    big_up = sum(1 for c in changes if c > 1.0)
    big_down = sum(1 for c in changes if c < -1.0)
    print(f"  上涨: {up}, 下跌: {down}")
    print(f"  涨超1%: {big_up}, 跌超1%: {big_down}")
    print(f"  平均涨跌: {sum(changes)/len(changes):+.2f}%")
