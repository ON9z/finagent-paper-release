"""Tests for scripts/agent_org_schedule.py.

The pure builder, the wrapper writer and the ``print`` action are exercised
directly. ``register``/``list``/``remove`` are exercised only with
``scripts.agent_org_schedule._run`` monkeypatched, so no real ``schtasks``
process is ever started (and ``subprocess.run`` is boomed in the print test).
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

from scripts import agent_org_schedule as sched

EXPECTED_NAMES = [
    "FinAgent_Org_PreOpen",
    "FinAgent_Org_Midday",
    "FinAgent_Org_Decision",
    "FinAgent_Org_Close",
    "FinAgent_Org_Night",
    "FinAgent_Org_MinuteCollect",
    "FinAgent_Org_Gate",
    "FinAgent_Valuation",
]
SIDECAR_NAMES = EXPECTED_NAMES[:5]
COLLECTOR_NAME = EXPECTED_NAMES[5]
GATE_NAME = EXPECTED_NAMES[6]
EXPECTED_TIMES = ["08:00", "12:05", "14:45", "18:05", "20:05", "09:25", "21:30", "01:10"]
EXPECTED_SYNCS = ["preopen", "midday", "decision", "close", "night", "", "", ""]
TR_CAP = 261  # documented schtasks /TR limit


@pytest.fixture()
def paths(tmp_path):
    """Explicit, sandboxed paths: no production DB is referenced or opened."""
    return {
        "python": str(tmp_path / "python.exe"),
        "workdir": str(tmp_path / "repo"),
        "control_db": str(tmp_path / "control.db"),
        "market_db": str(tmp_path / "market.db"),
        "minute_bars_db": str(tmp_path / "bars.db"),
    }


def _build(paths, **overrides):
    params = dict(paths)
    params.update(overrides)
    return sched.build_tasks(**params)


def _value(command, flag):
    """The argv element following ``flag`` (fails if the flag is absent)."""
    return command[command.index(flag) + 1]


def _sidecar(paths):
    return str(Path(paths["workdir"]) / "scripts" / "agent_org_daily.py")


def _wrapper_dir(paths):
    return Path(paths["workdir"]) / "logs" / "agent_org_tasks"


def _make_registerable(paths):
    """Create the scripts and interpreter files so register's preflight passes."""
    scripts = Path(paths["workdir"]) / "scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "agent_org_daily.py").write_text("", encoding="utf-8")
    (scripts / "agent_minute_collect.py").write_text("", encoding="utf-8")
    (scripts / "agent_org_daily_gate.py").write_text("", encoding="utf-8")
    (Path(paths["workdir"]) / "collect_valuation_baostock.py").write_text(
        "", encoding="utf-8")
    Path(paths["python"]).write_text("", encoding="utf-8")


def _main_args(paths, action, *extra):
    return [
        "--action", action,
        "--python", paths["python"],
        "--workdir", paths["workdir"],
        "--control-db", paths["control_db"],
        "--market-db", paths["market_db"],
        "--minute-bars-db", paths["minute_bars_db"],
        *extra,
    ]


def _write_wrappers(paths):
    tasks = _build(paths)
    for task in tasks:
        task.write_wrapper()
    return tasks


# --------------------------------------------------------------- builder ----

def test_builds_seven_named_tasks_at_the_documented_times(paths):
    tasks = _build(paths)

    assert len(tasks) == 8
    assert [t.name for t in tasks] == EXPECTED_NAMES
    assert [t.run_time for t in tasks] == EXPECTED_TIMES
    assert [t.sync for t in tasks] == EXPECTED_SYNCS
    assert [t.kind for t in tasks] == ["sidecar"] * 5 + ["collector", "gate", "data"]
    for task in tasks:
        assert task.weekdays == "MON,TUE,WED,THU,FRI"
        assert task.wrapper.name == f"{task.name}.cmd"


def _sidecar_tasks(paths, **overrides):
    return [task for task in _build(paths, **overrides)
            if task.kind == "sidecar"]


def test_each_sidecar_task_runs_the_sync_against_all_three_dbs(paths):
    for task in _sidecar_tasks(paths):
        cmd = list(task.command)
        assert cmd[0] == str(Path(paths["python"]))
        assert _sidecar(paths) in cmd
        assert _value(cmd, "--sync") == task.sync
        assert _value(cmd, "--control-db") == str(Path(paths["control_db"]))
        assert _value(cmd, "--market-db") == str(Path(paths["market_db"]))
        assert _value(cmd, "--minute-bars-db") == str(Path(paths["minute_bars_db"]))
        assert "--date" not in cmd
        assert "--llm" not in cmd


def test_collector_task_runs_the_sweep_without_sync_or_live(paths):
    task = [t for t in _build(paths) if t.kind == "collector"][0]
    cmd = list(task.command)
    collector = str(Path(paths["workdir"]) / "scripts" / "agent_minute_collect.py")

    assert cmd[0] == str(Path(paths["python"]))
    assert collector in cmd
    assert _value(cmd, "--sweep-seconds") == "150"
    assert _value(cmd, "--until") == "11:35,15:05"
    assert _value(cmd, "--control-db") == str(Path(paths["control_db"]))
    assert _value(cmd, "--market-db") == str(Path(paths["market_db"]))
    assert _value(cmd, "--minute-bars-db") == str(Path(paths["minute_bars_db"]))
    for forbidden in ("--sync", "--live", "--date", "--llm", "--notify"):
        assert forbidden not in cmd
        assert forbidden not in task.wrapper_text()


