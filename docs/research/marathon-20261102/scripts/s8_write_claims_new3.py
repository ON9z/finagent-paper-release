# -*- coding: utf-8 -*-
r"""写 `CLAIMS-NEW3.csv`（C188 起）—— tc1095「语料腿」的可识别性与 R1 规则的假阳性率。

⛔ 不碰 `CLAIMS-EVIDENCE.csv`。

写盘前的断言（任一不过 ⇒ rc=4，⛔ 不写）：
  D1 账本行数 == 187 且 max id == C187（现读）
  D2 **先查 staging 的 max**（team-lead 2026-11-02 提醒：`max+1` 断言只看账本，
     看不见别的 staging 预约）⇒ 新 id 必须 > max(账本, 全部 staging 文件)
  D3 列集合与账本逐字相同（列名是 `source_file:line`，含冒号 ⇒ 不能当关键字参数）
  D4 每句以 `.` 结尾
  D5 每个数字都必须被 `s7_seed_vs_corpus_power.py` 的输出印出来
     （⚠ 子串级：能抓「根本没印」，⛔ 抓不到「印了但换了四舍五入」）

rc: 0 写出并复读一致 · 2 缺前置 · 4 断言不过
"""
from __future__ import annotations

import csv
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
HERE = REPO / "docs/research/marathon-20261102"
LEDGER = REPO / "docs/llm-lifecycle-paper-20261029/CLAIMS-EVIDENCE.csv"
OUT = HERE / "CLAIMS-NEW3.csv"
OUT_TXT = HERE / "scripts/s7_seed_vs_corpus_power.out.txt"

BAD: list[str] = []


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<46} 期望 {exp!r:>14} · 复算 {got!r:>14}")
    if not ok:
        BAD.append(label)


def row(**kw) -> dict:
    return {
        "claim_id": kw["claim_id"],
        "section": kw["section"],
        "claim_text": kw["claim_text"],
        "kind": kw["kind"],
        "source_file:line": kw["source_file"],
        "source_cmd": kw["source_cmd"],
        "verified": kw["verified"],
        "status": kw["status"],
    }


_CMD = "python -X utf8 docs/research/marathon-20261102/scripts/s7_seed_vs_corpus_power.py"

_ROWS = [
    dict(
        claim_id="C188",
        section="§5.12",
        claim_text=(
            "On the tc1095 face the corpus-version effect is not identifiable at the current design: "
            "with an item-level exact McNemar test over the 1095 shared items, the pure-corpus pair from "
            "v5n3 to v6n3 gives 16 items up and 27 down (net -11 items, -1.00 point, exact two-sided "
            "p = 0.126), while the two pure-seed pairs that share an identical corpus give 31 up and 2 "
            "down (net +29, p = 1.31e-07) and 9 up and 19 down (net -10, p = 0.0872), so the two seed "
            "draws alone span 39 items of net movement, from -10 to +29, while the corpus change moves "
            "the net by 11; the 95 percent "
            "Wald interval for the corpus effect runs from -2.18 to +0.17 points, which contains zero but "
            "also admits a -2.18 point effect, so this is absence of information rather than evidence of "
            "no effect; at the observed discordance rate and asymmetry, 80 percent power at 0.05 would "
            "require about 3054 items, 2.79 times the present ruler, and that figure is a lower bound "
            "because it assumes item independence and a fixed seed; on the same ruler the "
            "student-versus-teacher question is over-powered rather than under-powered, with c = 48 for "
            "v6n3 so that p_min = 7.1e-15, and the remaining headroom therefore lies in the comparison "
            "design rather than in n."
        ),
        kind="measured",
        source_file="docs/research/marathon-20261102/scripts/s7_seed_vs_corpus_power.py:196",
        source_cmd=_CMD,
        verified="true",
        status=(
            "active — rc=0 on 2026-11-02; the three (up, down) pairs are recomputed from the five "
            "evaluation artifacts and asserted equal to the pairs printed by "
            "_land_v6n3_20261101.py (31,2)/(9,19)/(16,27); p values are exact two-sided McNemar "
            "(2*P(X<=min(b,c)), X~Bin(b+c,1/2)); the interval is the Wald paired-proportion form "
            "(b-c)/N +- 1.96*sqrt(b+c)/N; N_req is the McNemar/Connor formula at pi=(b+c)/N and "
            "psi=|b-c|/N. Negative controls: McNemar(31,2)<0.05, McNemar(0,0)=1, McNemar(10,10)=1, "
            "N_req(0.5,0.1)=392, symmetry p(b,c)=p(c,b). Scope: item independence is assumed and is "
            "anti-conservative for p and optimistic for N_req, so both readings move in the direction "
            "that strengthens the conclusion."
        ),
    ),
    dict(
        claim_id="C189",
        section="§5.12",
        claim_text=(
            "The pre-registered rule that was used to declare the corpus effect measurable has no "
            "alpha: it declares the effect measurable when the corpus pair's flip count exceeds the "
            "larger of the two seed-pair flip counts, and the three observed counts are 43, 33 and 28, "
            "so the rule fired; under the null that the corpus has no effect the three comparisons are "
            "exchangeable, hence the probability that the pre-designated one is the largest is exactly "
            "1/3, which is the rule's false-positive rate and does not shrink with sample size, so the "
            "verdict rests on a one-in-three event rather than on a test at 0.05; the same rule would "
            "have fired for either seed pair with the same probability, so a single observed ordering "
            "cannot separate a corpus effect from training noise."
        ),
        kind="measured",
        source_file="docs/research/marathon-20261102/scripts/s7_seed_vs_corpus_power.py:243",
        source_cmd=_CMD,
        verified="true",
        status=(
            "active — rc=0 on 2026-11-02; the three flip counts 43/33/28 are printed and equal "
            "16+27, 31+2 and 9+19 from the same run; the 1/3 figure is exact under exchangeability and "
            "is asserted as (1/3)*3 = 1. Boundary: exchangeability is a property of the stated null and "
            "the three comparisons share legs (v6 and v6n3), so they are not independent — the 1/3 uses "
            "only symmetry and does not require independence, but it does require the null itself."
        ),
    ),
]

