# -*- coding: utf-8 -*-
"""`src.research.ingest.claims` 的行为判据（R5-B）。

四条负控（都必须真红，不是打印警告）：

- 伪造字符 span（页码对、位置错）⇒ ``ClaimRejected("span_mismatch")`` 且**零行落库**；
- 同 key 一条「亿元」一条「万元」⇒ 两条 ``unit_conflict`` + link，**值不改写**；
- 同 key 同 unit、100 vs 120 ⇒ 两条 ``contradicted`` + link，**不取平均**；
- ``draft_hypothesis`` 只返回 dict：protocol / experiment 行数与 protocols 目录不变。

另加两条正向夹逼：数值一致 ⇒ 保持 ``active``；不同 period ⇒ 不算冲突。
"""
from __future__ import annotations

import sqlite3

import pytest

from src.research.ingest import claims
from src.research.ingest.claims import (
    ClaimRejected,
    add_claim,
    detect_conflicts,
    draft_hypothesis,
    score_guidance,
    verify_span,
)
from src.research.ingest.pdf import extract_pages, find_numbers
from tests.test_research_ingest_pdf import _pdf_bytes


@pytest.fixture
def conn(tmp_path):
    c = sqlite3.connect(tmp_path / "research.db")
    claims.init_schema(c)
    yield c
    c.close()


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    root = tmp_path / "inbox"
    root.mkdir()
    monkeypatch.setenv("FINAGENT_RESEARCH_INBOX", str(root))
    for name in ("a.pdf", "b.pdf", "c.pdf"):
        (root / name).write_bytes(b"%PDF-1.4\n")
    return root


def _add(conn, *, doc, text, raw, value, **over):
    start = text.index(raw)
    if "pages" in over and "source" not in over:
        over["source"] = None  # 绑定模式不传 source
    params = dict(
        doc=doc, page_text=text, page=1,
        span_start=start, span_end=start + len(raw),
        entity="贵州茅台", metric="营业收入", period="2024FY",
        value=value, unit=None, kind="fact",
        source="text",  # 默认走「调用方契约」模式；pages 模式在 over 里覆盖
    )
    params.update(over)
    return add_claim(conn, **params)


def _status(conn, claim_id):
    return conn.execute(
        "SELECT status FROM research_claims WHERE claim_id=?",
        (claim_id,)).fetchone()[0]


def _value(conn, claim_id):
    return conn.execute(
        "SELECT value FROM research_claims WHERE claim_id=?",
        (claim_id,)).fetchone()[0]


def _links(conn, a, b, relation=None):
    sql = ("SELECT COUNT(*) FROM research_claim_links "
           "WHERE claim_id=? AND other_id=?")
    args = [a, b]
    if relation is not None:
        sql += " AND relation=?"
        args.append(relation)
    return conn.execute(sql, args).fetchone()[0]


# ── span 逐字校验 ───────────────────────────────────────────────────────────
def test_forged_span_is_rejected_and_writes_nothing(conn, inbox):
    text = "营收 100 亿元"
    wrong_start = text.index("亿元")  # 页码对，字符位置错
    with pytest.raises(ClaimRejected, match="span_mismatch"):
        add_claim(
            conn, doc=inbox / "a.pdf", page_text=text, page=1,
            span_start=wrong_start, span_end=wrong_start + 2,
            entity="贵州茅台", metric="营业收入", period="2024FY",
            value=100, unit="亿元", kind="fact", source="text")
    assert conn.execute("SELECT COUNT(*) FROM research_claims").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM research_claim_links").fetchone()[0] == 0


def test_span_accepts_thousands_separator_and_fullwidth(conn, inbox):
    a = _add(conn, doc=inbox / "a.pdf", text="收入 1,234 万元", raw="1,234",
             value=1234, metric="收入")
    assert _value(conn, a) == 1234.0

    b = _add(conn, doc=inbox / "b.pdf", text="利润 １２３４ 元", raw="１２３４",
             value=1234, metric="利润", unit="元")
    assert _value(conn, b) == 1234.0


def test_verify_span_rejects_substring_and_out_of_range():
    # "11" 含子串 "1"，但它不是 value=1 的逐字支撑。
    assert verify_span("11", 0, 2, 1) is False
    # 1.20 与 1.2 是同一个数（token 解析后相等）。
    assert verify_span("1.20", 0, 4, 1.2) is True
    assert verify_span("100 亿元", 0, 3, 100) is True
    assert verify_span("100", 0, 10, 100) is False       # 越界
    assert verify_span("100", 2, 1, 100) is False        # 逆序
    assert verify_span("100", 0, 3, float("nan")) is False


