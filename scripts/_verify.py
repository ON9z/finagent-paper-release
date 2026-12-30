"""Comprehensive verification script for FinAgent optimization."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config_loader import get_config, get_data_dir, get_storage_path

PASS = 0
FAIL = 0


def check(label, actual, expected):
    global PASS, FAIL
    ok = actual == expected
    if ok:
        PASS += 1
        print(f"  [OK]    {label}")
    else:
        FAIL += 1
        print(f"  [FAIL]  {label}")
        print(f"          expected: {expected!r}")
        print(f"          got:      {actual!r}")


def check_contains(label, actual, substring):
    global PASS, FAIL
    ok = substring in str(actual)
    if ok:
        PASS += 1
        print(f"  [OK]    {label}")
    else:
        FAIL += 1
        print(f"  [FAIL]  {label}")
        print(f"          expected to contain: {substring!r}")
        print(f"          got:                 {actual!r}")


# ===== 1. Config resolution =====
print("=" * 55)
print("  1. ${data_root} variable resolution")
print("=" * 55)

cfg = get_config()

check("system.data_root", cfg.get("system.data_root"), "<EXCLUDED_DATA_ROOT>")
check("storage.database.market_db", cfg.get("storage.database.market_db"),
      "<EXCLUDED_DATA_ROOT>/database/market_data.db")
check("storage.database.memory_db", cfg.get("storage.database.memory_db"),
      "<EXCLUDED_DATA_ROOT>/database/agent_memory.db")
check("storage.database.minute_db", cfg.get("storage.database.minute_db"),
      "<EXCLUDED_DATA_ROOT>/minute_bars.db")
check("storage.cache.dir", cfg.get("storage.cache.dir"), "<EXCLUDED_DATA_ROOT>/cache")
check("storage.logs.dir", cfg.get("storage.logs.dir"), "<EXCLUDED_DATA_ROOT>/logs")
check("storage.briefings.dir", cfg.get("storage.briefings.dir"), "<EXCLUDED_DATA_ROOT>/briefings")
check("storage.models.dir", cfg.get("storage.models.dir"), "<EXCLUDED_DATA_ROOT>/models")
check("storage.cache.max_size_mb", cfg.get("storage.cache.max_size_mb"), 500)
check("storage.logs.max_files", cfg.get("storage.logs.max_files"), 10)
check("storage.logs.max_size_mb", cfg.get("storage.logs.max_size_mb"), 50)

# get_data_dir
dd = str(get_data_dir())
check_contains("get_data_dir() → <EXCLUDED_DATA_ROOT>", dd, "FinAgentData")

# get_storage_path
sp = str(get_storage_path("database.market_db"))
check_contains("get_storage_path('database.market_db')", sp, "FinAgentData")

# ===== 2. No hardcoded BaiduNetdiskDownload paths =====
print("\n" + "=" * 55)
print("  2. Zero hardcoded BaiduNetdiskDownload paths")
print("=" * 55)

import subprocess
result = subprocess.run(
    ["grep", "-r", "BaiduNetdiskDownload", "src/", "config/", "scripts/"],
    capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(Path(__file__).parent)
)
if result.stdout.strip():
    FAIL += 1
    print(f"  [FAIL]  Found leftover hardcoded paths:")
    for line in result.stdout.strip().split("\n")[:5]:
        print(f"          {line}")
else:
    PASS += 1
    print("  [OK]    No hardcoded BaiduNetdiskDownload in src/ config/ scripts/")

# ===== 3. Database integrity =====
print("\n" + "=" * 55)
print("  3. Database integrity check")
print("=" * 55)

import sqlite3

dbs = {
    "market_data.db": "<EXCLUDED_DATA_ROOT>/database/market_data.db",
    "agent_memory.db": "<EXCLUDED_DATA_ROOT>/database/agent_memory.db",
    "minute_bars.db": "<EXCLUDED_DATA_ROOT>/minute_bars.db",
    "ml_training.db": "<EXCLUDED_DATA_ROOT>/ml_training.db",
}

for name, path in dbs.items():
    p = Path(path)
    if not p.exists():
        FAIL += 1
        print(f"  [FAIL]  {name} — NOT FOUND at {path}")
        continue
    try:
        conn = sqlite3.connect(str(p))
        cur = conn.cursor()
        cur.execute("PRAGMA integrity_check")
        result = cur.fetchone()[0]
        if result == "ok":
            PASS += 1
            size_mb = p.stat().st_size / (1024 * 1024)
            print(f"  [OK]    {name}  ({size_mb:.1f} MB)  integrity: ok")
        else:
            FAIL += 1
            print(f"  [FAIL]  {name}  integrity: {result}")
        conn.close()
    except Exception as e:
        FAIL += 1
        print(f"  [FAIL]  {name}  error: {e}")

# ===== 4. Python imports =====
print("\n" + "=" * 55)
print("  4. All storage-aware modules importable")
print("=" * 55)

modules = [
    "src.utils.config_loader",
    "src.utils.cache",
    "src.utils.logging_config",
    "src.data.storage.database",
    "src.ml.data_pipeline",
    "src.ml.trainer",
    "src.ml.predictor",
]

for mod in modules:
    try:
        __import__(mod)
        PASS += 1
        print(f"  [OK]    {mod}")
    except Exception as e:
        FAIL += 1
        print(f"  [FAIL]  {mod}  → {e}")

# ===== Summary =====
print("\n" + "=" * 55)
total = PASS + FAIL
print(f"  TOTAL: {PASS}/{total} passed", end="")
if FAIL > 0:
    print(f", {FAIL} FAILED")
else:
    print(" — ALL GOOD")
print("=" * 55)

sys.exit(0 if FAIL == 0 else 1)