def test_gate_task_runs_the_daily_gate_without_sync_or_live(paths):
    task = [t for t in _build(paths) if t.kind == "gate"][0]
    cmd = list(task.command)
    gate = str(Path(paths["workdir"]) / "scripts" / "agent_org_daily_gate.py")
    logs = Path(paths["workdir"]) / "logs" / "agent_org"

    assert task.name == GATE_NAME
    assert task.run_time == "21:30"
    assert cmd[0] == str(Path(paths["python"]))
    assert gate in cmd
    assert _value(cmd, "--control-db") == str(Path(paths["control_db"]))
    assert _value(cmd, "--market-db") == str(Path(paths["market_db"]))
    assert _value(cmd, "--log-dir") == str(logs)
    for forbidden in ("--sync", "--live", "--date", "--llm",
                      "--notify", "--allow-live-fills"):
        assert forbidden not in cmd
        assert forbidden not in task.wrapper_text()
    assert task.log_path == logs / f"{GATE_NAME}.log"


def test_llm_flag_is_appended_to_sidecar_tasks_only(paths):
    assert all("--llm" not in t.command for t in _build(paths))
    assert all("--llm" not in t.wrapper_text() for t in _build(paths))
    for task in _sidecar_tasks(paths, llm=True):
        assert task.command[-1] == "--llm"
        assert " --llm >> " in task.wrapper_lines()[2]
    collector = [t for t in _build(paths, llm=True)
                 if t.kind == "collector"][0]
    assert "--llm" not in collector.command
    assert "--llm" not in collector.wrapper_text()


def test_today_mode_omits_date_and_fixed_mode_pins_it(paths):
    for task in _sidecar_tasks(paths):
        assert "--date" not in task.command
        assert "--date" not in task.wrapper_text()
    for task in _sidecar_tasks(paths, trade_date="2026-12-01"):
        assert _value(task.command, "--date") == "2026-12-01"
        assert "--date 2026-12-01" in task.wrapper_text()
        assert task.command[-1] == "2026-12-01"
    collector = [t for t in _build(paths, trade_date="2026-12-01")
                 if t.kind == "collector"][0]
    assert "--date" not in collector.command
    assert "--date" not in collector.wrapper_text()


def test_custom_wrapper_dir_is_used(paths, tmp_path):
    wrapper_dir = tmp_path / "custom-wrappers"
    tasks = _build(paths, wrapper_dir=str(wrapper_dir))
    assert all(t.wrapper.parent == wrapper_dir for t in tasks)


# ---------------------------------------------------------------- wrapper ---

def test_wrapper_content_quotes_all_paths_and_uses_crlf(paths):
    task = _build(paths, llm=True)[0]
    lines = task.wrapper_lines()

    assert lines[0] == "@echo off"
    assert lines[1] == (f'if not exist "{task.log_path.parent}" '
                        f'mkdir "{task.log_path.parent}"')
    assert lines[3] == "exit /b %ERRORLEVEL%"
    command = lines[2]
    assert command.startswith(f'"{Path(paths["python"])}" -X utf8 '
                              f'"{_sidecar(paths)}"')
    assert f"--sync {task.sync}" in command
    assert f'--control-db "{Path(paths["control_db"])}"' in command
    assert f'--market-db "{Path(paths["market_db"])}"' in command
    assert f'--minute-bars-db "{Path(paths["minute_bars_db"])}"' in command
    assert " --llm >> " in command
    assert command.endswith(f'>> "{task.log_path}" 2>&1')

    text = task.wrapper_text()
    assert text == "\r\n".join(lines) + "\r\n"
    assert "\n" not in text.replace("\r\n", "")


def test_write_wrapper_writes_crlf_bytes(paths):
    task = _build(paths)[0]
    task.write_wrapper()

    raw = task.wrapper.read_bytes()
    assert b"@echo off\r\n" in raw
    assert b"if not exist " in raw and b" mkdir " in raw
    assert b"exit /b %ERRORLEVEL%\r\n" in raw
    assert b"--sync preopen" in raw
    assert b"\n" not in raw.replace(b"\r\n", b"")


def test_wrapper_appends_stdout_and_stderr_to_a_per_task_log(paths):
    task = _build(paths)[0]
    lines = task.wrapper_lines()

    assert lines[0] == "@echo off"
    assert lines[1] == (f'if not exist "{task.log_path.parent}" '
                        f'mkdir "{task.log_path.parent}"')
    assert lines[2].startswith(f'"{Path(paths["python"])}"')
    assert lines[2].endswith(f'>> "{task.log_path}" 2>&1')
    assert task.log_path == (Path(paths["workdir"]) / "logs" / "agent_org"
                             / f"{task.name}.log")
    # Redirection is on the python line; exit /b stays last and untouched.
    assert lines[3] == "exit /b %ERRORLEVEL%"
    assert ">>" not in lines[3]
    # The only % in the wrapper is the exit-code variable.
    assert "%" not in "\n".join(lines).replace("%ERRORLEVEL%", "")