ROWS = [row(**r) for r in _ROWS]


def main() -> int:
    for p in (LEDGER, OUT_TXT):
        if not p.exists():
            print(f"[FATAL] 缺前置 {p}")
            return 2

    with LEDGER.open(encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        cols = rd.fieldnames
        ledger = list(rd)
    print(f"账本：{len(ledger)} 行 · max id = {ledger[-1]['claim_id']}")
    want("D1 账本行数 == 187", len(ledger), 187)
    want("D1 max id == C187", ledger[-1]["claim_id"], "C187")

    # D2 —— 先查 staging，再定 id
    staged, files = [], []
    for p in sorted(HERE.glob("CLAIMS-*.csv")):
        # ⛔ 自己的产出⼀不参与「别人已预约」的扫描 —— 否则第二次运行会把 C188/C189 当成
        #    外来预约，逼着自己顺延到 C190（生成物落进自己的扫描范围 ⇒ 自我阻断）。
        if p.resolve() == OUT.resolve():
            continue
        files.append(f"{p.name}={p.stat().st_size}B")
        with p.open(encoding="utf-8", newline="") as f:
            staged += [r["claim_id"] for r in csv.DictReader(f)]
    print(f"staging：{files} · ids={staged}")
    mx = max(int(x[1:]) for x in [ledger[-1]["claim_id"]] + staged)
    print(f"max(账本, staging) = C{mx}")
    new_ids = [r["claim_id"] for r in ROWS]
    want("D2 新 id == max(账本,staging)+1 起", new_ids,
         [f"C{mx + 1}", f"C{mx + 2}"])
    want("D2 与账本 + 全部 staging 无碰撞",
         sorted(({r["claim_id"] for r in ledger} | set(staged)) & set(new_ids)), [])

    want("D3 列集合逐字相同", list(ROWS[0].keys()), list(cols))
    want("D4 每句以 '.' 结尾", [r["claim_text"].endswith(".") for r in ROWS], [True, True])

    out_txt = OUT_TXT.read_text(encoding="utf-8")
    missing = []
    for r in ROWS:
        for tok in sorted(set(re.findall(r"\d+(?:\.\d+)?", r["claim_text"]))):
            if tok not in out_txt:
                missing.append((r["claim_id"], tok))
    print(f"  D5 未在输出里出现的数字：{missing if missing else '无'}")
    want("D5 每个数字都被 s7 的输出印出", missing, [])

    if BAD:
        print("\nFAIL: " + ", ".join(BAD))
        return 4

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(ROWS)
    with OUT.open(encoding="utf-8", newline="") as f:
        back = list(csv.DictReader(f))
    want("复读行数 == 2", len(back), 2)
    want("复读 id 顺序", [r["claim_id"] for r in back], new_ids)
    want("复读 claim_text 逐字相同", [r["claim_text"] for r in back],
         [r["claim_text"] for r in ROWS])
    print(f"\n写出 → {OUT}  （{OUT.stat().st_size} 字节）")
    print("PASS" if not BAD else "FAIL: " + ", ".join(BAD))
    return 0 if not BAD else 4


if __name__ == "__main__":
    sys.exit(main())
