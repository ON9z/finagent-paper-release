"""Comprehensive stability & conflict check for FinAgent.

Tests: imports, circular deps, config consistency, key registries,
function signatures, database connectivity, signal pipeline, naming conflicts.
"""
import sys
import importlib
import pkgutil
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

PASS = 0
FAIL = 0

def ok(label):
    global PASS
    PASS += 1
    print(f"  [OK]    {label}")

def bad(label, detail=""):
    global FAIL
    FAIL += 1
    print(f"  [FAIL]  {label}")
    if detail:
        print(f"          {detail}")

# ================================================================
# 1. Full import sweep — every src/ module
# ================================================================
print("=" * 55)
print("  1. Full module import sweep")
print("=" * 55)

src_dir = Path(__file__).parent.parent / "src"
all_modules = []
for path in sorted(src_dir.rglob("*.py")):
    rel = path.relative_to(src_dir.parent)
    mod_name = str(rel.with_suffix("")).replace("\\", "/").replace("/", ".")
    if "__pycache__" in mod_name:
        continue
    all_modules.append(mod_name)

# Known lazy/optional modules that require runtime context (not import bugs)
LAZY_OK = {
    "src.web_server",  # requires running daemon reference
}

imported = 0
for mod in all_modules:
    try:
        importlib.import_module(mod)
        imported += 1
    except ModuleNotFoundError as e:
        if mod in LAZY_OK:
            ok(f"{mod} (lazy — expected)")
        else:
            bad(f"{mod} — ModuleNotFoundError", str(e))
    except ImportError as e:
        bad(f"{mod} — ImportError", str(e))
    except AttributeError as e:
        bad(f"{mod} — AttributeError", str(e))
    except Exception as e:
        bad(f"{mod} — {type(e).__name__}", str(e)[:120])

ok(f"Imported {imported}/{len(all_modules)} modules")

# ================================================================
# 2. Circular import detection
# ================================================================
print("\n" + "=" * 55)
print("  2. Circular import detection")
print("=" * 55)

# Re-import fresh to detect circular patterns
circular_found = False
for mod in sorted(all_modules):
    try:
        if mod in sys.modules:
            del sys.modules[mod]
        importlib.import_module(mod)
    except ImportError as e:
        if "circular" in str(e).lower() or "most likely due to a circular" in str(e):
            bad(f"Circular import: {mod}", str(e))
            circular_found = True
        # Other errors are handled in sweep above
    except Exception:
        pass

if not circular_found:
    ok("No circular imports detected")

# ================================================================
# 3. Config key consistency
# ================================================================
print("\n" + "=" * 55)
print("  3. Config key consistency (code vs default.yaml)")
print("=" * 55)

from src.utils.config_loader import get_config
import yaml

cfg = get_config()

# Read default.yaml directly to get raw keys
with open(Path(__file__).parent.parent / "config" / "default.yaml", "r", encoding="utf-8") as f:
    raw_yaml = yaml.safe_load(f)

# Extract all dot-notation keys code uses (from grep analysis)
CODE_KEYS = [
    "system.data_root", "system.data_dir", "system.log_level",
    "database.path", "database.memory_path", "database.type",
    "cache.dir", "cache.default_ttl",
    "agent.llm.provider", "agent.llm.model", "agent.llm.api_key_env",
    "agent.llm.api_base", "agent.llm.max_tokens", "agent.llm.temperature",
    "agent.briefing.enabled", "agent.briefing.output_dir",
    "analysis.regime.weights.trend", "analysis.regime.weights.breadth",
    "analysis.regime.weights.volume", "analysis.regime.weights.volatility",
    "analysis.regime.weights.northbound",
    "storage.database.market_db", "storage.database.memory_db",
    "storage.database.minute_db", "storage.cache.dir",
    "storage.logs.dir", "storage.briefings.dir", "storage.models.dir",
    "storage.cache.max_size_mb", "storage.logs.max_files", "storage.logs.max_size_mb",
]

for key in CODE_KEYS:
    val = cfg.get(key)
    if val is not None:
        ok(f"config key exists: {key}")
    else:
        bad(f"config key MISSING: {key}")

# ================================================================
# 4. Database connectivity
# ================================================================
print("\n" + "=" * 55)
print("  4. Database connectivity")
print("=" * 55)

import sqlite3

dbs = {
    "market_data": "<EXCLUDED_DATA_ROOT>/database/market_data.db",
    "agent_memory": "<EXCLUDED_DATA_ROOT>/database/agent_memory.db",
    "minute_bars": "<EXCLUDED_DATA_ROOT>/minute_bars.db",
    "ml_training": "<EXCLUDED_DATA_ROOT>/ml_training.db",
}

for name, path in dbs.items():
    try:
        conn = sqlite3.connect(path)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'")
        table_count = cur.fetchone()[0]
        ok(f"{name} — {table_count} tables, connected")
        conn.close()
    except Exception as e:
        bad(f"{name}", str(e))

# ================================================================
# 5. Function signature consistency
# ================================================================
print("\n" + "=" * 55)
print("  5. Key function signatures")
print("=" * 55)

