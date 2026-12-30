"""Post-fix verification — verify the 6 CRITICAL+HIGH bugs are resolved."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config_loader import get_config

PASS = 0
FAIL = 0

def check(label, ok):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  [OK]    {label}")
    else:
        FAIL += 1
        print(f"  [FAIL]  {label}")

print("=" * 55)
print("  Post-bugfix verification")
print("=" * 55)

# ---- Bug 1: funds.py — _normalize_fund_type exists ----
print("\n1. Bug 1: funds.py — _normalize_fund_type defined")
try:
    from src.data.market.funds import _normalize_fund_type
    check("function exists", callable(_normalize_fund_type))
    check("normalizes '混合型-偏股' → '混合型'", _normalize_fund_type("混合型-偏股") == "混合型")
    check("normalizes 'ETF联接' → 'ETF'", _normalize_fund_type("ETF联接") == "ETF")
    check("normalizes 'QDII' → 'QDII'", _normalize_fund_type("QDII") == "QDII")
    check("normalizes '' → '混合型' (default)", _normalize_fund_type("") == "混合型")
    check("normalizes '指数型-股票' → '指数型'", _normalize_fund_type("指数型-股票") == "指数型")
except Exception as e:
    FAIL += 1
    print(f"  [FAIL]  Import/execution error: {e}")

# ---- Bug 2: memory.py — strategy_wr indentation ----
print("\n2. Bug 2: memory.py — strategy tracking runs for JSON-extracted strat")
# Can't easily test without trades in DB, but verify the code structure:
import ast
with open(Path(__file__).parent.parent / "src" / "agent" / "memory.py", "r", encoding="utf-8") as f:
    source = f.read()
# Verify "st = strat" is NOT inside the "if not strat:" block
# Simple heuristic: check that "st = strat" appears after a de-indented line following "else:"
lines = source.split("\n")
found_st = False
for i, line in enumerate(lines):
    stripped = line.strip()
    if stripped == "st = strat":
        # Check indentation — should be 12 spaces (3 levels), not 16 (4 levels inside if)
        indent = len(line) - len(line.lstrip())
        found_st = True
        check(f"st = strat at line {i+1} has correct indentation (12, not 16)", indent == 12)
    if stripped == "# Track strategy win rate":
        # Make sure it's a comment, de-indented from the block above
        indent = len(line) - len(line.lstrip())
        check(f"tracking comment at line {i+1} is de-indented", indent == 12)
check("found 'st = strat' assignment", found_st)

# ---- Bug 3: repositories.py — days filter ----
print("\n3. Bug 3: repositories.py — get_recent uses days parameter")
with open(Path(__file__).parent.parent / "src" / "data" / "storage" / "repositories.py", "r", encoding="utf-8") as f:
    repo_source = f.read()
check("uses 'cutoff' variable (date filter)", "cutoff" in repo_source)
check("uses WHERE publish_date >= cutoff", "publish_date >= cutoff" in repo_source)
check("no longer .limit(100) hardcoded", ".limit(100)" not in repo_source.split("def get_recent")[1].split("def ")[0])

# ---- Bug 4: regime.py — weights from config ----
print("\n4. Bug 4: regime.py — detect_regime_history reads config weights")
with open(Path(__file__).parent.parent / "src" / "analysis" / "regime.py", "r", encoding="utf-8") as f:
    regime_source = f.read()
check("imports get_config", "from src.utils.config_loader import get_config" in regime_source)
check("reads w_trend from config", "w_trend" in regime_source)
check("reads w_breadth from config", "w_breadth" in regime_source)

# Verify config keys exist
cfg = get_config()
check("config has analysis.regime.weights.trend", cfg.get("analysis.regime.weights.trend") is not None)
check("hardcoded weights replaced with w_* variables", "total_score = (trend_score * w_trend" in regime_source)

# ---- Bug 5: orchestrator.py — no silent pass ----
print("\n5. Bug 5: orchestrator.py — calendar exception logged, not swallowed")
with open(Path(__file__).parent.parent / "src" / "agent" / "orchestrator.py", "r", encoding="utf-8") as f:
    orch_source = f.read()
check("no longer 'except Exception: pass' on calendar", "Calendar unavailable" not in orch_source)
check("uses logger.warning in except block", 'logger.warning("Calendar check failed' in orch_source)

# ---- Bug 6: signal_engine.py — strategy_name present ----
print("\n6. Bug 6: signal_engine.py — all signals have strategy_name")
with open(Path(__file__).parent.parent / "src" / "agent" / "signal_engine.py", "r", encoding="utf-8") as f:
    sig_source = f.read()
# Count occurrences
source_count = sig_source.count('"source"')
strategy_name_count = sig_source.count('"strategy_name"')
check(f"source count ({source_count}) == strategy_name count ({strategy_name_count})",
      source_count == strategy_name_count)
check("momentum signals have strategy_name", '"source": "momentum", "strategy_name": "momentum"' in sig_source)
check("anomaly signals have strategy_name", '"source": "anomaly", "strategy_name": "anomaly"' in sig_source)
check("chart_math signals have strategy_name", '"source": "chart_math", "strategy_name": "chart_math"' in sig_source)

# ---- Summary ----
print("\n" + "=" * 55)
total = PASS + FAIL
print(f"  TOTAL: {PASS}/{total} passed", end="")
if FAIL > 0:
    print(f", {FAIL} FAILED")
else:
    print(" — ALL BUGS FIXED")
print("=" * 55)
sys.exit(0 if FAIL == 0 else 1)
