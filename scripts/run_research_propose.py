# -*- coding: utf-8 -*-
"""研究翼 R6b — **机制先行的策略提议者**（LLM 只提议，系统登记）。

    python -X utf8 -m scripts.run_research_propose \
        [--max 1] [--out <dir>] [--dry-run] [--control-db <agent_events.db>]

## 两步调用（「机制先行」是**调用顺序**，不是一句提示词）

1. **机制**：LLM 先给 ``family`` / ``hypothesis`` / ``mechanism`` /
   **可求值的** ``mechanism_signature`` / ``label_horizon``；
2. **规格**：第二阶段提示词把第一阶段的结论原样带回去，再要 ``spec``。
   规格必须实现该机制（提示词逐字要求），⛔ 不许先写一份看起来会过的 spec。

## D4：提示词里**没有**任何判分阈值

提示词**只含**四样东西：

- 已有机制族覆盖（协议 + 台账里的族名/次数/最后 verdict）；
- **训练段**台账摘要（按 ``data_end <= holdout_lock_date`` 过滤；⛔ 不含 test/holdout 数据）；
- :func:`src.agent.factor_library.list_factors`
- :func:`src.agent.factor_library.raw_columns`
- 可选的 **BLOCKED FAMILIES**：夜间作业传入的「最近连续 3 个计数 verdict 都未达
  WEAK_PASS」的族名（**只有名字**）；提议者若仍提该族 ⇒ ``blocked_family``、
  不跑 stage2、不登记。

⛔ 不传 :data:`src.research.protocol.DEFAULT_THRESHOLDS`，也不传闸门 margin。
判分阈值由系统在 ``protocol.register`` 里用 ``DEFAULT_THRESHOLDS`` 补全并冻结 ——
LLM 看不到、也就不可能对着阈值优化。

## 系统填的字段（LLM 不提供）

- ``spec.start`` / ``spec.end``：取**训练段**（``end = holdout_lock_date``，
  ``start`` = 该日期前 ``LOOKBACK_TRADING_DAYS`` 个交易日）；
- ``folds``：``min_test_folds`` 必须与 ``DEFAULT_THRESHOLDS["min_test_folds"]`` 同一数字；
- ``iteration_budget`` / ``stop_when``：优化类任务只写停止条件；
- ``cost_model``：与 ``spec.default_cost_model()``（Backtester 默认值）同源；
- ``thresholds``：不写 ⇒ ``protocol.register`` 用默认表补齐；
- ``implemented_by``：``{"kind": "spec", "hash": canonical_hash(spec)}``。

## 预算

``cost_governor``：``state`` 为 ``degraded`` / ``hard_stop`` ⇒ 不调用 LLM；
``reserve`` 返回 ``None`` ⇒ ``budget_exhausted``，rc 0；调用结束后 ``settle``。
**输入估计按提示词长度动态算**（两个 provider 调用共用一个 reservation）：
实测 2026-12-06 两份提示词 39,264 / 40,431 字符 ⇒ 合计 36,473 prompt tokens；
旧固定值 12,000 会低 3×，现在取 ``max(40000, 0.6*(2*len(stage1_prompt)+4096))``。
非法 JSON / 非法 spec ⇒ **不登记**，rc 0，并把原因打印出来。
``--dry-run`` ⛔ 不调用 LLM、⛔ 不碰 control DB，只打印第一阶段提示词与计划；
它**也**按封存锁过滤台账（拿不到锁 ⇒ 台账摘要整段不可用，⛔ 不印未过滤的行）。

## 退出码

0 = 完成（包括预算拒绝 / 非法输出 / ``degraded`` / ``hard_stop``）；
2 = 环境错误（市场库读不到、写协议失败、未知异常）。
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.agent import cost_governor  # noqa: E402
from src.agent import factor_library as fl  # noqa: E402
from src.research import hypothesis as hyp_mod  # noqa: E402
from src.research import protocol  # noqa: E402
from src.research.ingest import claims as claims_mod  # noqa: E402
from src.research import spec as spec_mod  # noqa: E402
from src.research.protocol import (  # noqa: E402
    DEFAULT_THRESHOLDS,
    HoldoutUnavailable,
    ProtocolInvalid,
)
from src.research.spec import SpecInvalid, canonical_hash, validate_spec  # noqa: E402

RC_OK = 0
RC_ENV = 2

AGENT_ID = "research_proposer"
#: 两个阶段共用一个 reservation。⚠ 实测（2026-12-06）两次 provider 调用合计
#: 输入 36,473 tokens / 输出 3,004（stage1 17,990+1,655，stage2 18,483+1,349），
#: 旧的固定 12,000 估计会 overshoot 3×。现在按第一阶段提示词长度动态估：
#: 第二阶段提示词 ≈ 第一阶段 + 机制结论，取 ``2*len(stage1_prompt)`` 再按
#: ``EST_CHARS_TO_TOKENS`` 折算，并保留 ``EST_IN_FLOOR`` 地板。
EST_IN_FLOOR = 40000
EST_OUT = 4000
EST_CHARS_TO_TOKENS = 0.6
STAGE2_PROMPT_ALLOWANCE_CHARS = 4096
DEFAULT_CONTROL_DB = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
LOOKBACK_TRADING_DAYS = 1600
DEFAULT_ITERATION_BUDGET = 5
STOP_WHEN = ("族内试验预算用尽，或同一机制族最近连续 3 个计数 verdict 都不含 "
             "WEAK_PASS/PASS，即停止该族（优化类任务只写停止条件）")
#: 系统填入的 folds。``min_test_folds`` **必须**与阈值表同一数字（register 会核）。
DEFAULT_FOLDS = {
    "train_days": 750,
    "test_days": 250,
    "step_days": 250,
    "min_test_folds": int(DEFAULT_THRESHOLDS["min_test_folds"]),
}

_VALID_OPS = ("<", ">", "<=", ">=")

STAGE1_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "family": {"type": "string"},
        "hypothesis": {"type": "string"},
        "mechanism": {"type": "string"},
        "mechanism_signature": {
            "type": "object",
            "properties": {
                "metric": {"type": "string"},
                "op": {"type": "string", "enum": list(_VALID_OPS)},
                "threshold": {"type": "number"},
                "where": {"type": "string", "enum": ["train"]},
            },
            "required": ["metric", "op", "threshold", "where"],
        },
        "label_horizon": {"type": "integer", "minimum": 1},
        "evidence_claim_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["family", "hypothesis", "mechanism", "mechanism_signature",
                 "label_horizon"],
}

STAGE2_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"spec": {"type": "object"}},
    "required": ["spec"],
}


# ── 小工具 ──────────────────────────────────────────────────────────────────
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json_block(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2)


def estimate_input_tokens(stage1_prompt: str) -> int:
    """两阶段调用的输入 token 估计（一个 reservation 覆盖 stage1+stage2）。

    实测 2026-12-06：39,264 / 40,431 字符的两份提示词合计 36,473 prompt tokens
    （≈0.46 tokens/char）。这里按更保守的 ``EST_CHARS_TO_TOKENS=0.6``、把第二阶段
    投影成 ``2*len(stage1)``（含机制结论与安全余量），并保留 ``EST_IN_FLOOR``。
    """
    projected_chars = 2 * len(stage1_prompt) + STAGE2_PROMPT_ALLOWANCE_CHARS
    return max(EST_IN_FLOOR, int(projected_chars * EST_CHARS_TO_TOKENS))


# ── 上下文：提示词只允许这四样 ──────────────────────────────────────────────
def build_ledger_summary(conn: sqlite3.Connection | None,
                         lock_iso: str | None) -> dict:
    """训练段台账摘要（只含族名/次数/verdict；⛔ 不含 metrics 与阈值）。

    ``lock_iso`` 给了就只统计 ``data_end <= lock`` 的行 —— 封存段的行即使
    已经存在，也不进入提示词。``lock_iso is None``（拿不到封存锁）⇒ **fail-closed**：
    整段台账摘要置为不可用，⛔ 不把未过滤的行印进提示词。
    """
    if conn is None:
        return {"available": False, "n_experiments": 0, "families": []}
    if lock_iso is None:
        return {"available": False, "n_experiments": 0, "families": [],
                "reason": "lock_unavailable"}
    try:
        sql = ("SELECT mechanism_family, verdict, data_end FROM research_experiments"
               " WHERE data_end<=?")
        rows = conn.execute(sql, (lock_iso,)).fetchall()
    except sqlite3.OperationalError:
        return {"available": False, "n_experiments": 0, "families": []}

    families: dict[str, dict] = {}
    for family, verdict, _data_end in rows:
        item = families.setdefault(str(family), {
            "n_experiments": 0, "verdict_counts": {}, "last_verdict": None})
        item["n_experiments"] += 1
        item["verdict_counts"][str(verdict)] = (
            item["verdict_counts"].get(str(verdict), 0) + 1)
        item["last_verdict"] = str(verdict)
    return {
        "available": True,
        "n_experiments": len(rows),
        "families": [{"family": name, **families[name]}
                     for name in sorted(families)],
    }


def build_family_coverage(root: Path,
                          ledger_summary: dict) -> tuple[list[dict], int]:
    """已有机制族覆盖 = 协议族 ∪ 台账族（离线可读；坏协议只计数，不阻断）。"""
    coverage: dict[str, dict] = {}
    pdir = protocol.protocols_dir(root)
    bad_protocols = 0
    if pdir.is_dir():
        for path in sorted(pdir.glob("*.json")):
            try:
                proto = protocol.load(path.stem, dir=root)
            except Exception:  # noqa: BLE001 — 提议者不被一个坏协议阻断
                bad_protocols += 1
                continue
            family = proto.get("family") or proto.get("protocol_id")
            item = coverage.setdefault(str(family), {
                "family": str(family), "n_protocols": 0,
                "n_experiments": 0, "last_verdict": None})
            item["n_protocols"] += 1
    for item in ledger_summary.get("families") or []:
        fam = str(item.get("family"))
        target = coverage.setdefault(fam, {
            "family": fam, "n_protocols": 0, "n_experiments": 0,
            "last_verdict": None})
        target["n_experiments"] = int(item.get("n_experiments") or 0)
        target["last_verdict"] = item.get("last_verdict")
    out = [coverage[name] for name in sorted(coverage)]
    return out, bad_protocols


def build_context(root: Path, conn: sqlite3.Connection | None,
                  lock_iso: str | None) -> dict:
    ledger_summary = build_ledger_summary(conn, lock_iso)
    families, bad_protocols = build_family_coverage(root, ledger_summary)
    return {
        "factors": fl.list_factors(),
        "raw_columns": fl.raw_columns(),
        "families": families,
        "ledger": ledger_summary,
        "bad_protocols": bad_protocols,
        # 调用方可填入本轮被族配额阻塞的族名（只有名字，⛔ 不含阈值）。
        "blocked_families": [],
    }


# ── 提示词（⛔ 不含任何判分阈值）────────────────────────────────────────────
_STAGE1_RULES = """你是 A 股量化研究的研究提议者。你只提议研究假设，不执行、不写数据库。
所有事实只能来自下面给出的 FACTOR LIBRARY / RAW COLUMNS / FAMILY COVERAGE / TRAINING LEDGER。

