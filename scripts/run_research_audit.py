# -*- coding: utf-8 -*-
"""研究翼 R3b — **独立研究审计**：新进程重新加载数据复跑 + 封存租约。

    python scripts/run_research_audit.py --protocol <id> --experiment <id> \
        [--spec <file.json>] [--code <file.py>] [--holdout] [--out <json>] \
        [--db <market_data.db>] [--research-db <ledger.db>]

## 它做什么

1. ``protocol.load``（含哈希 + preregistry 链）与台账行；
2. :func:`src.research.critic.audit_spec_fields` + :func:`critic.audit_experiment`
   做**静态/台账自洽**检查；
2b. :func:`critic.leak_replay`（**静态阶段，持租约之前**）：只加载训练侧面板
   （``end = min(spec.end, holdout_lock_date)``），``t0`` = 协议
   ``folds.train_days`` 推出的第一折训练段最后一天，扰动 ``t0`` 之后的数据，
   看 ``t0`` 之前的分数是否变化。``stable is not True`` ⇒ **high**
   ``leak_detected`` / ``leak_unverified``；非数值列盲区 ⇒ medium
   ``leak_blind_columns``。⛔ 不读封存段、不需要租约；
3. **独立复跑**：起一个**新进程**（``--_worker`` 模式）重新 ``protocol.load``、
   重新读 spec、重新 ``load_panel`` + ``walk_forward.evaluate`` —— ⛔ 不读实验缓存；
   **code spec** ⇒ worker 在沙箱子进程里 ``code_spec.run_code(code, df)`` →
   ``code_spec.to_score_matrix`` → ``evaluate(score_override=...)``（同一份代码，
   sha256 必须等于 ``score.code_hash``）；
   与台账记录的 ``metrics`` 逐字段比对，相对容差**固定 1e-9**
   （R1 的协议登记拒绝未知键，``audit_rel_tol`` 无法登记进 thresholds）；
4. ``--holdout``：**只有本脚本**可以持租约
   ``issue_lease → consume(run_id) → require_allowed（worker 内）→ finish(result_hash)``；
   任何异常都 ``expire``（写入 ``research_holdout_access`` 的 ``expired`` 事件）或
   保持 ``in_progress``，并在输出里点名 —— ⛔ 不静默吞。

## 退出码

| rc | 含义 |
|---|---|
| 0 | 审计通过（没有 ``high`` finding） |
| 1 | 审计不通过（有 ``high`` finding：``rerun_mismatch`` / 判决自洽失败 …） |
| 2 | 环境/协议错误（协议读不到、实验不存在、spec 缺失/哈希不符、封存访问被拒、复跑进程异常） |

## spec 从哪来（brief 没写的那一格）

台账行只存 ``spec_hash``，⛔ 不存 spec 正文。所以本脚本按顺序解析：

1. ``--spec <file>``；
2. ``<research_dir>/specs/<spec_hash>.json``（nightly/proposer 若把 spec 落在这里，可直接审）。

两处都没有 ⇒ rc 2。拿到后必须 ``canonical_hash(spec) == experiment.spec_hash``，
且 ``spec.start/end == 台账的 data_start/data_end``，否则 rc 2（⛔ 不拿另一份 spec 冒充）。

⚠ ``<research_dir>/specs/<spec_hash>.json`` 目前**不是**所有路径都会自动落盘
（R2b 侧另行补）：若该文件不存在，调用方**必须**显式给 ``--spec``，否则 rc 2。

**code spec 的代码正文**按顺序解析：``--code`` → 台账 ``metrics.code_path`` →
``<research_dir>/code/<code_hash>.py``（R4 的 ``code_spec.write_code_artifact``）。
三处都读不到 ⇒ rc 2（提示这两条路径）；读到的字节 sha256 必须等于
``spec.score.code_hash``，⛔ 不拿另一份代码冒充。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.agent import factor_library as fl  # noqa: E402
from src.research import (  # noqa: E402
    code_spec, critic, holdout, ledger, panel, protocol,
)
from src.research.spec import SpecInvalid, canonical_hash, validate_spec  # noqa: E402

#: 复跑比对容差：**固定** 1e-9 相对（⛔ 不从 thresholds 读未知键）。
RERUN_REL_TOL = 1e-9

#: worker 子进程的最长墙钟（防挂死；超时 ⇒ rc 2，不产生「看似通过」的结果）。
WORKER_TIMEOUT_S = 1800

_RC_OK, _RC_HIGH, _RC_ENV = 0, 1, 2


# ── 路径 / 小工具 ───────────────────────────────────────────────────────────
def _research_db_path(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    return protocol.research_dir() / "ledger.db"


def _research_root(protocol_dir: str | None) -> Path:
    """研究根目录：``--protocol-dir`` 优先，否则按环境变量解析。"""
    return Path(protocol_dir) if protocol_dir else protocol.research_dir()


def _spec_by_hash_path(spec_hash: str, protocol_dir: str | None = None) -> Path:
    return _research_root(protocol_dir) / "specs" / f"{spec_hash}.json"


def _write_out(path: str | None, payload: dict) -> None:
    if not path:
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                 encoding="utf-8", newline="\n")


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _required_columns(spec: dict, proto: dict) -> list[str]:
    """与 ``scripts/run_strategy_backtest.required_columns`` **同一口径**（惰性 import）。

    ⚠ 不复制那十行：R2b 改了列契约而 R3 没跟，会让复跑在「少列」上静默失败。
    """
    path = _REPO_ROOT / "scripts" / "run_strategy_backtest.py"
    mod = sys.modules.get("_r2b_columns")
    if mod is None:
        spec_obj = importlib.util.spec_from_file_location("_r2b_columns", path)
        if spec_obj is None or spec_obj.loader is None:  # pragma: no cover
            raise RuntimeError(f"无法加载 {path} 以复用 required_columns")
        mod = importlib.util.module_from_spec(spec_obj)
        spec_obj.loader.exec_module(mod)
        sys.modules["_r2b_columns"] = mod
    return mod.required_columns(spec, proto)


# ── 泄漏盲区：只报「这个实验真正读到的列」 ──────────────────────────────────
def _referenced_columns(spec: dict, code_text: str | None) -> set[str] | None:
    """实验**真正读到**的面板列；``None`` = 无法判定（code spec 且没给代码）。

    - terms spec：各 term 的 ``factor_library.FACTORS[name]["inputs"]`` 并集；
    - code spec：``code_spec.referenced_columns(code)``（需 ``--code``）。

    ⚠ 面板天然带 ``industry``（字符串）与 ``is_st``（布尔）——它们被 ``_perturb``
    跳过，但**不意味着**每个实验都有盲区。只有 score 真读它们时才算盲区；
    否则每份审计都会挂着一条恒在的 medium，长期会把真盲区淹掉。
    """
    score = spec.get("score") if isinstance(spec.get("score"), dict) else {}
    if "code_hash" in score:
        if code_text is None:
            return None
        return set(code_spec.referenced_columns(code_text))
    cols: set[str] = set()
    for term in score.get("terms") or []:
        name = term.get("factor") if isinstance(term, dict) else None
        info = fl.FACTORS.get(name) if isinstance(name, str) else None
        if isinstance(info, dict):
            cols |= set(info.get("inputs") or ())
    return cols


def _blind_column_finding(skipped: list[str],
                          referenced: set[str] | None) -> dict | None:
    """``skipped`` ∩ ``referenced`` 非空才产生 medium；否则 ``None``（⛔ 噪声）。"""
    if not skipped or referenced is None:
        return None
    blind = sorted(set(str(c) for c in skipped) & set(referenced))
    if not blind:
        return None
    return {
        "code": "leak_blind_columns", "severity": "medium",
        "note": f"非数值列未参与扰动，且本实验确实读取：{blind}；若 score 读取这些列的"
                "未来值，本次泄漏复跑对那条通路没有检验力"}


def _audit_columns(spec: dict, proto: dict, code_text: str | None) -> list[str]:
    """判决/泄漏面板要加载的列（terms spec 与 code spec 同一口径）。"""
    cols = set(_required_columns(spec, proto))
    if code_text:
        cols |= set(code_spec.referenced_columns(code_text)) - {
            "code", "date", "symbol"}
    return sorted(cols)


def _resolve_code(spec: dict, args: argparse.Namespace,
                  metrics: dict) -> tuple[str | None, Path | None, str | None]:
    """code spec 的代码正文：``--code`` → ``metrics.code_path`` → R4 的
    ``<research_root>/code/<code_hash>.py``。sha256 必须等于 ``code_hash``。

    三处都没有 ⇒ ``ValueError``（由 main 映射成 rc 2，并提示可用的两条路径）。
    """
    if not code_spec.spec_is_code(spec):
        return None, None, None
    score = spec.get("score") if isinstance(spec.get("score"), dict) else {}
    expected = score.get("code_hash")
    candidates: list[Path] = []
    if args.code:
        candidates.append(Path(args.code))
    recorded = metrics.get("code_path")
    if isinstance(recorded, str) and recorded.strip():
        candidates.append(Path(recorded))
    artifact = code_spec.code_artifact_path(
        str(expected), root=_research_root(args.protocol_dir))
    candidates.append(artifact)
    path = next((p for p in candidates if p.exists()), None)
    if path is None:
        raise ValueError(
            "找不到 code spec 的代码正文：请提供 --code，或确认 R4 已落盘 "
            f"{artifact}（台账 metrics.code_path={recorded!r}）")
    text = path.read_text(encoding="utf-8")
    if code_spec.code_hash(text) != expected:
        raise ValueError(
            f"代码 sha256 与 spec.score.code_hash 不一致：{path}"
            f"（{code_spec.code_hash(text)} != {expected}）")
    # 入口以**已登记 spec** 为准（R4 F3 把 entry 纳入了 canonical_hash）；
    # 台账 metrics.entry 只是冗余记录。
    entry = score.get("entry")
    if not isinstance(entry, str) or not entry:
        entry = metrics.get("entry")
    return text, path, (entry if isinstance(entry, str) and entry else "score")


def _code_score_fn(code_text: str, entry: str, winsor):
    """给 ``leak_replay`` 用的 score_fn：沙箱跑代码 → 与 engine 同形状的矩阵。"""
    def score_fn(frame, _spec):
        fv = code_spec.run_code(code_text, frame, entry=entry)
        return code_spec.to_score_matrix(fv, frame, winsor=winsor)
    return score_fn


def _as_mapping(value: Any, name: str) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as e:
            raise ValueError(f"{name} 不是合法 JSON 文本：{e}") from e
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(f"{name} 须为 JSON object，得到 {type(value)!r}")


def _read_experiment(conn: sqlite3.Connection, experiment_id: str) -> dict | None:
    cols = ",".join(ledger.COLUMNS)
    row = conn.execute(
        f"SELECT {cols} FROM research_experiments WHERE experiment_id=?",
        (experiment_id,)).fetchone()
    if row is None:
        return None
    return dict(zip(ledger.COLUMNS, row))


def _prior_experiments(conn: sqlite3.Connection, family: str,
                       exclude_id: str) -> list[dict]:
    cols = ",".join(ledger.COLUMNS)
    out = []
    for row in conn.execute(
            f"SELECT {cols} FROM research_experiments WHERE mechanism_family=?"
            " ORDER BY created_at, experiment_id", (family,)):
        exp = dict(zip(ledger.COLUMNS, row))
        if exp["experiment_id"] != exclude_id:
            out.append(exp)
    return out


# ── metrics 比对 ────────────────────────────────────────────────────────────
def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _close(a: float, b: float, rel_tol: float) -> bool:
    if a == b:
        return True
    if not (math.isfinite(a) and math.isfinite(b)):
        return False
    return abs(a - b) <= rel_tol * max(abs(a), abs(b))


def compare_metrics(recorded: Any, rerun: Any, *, rel_tol: float = RERUN_REL_TOL,
                    path: str = "") -> list[dict]:
    """逐字段比对两份 metrics；返回差异列表（空 = 一致）。"""
    out: list[dict] = []

    def add(kind: str, p: str, a: Any, b: Any) -> None:
        item: dict[str, Any] = {"path": p, "kind": kind, "recorded": a, "rerun": b}
        if _is_num(a) and _is_num(b) and math.isfinite(float(a)) and math.isfinite(float(b)):
            denom = max(abs(float(a)), abs(float(b)))
            item["rel_diff"] = (abs(float(a) - float(b)) / denom) if denom else None
        out.append(item)

    if isinstance(recorded, dict) and isinstance(rerun, dict):
        for key in sorted(set(recorded) | set(rerun)):
            p = f"{path}.{key}" if path else key
            if key not in recorded:
                add("missing_recorded", p, None, rerun[key])
            elif key not in rerun:
                add("missing_rerun", p, recorded[key], None)
            else:
                # ⚠ 必须 extend：递归返回的是**新**列表。旧版丢弃它 ⇒ 任何
                #   dict/list 里的差异都报不出来（复跑审计恒绿）。测试咬住这一条。
                out.extend(compare_metrics(recorded[key], rerun[key],
                                           rel_tol=rel_tol, path=p))
    elif isinstance(recorded, list) and isinstance(rerun, list):
        if len(recorded) != len(rerun):
            add("length", path, len(recorded), len(rerun))
        else:
            for i, (a, b) in enumerate(zip(recorded, rerun)):
                out.extend(compare_metrics(a, b, rel_tol=rel_tol,
                                           path=f"{path}[{i}]"))
    elif _is_num(recorded) and _is_num(rerun):
        if not _close(float(recorded), float(rerun), rel_tol):
            add("value", path, recorded, rerun)
    else:
        if recorded != rerun:
            add("value", path, recorded, rerun)
    return out


# ── worker（新进程）────────────────────────────────────────────────────────
def _worker(job_path: str) -> int:
    """复跑进程：重新读协议/spec/面板 → evaluate → stdout 一行 JSON。"""
    try:
        job = json.loads(Path(job_path).read_text(encoding="utf-8"))
        proto = protocol.load(job["protocol_id"], dir=job.get("protocol_dir"))
        raw = json.loads(Path(job["spec_path"]).read_text(encoding="utf-8"))
        spec = validate_spec(raw)
        if canonical_hash(spec) != job["spec_hash"]:
            raise ValueError("spec 的 canonical_hash 与 job 声明的不一致")
        if spec["start"] != job["start"] or spec["end"] != job["end"]:
            raise ValueError("spec 的 start/end 与台账的 data_start/data_end 不一致")
        from src.research import panel, walk_forward

        lease_id, run_id = job.get("lease_id"), job.get("run_id")
        research_db = job.get("research_db")
        conn = None
        if lease_id or research_db:
            conn = sqlite3.connect(research_db)
        try:
            def assert_end(end):
                holdout.require_allowed(
                    conn, end, protocol_id=job["protocol_id"],
                    lease_id=lease_id, run_id=run_id, dir=job.get("protocol_dir"))

            df = panel.load_panel(
                spec["start"], spec["end"], columns=job["columns"],
                universe=spec["universe"], db_path=job.get("market_db"),
                assert_end=assert_end)
            code_path = job.get("code_path")
            if code_path:
                # R4 code spec：**在沙箱子进程里**重跑同一份代码；sha256 必须同源。
                code_text = Path(code_path).read_text(encoding="utf-8")
                expected = (spec.get("score") or {}).get("code_hash")
                if code_spec.code_hash(code_text) != expected:
                    raise ValueError(
                        "代码 sha256 与 spec.score.code_hash 不一致 ⇒ 拒绝复跑")
                fv = code_spec.run_code(
                    code_text, df, entry=job.get("code_entry") or "score")
                score = code_spec.to_score_matrix(
                    fv, df,
                    winsor=(spec.get("score") or {}).get("winsor", [0.01, 0.99]))
                result = walk_forward.evaluate(
                    df, spec, proto, score_override=score,
                    family_trial_count=job.get("family_trial_count"),
                    spec_hash=job["spec_hash"])
            else:
                result = walk_forward.evaluate(
                    df, spec, proto,
                    family_trial_count=job.get("family_trial_count"),
                    spec_hash=job["spec_hash"])
        finally:
            if conn is not None:
                conn.close()
        print(json.dumps({"ok": True, "result": result}, ensure_ascii=False,
                         sort_keys=True), flush=True)
        return 0
    except Exception as e:  # noqa: BLE001 — 必须把失败原因带回父进程，⛔ 不吞
        print(json.dumps({
            "ok": False, "error_type": type(e).__name__, "error": str(e),
            "reason": getattr(e, "reason", None),
        }, ensure_ascii=False, sort_keys=True), flush=True)
        return 3


def _spawn_worker(job: dict) -> dict:
    """起新进程跑 worker；返回 ``{"ok":..., "result"/"error"}``。"""
    fd, job_path = tempfile_job(job)
    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(__file__).resolve()),
             "--_worker", job_path],
            cwd=str(_REPO_ROOT), capture_output=True, text=True,
            # ⚠ Windows 的 text=True 默认用 locale（GBK）解码，而 worker 用
            #   ``-X utf8`` 写 stdout ⇒ 错误信息里的中文会让读取线程 UnicodeDecodeError，
            #   父进程只看到「WorkerNoOutput」，真因被吞掉。
            encoding="utf-8", errors="replace",
            timeout=WORKER_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error_type": "WorkerTimeout",
                "error": f"worker 超过 {WORKER_TIMEOUT_S}s 未返回"}
    finally:
        try:
            os.unlink(job_path)
        except OSError:
            pass
    lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if not lines:
        return {"ok": False, "error_type": "WorkerNoOutput",
                "error": f"worker rc={proc.returncode} stderr={(proc.stderr or '')[-800:]}"}
    try:
        payload = json.loads(lines[-1])
    except json.JSONDecodeError:
        return {"ok": False, "error_type": "WorkerBadJSON",
                "error": f"worker 末行不是 JSON: {lines[-1][:500]!r}"}
    payload["worker_rc"] = proc.returncode
    return payload


def tempfile_job(job: dict) -> tuple[int, str]:
    import tempfile
    fd, path = tempfile.mkstemp(prefix="research-audit-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(job, fh, ensure_ascii=False)
    return -1, path


# ── 主流程 ─────────────────────────────────────────────────────────────────
def _find_spec(args: argparse.Namespace, spec_hash: str) -> Path | None:
    if args.spec:
        return Path(args.spec)
    candidate = _spec_by_hash_path(spec_hash, args.protocol_dir)
    return candidate if candidate.exists() else None


def run(args: argparse.Namespace) -> int:
    market_db = Path(args.db) if args.db else protocol.default_db_path()
    research_db = _research_db_path(args.research_db)
    if not market_db.exists():
        print(f"ERROR: 市场库不存在：{market_db}", file=sys.stderr)
        return _RC_ENV
    if not research_db.exists():
        print(f"ERROR: 研究台账不存在：{research_db}", file=sys.stderr)
        return _RC_ENV

    # ⚠ --protocol-dir 必须同时传给 load 与 worker，否则两者会在不同根目录读协议。
    proto = protocol.load(args.protocol, dir=args.protocol_dir)  # 失败 → main 捕获
    conn = sqlite3.connect(str(research_db), timeout=30)
    lease_id: str | None = None
    lease_run_id: str | None = None
    findings: list[dict] = []
    rerun_info: dict[str, Any] = {"status": "not_run"}
    try:
        ledger.init_schema(conn)
        holdout.init_schema(conn)
        experiment = _read_experiment(conn, args.experiment)
        if experiment is None:
            print(f"ERROR: 实验 {args.experiment!r} 不在 {research_db}", file=sys.stderr)
            return _RC_ENV
        if experiment["protocol_id"] != args.protocol:
            print("ERROR: 实验的 protocol_id 与 --protocol 不一致 ⇒ 拒绝复跑\n"
                  f"  experiment = {experiment['protocol_id']!r}\n"
                  f"  --protocol = {args.protocol!r}", file=sys.stderr)
            return _RC_ENV

        spec_path = _find_spec(args, experiment["spec_hash"])
        if spec_path is None:
            print(
                "ERROR: 找不到这次实验的 spec。台账只存 spec_hash，请提供 --spec，\n"
                f"       或把 spec 放到 {_spec_by_hash_path(experiment['spec_hash'], args.protocol_dir)}",
                file=sys.stderr)
            return _RC_ENV
        spec = validate_spec(json.loads(spec_path.read_text(encoding="utf-8")))
        if canonical_hash(spec) != experiment["spec_hash"]:
            print("ERROR: spec 的 canonical_hash 与台账不一致 ⇒ 拒绝复跑\n"
                  f"  台账 spec_hash = {experiment['spec_hash']}\n"
                  f"  文件 spec_hash = {canonical_hash(spec)}", file=sys.stderr)
            return _RC_ENV
        if spec["start"] != experiment["data_start"] or spec["end"] != experiment["data_end"]:
            print("ERROR: spec 的 start/end 与台账 data_start/data_end 不一致 ⇒ 拒绝复跑",
                  file=sys.stderr)
            return _RC_ENV

        metrics = _as_mapping(experiment["metrics_json"], "metrics_json")
        # R4 code 分支：--code → metrics.code_path → code/<hash>.py；sha256 必须同源。
        code_text, code_path, code_entry = _resolve_code(spec, args, metrics)
        code_score = (
            _code_score_fn(code_text, code_entry or "score",
                           (spec.get("score") or {}).get("winsor", [0.01, 0.99]))
            if code_text else None)
        experiment_view = dict(experiment)
        experiment_view["metrics"] = metrics
        experiment_view["gate_margins"] = _as_mapping(
            experiment["gate_margins_json"], "gate_margins_json")

        # 1) 静态 / 台账自洽
        field_findings = critic.audit_spec_fields(spec)
        verdict = critic.audit_experiment(
            experiment_view, proto, ledger_conn=conn,
            prior_experiments=_prior_experiments(
                conn, experiment["mechanism_family"], args.experiment))
        findings.extend(field_findings)
        findings.extend(verdict["findings"])
        if experiment["spec_hash"] != holdout.protocol_impl_hash(proto):
            findings.append({
                "code": "experiment_protocol_spec_mismatch", "severity": "high",
                "note": f"实验 spec_hash={experiment['spec_hash']} 与协议登记的 "
                        f"implemented_by.hash={holdout.protocol_impl_hash(proto)} 不一致"})

        # 1b) **泄漏复跑**（静态阶段，⛔ 不读封存段、不需要租约）。
        # t0 = 第一折**训练段最后一天**（协议 folds.train_days），⛔ 不用封存边界：
        # 问的是「训练段的分数是否依赖训练段之后的数据」。
        lock = protocol.coerce_date(proto["holdout_lock_date"], "holdout_lock_date")
        # ⚠ code spec 的列 = base + 代码字面量引用列（与 R4 required_columns 同口径）。
        columns = _audit_columns(spec, proto, code_text)
        rerun_info["leak_replay"] = {"status": "not_run"}
        try:
            leak_end = min(protocol.coerce_date(spec["end"], "end"), lock)
            leak_df = panel.load_panel(
                spec["start"], leak_end.isoformat(), columns=columns,
                universe=spec["universe"], db_path=str(market_db))
            fold_cfg = proto.get("folds") if isinstance(proto.get("folds"), dict) else {}
            train_days = fold_cfg.get("train_days")
            dates = pd.DatetimeIndex(pd.to_datetime(leak_df["date"])).unique().sort_values()
            if (isinstance(train_days, bool) or not isinstance(train_days, int)
                    or train_days < 1 or len(dates) <= train_days):
                findings.append({
                    "code": "leak_unverified", "severity": "high",
                    "note": f"无法从协议 folds 推出训练段最后一天：train_days={train_days!r}，"
                            f"训练侧面板日期数={len(dates)} ⇒ 泄漏复跑没有执行"
                            "（⛔ 不当作通过）"})
                rerun_info["leak_replay"] = {
                    "status": "unverified", "reason": "no_train_boundary",
                    "train_days": train_days, "n_dates": int(len(dates))}
            else:
                t0 = dates[int(train_days) - 1]
                leak = critic.leak_replay(
                    leak_df, spec, t0=t0, score_fn=code_score)
                info = {
                    "status": "ok",
                    "t0": leak.get("t0"),
                    "stable": leak.get("stable"),
                    "changed_cells": leak.get("changed_cells"),
                    "n_cells": leak.get("n_cells"),
                    "n_perturbed_rows": leak.get("n_perturbed_rows"),
                    "reason": leak.get("reason"),
                    "skipped_non_numeric": leak.get("skipped_non_numeric") or [],
                    "first_change": leak.get("first_change"),
                }
                rerun_info["leak_replay"] = info
                if leak.get("stable") is not True:
                    findings.append({
                        "code": ("leak_detected" if leak.get("stable") is False
                                 else "leak_unverified"),
                        "severity": "high",
                        "note": f"t0={info['t0']}（第一折训练段最后一天）："
                                f"stable={info['stable']!r}，"
                                f"changed_cells={info['changed_cells']} / "
                                f"n_cells={info['n_cells']}，reason={info['reason']!r}，"
                                f"first_change={info['first_change']} ⇒ "
                                "扰动 t0 之后的数据改变了 t0 之前的分数（或没有可扰动行）"})
                # 只报「本实验真正读到的非数值列」——否则 industry/is_st 会让每条
                # 审计都挂一条恒在的 medium，真盲区会被噪声淹掉。
                referenced = _referenced_columns(spec, code_text)
                info["referenced_columns"] = (
                    sorted(referenced) if referenced is not None else None)
                blind = _blind_column_finding(info["skipped_non_numeric"], referenced)
                if blind is not None:
                    findings.append(blind)
                elif info["skipped_non_numeric"] and referenced is None:
                    verdict["unknowns"].append(
                        "leak_blind_columns 未判定：code spec 未提供 --code ⇒ 无法知道它"
                        "读取哪些列（面板非数值列本就不会被数值扰动）")
        except code_spec.CodeError as e:
            # 沙箱静态/动态拒绝（future:shift_negative 等）⇒ 这是**泄漏结论**，
            # ⛔ 不是环境错误；静态阶段即 rc 1，不进入 worker。
            err_code = str(getattr(e, "code", "") or "")
            # 静态校验的码形如 ``rejected:future:shift_negative`` ⇒ 含 ``future:``
            # 就是**未来函数结论**；其它（sandbox_exit/contract:*）是未验证。
            findings.append({
                "code": ("leak_detected" if "future:" in err_code
                         else "leak_unverified"),
                "severity": "high",
                "note": f"code spec 在沙箱里被拒绝/无法执行：{err_code}（{e}）"
                        "⇒ 静态阶段即失败，⛔ 不进入复跑"})
            rerun_info["leak_replay"] = {
                "status": "error", "error_type": type(e).__name__,
                "error_code": err_code, "error": str(e)}
        except Exception as e:  # noqa: BLE001 — 未验证必须显式 high，⛔ 不吞
            findings.append({
                "code": "leak_unverified", "severity": "high",
                "note": f"泄漏复跑无法执行（{type(e).__name__}: {e}）⇒ 未验证，"
                        "⛔ 不当作通过"})
            rerun_info["leak_replay"] = {
                "status": "error", "error_type": type(e).__name__, "error": str(e)}

        # 2) 封存租约（只有本脚本可以持）
        end_d = protocol.coerce_date(experiment["data_end"], "data_end")
        sealed = end_d > lock
        static_high = sorted({f["code"] for f in findings
                              if f.get("severity") == "high"})
        if static_high:
            # ⚠ 静态审计已经有 high ⇒ 复跑不可能把 rc 变回 0；而且一旦它是封存段，
            #   一次性租约 consumed 后同协议永久 `already_consumed`。⇒ 统一短路。
            holdout_skip = bool(args.holdout and sealed)
            rerun_info.update(
                status="skipped", static_high=static_high, lease_id=None,
                lease_note=("静态审计已有 high ⇒ **不复跑**"
                            + ("，也不签发/不消费封存租约" if holdout_skip else "")
                            + f"；codes={static_high}"))
            if holdout_skip:
                rerun_info["holdout_skipped"] = "static_high"
            else:
                rerun_info["rerun_skipped"] = "static_high"
            return _finish(conn, args, experiment, findings, verdict["unknowns"],
                           rerun_info, event_error=False)
        if args.holdout and sealed:
            lease_run_id = "audit-" + uuid.uuid4().hex[:16]
            lease_id = holdout.issue_lease(
                conn, args.protocol, holdout.protocol_impl_hash(proto),
                run_id=lease_run_id, dir=args.protocol_dir)
            holdout.consume(conn, lease_id, run_id=lease_run_id)
        elif args.holdout:
            rerun_info["lease_note"] = f"data_end={end_d} <= 封存锁 {lock} ⇒ 训练段，不需要租约"
        else:
            rerun_info["lease_note"] = (
                "未传 --holdout；若 data_end 越过封存锁，require_allowed 会拒绝并记 denied")

        # 3) 新进程独立复跑
        # ⚠ ``columns`` 已在 1b) 泄漏复跑处算好并复用（⛔ 不重复 exec 那个脚本）。
        # R2b 的 metrics 键名在演进：``n_trials``（新）与 ``family_trial_count``（旧）。
        # 复跑必须用**台账里那一次**的 n_trials，否则 DSR 会按另一个试验数重算。
        recorded_ntrials = metrics.get("n_trials", metrics.get("family_trial_count"))
        job = {
            "protocol_id": args.protocol,
            "protocol_dir": args.protocol_dir,
            "spec_path": str(spec_path.resolve()),
            "spec_hash": experiment["spec_hash"],
            "start": experiment["data_start"],
            "end": experiment["data_end"],
            "columns": columns,
            "market_db": str(market_db),
            "research_db": str(research_db),
            "lease_id": lease_id,
            "run_id": lease_run_id,
            "family_trial_count": recorded_ntrials,
            # code spec：worker 在**沙箱子进程**里重跑同一份代码。
            "code_path": str(code_path.resolve()) if code_path else None,
            "code_entry": code_entry,
        }
        worker = _spawn_worker(job)
        if not worker.get("ok"):
            findings.append({
                "code": "rerun_error", "severity": "high",
                "note": f"独立复跑失败（{worker.get('error_type')}）："
                        f"{worker.get('error')}"})
            rerun_info.update(status="error", error_type=worker.get("error_type"),
                              error=worker.get("error"),
                              reason=worker.get("reason"),
                              lease_id=lease_id)
            if lease_id is not None:
                _expire_on_failure(conn, lease_id, rerun_info)
            return _finish(conn, args, experiment, findings, verdict["unknowns"],
                           rerun_info, event_error=True)

        result = worker["result"]
        rerun_metrics = result.get("metrics")
        if not isinstance(rerun_metrics, dict):
            findings.append({"code": "rerun_no_metrics", "severity": "high",
                             "note": "worker 返回的 result 没有 metrics"})
            if lease_id is not None:
                _expire_on_failure(conn, lease_id, rerun_info)
            return _finish(conn, args, experiment, findings, verdict["unknowns"],
                           rerun_info, event_error=True)

        diffs = compare_metrics(metrics, rerun_metrics, rel_tol=RERUN_REL_TOL)
        if diffs:
            shown = diffs[:5]
            findings.append({
                "code": "rerun_mismatch", "severity": "high",
                "note": f"{len(diffs)} 个字段与记录不一致（相对容差 {RERUN_REL_TOL}）；"
                        f"前 {len(shown)} 项：{shown}"})
        rerun_info.update(
            status="ok", metrics_diff=diffs[:50], metrics_diff_count=len(diffs),
            verdict=result.get("verdict"), lease_id=lease_id,
            worker_rc=worker.get("worker_rc"))

        # 4) 完成租约（result_hash = sha256(metrics_json)）
        if lease_id is not None:
            try:
                holdout.finish(
                    conn, lease_id, run_id=lease_run_id,
                    result_hash=hashlib.sha256(
                        _canonical_json(rerun_metrics).encode("utf-8")).hexdigest())
                rerun_info["lease_status"] = "consumed"
            except Exception as e:  # noqa: BLE001 — 租约收尾失败必须显式记录
                _expire_on_failure(conn, lease_id, rerun_info)
                findings.append({
                    "code": "holdout_finish_failed", "severity": "high",
                    "note": f"复跑完成但租约 finish 失败（{type(e).__name__}: {e}）⇒ "
                            "本次审计结果不可当作已消费的封存检验"})
                return _finish(conn, args, experiment, findings, verdict["unknowns"],
                               rerun_info, event_error=True)

        return _finish(conn, args, experiment, findings, verdict["unknowns"],
                       rerun_info, event_error=False)
    except holdout.LeaseDenied as e:
        # 签发/开封/完成被状态机拒绝：写 denied 已在 holdout 内部完成；
        # 若手里已有租约（consume/finish 阶段失败），显式 expire 而不是留在 in_progress。
        print(f"ERROR: LeaseDenied({e.reason}): {e}", file=sys.stderr)
        if lease_id is not None:
            info: dict[str, Any] = {"lease_id": lease_id}
            _expire_on_failure(conn, lease_id, info)
            print(f"  lease: {info.get('lease_status')}", file=sys.stderr)
        return _RC_ENV
    except holdout.HoldoutDenied as e:
        print(f"ERROR: HoldoutDenied({e.reason}): {e}", file=sys.stderr)
        if lease_id is not None:
            _expire_on_failure(conn, lease_id, {"lease_id": lease_id})
        return _RC_ENV
    except Exception as e:  # noqa: BLE001 — ⛔ 不许静默吞；租约必须收尾
        print(f"ERROR: 未预期异常 {type(e).__name__}: {e}", file=sys.stderr)
        if lease_id is not None:
            info = {"lease_id": lease_id}
            _expire_on_failure(conn, lease_id, info)
            print(f"  lease: {info.get('lease_status')}", file=sys.stderr)
        return _RC_ENV
    finally:
        conn.close()


def _expire_on_failure(conn: sqlite3.Connection, lease_id: str, info: dict) -> None:
    """异常时不静默：显式 expire（写 expired 事件），失败也点名。"""
    try:
        holdout.expire(conn, lease_id, by="audit:run_research_audit")
        info["lease_status"] = "expired"
    except Exception as e:  # noqa: BLE001
        info["lease_status"] = "in_progress"
        info["lease_error"] = f"expire 失败：{type(e).__name__}: {e}"


def _finish(conn: sqlite3.Connection, args: argparse.Namespace, experiment: dict,
            findings: list[dict], unknowns: list[str], rerun_info: dict,
            *, event_error: bool) -> int:
    ok = not any(f["severity"] == "high" for f in findings)
    payload = {
        "ok": ok,
        "experiment_id": experiment["experiment_id"],
        "protocol_id": experiment["protocol_id"],
        "findings": findings,
        "unknowns": unknowns,
        "checked_at": critic._now_iso(),
        "rerun": rerun_info,
        "rerun_rel_tol": RERUN_REL_TOL,
    }
    _write_out(args.out, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    if event_error:
        return _RC_ENV
    return _RC_OK if ok else _RC_HIGH


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # ⚠ worker 模式必须在**主参数校验之前**分流：主 parser 的 --protocol/--experiment
    #   是 required，只传 --_worker 会被 argparse 直接拒绝（旧版就死在这里）。
    if "--_worker" in argv:
        worker_parser = argparse.ArgumentParser(add_help=False)
        worker_parser.add_argument("--_worker", required=True)
        ns, _ = worker_parser.parse_known_args(argv)
        return _worker(ns._worker)

    parser = argparse.ArgumentParser(description="独立研究审计（R3b）")
    parser.add_argument("--protocol", required=True, help="12 位十六进制协议 id")
    parser.add_argument("--experiment", required=True, help="台账 experiment_id")
    parser.add_argument("--spec", default=None,
                        help="spec JSON（默认查 <research_dir>/specs/<spec_hash>.json）")
    parser.add_argument("--code", default=None,
                        help="R4 code spec 的代码正文文件（用于 referenced_columns / "
                             "泄漏盲区判定；须与 spec.score.code_hash 同源）")
    parser.add_argument("--holdout", action="store_true",
                        help="越过封存锁时持租约（只有本脚本可以）")
    parser.add_argument("--out", default=None, help="把审计 JSON 另存到该路径")
    parser.add_argument("--db", default=None, help="市场库路径")
    parser.add_argument("--research-db", default=None,
                        help="研究台账路径（默认 <research_dir>/ledger.db）")
    parser.add_argument("--protocol-dir", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--_worker", default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args._worker:
        return _worker(args._worker)
    try:
        return run(args)
    except (protocol.ProtocolNotFound, protocol.ProtocolTampered,
            protocol.ProtocolInvalid, SpecInvalid, holdout.HoldoutDenied,
            holdout.LeaseDenied, sqlite3.Error, ValueError, OSError) as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        return _RC_ENV


if __name__ == "__main__":
    sys.exit(main())
