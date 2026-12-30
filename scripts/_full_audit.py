"""End-to-end agent system audit — models, engines, trading, strategies, conflicts."""
import sys, os, json, sqlite3, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

P, F = 0, 0
def ok(msg): global P; P+=1; print(f"  [OK]    {msg}")
def bad(msg): global F; F+=1; print(f"  [FAIL]  {msg}")

print("="*60)
print("  FinAgent Full System Audit")
print(f"  {time.strftime('%Y-%m-%d %H:%M:%S')}")
print("="*60)

# ═══════════════════════════════════════════════════════
# 1. MODELS
# ═══════════════════════════════════════════════════════
print("\n1. MODELS")
mdir = Path("<EXCLUDED_DATA_ROOT>/models")
for f in sorted(mdir.glob("ml_model_*.pt")):
    meta_f = str(f).replace(".pt", ".meta.json")
    sz = f.stat().st_size/1024
    if os.path.exists(meta_f):
        m = json.load(open(meta_f))
        acc = m.get("test_acc", 0)
        name = m.get("type", f.stem)
        if acc > 0.50: ok(f"{name}: test_acc={acc:.3f} ({sz:.0f}KB)")
        else: bad(f"{name}: test_acc={acc:.3f} — below 50%")

# ═══════════════════════════════════════════════════════
# 2. DATABASE INTEGRITY
# ═══════════════════════════════════════════════════════
print("\n2. DATABASES")
for name, path in [
    ("market_data", "<EXCLUDED_DATA_ROOT>/database/market_data.db"),
    ("agent_memory", "<EXCLUDED_DATA_ROOT>/database/agent_memory.db"),
    ("minute_bars", "<EXCLUDED_DATA_ROOT>/minute_bars.db"),
    ("ml_training", "<EXCLUDED_DATA_ROOT>/ml_training.db"),
]:
    if not os.path.exists(path):
        bad(f"{name} — NOT FOUND"); continue
    try:
        conn = sqlite3.connect(path)
        r = conn.execute("PRAGMA integrity_check").fetchone()[0]
        conn.close()
        if r == "ok": ok(f"{name}: integrity ok")
        else: bad(f"{name}: integrity={r}")
    except Exception as e:
        bad(f"{name}: {e}")

# ═══════════════════════════════════════════════════════
# 3. ENGINE IMPORTS + INSTANTIATION
# ═══════════════════════════════════════════════════════
print("\n3. ENGINES")
engines = [
    ("RadarEngine", "src.agent.radar_engine"),
    ("FrequencyEngine", "src.agent.frequency_engine"),
    ("SignalEngine", "src.agent.signal_engine"),
    ("Strategist", "src.agent.strategist"),
    ("TimingEngine", "src.agent.timing_engine"),
    ("IntelligentSellDecider", "src.agent.intelligent_sell"),
    ("MarketAdaptive", "src.agent.market_adaptive"),
    ("RiskManager", "src.agent.risk_manager"),
    ("MinuteBarCollector", "src.ml.minute_collector"),
    ("MLPredictor", "src.ml.predictor"),
    ("ModelTrainer", "src.ml.trainer"),
    ("GlobalState", "src.utils.global_state"),
]
for name, mod_path in engines:
    try:
        mod = __import__(mod_path, fromlist=[name])
        cls = getattr(mod, name, None)
        if cls:
            ok(f"{name}: importable")
        else:
            bad(f"{name}: class not found in {mod_path}")
    except Exception as e:
        bad(f"{name}: {e}")

# ═══════════════════════════════════════════════════════
# 4. KEY FUNCTIONS
# ═══════════════════════════════════════════════════════
print("\n4. KEY FUNCTIONS")
funcs = [
    ("get_data_dir", "src.utils.config_loader"),
    ("get_storage_path", "src.utils.config_loader"),
    ("resolve_path", "src.utils.config_loader"),
    ("get_config", "src.utils.config_loader"),
    ("_apply_crocodile_filter", "src.agent.trading_daemon"),
    ("_get_stop_loss_pct", "src.agent.trading_daemon"),
    ("_get_take_profit_pct", "src.agent.trading_daemon"),
    ("global_state", "src.utils.global_state"),
]
for name, mod_path in funcs:
    try:
        mod = __import__(mod_path, fromlist=[name])
        fn = getattr(mod, name, None)
        if callable(fn) or fn is not None:
            ok(f"{name}(): exists")
        else:
            bad(f"{name}(): not found")
    except Exception as e:
        bad(f"{name}(): {e}")

# ═══════════════════════════════════════════════════════
# 5. CONFIG CONSISTENCY
# ═══════════════════════════════════════════════════════
print("\n5. CONFIG")
from src.utils.config_loader import get_config
cfg = get_config()
checks = [
    "system.data_root",
    "storage.database.market_db", "storage.database.memory_db",
    "storage.cache.dir", "storage.logs.dir",
    "portfolios.hunter.stop_loss", "portfolios.hunter.take_profit",
    "portfolios.hunter.max_positions", "portfolios.hunter.single_position_pct",
    "portfolios.hunter.force_liquidate_at_close",
    "portfolios.validator.stop_loss", "portfolios.validator.take_profit",
    "portfolios.validator.max_positions",
    "agent.llm.provider", "agent.strategist.enabled",
    "simulation.risk.stop_loss_pct",
]
for key in checks:
    v = cfg.get(key)
    if v is not None: ok(f"config: {key} = {v}")
    else: bad(f"config: {key} — MISSING")

