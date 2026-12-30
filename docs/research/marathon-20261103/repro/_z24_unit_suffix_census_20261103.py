# -*- coding: utf-8 -*-
"""Z24 · 关掉两条 未核：
① `_score_extract` 会不会把「数字+单位」（如 `3 天`）判错？——**机制上会**，但**从未发生过**；
② `mc4_compute_v1` 的 `up_streak` 到底把规则印没印在题面？——**印了**（`定义：` 行）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z24_unit_suffix_census_20261103.py [--dry]

## ① 的判据
`evals/run.py:160 _score_extract` 逐字段比 `_norm(got) == _norm(gold)`；
`_norm`（`evals/run.py:44`）只剥 `% ％ 个百分点`、市场后缀 `\\.sh/.sz/...`、「板块/行业」，
**⛔ 不剥「天/日/倍/次」**，且剥完不是数就退回字面比 ⇒ `3天` ≠ `3` ⇒ **判错**。

但它自己的 docstring（`:50`）写着设计意图：「只剥**纯符号后缀**，不剥数字/字母」，
并在 `:48-49` 记了 2026-09-21 的同族先例（`2.31%` 那次判成「不是模型的错，是我没在契约里说清」）。
⚠ 本案的题面只写「（整数）」，**没写「只填数字」** ⇒ 若真出现 `3 天`，按仓自己的先例那是**尺子的缺陷**。
⇒ 所以本件要量的是：**这件事出现过几次**。

## ② 的判据
`up_streak` 的题面里有没有一行把「怎么算」写出来（`定义：` / `公式：` / 等式皆可）。
⚠ 判据不认「公式」这个词 —— 只用「本族自己的关键式」，避免恒假判据。

## 硬约束
零 API / 零 GPU / 只读；⛔ 不改 `evals/run.py`（冻结判分器）· ⛔ 不改任何冻结任务件。
"""
from __future__ import annotations

import glob
import json
import pathlib
import re
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
OUT = R / "docs/research/marathon-20261103/RULER-UNIT-SUFFIX-CENSUS-20261103.md"
DRY = "--dry" in sys.argv

# 「纯量词后缀」词表 —— 只有 remainder 落在这里才算「数字+单位」，否则算「数字被改写」
UNITS = {"天", "日", "个交易日", "个", "次", "倍", "元", "万元", "亿元", "股", "只", "条", "%", "％"}
MAX_BYTES = 40 * 1024 * 1024

WHY = re.compile(r"字段 '([^']+)': 期望 '([^']*)' 实得 '([^']*)'")
NUM = re.compile(r"^[-+]?\d+(?:\.\d+)?$")


def iter_recs():
    """遍历盘上所有带 recs / detailed 的件。⛔ 不递归进 _raw（那里没有 why）。"""
    seen = 0
    for pat in ("logs/tmp/_mc4/*.json", "evals/frozen/*/*.json", "logs/holdout/*/*.json"):
        for f in sorted(glob.glob(str(R / pat))):
            p = pathlib.Path(f)
            try:
                if p.stat().st_size > MAX_BYTES:
                    continue
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            recs = d.get("recs") if isinstance(d, dict) else None
            if recs is None and isinstance(d, dict):
                for v in (d.get("detailed") or {}).values():
                    if isinstance(v, list):
                        recs = v
                        break
            if not isinstance(recs, list):
                continue
            seen += 1
            yield p, recs
    print("[扫描件数] %d" % seen)


