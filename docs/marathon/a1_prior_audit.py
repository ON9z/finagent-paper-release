#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
A1 机械复核：前作（2026-09-28 那一批）的【文件级事实】计数。

⚠ 本脚本只数【文件级事实】——条数 / 位置 / 原文行 —— ⛔ 不做任何语义判断。
   「这一条该不该是 [A]」「M1 可不可检验」这类判断在 A1-prior-audit.md 里，
   ⛔ 不在本脚本里。

判据（跑法）：
    python -X utf8 docs/marathon/a1_prior_audit.py
期望：先打印一张逐文件的档位表，再打印逐小节表，再列出全部 [未查到] 原文行，
      最后打印一个总数 + 自证结果（PASS）。

⚠ 自证：本脚本末尾会主动喂两个【已知坏样本】——① 不存在路径 ② 空文件 ——
   并要求它们都【显式报错退出】。⛔ 静默输出 0 条不算通过。

⚠ 中文计数纪律：本脚本【全文不用】 `.{0,N}` 这类跨 CJK 的点号正则
   （一个汉字 ≈ 3 字节，跨汉字匹配会按字节截断而静默漏匹配）。
   所有锚定都用稳定短词（ASCII 或全字面量中文短串）+ 行级扫描。
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # .../finagent

# 前作 = 2026-09-28 那一批。⚠ 路径按团队 A1 任务书写死；不存在 ⇒ 报错退出（⛔ 不静默）。
PRIOR_FILES = [
    ROOT / "docs" / "research-20260928" / "marathon-training-methodology.md",
    ROOT / "docs" / "research-20260928" / "small-model-training-methods-beyond-mimo.md",
    ROOT / "docs" / "research-20260928" / "transfer-and-failure-learning-methodology.md",
    ROOT / "docs" / "mimo-training-methodology-20260928.md",
    ROOT / "docs" / "curriculum-and-verification-layer-20260928.md",
]

# 前作 §0.2（马拉松那份）自己声明的 4 个档位（⛔ 别扩、别缩写 —— 扩了就不是它自己的口径了）
TIERS = ["[A]", "[B]", "[C]", "[未查到]"]

# ⚠⚠ 本批前作里有【两套不同的分级图例】，用的是【同名不同义】的字母：
#   · marathon §0.2：[A]=权威共识/[B]=单一来源/[C]=科普二手 —— 一把【证据强度】尺
#   · small-model §0：「[A]=本次抓取到的一手摘要，数值照抄 / [B]=论文自报（未复现）/
#      [C]=未核实/推断 / [D]=厂商 model card 原文」—— 一把【来源出处】尺
# ⇒ ⛔ **跨文件把 [A] 相加 = 把两把尺当一把尺**。本脚本因此【逐文件】报，合计行带显式警告。
TIERS_SMALLMODEL = ["[A]", "[B]", "[C]", "[D]"]

# 各文件自己的「图例定义行」锚点（稳定短词，⛔ 不跨 CJK 用点号）
LEGEND_ANCHORS = ["证据分级标记", "证据分级"]

# ⚠ 前作用过、但【不在】marathon §0.2 图例里的复合/变体 token（单独数，不并入 4 档）
NON_CANONICAL_ANCHORS = ["[B/C]", "[C 对 A 的分歧]"]


class PriorFileMissing(Exception):
    """路径不存在，或存在但是空文件/无内容。⛔ 必须炸，⛔ 不许返回 0。"""


def load_lines(path: Path) -> list[str]:
    """读入一份前作，返回行列表。⚠ 任何异常都【显式抛出】，⛔ 不吞。"""
    if not path.exists():
        raise PriorFileMissing(f"路径不存在：{path}")
    if not path.is_file():
        raise PriorFileMissing(f"不是文件：{path}")
    raw = path.read_bytes()
    if len(raw) == 0:
        raise PriorFileMissing(f"文件为空（0 字节）：{path}")
    text = raw.decode("utf-8")
    lines = text.split("\n")
    if not any(ln.strip() for ln in lines):
        raise PriorFileMissing(f"文件只有空白行、无内容：{path}")
    return lines