硬规则：
1. **机制先行**：先给出一条经济机制（mechanism，至少 40 字）和一个**可求值的**
   mechanism_signature（metric、op、threshold、where="train"）。signature 是
   机制自己的可证伪预测，不是判分门槛。
2. 再给 hypothesis（一句话假设）、family（机制族名，可复用已有族，也可新建）、
   label_horizon（未来交易日数，>=1）。
3. 判分阈值（PASS/WEAK 门槛）由系统注入并冻结，你看不到，也不需要写；
   ⛔ 不要在输出里猜测或写入任何判分阈值。
4. 只依据 FACTOR LIBRARY 与 RAW COLUMNS 里存在的因子/列名；不要编造。
5. 不要引用任何测试段/封存段数据（提示词里也没有）。
6. 只输出一个 JSON object，不要代码块，不要额外解释。形状：
   {"family": str, "hypothesis": str, "mechanism": str,
    "mechanism_signature": {"metric": str, "op": "<、>、<=、>=" 之一,
                            "threshold": number, "where": "train"},
    "label_horizon": int}
7. 如果 BLOCKED FAMILIES 非空，⛔ 不要提出这些族（它们最近连续 3 个计数
   verdict 都未达 WEAK_PASS；系统会直接拒绝）。请换一个新族或不同机制。
