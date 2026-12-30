import json
import subprocess
import sys

BASE = r"<EXCLUDED_DATA_ROOT>\m2_artifacts\desk\team\TRADING_PERMISSION_STATE_EXAMPLE_20261116.json"
VALIDATOR = r"C:/Users/<USER>\finagent\logs\tmp\_fcup_M2_permission_state_20261116.py"


def _run(tmp_path, go_nogo):
    d = json.load(open(BASE, encoding="utf-8"))
    d["day"] = "20261117"
    d["owner_lock"] = {"valid": True, "expires": "2026-11-30T09:10:00+08:00"}
    d["dayopen"] = {"status": "PASS", "trading_day": "20261117", "account_trade_date": "20261117"}
    d["r9"] = {"status": "FINAL"}
    d["go_nogo"] = go_nogo
    inp = tmp_path / "in.json"
    outp = tmp_path / "out.json"
    json.dump(d, open(inp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    subprocess.run([sys.executable, "-X", "utf8", VALIDATOR, "--input", str(inp), "--out", str(outp)],
                   check=True, capture_output=True)
    return json.load(open(outp, encoding="utf-8"))


def test_permission_gonogo_go_allows(tmp_path):
    d = _run(tmp_path, {"verdict": "GO", "day": "20261117", "failed_checks": []})
    assert d["state"].startswith("ALLOW")
    assert d["blocks"] == []


def test_permission_gonogo_no_go_blocks(tmp_path):
    d = _run(tmp_path, {"verdict": "NO_GO", "day": "20261117", "failed_checks": ["briefing_gate"]})
    assert d["state"] == "BLOCK"
    assert any("GoNoGo" in x for x in d["blocks"])


def test_permission_gonogo_wrong_day_blocks(tmp_path):
    d = _run(tmp_path, {"verdict": "GO", "day": "20261116", "failed_checks": []})
    assert d["state"] == "BLOCK"
    assert any("GoNoGo" in x for x in d["blocks"])