def test_wrapper_creates_the_log_dir_before_running(paths):
    task = _build(paths)[0]

    assert task.wrapper_lines() == [
        "@echo off",
        f'if not exist "{task.log_path.parent}" '
        f'mkdir "{task.log_path.parent}"',
        f'{task.wrapper_command} >> "{task.log_path}" 2>&1',
        "exit /b %ERRORLEVEL%",
    ]
    # The guard quotes the log dir twice and adds no stray %.
    assert task.wrapper_lines()[1].count('"') == 4
    assert "%" not in "\n".join(task.wrapper_lines()).replace(
        "%ERRORLEVEL%", "")


def test_custom_log_dir_is_used(paths, tmp_path):
    log_dir = tmp_path / "custom-logs"
    task = _build(paths, log_dir=str(log_dir))[0]

    assert task.log_path == log_dir / f"{task.name}.log"
    assert f'>> "{task.log_path}" 2>&1' in task.wrapper_lines()[2]
    assert (f'if not exist "{log_dir}" mkdir "{log_dir}"'
            in task.wrapper_lines()[1])


def test_percent_in_log_dir_is_refused(paths, tmp_path, capsys):
    bad = tmp_path / "logs%dir"
    rc = sched.main(_main_args(paths, "print", "--log-dir", str(bad)))

    assert rc == 2
    err = capsys.readouterr().err
    assert "log dir path contains '%'" in err
    assert "--log-dir without it" in err

    with pytest.raises(ValueError, match="log dir path contains"):
        _build(paths, log_dir=str(bad))


def test_register_creates_the_log_dir(paths, monkeypatch):
    _make_registerable(paths)
    log_dir = Path(paths["workdir"]) / "logs" / "agent_org"
    assert not log_dir.exists()

    monkeypatch.setattr(sched, "_run", lambda argv: (0, "", ""))

    rc = sched.main(_main_args(paths, "register"))

    assert rc == 0
    assert log_dir.is_dir()


def test_wrapper_encoding_tries_oem_then_mbcs_then_utf8():
    assert sched.WRAPPER_ENCODINGS == ("oem", "mbcs", "utf-8")
    assert sched._encode_wrapper("ascii\r\n") == b"ascii\r\n"
    # A codec that cannot encode the character is skipped for the next one.
    assert sched._encode_wrapper("é", encodings=("ascii", "utf-8")) \
        == "é".encode("utf-8")
    # A missing codec name is skipped too (not a crash).
    assert sched._encode_wrapper("é", encodings=("no-such-codec", "utf-8")) \
        == "é".encode("utf-8")


def test_oem_and_mbcs_codecs_exist_on_windows():
    if sys.platform != "win32":
        pytest.skip("codec availability is Windows-specific")
    import codecs
    assert codecs.lookup("oem").name == "oem"
    assert codecs.lookup("mbcs").name == "mbcs"


def test_wrapper_escapes_percent_in_command_paths(paths, tmp_path):
    wrapper_dir = tmp_path / "wrappers"
    control_db = str(tmp_path / "control%db.db")
    task = _build(paths, wrapper_dir=str(wrapper_dir), control_db=control_db)[0]

    assert task.wrapper == wrapper_dir / f"{task.name}.cmd"
    command = task.wrapper_lines()[2]
    # A % in a command path is doubled; every remaining % is part of a %%.
    assert str(Path(control_db)).replace("%", "%%") in command
    assert "%" not in command.replace("%%", "")
    # Flag values are not touched.
    assert f"--sync {task.sync}" in command


def test_percent_in_wrapper_path_is_refused(paths, tmp_path, capsys):
    """cmd expands % even in a quoted /TR path: fail closed instead of guessing."""
    bad = tmp_path / "pct%dir"
    rc = sched.main(_main_args(paths, "print", "--wrapper-dir", str(bad)))
    assert rc == 2
    err = capsys.readouterr().err
    assert "wrapper path contains '%'" in err
    assert "--wrapper-dir without it" in err

    with pytest.raises(ValueError, match="wrapper path contains"):
        _build(paths, wrapper_dir=str(bad))


# --------------------------------------------------------------- /TR cap ---

def test_every_tr_value_is_under_the_schtasks_cap(paths):
    for task in _build(paths):
        assert len(task.tr) < TR_CAP, (task.name, len(task.tr), task.tr)
        # Exact: cmd.exe /c <wrapper path> (no quoting needed for these paths).
        assert task.tr == f"cmd.exe /c {task.wrapper}"


def test_overlong_wrapper_path_is_refused_before_anything_runs(
        paths, tmp_path, capsys):
    deep = tmp_path / ("x" * 220)
    rc = sched.main(_main_args(paths, "print", "--wrapper-dir", str(deep)))
    assert rc == 2
    assert "cap" in capsys.readouterr().err


# ------------------------------------------------------------- create argv --

def test_create_argv_uses_weekly_weekday_schedule(paths):
    for task in _build(paths):
        argv = task.create_argv()
        assert argv[0] == "schtasks.exe"
        assert argv[1] == "/Create"
        assert _value(argv, "/TN") == task.name
        assert _value(argv, "/SC") == "WEEKLY"
        assert _value(argv, "/D") == "MON,TUE,WED,THU,FRI"
        assert _value(argv, "/ST") == task.run_time
        assert argv[-1] == "/F"
        # /TR is only the short wrapper invocation, never the full command.
        tr = _value(argv, "/TR")
        assert tr.startswith("cmd.exe /c ")
        assert str(task.wrapper) in tr
        assert "--control-db" not in tr