def all_bracket_tokens(lines: list[str]) -> dict[str, int]:
    """
    该文件里出现的【所有】短方括号 token 及其次数。
    ⚠ 用 `re`（不是裸点号）：只匹配【不含方括号、长度 ≤10】的方括号串 —— 这正好把
      `[21]` `[16]` 这类【引用序号】与 `[A]` 这类【档位】一起捞出来，再由调用方分流。
    """
    import re
    c: dict[str, int] = {}
    for m in re.findall(r"\[[^\[\]]{0,10}\]", "\n".join(lines)):
        c[m] = c.get(m, 0) + 1
    return c


def legend_lines(lines: list[str]) -> list[tuple[int, str]]:
    """该文件【自己声明】分级图例的行（锚 = 稳定短词）。找不到 ⇒ 返回空（调用方须显式处理）。"""
    out = []
    for i, ln in enumerate(lines, 1):
        if any(a in ln for a in LEGEND_ANCHORS):
            out.append((i, ln.strip()))
    return out


def count_tokens(lines: list[str]) -> dict[str, int]:
    """原始 token 出现次数（同一行出现两次算两次）。"""
    joined = "\n".join(lines)
    return {t: joined.count(t) for t in TIERS}


def count_lines_with(lines: list[str]) -> dict[str, int]:
    """带该 token 的【行数】（一行含两个不同档位 ⇒ 对各档位各计 1）。"""
    out = {}
    for t in TIERS:
        out[t] = sum(1 for ln in lines if t in ln)
    return out


def section_stats(lines: list[str], heading_levels: tuple[int, ...] = (1, 2)) -> list[dict]:
    """
    按【顶级小节】归集四个档位的 token 数。
    小节边界 = 行首 `#` `##` 的标题行；⚠ 纯按结构切，⛔ 不读标题的文字含义。
    """
    is_head = []
    for ln in lines:
        s = ln.lstrip()
        n = 0
        while n < len(s) and s[n] == "#":
            n += 1
        is_head.append(n in heading_levels and n > 0 and len(s) > n and s[n] == " ")

    buckets: list[dict] = []
    cur = {"heading": "(文件头/无标题区)", "line": 0}
    cur.update({t: 0 for t in TIERS})
    buckets.append(cur)
    for i, ln in enumerate(lines, 1):
        if is_head[i - 1]:
            cur = {"heading": ln.strip(), "line": i}
            cur.update({t: 0 for t in TIERS})
            buckets.append(cur)
        for t in TIERS:
            cur[t] += ln.count(t)
    return buckets


def count_list_items(lines: list[str], start_anchor: str, end_anchors: tuple[str, ...]) -> list[str]:
    """
    §15.x 这种「自述清单」的条目 = 从 start_anchor 行之后、到任一 end_anchor 之前的
    以 '- ' 开头的行。⚠ 只按行首短锚定位，⛔ 不跨 CJK 用点号。
    """
    si = None
    for i, ln in enumerate(lines):
        if ln.startswith(start_anchor):
            si = i
            break
    if si is None:
        raise PriorFileMissing(f"找不到小节锚点：{start_anchor!r}")
    items: list[str] = []
    for ln in lines[si + 1:]:
        if ln.startswith("#"):          # ⛔ 越到下一小节就停（同 count_table_rows）
            break
        if any(ln.startswith(e) for e in end_anchors):
            break
        s = ln.strip()
        if s.startswith("- ") or (len(s) > 2 and s[0].isdigit() and s[1:3] == ". "):
            items.append(s)
    return items


def _is_sep_row(s: str) -> bool:
    """markdown 表头分隔行：只由 `| - : 空格` 组成，且至少有一个 `-`。"""
    return s.startswith("|") and set(s) <= set("|-: \t") and "-" in s


