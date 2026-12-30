r"""Register/list/remove the seven weekday Windows Task Scheduler tasks for the
org sidecar (``scripts/agent_org_daily.py``), the minute collector
(``scripts/agent_minute_collect.py``) and the daily gate
(``scripts/agent_org_daily_gate.py``).

This helper only drives ``schtasks.exe``. It never runs a sync, never opens a
database, and never writes ``sim_*`` / event tables. ``--action print`` (the
default) is a dry run: it prints the wrapper path, the wrapper content and the
exact ``schtasks.exe /Create`` command for each task, without executing anything.

Short ``/TR`` wrapper
---------------------
``schtasks /TR`` is capped at 261 characters, but the full sidecar command line
(python + script + three DB paths) is ~290 characters. Each task therefore points
at a small ``<TaskName>.cmd`` wrapper (default ``logs/agent_org_tasks/``) and its
``/TR`` is only ``cmd.exe /c <wrapper path>``, e.g.::

    @echo off
    if not exist "C:\...\logs\agent_org" mkdir "C:\...\logs\agent_org"
    "C:\...\python.exe" -X utf8 "C:\...\agent_org_daily.py" --sync preopen --control-db "D:\..." --market-db "D:\..." --minute-bars-db "D:\..." >> "C:\...\logs\agent_org\FinAgent_Org_PreOpen.log" 2>&1
    exit /b %ERRORLEVEL%

Stdout/stderr are appended per task (across days) to the log file on the
command line itself, so the sidecar's JSON summary survives and the exit code is
unchanged. The guard line creates the log directory (``--log-dir``, default
``logs/agent_org/``) if it is missing; ``register`` also creates it. Logs are
appended forever: rotation is out of scope here.

The wrapper directory is git-ignored (``logs/``), created by ``register``, and
must persist for the tasks to work. Wrappers use CRLF line endings and the OEM
code page (``oem``, then ``mbcs``, then UTF-8). A literal ``%`` in a command
path is doubled (``%%``) so batch expansion cannot eat it, and a ``%`` in the
wrapper or log path is refused rather than guessed at.

Registration modes
------------------
``--register-mode xml`` (default) writes a Task Scheduler 1.4 definition per
task (UTF-16 with BOM) next to its wrapper and registers it with
``schtasks /Create /XML``. The XML pins MultipleInstancesPolicy IgnoreNew,
battery-start allowed, StartWhenAvailable, no network requirement, a per-kind
execution limit (PT20M for sidecar tasks, PT2H30M for the session-long
collector), restart-on-failure (PT5M, 2 attempts), Mon-Fri weekly at the
sync time, InteractiveToken / LeastPrivilege for the current user, and the
action ``cmd.exe /c "<wrapper>"``. The temp XML is deleted after a successful
create and kept on failure for diagnosis. ``cli`` keeps the older
``/Create /SC WEEKLY ... /TR`` form. An XML failure is reported verbatim; there
is no silent fallback to cli.

Each sidecar task runs one sync point at a fixed local (Beijing) clock time on
MON-FRI::

    FinAgent_Org_PreOpen   08:00  --sync preopen
    FinAgent_Org_Midday    12:05  --sync midday
    FinAgent_Org_Decision  14:45  --sync decision
    FinAgent_Org_Close     18:05  --sync close
    FinAgent_Org_Night     20:05  --sync night

The sidecar itself is shadow-only, so these tasks preserve the shadow posture;
they do not touch the live execution switches in ``docs/agent-org-runbook.md``.
``register`` fails closed when the sidecar or the interpreter is absent, before
writing any wrapper.

The sixth task, ``FinAgent_Org_MinuteCollect`` (``kind="collector"``), keeps
the minute-bar feed full while no daemon is scanning: it runs
``scripts/agent_minute_collect.py --sweep-seconds 150 --until 11:35,15:05``
inside two ``CalendarTrigger`` entries, 09:25 and 12:55, each repeating every
``PT5M`` for ``PT2H10M`` (09:25+2h10m = 11:35, 12:55+2h10m = 15:05). Task
Scheduler's ``IgnoreNew`` means the repeats only start a new process when the
previous one has died: the repetition is a crash restart, not a heartbeat.
That task uses no ``--sync`` and no ``--live`` (it never writes an order or a
``sim_*`` table) and it is XML-only: ``--register-mode cli`` cannot express a
repetition, so registering the collector in cli mode is refused rather than
silently registered without one.

The seventh task, ``FinAgent_Org_Gate`` (``kind="gate"``), runs the nightly
daily gate (``scripts/agent_org_daily_gate.py``) at 21:30 MON-FRI, after the
night sync (20:05) has had time to finish. It takes ``--control-db``,
``--market-db`` and ``--log-dir``: no ``--sync``, no ``--live``, no ``--llm``,
no ``--notify`` and no ``--date``. ``--market-db`` is passed explicitly so a
non-default market DB is honored by the demotion write. The gate judges the
day's five syncs, alerts a human on failure and demotes an armed live window;
it is a plain weekly trigger with a PT20M execution cap.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import date as _date
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

# Run-from-anywhere default workdir (same convention as scripts/agent_org_daily.py).
ROOT = Path(__file__).resolve().parents[1]

DEFAULT_PYTHON = Path(
    r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
DEFAULT_CONTROL_DB = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_MINUTE_BARS_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"

SIDECAR_RELPATH = Path("scripts") / "agent_org_daily.py"
COLLECTOR_RELPATH = Path("scripts") / "agent_minute_collect.py"
GATE_RELPATH = Path("scripts") / "agent_org_daily_gate.py"
WRAPPER_DIR_RELPATH = Path("logs") / "agent_org_tasks"
LOG_DIR_RELPATH = Path("logs") / "agent_org"
WEEKDAYS = "MON,TUE,WED,THU,FRI"

# The sixth task: a bounded minute-bar sweep with a repeating trigger.
COLLECTOR_TASK_NAME = "FinAgent_Org_MinuteCollect"
# (The collector is sixth; the gate is seventh, defined below.)
COLLECTOR_SWEEP_SECONDS = 150
COLLECTOR_UNTIL = "11:35,15:05"
COLLECTOR_MAX_RSS_MB = "600"
# (local start time, repetition interval, repetition duration). Both entries
# end exactly at their session boundary: 09:25+2h10m = 11:35, 12:55+2h10m = 15:05.
COLLECTOR_TRIGGERS: tuple[tuple[str, str, str], ...] = (
    ("09:25", "PT5M", "PT2H10M"),
    ("12:55", "PT5M", "PT2H10M"),
)

# The seventh task: the nightly daily gate, after the night sync.
GATE_TASK_NAME = "FinAgent_Org_Gate"
GATE_RUN_TIME = "21:30"

# Eighth task: the Baostock valuation collector, run in the small hours (01:10)
# after the evening jobs have finished and before the 02:00-02:40 database and
# futures maintenance windows. It is a plain data script: no --sync, no --live,
# no --notify. The RSS cap makes a runaway collection a visible rc 3 instead of
# an OS kill while the machine is asleep.
VALUATION_TASK_NAME = "FinAgent_Valuation"
VALUATION_RUN_TIME = "01:10"
VALUATION_RELPATH = Path("collect_valuation_baostock.py")
VALUATION_MAX_RSS_MB = "700"
DATA_TIME_LIMIT = "PT30M"

KIND_SIDECAR = "sidecar"
KIND_COLLECTOR = "collector"
KIND_GATE = "gate"
KIND_DATA = "data"
TASK_KINDS = (KIND_SIDECAR, KIND_COLLECTOR, KIND_GATE, KIND_DATA)

# Execution caps. A sidecar sync finishes in minutes; the collector runs for the
# whole session, so PT20M would kill it every 20 minutes mid-sweep. 2h30m covers
# the longer (afternoon) 2h10m trigger window with headroom.
SIDECAR_TIME_LIMIT = "PT20M"
COLLECTOR_TIME_LIMIT = "PT2H30M"

# Documented cap on the schtasks /TR value (the wrapper keeps us far below it).
TR_MAX_CHARS = 261
RUN_TIMEOUT_SECONDS = 30

# (task name, --sync value, local start time HH:MM)
SCHEDULE_POINTS: tuple[tuple[str, str, str], ...] = (
    ("FinAgent_Org_PreOpen", "preopen", "08:00"),
    ("FinAgent_Org_Midday", "midday", "12:05"),
    ("FinAgent_Org_Decision", "decision", "14:45"),
    ("FinAgent_Org_Close", "close", "18:05"),
    ("FinAgent_Org_Night", "night", "20:05"),
)

ACTION_CHOICES = ("print", "register", "list", "remove")
DATE_MODE_CHOICES = ("today", "fixed")
REGISTER_MODE_CHOICES = ("cli", "xml")

# Task Scheduler XML (version 1.4; written UTF-16 with a BOM).
TASK_XML_NS = "http://schemas.microsoft.com/windows/2004/02/mit/task"
TASK_XML_VERSION = "1.4"
WEEKDAY_ELEMENTS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")


def _win_path(value) -> str:
    """Normalize a path to the native Windows string form (accepts ``/``)."""
    return str(Path(value))


def _quote(value) -> str:
    """Quote one path for a batch wrapper.

    ``%`` expands even inside double quotes in a batch file, so a literal
    percent in a path must be doubled. Only path values go through here; flag
    values (``--sync`` etc.) are never touched.
    """
    return '"' + str(value).replace("%", "%%") + '"'


# ``cmd.exe`` reads batch files in the OEM code page. ``oem`` exists on Windows;
# ``mbcs`` is the ANSI page (NOT the same thing) and is only a second try, then
# UTF-8. Never assume ANSI == OEM.
WRAPPER_ENCODINGS = ("oem", "mbcs", "utf-8")


def _encode_wrapper(text: str, *,
                    encodings: tuple[str, ...] = WRAPPER_ENCODINGS) -> bytes:
    """Encode wrapper bytes: ``oem``, then ``mbcs``, then UTF-8.

    Each codec is tried in order; a missing codec or an unencodable character
    moves to the next one instead of raising.
    """
    for encoding in encodings:
        try:
            return text.encode(encoding)
        except (LookupError, UnicodeEncodeError):
            continue
    # UTF-8 is in the default chain and cannot fail for a normal str; this only
    # guards a caller that passes a custom chain.
    return text.encode("utf-8")


def resolve_python(explicit: str | None) -> str:
    """The interpreter for the tasks.

    An explicit ``--python`` always wins (it is never overridden). Otherwise the
    documented Python 3.11 path is used when it exists, with ``sys.executable``
    as the last-resort fallback on a machine that has it elsewhere. That fallback
    may be a *different* Python than 3.11; ``register`` accepts it because the
    file exists on disk (``missing_inputs``).
    """
    if explicit:
        return _win_path(explicit)
    if DEFAULT_PYTHON.exists():
        return _win_path(DEFAULT_PYTHON)
    return _win_path(sys.executable)


def current_principal_user() -> str | None:
    """The expanded ``DOMAIN\\user`` for the XML ``UserId``.

    Task Scheduler does not expand environment variables in task XML, so the
    literal ``%USERDOMAIN%\\%USERNAME%`` cannot be used: it must be resolved
    here. With an empty USERDOMAIN the leading backslash is dropped. Without a
    USERNAME there is no valid user to name, so the caller omits the whole
    ``<Principals>`` block instead of emitting a bogus identity.
    """
    domain = os.environ.get("USERDOMAIN", "").strip()
    user = os.environ.get("USERNAME", "").strip()
    if not user:
        return None
    return f"{domain}\\{user}" if domain else user


def _validated_date(raw: str) -> str:
    try:
        return _date.fromisoformat(raw).isoformat()
    except ValueError as exc:
        raise ValueError(f"--date must be YYYY-MM-DD, got {raw!r}") from exc


def missing_inputs(*, workdir, python) -> list[str]:
    """Files the tasks need but that are absent.

    ``register`` fails closed on this list *before writing any wrapper*: a task
    pointing at a missing script/interpreter registers successfully and then
    fails silently every morning. ``python`` must be an existing file
    (``os.path.isfile``), not merely a name on PATH.
    """
    missing: list[str] = []
    sidecar = Path(workdir) / SIDECAR_RELPATH
    if not sidecar.is_file():
        missing.append(str(sidecar))
    collector = Path(workdir) / COLLECTOR_RELPATH
    if not collector.is_file():
        missing.append(str(collector))
    gate = Path(workdir) / GATE_RELPATH
    if not gate.is_file():
        missing.append(str(gate))
    valuation = Path(workdir) / VALUATION_RELPATH
    if not valuation.is_file():
        missing.append(str(valuation))
    if not os.path.isfile(str(python)):
        missing.append(str(python))
    return missing


@dataclass(frozen=True)
class Trigger:
    """One ``CalendarTrigger``: a weekly start time and optional repetition.

    ``repetition_interval`` / ``repetition_duration`` are ISO-8601 durations
    (``PT5M`` / ``PT2H10M``); both are emitted only when non-empty, so a plain
    sidecar task keeps the exact trigger block it had before.
    """

    run_time: str
    repetition_interval: str | None = None
    repetition_duration: str | None = None

    def repetition_xml(self) -> str:
        if not (self.repetition_interval and self.repetition_duration):
            return ""
        return (
            "      <Repetition>\n"
            f"        <Interval>{_xml_escape(self.repetition_interval)}</Interval>\n"
            f"        <Duration>{_xml_escape(self.repetition_duration)}</Duration>\n"
            "        <StopAtDurationEnd>true</StopAtDurationEnd>\n"
            "      </Repetition>\n"
        )


@dataclass(frozen=True)
class TaskDef:
    """One Task Scheduler task, its wrapper file, and the sidecar command."""

    name: str
    sync: str
    run_time: str
    command: tuple[str, ...]
    wrapper: Path
    wrapper_command: str
    start_boundary: str
    principal_user: str | None
    log_path: Path
    weekdays: str = WEEKDAYS
    kind: str = KIND_SIDECAR
    triggers: tuple[Trigger, ...] = ()
    execution_time_limit: str = SIDECAR_TIME_LIMIT

    @property
    def tr(self) -> str:
        """The ``/TR`` value: a short ``cmd.exe /c <wrapper>`` invocation."""
        return "cmd.exe /c " + subprocess.list2cmdline([str(self.wrapper)])

    @property
    def xml_path(self) -> Path:
        return self.wrapper.with_suffix(".xml")

    @property
    def effective_triggers(self) -> tuple[Trigger, ...]:
        """Explicit triggers, or the single weekly trigger from ``run_time``."""
        return self.triggers or (Trigger(self.run_time),)

    def _trigger_xml(self, trigger: Trigger) -> str:
        day = self.start_boundary.split("T", 1)[0]
        start = f"{day}T{trigger.run_time}:00"
        days = "\n".join(f"          <{day_name} />" for day_name in WEEKDAY_ELEMENTS)
        # Element order is the task-scheduler schema order (TriggerBaseType
        # puts Repetition before StartBoundary, then the weekly schedule);
        # `schtasks /Query /XML` on this machine exports it in that order.
        return (
            "    <CalendarTrigger>\n"
            f"{trigger.repetition_xml()}"
            f"      <StartBoundary>{_xml_escape(start)}</StartBoundary>\n"
            "      <ScheduleByWeek>\n"
            "        <WeeksInterval>1</WeeksInterval>\n"
            "        <DaysOfWeek>\n"
            f"{days}\n"
            "        </DaysOfWeek>\n"
            "      </ScheduleByWeek>\n"
            "    </CalendarTrigger>\n"
        )

    def to_xml(self) -> str:
        """The Task Scheduler 1.4 definition (no credentials, no live switch).

        Mirrors the element order schtasks itself emits. The action runs
        ``cmd.exe /c "<wrapper>"`` so all sidecar flags stay in the wrapper.
        A collector task carries one ``CalendarTrigger`` per run with a
        ``Repetition`` block; a sidecar task keeps its single plain trigger.
        """
        wrapper = _xml_escape(str(self.wrapper))
        if self.principal_user:
            principal = _xml_escape(self.principal_user)
            principals = (
                "  <Principals>\n"
                '    <Principal id="Author">\n'
                f"      <UserId>{principal}</UserId>\n"
                "      <LogonType>InteractiveToken</LogonType>\n"
                "      <RunLevel>LeastPrivilege</RunLevel>\n"
                "    </Principal>\n"
                "  </Principals>\n"
            )
        else:
            # No expanded user available: omit the block rather than name a
            # bogus identity (Task Scheduler does not expand %VARS% in XML).
            principals = ""
        triggers = "".join(self._trigger_xml(trigger)
                           for trigger in self.effective_triggers)
        return (
            '<?xml version="1.0" encoding="UTF-16"?>\n'
            f'<Task version="{TASK_XML_VERSION}" xmlns="{TASK_XML_NS}">\n'
            f"{principals}"
            "  <Settings>\n"
            "    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>\n"
            "    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>\n"
            "    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>\n"
            "    <StartWhenAvailable>true</StartWhenAvailable>\n"
            "    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>\n"
            f"    <ExecutionTimeLimit>{_xml_escape(self.execution_time_limit)}"
            "</ExecutionTimeLimit>\n"
            "    <Enabled>true</Enabled>\n"
            "    <RestartOnFailure>\n"
            "      <Interval>PT5M</Interval>\n"
            "      <Count>2</Count>\n"
            "    </RestartOnFailure>\n"
            "  </Settings>\n"
            "  <Triggers>\n"
            f"{triggers}"
            "  </Triggers>\n"
            '  <Actions Context="Author">\n'
            "    <Exec>\n"
            "      <Command>cmd.exe</Command>\n"
            f'      <Arguments>/c "{wrapper}"</Arguments>\n'
            "    </Exec>\n"
            "  </Actions>\n"
            "</Task>\n"
        )

    def to_xml_bytes(self) -> bytes:
        """UTF-16 with a BOM, the encoding Task Scheduler expects."""
        return self.to_xml().encode("utf-16")

    def create_xml_argv(self, xml_path) -> list[str]:
        return ["schtasks.exe", "/Create", "/TN", self.name,
                "/XML", str(xml_path), "/F"]

    def wrapper_lines(self) -> list[str]:
        """The wrapper body.

        The guard creates the log directory first: ``>>`` fails before the
        sidecar runs if the directory is missing. ``mkdir``'s errorlevel is
        overwritten by the command line (a failing mkdir then makes ``>>`` fail
        visibly), so ``exit /b %ERRORLEVEL%`` still returns the sidecar's own
        exit code. Stdout/stderr are appended per task, across days.
        """
        log_dir = _quote(self.log_path.parent)
        redirect = f"{self.wrapper_command} >> {_quote(self.log_path)} 2>&1"
        return [
            "@echo off",
            f"if not exist {log_dir} mkdir {log_dir}",
            redirect,
            "exit /b %ERRORLEVEL%",
        ]

    def wrapper_text(self) -> str:
        """The wrapper file body, with CRLF line endings."""
        return "\r\n".join(self.wrapper_lines()) + "\r\n"

    def write_wrapper(self) -> Path:
        self.wrapper.parent.mkdir(parents=True, exist_ok=True)
        self.wrapper.write_bytes(_encode_wrapper(self.wrapper_text()))
        return self.wrapper

    def create_argv(self) -> list[str]:
        return [
            "schtasks.exe", "/Create", "/TN", self.name,
            "/SC", "WEEKLY", "/D", self.weekdays, "/ST", self.run_time,
            "/TR", self.tr, "/F",
        ]

    def query_argv(self) -> list[str]:
        return ["schtasks.exe", "/Query", "/TN", self.name]

    def delete_argv(self) -> list[str]:
        return ["schtasks.exe", "/Delete", "/TN", self.name, "/F"]

    def render(self) -> str:
        """The printed form; parses back to exactly ``create_argv()``."""
        return subprocess.list2cmdline(self.create_argv())


def build_tasks(*, python, workdir, control_db, market_db, minute_bars_db,
                wrapper_dir=None, log_dir=None, llm: bool = False,
                trade_date: str | None = None,
                notify: bool = False, live: bool = False) -> list[TaskDef]:
    """Build the seven task definitions (five sidecar syncs + collector + gate).

    Pure apart from the wrapper/log path strings: no directory is created and no
    file is written. ``trade_date`` is ``None`` for ``--date-mode today`` (no
    ``--date`` flag, so the sidecar resolves the run date itself) or a
    ``YYYY-MM-DD`` string for ``--date-mode fixed``.

    ``--llm`` / ``--notify`` / ``--live`` / ``--date`` apply to the sidecar
    tasks only: the collector and the gate take none of them (they never
    propose, notify, execute or back-date). ``--live`` is appended to the five
    sidecar commands and wrappers -- never ``--confirm-live``: the sidecar
    authorises each live run from the operator-armed window (or refuses).
    ``--log-dir`` is passed to the five sidecars (and to the gate) so the live
    demotion precondition reads the same directory the wrapper appends to.

    Raises ``ValueError`` when a ``/TR`` value would reach the 261-char cap, or
    when the wrapper/log path contains ``%`` (cmd would expand it).
    """
    py = _win_path(python)
    workroot = Path(workdir)
    sidecar = _win_path(workroot / SIDECAR_RELPATH)
    collector_script = _win_path(workroot / COLLECTOR_RELPATH)
    gate_script = _win_path(workroot / GATE_RELPATH)
    valuation_script = _win_path(workroot / VALUATION_RELPATH)
    control = _win_path(control_db)
    market = _win_path(market_db)
    bars = _win_path(minute_bars_db)
    start_date = trade_date or _date.today().isoformat()
    principal_user = current_principal_user()
    out_dir = Path(wrapper_dir) if wrapper_dir else workroot / WRAPPER_DIR_RELPATH
    log_out_dir = Path(log_dir) if log_dir else workroot / LOG_DIR_RELPATH
    if "%" in str(out_dir):
        # /TR is executed by cmd, which expands %VAR% even inside quotes; a
        # percent in the wrapper path cannot be made safe by doubling here.
        raise ValueError(
            "wrapper path contains '%', pass --wrapper-dir without it")
    if "%" in str(log_out_dir):
        raise ValueError(
            "log dir path contains '%', pass --log-dir without it")

    tasks: list[TaskDef] = []
    for name, sync, run_time in SCHEDULE_POINTS:
        command = [
            py, "-X", "utf8", sidecar, "--sync", sync,
            "--control-db", control,
            "--market-db", market,
            "--minute-bars-db", bars,
            # The live demotion precondition reads the previous day's verdict
            # from this dir; it must be the same dir the wrapper appends to.
            "--log-dir", str(log_out_dir),
        ]
        wrapper_command = (
            f"{_quote(py)} -X utf8 {_quote(sidecar)} --sync {sync}"
            f" --control-db {_quote(control)}"
            f" --market-db {_quote(market)}"
            f" --minute-bars-db {_quote(bars)}"
            f" --log-dir {_quote(str(log_out_dir))}"
        )
        if trade_date:
            command += ["--date", trade_date]
            wrapper_command += f" --date {trade_date}"
        if llm:
            command += ["--llm"]
            wrapper_command += " --llm"
        if notify:
            # After --llm: the sidecar's option order is date, llm, notify.
            command += ["--notify"]
            wrapper_command += " --notify"
        if live:
            # Live is authorised per run by the armed window; never add
            # --confirm-live to a scheduled task (there is no human per day).
            command += ["--live"]
            wrapper_command += " --live"

        task = TaskDef(
            name=name, sync=sync, run_time=run_time, command=tuple(command),
            wrapper=out_dir / f"{name}.cmd", wrapper_command=wrapper_command,
            start_boundary=f"{start_date}T{run_time}:00",
            principal_user=principal_user,
            log_path=log_out_dir / f"{name}.log")
        if len(task.tr) >= TR_MAX_CHARS:
            raise ValueError(
                f"/TR for {name} would be {len(task.tr)} chars, at/over the "
                f"schtasks cap of {TR_MAX_CHARS}; shorten --wrapper-dir/--workdir")
        tasks.append(task)

    collector_command = [
        py, "-X", "utf8", collector_script,
        "--sweep-seconds", str(COLLECTOR_SWEEP_SECONDS),
        "--until", COLLECTOR_UNTIL,
        "--max-rss-mb", COLLECTOR_MAX_RSS_MB,
        "--control-db", control,
        "--market-db", market,
        "--minute-bars-db", bars,
    ]
    collector_wrapper_command = (
        f"{_quote(py)} -X utf8 {_quote(collector_script)}"
        f" --sweep-seconds {COLLECTOR_SWEEP_SECONDS}"
        f" --until {COLLECTOR_UNTIL}"
        f" --max-rss-mb {COLLECTOR_MAX_RSS_MB}"
        f" --control-db {_quote(control)}"
        f" --market-db {_quote(market)}"
        f" --minute-bars-db {_quote(bars)}"
    )
    collector_triggers = tuple(
        Trigger(run_time=run_time, repetition_interval=interval,
                repetition_duration=duration)
        for run_time, interval, duration in COLLECTOR_TRIGGERS)
    collector_task = TaskDef(
        name=COLLECTOR_TASK_NAME, sync="", run_time=COLLECTOR_TRIGGERS[0][0],
        command=tuple(collector_command),
        wrapper=out_dir / f"{COLLECTOR_TASK_NAME}.cmd",
        wrapper_command=collector_wrapper_command,
        start_boundary=f"{start_date}T{COLLECTOR_TRIGGERS[0][0]}:00",
        principal_user=principal_user,
        log_path=log_out_dir / f"{COLLECTOR_TASK_NAME}.log",
        kind=KIND_COLLECTOR, triggers=collector_triggers,
        execution_time_limit=COLLECTOR_TIME_LIMIT)
    if len(collector_task.tr) >= TR_MAX_CHARS:
        raise ValueError(
            f"/TR for {COLLECTOR_TASK_NAME} would be {len(collector_task.tr)} "
            f"chars, at/over the schtasks cap of {TR_MAX_CHARS}; shorten "
            f"--wrapper-dir/--workdir")
    tasks.append(collector_task)

    # The gate is deliberately not a sidecar: no --sync, no --live, no
    # --llm/--notify/--date. It reads the sidecar logs itself and alerts on
    # failure from its own code. ``--log-dir`` is the shared sidecar log dir so
    # it reads the same per-task logs and appends ``daily_gate.jsonl`` there.
    gate_command = [
        py, "-X", "utf8", gate_script,
        "--control-db", control,
        "--market-db", market,
        "--log-dir", str(log_out_dir),
    ]
    gate_wrapper_command = (
        f"{_quote(py)} -X utf8 {_quote(gate_script)}"
        f" --control-db {_quote(control)}"
        f" --market-db {_quote(market)}"
        f" --log-dir {_quote(str(log_out_dir))}"
    )
    gate_task = TaskDef(
        name=GATE_TASK_NAME, sync="", run_time=GATE_RUN_TIME,
        command=tuple(gate_command),
        wrapper=out_dir / f"{GATE_TASK_NAME}.cmd",
        wrapper_command=gate_wrapper_command,
        start_boundary=f"{start_date}T{GATE_RUN_TIME}:00",
        principal_user=principal_user,
        log_path=log_out_dir / f"{GATE_TASK_NAME}.log",
        kind=KIND_GATE)
    if len(gate_task.tr) >= TR_MAX_CHARS:
        raise ValueError(
            f"/TR for {GATE_TASK_NAME} would be {len(gate_task.tr)} chars, "
            f"at/over the schtasks cap of {TR_MAX_CHARS}; shorten "
            f"--wrapper-dir/--workdir")
    tasks.append(gate_task)

    # The valuation collector: a plain data script with its own RSS cap.
    valuation_command = [
        py, "-X", "utf8", valuation_script,
        "--max-rss-mb", VALUATION_MAX_RSS_MB,
    ]
    valuation_wrapper_command = (
        f"{_quote(py)} -X utf8 {_quote(valuation_script)}"
        f" --max-rss-mb {VALUATION_MAX_RSS_MB}"
    )
    valuation_task = TaskDef(
        name=VALUATION_TASK_NAME, sync="", run_time=VALUATION_RUN_TIME,
        command=tuple(valuation_command),
        wrapper=out_dir / f"{VALUATION_TASK_NAME}.cmd",
        wrapper_command=valuation_wrapper_command,
        start_boundary=f"{start_date}T{VALUATION_RUN_TIME}:00",
        principal_user=principal_user,
        log_path=log_out_dir / f"{VALUATION_TASK_NAME}.log",
        kind=KIND_DATA, execution_time_limit=DATA_TIME_LIMIT)
    if len(valuation_task.tr) >= TR_MAX_CHARS:
        raise ValueError(
            f"/TR for {VALUATION_TASK_NAME} would be {len(valuation_task.tr)} "
            f"chars, at/over the schtasks cap of {TR_MAX_CHARS}; shorten "
            f"--wrapper-dir/--workdir")
    tasks.append(valuation_task)
    return tasks


# --------------------------------------------------------------- schtasks ----

def _decode(data: bytes) -> str:
    """Decode console output; ``schtasks`` speaks the OEM code page on Windows."""
    if not data:
        return ""
    for encoding in ("utf-8", "oem", "gbk", "mbcs"):
        try:
            return data.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", errors="replace")


def _run(argv: list[str]) -> tuple[int, str, str]:
    """Run one ``schtasks`` invocation with an argv list (never a shell)."""
    try:
        proc = subprocess.run(argv, capture_output=True,
                              timeout=RUN_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        return (124, "",
                f"timeout after {RUN_TIMEOUT_SECONDS}s: "
                + subprocess.list2cmdline(argv))
    return proc.returncode, _decode(proc.stdout).rstrip(), _decode(proc.stderr).rstrip()


def _query_state(name: str) -> tuple[str, int, str]:
    """Tri-state presence check from ``schtasks /Query``.

    rc 0 = present; rc 1 = absent; anything else (124 timeout, access/RPC
    errors, ...) = unknown. rc 1 is schtasks' *generic* error exit (a missing
    task, an empty /TN and a bad /FO all return it), so "absent" is not a
    confirmed absence: ``remove`` never deletes a wrapper on it.
    """
    rc, _out, err = _run(["schtasks.exe", "/Query", "/TN", name])
    if rc == 0:
        return "present", rc, err
    if rc == 1:
        return "absent", rc, err
    return "unknown", rc, err


def _run_register(tasks: list[TaskDef]) -> int:
    """cli mode: ``/Create /SC WEEKLY ... /TR <wrapper>``."""
    for task in tasks:
        argv = task.create_argv()
        print("+ " + subprocess.list2cmdline(argv))
        rc, out, err = _run(argv)
        if out:
            print(out)
        if rc != 0:
            if err:
                print(err, file=sys.stderr)
            return rc
    return 0


def _run_register_xml(tasks: list[TaskDef]) -> int:
    """xml mode: write a temp definition, ``/Create /XML``, then delete it.

    The XML is written per task immediately before its create call. On success
    it is deleted; on failure it is kept for diagnosis and the error is printed
    verbatim. There is no silent fallback to cli mode.
    """
    for task in tasks:
        xml_path = task.xml_path
        xml_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            xml_path.write_bytes(task.to_xml_bytes())
        except OSError as exc:
            print(f"error: cannot write task XML {xml_path}: {exc}",
                  file=sys.stderr)
            return 2
        argv = task.create_xml_argv(xml_path)
        print("+ " + subprocess.list2cmdline(argv))
        rc, out, err = _run(argv)
        if out:
            print(out)
        if rc != 0:
            if err:
                print(err, file=sys.stderr)
            print(f"error: XML registration failed for {task.name}; XML kept "
                  f"at {xml_path} (no cli fallback)", file=sys.stderr)
            return rc
        try:
            xml_path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            print(f"warning: cannot delete temp XML {xml_path}: {exc}",
                  file=sys.stderr)
    return 0


def _run_list(tasks: list[TaskDef]) -> int:
    present = 0
    for task in tasks:
        argv = task.query_argv()
        rc, out, err = _run(argv)
        if rc == 0:
            present += 1
        print(f"[exit {rc}] " + subprocess.list2cmdline(argv))
        if out:
            print(out)
        if err:
            print(err, file=sys.stderr)
    print(f"present: {present}/{len(tasks)}")
    # A missing task is not a healthy state: exit non-zero when incomplete.
    return 0 if present == len(tasks) else 1


def _run_remove(tasks: list[TaskDef]) -> int:
    """Delete present tasks and only their *confirmed* leftover wrappers.

    ``schtasks`` rc 1 is its generic error exit, not a not-found sentinel: a
    missing task, an empty ``/TN`` and a bad ``/FO`` all return 1. The wrapper is
    therefore deleted **only** when the task was present (``/Query`` rc 0) and
    its ``/Delete`` returned rc 0.

    * present + delete ok -> delete the wrapper;
    * present + delete failed -> keep the wrapper, count a failure;
    * query rc 1 (absent) -> keep the wrapper (an inert orphan), exit 0;
    * unknown (all other rc: 124 timeout, access/RPC, ...) -> keep the wrapper,
      warn on stderr, count a failure, exit 1.
    """
    failures = 0
    for task in tasks:
        state, query_rc, query_err = _query_state(task.name)
        removed = False
        if state == "present":
            argv = task.delete_argv()
            print("+ " + subprocess.list2cmdline(argv))
            rc, out, err = _run(argv)
            if out:
                print(out)
            if rc != 0:
                print(err or f"schtasks /Delete failed for {task.name}",
                      file=sys.stderr)
                failures += 1
            else:
                removed = True
        elif state == "absent":
            # rc 1 is ambiguous (generic schtasks error), so an absence is not
            # confirmed: keep the wrapper rather than risk deleting a live one.
            print(f"[absent] {task.name} "
                  f"(wrapper kept: no confirmed deletion)")
        else:  # unknown: keep the wrapper, never treat as absent
            detail = f": {query_err}" if query_err else ""
            print(f"warning: cannot confirm task {task.name} "
                  f"(query rc {query_rc}){detail}; keeping wrapper",
                  file=sys.stderr)
            failures += 1

        if removed:
            try:
                task.wrapper.unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                print(f"warning: cannot delete wrapper {task.wrapper}: {exc}",
                      file=sys.stderr)
                failures += 1
    return 0 if failures == 0 else 1


def _print_tasks(tasks: list[TaskDef], register_mode: str = "xml") -> None:
    for task in tasks:
        print(f"# wrapper: {task.wrapper}")
        for line in task.wrapper_lines():
            print(line)
        if register_mode == "xml":
            print(f"# xml: {task.xml_path}")
            print(task.to_xml(), end="")
            print(subprocess.list2cmdline(task.create_xml_argv(task.xml_path)))
        else:
            print(task.render())
            if task.kind == KIND_COLLECTOR:
                # cli mode cannot express a repetition; say so instead of
                # printing a weekly command that would look equivalent.
                print("# note: collector repetition triggers are XML-only; "
                      "register with --register-mode xml")
        print()


# ------------------------------------------------------------------ CLI ----

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Register/list/remove the seven weekday org tasks (five "
                    "sidecar syncs + FinAgent_Org_MinuteCollect + "
                    "FinAgent_Org_Gate). 'print' (default) executes nothing.")
    parser.add_argument("--action", choices=ACTION_CHOICES, default="print",
                        help="print = dry-run commands (default); register/list/"
                             "remove call schtasks.exe")
    parser.add_argument("--register-mode", choices=REGISTER_MODE_CHOICES,
                        default="xml",
                        help="xml (default): register via /Create /XML with the "
                             "hardened settings below; cli: /Create /SC WEEKLY")
    parser.add_argument("--python", default=None,
                        help=f"interpreter for the tasks; default: {DEFAULT_PYTHON}")
    parser.add_argument("--workdir", default=str(ROOT),
                        help="repo root holding scripts/agent_org_daily.py "
                             f"(default: {ROOT})")
    parser.add_argument("--wrapper-dir", default=None,
                        help="directory for <TaskName>.cmd wrappers; default: "
                             f"<workdir>/{WRAPPER_DIR_RELPATH.as_posix()}")
    parser.add_argument("--log-dir", default=None,
                        help="directory each wrapper appends stdout/stderr to as "
                             f"<TaskName>.log; default: <workdir>/"
                             f"{LOG_DIR_RELPATH.as_posix()}")
    parser.add_argument("--control-db", default=DEFAULT_CONTROL_DB,
                        help=f"default: {DEFAULT_CONTROL_DB}")
    parser.add_argument("--market-db", default=DEFAULT_MARKET_DB,
                        help=f"default: {DEFAULT_MARKET_DB}")
    parser.add_argument("--minute-bars-db", default=DEFAULT_MINUTE_BARS_DB,
                        help=f"default: {DEFAULT_MINUTE_BARS_DB}")
    parser.add_argument("--llm", action="store_true",
                        help="append --llm to every task")
    parser.add_argument("--notify", action="store_true",
                        help="append --notify to every sidecar task (after --llm)")
    parser.add_argument("--live", action="store_true",
                        help="append --live to the five sidecar tasks (never the "
                             "collector/gate); each run is authorised by the "
                             "operator-armed window, never --confirm-live")
    parser.add_argument("--date-mode", choices=DATE_MODE_CHOICES, default="today",
                        help="today (default: no --date; the sidecar resolves it) "
                             "or fixed (pin --date)")
    parser.add_argument("--date", default=None,
                        help="YYYY-MM-DD; required with --date-mode fixed")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    trade_date: str | None = None
    if args.date_mode == "fixed":
        if not args.date:
            print("error: --date-mode fixed requires --date YYYY-MM-DD",
                  file=sys.stderr)
            return 2
        try:
            trade_date = _validated_date(args.date)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    elif args.date:
        print(f"warning: ignoring --date {args.date} in today mode",
              file=sys.stderr)

    python = resolve_python(args.python)
    try:
        tasks = build_tasks(
            python=python, workdir=args.workdir,
            control_db=args.control_db, market_db=args.market_db,
            minute_bars_db=args.minute_bars_db, wrapper_dir=args.wrapper_dir,
            log_dir=args.log_dir, llm=args.llm, trade_date=trade_date,
            notify=args.notify, live=args.live)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.action == "print":
        _print_tasks(tasks, args.register_mode)
        return 0
    if args.action == "register":
        if args.register_mode == "cli" and any(
                task.kind == KIND_COLLECTOR for task in tasks):
            print("error: collector tasks need a repetition trigger; "
                  "register with --register-mode xml (cli cannot express it)",
                  file=sys.stderr)
            return 2
        missing = missing_inputs(workdir=args.workdir, python=python)
        if missing:
            print("error: refusing to register; missing: " + ", ".join(missing),
                  file=sys.stderr)
            return 2
        try:
            tasks[0].log_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            print(f"error: cannot create log directory: {exc}", file=sys.stderr)
            return 2
        try:
            for task in tasks:
                task.write_wrapper()
        except OSError as exc:
            print(f"error: cannot write wrapper files: {exc}", file=sys.stderr)
            return 2
        if args.register_mode == "xml":
            return _run_register_xml(tasks)
        return _run_register(tasks)
    if args.action == "list":
        return _run_list(tasks)
    return _run_remove(tasks)


if __name__ == "__main__":
    raise SystemExit(main())
