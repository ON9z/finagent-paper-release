"""#242 双岔口乘数冒烟测试 — 纯函数逻辑 + import 无错。不碰网络/执行账本。"""
import sys, os
sys.path.insert(0, r"C:/Users/<USER>\finagent")

fails = []

def check(name, got, want, tol=1e-9):
    ok = abs(got - want) < tol
    print(f"  [{'OK' if ok else 'FAIL'}] {name}: got={got!r} want={want!r}")
    if not ok:
        fails.append(name)

# 1. import 无错
from src.data.macro import _overseas_score, MacroMonitor
from src.data.policy_position import _net_to_mult, _qualify, get_policy_multiplier
print("import OK")

# 2. 双向乘数公式 (宏观)
def bidir(c):
    if c <= 0.5:
        return 0.5 + c
    return 1.0 + 0.2 * (c - 0.5)
def bidir_clamped(c):
    return round(max(0.5, min(1.10, bidir(c))), 2)
print("\n双向乘数:")
for c, want in [(0.0, 0.50), (0.25, 0.75), (0.5, 1.00), (0.75, 1.05), (1.0, 1.10)]:
    check(f"bidir(c={c})", bidir_clamped(c), want)

# 3. 政策净额 → 乘数
print("\nnet → mult:")
for net, want in [(-6, 0.70), (-5, 0.70), (-1, 0.85), (0, 1.00), (3, 1.05), (5, 1.10), (8, 1.10)]:
    check(f"net_to_mult({net})", _net_to_mult(net), want)

# 4. 政策高精度门
print("\n政策门:")
check("qualify 降准", _qualify({"department":"央行","category":"monetary","impact_score":5.0}, "央行宣布降准0.5个百分点"), True)
check("qualify 非核心部委", _qualify({"department":"工信部","category":"monetary","impact_score":5.0}, "央行宣布降准0.5个百分点"), False)
check("qualify 非货币财政", _qualify({"department":"央行","category":"industrial","impact_score":5.0}, "央行宣布降准0.5个百分点"), False)
check("qualify 弱影响", _qualify({"department":"央行","category":"monetary","impact_score":2.0}, "央行宣布降准0.5个百分点"), False)
check("qualify 无动作词(软文)", _qualify({"department":"央行","category":"monetary","impact_score":5.0}, "央行研究货币政策"), False)
check("qualify 外资可转债噪声(美联储加息)", _qualify({"department":"央行","category":"monetary","impact_score":-5.0}, "美联储加息预期升温"), False)
check("qualify 欧洲央行加息", _qualify({"department":"央行","category":"monetary","impact_score":-5.0}, "欧洲央行宣布加息25基点"), False)
check("qualify 央行降息(中国)", _qualify({"department":"央行","category":"monetary","impact_score":5.0}, "央行宣布下调基准利率降息"), True)
check("qualify 美联储降息", _qualify({"department":"央行","category":"monetary","impact_score":5.0}, "美联储降息50基点"), False)
check("qualify 逆回购分析软文", _qualify({"department":"央行","category":"monetary","impact_score":5.0}, "连续四天 央行隔夜逆回购如何精准疏堵？"), False)

# 5. 按账户减半幅压缩
print("\n账户分幅:")
def compress(m, hunter):
    return 1.0 + (m - 1.0) * 0.5 if hunter else m
check("猎豹 macro 0.5→0.75", compress(0.5, True), 0.75)
check("猎豹 macro 1.10→1.05", compress(1.10, True), 1.05)
check("猎豹 policy 0.70→0.85", compress(0.70, True), 0.85)
check("鳄鱼 macro 1.10→1.10", compress(1.10, False), 1.10)

# 6. 组合 clamp
print("\n组合 clamp [0.35,1.15]:")
def news(m, p):
    return max(0.35, min(1.15, m * p))
check("macro0.5×policy0.7", news(0.5, 0.7), 0.35)
check("macro1.10×policy1.10", news(1.10, 1.10), 1.15)
check("macro1.0×policy1.0", news(1.0, 1.0), 1.0)

print("\n" + ("=== ALL PASS ===" if not fails else f"=== {len(fails)} FAIL: {fails} ==="))
sys.exit(1 if fails else 0)
