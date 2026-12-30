from __future__ import annotations

from scripts.agent_liveness import check_liveness

DAY = "2026-11-27"


def _state(**over):
    last = {e: DAY for e in ("pre_market", "auction_collect", "mid_day",
                             "post_market", "evening")}
    status = {e: {"date": DAY, "status": "ok"} for e in last}
    last.update(over.get("last", {}))
    status.update(over.get("status", {}))
    return {"_last_run": last, "_status": status}


def test_all_ok():
    out = check_liveness(_state(), DAY)
    assert out["ok"] is True
    assert len(out["events"]) == 5


def test_missing_event_is_red():
    st = _state()
    st["_last_run"].pop("post_market")
    out = check_liveness(st, DAY)
    assert out["ok"] is False
    assert any(e["event"] == "post_market" and not e["ok"] for e in out["events"])


def test_failed_status_is_red():
    out = check_liveness(_state(status={"evening": {"date": DAY, "status": "failed"}}), DAY)
    assert out["ok"] is False


def test_empty_status_is_red():
    out = check_liveness(_state(status={"mid_day": {"date": DAY, "status": "empty"}}), DAY)
    assert out["ok"] is False


def test_stale_date_is_red():
    out = check_liveness(_state(status={"pre_market": {"date": "2026-11-26", "status": "ok"}}), DAY)
    assert out["ok"] is False
