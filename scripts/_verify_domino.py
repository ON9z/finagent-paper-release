# -*- coding: utf-8 -*-
"""多米诺检查: daemon 完整导入 + 过滤器逻辑静态审查。"""
import sys
sys.path.insert(0, r"C:/Users/<USER>\finagent")
OUT = r"C:/Users/<USER>\finagent\scripts\_verify_domino_out.txt"
L = []
def p(s=""):
    L.append(str(s))

# 1. 完整导入 daemon(捕获 import 期错误)
try:
    import src.agent.trading_daemon as td
    p("import trading_daemon OK")
    p(f"  TradingDaemon 类存在: {hasattr(td, 'TradingDaemon')}")
except Exception as e:
    import traceback
    p(f"import trading_daemon FAILED: {e}")
    p(traceback.format_exc())

# 2. 静态审查: 过滤器是否只作用于 BUY + main_paper(外盘)
src = open(r"C:/Users/<USER>\finagent\src\agent\trading_daemon.py", encoding="utf-8").read()
p("\n静态审查:")
has_buy = ('direction' in src) and ('"BUY"' in src)
has_main = 'portfolio_name == "main_paper"' in src
has_thr = '_ov <= -0.5' in src
p(f"  涨停次日不追过滤条件含 direction==BUY: {has_buy}")
p(f"  外盘闸门含 portfolio_name==main_paper: {has_main}")
p(f"  外盘阈值 <= -0.5: {has_thr}")

# 3. 确认过滤器是只读(无 INSERT/UPDATE/DELETE 在新增代码块)
import re
seg = src.split("涨停次日不追")[1].split("if not signals:")[0] if "涨停次日不追" in src else ""
if seg:
    has_write = re.search(r"(INSERT|UPDATE|DELETE|\.execute\(|place_order)", seg)
    p(f"  涨停次日不追代码块含写操作: {bool(has_write)}")
else:
    p("  (未找到代码块)")

# 4. limit_up 缓存键类型
from src.analysis.limit_up import get_prev_day_limitup_set
s1 = get_prev_day_limitup_set()
s2 = get_prev_day_limitup_set()
p(f"\n缓存幂等: 两次调用返回同一集合 = {s1 is s2}, 大小={len(s1)}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