def test_render_is_one_quoted_create_line_per_task(paths):
    for task in _build(paths):
        line = task.render()
        assert line.startswith("schtasks.exe /Create ")
        assert f"/TN {task.name}" in line
        assert f"/ST {task.run_time}" in line
        assert '/TR "cmd.exe /c ' in line
        assert str(task.wrapper) in line
        assert line.endswith(" /F")


# ------------------------------------------------------------------- xml ----

def test_xml_pins_trigger_principal_settings_and_action(
        paths, monkeypatch):
    monkeypatch.setenv("USERDOMAIN", "LAPTOP-TEST")
    monkeypatch.setenv("USERNAME", "tester")
    task = _build(paths, trade_date="2026-12-01", llm=True)[0]
    xml = task.to_xml()

    assert xml.startswith('<?xml version="1.0" encoding="UTF-16"?>')
    assert ('<Task version="1.4" '
            'xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">'
            ) in xml
    assert "<StartBoundary>2026-12-01T08:00:00</StartBoundary>" in xml
    assert "<WeeksInterval>1</WeeksInterval>" in xml
    for day in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday"):
        assert f"<{day} />" in xml
    # The expanded user, never a literal %VARIABLE%.
    assert "<UserId>LAPTOP-TEST\\tester</UserId>" in xml
    assert "%" not in xml
    assert "<LogonType>InteractiveToken</LogonType>" in xml
    assert "<RunLevel>LeastPrivilege</RunLevel>" in xml
    assert "<MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>" in xml
    assert ("<DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>"
            in xml)
    assert "<StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>" in xml
    assert "<StartWhenAvailable>true</StartWhenAvailable>" in xml
    assert "<RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>" in xml
    assert "<ExecutionTimeLimit>PT20M</ExecutionTimeLimit>" in xml
    assert "<RestartOnFailure>" in xml
    assert "<Interval>PT5M</Interval>" in xml
    assert "<Count>2</Count>" in xml
    assert "<Enabled>true</Enabled>" in xml
    assert "<Command>cmd.exe</Command>" in xml
    assert f'<Arguments>/c "{task.wrapper}"</Arguments>' in xml
    # The flags (including --llm) live in the wrapper, never in the XML.
    assert "--llm" not in xml


def test_xml_principals_are_omitted_without_a_username(paths, monkeypatch):
    monkeypatch.delenv("USERNAME", raising=False)
    xml = _build(paths)[0].to_xml()

    assert "<Principals>" not in xml
    assert "<UserId>" not in xml
    assert "%" not in xml
    # Everything else is still there.
    assert "<Settings>" in xml and "<Triggers>" in xml and "<Actions " in xml


def test_xml_uses_the_bare_username_when_the_domain_is_empty(
        paths, monkeypatch):
    monkeypatch.setenv("USERDOMAIN", "")
    monkeypatch.setenv("USERNAME", "tester")
    xml = _build(paths)[0].to_xml()

    assert "<UserId>tester</UserId>" in xml
    assert "<UserId>\\tester</UserId>" not in xml


def test_xml_start_boundary_uses_the_requested_date_and_task_time(paths):
    tasks = _build(paths, trade_date="2026-12-01")
    assert [t.start_boundary for t in tasks] == [
        "2026-12-01T08:00:00",
        "2026-12-01T12:05:00",
        "2026-12-01T14:45:00",
        "2026-12-01T18:05:00",
        "2026-12-01T20:05:00",
        "2026-12-01T09:25:00",
        "2026-12-01T21:30:00",
        "2026-12-01T01:10:00",
    ]


def test_xml_start_boundary_defaults_to_today(paths):
    today = date.today().isoformat()
    for task in _build(paths):
        assert task.start_boundary == f"{today}T{task.run_time}:00"


def test_xml_bytes_are_utf16_with_a_bom(paths):
    raw = _build(paths)[0].to_xml_bytes()
    assert raw[:2] == b"\xff\xfe"
    text = raw.decode("utf-16")
    assert text.startswith('<?xml version="1.0" encoding="UTF-16"?>')
    assert text.endswith("</Task>\n")


def test_collector_xml_has_two_repeating_triggers(paths):
    task = [t for t in _build(paths, trade_date="2026-12-01")
            if t.kind == "collector"][0]
    xml = task.to_xml()

    assert xml.count("<CalendarTrigger>") == 2
    assert "<StartBoundary>2026-12-01T09:25:00</StartBoundary>" in xml
    assert "<StartBoundary>2026-12-01T12:55:00</StartBoundary>" in xml
    assert xml.count("<Repetition>") == 2
    assert xml.count("<Interval>PT5M</Interval>") == 3  # 1 restart + 2 repeats
    assert xml.count("<Duration>PT2H10M</Duration>") == 2
    assert xml.count("<StopAtDurationEnd>true</StopAtDurationEnd>") == 2
    assert "<MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>" in xml
    # It runs for the whole session: a PT20M cap would kill it mid-sweep.
    assert "<ExecutionTimeLimit>PT2H30M</ExecutionTimeLimit>" in xml
    assert "<ExecutionTimeLimit>PT20M</ExecutionTimeLimit>" not in xml
    # The collector is a sweep; it must not look like a live/sync task.
    assert "--sync" not in xml and "--live" not in xml
    assert "--sweep-seconds" not in xml  # flags stay in the wrapper


