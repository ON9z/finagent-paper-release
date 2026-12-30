# -*- coding: utf-8 -*-
"""研究翼 R1 — **可冻结的预注册协议**（规范化 dict，⛔ 不是 dataclass）。

## 为什么是 dict 而不是 dataclass

协议必须能 **JSON 往返**（``register`` 落盘 → ``load`` 读回 → R2/R3 消费）。
dataclass 的字段默认值 / 类型转换会在往返中引入第二套口径；dict 只有一个权威来源：
``logs/research/protocols/<protocol_id>.json`` 的字节。

## 两条不可逆的冻结（本模块存在的理由）

1. **封存锁日期**（``holdout_lock_date``）在**登记那一刻**按当时库里的
   ``stock_daily_qfq`` 交易日历算出并写死 —— 取升序 ``DISTINCT date``（``close>0``）
   的索引 ``int(len*0.8)``。此后 ``load`` **永不重算**（⛔ 不改用今天、⛔ 不随数据增长漂移）。
   读不到库 ⇒ :class:`HoldoutUnavailable`，**拒绝登记**（⛔ 不许用今天顶替）。
2. **阈值**（``thresholds``）在登记时由 :data:`DEFAULT_THRESHOLDS` 补齐并冻结。
   调用方只能**覆盖数值**：未知键 ⇒ ``ValueError``；删除键 ⇒ 默认值自动补回（删不掉）。
   ⚠ 阈值只存在协议里；D4 要求它对 LLM 不可见 —— 提示词侧由调用方负责，
   本模块只保证「协议文件是阈值的唯一权威」。

## 与 ``src.agent.preregistry`` 的关系（只读复用，⛔ 不改它）

``register`` 追加一条到 ``<out_dir>/preregistry.jsonl``（append-only + 链式哈希），
并逐字填满 ``Preregistry._REQUIRED`` 的 factor 形状（它的必填字段与我们不同）。
⛔ **不写** ``docs/v3-preregistry.jsonl``。

``load`` 除校验协议文件自带的 ``canonical_hash`` 外，若同目录有 preregistry，
还会**重算整条哈希链**并逐字段对照登记条目 —— 所以改协议文件里任何一个字符
（包括 ``registered_at``）都会抛 :class:`ProtocolTampered`。

## 路径解析（测试用）

所有默认路径都经 :func:`research_dir` 在**调用时**解析，顺序：
环境变量 ``FINAGENT_RESEARCH_DIR`` → 仓库 ``logs/research``。
⚠ 不要把它 import 成常量再用（测试要能把它指到 tmp 目录）。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import operator
import os
import re
import sqlite3
import uuid
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

from src.agent.preregistry import Preregistry

__all__ = [
    "DEFAULT_THRESHOLDS",
    "HoldoutUnavailable",
    "ProtocolNotFound",
    "ProtocolTampered",
    "ProtocolInvalid",
    "OPS",
    "canonical_hash",
    "coerce_date",
    "compute_holdout_lock_date",
    "evaluate_signature",
    "load",
    "register",
    "research_dir",
    "resolve_thresholds",
    "validate_draft",
]

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT_DIR = _REPO_ROOT / "logs" / "research"
#: 市场库默认路径（与 ``factor_backtester.DB`` / ``panel.DEFAULT_DB`` 同一条；
#: ⛔ 不 import panel，避免为一条路径把 pandas 拖进登记路径）。
#: ⚠ **调用时**解析 ``FINAGENT_MARKET_DB`` —— 不在 import 时固化
#: （否则测试/运维进程在 import 之后改环境变量不会生效）。
_DEFAULT_DB_RAW = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

PROTOCOL_FILE_SUFFIX = ".json"
PREREG_NAME = "preregistry.jsonl"
PREREG_CHAIN_NAME = "preregistry.chainhash"


class ProtocolInvalid(ValueError):
    """draft 不满足协议形状 / 阈值覆盖非法。"""


class ProtocolNotFound(KeyError):
    """``load`` 找不到 ``protocols/<id>.json``。"""


class ProtocolTampered(RuntimeError):
    """协议文件哈希不符 / preregistry 链断 / 文件与登记条目不一致。"""


class HoldoutUnavailable(RuntimeError):
    """封存锁日期无法计算（库不存在、读不到、或没有交易日）⇒ 拒绝登记。"""


# ── 默认阈值（登记时冻结；⚠ 本文件是**唯一**默认值来源）────────────────────
DEFAULT_THRESHOLDS: dict[str, Any] = {
    "pass": {
        "rank_ic": 0.020, "icir": 0.30, "q5_q1_net_annual": 0.03,
        "ls_sharpe_net": 0.50, "pbo_max": 0.30, "dsr_min": 0.95,
        "degradation_min": 0.50, "ci95_lower_min": 0.0,
        "capacity_med_amount_min": 10_000_000, "turnover_max_daily": 0.50,
    },
    "weak": {
        "rank_ic": 0.010, "icir": 0.15, "ls_sharpe_net": 0.20,
        "pbo_max": 0.50, "degradation_min": 0.30,
    },
    "min_test_folds": 3, "min_test_days": 250,
    "embargo_days": "max(label_horizon, 20) + 1",
}
#: ``embargo_days`` 的表达式在登记时**求值**成 int（冻结算术结果，不留表达式）。
_EMBARGO_EXPR = "max(label_horizon, 20) + 1"

OPS = {"<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge}

# ── draft 字段表（逐字来自任务书）────────────────────────────────────────────
_DRAFT_REQUIRED = (
    "hypothesis", "mechanism", "mechanism_signature", "universe", "benchmark",
    "label_horizon", "folds", "iteration_budget", "stop_when", "cost_model",
    "implemented_by",
)
#: 调用方**可以**提供、但会被覆盖/校验的登记期字段
#: ``family`` = 机制族名（省略 ⇒ 冻结成 ``protocol_id``）。同一 family 下的不同协议
#: 共享 trial 预算 ⇒ DSR 的 ``n_trials`` 按族累计（见 ``run_strategy_backtest``）。
_DRAFT_OPTIONAL = ("thresholds", "holdout_lock_date", "family")
_ALLOWED_DRAFT = set(_DRAFT_REQUIRED) | set(_DRAFT_OPTIONAL) | {"protocol_id"}

_FOLD_KEYS = ("train_days", "test_days", "step_days", "min_test_folds")
_SIG_KEYS = ("metric", "op", "threshold", "where")
_COST_KEYS = ("commission", "stamp_sell", "slippage", "source")
_IMPL_KEYS = ("kind", "hash")

#: 规范化哈希**不覆盖**的元数据键（正文之外的记账字段）。
#: ``registered_at`` 的单点篡改由「与 preregistry 登记条目逐字段对照」兜住；
#: ``canonical_hash`` 是文件里存放的哈希本身，显然不能进入哈希输入。
_META_KEYS = frozenset({"registered_at", "prev_hash", "chainhash", "canonical_hash"})

_INDEX_RE = re.compile(r"^index:\d{6}$")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


# ── 路径 / 序列化 ────────────────────────────────────────────────────────────
def research_dir() -> Path:
    """研究产物根目录（**调用时**解析，测试可经环境变量指到 tmp）。"""
    env = os.environ.get("FINAGENT_RESEARCH_DIR")
    return Path(env) if env else DEFAULT_OUT_DIR


def default_db_path() -> Path:
    """市场库默认路径（**调用时**解析 ``FINAGENT_MARKET_DB``）。"""
    env = os.environ.get("FINAGENT_MARKET_DB")
    return Path(env) if env else Path(_DEFAULT_DB_RAW)


def protocols_dir(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else research_dir()) / "protocols"


def _canonical_json(obj: Any) -> str:
    """确定性序列化：排序键 + 紧凑分隔 + UTF-8 原文（ensure_ascii=False）。"""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_hash(protocol: dict) -> str:
    """正文（去掉 ``registered_at/prev_hash/chainhash`` 等元数据）的 sha256。"""
    if not isinstance(protocol, dict):
        raise TypeError(f"canonical_hash 需要 dict，得到 {type(protocol)!r}")
    body = {k: v for k, v in protocol.items() if k not in _META_KEYS}
    return hashlib.sha256(_canonical_json(body).encode("utf-8")).hexdigest()


def coerce_date(value: Any, name: str = "date") -> date:
    """``date`` / ``datetime`` / ISO 字符串 → ``datetime.date``。"""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError as e:
            raise ValueError(f"{name}={value!r} 不是合法 ISO 日期") from e
    raise TypeError(f"{name} 须为 datetime.date / ISO str，得到 {type(value)!r}")


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite_num(v: Any) -> bool:
    return _is_num(v) and math.isfinite(float(v))


# ── 阈值 ────────────────────────────────────────────────────────────────────
def _merge_thresholds(resolved: dict, override: dict, path: tuple[str, ...]) -> None:
    if not isinstance(override, dict):
        raise ProtocolInvalid(f"阈值 {'.'.join(path) or '<root>'} 须为 dict")
    for k, v in override.items():
        key_path = ".".join((*path, k))
        if k not in resolved:
            raise ProtocolInvalid(f"未知阈值键 {key_path!r}；⛔ 不允许新增键")
        base = resolved[k]
        if isinstance(base, dict):
            if not isinstance(v, dict):
                raise ProtocolInvalid(f"阈值组 {key_path!r} 须为 dict")
            _merge_thresholds(base, v, (*path, k))
        else:
            if not _finite_num(v):
                raise ProtocolInvalid(
                    f"阈值 {key_path!r} 只能覆盖为有限数值，得到 {v!r}")
            resolved[k] = v


def resolve_thresholds(override: dict | None, label_horizon: int) -> dict:
    """默认表 + 数值覆盖 → 冻结的 thresholds（深拷贝，⛔ 不改 :data:`DEFAULT_THRESHOLDS`）。"""
    resolved = deepcopy(DEFAULT_THRESHOLDS)
    if override is not None:
        _merge_thresholds(resolved, override, ())
    # 表达式求值：冻结成整数，协议里不留可重解释的算式。
    if resolved.get("embargo_days") == _EMBARGO_EXPR:
        resolved["embargo_days"] = max(int(label_horizon), 20) + 1
    embargo = resolved.get("embargo_days")
    if not _is_int(embargo) or embargo < 1:
        raise ProtocolInvalid(
            f"thresholds.embargo_days 须为 >=1 的整数交易日，得到 {embargo!r}")
    if not _is_int(resolved.get("min_test_folds")) or resolved["min_test_folds"] < 1:
        raise ProtocolInvalid("thresholds.min_test_folds 须为 >=1 的整数")
    if not _is_int(resolved.get("min_test_days")) or resolved["min_test_days"] < 1:
        raise ProtocolInvalid("thresholds.min_test_days 须为 >=1 的整数")
    return resolved


# ── draft 校验 ──────────────────────────────────────────────────────────────
def _validate_signature(sig: Any) -> None:
    if not isinstance(sig, dict):
        raise ProtocolInvalid("mechanism_signature 须为 dict")
    extra = set(sig) - set(_SIG_KEYS)
    missing = [k for k in _SIG_KEYS if k not in sig]
    if extra:
        raise ProtocolInvalid(f"mechanism_signature 含未知键 {sorted(extra)}")
    if missing:
        raise ProtocolInvalid(f"mechanism_signature 缺键 {missing}")
    if not isinstance(sig["metric"], str) or not sig["metric"].strip():
        raise ProtocolInvalid("mechanism_signature.metric 须为非空 str")
    if sig["op"] not in OPS:
        raise ProtocolInvalid(
            f"mechanism_signature.op={sig['op']!r} 非法；允许 {sorted(OPS)}")
    if not _finite_num(sig["threshold"]):
        raise ProtocolInvalid("mechanism_signature.threshold 须为有限数值")
    if sig["where"] != "train":
        raise ProtocolInvalid(
            f"mechanism_signature.where={sig['where']!r}；只能在训练段求值（'train'）")


def _validate_folds(folds: Any) -> None:
    if not isinstance(folds, dict):
        raise ProtocolInvalid("folds 须为 dict")
    extra = set(folds) - set(_FOLD_KEYS)
    missing = [k for k in _FOLD_KEYS if k not in folds]
    if extra:
        raise ProtocolInvalid(f"folds 含未知键 {sorted(extra)}")
    if missing:
        raise ProtocolInvalid(f"folds 缺键 {missing}")
    for k in _FOLD_KEYS:
        if not _is_int(folds[k]) or folds[k] < 1:
            raise ProtocolInvalid(f"folds.{k} 须为 >=1 的整数，得到 {folds[k]!r}")


def _validate_cost_model(cost: Any) -> None:
    if not isinstance(cost, dict):
        raise ProtocolInvalid("cost_model 须为 dict")
    missing = [k for k in _COST_KEYS if k not in cost]
    if missing:
        raise ProtocolInvalid(f"cost_model 缺键 {missing}")
    for k in ("commission", "stamp_sell", "slippage"):
        if not _finite_num(cost[k]) or cost[k] < 0:
            raise ProtocolInvalid(f"cost_model.{k} 须为 >=0 的有限数值，得到 {cost[k]!r}")
    if not isinstance(cost["source"], str) or not cost["source"].strip():
        raise ProtocolInvalid("cost_model.source 须为非空 str")
    # 额外成本项（如 transfer_fee）允许，但必须是有限数值，⛔ 不许藏自由文本。
    for k, v in cost.items():
        if k in _COST_KEYS:
            continue
        if not _finite_num(v) or v < 0:
            raise ProtocolInvalid(f"cost_model.{k} 须为 >=0 的有限数值，得到 {v!r}")


def _validate_impl(impl: Any) -> None:
    if not isinstance(impl, dict):
        raise ProtocolInvalid("implemented_by 须为 dict")
    extra = set(impl) - set(_IMPL_KEYS)
    missing = [k for k in _IMPL_KEYS if k not in impl]
    if extra:
        raise ProtocolInvalid(f"implemented_by 含未知键 {sorted(extra)}")
    if missing:
        raise ProtocolInvalid(f"implemented_by 缺键 {missing}")
    if impl["kind"] not in ("spec", "code"):
        raise ProtocolInvalid(f"implemented_by.kind={impl['kind']!r} 须为 'spec'|'code'")
    if not isinstance(impl["hash"], str) or not _HEX64_RE.match(impl["hash"]):
        raise ProtocolInvalid("implemented_by.hash 须为 64 位小写十六进制 sha256")


def validate_draft(draft: dict) -> None:
    """校验 draft 的必填字段与形状；不读库、不算锁日期。"""
    if not isinstance(draft, dict):
        raise ProtocolInvalid(f"draft 须为 dict，得到 {type(draft)!r}")
    if "protocol_id" in draft:
        raise ProtocolInvalid("protocol_id 由登记时生成（uuid4().hex[:12]），⛔ 不接受调用方提供")
    unknown = set(draft) - _ALLOWED_DRAFT
    if unknown:
        raise ProtocolInvalid(f"draft 含未知字段 {sorted(unknown)}；⛔ 不许静默忽略")
    missing = [k for k in _DRAFT_REQUIRED if k not in draft]
    if missing:
        raise ProtocolInvalid(f"draft 缺必填字段 {missing}")

    hyp = draft["hypothesis"]
    if not isinstance(hyp, str) or not hyp.strip():
        raise ProtocolInvalid("hypothesis 须为非空 str")
    mech = draft["mechanism"]
    if not isinstance(mech, str) or len(mech.strip()) < 40:
        raise ProtocolInvalid(
            f"mechanism 须 >=40 字的经济机制说明，得到 {len(mech.strip()) if isinstance(mech, str) else type(mech)!r}")
    stop = draft["stop_when"]
    if not isinstance(stop, str) or not stop.strip():
        raise ProtocolInvalid(
            "stop_when 须为非空 str（优化类任务只写停止条件，⛔ 不写完成条件）")
    if not _is_int(draft["iteration_budget"]) or draft["iteration_budget"] < 1:
        raise ProtocolInvalid("iteration_budget 须为 >=1 的整数")
    if not _is_int(draft["label_horizon"]) or draft["label_horizon"] < 1:
        raise ProtocolInvalid("label_horizon 须为 >=1 的整数")

    uni = draft["universe"]
    if not isinstance(uni, str) or not (uni in ("all", "main") or _INDEX_RE.match(uni)):
        raise ProtocolInvalid(
            f"universe={uni!r} 非法；允许 'all' | 'main' | 'index:NNNNNN'")
    bench = draft["benchmark"]
    if not isinstance(bench, str) or not bench.strip():
        raise ProtocolInvalid("benchmark 须为非空 str")

    # ``family`` 可选：省略 ⇒ 登记时冻结成 protocol_id（一族一协议）。给了就必须是
    # 非空 str —— ⛔ 不允许空串/None 静默退化成「自动」而让 trial 计数分叉。
    if "family" in draft and draft["family"] is not None:
        fam = draft["family"]
        if not isinstance(fam, str) or not fam.strip():
            raise ProtocolInvalid(
                "family 须为非空 str（省略 ⇒ 默认 = protocol_id；"
                f"得到 {fam!r}）")

    _validate_signature(draft["mechanism_signature"])
    _validate_folds(draft["folds"])
    _validate_cost_model(draft["cost_model"])
    _validate_impl(draft["implemented_by"])

    if "thresholds" in draft and draft["thresholds"] is not None:
        if not isinstance(draft["thresholds"], dict):
            raise ProtocolInvalid("thresholds 须为 dict")


def evaluate_signature(signature: dict, value: float) -> bool:
    """确定性求值 ``metric op threshold``（R2b 的机制体检用同一张 op 表）。"""
    _validate_signature(signature)
    return bool(OPS[signature["op"]](float(value), float(signature["threshold"])))


# ── 封存锁日期 ──────────────────────────────────────────────────────────────
def compute_holdout_lock_date(db_path: str | Path | None = None, *,
                              today: date | datetime | str | None = None) -> date:
    """按**当前**库算封存锁日期：升序 ``DISTINCT date``（close>0）的 ``int(len*0.8)`` 位。

    ⚠ 这是一次性计算：``register`` 把结果冻结进协议；``load`` **永不重算**。
    ``today`` 只用于一条 sanity（锁日期不得晚于今天），**不参与**锁日期的选择。
    """
    path = Path(db_path) if db_path is not None else default_db_path()
    if not path.exists():
        raise HoldoutUnavailable(
            f"读不到市场库 {path} ⇒ 拒绝登记（⛔ 不许用今天顶替封存锁日期）")
    try:
        con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=10)
        try:
            con.execute("PRAGMA busy_timeout=5000")
            rows = con.execute(
                "SELECT DISTINCT date FROM stock_daily_qfq "
                "WHERE close>0 ORDER BY date").fetchall()
        finally:
            con.close()
    except sqlite3.Error as e:
        raise HoldoutUnavailable(f"读市场库 {path} 失败 ⇒ 拒绝登记：{e}") from e

    dates = [r[0] for r in rows if r[0] not in (None, "")]
    if not dates:
        raise HoldoutUnavailable(
            f"市场库 {path} 的 stock_daily_qfq 没有 close>0 的交易日 ⇒ 拒绝登记")
    idx = min(int(len(dates) * 0.8), len(dates) - 1)
    lock = coerce_date(dates[idx], "holdout_lock_date")
    t = coerce_date(today, "today") if today is not None else date.today()
    if lock > t:
        raise HoldoutUnavailable(
            f"算出的封存锁日期 {lock} 晚于今天 {t}；库里含未来日期或时钟异常 ⇒ 拒绝登记")
    return lock


# ── 落盘 / 读回 ─────────────────────────────────────────────────────────────
def _atomic_write_text(path: Path, text: str) -> None:
    """同目录临时文件 + ``os.replace``：被打断时目标文件要么旧版要么新版。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{uuid.uuid4().hex[:8]}")
    try:
        tmp.write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _protocol_path(protocol_id: str, root: Path | None = None) -> Path:
    if not isinstance(protocol_id, str) or not re.match(r"^[0-9a-f]{12}$", protocol_id):
        raise ProtocolNotFound(f"协议 id {protocol_id!r} 形状非法（须 12 位十六进制）")
    return protocols_dir(root) / f"{protocol_id}{PROTOCOL_FILE_SUFFIX}"


