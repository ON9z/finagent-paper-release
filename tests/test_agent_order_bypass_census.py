from __future__ import annotations

from pathlib import Path

from scripts.agent_order_bypass_census import load_baseline, scan

ROOT = Path(__file__).resolve().parents[1]


def test_baseline_exists_and_covers_current_tree():
    baseline = load_baseline(ROOT / "docs/agent-order-bypass-baseline.json")
    sites = scan(ROOT / "src")
    assert sites, "scan found no order call sites; the scanner is blind"
    new = [s for s in sites if s["id"] not in baseline]
    assert new == [], f"new order call sites must be routed or baselined: {new}"


def test_scanner_finds_known_daemon_site():
    sites = scan(ROOT / "src")
    assert any("trading_daemon.py" in s["file"] for s in sites)
