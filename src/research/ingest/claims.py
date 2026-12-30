# -*- coding: utf-8 -*-
"""研究翼 R5 — **带页码 + 字符 span + 单位的 claim 台账**（研报是不可信输入）。

## 三条硬约束

1. **每条 claim 都能逐字回到原文**：``doc`` + ``page`` + ``(span_start, span_end)`` +
   ``span_hash``。:func:`add_claim` 先用 :func:`verify_span` 把
   ``page_text[span_start:span_end]`` 规范化后与 ``value`` 比对；对不上 ⇒
   :class:`ClaimRejected`，**一行都不落**。
   ⚠ **溯源有两种强度**：传 ``pages=extract_pages(doc)`` 时，``page`` 与 ``page_text``
   会**逐页绑定校验**（页码在范围内、``page_text`` 与该页真实文本完全相等），不匹配 ⇒
   ``page_mismatch``；不传 ``pages`` 时必须显式 ``source="text"``，此时「能回到原文」
   只是**调用方契约**（本模块无法核对 ``page_text`` 是否真来自那份 PDF）。
2. **单位不换算、矛盾不取平均**：同 ``(entity, metric, period)`` 的两条 claim
   若 unit 不同 ⇒ 两条标 ``unit_conflict`` 并写 link；unit 相同但数值相对差
   >1e-6 ⇒ 两条标 ``contradicted`` + link。**两条原值都保留**，⛔ 不做任何
   互相覆盖、换算或平均。
3. **claim 只能产出 draft**：:func:`draft_hypothesis` 只读 claim 行、只返回
   ``{"hypothesis", "mechanism", "evidence"}``，⛔ 不写 protocol / experiment /
   台账，⛔ 不触发回测。登记协议是**另一个显式调用**。

## 不可信输入隔离

``doc`` 只作为**路径字符串**记录：不 import、不执行、不解析。路径必须真实存在
（``is_file``）且 ``Path.resolve().is_relative_to(inbox_root())`` —— 与
:mod:`src.research.ingest.pdf` 共用同一个 inbox 根。doc 存的是 **resolve 后的
绝对路径**（claim id 也就按真实文件算；换机器后 id 会不同，这是有意的）。

## status 的单调性

``active`` → ``contradicted`` → ``unit_conflict``（强关系覆盖弱关系），
``scored`` 是终态（guidance 已结算），冲突复核**不会**把它改回去。

## 与 R1 的关系

表写进**同一个** ``logs/research/research.db``；:func:`init_schema` 只读复用
:func:`src.research.ledger.init_schema`（⛔ 不改 ledger）。R1 的 ``connect`` 目前
不存在于 ``ledger.py``，所以本模块自带 :func:`connect`（缺省
``research_dir()/research.db``，**调用时**解析）。
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 仅类型注解用；运行时 ⛔ 不把 pypdf 拖进台账
    from src.research.ingest.pdf import Page

from src.research.ingest import inbox_root, paren_sign_is_negative
from src.research.ledger import init_schema as _ledger_init_schema
from src.research.protocol import coerce_date, research_dir

__all__ = [
    "ClaimRejected",
    "KINDS",
    "STATUSES",
    "add_claim",
    "connect",
    "db_path",
    "detect_conflicts",
    "draft_hypothesis",
    "get_claim",
    "init_schema",
    "score_guidance",
    "verify_span",
]

KINDS = ("fact", "guidance", "risk", "unknown")
STATUSES = ("active", "contradicted", "unit_conflict", "scored")
RELATIONS = ("contradiction", "unit_conflict")

SCHEMA = """
CREATE TABLE IF NOT EXISTS research_claims (
  claim_id TEXT PRIMARY KEY,
  doc TEXT NOT NULL,
  page INTEGER NOT NULL,
  span_hash TEXT NOT NULL,
  span_start INTEGER NOT NULL,
  span_end INTEGER NOT NULL,
  entity TEXT NOT NULL,
  metric TEXT NOT NULL,
  period TEXT NOT NULL,
  value REAL NOT NULL,
  unit TEXT,
  kind TEXT NOT NULL CHECK(kind IN ('fact','guidance','risk','unknown')),
  confidence REAL,
  due_date TEXT,
  status TEXT NOT NULL CHECK(status IN ('active','contradicted','unit_conflict','scored')),
  created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_research_claims_key
  ON research_claims(entity, metric, period);
CREATE TABLE IF NOT EXISTS research_claim_links (
  claim_id TEXT NOT NULL,
  other_id TEXT NOT NULL,
  relation TEXT NOT NULL CHECK(relation IN ('contradiction','unit_conflict')),
  PRIMARY KEY (claim_id, other_id, relation));
"""

_COLUMNS = (
    "claim_id", "doc", "page", "span_hash", "span_start", "span_end",
    "entity", "metric", "period", "value", "unit", "kind",
    "confidence", "due_date", "status", "created_at",
)

#: 数值矛盾的相对差阈值（与 guidance 命中判定同一把尺）。
REL_EPS = 1e-6


class ClaimRejected(ValueError):
    """一条 claim 被拒收；``reason`` 是稳定的机器可读原因。"""

    def __init__(self, reason: str, detail: str = "") -> None:
        self.reason = reason
        super().__init__(reason if not detail else f"{reason}: {detail}")


# ── schema / 连接 ───────────────────────────────────────────────────────────
def init_schema(conn: sqlite3.Connection) -> None:
    """建 claims/links 表，并确保 R1 的 experiments 表也在同一个库里。"""
    _ledger_init_schema(conn)  # 只读复用；⛔ 不改 ledger
    conn.executescript(SCHEMA)
    conn.commit()


def db_path() -> Path:
    """默认研究库路径（**调用时**解析 ``FINAGENT_RESEARCH_DIR``）。"""
    return research_dir() / "research.db"


def connect(db_path_: str | Path | None = None) -> sqlite3.Connection:
    """打开（并按需初始化）研究库；只为运维/CLI 提供，测试自己传 conn。"""
    path = Path(db_path_) if db_path_ is not None else db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    init_schema(conn)
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ── span 规范化与逐字校验 ───────────────────────────────────────────────────
_FULLWIDTH = {0xFF10 + i: ord("0") + i for i in range(10)}
_FULLWIDTH.update({
    0xFF0C: ord(","),      # ，
    0xFF0E: ord("."),      # ．
    0xFF0D: ord("-"),      # －
    0xFF08: ord("("),      # （
    0xFF09: ord(")"),      # ）
    0xFF05: ord("%"),      # ％
    0x2212: ord("-"),      # Unicode minus
})
_FULLWIDTH_TABLE = str.maketrans(_FULLWIDTH)
_WHITESPACE_RE = re.compile(r"[\s\u00a0\u3000]+")
_TOKEN_RE = re.compile(r"-?\d+(?:\.\d+)?")
#: 括号数字（含可选负号与千分位）；**是否按负号解析由上下文决定**。
#: ⚠ 必须允许括号内逗号，否则 ``(1,234)`` 根本匹配不到，负号判据被绕过。
_PAREN_NEG_RE = re.compile(
    r"\((-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\)")


def _normalize_chars(text: str) -> str:
    """全角→半角 + 去空白；**保留千分位逗号**（括号负号判据要用）。"""
    s = text.translate(_FULLWIDTH_TABLE)
    return _WHITESPACE_RE.sub("", s)


def _normalize_text(text: str) -> str:
    """去全角差异 / 空白 / 千分位逗号（保留小数点和负号）。"""
    return _normalize_chars(text).replace(",", "")


def _num_text(value: float) -> str:
    """``value`` 的规范化十进制串（整数不带 ``.0``，不用科学计数法）。"""
    try:
        d = Decimal(repr(float(value)))
    except (InvalidOperation, ValueError):  # pragma: no cover - 已在调用方挡非有限值
        return repr(float(value))
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _bounded_contains(haystack: str, needle: str) -> bool:
    """``needle`` 必须在 ``haystack`` 里以**完整数字 token** 出现。

    纯粹的 ``needle in haystack`` 会让 ``"11"`` 接受 value=1（子串），这类
    假阳性对「逐字回原文」是致命的；所以命中点的左右不能再是数字/小数点。
    """
    if not needle:
        return False
    start = 0
    while True:
        i = haystack.find(needle, start)
        if i < 0:
            return False
        j = i + len(needle)
        before = haystack[i - 1] if i > 0 else ""
        after = haystack[j] if j < len(haystack) else ""
        if not (before.isdigit() or before in ".-") and not (
                after.isdigit() or after == "."):
            return True
        start = i + 1


def verify_span(page_text: str, span_start: int, span_end: int, value) -> bool:
    """``page_text[span_start:span_end]`` 是否**逐字**支撑 ``value``。

    规范化（全角→半角、去空白、去千分位逗号）后满足任一条件即真：

    1. span 里有一个数字 token 解析后**恰等于** ``value``（``1.20`` 支撑 ``1.2``）；
    2. ``value`` 的规范化十进制串以完整 token 形式出现在 span 里。

    **括号负号与** :func:`src.research.ingest.pdf.find_numbers` **共用同一条上下文
    判据**（:func:`src.research.ingest.paren_sign_is_negative`）：``(1,234)`` 或
    ``(100) 万元`` ⇒ 负数；``(2024)年营收`` / ``分部 (1)`` ⇒ 正数。这样
    ``find_numbers`` 返回的 ``+2024 / sign_ambiguous=True`` 能原样通过校验。

    越界 / 非整数 span / 非有限数值 ⇒ ``False``（调用方映射成 ``span_mismatch``）。
    """
    if not isinstance(page_text, str):
        return False
    if not _is_int(span_start) or not _is_int(span_end):
        return False
    if span_start < 0 or span_end <= span_start or span_end > len(page_text):
        return False
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    v = float(value)
    if not math.isfinite(v):
        return False

    # 括号负号要有上下文：保留逗号先做判定，再统一去逗号。
    normalized = _normalize_chars(page_text[span_start:span_end])
    tail = _normalize_chars(page_text[span_end:span_end + 32])

    def _apply_sign(m):
        inner = m.group(1)
        if inner.startswith("-"):
            return inner                    # 显式负号，无需猜
        after = normalized[m.end():] or tail
        return ("-" + inner) if paren_sign_is_negative(inner, after) else inner

    span = _PAREN_NEG_RE.sub(_apply_sign, normalized).replace(",", "")
    for tok in _TOKEN_RE.findall(span):
        try:
            if float(tok) == v:
                return True
        except ValueError:  # pragma: no cover - 正则已限制字符集
            continue
    return _bounded_contains(span, _num_text(v))


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


# ── 输入校验与 id ───────────────────────────────────────────────────────────
def _require_text(name: str, v) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ClaimRejected(f"{name}_invalid", repr(v))
    return v.strip()


def _resolve_doc(doc) -> str:
    """doc 必须是 inbox 内真实存在的文件；返回 resolve 后的绝对路径。"""
    if not isinstance(doc, (str, Path)) or not str(doc).strip():
        raise ClaimRejected("doc_invalid", repr(doc))
    p = Path(doc)
    if not p.exists():
        raise ClaimRejected("doc_missing", str(p))
    rp = p.resolve()
    if not rp.is_file():
        raise ClaimRejected("doc_not_a_file", str(rp))
    if not rp.is_relative_to(inbox_root()):
        raise ClaimRejected("doc_outside_inbox", f"{rp} not under {inbox_root()}")
    return str(rp)


def _verify_page_binding(pages, page: int, page_text: str) -> None:
    """``pages`` 必须是 ``extract_pages(doc)`` 的结果，且第 ``page`` 页逐字对上。

    ⚠ 这里比「span 落在该页文本内」更严：要求 ``page_text`` 与真实页文本
    **完全相等**。调用方若做了任何裁剪/归一，都会被拒（fail closed）。
    """
    if not isinstance(pages, (list, tuple)) or not pages:
        raise ClaimRejected("pages_invalid", repr(type(pages).__name__))
    if page > len(pages):
        raise ClaimRejected(
            "page_mismatch",
            f"page={page} 超出 pages 长度 {len(pages)}（原始 PDF 只有 {len(pages)} 页）")
    real = pages[page - 1]
    real_page = getattr(real, "page", None)
    if not _is_int(real_page):
        # ⛔ 不再静默跳过位置校验：page 属性缺失/非 int 一律 page_mismatch。
        raise ClaimRejected(
            "page_mismatch", f"pages[{page - 1}].page 须为 int，得到 {real_page!r}")
    if real_page != page:
        raise ClaimRejected(
            "page_mismatch", f"pages[{page - 1}].page={real_page} != 声称的 page={page}")
    real_text = getattr(real, "text", None)
    if not isinstance(real_text, str):
        raise ClaimRejected("page_mismatch", f"pages[{page - 1}] 缺 str text")
    if page_text != real_text:
        raise ClaimRejected(
            "page_mismatch",
            f"page_text 与 pages[{page - 1}].text 不一致"
            f"（声称 {len(page_text)} 字符 / 真实 {len(real_text)} 字符）")


def _derive_claim_id(doc: str, page: int, span_start: int, span_end: int,
                     entity: str, metric: str, period: str, value: float,
                     unit: str | None, kind: str) -> str:
    payload = {
        "doc": doc, "page": page, "span_start": span_start, "span_end": span_end,
        "entity": entity, "metric": metric, "period": period,
        "value": float(value), "unit": unit, "kind": kind,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _span_hash(page_text: str, span_start: int, span_end: int) -> str:
    return hashlib.sha256(
        page_text[span_start:span_end].encode("utf-8")).hexdigest()


def get_claim(conn: sqlite3.Connection, claim_id: str) -> dict:
    """Read one claim row (public wrapper for the hypothesis bridge)."""
    return _row(conn, claim_id)


def _row(conn: sqlite3.Connection, claim_id: str) -> dict:
    got = conn.execute(
        f"SELECT {','.join(_COLUMNS)} FROM research_claims WHERE claim_id=?",
        (claim_id,)).fetchone()
    if got is None:
        raise ClaimRejected("unknown_claim", claim_id)
    return dict(zip(_COLUMNS, got))


# ── 写入 ────────────────────────────────────────────────────────────────────
def add_claim(conn: sqlite3.Connection, *, doc, page_text: str, page: int,
              span_start: int, span_end: int, entity: str, metric: str,
              period: str, value, unit: str | None, kind: str,
              confidence: float | None = None, due_date=None,
              pages: list[Page] | None = None, source: str | None = None) -> str:
    """校验并写入一条 claim；返回 ``claim_id``。

    ## 溯源模式（必选其一）

    - ``pages=extract_pages(doc)``：**绑定校验**。``page`` 必须在
      ``1..len(pages)`` 内，且 ``page_text`` 必须与 ``pages[page-1].text``
      **逐字符相等**（因此 span 也必然落在该页真实文本内）。不匹配 ⇒
      ``ClaimRejected("page_mismatch")``。
    - 不传 ``pages``：必须显式 ``source="text"``，表示调用方自行保证
      ``page_text`` 来自 ``doc``。⚠ 此时「能回到原文」只是**调用方契约**，
      本模块无法核对；省略 ``source`` ⇒ ``ClaimRejected("source_required")``。

    ⚠ ``add_claim`` 会自动对同 ``(entity, metric, period)`` 的已有 claim 做一次
    单位/数值复核（见 :func:`detect_conflicts`），所以冲突状态与 link 在第二次
    ``add_claim`` 返回时就已经落库。

    Raises
    ------
    ClaimRejected
        ``span_mismatch``（含非 int 的 span）/ ``page_mismatch`` /
        ``source_required`` / doc 不在 inbox / 字段非法 / 数值非有限。
    ValueError
        ``kind`` 不在 :data:`KINDS`。
    """
    init_schema(conn)

    if not isinstance(page_text, str):
        raise ClaimRejected("page_text_invalid", type(page_text).__name__)
    if not _is_int(page) or page < 1:
        raise ClaimRejected("page_invalid", repr(page))
    entity = _require_text("entity", entity)
    metric = _require_text("metric", metric)
    period = _require_text("period", period)
    if kind not in KINDS:
        raise ValueError(f"kind={kind!r} 非法；允许 {KINDS}")
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(float(value)):
        raise ClaimRejected("value_invalid", repr(value))
    if unit is not None:
        if not isinstance(unit, str):
            raise ClaimRejected("unit_invalid", repr(unit))
        unit = unit.strip() or None
    if confidence is not None:
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) \
                or not math.isfinite(float(confidence)) \
                or not (0.0 <= float(confidence) <= 1.0):
            raise ClaimRejected("confidence_invalid", repr(confidence))
        confidence = float(confidence)
    due_iso = None
    if due_date is not None:
        due_iso = coerce_date(due_date, "due_date").isoformat()

    doc_path = _resolve_doc(doc)

    # 溯源闸：pages 给了就逐页绑定；没给必须显式声明 source="text"。
    if pages is not None:
        if source not in (None, "pdf"):
            raise ClaimRejected("source_invalid", repr(source))
        _verify_page_binding(pages, page, page_text)
    elif source != "text":
        raise ClaimRejected(
            "source_required",
            "未提供 pages ⇒ 必须显式 source='text'（此时 page_text 只是调用方契约）")

    # 先挡非 int span：否则下面拼拒绝信息时切片会抛 TypeError 而不是 ClaimRejected。
    if not _is_int(span_start) or not _is_int(span_end):
        raise ClaimRejected(
            "span_mismatch",
            f"span_start/span_end 须为 int，得到 {span_start!r}/{span_end!r}")

    if not verify_span(page_text, span_start, span_end, value):
        raise ClaimRejected(
            "span_mismatch",
            f"page_text[{span_start}:{span_end}]={page_text[span_start:span_end]!r} "
            f"不支撑 value={value!r}")

    span_hash = _span_hash(page_text, span_start, span_end)
    claim_id = _derive_claim_id(
        doc_path, page, span_start, span_end, entity, metric, period,
        float(value), unit, kind)

    cur = conn.execute(
        f"INSERT OR IGNORE INTO research_claims ({','.join(_COLUMNS)}) "
        f"VALUES ({','.join('?' for _ in _COLUMNS)})",
        (claim_id, doc_path, page, span_hash, span_start, span_end,
         entity, metric, period, float(value), unit, kind,
         confidence, due_iso, "active", _now()))
    if cur.rowcount != 1:
        # 同内容重复写入：幂等返回原 id，且**不改**已有状态/标注。
        _row(conn, claim_id)
    conn.commit()

    detect_conflicts(conn, claim_id)
    return claim_id


# ── 冲突复核 ────────────────────────────────────────────────────────────────
def _relative_diff(a: float, b: float) -> float:
    denom = max(abs(a), abs(b))
    return 0.0 if denom == 0 else abs(a - b) / denom


def _relation(a_unit: str | None, a_value: float,
              b_unit: str | None, b_value: float) -> str | None:
    """两条同 key claim 的关系；``None`` = 一致（同一单位、数值相对差 <=1e-6）。"""
    if a_unit != b_unit:
        return "unit_conflict"
    return "contradiction" if _relative_diff(a_value, b_value) > REL_EPS else None


def _apply_status(conn: sqlite3.Connection, claim_id: str, relation: str) -> None:
    """按单调顺序落状态；``scored`` 是终态，不降级。"""
    if relation == "unit_conflict":
        conn.execute(
            "UPDATE research_claims SET status='unit_conflict' "
            "WHERE claim_id=? AND status<>'scored'", (claim_id,))
    else:
        conn.execute(
            "UPDATE research_claims SET status='contradicted' "
            "WHERE claim_id=? AND status='active'", (claim_id,))


def detect_conflicts(conn: sqlite3.Connection, claim_id: str) -> list[dict]:
    """复核 ``claim_id`` 与同 ``(entity, metric, period)`` claim 的关系。

    - unit 不同 ⇒ 两条 ``unit_conflict``；
    - unit 相同、相对差 >1e-6 ⇒ 两条 ``contradicted``；
    - 两个方向都写 link（``claim_id ↔ other_id``），并**保留两条原值**。

    幂等：重复调用不会新增重复 link，也不改已结算（``scored``）的状态。
    返回本次检出的冲突列表（每项含 peer 的值与位置，便于人工回原文核对）。
    """
    init_schema(conn)
    me = _row(conn, claim_id)
    peers = conn.execute(
        "SELECT claim_id, doc, page, value, unit, status FROM research_claims "
        "WHERE entity=? AND metric=? AND period=? AND claim_id<>? "
        "ORDER BY doc, page, span_start, claim_id",
        (me["entity"], me["metric"], me["period"], claim_id)).fetchall()

    found: list[dict] = []
    strongest: str | None = None
    for other_id, other_doc, other_page, other_value, other_unit, _ in peers:
        rel = _relation(me["unit"], float(me["value"]),
                        other_unit, float(other_value))
        if rel is None:
            continue
        conn.executemany(
            "INSERT OR IGNORE INTO research_claim_links"
            " (claim_id, other_id, relation) VALUES (?,?,?)",
            [(claim_id, other_id, rel), (other_id, claim_id, rel)])
        _apply_status(conn, other_id, rel)
        if rel == "unit_conflict" or strongest is None:
            strongest = rel
        found.append({
            "claim_id": claim_id,
            "other_id": other_id,
            "relation": rel,
            "value": float(other_value),
            "unit": other_unit,
            "doc": other_doc,
            "page": other_page,
        })

    if strongest is not None:
        _apply_status(conn, claim_id, strongest)
    conn.commit()
    return found


# ── guidance 结算 ───────────────────────────────────────────────────────────
def score_guidance(conn: sqlite3.Connection, *, as_of,
                   actuals: dict[tuple[str, str, str], float],
                   rel_tol: float = REL_EPS) -> dict:
    """结算到期的 ``kind='guidance'`` claim。

    **命中口径是相对容差**（默认 ``rel_tol=1e-6``，即
    ``|pred-actual| / max(|pred|,|actual|) <= rel_tol``）。⚠ 不要用精确相等
    （``rel_tol=0``）去判研报预测：研报数字会被四舍五入/按单位取整，精确相等
    会把「真实预测」系统性地读成 miss。需要多严就叫调用方显式传 ``rel_tol``。

    条件：``due_date <= as_of``。``actuals`` 以 ``(entity, metric, period)``
    为键；缺键 ⇒ ``pending``（**不计入** hit_rate，状态保持 ``active``，下次还能
    结算）。

    **已标记的 claim 不覆盖**：``status`` 已是 ``contradicted`` /
    ``unit_conflict`` 的 guidance claim **不会**被改成 ``scored``（link 原样保留），
    只计入返回值 ``was_flagged``；它们也不进 hit_rate —— 否则同一行会在每次
    重跑时被重复结算（schema 里没有第二个「已结算」标记）。``scored`` 同样是
    终态：重跑不重复计数。

    返回 ``{"scored", "hits", "hit_rate", "pending", "was_flagged"}``；
    ``scored==0`` 时 ``hit_rate=None``（⛔ 不写 0/0）。
    """
    init_schema(conn)
    cutoff = coerce_date(as_of, "as_of").isoformat()
    if not isinstance(actuals, dict):
        raise TypeError("actuals 须为 dict[(entity, metric, period), float]")
    if isinstance(rel_tol, bool) or not isinstance(rel_tol, (int, float)) \
            or not math.isfinite(float(rel_tol)) or float(rel_tol) < 0:
        raise ValueError(f"rel_tol 须为 >=0 的有限数值，得到 {rel_tol!r}")
    tol = float(rel_tol)

    rows = conn.execute(
        "SELECT claim_id, entity, metric, period, value, status FROM research_claims "
        "WHERE kind='guidance' AND due_date IS NOT NULL AND due_date<=? "
        "ORDER BY due_date, claim_id",
        (cutoff,)).fetchall()

    scored = hits = pending = was_flagged = 0
    for claim_id, entity, metric, period, value, status in rows:
        if status == "scored":
            continue
        if status in ("contradicted", "unit_conflict"):
            # ⛔ 不覆盖冲突状态、⛔ 不删 link；单独计数，不重复结算。
            was_flagged += 1
            continue
        key = (entity, metric, period)
        if key not in actuals:
            pending += 1
            continue
        actual = actuals[key]
        if isinstance(actual, bool) or not isinstance(actual, (int, float)) \
                or not math.isfinite(float(actual)):
            raise ClaimRejected("actual_invalid", repr(actual))
        hit = _relative_diff(float(value), float(actual)) <= tol
        conn.execute(
            "UPDATE research_claims SET status='scored' "
            "WHERE claim_id=? AND status='active'",
            (claim_id,))
        scored += 1
        hits += int(hit)
    conn.commit()
    return {
        "scored": scored,
        "hits": hits,
        "hit_rate": (hits / scored) if scored else None,
        "pending": pending,
        "was_flagged": was_flagged,
    }


# ── draft（只读，不登记）───────────────────────────────────────────────────
def draft_hypothesis(conn: sqlite3.Connection, claim_ids: list[str]) -> dict:
    """把 claims 拼成一个 **draft dict**，⛔ 不写协议/实验、⛔ 不触发回测。

    返回 ``{"hypothesis", "mechanism", "evidence"}``；``evidence`` 是 claim id
    列表（排序后）。机制说明逐条带上页码与字符区间，并明确标注这些数字
    **尚未验证、未换算、未平均**。
    """
    if not isinstance(claim_ids, list) or not claim_ids:
        raise ClaimRejected("claim_ids_invalid", repr(claim_ids))
    # 去重（保持首次出现序），避免同一条 claim 在 evidence 里重复计入。
    claim_ids = list(dict.fromkeys(claim_ids))
    rows = [_row(conn, cid) for cid in claim_ids]
    rows.sort(key=lambda r: (r["doc"], r["page"], r["span_start"], r["claim_id"]))
    evidence = [r["claim_id"] for r in rows]

    pairs = sorted({f"{r['entity']} {r['metric']}" for r in rows})
    hypothesis = (
        "研报披露的 " + "、".join(pairs)
        + " 值得作为待检验假设；在登记预注册协议之前，它只是待验证输入。")

    lines: list[str] = []
    for r in rows:
        unit = r["unit"] or "（原文未标单位）"
        status = r["status"]
        lines.append(
            f"{r['entity']} {r['metric']} {r['period']} = {r['value']:g} {unit}"
            f"（{Path(r['doc']).name} 第 {r['page']} 页，字符 "
            f"{r['span_start']}:{r['span_end']}，状态 {status}）")
    conflicted = [r for r in rows if r["status"] in ("contradicted", "unit_conflict")]
    mech = (
        "证据逐条来自研报原文，⛔ 未做单位换算、⛔ 未在两个数值间取平均："
        + "；".join(lines)
        + "。研报是不可信输入：任何一条都必须在原文对应页与字符区间上复核，"
        "冲突项（若 status 为 contradicted/unit_conflict）不得单条直通假设。"
    )
    if conflicted:
        mech += f" 本 draft 含 {len(conflicted)} 条冲突 claim，登记前须人工裁决。"
    return {"hypothesis": hypothesis, "mechanism": mech, "evidence": evidence}
