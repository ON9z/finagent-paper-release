# -*- coding: utf-8 -*-
"""`src.research.ingest.pdf` 的行为判据（R5-A）。

- 手工构造 1 页 ASCII PDF（``BT /F1 12 Tf ... (Revenue 1.2 billion) Tj ET``）：
  文本、``page=1``、``units="billion"``、数字 span 都要对上；
- 多页 PDF 的页码是**原始 PDF 页码**（1..N），不因空页/失败页重排；
- 非 ``.pdf`` / 不存在 / 在 inbox 外 / 超 MAX_PAGES ⇒ ``IngestError``；
- ``find_numbers``：中文显式单位才给 ``unit_scale``（1.2 亿元→1e8、1,234 万元→1e4），
  无单位 ⇒ ``None``；``text[start:end] == raw`` 逐项成立。
"""
from __future__ import annotations

import pytest

from src.research.ingest import pdf as pdf_mod
from src.research.ingest.pdf import IngestError, extract_pages, find_numbers


def _esc(text: str) -> str:
    return text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def _pdf_bytes(pages: list[str]) -> bytes:
    """构造一个结构正确、xref 偏移真实的最小 PDF（Helvetica，ASCII 文本）。"""
    n = len(pages)
    page_ids = [4 + 2 * i for i in range(n)]
    content_ids = [5 + 2 * i for i in range(n)]
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: dict[int, int] = {}

    def obj(num: int, body: bytes) -> None:
        offsets[num] = len(out)
        out.extend(f"{num} 0 obj\n".encode("ascii"))
        out.extend(body)
        out.extend(b"\nendobj\n")

    obj(1, b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    obj(2, f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode("ascii"))
    obj(3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 72 720 Td ({_esc(text)}) Tj ET".encode("latin-1")
        obj(page_ids[i], (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {content_ids[i]} 0 R >>"
        ).encode("ascii"))
        obj(content_ids[i],
            b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n"
            + stream + b"\nendstream")

    total = 3 + 2 * n
    xref_off = len(out)
    out.extend(f"xref\n0 {total + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for num in range(1, total + 1):
        out.extend(f"{offsets[num]:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {total + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_off}\n%%EOF\n".encode("ascii"))
    return bytes(out)


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    root = tmp_path / "inbox"
    root.mkdir()
    monkeypatch.setenv("FINAGENT_RESEARCH_INBOX", str(root))
    return root


def _write_pdf(root, name: str, pages: list[str]):
    path = root / name
    path.write_bytes(_pdf_bytes(pages))
    return path


# ── extract_pages ───────────────────────────────────────────────────────────
def test_single_page_text_page_number_and_unit(inbox):
    path = _write_pdf(inbox, "r.pdf", ["Revenue 1.2 billion"])
    pages = extract_pages(path)

    assert len(pages) == 1
    page = pages[0]
    assert page.page == 1
    assert "Revenue" in page.text and "1.2" in page.text
    assert page.units == "billion"
    assert len(page.char_spans) == 1
    start, end = page.char_spans[0]
    assert page.text[start:end] == "1.2"


def test_multipage_keeps_original_page_numbers(inbox):
    path = _write_pdf(inbox, "multi.pdf", ["Page one 10", "Page two 20", "Page three 30"])
    pages = extract_pages(path)

    assert [p.page for p in pages] == [1, 2, 3]
    assert "Page one" in pages[0].text
    assert "Page two" in pages[1].text
    assert "Page three" in pages[2].text


def test_non_pdf_suffix_rejected(inbox):
    bad = inbox / "notes.txt"
    bad.write_bytes(_pdf_bytes(["Revenue 1.2 billion"]))
    with pytest.raises(IngestError, match="not_pdf"):
        extract_pages(bad)


def test_missing_file_rejected(inbox):
    with pytest.raises(IngestError, match="path_not_found"):
        extract_pages(inbox / "ghost.pdf")


def test_path_outside_inbox_rejected(tmp_path, inbox):
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(_pdf_bytes(["Revenue 1.2 billion"]))
    with pytest.raises(IngestError, match="outside_inbox"):
        extract_pages(outside)


def test_max_pages_limit_bites(inbox, monkeypatch):
    path = _write_pdf(inbox, "one.pdf", ["Revenue 1.2 billion"])
    monkeypatch.setattr(pdf_mod, "MAX_PAGES", 0)  # 1 页也不许过
    with pytest.raises(IngestError, match="page_limit"):
        extract_pages(path)


def test_max_pages_default_is_five_hundred_not_above():
    assert pdf_mod.MAX_PAGES == 500


# ── find_numbers ────────────────────────────────────────────────────────────
def test_find_numbers_chinese_units():
    got = find_numbers("营收 1.2 亿元")
    assert got == [{"raw": "1.2", "value": 1.2, "start": 3, "end": 6,
                    "unit_scale": 1e8, "sign_ambiguous": False}]

    got = find_numbers("1,234 万元")
    assert len(got) == 1
    assert got[0]["raw"] == "1,234"
    assert got[0]["value"] == 1234.0
    assert got[0]["unit_scale"] == 1e4


def test_find_numbers_without_unit_does_not_guess():
    got = find_numbers("收入 567")
    assert got == [{"raw": "567", "value": 567.0, "start": 3, "end": 6,
                    "unit_scale": None, "sign_ambiguous": False}]


def test_find_numbers_english_unit_is_consumed_but_not_scaled():
    got = find_numbers("Revenue 1.2 billion")
    assert len(got) == 1
    assert got[0]["raw"] == "1.2"
    assert got[0]["value"] == 1.2
    assert got[0]["unit_scale"] is None  # 英文刻度由页级 units 绑定


def test_find_numbers_spans_are_exact_slices():
    text = "甲 12.5%-乙 3,000 元 丙 -0.75"
    numbers = find_numbers(text)
    assert [n["value"] for n in numbers] == [12.5, 3000.0, -0.75]
    for n in numbers:
        assert text[n["start"]:n["end"]] == n["raw"]

    # 只有 3,000 后面有显式「元」；其余不猜。
    assert [n["unit_scale"] for n in numbers] == [None, 1.0, None]


def test_find_numbers_does_not_match_half_tokens():
    # "1.2.3" 不能被拆成两个数字；"123abc" 不是数字 token。
    assert find_numbers("1.2.3") == []
    assert find_numbers("abc123") == []


def test_find_numbers_accounting_negative_and_fullwidth():
    # 会计括号负号：整个 (1,234) 是一个 token，value=-1234。
    text = "净利润 (1,234) 万元"
    got = find_numbers(text)
    assert len(got) == 1
    assert got[0]["raw"] == "(1,234)"
    assert got[0]["value"] == -1234.0
    assert got[0]["unit_scale"] == 1e4
    assert text[got[0]["start"]:got[0]["end"]] == got[0]["raw"]

    # 全角逗号：1，234 是一个 token（⛔ 不是 1 和 234 两个）。
    text = "营收 1，234 万元"
    got = find_numbers(text)
    assert len(got) == 1
    assert got[0]["raw"] == "1，234"
    assert got[0]["value"] == 1234.0
    assert got[0]["unit_scale"] == 1e4

    # 全角空格也能接上单位。
    got = find_numbers("营收 1，234　万元")
    assert len(got) == 1
    assert got[0]["value"] == 1234.0
    assert got[0]["unit_scale"] == 1e4

    # 全角括号同样按会计负数解析。
    got = find_numbers("净利润 （1,234） 万元")
    assert len(got) == 1
    assert got[0]["value"] == -1234.0
    assert got[0]["unit_scale"] == 1e4


def test_parenthesized_sign_requires_context():
    def one(text):
        got = find_numbers(text)
        assert len(got) == 1, (text, got)
        return got[0]

    # 年报页眉的括号年份：不是负数，只标 ambiguous。
    g = one("(2024)年营收")
    assert g["value"] == 2024.0
    assert g["sign_ambiguous"] is True

    # 分部序号同理。
    g = one("分部 (1) 收入")
    assert g["value"] == 1.0
    assert g["sign_ambiguous"] is True

    # 千分位 ⇒ 会计负数。
    g = one("(1,234) 万元")
    assert g["value"] == -1234.0
    assert g["unit_scale"] == 1e4
    assert g["sign_ambiguous"] is False

    # 会计表头 + 千分位 ⇒ 负数。
    g = one("净利润 (1,234)")
    assert g["value"] == -1234.0

    # 右括号紧跟单位（无千分位）⇒ 负数。
    assert one("(100) 万元")["value"] == -100.0
    assert one("(50)%")["value"] == -50.0
    assert one("(50)％")["value"] == -50.0      # 全角百分号也要归一
    assert one("(1.2) million")["value"] == -1.2

    # 括号内显式负号：直采，不算 ambiguous。
    g = one("(-100)")
    assert g["value"] == -100.0
    assert g["sign_ambiguous"] is False


def test_failed_page_keeps_original_page_number(inbox, monkeypatch):
    path = _write_pdf(inbox, "fake.pdf", ["unused"])

    class _FakePage:
        def __init__(self, text, fail=False):
            self.text = text
            self.fail = fail

        def extract_text(self):
            if self.fail:
                raise RuntimeError("page boom")
            return self.text

    class _FakeReader:
        is_encrypted = False

        def __init__(self, pages):
            self.pages = pages

    fake = _FakeReader([
        _FakePage("Page one 10"),
        _FakePage("", fail=True),
        _FakePage("Page three 30"),
    ])
    monkeypatch.setattr(pdf_mod, "PdfReader", lambda _: fake)

    pages = extract_pages(path)
    assert [p.page for p in pages] == [1, 2, 3]   # 不吞页、不重排
    assert "one" in pages[0].text
    assert pages[1].text == ""                    # 失败页记空文本
    assert "three" in pages[2].text


def test_page_count_equal_to_max_pages_is_allowed(inbox, monkeypatch):
    path = _write_pdf(inbox, "three.pdf", ["a 1", "b 2", "c 3"])

    monkeypatch.setattr(pdf_mod, "MAX_PAGES", 3)
    assert len(extract_pages(path)) == 3          # 恰好等于上限：放行

    monkeypatch.setattr(pdf_mod, "MAX_PAGES", 2)
    with pytest.raises(IngestError, match="page_limit"):
        extract_pages(path)
