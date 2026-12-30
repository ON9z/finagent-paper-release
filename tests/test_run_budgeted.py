# -*- coding: utf-8 -*-
"""``scripts/run_budgeted.py`` rc mapping (defer is success; real MEMCAP fails)."""
from __future__ import annotations

import sys

import scripts.run_budgeted as rb


def _fake(rc, seen=None):
    def _run(cmd):
        if seen is not None:
            seen.append(cmd)
        return rc
    return _run


def test_defer_rcs_exit_zero_and_print_reason(monkeypatch, capsys):
    for rc in (76, 77, 78, 79, 80):
        monkeypatch.setattr(rb, "_run", _fake(rc))
        got = rb.main(["--cap-mb", "4500", "--min-free-mb", "5000", "--",
                       "python", "-m", "x"])
        assert got == 0, f"rc={rc} should be treated as a deliberate defer"
        out = capsys.readouterr().out
        assert f"DEFERRED reason=rc{rc}" in out


def test_real_memcap_exits_one(monkeypatch, capsys):
    monkeypatch.setattr(rb, "_run", _fake(75))
    got = rb.main(["--cap-mb", "4500", "--min-free-mb", "0", "--",
                   "python", "-m", "x"])
    assert got == 1
    err = capsys.readouterr().err
    assert "MEMCAP" in err


def test_other_rcs_pass_through(monkeypatch):
    for rc in (0, 2, 7, 143):
        monkeypatch.setattr(rb, "_run", _fake(rc))
        assert rb.main(["--cap-mb", "100", "--", "python", "-m", "x"]) == rc


def test_guarded_command_shape(monkeypatch):
    seen = []
    monkeypatch.setattr(rb, "_run", _fake(0, seen))
    child = ["C:/py.exe", "-X", "utf8", "-m", "src.agent.factor_researcher",
             "--propose", "3"]
    assert rb.main(["--cap-mb", "4500", "--min-free-mb", "5000", "--", *child]) == 0
    cmd = seen[0]
    assert cmd[:4] == [sys.executable, "-X", "utf8", "-m"]
    assert "src.utils.mem_guard" in cmd
    i = cmd.index("--max-rss-mb")
    assert cmd[i + 1] == "4500"
    j = cmd.index("--min-free-mb")
    assert cmd[j + 1] == "5000"
    assert cmd[cmd.index("--") + 1:] == child


def test_missing_command_is_config_error(capsys):
    assert rb.main(["--cap-mb", "100", "--"]) == 2
    assert "no command" in capsys.readouterr().err
