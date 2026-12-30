# -*- coding: utf-8 -*-
r"""写 `CLAIMS-NEW2.csv`（C186 起）—— 面 #6 的两行。

⛔ 不碰 `CLAIMS-EVIDENCE.csv`（权威账本，只读）；本件只产出**暂存件**，由主会话审核后并入。

写盘前的断言（任一不过 ⇒ rc=4，⛔ 不写）：
  D1 账本行数 == 185 且 max id == C185（现读，⛔ 不搬上轮的数）
  D2 新 id == [max+1, max+2] 且与账本/`CLAIMS-NEW.csv` 均无碰撞
  D3 列集合与账本**逐字相同**
  D4 每句 claim_text 以 `.` 结尾（ID-NAMESPACE 规则 3 的同一要求）

规则 5 的自检（team-lead 2026-11-02 订正）：
  D5 **每个数字都必须被它引用的那条命令印出来** —— 从 claim_text 里抽出数字，
     逐个在 `s5_face6_join.out.txt` 里找。⚠ 这是**子串级**检查：它能抓「根本没印」
     （C182 那种 4 位小数不在输出里），⛔ 抓不到「印了但按另一种四舍五入」。
     抓不到的写进 `status` 交代来源，并在本文件里逐条列出。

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
NEW1 = HERE / "CLAIMS-NEW.csv"
OUT = HERE / "CLAIMS-NEW2.csv"
OUT_TXT = HERE / "scripts/s5_face6_join.out.txt"

BAD: list[str] = []


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<44} 期望 {exp!r:>14} · 复算 {got!r:>14}")
    if not ok:
        BAD.append(label)


def row(**kw) -> dict:
    """列名 `source_file:line` 含冒号 ⇒ 不能当关键字参数，这里显式按账本列序重组。"""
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


_ROWS = [
    dict(
        claim_id="C186",
        section="§4.6",
        claim_text=(
            "The two opposing verdicts on the inference/decoding face are a caliber difference rather "
            "than an error: the guard asks whether two accuracy numbers may be placed side by side and "
            "requires the identical (max_new_tokens, decoding, provider) triple over all 136 ruler-run "
            "files, failing closed on the 29 that carry no such fields, while the judge asks only whether "
            "max_new_tokens is at least k_sat=48 and fails open, so its denominator is the 107 files that "
            "carry the field, with the 29 field-less files recorded as UNJUDGED and 4 ladder probes "
            "excluded; a per-file join shows that 0 files are judged bad by both, that the 29 UNJUDGED "
            "files are the same 29 files the guard calls missing (compared by name, not by count), that "
            "107 plus 29 equals 136, and that the only remaining guard-red judge-green files are the 3 "
            "whose max_new_tokens is 4096, which the judge passes because 4096 is at least 48 and the "
            "guard rejects because 4096 is not 256, so neither predicate is violated and the two totals "
            "must not be subtracted."
        ),
        kind="measured",
        source_file="docs/research/marathon-20261102/scripts/s5_face6_join.py:161",
        source_cmd="python -X utf8 docs/research/marathon-20261102/scripts/s5_face6_join.py",
        verified="true",
        status=(
            "active — rc=0 on 2026-11-02; output: guard 136 files / 29 missing / 5 triples (104 at 256, "
            "3 at 4096, 24 all-null, 4 deepseek, 1 qwen); judge k_sat=48 / 107 with field / 29 UNJUDGED / "
            "0 violations / 4 ladder rungs; set equality of the two 29-name lists asserted above, not "
            "eyeballed; the 3 guard-red judge-green files are s20261019_abl_v2_arms_v6_20261030.json, "
            "s20261019_posp_arms_v6_20261030.json and s20261019_ruler3_AN.json. The judge's printed "
            "artifact total 140 is NOT in this claim: it is 107 + 29 + 4, printed by the judge itself "
            "(`产物分母：阶梯 4 档 · 待审评测产物 140 份`), not by this row's command."
        ),
    ),
    dict(
        claim_id="C187",
        section="§4.6",
        claim_text=(
            "The decoding judge's verdict sentence covers more evidence than its denominator does: it "
            "prints `A3 生产预算 ≥ k_sat(48)：分母 107 份带字段 · 违规 0 · UNJUDGED 29 · 阶梯探针排除 4` "
            "and the very next line reads `判决：**绿** —— k_sat=48 已定，生产预算全部 ≥ 它`, so the "
            "universal quantifier covers 107 of 136 files while 29 of 136, or 21.3 percent, are "
            "explicitly unjudged; a minimal witness confirms the fail-open rule, because one judgeable "
            "artifact plus one field-less artifact still returns rc=0 with UNJUDGED 1, the verdict turns "
            "red only on an artifact below k_sat (rc=3) or on a denominator of zero (rc=2), and the "
            "script's own boundary line concedes that when UNJUDGED is greater than zero the probability "
            "that all pass is still unproven, so what is wrong is the sentence, not the predicate and not "
            "the 107 files it judged."
        ),
        kind="measured",
        source_file="docs/research/marathon-20261102/scripts/s5_face6_join.py:203",
        source_cmd="python -X utf8 docs/research/marathon-20261102/scripts/s5_face6_join.py",
        verified="true",
        status=(
            "active — rc=0 on 2026-11-02; the two quoted lines and the boundary line are printed by the "
            "judge's own run and captured verbatim in section 4 of the output; rc=0 / rc=3 / rc=2 are each "
            "produced by a negative control in section 3 and 4; 21.3 percent is 29/136 printed as `21.3%` "
            "by this row's command. ⚠ Scope: this kills the sentence `生产预算全部 ≥ 它`, not k_sat=48 and "
            "not the 107 readings; whether any of the 29 field-less artifacts ever entered an accuracy "
            "comparison is NOT checked here."
        ),
    ),
]

ROWS = [row(**r) for r in _ROWS]


def main() -> int:
    for p in (LEDGER, NEW1, OUT_TXT):
        if not p.exists():
            print(f"[FATAL] 缺前置 {p}")
            return 2

    with LEDGER.open(encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        cols = rd.fieldnames
        ledger = list(rd)
    print(f"账本：{len(ledger)} 行 · max id = {ledger[-1]['claim_id']}")

    want("D1 账本行数 == 185", len(ledger), 185)
    want("D1 max id == C185", ledger[-1]["claim_id"], "C185")

    mx = int(ledger[-1]["claim_id"][1:])
    new_ids = [r["claim_id"] for r in ROWS]
    want("D2 新 id == [C186, C187]", new_ids, [f"C{mx + 1}", f"C{mx + 2}"])

    existing = {r["claim_id"] for r in ledger}
    with NEW1.open(encoding="utf-8", newline="") as f:
        existing |= {r["claim_id"] for r in csv.DictReader(f)}
    want("D2 与账本 + CLAIMS-NEW 无碰撞", sorted(existing & set(new_ids)), [])

    want("D3 列集合逐字相同", list(ROWS[0].keys()), list(cols))
    want("D4 每句以 '.' 结尾", [r["claim_text"].endswith(".") for r in ROWS], [True, True])

    # D5 规则 5：每个数字都得被那条命令印出来
    out_txt = OUT_TXT.read_text(encoding="utf-8")
    missing = []
    for r in ROWS:
        for tok in sorted(set(re.findall(r"\d+(?:\.\d+)?", r["claim_text"]))):
            if tok not in out_txt:
                missing.append((r["claim_id"], tok))
    print(f"  D5 未在输出里出现的数字：{missing if missing else '无'}")
    want("D5 每个数字都被 s5 的输出印出", missing, [])
    print("      ⚠ 子串级检查：能抓「根本没印」，⛔ 抓不到「印了但换了四舍五入」。")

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