"""

_STAGE2_RULES = """你是 A 股量化研究的研究提议者。第一阶段的机制结论已给出；
现在写一份**实现该机制**的声明式策略 spec。

硬规则：
1. spec 必须服务于第一阶段的 mechanism 与 mechanism_signature；⛔ 不许换成另一套故事。
2. 评测窗口 spec.start / spec.end 由系统按训练段填入 —— ⛔ 不要写这两个键。
3. 判分阈值由系统注入并冻结，你看不到，也不需要写；⛔ 不要写任何判分阈值。
4. 因子与参数只能来自 FACTOR LIBRARY；原始列只能来自 RAW COLUMNS。
5. 不要引用任何测试段/封存段数据（提示词里也没有）。
6. winsor / nan_policy / 因子参数默认值可以省略（系统按默认值补全）。
7. 只输出一个 JSON object：{"spec": {...}}，不要代码块。
   spec 的允许形状（键名逐字）：
   {"spec_version": 1,
    "universe": "all" | "main" | "index:000300",
    "score": {"terms": [{"factor": <FACTOR LIBRARY 里的名字>,
                          "params": {<可选>},
                          "weight": <非零有限数，系统范围 [-3, 3]>,
                          "transform": "z" | "rank"}]}
             或 {"code_hash": <64 位小写十六进制 sha256>},
    "portfolio": {"top_k": int, "weighting": "equal" | "score" | "vol_inv",
                  "rebalance_days": int, "max_weight": number,
                  "industry_cap": number},
    "regime": null 或 {"index": "000300", "ma": int,
                       "when": "above" | "below", "action": "invest" | "cash"},
    "risk": {"stop_loss_pct": null 或 number, "trailing_pct": null 或 number,
             "time_stop_days": null 或 int, "cash_floor": number},
    "execution": {"signal_lag_days": int, "fill": "next_open" | "next_close",
                  "lot": 100},
    "benchmark": "equal_weight_all" | "000300"}