def _resolution_dir_candidates(path: Path) -> Iterable[Path]:
    """协议文件所在目录 → 可能的 research 根（用于找 preregistry）。"""
    yield path.parent.parent      # <root>/protocols/<id>.json
    yield path.parent             # 兼容把协议直接放在 root 下


def _verify_against_registry(protocol_id: str, doc: dict, path: Path) -> None:
    """若同根目录有 preregistry：重算链 + 逐字段对照登记条目。

    ⛔ 只查「存在」不够：链断（被回插/改写）也要拒绝。
    """
    for cand in _resolution_dir_candidates(path):
        preg = cand / PREREG_NAME
        if not preg.exists():
            continue
        reg = Preregistry(path=preg, chainhash_path=cand / PREREG_CHAIN_NAME)
        report = reg.verify()
        if not report.get("ok"):
            raise ProtocolTampered(
                f"preregistry 链校验失败（{preg}）：{report.get('errors')}")
        body = {k: v for k, v in doc.items() if k != "canonical_hash"}
        for entry in reg.entries():
            research = entry.get("research")
            if isinstance(research, dict) and research.get("protocol_id") == protocol_id:
                expected = dict(research)
                expected["registered_at"] = entry.get("registered_at")
                if body != expected:
                    raise ProtocolTampered(
                        f"协议文件与 preregistry 条目不一致（{protocol_id}）")
                return
        raise ProtocolTampered(
            f"preregistry 里没有 protocol_id={protocol_id!r} 的登记条目")
    # 没有 preregistry 文件 ⇒ 只有协议文件自带哈希作为权威（单机场景，见模块 docstring）
    return