def count_table_rows(lines: list[str], start_anchor: str, end_anchors: tuple[str, ...] = ()) -> list[str]:
    """
    某小节里 markdown 表格的【数据行】。
    ⚠ 两条边界纪律（都是踩过的坑）：
      1. ⛔ 遇到【任何标题行】(`#` 开头) 就停 —— 否则表格扫出去会把后面小节的表算进来
         （实测：原版把 §15.5 的表也算进了 §15.4，19 vs 真值 16）。
      2. ⛔ 剔除表头行（= 紧跟分隔行 `|---|` 之前那一行）与分隔行本身。
    """
    si = None
    for i, ln in enumerate(lines):
        if ln.startswith(start_anchor):
            si = i
            break
    if si is None:
        raise PriorFileMissing(f"找不到小节锚点：{start_anchor!r}")
    body = []
    for ln in lines[si + 1:]:
        if ln.startswith("#"):
            break
        if any(ln.startswith(e) for e in end_anchors):
            break
        body.append(ln.rstrip("\n"))
    rows = []
    for idx, ln in enumerate(body):
        s = ln.strip()
        if not s.startswith("|") or _is_sep_row(s):
            continue
        nxt = body[idx + 1].strip() if idx + 1 < len(body) else ""
        if _is_sep_row(nxt):
            continue  # 表头行
        rows.append(s)
    return rows


def uncha_items(lines: list[str]) -> list[tuple[int, str]]:
    """所有含 [未查到] 的行：(行号, 原文)。⚠ 原文原样打，⛔ 不概括。"""
    return [(i, ln.strip()) for i, ln in enumerate(lines, 1) if "[未查到]" in ln]


def non_canonical(lines: list[str]) -> list[tuple[int, str, str]]:
    """§0.2 图例没定义的复合 token：(行号, token, 原文)。"""
    out = []
    for i, ln in enumerate(lines, 1):
        for a in NON_CANONICAL_ANCHORS:
            if a in ln and a != "[]":
                out.append((i, a, ln.strip()))
    return out


# ---------------------------------------------------------------- 主流程

def audit_file(path: Path) -> dict:
    lines = load_lines(path)
    return {
        "path": path,
        "n_lines": len(lines),
        "tokens": count_tokens(lines),
        "lines_with": count_lines_with(lines),
        "sections": section_stats(lines),
        "uncha": uncha_items(lines),
        "non_canon": non_canonical(lines),
        "all_brackets": all_bracket_tokens(lines),
        "legend": legend_lines(lines),
        "lines": lines,
    }


# ─────────────────────────────────────────────────────────────────────────────
# §2.6 判决表的【复活条件】闸（2026-10-17 新增）
#
# ⚠ 它为什么存在：`为假条件` 与 `复活条件` 是【两套】条件 —— 前者 = 「主张何时为假」
#   （挂在被判为「可检验」的主张上），后者 = 「判决何时要重判」（挂在已下判决的行上）。
#   A1 里只有§2.6 那五行是【判决行】⇒ 闸只认那五行。
#
# ⚠ 找列按【表头名】，⛔ 不按位置（位置会随加列漂，而漂了读起来一样正常）。
# ─────────────────────────────────────────────────────────────────────────────
A1_FILE = ROOT / "docs" / "marathon" / "A1-prior-audit.md"
REVIVAL_COL_NAME = "复活条件"
VERDICT_ROW_IDS = ["M1", "M2", "M3", "M4", "M5"]   # §2.6 的判决行（判据域 = 这五行）


class VerdictTableMissing(Exception):
    """§2.6 的判决表找不到 / 行数不足 / 表头缺列。⛔ 必须炸，⛔ 不许返回 ok。"""