def test_collector_xml_is_well_formed_and_ordered_like_a_real_export(paths):
    """Trigger children follow TriggerBaseType: Repetition, StartBoundary,
    then the schedule. `schtasks /Query /XML` on this machine exports a
    repeating trigger in exactly that order."""
    import xml.etree.ElementTree as ET

    task = [t for t in _build(paths) if t.kind == "collector"][0]
    root = ET.fromstring(task.to_xml())
    ns = {"t": sched.TASK_XML_NS}
    triggers = root.findall("./t:Triggers/t:CalendarTrigger", ns)
    assert len(triggers) == 2
    assert [trigger[0].tag.split("}")[-1] for trigger in triggers] == \
        ["Repetition", "Repetition"]
    assert [node.tag.split("}")[-1] for node in triggers[0]] == [
        "Repetition", "StartBoundary", "ScheduleByWeek"]
    repetition = triggers[0][0]
    assert [node.tag.split("}")[-1] for node in repetition] == [
        "Interval", "Duration", "StopAtDurationEnd"]
    assert [node.text for node in repetition] == ["PT5M", "PT2H10M", "true"]


def test_sidecar_xml_has_no_repetition_block(paths):
    for task in _sidecar_tasks(paths):
        xml = task.to_xml()
        assert xml.count("<CalendarTrigger>") == 1
        assert "<Repetition>" not in xml
        assert "<Duration>" not in xml
        # Per-kind cap: sidecar tasks keep the short PT20M limit.
        assert "<ExecutionTimeLimit>PT20M</ExecutionTimeLimit>" in xml
        assert "PT2H30M" not in xml


def test_collector_wrapper_runs_the_bounded_sweep(paths):
    task = [t for t in _build(paths) if t.kind == "collector"][0]
    command = task.wrapper_lines()[2]
    collector = str(Path(paths["workdir"]) / "scripts" / "agent_minute_collect.py")

    assert f'"{collector}"' in command
    assert "--sweep-seconds 150" in command
    assert "--until 11:35,15:05" in command
    assert f'--minute-bars-db "{Path(paths["minute_bars_db"])}"' in command
    assert "--sync" not in command and "--live" not in command
    assert task.log_path.name == f"{COLLECTOR_NAME}.log"


def test_register_mode_defaults_to_xml():
    assert sched._build_parser().parse_args([]).register_mode == "xml"


def test_register_xml_default_writes_creates_and_deletes_temp_xml(
        paths, monkeypatch):
    _make_registerable(paths)
    seen = []

    def fake_run(argv):
        xml_path = Path(_value(argv, "/XML"))
        assert xml_path.exists()  # written before the /Create call
        seen.append({"argv": list(argv),
                     "xml": xml_path.read_text(encoding="utf-16")})
        return (0, "", "")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "register"))

    assert rc == 0
    assert len(seen) == 8
    for call, name in zip(seen, EXPECTED_NAMES):
        argv = call["argv"]
        assert argv[:2] == ["schtasks.exe", "/Create"]
        assert _value(argv, "/TN") == name
        assert _value(argv, "/XML") == str(
            _wrapper_dir(paths) / f"{name}.xml")
        assert argv[-1] == "/F"
        assert '<Task version="1.4"' in call["xml"]
    # Success deletes every temp XML; wrappers stay.
    assert list(_wrapper_dir(paths).glob("*.xml")) == []
    assert {p.name for p in _wrapper_dir(paths).glob("*.cmd")} == {
        f"{name}.cmd" for name in EXPECTED_NAMES}


def test_register_xml_keeps_the_temp_xml_and_reports_the_error(
        paths, monkeypatch, capsys):
    _make_registerable(paths)

    def fake_run(argv):
        return (5, "", "The task XML is malformed or invalid.")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "register"))

    assert rc == 5
    err = capsys.readouterr().err
    assert "The task XML is malformed or invalid." in err
    assert "no cli fallback" in err
    kept = sorted(p.name for p in _wrapper_dir(paths).glob("*.xml"))
    assert kept == ["FinAgent_Org_PreOpen.xml"]


def test_register_cli_mode_refuses_the_collector(paths, monkeypatch, capsys):
    """cli cannot express a repetition: fail closed, do not register a lie."""
    _make_registerable(paths)

    def boom(*args, **kwargs):
        raise AssertionError("a refused register must not reach schtasks")

    monkeypatch.setattr(sched, "_run", boom)

    rc = sched.main(_main_args(paths, "register", "--register-mode", "cli"))

    assert rc == 2
    err = capsys.readouterr().err
    assert "collector tasks need a repetition trigger" in err
    assert "--register-mode xml" in err
    assert list(_wrapper_dir(paths).glob("*.cmd")) == []


def test_print_cli_mode_marks_the_collector_as_xml_only(paths, capsys):
    rc = sched.main(_main_args(paths, "print", "--register-mode", "cli"))

    assert rc == 0
    out = capsys.readouterr().out
    create_lines = [line for line in out.splitlines()
                    if line.startswith("schtasks.exe /Create ")]
    assert len(create_lines) == 8
    assert ("# note: collector repetition triggers are XML-only; register "
            "with --register-mode xml") in out


# ------------------------------------------------------------------ print ---