# ── 单位冲突（负控 1）────────────────────────────────────────────────────────
def test_unit_conflict_marks_both_and_keeps_values(conn, inbox):
    a = _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    b = _add(conn, doc=inbox / "b.pdf", text="营收 100 万元", raw="100",
             value=100, unit="万元")

    assert _status(conn, a) == "unit_conflict"
    assert _status(conn, b) == "unit_conflict"
    assert _links(conn, a, b, "unit_conflict") == 1
    assert _links(conn, b, a, "unit_conflict") == 1
    # ⛔ 不自动换算、⛔ 不改写任何一边
    assert _value(conn, a) == 100.0
    assert _value(conn, b) == 100.0
    units = dict(conn.execute(
        "SELECT claim_id, unit FROM research_claims").fetchall())
    assert units == {a: "亿元", b: "万元"}


# ── 数值矛盾（负控 2）────────────────────────────────────────────────────────
def test_contradiction_marks_both_and_does_not_average(conn, inbox):
    a = _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    b = _add(conn, doc=inbox / "b.pdf", text="营收 120 亿元", raw="120",
             value=120, unit="亿元")

    assert _status(conn, a) == "contradicted"
    assert _status(conn, b) == "contradicted"
    assert _links(conn, a, b, "contradiction") == 1
    assert _links(conn, b, a, "contradiction") == 1
    assert _value(conn, a) == 100.0
    assert _value(conn, b) == 120.0
    values = {r[0] for r in conn.execute("SELECT value FROM research_claims")}
    assert values == {100.0, 120.0}       # 110.0 不得出现


