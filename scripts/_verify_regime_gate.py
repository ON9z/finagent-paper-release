# -*- coding: utf-8 -*-
"""验证: get_current_regime 超级牛市闸门 + 语法。"""
import ast, sys
sys.path.insert(0, r"C:/Users/<USER>\finagent")
OUT = r"C:/Users/<USER>\finagent\scripts\_verify_regime_gate_out.txt"
L = []
def p(s=""):
    L.append(str(s))

for f in [r"C:/Users/<USER>\finagent\src\analysis\regime.py",
          r"C:/Users/<USER>\finagent\src\agent\trading_daemon.py"]:
    try:
        ast.parse(open(f, encoding="utf-8").read())
        p(f"语法OK: {f}")
    except SyntaxError as e:
        p(f"语法错误: {f} -> {e}")

try:
    from src.analysis.regime import get_current_regime
    r1 = get_current_regime()
    r2 = get_current_regime()
    p(f"\nget_current_regime() = {r1}")
    p(f"  缓存幂等(同一对象/同值): {r1 == r2}")
    p(f"  合法regime值: {r1 in ('STRONG_BULL','WEAK_BULL','RANGING','WEAK_BEAR','STRONG_BEAR')}")
    p(f"  超级牛市豁免触发 = {r1 == 'STRONG_BULL'}")
except Exception as e:
    import traceback
    p(f"\nget_current_regime FAILED: {e}")
    p(traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
