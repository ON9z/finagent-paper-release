# -*- coding: utf-8 -*-
"""验证: limit_up 模块 + trading_daemon 语法 + 昨日涨停集合。"""
import ast, sys

OUT = r"C:/Users/<USER>\finagent\scripts\_verify_limitup_out.txt"
L = []
def p(s=""):
    L.append(str(s))

# 1. 语法检查
for f in [r"C:/Users/<USER>\finagent\src\analysis\limit_up.py",
          r"C:/Users/<USER>\finagent\src\agent\trading_daemon.py"]:
    try:
        ast.parse(open(f, encoding="utf-8").read())
        p(f"语法OK: {f}")
    except SyntaxError as e:
        p(f"语法错误: {f} -> {e}")

# 2. 功能验证
sys.path.insert(0, r"C:/Users/<USER>\finagent")
from src.analysis.limit_up import limit_pct, is_limit_up, get_prev_day_limitup_set

p("\nlimit_pct:")
for code in ["600000", "300750", "688981", "830001", "000001"]:
    p(f"  {code} -> {limit_pct(code)}%")
p(f"  ST(600000, is_st=1) -> {limit_pct('600000', 1)}%")

p("\nis_limit_up:")
p(f"  600000 chg=10.02 -> {is_limit_up('600000', 0, 10.02)}")
p(f"  600000 chg=9.7  -> {is_limit_up('600000', 0, 9.7)}")
p(f"  600000 chg=5.0  -> {is_limit_up('600000', 0, 5.0)}")
p(f"  300750 chg=19.8 -> {is_limit_up('300750', 0, 19.8)}")
p(f"  ST 600000 chg=4.9 -> {is_limit_up('600000', 1, 4.9)}")

# 3. 昨日涨停集合
s = get_prev_day_limitup_set()
p(f"\n昨日涨停集合大小: {len(s)}")
p(f"  样本: {sorted(list(s))[:20]}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