def test_consistent_value_stays_active_and_same_key_is_required(conn, inbox):
    a = _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    b = _add(conn, doc=inbox / "b.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    assert (_status(conn, a), _status(conn, b)) == ("active", "active")
    assert conn.execute("SELECT COUNT(*) FROM research_claim_links").fetchone()[0] == 0

    # 不同 period ⇒ 不同 key，不构成冲突
    c = _add(conn, doc=inbox / "c.pdf", text="营收 999 亿元", raw="999",
             value=999, unit="亿元", period="2025FY")
    assert _status(conn, c) == "active"


def test_detect_conflicts_is_idempotent(conn, inbox):
    a = _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    b = _add(conn, doc=inbox / "b.pdf", text="营收 120 亿元", raw="120",
             value=120, unit="亿元")

    first = detect_conflicts(conn, a)
    second = detect_conflicts(conn, a)
    assert len(first) == len(second) == 1
    assert first[0]["other_id"] == b
    assert first[0]["relation"] == "contradiction"
    assert conn.execute("SELECT COUNT(*) FROM research_claim_links").fetchone()[0] == 2


# ── doc 路径闸 ──────────────────────────────────────────────────────────────
def test_doc_outside_inbox_rejected(tmp_path, conn, inbox):
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(b"%PDF-1.4\n")
    with pytest.raises(ClaimRejected, match="doc_outside_inbox"):
        _add(conn, doc=outside, text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    assert conn.execute("SELECT COUNT(*) FROM research_claims").fetchone()[0] == 0


def test_doc_missing_rejected(conn, inbox):
    with pytest.raises(ClaimRejected, match="doc_missing"):
        _add(conn, doc=inbox / "ghost.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")


def test_bad_kind_rejected(conn, inbox):
    with pytest.raises(ValueError, match="kind"):
        _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元", kind="rumour")


def test_duplicate_add_is_idempotent(conn, inbox):
    a = _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    b = _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    assert a == b
    assert conn.execute("SELECT COUNT(*) FROM research_claims").fetchone()[0] == 1


# ── guidance 结算 ───────────────────────────────────────────────────────────
def test_guidance_scored_hit_miss_pending(conn, inbox):
    hit = _add(conn, doc=inbox / "a.pdf", text="净利 100 亿元", raw="100",
               value=100, entity="A公司", metric="净利", period="2024Q1",
               unit="亿元", kind="guidance", due_date="2024-03-31")
    miss = _add(conn, doc=inbox / "b.pdf", text="净利 50 亿元", raw="50",
                value=50, entity="B公司", metric="净利", period="2024Q1",
                unit="亿元", kind="guidance", due_date="2024-03-31")
    pending = _add(conn, doc=inbox / "c.pdf", text="净利 70 亿元", raw="70",
                   value=70, entity="C公司", metric="净利", period="2024Q1",
                   unit="亿元", kind="guidance", due_date="2024-03-31")
    future = _add(conn, doc=inbox / "a.pdf", text="净利 90 亿元", raw="90",
                  value=90, entity="D公司", metric="净利", period="2024Q1",
                  unit="亿元", kind="guidance", due_date="2024-12-31")

    actuals = {
        ("A公司", "净利", "2024Q1"): 100.0,
        ("B公司", "净利", "2024Q1"): 40.0,   # 未命中
    }
    result = score_guidance(conn, as_of="2024-04-01", actuals=actuals)
    assert result == {"scored": 2, "hits": 1, "hit_rate": 0.5,
                      "pending": 1, "was_flagged": 0}

    assert _status(conn, hit) == "scored"
    assert _status(conn, miss) == "scored"
    assert _status(conn, pending) == "active"      # 缺 actuals ⇒ 不计入、不动状态
    assert _status(conn, future) == "active"       # 未到期

    # 再跑一次：已结算的不重复计数；pending 仍在等 actuals。
    again = score_guidance(conn, as_of="2024-04-01", actuals=actuals)
    assert again == {"scored": 0, "hits": 0, "hit_rate": None,
                     "pending": 1, "was_flagged": 0}


# ── draft：只返回 dict，不登记（负控 3）──────────────────────────────────────
def test_draft_hypothesis_returns_dict_and_writes_nothing(conn, inbox, tmp_path,
                                                          monkeypatch):
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(tmp_path / "research"))
    a = _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元")
    b = _add(conn, doc=inbox / "b.pdf", text="营收 120 亿元", raw="120",
             value=120, unit="亿元")

    def snapshot():
        return (
            conn.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM research_claims").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM research_claim_links").fetchone()[0],
            tuple(sorted(p.name for p in (tmp_path / "research" / "protocols").glob("*"))
                  if (tmp_path / "research" / "protocols").exists() else ()),
            conn.execute(
                "SELECT claim_id, status FROM research_claims ORDER BY claim_id"
            ).fetchall(),
        )

    before = snapshot()
    draft = draft_hypothesis(conn, [a, b])
    after = snapshot()

    assert set(draft) == {"hypothesis", "mechanism", "evidence"}
    assert isinstance(draft["hypothesis"], str) and draft["hypothesis"]
    assert len(draft["mechanism"]) >= 40
    assert draft["evidence"] == [a, b]
    assert before == after
    assert not (tmp_path / "research" / "protocols").exists()


def test_draft_unknown_claim_rejected(conn, inbox):
    with pytest.raises(ClaimRejected, match="unknown_claim"):
        draft_hypothesis(conn, ["0" * 16])


# ── 真实 PDF 绑定（fix round 1）────────────────────────────────────────────
def test_add_claim_binds_to_real_pdf_page(conn, inbox):
    pdf = inbox / "real.pdf"
    pdf.write_bytes(_pdf_bytes(["Revenue 1.2 billion"]))
    pages = extract_pages(pdf)
    n = find_numbers(pages[0].text)[0]

    cid = add_claim(
        conn, doc=pdf, page_text=pages[0].text, page=1,
        span_start=n["start"], span_end=n["end"],
        entity="ACME", metric="revenue", period="2024FY",
        value=n["value"], unit=pages[0].units, kind="fact",
        pages=pages)
    assert _status(conn, cid) == "active"
    assert pages[0].units == "billion"
    assert conn.execute("SELECT COUNT(*) FROM research_claims").fetchone()[0] == 1


def test_forged_page_rejected_when_pages_given(conn, inbox):
    pdf = inbox / "real.pdf"
    pdf.write_bytes(_pdf_bytes(["Revenue 1.2 billion"]))
    pages = extract_pages(pdf)  # 只有 1 页
    fake = "编造 100 亿元"
    start = fake.index("100")

    with pytest.raises(ClaimRejected, match="page_mismatch"):
        add_claim(
            conn, doc=pdf, page_text=fake, page=42,
            span_start=start, span_end=start + 3,
            entity="ACME", metric="营收", period="2024FY",
            value=100, unit="亿元", kind="fact", pages=pages)

    # 页码在范围内，但文本是编造的：仍必须拒（这正是审查发现的漏洞）。
    with pytest.raises(ClaimRejected, match="page_mismatch"):
        add_claim(
            conn, doc=pdf, page_text=fake, page=1,
            span_start=start, span_end=start + 3,
            entity="ACME", metric="营收", period="2024FY",
            value=100, unit="亿元", kind="fact", pages=pages)

    assert conn.execute("SELECT COUNT(*) FROM research_claims").fetchone()[0] == 0


