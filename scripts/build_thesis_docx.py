# -*- coding: utf-8 -*-
"""Build the thesis .docx from docs/thesis/FinAgent_thesis.md.

A small, dependency-light Markdown renderer for headings, paragraphs, bullets,
code blocks and pipe tables.  The source Markdown remains the authority; this
script never invents numbers.
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, Inches

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "thesis" / "FinAgent_thesis.md"
OUT = ROOT / "docs" / "thesis" / "FinAgent_thesis.docx"


def _font(run, size=12, bold=False):
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    run.font.size = Pt(size)
    run.bold = bold


def _add_toc(doc):
    p = doc.add_paragraph()
    run = p.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), r'TOC \o "1-3" \h \z \u')
    run._r.addnext(fld)
    note = doc.add_paragraph("（在 Word 中右键“更新域”生成页码）")
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER


def _page_number(doc):
    footer = doc.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    run._r.addnext(fld)


def _cover(doc):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("基于 LLM 多智能体的 A 股自动化任务编排")
    _font(run, 24, bold=True)
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run2 = p2.add_run("与约束执行框架设计与验证")
    _font(run2, 24, bold=True)
    for text, size in (("本科毕业设计（论文）", 16), ("专业：自动化", 14),
                       ("学院：电子与信息工程学院", 14),
                       ("学校：广东海洋大学", 14), ("日期：2026 年 12 月", 14)):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        _font(run, size)
    doc.add_page_break()


def _clean(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    return text.replace("`", "")


def _table(doc, rows):
    if not rows:
        return
    cols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=cols)
    table.style = "Table Grid"
    for i, row in enumerate(rows):
        for j in range(cols):
            cell = table.cell(i, j)
            cell.text = _clean(str(row[j])) if j < len(row) else ""
            for p in cell.paragraphs:
                for run in p.runs:
                    _font(run, 10, bold=(i == 0))
    doc.add_paragraph()


def build(src: Path = SRC, out: Path = OUT) -> Path:
    text = src.read_text(encoding="utf-8")
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.5)
    style = doc.styles["Normal"]
    style.font.name = "宋体"
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    style.font.size = Pt(12)
    style.paragraph_format.line_spacing = 1.5
    _cover(doc)
    _page_number(doc)
    in_code = False
    table_rows: list[list[str]] = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            in_code = not in_code
            if in_code:
                doc.add_paragraph()
            continue
        if in_code:
            p = doc.add_paragraph()
            run = p.add_run(_clean(line))
            _font(run, 9)
            run.font.name = "Consolas"
            continue
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            table_rows.append(cells)
            continue
        if table_rows:
            _table(doc, table_rows)
            table_rows = []
        if not line or line.strip() == "---":
            doc.add_paragraph()
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m and m.group(2).startswith("第 1 章") and "目录" not in globals().get("_toc_done", set()):
            # One-time TOC between abstract and chapter 1.
            doc.add_page_break()
            p = doc.add_heading("目录", level=1)
            _add_toc(doc)
            doc.add_page_break()
            globals()["_toc_done"] = True
        if m:
            level = len(m.group(1))
            p = doc.add_heading("", level=level)
            run = p.add_run(_clean(m.group(2)))
            _font(run, {1: 18, 2: 15, 3: 13}[level], bold=True)
            continue
        img = re.match(r"^!\[(.*?)\]\((.*?)\)$", line)
        if img:
            path = (src.parent / img.group(2)).resolve()
            if path.is_file():
                doc.add_picture(str(path), width=Inches(6.2))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap = doc.add_paragraph(img.group(1))
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _font(cap.runs[0] if cap.runs else cap.add_run(""), 10)
            continue
        if line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            run = p.add_run(_clean(line[2:]))
            _font(run)
            continue
        if re.match(r"^\d+\.\s+", line):
            p = doc.add_paragraph(style="List Number")
            run = p.add_run(_clean(re.sub(r"^\d+\.\s+", "", line)))
            _font(run)
            continue
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        run = p.add_run(_clean(line))
        _font(run)
    if table_rows:
        _table(doc, table_rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out


def main() -> int:
    out = build()
    reopened = Document(str(out))
    print(f'{{"ok": true, "out": "{out}", "paragraphs": {len(reopened.paragraphs)}, "tables": {len(reopened.tables)}}}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