def test_print_action_emits_wrappers_and_seven_create_commands_and_runs_nothing(
        paths, monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise AssertionError("print must not execute subprocess.run")

    monkeypatch.setattr(sched.subprocess, "run", boom)
    monkeypatch.setattr(sched, "_run", boom)

    rc = sched.main(_main_args(paths, "print"))

    assert rc == 0
    out = capsys.readouterr().out
    create_lines = [line for line in out.splitlines()
                    if line.startswith("schtasks.exe /Create ")]
    assert len(create_lines) == 8
    for line, name in zip(create_lines, EXPECTED_NAMES):
        assert f"/TN {name}" in line
        assert " /XML " in line  # default register mode is xml
        assert "/TR" not in line
    assert out.count("@echo off") == 8
    assert out.count("if not exist ") == 8
    assert out.count("exit /b %ERRORLEVEL%") == 8
    assert out.count("2>&1") == 8
    assert out.count('<Task version="1.4"') == 8
    for task in _build(paths):
        assert f"# wrapper: {task.wrapper}" in out
        assert f"# xml: {task.xml_path}" in out
        assert str(task.wrapper) in out
    # print is a dry run: it does not create the wrapper directory.
    assert not (Path(paths["workdir"]) / "logs").exists()


def test_print_cli_mode_shows_the_weekly_tr_form(paths, monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise AssertionError("print must not execute anything")

    monkeypatch.setattr(sched, "_run", boom)

    rc = sched.main(_main_args(paths, "print", "--register-mode", "cli"))

    assert rc == 0
    out = capsys.readouterr().out
    assert "<Task version" not in out
    create_lines = [line for line in out.splitlines()
                    if line.startswith("schtasks.exe /Create ")]
    assert len(create_lines) == 8
    for line, name in zip(create_lines, EXPECTED_NAMES):
        assert f"/TN {name}" in line
        assert '/TR "cmd.exe /c ' in line
        assert "/XML" not in line


# ------------------------------------------------------------------ dates ---

def test_fixed_mode_without_date_is_refused(paths, capsys):
    rc = sched.main([
        "--action", "print",
        "--date-mode", "fixed",
        "--python", paths["python"],
        "--workdir", paths["workdir"],
    ])
    assert rc == 2
    assert "requires --date" in capsys.readouterr().err


def test_malformed_fixed_date_is_refused(paths, capsys):
    rc = sched.main([
        "--action", "print",
        "--date-mode", "fixed",
        "--date", "2026-13-40",
        "--python", paths["python"],
        "--workdir", paths["workdir"],
    ])
    assert rc == 2
    assert "YYYY-MM-DD" in capsys.readouterr().err


def test_explicit_python_is_never_overridden(paths):
    tasks = _build(paths, python=r"C:\elsewhere\python.exe")
    assert tasks[0].command[0] == str(Path(r"C:\elsewhere\python.exe"))


# -------------------------------------------------------------- preflight ---

def test_missing_inputs_flags_absent_scripts_and_python(tmp_path):
    sidecar = tmp_path / "scripts" / "agent_org_daily.py"
    collector = tmp_path / "scripts" / "agent_minute_collect.py"
    gate = tmp_path / "scripts" / "agent_org_daily_gate.py"
    valuation = tmp_path / "collect_valuation_baostock.py"
    python = tmp_path / "python.exe"
    assert sched.missing_inputs(workdir=tmp_path, python=str(python)) == [
        str(sidecar), str(collector), str(gate), str(valuation), str(python)]

    sidecar.parent.mkdir()
    sidecar.write_text("", encoding="utf-8")
    collector.write_text("", encoding="utf-8")
    gate.write_text("", encoding="utf-8")
    valuation.write_text("", encoding="utf-8")
    python.write_text("", encoding="utf-8")
    assert sched.missing_inputs(workdir=tmp_path, python=str(python)) == []


def test_register_refuses_missing_python_before_writing_any_wrapper(
        paths, monkeypatch, capsys):
    """Both scripts exist; the interpreter does not. Nothing is written."""
    sidecar = Path(paths["workdir"]) / "scripts" / "agent_org_daily.py"
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text("", encoding="utf-8")
    (sidecar.parent / "agent_minute_collect.py").write_text("", encoding="utf-8")
    (sidecar.parent / "agent_org_daily_gate.py").write_text("", encoding="utf-8")
    (Path(paths["workdir"]) / "collect_valuation_baostock.py").write_text(
        "", encoding="utf-8")

    def boom(*args, **kwargs):
        raise AssertionError("register must not reach schtasks")

    monkeypatch.setattr(sched.subprocess, "run", boom)
    monkeypatch.setattr(sched, "_run", boom)

    rc = sched.main(_main_args(paths, "register"))

    assert rc == 2
    assert "python.exe" in capsys.readouterr().err
    assert not _wrapper_dir(paths).exists()


def test_register_writes_wrappers_then_creates_the_seven_tasks(
        paths, monkeypatch):
    _make_registerable(paths)
    seen = []

    def fake_run(argv):
        seen.append(list(argv))
        return (0, "", "")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "register"))

    assert rc == 0
    assert len(seen) == 8
    assert all(argv[0] == "schtasks.exe" and argv[1] == "/Create"
               for argv in seen)
    names = {_value(argv, "/TN") for argv in seen}
    assert names == set(EXPECTED_NAMES)

    written = {p.name for p in _wrapper_dir(paths).glob("*.cmd")}
    assert written == {f"{name}.cmd" for name in EXPECTED_NAMES}
    sample = _wrapper_dir(paths) / "FinAgent_Org_PreOpen.cmd"
    assert sample.read_bytes().startswith(b"@echo off\r\n")