def load(protocol_id: str, *, dir: str | Path | None = None) -> dict:
    """读回协议并校验哈希；任何不一致 ⇒ :class:`ProtocolTampered`。

    Parameters
    ----------
    protocol_id : str
        12 位十六进制 id（``register`` 生成）。
    dir : path, optional
        **research 根目录**（默认 :func:`research_dir`）；本函数内部拼
        ``<dir>/protocols/<id>.json``。⚠ 传 ``protocols/`` 目录**本身**会去找
        ``<dir>/protocols/protocols/<id>.json`` ⇒ :class:`ProtocolNotFound`。
    """
    path = _protocol_path(protocol_id, Path(dir) if dir is not None else None)
    if not path.exists():
        raise ProtocolNotFound(f"协议不存在：{path}")
    raw = path.read_text(encoding="utf-8")
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ProtocolTampered(f"协议文件不是合法 JSON（{path}）：{e}") from e
    if not isinstance(doc, dict):
        raise ProtocolTampered(f"协议文件顶层不是 object（{path}）")
    stored = doc.get("canonical_hash")
    if not isinstance(stored, str) or not stored:
        raise ProtocolTampered(f"协议文件缺 canonical_hash（{path}）")
    actual = canonical_hash(doc)
    if not hmac.compare_digest(actual, stored):
        raise ProtocolTampered(
            f"协议哈希不符（{path}）：重算 {actual} != 存储 {stored}")
    if doc.get("protocol_id") != protocol_id:
        raise ProtocolTampered(
            f"协议文件 protocol_id={doc.get('protocol_id')!r} 与请求 {protocol_id!r} 不符")
    _verify_against_registry(protocol_id, doc, path)
    return {k: v for k, v in doc.items() if k != "canonical_hash"}


