# -*- coding: utf-8 -*-
"""能力清单：只登记**可执行**入口，并做可失败的校验。

为什么只登记可执行能力：``.claude/skills`` 里的 23 个 prose skill 没有入口、
没有副作用、也没有权限对象；强行给它们登记只会制造一份永远对不上的名册。

清单的用途不是文档，而是两道真闸：
1. ``scripts/research_schedule.py::build_tasks`` 生成任务前校验「每个任务都有
   清单条目」，缺一个就拒绝生成/注册；
2. 每个包装器在执行前跑 ``python -m scripts.skill_guard --entry <entry>``，
   清单被删/改名/写坏时任务**不执行**（fail-closed）。

权限只做交叉核对：``allowed_agents`` 必须是 ``org_roles`` 里的 agent 或
``operator`` / ``scheduled_task``；⛔ 不另建第二套权限体系。
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "config" / "skills.json"

KINDS = {"report", "research", "trade_paper", "service"}
SIDE_EFFECTS = {"none", "logs", "research_db", "paper_orders", "service"}
PAPER_ACCOUNTS = {"agent_paper", "basket_paper"}
STRATEGY_PAPER_PREFIX = "strategy_paper_"
REQUIRED = {"name", "entry", "kind", "side_effects", "accounts",
            "allowed_agents"}
OPTIONAL = {"schedule", "inputs", "outputs", "intents"}
EXTRA_AGENTS = {"operator", "scheduled_task"}
ASK_INTENTS = {"facts", "rank", "screen", "news", "notice", "macro",
               "explain", "structure", "dossier", "concept", "unknown"}

#: 与 ``scripts/research_schedule.py`` 的 9 个任务名一一对应；
#: ``tests/test_skill_manifest.py`` 断言两边相等（⛔ 不靠自觉）。
TASK_NAMES = frozenset({
    "FinAgent_Research_Nightly",
    "FinAgent_Research_Panel",
    "FinAgent_Selection_Daily",
    "FinAgent_Forecast_Daily",
    "FinAgent_Fcst_H1H20",
    "FinAgent_Fcst_Score",
    "FinAgent_Realtime_Watch",
    "FinAgent_Ask_Service",
    "FinAgent_Basket_Rebalance",
    "FinAgent_Daily_Digest",
    "FinAgent_StrategyPaper",
})


class ManifestError(ValueError):
    """清单不合法；``errors`` 列出全部问题。"""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def load(path: str | Path | None = None) -> list[dict]:
    source = Path(path) if path is not None else DEFAULT_PATH
    data = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) - {"version", "skills"}:
        raise ManifestError(["top-level 须为 {version?, skills}"])
    skills = data.get("skills")
    if not isinstance(skills, list):
        raise ManifestError(["skills 须为 list"])
    return skills


def _known_agents() -> set[str]:
    from src.agent.org_roles import WAVE1_ROLES, WAVE2_ROLES, WAVE3_ROLES
    names = set(WAVE1_ROLES) | set(WAVE2_ROLES) | set(WAVE3_ROLES)
    return names | EXTRA_AGENTS


def _entry_exists(entry: str) -> bool:
    if entry.endswith(".py"):
        return (ROOT / entry).is_file()
    try:
        return importlib.util.find_spec(entry) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def validate(path: str | Path | None = None) -> dict:
    """全量校验；任一问题 ⇒ :class:`ManifestError`（带 errors 列表）。"""
    skills = load(path)
    errors: list[str] = []
    seen: set[str] = set()
    schedules: dict[str, str] = {}
    agents = _known_agents()
    for i, item in enumerate(skills):
        where = f"skills[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where}: 须为 object")
            continue
        unknown = set(item) - REQUIRED - OPTIONAL
        if unknown:
            errors.append(f"{where}: 未知字段 {sorted(unknown)}")
        missing = REQUIRED - set(item)
        if missing:
            errors.append(f"{where}: 缺字段 {sorted(missing)}")
            continue
        name = item["name"]
        where = f"skills[{i}]({name!r})"
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{where}: name 须为非空 str")
        elif name in seen:
            errors.append(f"{where}: name 重复")
        seen.add(name)
        entry = item["entry"]
        if not isinstance(entry, str) or not entry.strip():
            errors.append(f"{where}: entry 须为非空 str")
        elif not _entry_exists(entry):
            errors.append(f"{where}: entry 不存在/不可导入: {entry!r}")
        if item["kind"] not in KINDS:
            errors.append(f"{where}: kind 非法 {item['kind']!r}")
        if item["side_effects"] not in SIDE_EFFECTS:
            errors.append(f"{where}: side_effects 非法 "
                          f"{item['side_effects']!r}")
        accounts = item["accounts"]
        if not isinstance(accounts, list) or any(
                not isinstance(a, str) for a in accounts):
            errors.append(f"{where}: accounts 须为 str list")
        else:
            bad = [a for a in accounts
                   if a not in PAPER_ACCOUNTS
                   and not a.startswith(STRATEGY_PAPER_PREFIX)]
            if bad:
                errors.append(f"{where}: 非纸面账户 {bad}")
            if item["side_effects"] == "paper_orders" and not accounts:
                errors.append(f"{where}: paper_orders 必须声明 accounts")
            if item["side_effects"] != "paper_orders" and accounts:
                errors.append(f"{where}: 非 paper_orders 不应声明 accounts")
        allowed = item["allowed_agents"]
        if not isinstance(allowed, list) or not allowed:
            errors.append(f"{where}: allowed_agents 须为非空 list")
        else:
            bad = [a for a in allowed if a not in agents]
            if bad:
                errors.append(f"{where}: 未知 agent {bad}")
        intents = item.get("intents")
        if intents is not None:
            if (not isinstance(intents, list)
                    or any(not isinstance(x, str) for x in intents)):
                errors.append(f"{where}: intents 须为 str list")
            else:
                bad = [x for x in intents if x not in ASK_INTENTS]
                if bad:
                    errors.append(f"{where}: 未知 intent {bad}")
        schedule = item.get("schedule")
        if schedule is not None:
            if schedule not in TASK_NAMES:
                errors.append(f"{where}: 未知计划任务 {schedule!r}")
            elif schedule in schedules:
                errors.append(f"{where}: 任务 {schedule} 被 "
                              f"{schedules[schedule]!r} 重复登记")
            else:
                schedules[schedule] = name
    missing_tasks = sorted(TASK_NAMES - set(schedules))
    if missing_tasks:
        errors.append(f"计划任务未被清单覆盖: {missing_tasks}")
    if errors:
        raise ManifestError(errors)
    return {"ok": True, "skills": len(skills),
            "scheduled": len(schedules)}


def _norm_entry(entry: str) -> str:
    return entry[:-3] if entry.endswith(".py") else entry


def find(entry: str, path: str | Path | None = None) -> dict | None:
    target = _norm_entry(str(entry))
    for item in load(path):
        if _norm_entry(str(item.get("entry", ""))) == target:
            return item
    return None


def declared_intents(entry: str = "src.ask.server",
                     path: str | Path | None = None) -> set[str] | None:
    """该能力声明的 intent 集合；未声明 ⇒ ``None``（⛔ 不默认放行）。"""
    item = find(entry, path)
    if item is None:
        return set()
    intents = item.get("intents")
    if intents is None:
        return None
    return {str(x) for x in intents}


def entry_for_task(task_name: str,
                   path: str | Path | None = None) -> str | None:
    for item in load(path):
        if item.get("schedule") == task_name:
            return str(item["entry"])
    return None