def test_register_overwrites_a_leftover_wrapper(paths, monkeypatch):
    """remove may leave an orphan wrapper; the next register replaces it."""
    _make_registerable(paths)
    wrapper_dir = _wrapper_dir(paths)
    wrapper_dir.mkdir(parents=True)
    stale = wrapper_dir / "FinAgent_Org_PreOpen.cmd"
    stale.write_bytes(b"stale wrapper\r\n")

    monkeypatch.setattr(sched, "_run", lambda argv: (0, "", ""))

    rc = sched.main(_main_args(paths, "register"))

    assert rc == 0
    raw = stale.read_bytes()
    assert raw.startswith(b"@echo off\r\n")
    assert b"--sync preopen" in raw
    assert b"stale" not in raw


# ------------------------------------------------------------------- list ---

def test_list_reports_present_count_and_fails_when_incomplete(
        paths, monkeypatch, capsys):
    def fake_run(argv):
        name = _value(argv, "/TN")
        return (0 if name != "FinAgent_Org_Night" else 1, "", "")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "list"))

    assert rc == 1
    assert "present: 7/8" in capsys.readouterr().out


def test_list_succeeds_when_all_seven_are_present(paths, monkeypatch, capsys):
    monkeypatch.setattr(sched, "_run", lambda argv: (0, "", ""))

    rc = sched.main(_main_args(paths, "list"))

    assert rc == 0
    assert "present: 8/8" in capsys.readouterr().out


# ----------------------------------------------------------------- remove ---

def test_remove_keeps_wrappers_when_query_reports_rc1(
        paths, monkeypatch, capsys):
    """rc 1 is schtasks' generic error exit, not a confirmed absence."""
    tasks = _write_wrappers(paths)
    deletes = []

    def fake_run(argv):
        if "/Query" in argv:
            return (1, "", "not found")
        deletes.append(list(argv))
        return (0, "", "")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "remove"))

    assert rc == 0
    assert deletes == []
    assert "(wrapper kept: no confirmed deletion)" in capsys.readouterr().out
    assert all(task.wrapper.exists() for task in tasks)


@pytest.mark.parametrize("query_rc", [124, 5])
def test_remove_keeps_wrappers_and_fails_when_query_state_is_unknown(
        paths, monkeypatch, capsys, query_rc):
    """A timeout / access error must not be read as an absence."""
    tasks = _write_wrappers(paths)
    deletes = []

    def fake_run(argv):
        if "/Query" in argv:
            return (query_rc, "", "rpc down")
        deletes.append(list(argv))
        return (0, "", "")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "remove"))

    err = capsys.readouterr().err
    assert rc == 1
    assert deletes == []
    assert "keeping wrapper" in err
    assert f"query rc {query_rc}" in err
    assert all(task.wrapper.exists() for task in tasks)


def test_remove_keeps_the_wrapper_of_a_task_whose_delete_failed(
        paths, monkeypatch, capsys):
    tasks = {task.name: task for task in _write_wrappers(paths)}

    def fake_run(argv):
        name = _value(argv, "/TN")
        if "/Query" in argv:
            return (0, "", "")  # every task is present
        if name == "FinAgent_Org_PreOpen":
            return (5, "", "delete boom")
        return (0, "", "")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "remove"))

    assert rc == 1
    assert "delete boom" in capsys.readouterr().err
    # Present + failed delete: wrapper kept. Present + deleted: wrapper gone.
    assert tasks["FinAgent_Org_PreOpen"].wrapper.exists()
    for name, task in tasks.items():
        if name != "FinAgent_Org_PreOpen":
            assert not task.wrapper.exists()


def test_remove_succeeds_when_a_present_task_is_deleted(paths, monkeypatch):
    tasks = {task.name: task for task in _write_wrappers(paths)}

    def fake_run(argv):
        if "/Query" in argv:
            return (0, "", "")
        return (0, "", "")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "remove"))

    assert rc == 0
    assert all(not task.wrapper.exists() for task in tasks.values())


def test_build_does_not_touch_the_filesystem(paths):
    workdir = Path(paths["workdir"])
    _build(paths)
    assert not workdir.exists()
    assert not (workdir / "scripts" / "agent_org_daily.py").exists()


# -------------------------------------------------------------------- _run ---

def test_run_uses_a_30_second_timeout(monkeypatch):
    seen = {}

    class Proc:
        returncode = 0
        stdout = b""
        stderr = b""

    def fake_run(argv, capture_output, timeout):
        seen["argv"] = argv
        seen["capture_output"] = capture_output
        seen["timeout"] = timeout
        return Proc()

    monkeypatch.setattr(sched.subprocess, "run", fake_run)

    assert sched._run(["schtasks.exe", "/Query", "/TN", "X"]) == (0, "", "")
    assert seen["capture_output"] is True
    assert seen["timeout"] == 30


def test_run_reports_a_timeout_instead_of_raising(monkeypatch):
    def fake_run(argv, capture_output, timeout):
        raise sched.subprocess.TimeoutExpired(cmd=argv, timeout=timeout)

    monkeypatch.setattr(sched.subprocess, "run", fake_run)

    rc, _out, err = sched._run(["schtasks.exe", "/Query", "/TN", "X"])
    assert rc == 124
    assert "timeout after 30s" in err


