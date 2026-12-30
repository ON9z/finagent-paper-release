# -*- coding: utf-8 -*-
"""Notebook assets are inert templates, not a hidden server."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks" / "research_console.ipynb"
README = ROOT / "notebooks" / "README.md"


def test_notebook_is_inert_json():
    data = json.loads(NB.read_text(encoding="utf-8"))
    assert data["nbformat"] == 4
    assert data["cells"]
    for cell in data["cells"]:
        if cell.get("cell_type") == "code":
            assert cell.get("outputs") == []
            assert cell.get("execution_count") is None
    source = "\n".join("".join(c.get("source") or []) for c in data["cells"])
    for forbidden in ("0.0.0.0", "8888", "subprocess", "os.system", "open("):
        assert forbidden not in source


def test_readme_states_local_only_and_not_proxied():
    text = README.read_text(encoding="utf-8")
    assert "Local only" in text or "local" in text.lower()
    assert "0.0.0.0" in text  # explicit prohibition, not a server default
    assert "gateway" in text.lower()
    assert "ipykernel" in text