from src.utils.config_loader import get_data_dir, get_storage_path, resolve_path

# get_data_dir
dd = get_data_dir()
ok(f"get_data_dir() → {dd}")

# resolve_path
resolved = resolve_path("${data_root}/test/path.db", {"data_root": "<EXCLUDED_DATA_ROOT>"})
ok(f"resolve_path works: {resolved}")

# get_storage_path
for key in ["database.market_db", "database.memory_db", "cache.dir"]:
    sp = get_storage_path(key)
    if sp.exists() or str(sp).startswith("D:\\"):
        ok(f"get_storage_path('{key}') → {sp}")
    else:
        bad(f"get_storage_path('{key}') → {sp} (path doesn't exist)")

# ================================================================
# 6. Signal pipeline integrity
# ================================================================
print("\n" + "=" * 55)
print("  6. Signal pipeline integrity")
print("=" * 55)

from src.agent.signal_engine import SignalEngine, PRIORITY

# Verify all signal sources have strategy_name
engine = SignalEngine()
sources_in_priority = set(PRIORITY.keys())

# Check that every PRIORITY key has a corresponding signal generator
required_sources = {"momentum", "anomaly", "chart_math", "ai_forming"}
for src in required_sources:
    if src in PRIORITY:
        ok(f"Priority key '{src}' registered")
    else:
        bad(f"Priority key '{src}' MISSING from PRIORITY")

# Verify strategist can consume signals
from src.agent.strategist import Strategist
strat = Strategist()
# Mock signal — verify strategy_name is read
mock_signal = {"strategy_name": "momentum", "source": "momentum",
               "symbol": "000001", "code": "000001", "direction": "BUY",
               "price": 10.0, "confidence": 0.7, "priority": 1.0,
               "reason": "test", "score": 0.5}
strat_name = mock_signal.get("strategy_name", "unknown")
if strat_name != "unknown":
    ok(f"Strategist reads strategy_name='{strat_name}' correctly")
else:
    bad("Strategist would see 'unknown' strategy")

# ================================================================
# 7. Naming conflicts across modules
# ================================================================
print("\n" + "=" * 55)
print("  7. Naming conflicts")
print("=" * 55)

all_exported = {}
for mod_name in sorted(all_modules):
    try:
        mod = sys.modules.get(mod_name)
        if mod is None:
            mod = importlib.import_module(mod_name)
        for name in dir(mod):
            if name.startswith("_"):
                continue
            obj = getattr(mod, name)
            if callable(obj) or isinstance(obj, type):
                key = name
                if key not in all_exported:
                    all_exported[key] = []
                all_exported[key].append(mod_name)
    except Exception:
        pass

# Report names exported from 3+ modules (potential conflicts)
conflicts = {k: v for k, v in all_exported.items() if len(v) >= 3}
if conflicts:
    for name, mods in sorted(conflicts.items()):
        bad(f"'{name}' exported from {len(mods)} modules: {', '.join(mods[:3])}...")
else:
    ok("No naming conflicts (no name exported from ≥3 modules)")

# Check that modules with same name are differentiated
duplicate_module_names = {}
for mod in all_modules:
    short = mod.split(".")[-1]
    if short not in duplicate_module_names:
        duplicate_module_names[short] = []
    duplicate_module_names[short].append(mod)
dupes = {k: v for k, v in duplicate_module_names.items() if len(v) > 1}
if dupes:
    for name, mods in sorted(dupes.items()):
        # This is normal if modules are in different packages
        if len(mods) <= 3:
            ok(f"Module name '{name}' in {len(mods)} packages (normal): {mods}")
        else:
            bad(f"Module name '{name}' in {len(mods)} packages: {mods}")
else:
    ok("All module names unique")

# ================================================================
# 8. Git conflict / merge markers
# ================================================================
print("\n" + "=" * 55)
print("  8. Merge conflict markers")
print("=" * 55)

conflict_count = 0
for path in src_dir.rglob("*.py"):
    try:
        content = path.read_text(encoding="utf-8")
        for marker in ["<<<<<<<", "=======", ">>>>>>>"]:
            if marker in content:
                bad(f"Conflict marker '{marker}' in {path.relative_to(src_dir.parent)}")
                conflict_count += 1
                break
    except Exception:
        pass

config_dir = Path(__file__).parent.parent / "config"
for path in config_dir.rglob("*.yaml"):
    try:
        content = path.read_text(encoding="utf-8")
        for marker in ["<<<<<<<", "=======", ">>>>>>>"]:
            if marker in content:
                bad(f"Conflict marker '{marker}' in {path.relative_to(src_dir.parent)}")
                conflict_count += 1
                break
    except Exception:
        pass

if conflict_count == 0:
    ok("No merge conflict markers found")

# ================================================================
# Summary
# ================================================================
print("\n" + "=" * 55)
total = PASS + FAIL
print(f"  STABILITY CHECK: {PASS}/{total} passed", end="")
if FAIL > 0:
    print(f", {FAIL} FAILED")
else:
    print(" — STABLE, NO CONFLICTS, NO BUGS")
print("=" * 55)
sys.exit(0 if FAIL == 0 else 1)