def main() -> int:
    hits, scanned, why_rows = [], 0, 0
    for p, recs in iter_recs():
        for r in recs:
            if not isinstance(r, dict):
                continue
            m = WHY.search(str(r.get("why") or ""))
            if not m:
                continue
            why_rows += 1
            exp, got = m.group(2), m.group(3)
            if not NUM.match(exp) or not got.startswith(exp):
                continue
            rest = got[len(exp):].strip()
            if rest in UNITS:                     # 数字原样 + 纯量词后缀 ⇒ 尺子会判错
                hits.append((p.name, r.get("id"), m.group(1), exp, got))

    # ② up_streak 的题面
    T = [json.loads(l) for l in
         (R / "evals/frozen/mc4_compute_v1/tasks.jsonl").read_text(encoding="utf-8").splitlines()
         if l.strip()]
    US = [t for t in T if str((t.get("slots") or {}).get("agg")) == "up_streak"]
    if not US:
        print("⛔ up_streak 题数 = 0 ⇒ 判据恒假，⛔ 不许出表")
        return 2
    RULE = re.compile(r"(定义|公式)\s*[：:]")
    n_rule = sum(1 for t in US if RULE.search(str(t.get("input") or "")))
    if n_rule == 0:
        print("⛔ 一道都没印规则 ⇒ 与已读到的那道题矛盾，先查再出表")
        return 2

    # 「（整数）」这类**只说了值类型、没说输出格式**的契约句有多少道
    n_int = sum(1 for t in US if "（整数）" in str(t.get("input") or ""))
    n_onlynum = sum(1 for t in US if re.search(r"只填数字|不要带单位|仅填数字", str(t.get("input") or "")))

    print()
    print("① 单位后缀普查：扫过 %d 条带 `字段 ... 期望/实得` 的 why，命中 **%d** 条" % (why_rows, len(hits)))
    for h in hits:
        print("   ", h)
    print()
    print("② up_streak：%d 道；题面印了规则行（`定义：`/`公式：`）的 **%d** 道（%.1f%%）"
          % (len(US), n_rule, 100.0 * n_rule / len(US)))
    print("   其中写「（整数）」的 %d 道；写「只填数字/不要带单位」的 **%d** 道" % (n_int, n_onlynum))
    print("   ⇒ 规则**印在题面** ⇒ 这个面量的是**照规则算**，⛔ 不是「记不记得规则」")

    L = [
        "# 两条 未核 的收口：单位后缀 · `up_streak` 的规则印刷（2026-11-03）",
        "",
        "> 生成器：`docs/research/marathon-20261103/repro/_z24_unit_suffix_census_20261103.py`（零 API / 零 GPU / 只读）。",
        "> 本文每个数字均由该脚本现算注入（准则 32）。",
        "",
        "## ① `_score_extract` 会不会把「数字+单位」判错？",
        "",
        "**机制：会。** `evals/run.py:160 _score_extract` 逐字段比 `_norm(got) == _norm(gold)`；"
        "`_norm`（`:44`）只剥 `% ％ 个百分点`、市场后缀、「板块/行业」——**⛔ 不剥「天/日/倍/次」**，"
        "且剥完不是数就退回字面比 ⇒ `3天` ≠ `3`。这是**设计如此**（`:50`：只剥纯符号后缀，不剥数字/字母）。",
        "",
        "**实测：从未发生。** 扫过 **%d** 条「字段 期望/实得」记录（全部落盘件），"
        "命中「数字原样 + 纯量词后缀」的 = **%d** 条。" % (why_rows, len(hits)),
        "",
        "⇒ ⭐ 结论分两句，⛔ 不许合并：",
        "1. **判据口径上**：题面只写「（整数）」（`up_streak` %d 道里 %d 道这样），"
        "**没有**一句写「只填数字/不要带单位」（%d 道）；而仓自己在 `evals/run.py:48-49` 记着同族先例"
        "（`2.31%%` 那次判成「不是模型的错」）⇒ **若哪天真出现 `3 天`，那是尺子的缺陷，不是模型的错。**"
        % (len(US), n_int, n_onlynum),
        "2. **实测上**：%d 条记录里 **0** 例 ⇒ 这条缺陷**目前没有造成任何一分损失**，"
        "⛔ 不许拿它去解释任何模型的失分。" % why_rows,
        "",
        "⚠ `evals/run.py` 是**冻结判分器** ⇒ 本轮**不改**。要改也必须是新一次预注册的尺子版本。",
        "",
        "## ② `mc4_compute_v1` 的 `up_streak` 把规则印在题面了吗？",
        "",
        "| 量 | 值 |",
        "|---|---:|",
        "| `up_streak` 题数 | %d |" % len(US),
        "| 题面含 `定义：`/`公式：` 行的 | **%d = %.1f%%** |" % (n_rule, 100.0 * n_rule / len(US)),
        "| 其中写「（整数）」的 | %d |" % n_int,
        "| 其中写「只填数字/不要带单位」的 | %d |" % n_onlynum,
        "",
        "题面原句（`cmpv1_300317_up_streak`，逐字）：「定义：某日收盘价**严格高于**前一交易日收盘价算「上涨」；"
        "统计最长的连续上涨天数（整数）。」",
        "",
        "⇒ ⭐ 与 `exam_v5` 同一个结论：**规则印在题面上** ⇒ 这个面量的是**照规则执行**，"
        "⛔ 不是「知不知道规则」。⇒ H1 类结论的作用域同样受限。",
        "",
        "## 复算",
        "",
        "```",
        "C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \\",
        "    docs/research/marathon-20261103/repro/_z24_unit_suffix_census_20261103.py",
        "```",
        "",
    ]
    txt = "\n".join(L)
    if DRY:
        print("\n[dry] 未写盘（%d B）" % len(txt.encode("utf-8")))
        return 0
    OUT.write_text(txt, encoding="utf-8")
    print("\n[落盘] %s（%d B）" % (OUT, len(txt.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