"""

_DICT_HEADER = "\n## FACTOR LIBRARY\n{f}\n\n## RAW COLUMNS\n{r}\n"


def render_stage1_prompt(ctx: dict) -> str:
    return (
        _STAGE1_RULES
        + _DICT_HEADER.format(f=_json_block(ctx["factors"]),
                              r=_json_block(ctx["raw_columns"]))
        + "\n## FAMILY COVERAGE\n"
        + _json_block(ctx["families"])
        + "\n\n## TRAINING LEDGER\n"
        + _json_block(ctx["ledger"])
        + "\n\n## BLOCKED FAMILIES（本轮禁止）\n"
        + _json_block(ctx.get("blocked_families") or [])
        + (("\n\n## CLAIMS（只能引用，⛔ 不能新增）\n"
            + _json_block(ctx["claims"])) if ctx.get("claims") else "")
        + "\n"
    )


def render_stage2_prompt(ctx: dict, stage1: dict) -> str:
    return (
        _STAGE2_RULES
        + "\n## 第一阶段结论（必须实现）\n"
        + _json_block(stage1)
        + _DICT_HEADER.format(f=_json_block(ctx["factors"]),
                              r=_json_block(ctx["raw_columns"]))
        + "\n## FAMILY COVERAGE\n"
        + _json_block(ctx["families"])
        + "\n\n## TRAINING LEDGER\n"
        + _json_block(ctx["ledger"])
        + "\n"
    )


# ── 窗口 / spec / draft（系统填写）─────────────────────────────────────────
def training_window(market_db: Path, lock: date) -> tuple[str, str]:
    """``end = 封存锁日期``，``start`` = 它之前 ``LOOKBACK_TRADING_DAYS`` 个交易日。"""
    if not market_db.exists():
        raise HoldoutUnavailable(f"市场库不存在：{market_db}")
    try:
        con = sqlite3.connect(f"file:{market_db.as_posix()}?mode=ro", uri=True,
                              timeout=10)
        try:
            rows = con.execute(
                "SELECT DISTINCT date FROM stock_daily_qfq WHERE close>0"
                " AND date<=? ORDER BY date", (lock.isoformat(),)).fetchall()
        finally:
            con.close()
    except sqlite3.Error as exc:
        raise HoldoutUnavailable(f"读市场库 {market_db} 失败：{exc}") from exc
    dates = [str(r[0]) for r in rows if r[0] not in (None, "")]
    if not dates:
        raise HoldoutUnavailable(
            f"市场库 {market_db} 在 {lock} 之前没有交易日 ⇒ 无法选训练窗")
    start = dates[max(0, len(dates) - int(LOOKBACK_TRADING_DAYS))]
    return start, lock.isoformat()


def fill_spec(raw_spec: Any, start: str, end: str) -> dict:
    """把 LLM 给的 spec 补上系统字段并 :func:`validate_spec`；非法 ⇒ ``SpecInvalid``。"""
    if not isinstance(raw_spec, dict):
        raise SpecInvalid(f"spec 须为 dict，得到 {type(raw_spec)!r}")
    spec = dict(raw_spec)
    spec["spec_version"] = 1
    # 系统拥有窗口：LLM 写不写都以训练段为准（⛔ 不让它悄悄把 end 推到封存段）。
    spec["start"] = start
    spec["end"] = end
    return validate_spec(spec)


def build_draft(stage1: dict, spec: dict, lock: date) -> dict:
    """把「机制结论 + 已校验 spec」拼成 :func:`protocol.register` 的 draft。"""
    cost = spec_mod.default_cost_model()
    return {
        "family": str(stage1["family"]).strip(),
        "hypothesis": str(stage1["hypothesis"]).strip(),
        "mechanism": str(stage1["mechanism"]).strip(),
        "mechanism_signature": dict(stage1["mechanism_signature"]),
        "universe": spec["universe"],
        "benchmark": spec["benchmark"],
        "label_horizon": int(stage1["label_horizon"]),
        "folds": dict(DEFAULT_FOLDS),
        "iteration_budget": int(DEFAULT_ITERATION_BUDGET),
        "stop_when": STOP_WHEN,
        "cost_model": {
            "commission": float(cost["commission_rate"]),
            "stamp_sell": float(cost["stamp_tax_rate"]),
            "slippage": float(cost["slippage_penalty"]),
            "source": str(cost["source"]),
        },
        # 阈值不写：protocol.register 用 DEFAULT_THRESHOLDS 补齐并冻结。
        "implemented_by": {"kind": "spec", "hash": canonical_hash(spec)},
        "holdout_lock_date": lock.isoformat(),
    }


def persist_spec(spec: dict, spec_hash: str, root: Path) -> Path:
    """把**规范化** spec 落到 ``<root>/specs/<hash>.json``（审计/夜跑默认入口）。

    序列化与 :func:`canonical_hash` 同参 ⇒ 读回后哈希恒等；临时文件 + ``os.replace``。
    """
    path = root / "specs" / f"{spec_hash}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(spec, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")) + "\n"
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    try:
        tmp.write_text(payload, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return path


# ── LLM 调用（可替换：测试 monkeypatch 本函数）──────────────────────────────
def call_llm(stage: str, prompt: str, schema: dict, client) -> dict:
    """一次结构化调用；返回 ``chat_structured`` 的**信封**。测试注入点。"""
    return client.chat_structured(
        prompt, schema, schema_name=f"research_proposer_{stage}", task=AGENT_ID)


def _usage_tokens(client, envelope: dict) -> tuple[int, int]:
    usage = getattr(client, "last_usage", None) or {}
    if not isinstance(usage, dict):
        return 0, 0
    try:
        return int(usage.get("prompt_tokens") or 0), int(
            usage.get("completion_tokens") or 0)
    except (TypeError, ValueError):
        return 0, 0


# ── 一次提议 ────────────────────────────────────────────────────────────────
def propose_one(*, root: Path, market_db: Path, control_db: Path,
                day: str, client=None, dry_run: bool = False,
                blocked_families: list[str] | None = None,
                claims: dict | None = None) -> dict:
    """预算闸 → 两阶段 LLM → 校验 spec → 登记。返回可 JSON 化的结果 dict。

    ``client`` 必须提供 ``chat_structured`` 与 ``last_usage``；``None`` 时构造
    :class:`src.agent.llm_client.LLMClient`（⛔ dry-run 不会走到这里）。
    """
    if dry_run:
        raise ValueError("propose_one 不接受 dry_run；dry-run 由 main 处理")
    conn = None
    reservation_id = None
    actual_in = actual_out = 0
    est_in = EST_IN_FLOOR
    try:
        # ⚠ 窗口 / 上下文 / 第一阶段提示词都在 reserve **之前**算好：
        #   动态估计需要提示词长度；这些步骤只读、不调用 LLM。
        lock = protocol.compute_holdout_lock_date(db_path=market_db)
        start, end = training_window(market_db, lock)
        research_conn = _open_research_ledger_ro(root)
        try:
            ctx = build_context(root, research_conn, lock.isoformat())
        finally:
            if research_conn is not None:
                research_conn.close()
        blocked = sorted({str(f).strip() for f in (blocked_families or [])
                          if str(f).strip()})
        ctx["blocked_families"] = blocked
        ctx["claims"] = claims
        stage1_prompt = render_stage1_prompt(ctx)
        est_in = estimate_input_tokens(stage1_prompt)

        conn = sqlite3.connect(str(control_db), timeout=30)
        cost_governor.init_schema(conn)
        state = cost_governor.state(conn, day)
        if state != "normal":
            return {"status": state, "rc": RC_OK,
                    "note": "cost_governor state != normal ⇒ 不调用 LLM"}
        reservation_id = cost_governor.reserve(
            conn, day, AGENT_ID, est_in, EST_OUT)
        if reservation_id is None:
            return {"status": "budget_exhausted", "rc": RC_OK,
                    "note": "cost_governor.reserve 返回 None ⇒ 不调用 LLM"}

        if client is None:
            from src.agent.llm_client import LLMClient
            client = LLMClient(provider="deepseek", task=AGENT_ID)

        # 1) 机制先行
        env1 = call_llm("stage1", stage1_prompt, STAGE1_SCHEMA, client)
        u = _usage_tokens(client, env1)
        actual_in += u[0]
        actual_out += u[1]
        if not env1.get("ok"):
            return {"status": "invalid_llm", "stage": "stage1",
                    "rc": RC_OK, "errors": env1.get("errors"),
                    "raw": str(env1.get("raw"))[:800]}
        stage1 = env1["parsed"]
        if claims is not None:
            try:
                hyp_mod.validate_hypothesis(stage1, claims)
            except ValueError as exc:
                return {"status": "invalid_claims", "rc": RC_OK,
                        "error": str(exc)}

        # 机制族配额：被阻塞的族连 stage2 都不跑（省一次 provider 调用），
        # 由夜间作业把 blocked 族名传进来。⛔ 不登记。
        family = str(stage1.get("family") or "").strip()
        if family and family in blocked:
            return {"status": "blocked_family", "rc": RC_OK,
                    "family": family,
                    "note": "第一阶段提议的族在 BLOCKED FAMILIES 里 ⇒ 不跑 stage2、不登记"}

        # 2) 规格
        env2 = call_llm("stage2", render_stage2_prompt(ctx, stage1),
                        STAGE2_SCHEMA, client)
        u = _usage_tokens(client, env2)
        actual_in += u[0]
        actual_out += u[1]
        if not env2.get("ok"):
            return {"status": "invalid_llm", "stage": "stage2",
                    "rc": RC_OK, "errors": env2.get("errors"),
                    "raw": str(env2.get("raw"))[:800]}

        try:
            spec = fill_spec(env2["parsed"].get("spec"), start, end)
            spec_hash = canonical_hash(spec)
            draft = build_draft(stage1, spec, lock)
        except (SpecInvalid, ProtocolInvalid, KeyError, TypeError, ValueError) as exc:
            return {"status": "invalid_spec", "rc": RC_OK,
                    "error_type": type(exc).__name__, "error": str(exc)}

        # 先落 spec 再登记：协议一旦可见，夜跑/审计就能按 hash 找到它。
        spec_path = persist_spec(spec, spec_hash, root)
        proto = protocol.register(draft, db_path=market_db, out_dir=root)
        if claims is not None:
            hyp_mod.write_sidecar(root, stage1, claims, proto["protocol_id"])
        return {
            "status": "ok",
            "rc": RC_OK,
            "protocol_id": proto["protocol_id"],
            "family": proto["family"],
            "spec_hash": spec_hash,
            "spec_path": str(spec_path),
            "holdout_lock_date": proto["holdout_lock_date"],
        }
    except HoldoutUnavailable as exc:
        return {"status": "holdout_unavailable", "rc": RC_ENV, "error": str(exc)}
    except ProtocolInvalid as exc:
        return {"status": "invalid_draft", "rc": RC_OK,
                "error_type": type(exc).__name__, "error": str(exc)}
    except Exception as exc:  # noqa: BLE001 — 环境/传输失败必须显式带回
        return {"status": "env_error", "rc": RC_ENV,
                "error_type": type(exc).__name__, "error": str(exc)}
    finally:
        if reservation_id is not None and conn is not None:
            try:
                cost_governor.settle(
                    conn, reservation_id,
                    actual_in if actual_in > 0 else est_in,
                    actual_out if actual_out > 0 else EST_OUT)
            except Exception as exc:  # noqa: BLE001 — 结算失败不能被静默吞
                print(f"ERROR: cost_governor.settle 失败：{exc}", file=sys.stderr)
        if conn is not None:
            conn.close()


def _open_research_ledger_ro(root: Path) -> sqlite3.Connection | None:
    path = root / "ledger.db"
    if not path.exists():
        return None
    try:
        return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True,
                              timeout=10)
    except sqlite3.Error:
        return None


def _write_out(out_dir: Path, day: str, result: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    pid = result.get("protocol_id")
    name = f"{day}-proposal-{pid}.json" if pid else f"{day}-proposal.json"
    (out_dir / name).write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")


# ── CLI ─────────────────────────────────────────────────────────────────────
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="研究翼 R6b 机制先行提议者（LLM 只提议，系统登记）")
    parser.add_argument("--max", type=int, default=1, dest="max_proposals",
                        help="最多提议/登记几个协议（默认 1）")
    parser.add_argument("--out", default=None, help="把结果 JSON 写到该目录")
    parser.add_argument("--dry-run", action="store_true",
                        help="不调用 LLM、不碰 control DB；只打印计划/提示词")
    parser.add_argument("--control-db", default=None,
                        help=f"cost_governor 的 control DB（默认 "
                             f"AGENT_EVENTS_DB 或 {DEFAULT_CONTROL_DB}）")
    parser.add_argument("--db", default=None,
                        help="市场库路径（默认 FINAGENT_MARKET_DB / 生产库）")
    parser.add_argument("--blocked-family", action="append", default=[],
                        dest="blocked_families", metavar="NAME",
                        help="被机制族配额阻塞的族名（可重复；只有名字，不含阈值）")
    parser.add_argument("--claims", default=None,
                        help='JSON {"claim_ids":[...]}（研报 claim → 假设）')
    parser.add_argument("--claims-db", default=None,
                        help="claims 研究库（默认 research_dir/research.db）")
    args = parser.parse_args(argv)
    if args.max_proposals < 0:
        print("ERROR: --max 须 >=0", file=sys.stderr)
        return RC_ENV

    root = protocol.research_dir()
    market_db = Path(args.db) if args.db else protocol.default_db_path()
    control_db = Path(args.control_db) if args.control_db else Path(
        os.environ.get("AGENT_EVENTS_DB") or DEFAULT_CONTROL_DB)
    day = date.today().isoformat()
    claims = None
    if args.claims:
        try:
            raw = json.loads(Path(args.claims).read_text(encoding="utf-8"))
            claim_ids = raw.get("claim_ids") if isinstance(raw, dict) else raw
            cconn = claims_mod.connect(args.claims_db)
            try:
                claims = hyp_mod.build_evidence(cconn, list(claim_ids))
            finally:
                cconn.close()
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR: claims 读取失败: {type(exc).__name__}: {exc}",
                  file=sys.stderr)
            return RC_ENV

    if args.dry_run:
        # ⚠ dry-run 也必须按封存锁过滤台账：拿不到锁 ⇒ 摘要 fail-closed（置为不可用），
        #   ⛔ 不把封存段之后的训练台账行印进提示词。
        try:
            lock_iso = protocol.compute_holdout_lock_date(
                db_path=market_db).isoformat()
        except HoldoutUnavailable:
            lock_iso = None
        research_conn = _open_research_ledger_ro(root)
        try:
            ctx = build_context(root, research_conn, lock_iso)
        finally:
            if research_conn is not None:
                research_conn.close()
        ctx["blocked_families"] = sorted(
            {str(f).strip() for f in args.blocked_families if str(f).strip()})
        payload = {
            "status": "dry_run",
            "rc": RC_OK,
            "note": "dry-run 不调用 LLM、不写 control DB、不登记协议",
            "market_db": str(market_db),
            "control_db": str(control_db),
            "holdout_lock_date": lock_iso,
            "ledger_filtered": lock_iso is not None,
            "blocked_families": ctx["blocked_families"],
            "stage1_prompt": render_stage1_prompt(ctx),
        }
        text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
        # ⚠ stdout 的**最后一行**必须是单个 JSON object：夜间作业按行解析；
        #   多行 pretty JSON 的末行只有 ``}``。
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        if args.out:
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            (out / f"{day}-dry-run.json").write_text(text + "\n",
                                                     encoding="utf-8", newline="\n")
        return RC_OK

    results: list[dict] = []
    status = "ok"
    for _ in range(args.max_proposals):
        result = propose_one(root=root, market_db=market_db,
                             control_db=control_db, day=day,
                             blocked_families=list(args.blocked_families))
        results.append(result)
        status = str(result.get("status"))
        if args.out and result.get("status") == "ok":
            _write_out(Path(args.out), day, result)
        if status != "ok":
            break

    summary = {
        "status": status if results else "noop",
        "rc": RC_OK,
        "date": day,
        "proposals": [r for r in results if r.get("status") == "ok"],
        "skipped": results,
    }
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{day}-result.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n")
    # ⚠ 最后一行是**单个 JSON object**（夜间作业按行解析）。
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    env_error = any(r.get("rc") == RC_ENV for r in results)
    return RC_ENV if env_error else RC_OK


if __name__ == "__main__":
    sys.exit(main())
