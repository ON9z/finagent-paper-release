# -*- coding: utf-8 -*-
"""研究翼 R5 — 研报 **PDF 逐页文本抽取**（不可信输入的第一道闸）。

## 边界（逐条都是拒绝条件）

1. **只抽文本**：唯一解析入口是 pypdf 的 ``PageObject.extract_text()``。
   ⛔ 不执行 PDF 里的任何内容（JavaScript / Launch / 附件 / 外部动作一律不碰），
   ⛔ 不调用外部转换器，⛔ 不联网。
2. **只读 inbox 内的 ``.pdf``**：路径先 ``resolve()``（跟随符号链接），再要求
   ``is_relative_to(inbox_root())``。非 ``.pdf`` 后缀、路径不存在、不是文件、
   解析后跑到 inbox 外 ⇒ :class:`IngestError`。
3. **页数上限** :data:`MAX_PAGES`（500）；超限或 0 页 ⇒ :class:`IngestError`。
   ⚠ 上限在**调用时**读模块全局，测试可 monkeypatch。
4. **不吞页**：页码是**原始 PDF 页码**（1-based）。某页 ``extract_text()`` 抛异常或
   返回 ``None`` ⇒ 该页记 ``text=""``，序号仍然占位。

## 单位与 span

- :func:`find_numbers` 先把**全角→半角**做逐字符等长归一（全角数字/逗号/括号/空格；
  偏移不变），再用正则找数字 token：千分位逗号、小数、负号。``1，234`` 是一个
  token（⛔ 不是 ``1`` 和 ``234``）。
- **括号负号只在有上下文时生效**：``(1,234)``（千分位）或右括号紧跟单位
  （``(100) 万元`` / ``(50)%``）⇒ ``-N``；``(2024)年营收`` / ``分部 (1) 收入``
  ⇒ ``+N`` 且 ``sign_ambiguous=True``。年报页眉的括号年份非常常见，⛔ 不能读成
  ``-2024``。
  只有**显式中文单位**才赋值 ``unit_scale``：

      千元=1e3 · 万元=1e4 · 百万元=1e6 · 亿元=1e8 · 元=1.0

  英文 ``million/thousand/billion`` 会被识别并消费，但 ``unit_scale=None``
  （⛔ 不在数字层猜刻度；英文刻度由页级 :attr:`Page.units` 绑定）。
  没有单位 ⇒ ``unit_scale=None``，**⛔ 不猜**。
- 页级 :attr:`Page.units`：``单位[:：] (元|千元|万元|百万元|亿元)``、
  ``unit: million(s)`` / ``in billions`` 或「数字 + million(s)/billion(s)/thousand(s)」。
  一页内出现**多个不同**单位 ⇒ ``units=None``（口径自相矛盾，⛔ 不挑一个）。
- ``char_spans`` 是每个数字 token 在 ``text`` 里的 ``(start, end)``（闭开），
  与 :func:`find_numbers` 的 ``start/end`` 逐项一致。

## 为什么保留 ``text=""`` 页

页码是后续 claim 的定位键。把失败页从列表里删掉会让第 7 页静默变成第 6 页，
而 claim 台账记的是「原始第 7 页」—— 宁可在 ``text=""`` 上 fail closed，
也不让页码错位。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from src.research.ingest import inbox_root, paren_sign_is_negative

__all__ = [
    "IngestError",
    "MAX_PAGES",
    "Page",
    "extract_pages",
    "find_numbers",
]

#: 单份研报允许的最大页数（调用时读取，测试可 monkeypatch）。
MAX_PAGES = 500

#: 显式中文单位 → 数值刻度。只有这张表里的单位才会写进 ``unit_scale``。
CN_UNIT_SCALE: dict[str, float] = {
    "元": 1.0,
    "千元": 1e3,
    "万元": 1e4,
    "百万元": 1e6,
    "亿元": 1e8,
}

_CN_UNITS = "百万元|千元|万元|亿元|元"
_EN_UNITS = r"millions?|thousands?|billions?"

#: 全角 → 半角（**逐字符等长替换**，所以 span 偏移在归一前后一致）。
#: 只做「同一个码位 -> 另一个码位」的映射，⛔ 不增删字符。
_ASCII_MAP = {0xFF10 + i: ord("0") + i for i in range(10)}
_ASCII_MAP.update({
    0xFF0C: ord(","),    # ，→ ,
    0xFF0E: ord("."),    # ．→ .
    0xFF0D: ord("-"),    # －→ -
    0xFF08: ord("("),    # （→ (
    0xFF09: ord(")"),    # ）→ )
    0xFF05: ord("%"),    # ％→ %
    0x2212: ord("-"),    # Unicode minus → -
    0x00A0: ord(" "),    # NBSP → 空格
    0x3000: ord(" "),    # 全角空格 → 空格
})
_ASCII_TABLE = str.maketrans(_ASCII_MAP)

#: 数字主体：千分位或纯数字 + 可选小数。
_CORE = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"

#: 数字 token（含千分位/小数/**括号负号**）+ 紧跟的可选单位。
#: ⚠ 前后 lookaround 挡「1.2.3」「123abc」这类半截匹配；单位在 raw 之外。
#: ``(1,234)`` 整个算一个 raw（会计负数），⛔ 不是 "1" 和 "234" 两个 token。
_NUMBER_RE = re.compile(
    r"(?<![0-9A-Za-z.])"
    rf"(?P<raw>\([ \t]*-?{_CORE}[ \t]*\)|-?{_CORE})"
    r"(?![\d.])"
    rf"(?:[ \t\u00a0]*(?P<unit>{_CN_UNITS}|{_EN_UNITS}|%))?",
    re.IGNORECASE,
)

#: ``单位：万元``（中文冒号/英文冒号都认）。长单位在前，避免 ``元`` 抢先。
_CN_PAGE_UNIT_RE = re.compile(rf"单位[ \t\u00a0]*[:：][ \t\u00a0]*(?P<unit>{_CN_UNITS})")

#: ``(in millions)`` / ``unit: billions``。
_EN_PAGE_UNIT_RE = re.compile(
    rf"(?:\bunit\b[ \t\u00a0]*[:：]?[ \t\u00a0]*|\bin\b[ \t\u00a0]+)"
    rf"(?P<unit>{_EN_UNITS})\b",
    re.IGNORECASE,
)

#: 「数字 + 英文刻度」—— "Revenue 1.2 billion" 没有 "in/unit:" 前缀也绑定页级单位。
_EN_TRAILING_UNIT_RE = re.compile(
    rf"\d[\d,]*(?:\.\d+)?[ \t\u00a0]*(?P<unit>{_EN_UNITS})\b",
    re.IGNORECASE,
)


class IngestError(RuntimeError):
    """研报摄取被拒绝（路径 / 格式 / 页数 / 解析失败）。"""


@dataclass(frozen=True)
class Page:
    """一页的只读抽取结果（页码是原始 PDF 页码，1-based）。"""

    page: int
    text: str
    units: str | None
    char_spans: tuple[tuple[int, int], ...]


def _to_ascii(text: str) -> str:
    """全角数字/逗号/括号/空格 → 半角；逐字符等长，span 偏移保持不变。"""
    return text.translate(_ASCII_TABLE)


def _singular(word: str) -> str:
    w = word.lower()
    return w[:-1] if w.endswith("s") else w


def _detect_units(text: str) -> str | None:
    """页级单位；抽不到或一页出现多个不同单位 ⇒ ``None``（⛔ 不挑一个）。"""
    norm = _to_ascii(text)
    found: list[str] = []
    found.extend(m.group("unit") for m in _CN_PAGE_UNIT_RE.finditer(norm))
    found.extend(_singular(m.group("unit")) for m in _EN_PAGE_UNIT_RE.finditer(norm))
    found.extend(_singular(m.group("unit")) for m in _EN_TRAILING_UNIT_RE.finditer(norm))
    distinct = set(found)
    if len(distinct) == 1:
        return distinct.pop()
    return None


def _parse_number(token: str) -> float | None:
    """去括号/千分位后转 float；**符号由 :func:`find_numbers` 按上下文决定**。"""
    core = token.strip()
    if core.startswith("(") and core.endswith(")"):
        core = core[1:-1].strip()
    core = core.replace(",", "")
    try:
        return float(core)
    except ValueError:  # pragma: no cover - 正则已限制字符集
        return None


def find_numbers(text: str) -> list[dict]:
    """找出 ``text`` 里的数字 token（按出现顺序）。

    返回 ``[{"raw", "value", "start", "end", "unit_scale", "sign_ambiguous"}]``：

    - 先做**全角→半角**归一（逐字符等长，所以偏移不变）；``1，234`` 是一个 token，
      ⛔ 不是 ``1`` 和 ``234`` 两个；
    - **括号负号要有上下文**：``(1,234)``（千分位）或 ``(100) 万元`` / ``(50)%``
      （右括号紧跟单位）才是 ``-N``；``(2024)年营收`` / ``分部 (1) 收入`` 保持
      ``+N`` 并标 ``sign_ambiguous=True``（年份/序号不是负数）；
    - ``raw`` 是**原文**切片（全角/括号原样保留），保证 ``text[start:end] == raw``；
    - ``unit_scale`` 只在**紧跟显式中文字单位**时给刻度，否则 ``None``。
    """
    norm = _to_ascii(text)
    out: list[dict] = []
    for m in _NUMBER_RE.finditer(norm):
        start, end = m.start("raw"), m.end("raw")
        token = m.group("raw").strip()
        value = _parse_number(token)
        if value is None:  # pragma: no cover
            continue
        paren = token.startswith("(") and token.endswith(")")
        ambiguous = False
        if paren:
            inner = token[1:-1].strip()
            if not inner.startswith("-"):
                if paren_sign_is_negative(inner, norm[end:]):
                    value = -abs(value)
                else:
                    ambiguous = True   # 保持正数，但把「符号靠猜」标出来
        unit = (m.group("unit") or "").lower()
        out.append({
            "raw": text[start:end],
            "value": value,
            "start": start,
            "end": end,
            "unit_scale": CN_UNIT_SCALE.get(unit),
            "sign_ambiguous": ambiguous,
        })
    return out


def _guard_path(path: str | Path) -> Path:
    """拒绝非 inbox 内、非 ``.pdf``、不存在/非文件的路径；返回 resolve 后的路径。"""
    p = Path(path)
    if not p.exists():
        raise IngestError(f"path_not_found: {p}")
    if not p.is_file():
        raise IngestError(f"not_a_file: {p}")
    if p.suffix.lower() != ".pdf":
        raise IngestError(f"not_pdf: {p.suffix or '<none>'}")
    rp = p.resolve()
    root = inbox_root()
    if not rp.is_relative_to(root):
        raise IngestError(f"outside_inbox: {rp} not under {root}")
    return rp


def extract_pages(path: str | Path) -> list[Page]:
    """逐页抽取 ``path`` 的文本、页级单位与数字 span。

    Raises
    ------
    IngestError
        路径不在 inbox 内 / 非 ``.pdf`` / 不存在 / 加密 / 0 页 / 超过 :data:`MAX_PAGES`
        / pypdf 完全打不开。
    """
    rp = _guard_path(path)
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # 3.14 侧可能没有 pypdf；⛔ 不新增依赖
        raise IngestError("pypdf_missing") from exc
    try:
        reader = PdfReader(str(rp))
    except Exception as e:  # pypdf 的异常类型不稳定，一律 fail closed
        raise IngestError(f"pdf_unreadable: {e}") from e

    if getattr(reader, "is_encrypted", False):
        # 本模块不支持密码；有密码的 PDF 不尝试自动解密。
        raise IngestError("pdf_encrypted")

    try:
        count = len(reader.pages)
    except Exception as e:  # pragma: no cover - 损坏的页树
        raise IngestError(f"pdf_unreadable: {e}") from e

    if count == 0:
        raise IngestError("pdf_empty")
    if count > MAX_PAGES:
        raise IngestError(f"page_limit: {count} > MAX_PAGES={MAX_PAGES}")

    pages: list[Page] = []
    for i in range(count):
        try:
            text = reader.pages[i].extract_text() or ""
        except Exception:
            # 单页失败 ⇒ 记空文本，但**保留序号**（见模块 docstring）。
            text = ""
        numbers = find_numbers(text)
        pages.append(Page(
            page=i + 1,  # 原始 PDF 页码，1-based
            text=text,
            units=_detect_units(text),
            char_spans=tuple((n["start"], n["end"]) for n in numbers),
        ))
    return pages