def test_text_mode_requires_explicit_source(conn, inbox):
    text = "营收 100 亿元"
    start = text.index("100")
    common = dict(
        doc=inbox / "a.pdf", page_text=text, page=1,
        span_start=start, span_end=start + 3,
        entity="贵州茅台", metric="营业收入", period="2024FY",
        value=100, unit="亿元", kind="fact")

    with pytest.raises(ClaimRejected, match="source_required"):
        add_claim(conn, **common)
    with pytest.raises(ClaimRejected, match="source_required"):
        add_claim(conn, source="pdf", **common)   # 没有 pages 却自称 pdf

    cid = add_claim(conn, source="text", **common)
    assert _status(conn, cid) == "active"


def test_non_int_span_is_claim_rejected_not_type_error(conn, inbox):
    text = "营收 100 亿元"
    with pytest.raises(ClaimRejected, match="span_mismatch"):
        add_claim(
            conn, doc=inbox / "a.pdf", page_text=text, page=1,
            span_start="3", span_end=6,   # ⛔ 不是 int
            entity="贵州茅台", metric="营业收入", period="2024FY",
            value=100, unit="亿元", kind="fact", source="text")
    assert conn.execute("SELECT COUNT(*) FROM research_claims").fetchone()[0] == 0


def test_parenthesized_negative_claim(conn, inbox):
    cid = _add(conn, doc=inbox / "a.pdf", text="净利润 (1,234) 万元",
               raw="(1,234)", value=-1234, metric="净利润", unit="万元")
    assert _value(conn, cid) == -1234.0


def test_paren_year_stays_positive_and_wrong_sign_is_rejected(conn, inbox):
    # 与 pdf.find_numbers 同一条上下文判据：页眉括号年份是正数。
    cid = _add(conn, doc=inbox / "a.pdf", text="(2024)年营收", raw="(2024)",
               value=2024, metric="营收年份")
    assert _value(conn, cid) == 2024.0

    with pytest.raises(ClaimRejected, match="span_mismatch"):
        _add(conn, doc=inbox / "b.pdf", text="(2024)年营收", raw="(2024)",
             value=-2024, metric="营收年份")


def test_unit_after_span_disambiguates_paren_negative(conn, inbox):
    # 单位在 span 之外，verify_span 仍要看到它（否则 (100) 万元 会被读成正 100）。
    cid = _add(conn, doc=inbox / "a.pdf", text="(100) 万元", raw="(100)",
               value=-100, metric="收入", unit="万元")
    assert _value(conn, cid) == -100.0
    with pytest.raises(ClaimRejected, match="span_mismatch"):
        _add(conn, doc=inbox / "b.pdf", text="(100) 万元", raw="(100)",
             value=100, metric="收入", unit="万元")


def test_non_int_page_attribute_is_page_mismatch(conn, inbox):
    class _FakePage:
        def __init__(self, text, page):
            self.text = text
            self.page = page

    text = "营收 100 亿元"
    for bad in ("1", None, True):
        with pytest.raises(ClaimRejected, match="page_mismatch"):
            add_claim(
                conn, doc=inbox / "a.pdf", page_text=text, page=1,
                span_start=3, span_end=6,
                entity="贵州茅台", metric="营业收入", period="2024FY",
                value=100, unit="亿元", kind="fact",
                pages=[_FakePage(text, bad)])
    assert conn.execute("SELECT COUNT(*) FROM research_claims").fetchone()[0] == 0


# ── 冲突边界 / 不同实体 ─────────────────────────────────────────────────────
def test_same_metric_different_entity_is_not_a_conflict(conn, inbox):
    a = _add(conn, doc=inbox / "a.pdf", text="营收 100 亿元", raw="100",
             value=100, unit="亿元", entity="A公司")
    b = _add(conn, doc=inbox / "b.pdf", text="营收 120 亿元", raw="120",
             value=120, unit="亿元", entity="B公司")
    assert (_status(conn, a), _status(conn, b)) == ("active", "active")
    assert conn.execute("SELECT COUNT(*) FROM research_claim_links").fetchone()[0] == 0