def _cells(row: str) -> list[str]:
    """把一行 markdown 表行切成单元格（去掉首尾两根竖线）。"""
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def parse_verdict_table(lines: list[str]) -> tuple[list[str], list[tuple[int, str, list[str]]]]:
    """取 §2.6 节的 markdown 表 → (表头列表, [(文件行号, 行 id, 单元格列表)])。

    ⚠ 语义：找不到该节 / 找不到表头 / 行数 < len(VERDICT_ROW_IDS) ⇒ 抛异常。
    """
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith("### 2.6 "):
            start = i
            break
    if start is None:
        raise VerdictTableMissing("找不到 `### 2.6 ` 节头")

    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## ") or lines[j].startswith("### "):
            end = j
            break

    rows = [(k + 1, lines[k]) for k in range(start + 1, end) if lines[k].strip().startswith("|")]
    if len(rows) < 3:   # 表头 + 分隔 + 至少 1 行
        raise VerdictTableMissing(f"§2.6 里只有 {len(rows)} 行表格行（表头+分隔+数据）")

    header = _cells(rows[0][1])
    # ⚠ 剔掉分隔行（`|---|---|`）：那种行的字符集只含 `|-: ` 与空白
    data = [(ln_no, _cells(txt)) for ln_no, txt in rows[1:]
            if not set(txt.strip()) <= set("|-: ")]

    seen = [c[0] for _, c in data]
    missing = [m for m in VERDICT_ROW_IDS if m not in seen]
    if missing:
        raise VerdictTableMissing(f"§2.6 判决表缺这些行：{missing}（见到的是 {seen}）")
    return header, data


def check_revival(lines: list[str]) -> tuple[bool, str]:
    """闸：§2.6 每行判决行的 `复活条件` 单元格必须非空；⛔ 表头缺列 ⇒ 红。"""
    try:
        header, data = parse_verdict_table(lines)
    except VerdictTableMissing as e:
        return False, f"⛔ {e}"

    if REVIVAL_COL_NAME not in header:
        return False, (f"⛔ §2.6 表头没有 `{REVIVAL_COL_NAME}` 列（实际表头 = {header}）"
                       f" —— ⛔ 不退回按位置取列（那会读到别的单元格且看起来正常）")
    idx = header.index(REVIVAL_COL_NAME)

    bad, checked = [], 0
    for ln_no, cells in data:
        rid = cells[0]
        if rid not in VERDICT_ROW_IDS:
            continue
        checked += 1
        if len(cells) != len(header):
            bad.append(f"L{ln_no} {rid}: 单元格数 {len(cells)} ≠ 表头列数 {len(header)}"
                       f"（⚠ 判据里的 `|` 会重新分栏，见准则 22）")
        elif not cells[idx] or cells[idx] in {"—", "-", ""}:
            bad.append(f"L{ln_no} {rid}: `{REVIVAL_COL_NAME}` 为空")

    if checked < len(VERDICT_ROW_IDS):
        bad.append(f"⛔ 只查到 {checked}/{len(VERDICT_ROW_IDS)} 行判决行（下界={len(VERDICT_ROW_IDS)}）")
    detail = (f"§2.6 判决表 {checked}/{len(VERDICT_ROW_IDS)} 行 · 列 `{REVIVAL_COL_NAME}` 在第 {idx + 1}/{len(header)} 格")
    if bad:
        return False, detail + " · " + " ; ".join(bad)
    return True, detail


