# -*- coding: utf-8 -*-
"""API keys are printed once and stored only as SHA256."""
from __future__ import annotations

import json

from scripts import beta_setup


def _patch(monkeypatch, tmp_path):
    monkeypatch.setattr(beta_setup, "SECRET", tmp_path / "secret")
    monkeypatch.setattr(beta_setup, "INVITES", tmp_path / "invites.json")
    monkeypatch.setattr(beta_setup, "API_KEYS", tmp_path / "keys.json")


def test_api_key_lifecycle(tmp_path, monkeypatch, capsys):
    _patch(monkeypatch, tmp_path)
    assert beta_setup.main(["--api-key-label", "reader",
                            "--api-key-expires", "2027-01-08"]) == 0
    out = json.loads(capsys.readouterr().out)
    key = out["api_key"]
    assert key.startswith("fak_")
    stored = json.loads((tmp_path / "keys.json").read_text())
    assert key not in json.dumps(stored)
    assert out["key_id"] in stored["keys"]
    assert stored["keys"][out["key_id"]]["sha256"] != key

    assert beta_setup.main(["--list-api-keys"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["keys"][0]["id"] == out["key_id"]

    assert beta_setup.main(["--revoke-api-key", out["key_id"]]) == 0
    assert json.loads((tmp_path / "keys.json").read_text())["keys"][
        out["key_id"]]["revoked"] is True
    assert beta_setup.main(["--revoke-api-key", "nope"]) == 2


def test_invite_still_works(tmp_path, monkeypatch, capsys):
    _patch(monkeypatch, tmp_path)
    assert beta_setup.main(["--label", "friend"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["invite_code"]
    stored = json.loads((tmp_path / "invites.json").read_text())
    assert out["invite_code"] not in json.dumps(stored)
