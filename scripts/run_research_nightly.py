# -*- coding: utf-8 -*-
"""研究翼 R6b — **夜间研究跑批**（串行；一次只跑一个协议）。

    python -X utf8 -m scripts.run_research_nightly \
        [--date YYYY-MM-DD] [--max-protocols 3] [--dry-run] [--db <market.db>]

## 一笔夜间作业做什么

1. :func:`src.research.guard.research_guard` 先过闸（研究锁 + 内存地板 5000 MB）。
   被拒（rc 78 锁 / 79 内存 / 80 环境）⇒ **不硬跑**：写 digest 的 ``deferred``
   字段并原样返回该 rc。
2. 读 ``<research_dir>/protocols/*.json``，得到队列：
   ``iteration_budget`` 未用尽（:func:`ledger.count_experiments` < budget）且
   **尚无 PASS/WEAK_PASS** 的协议。
3. **机制族配额**：同一 ``mechanism_family`` 最近 3 个**计数 verdict**
   （PASS/WEAK_PASS/FAIL）都不含 WEAK_PASS/PASS ⇒ 本轮跳过该族；未探索族优先。
   最多 ``--max-protocols`` 个。
4. 逐个协议（**串行**）：按 ``implemented_by.hash`` 从
   ``<research_dir>/specs/<hash>.json`` 取 spec →
   ``load_panel(..., assert_end=holdout.require_allowed)`` → ``evaluate`` →
   ``ledger.record`` → **子进程**跑 ``run_research_audit.py``（独立加载复跑）→ 写 digest。

   ⚠ 当前条件**已有台账行**（同 protocol/spec/data 窗/git_sha，**任何 verdict，
   包括 INVALID**）⇒ 本次跳过（``condition_already_ran``）。没有这条，一份确定性
   INVALID 的 spec 会在每个 git_sha 不变的夜晚无限重跑，而 ``iteration_budget``
   只数 PASS/WEAK/FAIL，永远不会前进。
5. 若本轮**一个协议都没有真正执行**（队列空或全部是 ``condition_already_ran``），
   且当日配额未用完 ⇒ 调 ``run_research_propose.py --max 1``；它的
   ``budget_exhausted`` / ``degraded`` / ``hard_stop`` / ``blocked_family`` 原样写进
   digest。**被族配额阻塞的族名**也传给提议者（只有名字，⛔ 不含阈值），
   避免它反复提进一个 3 连败的族。
6. 产出：``<research_dir>/digest/<date>.json`` / ``.md`` 与
   ``<research_dir>/panel/digest.json``（R7 面板只读）。``--dry-run`` **只打印计划**，
   ⛔ 不写库、⛔ 不写 digest、⛔ 不调 LLM。
   ⚠ 本轮没有协议执行、且原因是**每个当前条件都已在台账里** ⇒ digest
   ``status="all_conditions_skipped"``（⛔ 不写成 ``no_protocols``）。

## 退出码

| rc | 含义 |
|---|---|
| 0 | 夜间作业完成（队列空 / 全部正常 / 提议被预算拒绝都算完成） |
| 1 | 有协议 INVALID，或单协议异常（spec 缺失/漂移、审计 rc≠0、复跑异常） |
| 78 / 79 | 研究锁 / 内存地板拒绝（deferred） |
| 80 | 环境错误（解释器/依赖、市场库缺失、台账读失败、digest 写不进去、**提议者环境失败** rc 80/124/2 或 unparsed） |

⚠ 封存段（``end > holdout_lock_date``）**不在这里跑**：``require_allowed`` 会
``HoldoutDenied``，本脚本没有租约（只有 ``run_research_audit.py --holdout`` 可以持）。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.research import holdout, ledger, protocol  # noqa: E402
from src.research import strategy_library  # noqa: E402
from src.research.guard import (  # noqa: E402
    ResearchEnvError,
    ResearchGuardDenied,
    research_guard,
)
from src.research.spec import SpecInvalid, canonical_hash, validate_spec  # noqa: E402

RC_OK = 0
RC_PROTOCOL = 1
RC_ENV = 80

CAP_MB = 3000
FREE_FLOOR_MB = 5000
GUARD_WAIT_S = 1800
AUDIT_TIMEOUT_S = 3600
PROPOSE_TIMEOUT_S = 1800
FAMILY_STREAK_LIMIT = 3

_SUCCESS_VERDICTS = ("PASS", "WEAK_PASS")


# ── 小工具 ──────────────────────────────────────────────────────────────────
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_day(raw: str | None) -> date:
    if raw is None:
        return date.today()
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"--date 须为 YYYY-MM-DD，得到 {raw!r}") from exc


def _r2b():
    """惰性加载 ``scripts/run_strategy_backtest.py`` 以复用 ``required_columns``/``_git_sha``。

    ⚠ 不复制那两段：R2b 改了列契约而这里没跟，复跑会在「少列」上静默失败。
    """
    mod = sys.modules.get("_r6b_r2b")
    if mod is None:
        path = _REPO_ROOT / "scripts" / "run_strategy_backtest.py"
        spec_obj = importlib.util.spec_from_file_location("_r6b_r2b", path)
        if spec_obj is None or spec_obj.loader is None:  # pragma: no cover
            raise RuntimeError(f"无法加载 {path}")
        mod = importlib.util.module_from_spec(spec_obj)
        spec_obj.loader.exec_module(mod)
        sys.modules["_r6b_r2b"] = mod
    return mod


def _protocol_impl_hash(proto: dict) -> str:
    impl = proto.get("implemented_by")
    if not isinstance(impl, dict):
        raise ValueError("协议缺 implemented_by")
    h = impl.get("hash")
    if not isinstance(h, str) or not h:
        raise ValueError("协议 implemented_by.hash 须为非空 str")
    return h


def _family_of(proto: dict) -> str:
    fam = proto.get("family")
    if isinstance(fam, str) and fam.strip():
        return fam.strip()
    return str(proto["protocol_id"])


# ── 队列 ────────────────────────────────────────────────────────────────────
def _budget_of(proto: dict) -> int:
    budget = proto.get("iteration_budget")
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
        raise ValueError(
            f"协议 {proto.get('protocol_id')!r} 的 iteration_budget 非法：{budget!r}")
    return budget


def _count_experiments(conn: sqlite3.Connection | None, protocol_id: str,
                       *, dry_run: bool = False) -> int:
    if conn is None:
        return 0
    try:
        return ledger.count_experiments(conn, protocol_id)
    except sqlite3.OperationalError:
        # ⚠ dry-run 只是打印计划：台账还没建表时把「读不到」当成 0。
        #    live 路径 **fail-closed**（re-raise）：一次锁/损坏不能静默关掉
        #    预算、PASS/WEAK 与族配额三道闸。
        if not dry_run:
            raise
        return 0


def _has_success(conn: sqlite3.Connection | None, protocol_id: str,
                 *, dry_run: bool = False) -> bool:
    if conn is None:
        return False
    try:
        row = conn.execute(
            "SELECT 1 FROM research_experiments WHERE protocol_id=?"
            " AND verdict IN ('PASS','WEAK_PASS') LIMIT 1",
            (protocol_id,)).fetchone()
    except sqlite3.OperationalError:
        if not dry_run:
            raise
        return False
    return row is not None


def _family_recent_verdicts(conn: sqlite3.Connection | None, family: str,
                            limit: int = FAMILY_STREAK_LIMIT,
                            *, dry_run: bool = False) -> list[str]:
    if conn is None:
        return []
    try:
        rows = conn.execute(
            "SELECT verdict FROM research_experiments WHERE mechanism_family=?"
            " AND verdict IN ('PASS','WEAK_PASS','FAIL')"
            " ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (family, int(limit))).fetchall()
    except sqlite3.OperationalError:
        if not dry_run:
            raise
        return []
    return [r[0] for r in rows]


def family_blocked(conn: sqlite3.Connection | None, family: str,
                   *, streak: int = FAMILY_STREAK_LIMIT,
                   dry_run: bool = False) -> bool:
    """最近 ``streak`` 个计数 verdict 都不含 PASS/WEAK_PASS ⇒ 本轮跳过该族。"""
    recent = _family_recent_verdicts(conn, family, streak, dry_run=dry_run)
    return len(recent) >= streak and all(v not in _SUCCESS_VERDICTS for v in recent)


def _family_explored(conn: sqlite3.Connection | None, family: str,
                     *, dry_run: bool = False) -> bool:
    """「已探索」= 至少一个**计数** verdict（PASS/WEAK/FAIL）。

    ⚠ INVALID 不烧 trial，也不说明这条机制被检验过 ⇒ 一个 **INVALID-only** 的族
    仍是未探索族（与 ``ledger.count_experiments`` 的口径一致）。
    """
    if conn is None:
        return False
    try:
        row = conn.execute(
            "SELECT 1 FROM research_experiments WHERE mechanism_family=?"
            " AND verdict IN ('PASS','WEAK_PASS','FAIL') LIMIT 1",
            (family,)).fetchone()
    except sqlite3.OperationalError:
        if not dry_run:
            raise
        return False
    return row is not None


def blocked_family_names(conn: sqlite3.Connection | None, protocols: list[dict],
                         *, dry_run: bool = False) -> list[str]:
    """当前被机制族配额阻塞的族名（**只有名字**，⛔ 不含阈值）。

    来源 = 在册协议族 ∪ 台账里的族；这样提议者不会反复提进一个已被 3 连败阻塞、
    却暂时没有在册协议的族。live 路径台账读错误 ⇒ re-raise（fail-closed）。
    """
    families: set[str] = {_family_of(p) for p in protocols}
    if conn is not None:
        try:
            rows = conn.execute(
                "SELECT DISTINCT mechanism_family FROM research_experiments"
            ).fetchall()
            families |= {str(r[0]) for r in rows if r[0] not in (None, "")}
        except sqlite3.OperationalError:
            if not dry_run:
                raise
    return sorted(f for f in families
                  if family_blocked(conn, f, dry_run=dry_run))


def select_queue(conn: sqlite3.Connection | None, protocols: list[dict],
                 max_protocols: int, *,
                 dry_run: bool = False) -> tuple[list[dict], list[dict]]:
    """按 R6b 的队列口径筛协议；返回 ``(selected, skipped)``。

    ``skipped`` 每项 ``{"protocol_id","family","reason"}``，便于 digest 说明
    「为什么今晚没跑它」。排序：未探索族优先，再按 ``(family, protocol_id)``
    稳定排序（夜间作业必须可复现）。

    ``dry_run=False``（live）时台账读错误 **re-raise**：三道闸宁可停跑，
    ⛔ 不能在锁/损坏时静默放行整条队列。
    """
    if max_protocols < 0:
        raise ValueError("max_protocols 须 >=0")
    ordered = sorted(
        protocols,
        key=lambda p: (1 if _family_explored(conn, _family_of(p),
                                             dry_run=dry_run) else 0,
                       _family_of(p), str(p.get("protocol_id"))))
    selected: list[dict] = []
    skipped: list[dict] = []
    blocked_families: dict[str, bool] = {}
    for proto in ordered:
        pid = str(proto.get("protocol_id"))
        family = _family_of(proto)
        budget = _budget_of(proto)
        if family not in blocked_families:
            blocked_families[family] = family_blocked(
                conn, family, dry_run=dry_run)
        if blocked_families[family]:
            skipped.append({"protocol_id": pid, "family": family,
                            "reason": "family_streak_3_without_weak"})
            continue
        if _has_success(conn, pid, dry_run=dry_run):
            skipped.append({"protocol_id": pid, "family": family,
                            "reason": "has_pass_or_weak"})
            continue
        used = _count_experiments(conn, pid, dry_run=dry_run)
        if used >= budget:
            skipped.append({"protocol_id": pid, "family": family,
                            "reason": f"budget_exhausted ({used}/{budget})"})
            continue
        if len(selected) >= max_protocols:
            skipped.append({"protocol_id": pid, "family": family,
                            "reason": "max_protocols_reached"})
            continue
        selected.append(proto)
    return selected, skipped


def condition_counted(conn: sqlite3.Connection, protocol_id: str, spec_hash: str,
                      start: str, end: str, git_sha: str) -> bool:
    """同条件（含 git_sha）是否已有台账行（**任何 verdict**）⇒ 夜间跳过重跑。

    ⚠ 这里与 :func:`ledger.count_experiments` 的口径**故意不同**：预算只数
    PASS/WEAK/FAIL（INVALID 不烧 trial，见 ledger 模块），但夜间队列必须把
    INVALID 也算成「这一条件今晚已经跑过」——
    否则一份确定性 INVALID 的 spec 会在每一个 git_sha 不变的夜晚无限重跑，
    而 ``executed > 0`` 又会挡住提议者 ⇒ 整个研究循环停在这一份 spec 上。
    要重试一个 INVALID 条件，换 spec（新 hash）或换代码（新 git_sha）即可。
    """
    row = conn.execute(
        "SELECT 1 FROM research_experiments WHERE protocol_id=? AND spec_hash=?"
        " AND data_start=? AND data_end=? AND git_sha=? LIMIT 1",
        (protocol_id, spec_hash, start, end, git_sha)).fetchone()
    return row is not None


# ── 载入协议 / spec ────────────────────────────────────────────────────────
def load_protocols(root: Path) -> tuple[list[dict], list[dict]]:
    """读 ``<root>/protocols/*.json``；坏文件记入 errors，⛔ 不静默跳过。"""
    pdir = protocol.protocols_dir(root)
    protocols: list[dict] = []
    errors: list[dict] = []
    if not pdir.is_dir():
        return protocols, errors
    for path in sorted(pdir.glob("*.json")):
        pid = path.stem
        try:
            protocols.append(protocol.load(pid, dir=root))
        except Exception as exc:  # noqa: BLE001 — 每个坏协议都要在 digest 里点名
            errors.append({"protocol_id": pid, "error_type": type(exc).__name__,
                           "error": str(exc), "path": str(path)})
    return protocols, errors


def load_spec_for(proto: dict, root: Path) -> tuple[dict, Path, str]:
    """按 ``implemented_by.hash`` 取并校验 spec；任何不一致都抛 ``ValueError``。"""
    spec_hash = _protocol_impl_hash(proto)
    path = root / "specs" / f"{spec_hash}.json"
    if not path.is_file():
        raise ValueError(
            f"协议 {proto.get('protocol_id')!r} 的 spec 不在 {path}"
            "（R2b/提议者必须先落盘规范化 spec）")
    raw = json.loads(path.read_text(encoding="utf-8"))
    spec = validate_spec(raw)
    actual = canonical_hash(spec)
    if actual != spec_hash:
        raise ValueError(
            f"spec 的 canonical_hash={actual} 与协议 implemented_by.hash={spec_hash} 不一致")
    for field in ("universe", "benchmark"):
        if spec.get(field) != proto.get(field):
            raise ValueError(
                f"预注册漂移：spec.{field}={spec.get(field)!r} != "
                f"protocol.{field}={proto.get(field)!r}")
    return spec, path, spec_hash


# ── 审计子进程 ─────────────────────────────────────────────────────────────
def _run_audit(protocol_id: str, experiment_id: str, spec_path: Path,
               market_db: Path, ledger_path: Path, out_path: Path) -> dict:
    """以**新进程**跑 R3 独立审计；返回其 rc 与解析后的报告（若写出来了）。"""
    cmd = [
        sys.executable, "-X", "utf8",
        str(_REPO_ROOT / "scripts" / "run_research_audit.py"),
        "--protocol", protocol_id, "--experiment", experiment_id,
        "--spec", str(spec_path),
        "--db", str(market_db), "--research-db", str(ledger_path),
        "--out", str(out_path),
    ]
    try:
        proc = subprocess.run(
            cmd, cwd=str(_REPO_ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=AUDIT_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return {"rc": 124, "ok": False,
                "error": f"审计超过 {AUDIT_TIMEOUT_S}s 未返回"}
    except OSError as exc:
        return {"rc": 80, "ok": False, "error": f"{type(exc).__name__}: {exc}"}
    report = None
    if out_path.is_file():
        try:
            report = json.loads(out_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            report = None
    payload: dict[str, Any] = {
        "rc": proc.returncode,
        "ok": bool(isinstance(report, dict) and report.get("ok")),
        "report_path": str(out_path),
    }
    if report is None:
        payload["stderr"] = (proc.stderr or "")[-1000:]
    else:
        payload["high_findings"] = [
            {"code": f.get("code"), "severity": f.get("severity")}
            for f in report.get("findings", [])
            if isinstance(f, dict) and f.get("severity") == "high"
        ]
    return payload


# ── 单个协议 ────────────────────────────────────────────────────────────────
def execute_protocol(proto: dict, spec: dict, spec_path: Path, spec_hash: str, *,
                     market_db: Path, ledger_path: Path,
                     git_sha: str, digest_dir: Path) -> dict:
    """跑一个协议：面板 → 判分 → 台账 → 独立审计。**串行**，无并发。"""
    from src.research import panel, walk_forward  # 惰性：测试不需要面板即可 import

    pid = str(proto["protocol_id"])
    family = _family_of(proto)
    start, end = spec["start"], spec["end"]
    conn = sqlite3.connect(str(ledger_path), timeout=30)
    experiment_id: str | None = None
    verdict: str | None = None
    try:
        ledger.init_schema(conn)
        holdout.init_schema(conn)
        if condition_counted(conn, pid, spec_hash, start, end, git_sha):
            return {"protocol_id": pid, "family": family, "executed": False,
                    "status": "skipped", "reason": "condition_already_ran"}
        prior = ledger.family_trial_count(conn, family)
        n_trials = prior + 1
        columns = _r2b().required_columns(spec, proto)
        df = panel.load_panel(
            start, end, columns=columns, universe=spec["universe"],
            db_path=str(market_db),
            assert_end=lambda d: holdout.require_allowed(conn, d, protocol_id=pid))
        t0 = time.perf_counter()
        result = walk_forward.evaluate(
            df, spec, proto, family_trial_count=n_trials, spec_hash=spec_hash)
        duration_s = time.perf_counter() - t0
        verdict = result["verdict"]
        if verdict == "INVALID":
            # INVALID 不烧 trial（见 ledger 模块 docstring）⇒ 落盘也必须是 prior。
            result["metrics"]["n_trials"] = prior
        row = {
            "protocol_id": pid,
            "spec_hash": spec_hash,
            "git_sha": git_sha,
            "data_start": start,
            "data_end": end,
            "mechanism_family": family,
            "metrics_json": result["metrics"],
            "gate_margins_json": result["gate_margins"],
            "verdict": verdict,
            "duration_s": duration_s,
        }
        experiment_id = ledger.record(conn, row)
        try:
            strategy_library.append_from_experiment(
                {**row, "experiment_id": experiment_id}, spec)
        except Exception as exc:  # noqa: BLE001
            print(f"[library] append skipped: {type(exc).__name__}: {exc}",
                  file=sys.stderr)
    finally:
        conn.close()

    audit_out = digest_dir / f"{pid}-{experiment_id}.audit.json"
    audit = _run_audit(pid, experiment_id, spec_path, market_db, ledger_path,
                       audit_out)
    return {
        "protocol_id": pid,
        "family": family,
        "executed": True,
        "status": "ok" if verdict != "INVALID" and audit.get("rc") == 0 else "error",
        "verdict": verdict,
        "experiment_id": experiment_id,
        "audit": audit,
    }


# ── 提议者 ──────────────────────────────────────────────────────────────────
def run_proposer(root: Path, *, max_proposals: int = 1,
                 market_db: Path | None = None,
                 blocked_families: list[str] | None = None) -> dict:
    """子进程调 R6b 提议者；返回其最后一行 JSON（⛔ 不伪造结果）。"""
    out_dir = root / "proposals"
    cmd = [
        sys.executable, "-X", "utf8",
        str(_REPO_ROOT / "scripts" / "run_research_propose.py"),
        "--max", str(int(max_proposals)), "--out", str(out_dir),
    ]
    if market_db is not None:
        # 夜间作业的 --db 必须传给提议者，否则它会在另一条库上选训练窗。
        cmd += ["--db", str(market_db)]
    for family in blocked_families or []:
        # 只传族名；阈值的唯一权威仍是协议文件，⛔ 不进提示词。
        cmd += ["--blocked-family", str(family)]
    try:
        proc = subprocess.run(
            cmd, cwd=str(_REPO_ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=PROPOSE_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return {"rc": 124, "status": "timeout"}
    except OSError as exc:
        return {"rc": 80, "status": "error", "error": f"{type(exc).__name__}: {exc}"}
    lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
    parsed = None
    if lines:
        try:
            parsed = json.loads(lines[-1])
        except json.JSONDecodeError:
            parsed = None
    if parsed is None:
        # stdout 被截断/多行时的兜底：提议者把同一份 summary 落在 --out 里。
        fallback = out_dir / f"{date.today().isoformat()}-result.json"
        if fallback.is_file():
            try:
                parsed = json.loads(fallback.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                parsed = None
    result = dict(parsed) if isinstance(parsed, dict) else {"status": "unparsed"}
    result["rc"] = proc.returncode
    if parsed is None:
        result["stderr"] = (proc.stderr or "")[-1000:]
    return result


# ── digest ──────────────────────────────────────────────────────────────────
def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def render_digest_md(digest: dict) -> str:
    lines = [f"# 研究夜跑 digest — {digest.get('date')}", ""]
    lines.append(f"- 状态：{digest.get('status')}")
    deferred = digest.get("deferred")
    if deferred:
        lines.append(f"- 延迟：rc={deferred.get('rc')} "
                     f"{deferred.get('error_type')} — {deferred.get('error')}")
    lines.append(f"- 模式：{'dry-run' if digest.get('dry_run') else '实跑'}")
    lines.append(f"- 最多协议数：{digest.get('max_protocols')}")
    blocked = digest.get("blocked_families") or []
    if blocked:
        lines.append(f"- 阻塞族（3 连败）：{', '.join(blocked)}")
    skipped = digest.get("skipped") or []
    if skipped:
        lines.append("")
        lines.append("## 未选中")
        for item in skipped:
            lines.append(f"- {item.get('protocol_id')} ({item.get('family')})："
                         f"{item.get('reason')}")
    skipped_conditions = digest.get("skipped_conditions") or []
    if skipped_conditions:
        lines.append("")
        lines.append("## 条件已跑过（同一 spec/数据窗/git_sha 已有台账行）")
        for item in skipped_conditions:
            lines.append(f"- {item.get('protocol_id')}：{item.get('reason')}")
    results = digest.get("results") or []
    lines.append("")
    lines.append("## 执行结果")
    if not results:
        lines.append("- （无）")
    for item in results:
        audit = item.get("audit") or {}
        lines.append(
            f"- {item.get('protocol_id')}：{item.get('status')}"
            f" verdict={item.get('verdict')} "
            f"experiment={item.get('experiment_id')} "
            f"audit_rc={audit.get('rc')}")
    proposal = digest.get("proposal")
    if proposal:
        lines.append("")
        lines.append("## 提议者")
        lines.append(f"- status={proposal.get('status')} rc={proposal.get('rc')}")
        for item in proposal.get("proposals") or []:
            if isinstance(item, dict):
                lines.append(f"  - protocol_id={item.get('protocol_id')}")
    errors = digest.get("errors") or []
    if errors:
        lines.append("")
        lines.append("## 错误")
        for item in errors:
            lines.append(f"- {item.get('protocol_id')}: {item.get('error')}")
    return "\n".join(lines).rstrip() + "\n"


def write_digest(root: Path, day: date, digest: dict) -> None:
    """写 ``digest/<date>.json|.md`` 与 ``panel/digest.json``（面板只读）。"""
    digest_dir = root / "digest"
    payload = json.dumps(digest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    _write_text(digest_dir / f"{day.isoformat()}.json", payload)
    _write_text(digest_dir / f"{day.isoformat()}.md", render_digest_md(digest))
    _write_text(root / "panel" / "digest.json", payload)


# ── 主流程 ─────────────────────────────────────────────────────────────────
def _open_ledger(path: Path, *, dry_run: bool) -> sqlite3.Connection | None:
    if dry_run:
        # 只读打开：dry-run ⛔ 不写库（包括 CREATE TABLE IF NOT EXISTS 的 commit）。
        if not path.exists():
            return None
        return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True,
                              timeout=10)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30)
    ledger.init_schema(conn)
    holdout.init_schema(conn)
    return conn


#: 提议者「预期内的跳过」——这些 rc 0 状态不该让夜间作业失败。
_PROPOSER_OK_STATUSES = frozenset({
    "ok", "budget_exhausted", "degraded", "hard_stop",
    "invalid_llm", "invalid_spec", "invalid_draft", "blocked_family",
})


def proposal_failed(proposal: dict) -> bool:
    """提议者失败 ⇒ 夜间作业也必须非 0（⛔ 不把「什么都没跑」记成成功）。"""
    if not isinstance(proposal, dict):
        return True
    rc = proposal.get("rc")
    if rc is not None and rc != 0:
        return True
    return str(proposal.get("status")) not in _PROPOSER_OK_STATUSES


def _run_guarded(args: argparse.Namespace, day: date, root: Path,
                 market_db: Path, digest: dict) -> int:
    ledger_path = root / "ledger.db"
    protocols, errors = load_protocols(root)
    digest["errors"].extend(errors)
    conn = None
    blocked: list[str] = []
    try:
        conn = _open_ledger(ledger_path, dry_run=args.dry_run)
        selected, skipped = select_queue(conn, protocols, args.max_protocols,
                                         dry_run=args.dry_run)
        blocked = blocked_family_names(conn, protocols, dry_run=args.dry_run)
    except sqlite3.Error as exc:
        # live 路径的台账读错误 **fail-closed**：三道队列闸不能静默放行。
        digest["status"] = "error"
        digest["errors"].append({
            "protocol_id": None, "error_type": type(exc).__name__,
            "error": f"台账读取失败（队列闸 fail-closed）：{exc}"})
        if not args.dry_run:
            write_digest(root, day, digest)
        print(json.dumps(digest, ensure_ascii=False, indent=2, sort_keys=True))
        return RC_ENV
    finally:
        if conn is not None:
            conn.close()
    digest["selected"] = [str(p.get("protocol_id")) for p in selected]
    digest["skipped"] = skipped
    digest["blocked_families"] = blocked

    if args.dry_run:
        digest["status"] = "dry_run"
        print(json.dumps(digest, ensure_ascii=False, indent=2, sort_keys=True))
        return RC_PROTOCOL if errors else RC_OK

    git_sha = _r2b()._git_sha()
    digest_dir = root / "digest"
    digest_dir.mkdir(parents=True, exist_ok=True)

    if selected and not market_db.exists():
        digest["status"] = "error"
        digest["errors"].append({"protocol_id": None, "error_type": "FileNotFoundError",
                                 "error": f"市场库不存在：{market_db}"})
        write_digest(root, day, digest)
        print(json.dumps(digest, ensure_ascii=False, indent=2, sort_keys=True))
        return RC_ENV

    protocol_failed = bool(errors)
    executed = 0
    for proto in selected:
        pid = str(proto.get("protocol_id"))
        try:
            spec, spec_path, spec_hash = load_spec_for(proto, root)
        except (ValueError, OSError, SpecInvalid, json.JSONDecodeError) as exc:
            digest["results"].append({
                "protocol_id": pid, "executed": False, "status": "error",
                "reason": f"spec_error: {type(exc).__name__}: {exc}"})
            protocol_failed = True
            continue
        try:
            outcome = execute_protocol(
                proto, spec, spec_path, spec_hash,
                market_db=market_db, ledger_path=ledger_path,
                git_sha=git_sha, digest_dir=digest_dir)
        except Exception as exc:  # noqa: BLE001 — 单协议异常不吞，写 digest 后继续
            digest["results"].append({
                "protocol_id": pid, "executed": False, "status": "error",
                "reason": f"{type(exc).__name__}: {exc}"})
            protocol_failed = True
            continue
        digest["results"].append(outcome)
        if outcome.get("executed"):
            executed += 1
        if outcome.get("status") == "error":
            protocol_failed = True

    # 队列空 / 全部已跑过 ⇒ 让提议者补一个（预算由 cost_governor 把关）。
    # ⚠ blocked 族名一并传给提议者：否则它会反复提进一个 3 连败的族，
    #    每晚都跳过、executed==0、又继续提，直到 cost cap。
    proposal_failed_flag = False
    if executed == 0 and args.max_protocols > 0:
        proposal = run_proposer(root, max_proposals=1, market_db=market_db,
                                blocked_families=blocked)
        digest["proposal"] = proposal
        proposal_failed_flag = proposal_failed(proposal)
    digest["executed"] = executed
    skipped_conditions = [
        {"protocol_id": r.get("protocol_id"), "reason": r.get("reason")}
        for r in digest["results"] if r.get("status") == "skipped"
    ]
    if skipped_conditions:
        digest["skipped_conditions"] = skipped_conditions
    if proposal_failed_flag or protocol_failed:
        digest["status"] = "error"
    elif executed == 0:
        # 「协议全在、但每个当前条件都跑过」≠「队列空」。分开命名，⛔ 不误导。
        all_skipped = (bool(selected) and len(skipped_conditions) == len(digest["results"]))
        digest["status"] = ("all_conditions_skipped" if all_skipped
                            else "no_protocols")
    else:
        digest["status"] = "ok"
    write_digest(root, day, digest)
    print(json.dumps(digest, ensure_ascii=False, indent=2, sort_keys=True))
    if proposal_failed_flag:
        # 提议者环境失败（rc 80/124/2、unparsed…）⇒ 夜间作业必须非 0。
        return RC_ENV
    return RC_PROTOCOL if protocol_failed else RC_OK


def run(args: argparse.Namespace) -> int:
    day = _parse_day(args.date)
    root = protocol.research_dir()
    market_db = Path(args.db) if args.db else protocol.default_db_path()
    digest: dict[str, Any] = {
        "date": day.isoformat(),
        "generated_at": _now_iso(),
        "status": "running",
        "dry_run": bool(args.dry_run),
        "max_protocols": int(args.max_protocols),
        "deferred": None,
        "selected": [],
        "skipped": [],
        "results": [],
        "proposal": None,
        "errors": [],
    }
    try:
        with research_guard("nightly", cap_mb=CAP_MB,
                            free_floor_mb=FREE_FLOOR_MB,
                            wait_s=GUARD_WAIT_S):
            return _run_guarded(args, day, root, market_db, digest)
    except (ResearchGuardDenied, ResearchEnvError) as exc:
        rc = int(getattr(exc, "rc", RC_ENV))
        digest["status"] = "deferred"
        digest["deferred"] = {"rc": rc, "error_type": type(exc).__name__,
                              "error": str(exc)}
        if not args.dry_run:
            try:
                write_digest(root, day, digest)
            except OSError as werr:
                print(f"ERROR: 写 digest 失败：{werr}", file=sys.stderr)
        print(json.dumps(digest, ensure_ascii=False, indent=2, sort_keys=True))
        return rc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="研究翼 R6b 夜间研究跑批（串行）")
    parser.add_argument("--date", default=None, help="YYYY-MM-DD（默认今天）")
    parser.add_argument("--max-protocols", type=int, default=3)
    parser.add_argument("--dry-run", action="store_true",
                        help="只打印计划：不写库、不写 digest、不调 LLM")
    parser.add_argument("--db", default=None,
                        help="市场库路径（默认 panel.DEFAULT_DB / FINAGENT_MARKET_DB）")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (protocol.ProtocolNotFound, protocol.ProtocolTampered,
            protocol.ProtocolInvalid, protocol.HoldoutUnavailable,
            SpecInvalid, holdout.HoldoutDenied, holdout.LeaseDenied,
            sqlite3.Error, ValueError, OSError) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return RC_ENV


if __name__ == "__main__":
    sys.exit(main())
