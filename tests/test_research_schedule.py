# -*- coding: utf-8 -*-
"""``scripts/research_schedule.py`` 的行为判据（R6b）。

每条都咬一个**具体失效方向**：

- 夜间任务 XML 必须是 **daily**（``ScheduleByDay``）+ 每 20 分钟重复到 06:00
  （``PT20M`` / ``PT6H15M``）+ 4h 上限 + ``StartWhenAvailable``；
- ``/TR`` ≤ 261；超长 ⇒ 拒绝注册；
- 面板任务必须用 ``-m src.research.panel_server``（⛔ 文件路径）；
- ``/Query`` 三态：rc 0 present / rc 1 absent / 其它 unknown；absent **不得**报成
  present；
- ``register --dry-run`` 只打印，⛔ 不调用 ``schtasks``、⛔ 不写包装器；
- 目标脚本缺失 ⇒ 写任何包装器之前就拒绝注册。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import research_schedule as rs  # noqa: E402


@pytest.fixture()
def paths(tmp_path):
    py = tmp_path / "python.exe"
    py.write_bytes(b"")
    return {
        "python": str(py),
        "workdir": str(tmp_path / "repo"),
    }


def _build(paths, **overrides):
    params = dict(paths)
    params["start_date"] = "2026-12-06"
    params.update(overrides)
    return rs.build_tasks(**params)


def test_nightly_xml_is_daily_with_repetition_and_caps(paths):
    tasks = _build(paths)
    nightly, panel = tasks[0], tasks[1]
    assert nightly.name == "FinAgent_Research_Nightly"
    xml = nightly.to_xml()
    assert "<ScheduleByDay>" in xml
    assert "<DaysInterval>1</DaysInterval>" in xml
    assert "2026-12-06T23:45:00" in xml
    assert "<Repetition>" in xml
    assert "<Interval>PT20M</Interval>" in xml
    assert "<Duration>PT6H15M</Duration>" in xml
    assert "<StopAtDurationEnd>true</StopAtDurationEnd>" in xml
    assert "<ExecutionTimeLimit>PT4H</ExecutionTimeLimit>" in xml
    assert "<StartWhenAvailable>true</StartWhenAvailable>" in xml
    assert "<DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>" in xml
    assert "<MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>" in xml

    panel_xml = panel.to_xml()
    assert "2026-12-06T08:10:00" in panel_xml
    assert "<ScheduleByDay>" in panel_xml
    assert "<Repetition>" not in panel_xml


def test_tr_is_below_the_schtasks_cap(paths):
    for task in _build(paths):
        assert len(task.tr) <= rs.TR_MAX_CHARS
        assert task.tr.startswith("cmd.exe /c ")


def test_overlong_tr_refuses_registration(tmp_path):
    long_dir = "C:/" + "a" * 320
    with pytest.raises(ValueError, match="schtasks cap"):
        rs.build_tasks(python=str(tmp_path / "python.exe"),
                       workdir=str(tmp_path / "repo"),
                       wrapper_dir=long_dir, start_date="2026-12-06")


def _build_with_tr_len(target, paths):
    """Find a wrapper dir whose nightly /TR is exactly ``target`` chars."""
    for n in range(0, 600):
        wrapper_dir = "C:/" + "a" * n
        try:
            tasks = rs.build_tasks(python=paths["python"],
                                   workdir=paths["workdir"],
                                   wrapper_dir=wrapper_dir,
                                   start_date="2026-12-06")
        except ValueError:
            continue
        if len(tasks[0].tr) == target:
            return wrapper_dir, tasks
    raise AssertionError(f"no wrapper dir produced a {target}-char /TR")


def test_exactly_261_is_allowed(paths, capsys):
    """brief 允许 ≤261；恰好 261 必须放行（⛔ 不是「at/over」）。"""
    wrapper_dir, tasks = _build_with_tr_len(261, paths)
    assert len(tasks[0].tr) == 261
    rc = rs.main(["register", "--dry-run", "--python", paths["python"],
                  "--workdir", paths["workdir"], "--wrapper-dir", wrapper_dir])
    assert rc == 0


def test_cli_refuses_tr_over_261(paths, capsys):
    wrapper_dir, _tasks = _build_with_tr_len(261, paths)
    over_dir = wrapper_dir + "a"  # exactly 262 chars of /TR
    rc = rs.main(["register", "--dry-run", "--python", paths["python"],
                  "--workdir", paths["workdir"], "--wrapper-dir", over_dir])
    assert rc == 2
    assert "schtasks cap" in capsys.readouterr().err


def test_wrappers_use_modules_and_repo_cwd(paths):
    tasks = _build(paths)
    nightly, panel = tasks[0], tasks[1]
    nightly_text = nightly.wrapper_text()
    assert "-m scripts.run_budgeted" in nightly_text
    assert "--cap-mb 3000" in nightly_text
    assert "--min-free-mb 5000" in nightly_text
    assert "-m scripts.run_research_nightly" in nightly_text
    assert "cd /d" in nightly_text

    panel_text = panel.wrapper_text()
    assert "-m src.research.panel_server" in panel_text
    assert "src/research/panel_server.py" not in panel_text
    assert "src\\research\\panel_server.py" not in panel_text
    assert "127.0.0.1" in panel_text
    assert "8899" in panel_text
    assert "cd /d" in panel_text


def test_status_tri_state_absent_is_not_present(paths, monkeypatch, capsys):
    monkeypatch.setattr(rs, "_run", lambda argv: (1, "", ""))
    rc = rs.main(["status", "--python", paths["python"],
                  "--workdir", paths["workdir"]])
    out = capsys.readouterr().out
    assert rc == 1
    assert "[absent]" in out
    assert "[present]" not in out
    assert "present" not in out.lower()


def test_status_unknown_is_rc2(paths, monkeypatch, capsys):
    monkeypatch.setattr(rs, "_run", lambda argv: (124, "", "timeout"))
    rc = rs.main(["status", "--python", paths["python"],
                  "--workdir", paths["workdir"]])
    out = capsys.readouterr().out
    assert rc == 2
    assert "[unknown]" in out


def test_status_present_is_rc0(paths, monkeypatch, capsys):
    monkeypatch.setattr(rs, "_run", lambda argv: (0, "ok", ""))
    rc = rs.main(["status", "--python", paths["python"],
                  "--workdir", paths["workdir"]])
    assert rc == 0
    assert "[present]" in capsys.readouterr().out


def test_register_dry_run_never_calls_schtasks(paths, monkeypatch, capsys):
    calls: list[list[str]] = []
    monkeypatch.setattr(rs, "_run", lambda argv: calls.append(argv) or (0, "", ""))
    rc = rs.main(["register", "--dry-run", "--python", paths["python"],
                  "--workdir", paths["workdir"]])
    assert rc == 0
    assert calls == []
    wrapper_dir = Path(paths["workdir"]) / "logs" / "research_tasks"
    assert not wrapper_dir.exists()
    out = capsys.readouterr().out
    assert "FinAgent_Research_Nightly" in out
    assert "FinAgent_Research_Panel" in out


def test_register_refuses_when_target_script_is_missing(paths, monkeypatch, capsys):
    calls: list[list[str]] = []
    monkeypatch.setattr(rs, "_run", lambda argv: calls.append(argv) or (0, "", ""))
    rc = rs.main(["register", "--python", paths["python"],
                  "--workdir", paths["workdir"]])
    assert rc == 2
    assert calls == []
    assert "refusing to register" in capsys.readouterr().err
    wrapper_dir = Path(paths["workdir"]) / "logs" / "research_tasks"
    assert not wrapper_dir.exists()


def test_register_writes_wrappers_and_uses_create_xml(paths, monkeypatch):
    # 预检：目标脚本必须存在
    root = Path(paths["workdir"])
    scripts = root / "scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    for name in ("run_research_nightly.py", "run_screener.py",
                 "run_forecast.py", "run_forecast_horizons.py",
                 "run_forecast_scorecard.py", "run_realtime_watch.py",
                 "run_basket_rebalance.py", "run_daily_digest.py",
                 "run_strategy_paper_daily.py"):
        (scripts / name).write_text("", encoding="utf-8")
    (root / "src" / "ask").mkdir(parents=True, exist_ok=True)
    (root / "src" / "ask" / "server.py").write_text("", encoding="utf-8")
    calls: list[list[str]] = []
    monkeypatch.setattr(rs, "_run", lambda argv: calls.append(argv) or (0, "", ""))

    rc = rs.main(["register", "--python", paths["python"],
                  "--workdir", paths["workdir"]])
    assert rc == 0
    create_calls = [c for c in calls if "/Create" in c]
    assert len(create_calls) == 11
    assert all("/XML" in c for c in create_calls)
    wrapper_dir = Path(paths["workdir"]) / "logs" / "research_tasks"
    assert (wrapper_dir / "FinAgent_Research_Nightly.cmd").is_file()
    assert (wrapper_dir / "FinAgent_Research_Panel.cmd").is_file()
    # 注册成功后临时 XML 被删掉
    assert not list(wrapper_dir.glob("*.xml"))


def test_phase3_tasks_are_wired(paths):
    tasks = {task.name: task for task in _build(paths)}
    assert set(tasks) == {
        rs.NIGHTLY_TASK_NAME, rs.PANEL_TASK_NAME, rs.SELECTION_TASK_NAME,
        rs.FORECAST_TASK_NAME, rs.HORIZONS_TASK_NAME,
        rs.SCORECARD_TASK_NAME, rs.REALTIME_TASK_NAME, rs.ASK_TASK_NAME,
        rs.BASKET_TASK_NAME, rs.DIGEST_TASK_NAME,
        rs.STRATEGY_PAPER_TASK_NAME}

    selection = tasks[rs.SELECTION_TASK_NAME]
    assert "21:15" in selection.to_xml()
    assert "-m scripts.run_screener" in selection.wrapper_text()
    assert "stock_daily_qfq" in selection.wrapper_text()  # non-trading skip

    forecast = tasks[rs.FORECAST_TASK_NAME]
    assert "21:25" in forecast.to_xml()
    assert "-m scripts.run_forecast" in forecast.wrapper_text()

    realtime = tasks[rs.REALTIME_TASK_NAME]
    xml = realtime.to_xml()
    assert "09:30" in xml and "13:00" in xml
    assert "<Interval>PT5M</Interval>" in xml
    assert "<Duration>PT2H</Duration>" in xml
    assert "-m scripts.run_realtime_watch" in realtime.wrapper_text()

    basket = tasks[rs.BASKET_TASK_NAME]
    assert "09:35" in basket.to_xml()
    assert "-m scripts.run_basket_rebalance" in basket.wrapper_text()
    assert "--paper" in basket.wrapper_text()

    digest_task = tasks[rs.DIGEST_TASK_NAME]
    assert "21:45" in digest_task.to_xml()
    assert "-m scripts.run_daily_digest" in digest_task.wrapper_text()
    assert "--notify --notify-on-fail" in digest_task.wrapper_text()
    assert "scripts.skill_guard" in digest_task.wrapper_text()

    ask = tasks[rs.ASK_TASK_NAME]
    ask_text = ask.wrapper_text()
    assert "-m src.ask.server" in ask_text
    assert "8897" in ask_text
    assert "src/ask/server.py" not in ask_text
