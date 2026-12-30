# -*- coding: utf-8 -*-
"""Z146 · 把论文 §9 附录 A 的 **#23「成本 5.9× / 6.3×」** 从「转述」改成**实测 + 口径订正**，
并把表下的「实测 13 / 转述 15」**按表自己重算**（⛔ 不手改那两个数）。

## 为什么
`COST-TOTAL-TOKENS-20261103.md`（本仓、今日、零 API）已经量出：那些 5.4×–6.3× 的分子分母
**只含 completion token**；把每次调用都要付的**题面**加回去，总计费倍率是 **1.26× / 1.38×**。
⇒ 附录 A 里那行仍写着「转述」+ 旧数，**投稿前会被当成最终结论引用**。

## 数字来源（准则 32）
新行里的 5.40 / 6.33 / 1.26 / 1.38 **从 `COST-TOTAL-TOKENS-20261103.md` 的表格行里正则读出来**，
⛔ 本件不手写任何一个。表下的「实测 N / 转述 M」由**扫描本表状态列**得出（⛔ 不沿用旧数字）。

## 闸
① 目标行锚点恰好 1 处；表下汇总行锚点恰好 1 处。
② 状态列分类必须**闭合**：实测 + 转述 == 行数（28），否则不写。
③ 改后重算必须与写入的文字一致（数就是那一份）。
④ 孤立 LF 不增加；写入走 tmp + `os.replace`。
"""
from __future__ import annotations
import os, pathlib, re, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
DOCS = REPO / "docs" / "research" / "marathon-20261103"
PAPER = DOCS / "PAPER-SKELETON-20261103.md"
COST = DOCS / "COST-TOTAL-TOKENS-20261103.md"

ROW_OLD_HEAD = "| 23 | 成本 **5.9× / 6.3×** |"
SUM_ANCHOR = ("⚠ **本表加总（逐行数出，⛔ 不是估计）：28 行 = 实测 13 + 转述 15**（13+15=28）。")


def cost_numbers() -> tuple[str, str, str, str]:
    t = COST.read_bytes().decode("utf-8")
    def grab(tag: str) -> list[str]:
        # ⚠ 只认**表格行**（以 `| ` 开头）。正文段落里也会出现「仅 completion」四个字，
        #   而它带着别的倍率 —— 用 `in ln` 会抓到那一行（本件第一版就是这么错的）。
        for ln in t.replace("\r\n", "\n").split("\n"):
            if ln.startswith("| ") and tag in ln:
                return re.findall(r"\*\*(\d+\.\d+)×\*\*", ln)
        raise SystemExit("⛔ 成本件里找不到 `%s` 那一行" % tag)
    a = grab("仅 completion")
    b = grab("总计费")
    if len(a) != 2 or len(b) != 2:
        raise SystemExit("⛔ 成本件表格行里倍率个数不是 2：%r %r" % (a, b))
    return a[0], a[1], b[0], b[1]


def classify(lines: list[str]) -> tuple[list[str], list[str]]:
    """扫**附录 A 那一张表**的行，按状态列分类。⛔ 不读旧汇总数字。

    ⚠ 范围必须**夹在表头与汇总行之间** —— 全文还有别的 9 列以上的表，
      只按 `^| N |` 匹配会把它们一起算进来（本件第二版就是这么错的：扫出 55 条「转述」）。
    """
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    if len(hdr) != 1:
        raise SystemExit("⛔ 附录 A 表头命中 %d 次 ≠ 1" % len(hdr))
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(end) != 1:
        raise SystemExit("⛔ 附录 A 汇总行命中 %d 次 ≠ 1" % len(end))
    measured, relay = [], []
    for ln in lines[hdr[0]:end[0]]:
        m = re.match(r"^\| (\d+) \|", ln)
        if not m:
            continue
        cells = ln.split("|")
        if len(cells) < 9:
            continue
        status = cells[8]
        (measured if "实测" in status else relay).append(m.group(1))
    return measured, relay


