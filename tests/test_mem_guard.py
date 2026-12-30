"""RSS-capped subprocess runner (``src/utils/mem_guard.py``)."""
from __future__ import annotations

import sys

from src.utils import mem_guard


def test_passes_the_child_exit_code_through():
    rc = mem_guard.main(["--max-rss-mb", "0", "--", sys.executable, "-c",
                         "import sys; sys.exit(7)"])
    assert rc == 7


def test_runs_a_normal_child_to_completion():
    rc = mem_guard.main(["--max-rss-mb", "4096", "--poll-seconds", "0.2",
                         "--", sys.executable, "-c", "print('ok')"])
    assert rc == 0


def test_kills_a_child_that_exceeds_the_cap(capfd):
    alloc = ("x = bytearray(300 * 1024 * 1024)\n"
             "import time; time.sleep(5)")
    rc = mem_guard.main(["--max-rss-mb", "50", "--poll-seconds", "0.1",
                         "--", sys.executable, "-c", alloc])
    assert rc == mem_guard.MEMCAP_EXIT
    err = capfd.readouterr().err
    assert "MEMCAP_ABORT" in err


def test_missing_command_is_a_config_error():
    assert mem_guard.main(["--max-rss-mb", "10", "--"]) == 2


def test_min_free_mb_aborts_before_spawn(capfd):
    """地板不可达 ⇒ 不启动子进程，rc=76 + MEMFLOOR_ABORT（R0b）。"""
    rc = mem_guard.main(["--min-free-mb", str(10 ** 9), "--",
                         sys.executable, "-c", "print('never')"])
    assert rc == mem_guard.MEMFLOOR_EXIT
    captured = capfd.readouterr()
    assert "MEMFLOOR_ABORT" in captured.err
    assert "never" not in captured.out


def test_min_free_mb_without_psutil_fails_closed(monkeypatch, capfd):
    """psutil 不可用且要求地板 ⇒ rc=77（fail-closed，⛔ 不把「测不到」当「够用」）。"""
    def _no_psutil():
        raise ImportError("psutil missing (test)")

    monkeypatch.setattr(mem_guard, "_psutil", _no_psutil)
    rc = mem_guard.main(["--min-free-mb", "1", "--",
                         sys.executable, "-c", "print('never')"])
    assert rc == mem_guard.NO_PSUTIL_EXIT
    assert "MEMGUARD_NO_PSUTIL" in capfd.readouterr().err