# ═══════════════════════════════════════════════════════
# 6. ACCOUNT BINDING
# ═══════════════════════════════════════════════════════
print("\n6. ACCOUNT BINDING")
from src.utils.global_state import global_state
ok(f"GlobalState.safe_mode = {global_state.safe_mode}")
ok(f"GlobalState.orchestrator_running = {global_state.orchestrator_running}")

from src.agent.orchestrator import AgentOrchestrator
o = AgentOrchestrator()
ok(f"Orchestrator.ACCOUNT = {o.ACCOUNT}")
ok(f"Orchestrator.PORTFOLIO = {o.PORTFOLIO_NAME}")

# ═══════════════════════════════════════════════════════
# 7. CONFLICT CHECKS
# ═══════════════════════════════════════════════════════
print("\n7. CONFLICT RESOLUTION")
# #8: safe_mode propagation
global_state.safe_mode = True
from src.agent.trading_daemon import TradingDaemon
# Verify daemon checks GlobalState (static check — code grep)
import src.agent.trading_daemon as td_mod
td_src = Path(td_mod.__file__).read_text(encoding="utf-8")
if "global_state.safe_mode" in td_src:
    ok("#8: Daemon checks GlobalState.safe_mode")
else:
    bad("#8: Daemon does NOT check GlobalState.safe_mode")
global_state.safe_mode = False

# #7: auto-prune uses PaperBroker
if "PaperBroker(pf)" in td_src or "PaperBroker(portfolio" in td_src:
    ok("#7: Auto-prune uses PaperBroker")
else:
    bad("#7: Auto-prune may bypass broker")

# #10: FrequencyEngine.should_trade
if "should_trade" in td_src:
    ok("#10: FrequencyEngine.should_trade() called")
else:
    bad("#10: FrequencyEngine not called")

# #3: strategy_name normalization
if '"strategy_name"' in td_src:
    ok("#3: strategy_name injected in signals")
else:
    bad("#3: strategy_name missing")

# #9: Stop-loss cooldown
if "cooldown" in td_src.lower() or "age_sec" in td_src:
    ok("#9: Stop-loss cooldown present")
else:
    bad("#9: No stop-loss cooldown")

# ═══════════════════════════════════════════════════════
# 8. SIGNAL PIPELINE
# ═══════════════════════════════════════════════════════
print("\n8. SIGNAL PIPELINE")
# Verify signal_engine outputs match strategist inputs
from src.agent.signal_engine import SignalEngine as SE
from src.agent.strategist import Strategist as ST
sig = SE()
s = ST()
# Check min_confidence dynamic
ok(f"Strategist base min_conf = {s.min_confidence}")

# Check strategy weights include all signal source types
expected = {"momentum","mean_reversion","value_investing","event_driven",
            "trend_following","risk_control","anomaly","chart_math",
            "ai_forming","ml_minute","ml_daily","unknown"}
missing = expected - set(s._strategy_weights.keys())
if not missing:
    ok(f"Strategist weights cover all {len(expected)} strategies")
else:
    bad(f"Missing strategy weights: {missing}")

# Priority keys
from src.agent.signal_engine import PRIORITY
ok(f"SignalEngine PRIORITY keys: {list(PRIORITY.keys())}")

# ═══════════════════════════════════════════════════════
# 9. CROCODILE FILTER
# ═══════════════════════════════════════════════════════
print("\n9. CROCODILE FILTER")
from src.agent.trading_daemon import _apply_crocodile_filter
for regime in ['STRONG_BEAR','WEAK_BEAR','RANGING','WEAK_BULL','STRONG_BULL']:
    global_state.current_regime = regime
    r = _apply_crocodile_filter("000001", 0.20)
    if 0.05 <= r <= 0.25:
        ok(f"Regime {regime:12s}: 20% → {r:.0%}")
    else:
        bad(f"Regime {regime}: out of bounds {r}")

# ═══════════════════════════════════════════════════════
# 10. HARDCODED PATH SEARCH
# ═══════════════════════════════════════════════════════
print("\n10. HARDCODED PATHS")
import subprocess
r = subprocess.run(
    ["grep", "-r", "BaiduNetdiskDownload", "src/", "config/", "scripts/"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    cwd=str(Path(__file__).parent.parent)
)
if r.stdout.strip():
    bad(f"Hardcoded old paths found: {r.stdout.strip()[:200]}")
else:
    ok("Zero hardcoded BaiduNetdiskDownload paths")

# ═══════════════════════════════════════════════════════
# SUMMARY
# ═══════════════════════════════════════════════════════
print(f"\n{'='*60}")
print(f"  TOTAL: {P}/{P+F} passed", end="")
if F: print(f", {F} FAILED")
else: print(" — ALL SYSTEMS GO")
print("="*60)
sys.exit(0 if F == 0 else 1)
