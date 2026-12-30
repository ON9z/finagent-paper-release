# -*- coding: utf-8 -*-
r"""研究翼 R6b — **两个计划任务**的注册/移除/三态查询。

    python -X utf8 -m scripts.research_schedule register [--dry-run]
    python -X utf8 -m scripts.research_schedule remove
    python -X utf8 -m scripts.research_schedule status

| 任务 | 时间 | 行为 |
|---|---|---|
| ``FinAgent_Research_Nightly`` | 每天 23:45，每 20 分钟重复到 06:00（``PT6H15M``）；执行上限 ``PT4H``；``StartWhenAvailable`` | ``run_budgeted --cap-mb 3000 --min-free-mb 5000 -- python -X utf8 -m scripts.run_research_nightly``（有意 defer 记 ``DEFERRED`` + rc 0） |
| ``FinAgent_Research_Panel`` | 每天 08:10 | 探测 ``127.0.0.1:8899``；不存活则 ``python -X utf8 -m src.research.panel_server``（cwd = 仓库根） |

## 复用与最小 helper

XML / 包装器 / 编码 / 三态查询的**原语**尽量复用
:mod:`scripts.agent_org_schedule`（``Trigger`` / ``_quote`` / ``_encode_wrapper`` /
``resolve_python`` / ``current_principal_user`` / ``TR_MAX_CHARS``）。⚠ 它的
``TaskDef`` 只会写 ``ScheduleByWeek``（周一到周五），而研究任务要**每天**跑，
所以本文件只实现 **daily** 的 XML 渲染；⛔ 不修改 ``agent_org_schedule.py`` 的行为。

## 两条硬约束

1. ``schtasks /TR`` 上限 261 字符 ⇒ 每个任务指向 ``<wrapper-dir>/<Task>.cmd``，
   ``/TR`` 只有 ``cmd.exe /c "<wrapper>"``；**恰好 261 放行**，**超过 261**
   （即 ≥262）⇒ **拒绝注册**。
2. 任务 2 **必须**用 ``-m src.research.panel_server``（cwd = 仓库根）。
   实测：``python src/research/panel_server.py`` 会
   ``ModuleNotFoundError: No module named 'src'``。

## 三态（``status`` / ``remove`` 共用）

``schtasks /Query`` 的 rc 1 是**通用**错误码（任务不存在、``/TN`` 为空、``/FO`` 非法
都返回 1），所以 rc 1 只能读成「**没有确认存在**」，⛔ 不能读成「已确认不存在」：

- rc 0 ⇒ ``present``；rc 1 ⇒ ``absent``；其它（124 超时 / 拒绝访问 / RPC 错误）⇒ ``unknown``。

``status`` 退出码：0 = 两个都在；1 = 至少一个 absent 且没有 unknown；2 = 有 unknown。
``remove`` 只删除 **present 且 Delete rc=0** 的任务及其包装器；absent 保留包装器；
unknown ⇒ 保留并计失败（rc 2）。

## 负控

- 目标脚本/解释器不存在 ⇒ **拒绝注册**（写任何包装器之前）；
- ``/TR`` 超 261 ⇒ **拒绝注册**；
- ``register --dry-run`` ⇒ 只打印包装器/XML/命令，⛔ 不调用 ``schtasks``、⛔ 不写文件。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass, replace
from datetime import date as _date
from pathlib import Path
from typing import Callable
from xml.sax.saxutils import escape as _xml_escape

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts import agent_org_schedule as org  # noqa: E402

TR_MAX_CHARS = org.TR_MAX_CHARS  # 261
NIGHTLY_TASK_NAME = "FinAgent_Research_Nightly"
PANEL_TASK_NAME = "FinAgent_Research_Panel"
NIGHTLY_RUN_TIME = "23:45"
NIGHTLY_REPEAT_INTERVAL = "PT20M"
# 23:45 + PT6H15M = 06:00 次日（跨午夜由 Task Scheduler 的 Repetition 处理）。
NIGHTLY_REPEAT_DURATION = "PT6H15M"
NIGHTLY_TIME_LIMIT = "PT4H"
PANEL_RUN_TIME = "08:10"
PANEL_TIME_LIMIT = "PT10M"

WRAPPER_DIR_RELPATH = Path("logs") / "research_tasks"
LOG_DIR_RELPATH = Path("logs") / "research"
NIGHTLY_SCRIPT_RELPATH = Path("scripts") / "run_research_nightly.py"
NIGHTLY_MODULE = "scripts.run_research_nightly"
PANEL_MODULE = "src.research.panel_server"
PANEL_HOST = "127.0.0.1"
PANEL_DEFAULT_PORT = 8899

# Phase 3: screener / forecast / intraday watch / ask service.
SELECTION_TASK_NAME = "FinAgent_Selection_Daily"
SELECTION_RUN_TIME = "21:15"
SELECTION_TIME_LIMIT = "PT30M"
FORECAST_TASK_NAME = "FinAgent_Forecast_Daily"
FORECAST_RUN_TIME = "21:25"
FORECAST_TIME_LIMIT = "PT30M"
HORIZONS_TASK_NAME = "FinAgent_Fcst_H1H20"
HORIZONS_RUN_TIME = "21:30"
HORIZONS_TIME_LIMIT = "PT30M"
SCORECARD_TASK_NAME = "FinAgent_Fcst_Score"
SCORECARD_RUN_TIME = "21:35"
SCORECARD_TIME_LIMIT = "PT10M"
REALTIME_TASK_NAME = "FinAgent_Realtime_Watch"
REALTIME_TIMES = ("09:30", "13:00")
REALTIME_TIME_LIMIT = "PT10M"
ASK_TASK_NAME = "FinAgent_Ask_Service"
ASK_RUN_TIME = "08:10"
ASK_TIME_LIMIT = "PT10M"
ASK_PORT = 8897
SELECTION_MODULE = "scripts.run_screener"
FORECAST_MODULE = "scripts.run_forecast"
HORIZONS_MODULE = "scripts.run_forecast_horizons"
SCORECARD_MODULE = "scripts.run_forecast_scorecard"
REALTIME_MODULE = "scripts.run_realtime_watch"
ASK_MODULE = "src.ask.server"
BASKET_TASK_NAME = "FinAgent_Basket_Rebalance"
BASKET_RUN_TIME = "09:35"
BASKET_TIME_LIMIT = "PT15M"
DIGEST_TASK_NAME = "FinAgent_Daily_Digest"
DIGEST_RUN_TIME = "21:45"
DIGEST_TIME_LIMIT = "PT10M"
BASKET_MODULE = "scripts.run_basket_rebalance"
DIGEST_MODULE = "scripts.run_daily_digest"
STRATEGY_PAPER_TASK_NAME = "FinAgent_StrategyPaper"
STRATEGY_PAPER_RUN_TIME = "09:50"
STRATEGY_PAPER_TIME_LIMIT = "PT15M"
STRATEGY_PAPER_MODULE = "scripts.run_strategy_paper_daily"

TASK_XML_NS = org.TASK_XML_NS
TASK_XML_VERSION = org.TASK_XML_VERSION

#: 测试注入点：默认真的调 ``schtasks``（``org._run``），测试 monkeypatch 本别名。
_run: Callable[[list[str]], tuple[int, str, str]] = org._run


def _win_path(value) -> str:
    return org._win_path(value)


@dataclass(frozen=True)
class ResearchTask:
    """一个研究计划任务：daily 触发（可选重复）+ ``cmd.exe /c <wrapper>``。"""

    name: str
    run_time: str
    wrapper: Path
    wrapper_command: str
    log_path: Path
    start_date: str
    principal_user: str | None
    execution_time_limit: str
    triggers: tuple[org.Trigger, ...] = ()
    wrapper_body: tuple[str, ...] = ()

    @property
    def tr(self) -> str:
        return "cmd.exe /c " + subprocess.list2cmdline([str(self.wrapper)])

    @property
    def xml_path(self) -> Path:
        return self.wrapper.with_suffix(".xml")

    @property
    def effective_triggers(self) -> tuple[org.Trigger, ...]:
        return self.triggers or (org.Trigger(self.run_time),)

    def _trigger_xml(self, trigger: "org.Trigger") -> str:
        start = f"{self.start_date}T{trigger.run_time}:00"
        return (
            "    <CalendarTrigger>\n"
            f"{trigger.repetition_xml()}"
            f"      <StartBoundary>{_xml_escape(start)}</StartBoundary>\n"
            "      <ScheduleByDay>\n"
            "        <DaysInterval>1</DaysInterval>\n"
            "      </ScheduleByDay>\n"
            "    </CalendarTrigger>\n"
        )

    def to_xml(self) -> str:
        """Task Scheduler 1.4：**每天**触发（含每个触发器的 Repetition 块）。"""
        wrapper = _xml_escape(str(self.wrapper))
        if self.principal_user:
            principals = (
                "  <Principals>\n"
                '    <Principal id="Author">\n'
                f"      <UserId>{_xml_escape(self.principal_user)}</UserId>\n"
                "      <LogonType>InteractiveToken</LogonType>\n"
                "      <RunLevel>LeastPrivilege</RunLevel>\n"
                "    </Principal>\n"
                "  </Principals>\n"
            )
        else:
            principals = ""
        triggers = "".join(self._trigger_xml(t) for t in self.effective_triggers)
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
        return self.to_xml().encode("utf-16")

    def wrapper_lines(self) -> list[str]:
        return list(self.wrapper_body)

    def wrapper_text(self) -> str:
        return "\r\n".join(self.wrapper_lines()) + "\r\n"

    def write_wrapper(self) -> Path:
        self.wrapper.parent.mkdir(parents=True, exist_ok=True)
        self.wrapper.write_bytes(org._encode_wrapper(self.wrapper_text()))
        return self.wrapper

    def create_xml_argv(self, xml_path) -> list[str]:
        return ["schtasks.exe", "/Create", "/TN", self.name,
                "/XML", str(xml_path), "/F"]

    def query_argv(self) -> list[str]:
        return ["schtasks.exe", "/Query", "/TN", self.name]

    def delete_argv(self) -> list[str]:
        return ["schtasks.exe", "/Delete", "/TN", self.name, "/F"]


# ── 构造 ────────────────────────────────────────────────────────────────────
def _instrument_with_skill_guard(tasks: list[ResearchTask], *,
                                 python: str) -> list[ResearchTask]:
    """每个任务的包装器在执行前先过能力清单；缺登记 ⇒ 拒绝生成。"""
    from src.skills import manifest as skill_manifest
    try:
        skill_manifest.validate()
    except skill_manifest.ManifestError as exc:
        raise ValueError(f"skill manifest invalid: {exc}") from exc
    missing = [t.name for t in tasks
               if skill_manifest.entry_for_task(t.name) is None]
    if missing:
        raise ValueError(
            f"refusing to build tasks without a skill-manifest entry: {missing}")
    out: list[ResearchTask] = []
    for task in tasks:
        entry = skill_manifest.entry_for_task(task.name)
        body = list(task.wrapper_body)
        # 必须插在 log 目录创建之后：guard 自己也往同一个日志重定向；
        # 插在 mkdir 之前会让「首次运行、目录还不存在」直接失败。
        at = 1
        for i, line in enumerate(body):
            if line.lstrip().startswith("if not exist") and "mkdir" in line:
                at = i + 1
                break
        else:
            if len(body) >= 2 and body[1].lstrip().startswith("cd /d"):
                at = 2
        log = org._quote(task.log_path)
        guard = (f"{org._quote(python)} -X utf8 -m scripts.skill_guard"
                 f" --entry {org._quote(entry)} >> {log} 2>&1")
        body[at:at] = [guard, "if errorlevel 1 exit /b 2"]
        out.append(replace(task, wrapper_body=tuple(body)))
    return out


def build_tasks(*, python: str, workdir: str, wrapper_dir: str | None = None,
                log_dir: str | None = None, start_date: str | None = None,
                port: int = PANEL_DEFAULT_PORT) -> list[ResearchTask]:
    """构造两个研究任务（纯函数；不建目录、不写文件、不调 schtasks）。"""
    py = _win_path(python)
    workroot = Path(workdir)
    out_dir = Path(wrapper_dir) if wrapper_dir else workroot / WRAPPER_DIR_RELPATH
    log_out_dir = Path(log_dir) if log_dir else workroot / LOG_DIR_RELPATH
    for label, value in (("wrapper", out_dir), ("log", log_out_dir)):
        if "%" in str(value):
            raise ValueError(f"{label} path contains '%', cannot be made safe in cmd")
    day = start_date or _date.today().isoformat()
    principal = org.current_principal_user()

    nightly_log = log_out_dir / f"{NIGHTLY_TASK_NAME}.log"
    nightly_cmd = (
        f"{org._quote(py)} -X utf8 -m scripts.run_budgeted"
        f" --cap-mb 3000 --min-free-mb 5000 --"
        f" {org._quote(py)} -X utf8 -m {NIGHTLY_MODULE}"
    )
    nightly_lines = [
        "@echo off",
        f"cd /d {org._quote(workroot)}",
        f"if not exist {org._quote(log_out_dir)} mkdir {org._quote(log_out_dir)}",
        f"{nightly_cmd} >> {org._quote(nightly_log)} 2>&1",
        "exit /b %ERRORLEVEL%",
    ]
    nightly = ResearchTask(
        name=NIGHTLY_TASK_NAME,
        run_time=NIGHTLY_RUN_TIME,
        wrapper=out_dir / f"{NIGHTLY_TASK_NAME}.cmd",
        wrapper_command=nightly_cmd,
        log_path=nightly_log,
        start_date=day,
        principal_user=principal,
        execution_time_limit=NIGHTLY_TIME_LIMIT,
        triggers=(org.Trigger(NIGHTLY_RUN_TIME,
                              repetition_interval=NIGHTLY_REPEAT_INTERVAL,
                              repetition_duration=NIGHTLY_REPEAT_DURATION),),
        wrapper_body=tuple(nightly_lines),
    )

    panel_log = log_out_dir / f"{PANEL_TASK_NAME}.log"
    probe = (
        f"{org._quote(py)} -X utf8 -c \"import socket,sys; s=socket.socket(); "
        f"s.settimeout(1.0); "
        f"sys.exit(0 if s.connect_ex(('{PANEL_HOST}',{int(port)}))==0 else 1)\""
    )
    # ⚠ 必须是 `-m src.research.panel_server`：按文件路径启动时 `import src` 会失败。
    launch = (f"start \"\" /b {org._quote(py)} -X utf8 -m {PANEL_MODULE}")
    panel_lines = [
        "@echo off",
        f"cd /d {org._quote(workroot)}",
        f"if not exist {org._quote(log_out_dir)} mkdir {org._quote(log_out_dir)}",
        f"{probe} >> {org._quote(panel_log)} 2>&1",
        f"if errorlevel 1 {launch} >> {org._quote(panel_log)} 2>&1",
        # 面板模块不存在/启动失败时任务仍 rc 0，只把原因留在日志里（brief 要求）。
        "exit /b 0",
    ]
    panel = ResearchTask(
        name=PANEL_TASK_NAME,
        run_time=PANEL_RUN_TIME,
        wrapper=out_dir / f"{PANEL_TASK_NAME}.cmd",
        wrapper_command=launch,
        log_path=panel_log,
        start_date=day,
        principal_user=principal,
        execution_time_limit=PANEL_TIME_LIMIT,
        wrapper_body=tuple(panel_lines),
    )

    def _budgeted(module: str, extra: str = "", *, cap: int = 1200,
                  floor: int = 1500) -> str:
        # floor = cap + 300: mem_guard bounds the child, so this leaves at
        # least 300 MB for the rest of the machine. (Measured: screener and
        # forecast both run under a 1200 MB cap; the watcher under 600 MB.)
        return (f"{org._quote(py)} -X utf8 -m scripts.run_budgeted"
                f" --cap-mb {cap} --min-free-mb {floor} --"
                f" {org._quote(py)} -X utf8 -m {module}{extra}")

    def _bat(name: str, run_time: str, cmd: str, limit: str,
             *, gate: str | None = None,
             triggers: tuple = ()) -> ResearchTask:
        log = log_out_dir / f"{name}.log"
        lines = ["@echo off", f"cd /d {org._quote(workroot)}",
                 f"if not exist {org._quote(log_out_dir)} mkdir {org._quote(log_out_dir)}"]
        if gate:
            lines.append(f"{gate} >> {org._quote(log)} 2>&1")
            lines.append("if errorlevel 1 exit /b 0")
        lines.append(f"{cmd} >> {org._quote(log)} 2>&1")
        lines.append("exit /b %ERRORLEVEL%")
        return ResearchTask(
            name=name, run_time=run_time, wrapper=out_dir / f"{name}.cmd",
            wrapper_command=cmd, log_path=log, start_date=day,
            principal_user=principal, execution_time_limit=limit,
            triggers=triggers or (org.Trigger(run_time),),
            wrapper_body=tuple(lines))

    market_db = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    # A non-trading day is a deliberate skip (rc 0), not a failed job.
    trading_gate = (
        f"{org._quote(py)} -X utf8 -c \"import sqlite3,sys,datetime; "
        f"d=datetime.date.today().isoformat(); "
        f"c=sqlite3.connect('file:{market_db}?mode=ro',uri=True); "
        f"sys.exit(0 if c.execute('select 1 from stock_daily_qfq where date=?"
        f" limit 1',(d,)).fetchone() else 1)\"")
    calendar_gate = (
        f"{org._quote(py)} -X utf8 -c \"import sys,datetime; "
        f"from src.utils.calendar import TradingCalendar; "
        f"c=TradingCalendar(); "
        f"sys.exit(0 if c.is_trading_day(datetime.date.today()) "
        f"and not c.is_fallback else 1)\"")
    selection = _bat(SELECTION_TASK_NAME, SELECTION_RUN_TIME,
                     _budgeted(SELECTION_MODULE), SELECTION_TIME_LIMIT,
                     gate=trading_gate)
    forecast = _bat(FORECAST_TASK_NAME, FORECAST_RUN_TIME,
                    _budgeted(FORECAST_MODULE), FORECAST_TIME_LIMIT,
                    gate=trading_gate)
    horizons = _bat(HORIZONS_TASK_NAME, HORIZONS_RUN_TIME,
                    _budgeted(HORIZONS_MODULE, cap=1600, floor=400),
                    HORIZONS_TIME_LIMIT, gate=trading_gate)
    scorecard = _bat(SCORECARD_TASK_NAME, SCORECARD_RUN_TIME,
                     _budgeted(SCORECARD_MODULE, cap=1000, floor=400),
                     SCORECARD_TIME_LIMIT, gate=trading_gate)
    realtime = _bat(
        REALTIME_TASK_NAME, REALTIME_TIMES[0],
        _budgeted(REALTIME_MODULE, " --once", cap=600, floor=800),
        REALTIME_TIME_LIMIT,
        triggers=tuple(org.Trigger(t, repetition_interval="PT5M",
                                   repetition_duration="PT2H")
                       for t in REALTIME_TIMES))

    ask_log = log_out_dir / f"{ASK_TASK_NAME}.log"
    ask_probe = (
        f"{org._quote(py)} -X utf8 -c \"import socket,sys; s=socket.socket(); "
        f"s.settimeout(1.0); "
        f"sys.exit(0 if s.connect_ex(('{PANEL_HOST}',{ASK_PORT}))==0 else 1)\"")
    ask_launch = (f"start \"\" /b {org._quote(py)} -X utf8 -m {ASK_MODULE}")
    ask_lines = [
        "@echo off",
        f"cd /d {org._quote(workroot)}",
        f"if not exist {org._quote(log_out_dir)} mkdir {org._quote(log_out_dir)}",
        f"{ask_probe} >> {org._quote(ask_log)} 2>&1",
        f"if errorlevel 1 {ask_launch} >> {org._quote(ask_log)} 2>&1",
        "exit /b 0",
    ]
    ask = ResearchTask(
        name=ASK_TASK_NAME, run_time=ASK_RUN_TIME,
        wrapper=out_dir / f"{ASK_TASK_NAME}.cmd",
        wrapper_command=ask_launch, log_path=ask_log, start_date=day,
        principal_user=principal, execution_time_limit=ASK_TIME_LIMIT,
        wrapper_body=tuple(ask_lines))

    basket = _bat(BASKET_TASK_NAME, BASKET_RUN_TIME,
                  _budgeted(BASKET_MODULE, " --paper"), BASKET_TIME_LIMIT,
                  gate=calendar_gate)
    digest_task = _bat(DIGEST_TASK_NAME, DIGEST_RUN_TIME,
                       _budgeted(DIGEST_MODULE,
                                 " --notify --notify-on-fail"),
                       DIGEST_TIME_LIMIT, gate=trading_gate)
    strategy_paper_task = _bat(
        STRATEGY_PAPER_TASK_NAME, STRATEGY_PAPER_RUN_TIME,
        _budgeted(STRATEGY_PAPER_MODULE, " --paper", cap=700, floor=900),
        STRATEGY_PAPER_TIME_LIMIT, gate=calendar_gate)
    tasks = [nightly, panel, selection, forecast, horizons, scorecard,
             realtime, ask, basket, digest_task, strategy_paper_task]
    tasks = _instrument_with_skill_guard(tasks, python=python)
    for task in tasks:
        # brief 的边界是「**超** 261 拒绝」⇒ 恰好 261 放行。
        if len(task.tr) > TR_MAX_CHARS:
            raise ValueError(
                f"/TR for {task.name} would be {len(task.tr)} chars, over the "
                f"schtasks cap of {TR_MAX_CHARS}; shorten --wrapper-dir/--workdir")
    return tasks


def missing_inputs(*, workdir, python) -> list[str]:
    """任务运行所需但缺失的文件（在写任何包装器之前 fail-closed）。"""
    missing: list[str] = []
    for rel in (NIGHTLY_SCRIPT_RELPATH,
                Path("scripts") / "run_screener.py",
                Path("scripts") / "run_forecast.py",
                Path("scripts") / "run_forecast_horizons.py",
                Path("scripts") / "run_forecast_scorecard.py",
                Path("scripts") / "run_realtime_watch.py",
                Path("scripts") / "run_basket_rebalance.py",
                Path("scripts") / "run_daily_digest.py",
                Path("scripts") / "run_strategy_paper_daily.py",
                Path("src") / "ask" / "server.py"):
        path = Path(workdir) / rel
        if not path.is_file():
            missing.append(str(path))
    if not os.path.isfile(str(python)):
        missing.append(str(python))
    return missing


# ── schtasks ────────────────────────────────────────────────────────────────
def query_state(name: str) -> tuple[str, int, str]:
    """三态：rc 0 ⇒ present；rc 1 ⇒ absent（**未确认**）；其它 ⇒ unknown。"""
    rc, _out, err = _run(["schtasks.exe", "/Query", "/TN", name])
    if rc == 0:
        return "present", rc, err
    if rc == 1:
        return "absent", rc, err
    return "unknown", rc, err


def action_status(tasks: list[ResearchTask]) -> int:
    states: list[str] = []
    for task in tasks:
        state, rc, err = query_state(task.name)
        states.append(state)
        detail = f": {err}" if err else ""
        print(f"[{state}] {task.name} (query rc {rc}){detail}")
    if "unknown" in states:
        return 2
    return 0 if all(s == "present" for s in states) else 1


def action_remove(tasks: list[ResearchTask]) -> int:
    failures = 0
    for task in tasks:
        state, rc, err = query_state(task.name)
        if state == "present":
            argv = task.delete_argv()
            print("+ " + subprocess.list2cmdline(argv))
            drc, out, derr = _run(argv)
            if out:
                print(out)
            if drc != 0:
                print(derr or f"schtasks /Delete failed for {task.name}",
                      file=sys.stderr)
                failures += 1
                continue
            try:
                task.wrapper.unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                print(f"warning: cannot delete wrapper {task.wrapper}: {exc}",
                      file=sys.stderr)
                failures += 1
        elif state == "absent":
            print(f"[absent] {task.name} (wrapper kept: no confirmed deletion)")
        else:
            detail = f": {err}" if err else ""
            print(f"warning: cannot confirm task {task.name} (query rc {rc})"
                  f"{detail}; keeping wrapper", file=sys.stderr)
            failures += 1
    return 0 if failures == 0 else 2


def _print_task(task: ResearchTask) -> None:
    print(f"# wrapper: {task.wrapper}")
    for line in task.wrapper_lines():
        print(line)
    print(f"# xml: {task.xml_path}")
    print(task.to_xml(), end="")
    print(subprocess.list2cmdline(task.create_xml_argv(task.xml_path)))
    print()


def action_register(tasks: list[ResearchTask], *, workdir: str, python: str,
                    dry_run: bool = False) -> int:
    if dry_run:
        for task in tasks:
            _print_task(task)
        return 0

    missing = missing_inputs(workdir=workdir, python=python)
    if missing:
        print("error: refusing to register; missing: " + ", ".join(missing),
              file=sys.stderr)
        return 2
    try:
        tasks[0].log_path.parent.mkdir(parents=True, exist_ok=True)
        for task in tasks:
            task.write_wrapper()
    except OSError as exc:
        print(f"error: cannot write wrappers/log dir: {exc}", file=sys.stderr)
        return 2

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


# ── CLI ─────────────────────────────────────────────────────────────────────
def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Register/remove/query the two research-wing scheduled tasks")
    parser.add_argument("action", choices=("register", "remove", "status"))
    parser.add_argument("--dry-run", action="store_true",
                        help="register: print wrappers/XML/commands; never call schtasks")
    parser.add_argument("--python", default=None,
                        help=f"interpreter for the tasks; default: {org.DEFAULT_PYTHON}")
    parser.add_argument("--workdir", default=str(_REPO_ROOT),
                        help="repo root (cwd of the tasks)")
    parser.add_argument("--wrapper-dir", default=None,
                        help=f"default: <workdir>/{WRAPPER_DIR_RELPATH.as_posix()}")
    parser.add_argument("--log-dir", default=None,
                        help=f"default: <workdir>/{LOG_DIR_RELPATH.as_posix()}")
    parser.add_argument("--port", type=int, default=PANEL_DEFAULT_PORT,
                        help="panel port probed/started by task 2")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    python = org.resolve_python(args.python)
    try:
        tasks = build_tasks(
            python=python, workdir=args.workdir, wrapper_dir=args.wrapper_dir,
            log_dir=args.log_dir, port=args.port)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.action == "register":
        return action_register(tasks, workdir=args.workdir, python=python,
                               dry_run=args.dry_run)
    if args.action == "status":
        return action_status(tasks)
    return action_remove(tasks)


if __name__ == "__main__":
    raise SystemExit(main())