def register(draft: dict, *, prereg_path: str | Path | None = None,
             out_dir: str | Path | None = None,
             db_path: str | Path | None = None,
             today: date | datetime | str | None = None) -> dict:
    """校验 draft → 冻结阈值/锁日期 → 追加 preregistry → 写协议文件 → 返回正文。

    Parameters
    ----------
    draft : dict
        见模块 docstring；``thresholds`` 可省略（默认表补齐）、
        ``holdout_lock_date`` 可省略（登记时计算；若提供必须与算出的值一致）、
        ``family`` 可省略（默认冻结成 ``protocol_id``；显式给则同一族共享 trial 预算）。
    prereg_path : path, optional
        默认 ``<out_dir>/preregistry.jsonl``（⛔ 不是 ``docs/v3-preregistry.jsonl``）。
    out_dir : path, optional
        默认 :func:`research_dir`（``FINAGENT_RESEARCH_DIR`` 或 ``logs/research``）。
    db_path : path, optional
        计算封存锁日期用的市场库；默认 :func:`default_db_path`
        （``FINAGENT_MARKET_DB`` 或生产库路径，**调用时**解析）。
    today : date, optional
        仅用于「锁日期不得晚于今天」的 sanity；**不参与**锁日期选择。

    Raises
    ------
    ProtocolInvalid
        draft 缺字段 / 形状非法 / 阈值覆盖非法。
    HoldoutUnavailable
        市场库读不到或没有交易日 ⇒ 拒绝登记。
    """
    validate_draft(draft)
    label_horizon = draft["label_horizon"]
    thresholds = resolve_thresholds(draft.get("thresholds"), label_horizon)
    planned_folds = draft["folds"]["min_test_folds"]
    gate_folds = thresholds["min_test_folds"]
    if planned_folds != gate_folds:
        raise ProtocolInvalid(
            f"folds.min_test_folds={planned_folds} 与 thresholds.min_test_folds="
            f"{gate_folds} 不一致 ⇒ 计划与判据必须钉在同一数字上"
            "（改计划同时覆盖阈值，或反过来）")
    lock = compute_holdout_lock_date(db_path, today=today)
    if "holdout_lock_date" in draft and draft["holdout_lock_date"] is not None:
        given = coerce_date(draft["holdout_lock_date"], "holdout_lock_date")
        if given != lock:
            raise ProtocolInvalid(
                f"draft.holdout_lock_date={given} 与登记时按库算出的 {lock} 不符；"
                "⛔ 封存锁日期只能由登记时计算并冻结")

    protocol_id = uuid.uuid4().hex[:12]
    impl = deepcopy(draft["implemented_by"])
    family = draft.get("family")
    family = family.strip() if isinstance(family, str) and family.strip() else protocol_id
    body: dict[str, Any] = {
        "protocol_id": protocol_id,
        # 机制族名**冻结进协议**（哈希覆盖）。默认 = protocol_id：一协议一族。
        # 显式给 family 才把多个协议/规格放进同一个 trial 族。
        "family": family,
        "hypothesis": draft["hypothesis"],
        "mechanism": draft["mechanism"],
        "mechanism_signature": deepcopy(draft["mechanism_signature"]),
        "universe": draft["universe"],
        "benchmark": draft["benchmark"],
        "label_horizon": label_horizon,
        "folds": deepcopy(draft["folds"]),
        "thresholds": thresholds,
        "iteration_budget": draft["iteration_budget"],
        "stop_when": draft["stop_when"],
        "cost_model": deepcopy(draft["cost_model"]),
        "implemented_by": impl,
        "holdout_lock_date": lock.isoformat(),
    }

    root = Path(out_dir) if out_dir is not None else research_dir()
    preg = Path(prereg_path) if prereg_path is not None else root / PREREG_NAME
    chain = preg.with_name(preg.stem + ".chainhash")
    registry = Preregistry(path=preg, chainhash_path=chain)

    entry: dict[str, Any] = {
        "dimension": "strategy:" + body["universe"],
        "construct": body["hypothesis"],
        "factor": impl["hash"],
        "windows": [label_horizon],
        "direction": "high",
        "construct_semantics": body["mechanism"],
        "construct_impl_check": {
            "kind": impl["kind"],
            "hash": impl["hash"],
            "checked_by": "protocol.register",
        },
        "construct_data_check": {
            "universe": body["universe"],
            "benchmark": body["benchmark"],
            "lock": body["holdout_lock_date"],
            "notes": "industry snapshot is not PIT; factor_backtester marks limited_pit",
        },
        "tier": "high",
        "research": deepcopy(body),
    }
    record = registry.append(entry)

    doc = deepcopy(body)
    doc["registered_at"] = record["registered_at"]
    payload = dict(doc)
    payload["canonical_hash"] = canonical_hash(doc)
    _atomic_write_text(
        protocols_dir(root) / f"{protocol_id}{PROTOCOL_FILE_SUFFIX}",
        _canonical_json(payload) + "\n")
    return doc