def test_contradiction_threshold_is_strictly_greater_than_1e6(conn, inbox):
    # 组 1：|1e6 - 999999| / max = 1e-6 **恰等于**阈值 ⇒ 不算矛盾（判据是 >1e-6）。
    a = _add(conn, doc=inbox / "a.pdf", text="营收 1000000 万元", raw="1000000",
             value=1_000_000.0, unit="万元")
    b = _add(conn, doc=inbox / "b.pdf", text="营收 999999 万元", raw="999999",
             value=999_999.0, unit="万元")
    assert (_status(conn, a), _status(conn, b)) == ("active", "active")

    # 组 2（另一个 period，避免与组 1 交叉比较）：2e-6 ⇒ 两条都 contradicted。
    c = _add(conn, doc=inbox / "c.pdf", text="营收 1000000 万元", raw="1000000",
             value=1_000_000.0, unit="万元", period="2025FY")
    d = _add(conn, doc=inbox / "a.pdf", text="营收 999998 万元", raw="999998",
             value=999_998.0, unit="万元", period="2025FY")
    assert (_status(conn, c), _status(conn, d)) == ("contradicted", "contradicted")
    assert (_status(conn, a), _status(conn, b)) == ("active", "active")


# ── guidance 容差 / 已标记不覆盖 ────────────────────────────────────────────
def test_guidance_default_tolerance_reads_close_forecast_as_miss(conn, inbox):
    _add(conn, doc=inbox / "a.pdf", text="净利 100 亿元", raw="100", value=100,
         entity="E公司", metric="净利", period="2024Q1", unit="亿元",
         kind="guidance", due_date="2024-03-31")
    res = score_guidance(conn, as_of="2024-04-01",
                         actuals={("E公司", "净利", "2024Q1"): 99.5})
    assert res["scored"] == 1
    assert res["hits"] == 0          # 0.5% 偏差 > 默认 1e-6


def test_guidance_tolerance_is_parameterized(conn, inbox):
    _add(conn, doc=inbox / "a.pdf", text="净利 100 亿元", raw="100", value=100,
         entity="E公司", metric="净利", period="2024Q1", unit="亿元",
         kind="guidance", due_date="2024-03-31")
    res = score_guidance(conn, as_of="2024-04-01",
                         actuals={("E公司", "净利", "2024Q1"): 99.5},
                         rel_tol=0.01)
    assert res["scored"] == 1
    assert res["hits"] == 1


def test_flagged_guidance_keeps_status_links_and_is_not_rescored(conn, inbox):
    a = _add(conn, doc=inbox / "a.pdf", text="净利 100 亿元", raw="100", value=100,
             entity="F公司", metric="净利", period="2024Q1", unit="亿元",
             kind="guidance", due_date="2024-03-31")
    b = _add(conn, doc=inbox / "b.pdf", text="净利 120 亿元", raw="120", value=120,
             entity="F公司", metric="净利", period="2024Q1", unit="亿元",
             kind="guidance", due_date="2024-03-31")
    c = _add(conn, doc=inbox / "c.pdf", text="净利 50 亿元", raw="50", value=50,
             entity="G公司", metric="净利", period="2024Q1", unit="亿元",
             kind="guidance", due_date="2024-03-31")
    assert (_status(conn, a), _status(conn, b)) == ("contradicted", "contradicted")

    actuals = {("F公司", "净利", "2024Q1"): 100.0,
               ("G公司", "净利", "2024Q1"): 50.0}
    res = score_guidance(conn, as_of="2024-04-01", actuals=actuals)
    assert res == {"scored": 1, "hits": 1, "hit_rate": 1.0,
                   "pending": 0, "was_flagged": 2}

    # ⛔ 冲突状态与 link 都还在；活跃的那条才是 scored。
    assert (_status(conn, a), _status(conn, b)) == ("contradicted", "contradicted")
    assert _status(conn, c) == "scored"
    assert _links(conn, a, b, "contradiction") == 1
    assert _links(conn, b, a, "contradiction") == 1

    again = score_guidance(conn, as_of="2024-04-01", actuals=actuals)
    assert again == {"scored": 0, "hits": 0, "hit_rate": None,
                     "pending": 0, "was_flagged": 2}
