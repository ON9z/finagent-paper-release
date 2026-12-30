# -*- coding: utf-8 -*-
r"""把本轮 4 条主张写成 `CLAIMS-NEW.csv`（⛔ 不并入 `CLAIMS-EVIDENCE.csv`）。

规矩（`ID-NAMESPACE.md`）：
  · 规则 3：`claim_text` 必须是**完整句子**，⛔ 不许截断。
  · 规则 4：**写之前**断言 `new_id == max_existing + 1`；本件从 CSV **现读** max，⛔ 不从文档抄。
  · 规则 5：`verified` 描述**证据**，不描述指针。本件 4 行都亲手跑过、且输出里带着句子里的数 ⇒ `true`。
  · 规则 6：`source_cmd` 必须点名一个**跑得动**它的解释器。本件 4 个脚本只 import 标准库，
    仓默认 `python` = 3.14.6 即可 ⇒ 逐条写 `python -X utf8`。

⛔ 本件**不写**生产账本；输出只在 `docs/research/marathon-20261102/CLAIMS-NEW.csv`。
"""
from __future__ import annotations

import csv
import pathlib
import sys

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
SRC = REPO / "docs/llm-lifecycle-paper-20261029/CLAIMS-EVIDENCE.csv"
DST = REPO / "docs/research/marathon-20261102/CLAIMS-NEW.csv"
BASE = "docs/research/marathon-20261102/scripts/"

ROWS = [
    {
        "section": "§4.6",
        "claim_text": (
            "On the four-arm evaluation face, rc=2 does not mean the whole verdict is undecided: "
            "11 of the 24 seed-by-arm cells are on disk, the pooled strict scores over the 48-item ruler are "
            "0.9583 / 0.7188 / 0.8542 / 0.8542, and both complete seeds have T below zero (-0.1134 and -0.1196), "
            "so the same_dir conjunct of the WIN branch is already false and no filling of the 13 missing cells "
            "can change it, because T is computed per seed and adding seeds only adds conjuncts; the 13 cells "
            "can therefore only move the reverse branch, which requires all six seeds to point the same way, "
            "and the verdict is read from the module's own loaders with the contrast vector taken from the "
            "producing script rather than from the frozen constant."
        ),
        "kind": "measured",
        "src": BASE + "s1_face7_partial.py:103",
        "cmd": "python -X utf8 " + BASE + "s1_face7_partial.py",
        "status": (
            "active — rc=0 on 2026-11-02; output: 24 cells, 11 present, complete seeds [20261015, 20261016], "
            "pooled 0.9583/0.7188/0.8542/0.8542, T=-0.1134/-0.1196, same_dir=False; two negative controls: "
            "a synthetic peak on the same two seeds returns same_dir=True, and on six seeds returns win=True "
            "(p_trend=0.0417, p_cluster=0.00049). NOT a pre-registered verdict: 2 of 6 seeds, and they are the "
            "first two run rather than a random sample."
        ),
    },
    {
        "section": "§4.6",
        "claim_text": (
            "The sixteen-face audit keeps two judge inventories that are not nested: A5 names five judge files "
            "across five faces (four distinct files) while the only runner executes four faces and four distinct "
            "files, so _serving_guard_readout_20261031.py is named but never run (the runner prints 'artifact: -' "
            "for that face) and _lifecycle_judge_decode_20261022.py is run but not named; the counter moved from "
            "none=9/partial=2/named=4 to none=8/partial=3/named=5 after an A5 edit at 2026-11-01 21:32:38, which "
            "is later than the 17:59:53 matrix snapshot, while the counting script is unchanged since 2026-10-29; "
            "and one of the five 'present' faces, design, has an empty judge_files list, so 'present' there is "
            "text rather than a file."
        ),
        "kind": "measured",
        "src": BASE + "s2_named_vs_run.py:134",
        "cmd": "python -X utf8 " + BASE + "s2_named_vs_run.py",
        "status": (
            "active — rc=0 on 2026-11-02; output: today's summary none=8 partial=3 present=5 named=5 against the "
            "matrix text none=9 partial=2 named=4; set difference named-minus-run = "
            "{_serving_guard_readout_20261031.py}, run-minus-named = {_lifecycle_judge_decode_20261022.py}; the "
            "runner's own SUMMARY line reads 'faces 16 | with-artifact 4 | artifact runs 5 | OK 2 | RED 1 | "
            "UNDECIDABLE 2 | SKIPPED 0 | key-miss 0'."
        ),
    },
    {
        "section": "§4.1",
        "claim_text": (
            "The three face-status scales are not refinements of one another: census-measured and "
            "matrix-recomputed intersect in only 4 of 16 faces, the census holds one face the matrix calls "
            "reprinted (continual learning) while the matrix holds nine that the census does not call measured, "
            "and REAL-N is a strict subset of recomputed (4 of 4) rather than a peer, so no two of the three "
            "counts may be subtracted; the matrix's published 12/3/0 is the fifteen-face T15 denominator, and "
            "over all sixteen rows the same table counts 13/3/0 because deployment is the extra row."
        ),
        "kind": "measured",
        "src": BASE + "s3_scale_reconciliation.py:196",
        "cmd": "python -X utf8 " + BASE + "s3_scale_reconciliation.py",
        "status": (
            "active — rc=0 on 2026-11-02; output: census 5/7/1/2/1 = 16, matrix T15 12/3/0 vs all-16 13/3/0, "
            "marathon 4/9/2/1; intersections 4 (both good) and 6 (same sign including both bad); "
            "REAL-N minus recomputed is empty while recomputed minus REAL-N has 9 faces. The first draft of the "
            "hypothesis said any two scales are mutually non-nested; the REAL-N subset relation refuted it and "
            "the script keeps that correction in its docstring."
        ),
    },
    {
        "section": "§4.6",
        "claim_text": (
            "A falsification attempt on the claim that zero of sixteen faces sit on an automatic path finds no "
            "counterexample: 398 scheduled tasks (157 with actions), one level of .bat and .ps1 indirection "
            "through 21 files, the user-level hook file and 2,321 repository source and configuration files "
            "contain no invocation of any of the six face judges, and the nearest candidate, "
            "curriculum_daily.bat, fails on two independent grounds - it appears in no scheduled task's action, "
            "and its target gates the work ledger rather than the model's evaluation curriculum; the scope of "
            "this negative result is one level of indirection and excludes remote CI, other machines and other "
            "users' schedulers."
        ),
        "kind": "measured",
        "src": BASE + "s4_automatic_path_falsify.py:79",
        "cmd": "python -X utf8 " + BASE + "s4_automatic_path_falsify.py",
        "status": (
            "active — rc=0 on 2026-11-02; output: scheduled tasks 398 rows / 157 with an action / 0 hits; one-level "
            "indirection 21 files / 0 hits; user settings.json 3006 bytes / 0 hits; repo scan 2321 files / 10 "
            "mentioning a judge, all manual. Two instrument defects found while building it and kept in the "
            "docstring: 'schtasks /fo CSV' has no action column (so a grep there returns a false zero) and the "
            "verbose dump is GBK. Control: the scanner does hit known scheduled scripts (optimize_db, auto_run)."
        ),
    },
]


