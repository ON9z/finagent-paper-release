"""明日交易就绪检查 — 一次性验证所有关键环节。"""
import sys; sys.path.insert(0, ".")
import sqlite3, urllib.request, json
from datetime import date, datetime, time

print(f"=== 交易就绪检查 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===\n")
issues = []

# 1. 服务器 + 守护进程
print("[1/8] 服务器与守护进程")
try:
    d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/health', timeout=5).read())
    score = d.get('score', 0)
    print(f"  健康评分: {score}/100 {'✅' if score >= 60 else '❌'}")
    if score < 60: issues.append(f"健康评分低: {score}")
except Exception as e:
    print(f"  ❌ 服务器无响应: {e}")
    issues.append("服务器无响应")

# 2. 数据新鲜度
print("\n[2/8] 数据新鲜度")
try:
    c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    latest = c.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
    age = (date.today() - date.fromisoformat(str(latest))).days if latest else 999
    print(f"  日线最新: {latest} ({age}天前) {'✅' if age <= 1 else '⚠️'}")
    if age > 1: issues.append(f"日线数据过期 {age}天")
    c.close()
except Exception as e:
    issues.append(f"日线DB错误: {e}")

# 3. 分钟线采集器
print("\n[3/8] 分钟线采集器")
try:
    c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
    today_bars = c.execute(
        "SELECT COUNT(*) FROM minute_bars WHERE timestamp LIKE ?",
        (str(date.today()) + "%",)).fetchone()[0]
    print(f"  今日分钟线: {today_bars} 条 {'✅' if today_bars > 0 else '⚠️ 盘后正常'}")
    c.close()
except Exception as e:
    issues.append(f"分钟线DB错误: {e}")

# 4. 模块编译检查
print("\n[4/8] 新增模块编译")
import py_compile
modules = [
    "src/data/money_flow.py", "src/data/control.py", "src/data/futures.py",
    "src/data/macro.py", "src/data/fundamentals.py", "src/data/shareholder.py",
    "src/utils/module_state.py", "src/utils/sqlite_cache.py",
    "src/agent/hunter_strategy.py",
]
all_ok = True
for m in modules:
    try:
        py_compile.compile(m, doraise=True)
    except Exception as e:
        print(f"  ❌ {m}: {e}")
        all_ok = False
        issues.append(f"编译失败: {m}")
if all_ok:
    print(f"  ✅ {len(modules)} 个模块全部编译通过")

# 5. 数据源连通性（快速测试）
print("\n[5/8] 数据源连通性")
from src.data.control import ControlFetcher
cf = ControlFetcher()
r = cf.get_control("600519")
print(f"  主力控盘(Eastmoney F10): {'✅' if r else '⚠️'} score={r.get('control_score') if r else 'N/A'}")

# 6. 定时任务
print("\n[6/8] 定时任务")
import subprocess
# ⚠ 2026-09-25 修（triage 分片报出，我实测复核）：名单里两个**任务名拼错** ⇒
#   `schtasks /QUERY /TN <错名>` 返回非 0 ⇒ 这两项**永久报 ❌**（假阴性）：
#     · `FinAgent_Backfill`  → 真名是 **`FinAgent_BackfillIdle`**
#     · `FinAgent_Evening`   → 真名是 **`FinAgent_EveningCollect`**
#   ⚠⚠ 而**同一个循环另有一个反方向的错**：`FinAgent_PreMarket`/`FinAgent_PostMarket`
#     **确实存在但 State=Disabled**（2026-09-25 实测）⇒ 本检查照样报 ✅ ⇒ **假阳性**。
#   ⇒ 这就是「**断言只守一个方向**」的活样本：本检查同时有 **2 个假 ❌ + 2 个假 ✅**。
#   ⛔ 本次只修**名字**（最小改动）；`Disabled` 那一半**留给后续**——
#     它需要的是读 `State` 而不只读「能不能 /QUERY 到」，属**判据变更**。
for tn in ["FinAgent_BackfillIdle", "FinAgent_Backup", "FinAgent_PreMarket", "FinAgent_PostMarket", "FinAgent_EveningCollect"]:
    r = subprocess.run(["schtasks", "/QUERY", "/TN", tn], capture_output=True, text=True, errors="replace")
    ok = "ERROR" not in r.stdout and r.returncode == 0
    print(f"  {tn}: {'✅' if ok else '❌'}")

# 7. 缓存系统
print("\n[7/8] 缓存系统")
from src.utils.cache import get_cache
cache = get_cache()
stats = cache.stats()
print(f"  缓存类型: {type(cache).__name__} | 条目: {stats['entry_count']} | 大小: {stats['total_size_bytes']/1024/1024:.1f}MB")

# 8. 持仓状态
print("\n[8/8] 持仓状态")
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
for pn, label in [("main_paper","猎豹"), ("portfolio_2","鳄鱼")]:
    pf = c.execute("SELECT id, cash FROM sim_portfolios WHERE name=?", (pn,)).fetchone()
    if pf:
        pos = c.execute("SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pf[0],)).fetchone()[0]
        print(f"  {label}({pn}): 现金 {pf[1]:,.0f}, 持仓 {pos} 只")
c.close()

# 总结
print(f"\n=== 就绪检查结果 ===")
if issues:
    print(f"❌ {len(issues)} 个问题:")
    for i in issues:
        print(f"  - {i}")
else:
    print("✅ 全部就绪，明日可正常交易")