def main(argv: list[str]) -> int:
    if len(argv) > 1 and argv[1] == "--selftest":
        return selftest()

    print("=" * 78)
    print("A1 机械复核 —— 前作（2026-09-28 批）证据分级普查")
    print("=" * 78)

    reports = []
    for p in PRIOR_FILES:
        try:
            reports.append(audit_file(p))
        except PriorFileMissing as e:
            print(f"⛔ 退出：{e}", file=sys.stderr)
            return 2

    # ---- 表 1：逐文件 ----
    print()
    print("表 1 —— 逐文件：原始 token 次数 / 带该 token 的行数（口径 = 见下方「图例」段）")
    print(f"{'文件':<46}{'行数':>6}{'[A]':>14}{'[B]':>14}{'[C]':>14}{'[未查到]':>16}")
    print("-" * 78)
    totals = {"n_lines": 0, "tok": {t: 0 for t in TIERS}, "lin": {t: 0 for t in TIERS}}
    for r in reports:
        name = r["path"].name
        cell = lambda t: f"{r['tokens'][t]}/{r['lines_with'][t]}"  # noqa: E731
        print(f"{name:<46}{r['n_lines']:>6}{cell('[A]'):>14}{cell('[B]'):>14}"
              f"{cell('[C]'):>14}{cell('[未查到]'):>16}")
        totals["n_lines"] += r["n_lines"]
        for t in TIERS:
            totals["tok"][t] += r["tokens"][t]
            totals["lin"][t] += r["lines_with"][t]
    print("-" * 78)
    print(f"{'合计（⚠ 见下警告）':<46}{totals['n_lines']:>6}"
          f"{str(totals['tok']['[A]'])+'/'+str(totals['lin']['[A]']):>14}"
          f"{str(totals['tok']['[B]'])+'/'+str(totals['lin']['[B]']):>14}"
          f"{str(totals['tok']['[C]'])+'/'+str(totals['lin']['[C]']):>14}"
          f"{str(totals['tok']['[未查到]'])+'/'+str(totals['lin']['[未查到]']):>16}")
    print("⚠ 口径：`token/行`。token = 出现次数（一行含两次算两次）；行 = 带它的行数。")
    print("⚠⚠ 合计行【不可当事实用】：见下表 —— 本批前作里 `[A]/[B]/[C]` 【同名不同义】。")

    # ---- 表 1b：各文件自己的图例 + 各自的编外档位 ----
    print()
    print("表 1b —— ⚠ 每份前作【自己的】分级图例（同名 token 未必同义）")
    KNOWN = set(TIERS) | set(TIERS_SMALLMODEL) | {"[未核]", "[未复现]"}
    for r in reports:
        print(f"\n  ▸ {r['path'].name}")
        if r["legend"]:
            for ln_no, text in r["legend"][:8]:
                print(f"      L{ln_no}: {text[:110]}")
        else:
            print("      （⚠ 正文里找不到自述图例锚点 —— 该件【没有】声明自己的分级尺）")
        extra = {k: v for k, v in r["all_brackets"].items()
                 if k not in KNOWN and k != "[]" and not k.lstrip("[").rstrip("]").isdigit()}
        if extra:
            print(f"      ⚠ 图例外的其它方括号 token：{extra}")
        if r["all_brackets"].get("[]"):
            print(f"      （`[]` × {r['all_brackets']['[]']} 已剔除：那是正文代码里的 `links[]`/`images[]`，⛔ 不是档位）")
        own_extra = {k: r["all_brackets"][k] for k in ("[D]", "[未核]", "[未复现]") if k in r["all_brackets"]}
        if own_extra:
            print(f"      ⚠ 编外档位（marathon §0.2 没有，该件自己用了）：{own_extra}")

    # ---- 表 2：马拉松那份的逐小节 ----
    mara = reports[0]
    print()
    print("表 2 —— marathon-training-methodology.md 逐小节（token 次数）")
    print(f"{'行':>5}  {'小节':<40}{'A':>4}{'B':>4}{'C':>4}{'未查到':>7}")
    print("-" * 78)
    for b in mara["sections"]:
        tot = sum(b[t] for t in TIERS)
        if tot == 0 and b["heading"] == "(文件头/无标题区)":
            continue
        print(f"{b['line']:>5}  {b['heading'][:40]:<40}"
              f"{b['[A]']:>4}{b['[B]']:>4}{b['[C]']:>4}{b['[未查到]']:>7}")

    # ---- 表 3：§15 自述清单条目数（与前作自己的汇总对账）----
    print()
    print("表 3 —— marathon §15 自述清单的【条目数】（- 开头的行）")
    secs = [
        ("### 15.1", ("### 15.2",), "[A] 级清单"),
        ("### 15.2", ("### 15.3",), "[B] 级清单"),
        ("### 15.3", ("### 15.4",), "[C] 级清单"),
    ]
    for sa, ea, label in secs:
        items = count_list_items(mara["lines"], sa, ea)
        print(f"  {label:<14} {len(items):>3} 条")
    tbl = [ln for ln in mara["lines"] if ln.strip().startswith("|") and "[未查到]" in ln]
    print(f"  {'§15.4 表行':<14} {len(tbl):>3} 行含 [未查到]")
    # §15.4 整张表的行数（⚠ 分母：表里多数行是【通路失败】，⛔ 不带 [未查到] 这个 token）
    all_tbl = count_table_rows(mara["lines"], "### 15.4", ("---",))
    print(f"  {'§15.4 全表行':<14} {len(all_tbl):>3} 行（⚠ 分母；其中 "
          f"{len(tbl)} 行带 [未查到]，其余 {len(all_tbl) - len(tbl)} 行是【通路失败】行）")

    # ---- 表 4：非图例 token ----
    print()
    print("表 4 —— ⚠ 前作用过、但 marathon §0.2 图例【未定义】的档位 token（逐文件扫）")
    any_nc = False
    for r in reports:
        for ln_no, tok, text in r["non_canon"]:
            any_nc = True
            print(f"  {r['path'].name} L{ln_no}: {tok}  ::  {text[:92]}")
    if not any_nc:
        print("  （无）")

    # ---- 表 5：全部 [未查到] 原文 ----
    print()
    print("表 5 —— marathon 全部 [未查到] 原文行（⚠ 原样，⛔ 未概括）")
    for ln_no, text in mara["uncha"]:
        print(f"  L{ln_no}: {text}")

    # ---- 总数 ----
    print()
    print("-" * 78)
    grand = sum(totals["tok"].values())
    print(f"总数 —— 五个前作件合计 {totals['n_lines']} 行；marathon §0.2 图例的四个 token 共 {grand} 次")
    print(f"        其中 [A]={totals['tok']['[A]']}  [B]={totals['tok']['[B]']}  "
          f"[C]={totals['tok']['[C]']}  [未查到]={totals['tok']['[未查到]']}")
    print(f"        marathon 一份贡献 {sum(mara['tokens'].values())} 次；"
          f"其余四件贡献 {grand - sum(mara['tokens'].values())} 次")
    print("        ⛔ 这两个数【不许相加当一把尺用】—— 见 表 1b：同名 token 不同义。")
    print(f"        [未查到] 这个 token 全部 15 次都在 marathon 一份里；"
          f"其他四件用了别的词（`[未核]`/`[未复现]`/正文散文）记同一件事。")

    # ---- 表 6：§2.6 判决表的复活条件闸 ----
    print()
    print("表 6 —— §2.6 判决表的【复活条件】闸（按表头名找列，⛔ 不按位置）")
    a1_lines = load_lines(A1_FILE)
    g_ok, g_detail = check_revival(a1_lines)
    print(f"  {'PASS' if g_ok else 'FAIL'}  {g_detail}")

    print()
    print("自证 —— 喂已知坏样本，三例都必须【显式报错退出】：")
    st = selftest()
    return 0 if (g_ok and st == 0) else 2