def main() -> int:
    c1, c2, t1, t2 = cost_numbers()
    print("成本件读出：仅 completion %s× / %s× · 总计费 %s× / %s×" % (c1, c2, t1, t2))

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")

    idx = [i for i, ln in enumerate(lines) if ln.startswith(ROW_OLD_HEAD)]
    if len(idx) != 1:                                                        # ── 闸①
        print("⛔ 闸① 目标行命中 %d 次 ≠ 1" % len(idx)); return 2
    i = idx[0]
    new_row = ("| 23 | 成本 **%s× / %s×**（**仅 completion**）· 加上题面后 **%s× / %s×** | 比值 |"
               " `COST-TOTAL-TOKENS-20261103.md` 表 1（`repro/_z72_total_cost_20261103.py`） | 答对数 / 题 |"
               " 见该件表 1 第 3 列 | ✅ 只读复算 | **实测（口径已订正，见下方 23 注）** |"
               % (c1, c2, t1, t2))
    lines[i] = new_row

    si = [k for k, ln in enumerate(lines) if ln == SUM_ANCHOR]
    if len(si) != 1:                                                         # ── 闸①
        print("⛔ 闸① 汇总行命中 %d 次 ≠ 1" % len(si)); return 2
    s = si[0]
    measured, relay = classify(lines)
    n = len(measured) + len(relay)
    if n != 28 or len(measured) + len(relay) != 28:                          # ── 闸②
        print("⛔ 闸② 分类未闭合：实测 %d + 转述 %d = %d ≠ 28" % (len(measured), len(relay), n)); return 2

    lines[s] = ("⚠ **本表加总（由本件扫描状态列现算，⛔ 不沿用旧数字）：%d 行 = 实测 %d + 转述 %d**"
                "（%d+%d=%d）。" % (n, len(measured), len(relay),
                                   len(measured), len(relay), n))
    # 紧跟下面那三行 bullet 也按现算重写（否则它们与上一行打架）
    lines[s + 1] = ("- **实测 %d 行**（%s）可直接进稿；⚠ 其中 **#15 只有「计数」是实测，文字版本未核**。"
                    % (len(measured), " · ".join(measured)))
    lines[s + 2] = ("- **转述 %d 行**（%s）在投稿前必须逐条重跑，或改写成「转引自 X、未复算」。"
                    % (len(relay), " · ".join(relay)))

    # 「23 注」：把口径订正的**为什么**写在表下（⛔ 不改 #23 以外任何一行历史字）
    note_anchor_idx = [k for k, ln in enumerate(lines) if ln.startswith("- ⚠ #8/#9/#10/#17 我**读了表但没重算**")]
    if len(note_anchor_idx) != 1:
        print("⛔ 闸① 注释锚点命中 %d 次 ≠ 1" % len(note_anchor_idx)); return 2
    na = note_anchor_idx[0]
    if not any("23 注" in x for x in lines[na:na + 6]):
        lines.insert(na + 1,
                     "- **23 注（2026-11-03 16:1x）**：旧行写「5.9× / 6.3×」，那是 **completion-only** 的"
                     "分子分母；同一条测量的**总计费**（题面 + 输出）是 %s× / %s× —— 因为题面占老师成本的"
                     "82.4%%、学生 96.2%%，而**题面两边是同一段文本**（只分词器不同）。"
                     "⛔ 但「总 token 少」⛔ 不等于「总花费少」（两侧分词器与单价不同）⇒ 该行 ⛔ 不许当金额引用。"
                     % (t1, t2))

    out = "\r\n".join(lines)
    measured2, relay2 = classify(lines)                                      # ── 闸③
    if (len(measured2), len(relay2)) != (len(measured), len(relay)):
        print("⛔ 闸③ 重算分类与写入不一致"); return 2
    lone0 = t.count("\n") - t.count("\r\n")
    lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(out.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ 附录 A 已更新：%d → %d B · 实测 %d + 转述 %d = %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay), n))
    print("  实测：%s" % " · ".join(measured))
    print("  转述：%s" % " · ".join(relay))
    return 0


if __name__ == "__main__":
    sys.exit(main())