# --------------------------------------------------------------- notify ----

def test_notify_flag_is_appended_to_sidecar_tasks_only(paths):
    assert all("--notify" not in t.command for t in _build(paths))
    assert all("--notify" not in t.wrapper_text() for t in _build(paths))
    for task in _sidecar_tasks(paths, notify=True):
        assert task.command[-1] == "--notify"
        assert " --notify >> " in task.wrapper_lines()[2]
    for task in _sidecar_tasks(paths, llm=True, notify=True):
        assert list(task.command[-2:]) == ["--llm", "--notify"]
        assert " --llm --notify >> " in task.wrapper_lines()[2]
    collector = [t for t in _build(paths, notify=True)
                 if t.kind == "collector"][0]
    assert "--notify" not in collector.command
    assert "--notify" not in collector.wrapper_text()


def test_main_passes_notify_through_to_every_sidecar_wrapper(paths, capsys):
    rc = sched.main(_main_args(paths, "print", "--notify"))

    assert rc == 0
    out = capsys.readouterr().out
    assert out.count("--notify") == 5  # five sidecar tasks, not the collector


# ----------------------------------------------------------------- live ----

def _tasks_of_kind(tasks, kind):
    return [task for task in tasks if task.kind == kind]


def test_live_flag_is_appended_to_sidecar_tasks_only(paths):
    assert all("--live" not in t.command for t in _build(paths))
    assert all("--live" not in t.wrapper_text() for t in _build(paths))
    for task in _sidecar_tasks(paths, live=True):
        assert task.command[-1] == "--live"
        assert " --live >> " in task.wrapper_lines()[2]
        # A scheduled task has no human per day: never --confirm-live.
        assert "--confirm-live" not in task.command
        assert "--confirm-live" not in task.wrapper_text()
    for task in _sidecar_tasks(paths, llm=True, notify=True, live=True):
        assert list(task.command[-3:]) == ["--llm", "--notify", "--live"]
        assert " --llm --notify --live >> " in task.wrapper_lines()[2]
    for kind in ("collector", "gate"):
        for task in _tasks_of_kind(_build(paths, live=True), kind):
            assert "--live" not in task.command
            assert "--live" not in task.wrapper_text()


def test_live_print_shows_it_on_exactly_the_five_sidecars(paths, capsys):
    rc = sched.main(_main_args(paths, "print", "--live"))

    assert rc == 0
    out = capsys.readouterr().out
    assert out.count("--live") == 5  # five sidecar tasks, not collector/gate
    assert "--confirm-live" not in out
    assert all(len(t.tr) < TR_CAP for t in _build(paths, live=True))


def test_live_register_writes_live_wrappers_for_the_five_sidecars(
        paths, monkeypatch, capsys):
    _make_registerable(paths)
    seen: list[list[str]] = []

    def fake_run(argv):
        seen.append(list(argv))
        return (0, "", "")

    monkeypatch.setattr(sched, "_run", fake_run)

    rc = sched.main(_main_args(paths, "register", "--live"))

    assert rc == 0
    assert len(seen) == 8  # five sidecar + collector + gate + valuation
    sidecar_names = EXPECTED_NAMES[:5]
    wrappers = {}
    for name in EXPECTED_NAMES:
        body = (_wrapper_dir(paths) / f"{name}.cmd").read_bytes()
        wrappers[name] = body.decode("utf-8", errors="replace")
    for name in sidecar_names:
        assert "--live" in wrappers[name]
        assert "--confirm-live" not in wrappers[name]
    for name in EXPECTED_NAMES[5:]:
        assert "--live" not in wrappers[name]


def test_sidecar_log_dir_is_passed_to_the_five_sidecars(paths, tmp_path):
    """The live demotion check must read the dir the wrapper appends to."""
    custom = tmp_path / "custom-logs"
    default = Path(paths["workdir"]) / "logs" / "agent_org"
    for task in _sidecar_tasks(paths, log_dir=str(custom)):
        assert _value(task.command, "--log-dir") == str(custom)
        assert "--log-dir" in task.wrapper_command
        assert str(custom) in task.wrapper_command
    # Always explicit: the resolved dir, never an implicit sidecar default.
    for task in _sidecar_tasks(paths):
        assert _value(task.command, "--log-dir") == str(default)
    # Live + custom keeps --live last and still carries the dir.
    for task in _sidecar_tasks(paths, log_dir=str(custom), live=True):
        assert task.command[-1] == "--live"
        assert _value(task.command, "--log-dir") == str(custom)
    tasks = _build(paths, log_dir=str(custom))
    gate = _tasks_of_kind(tasks, "gate")[0]
    assert _value(gate.command, "--log-dir") == str(custom)
    collector = _tasks_of_kind(tasks, "collector")[0]
    assert "--log-dir" not in collector.command


def test_valuation_task_is_a_plain_data_script_with_an_rss_cap(paths):
    task = next(t for t in _build(paths) if t.name == "FinAgent_Valuation")
    assert task.kind == "data"
    assert task.run_time == "01:10"
    assert _value(task.command, "--max-rss-mb") == "700"
    for forbidden in ("--sync", "--live", "--confirm-live", "--notify", "--llm"):
        assert forbidden not in task.command
    assert "collect_valuation_baostock.py" in task.wrapper_command
    assert "--max-rss-mb 700" in task.wrapper_command
    assert task.execution_time_limit == "PT30M"