def main() -> int:
    if not SRC.exists():
        print(f"[FATAL] 缺 {SRC}")
        return 2
    with SRC.open(encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        header = rd.fieldnames
        rows = list(rd)
    ids = [r["claim_id"] for r in rows]
    mx = max(int(i[1:]) for i in ids)
    print(f"现有 {len(rows)} 行 · max id = C{mx} · 下一空位 = C{mx+1}")
    if len(rows) != 181 or mx != 181:
        print("[FATAL] 账本行数/最大 id 与 ID-NAMESPACE 声明的不符 ⇒ ⛔ 不猜，先核")
        return 2

    out = []
    for k, r in enumerate(ROWS, start=mx + 1):
        row = {"claim_id": f"C{k}", "section": r["section"], "claim_text": r["claim_text"],
               "kind": r["kind"], "source_file:line": r["src"], "source_cmd": r["cmd"],
               "verified": "true", "status": r["status"]}
        out.append(row)

    # ⭐ 规则 4 的硬断言：new ids == max+1 …（写盘**之前**）
    new_ids = [r["claim_id"] for r in out]
    expect = [f"C{k}" for k in range(mx + 1, mx + 1 + len(out))]
    assert new_ids == expect, (new_ids, expect)
    assert not (set(new_ids) & set(ids)), "新 id 与既有 id 撞号"
    assert all(set(r) == set(header) for r in out), "列集与账本不一致"
    assert all(r["claim_text"].strip().endswith(".") for r in out), "主张必须是完整句子"

    with DST.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(out)
    print(f"写出 {DST.relative_to(REPO)} · {len(out)} 行 · ids {new_ids[0]}..{new_ids[-1]}")

    # 回读自证
    with DST.open(encoding="utf-8", newline="") as f:
        back = list(csv.DictReader(f))
    assert [r["claim_id"] for r in back] == expect
    assert all(r["verified"] == "true" for r in back)
    print("回读：ids/列/verified 全部相符 ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