def selftest() -> int:
    """⛔ 不是「跑过了」，是「拿已知会失败的样本喂过、且它真的红了」。"""
    ok = True

    # 坏样本 ①：不存在路径
    ghost = Path(tempfile.gettempdir()) / "a1_no_such_file_9f3a1.md"
    try:
        load_lines(ghost)
        print("  ✗ 不存在路径 —— 竟未报错（恒真守卫！）")
        ok = False
    except PriorFileMissing as e:
        print(f"  ✓ 不存在路径 → PriorFileMissing: {str(e)[:60]}")

    # 坏样本 ②：空文件
    fd, tmpname = tempfile.mkstemp(suffix=".md", prefix="a1_empty_")
    Path(tmpname).write_bytes(b"")
    try:
        load_lines(Path(tmpname))
        print("  ✗ 空文件 —— 竟未报错（会静默输出 0 条）")
        ok = False
    except PriorFileMissing as e:
        print(f"  ✓ 空文件   → PriorFileMissing: {str(e)[:60]}")
    finally:
        try:
            Path(tmpname).unlink()
        except OSError:
            pass

    # 坏样本 ③：只有空白行的文件（第三个方向：非空但无内容）
    fd, tmpname = tempfile.mkstemp(suffix=".md", prefix="a1_blank_")
    Path(tmpname).write_bytes("\n\n   \n".encode("utf-8"))
    try:
        load_lines(Path(tmpname))
        print("  ✗ 空白行文件 —— 竟未报错")
        ok = False
    except PriorFileMissing as e:
        print(f"  ✓ 空白行文件 → PriorFileMissing: {str(e)[:60]}")
    finally:
        try:
            Path(tmpname).unlink()
        except OSError:
            pass

    # ── §2.6 复活条件闸的自证 ──
    # ⭐ 必须【两半都喂】：只喂坏的一半 ⇒ 自检全绿却可能把真样本也杀光。
    try:
        good_lines = load_lines(A1_FILE)
        g_ok, g_det = check_revival(good_lines)
        if g_ok:
            print(f"  ✓ §2.6 闸 · 已知该绿（盘上原件）→ PASS（{g_det[:60]}）")
        else:
            print(f"  ✗ §2.6 闸 · 盘上原件竟红了：{g_det[:120]}")
            ok = False

        hdr, data = parse_verdict_table(good_lines)
        idx = hdr.index(REVIVAL_COL_NAME)

        # 坏样本 ④：抹掉最后一行判决行的 `复活条件` 单元格（witness = 被抹的原文）
        ln_no, cells = data[-1]
        witness = cells[idx]
        cells2 = list(cells)
        cells2[idx] = ""
        bad1 = list(good_lines)
        bad1[ln_no - 1] = "| " + " | ".join(cells2) + " |"
        if witness.strip() and bad1[ln_no - 1] != good_lines[ln_no - 1]:
            b_ok, b_det = check_revival(bad1)
            if not b_ok:
                print(f"  ✓ §2.6 闸 · 抹掉 {cells[0]} 的 `{REVIVAL_COL_NAME}`"
                      f"（witness 原文「{witness[:30]}」）→ FAIL：{b_det[-60:]}")
            else:
                print(f"  ✗ §2.6 闸 · 抹掉单元格竟仍 PASS（恒真守卫！）：{b_det[:100]}")
                ok = False
        else:
            print("  ✗ §2.6 闸 · 扰动没落地（witness 为空或行未变）—— 这次自证不算数")
            ok = False

        # 坏样本 ⑤：把表头 `复活条件` 改名 ⇒ 须报【缺列】，⛔ 不许按位置退回读别的格子
        bad2 = list(good_lines)
        hdr_ln = next(k for k, ln in enumerate(bad2)
                      if ln.strip().startswith("|") and REVIVAL_COL_NAME in ln
                      and "判据（逐字）" in ln)
        bad2[hdr_ln] = bad2[hdr_ln].replace(REVIVAL_COL_NAME, "为假条件")
        b2_ok, b2_det = check_revival(bad2)
        if (not b2_ok) and "没有" in b2_det:
            print(f"  ✓ §2.6 闸 · 表头改名 → FAIL（缺列，未退回按位置）：{b2_det[:70]}")
        else:
            print(f"  ✗ §2.6 闸 · 表头改名未被拦（或拦成了别的原因）：ok={b2_ok} {b2_det[:90]}")
            ok = False
    except Exception as e:          # 自证本身炸了 ⇒ 也必须红，⛔ 不许静默跳过
        print(f"  ✗ §2.6 闸自证异常：{type(e).__name__}: {e}")
        ok = False

    print()
    print("自证结果：" + ("PASS —— 三个坏样本全部显式报错 · §2.6 闸两向均自证"
                         if ok else "FAIL —— 有坏样本溜过去了"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
