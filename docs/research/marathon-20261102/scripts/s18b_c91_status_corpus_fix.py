# -*- coding: utf-8 -*-
r"""S18b · C91 账本 status 的**第二次** append-only 订正（改语料归属，不改读数）

背景
----
`s18_c91_ledger_patch.py` 把 kind 从 cited 改成 measured 时，status 里点名的语料是
`magnet_corpus_v2/y_hard.jsonl`（sha16 6c6e4166004109df）—— 那是按**内容对齐**猜的替代件，
because 我第一版用 `find . -path "*arms_L0_rat*"` 得到空结果，就写下「该路径不在盘上」。
**实测：那是假阴性** —— `logs/tmp/_mc4/arms_L0_rat/` 是 Windows junction（→ D: 归档），
GNU `find` 默认不跟随 junction。该文件存在，sha256 与它自己 4 个 TRAIN_MANIFEST 记的
`corpus_sha256.y_hard.jsonl` **4/4 一致**。

本脚本只做一件事：在 status 里**前置**一段订正说明，原有全部文本（含 superseded 段与原 status）原样保留。
⛔ 不动 `claim_text` / `section` / `source_file:line` / `kind` / `verified` / `source_cmd`。
⭐ 读数（15/16 · 0/60）**未变**，所以不改任何判据格 —— 改的是「哪份语料」。

自检（任一失败 ⇒ rc=41，且不写盘）
  1. 改前 sha16 == 基线 4bcf6287e8d56199
  2. 只有第 92 行（index 91）变，其余 191 行逐字节相同
  3. 列数 8 → 8（本行无英文逗号/双引号入正文 ⇒ 无需重新加引号）
  4. CR 计数 0 → 0；行数 192 → 192
  5. 新增串必须真出现在**落盘后**的那一行里，且旧的 superseded 串仍在

用法：python -X utf8 docs/research/marathon-20261102/scripts/s18b_c91_status_corpus_fix.py
返回：0 = 已写 + 自检全绿；41 = 自检失败（未写）
"""
from __future__ import annotations

import hashlib
import shutil
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
LEDGER = REPO / "docs" / "llm-lifecycle-paper-20261029" / "CLAIMS-EVIDENCE.csv"
BACKUP = REPO / "logs" / "tmp" / "_mc4" / "_backup_pre_c91recount_20261102" / "CLAIMS-EVIDENCE.pre-s18b.csv"

BASELINE_SHA16 = "4bcf6287e8d56199"
ROW_IDX = 91  # 0-based ⇒ 第 92 行

ANCHOR = "superseded(改于 2026-11-02 03:29:42) 原为转述引用"

ARMS_SHA256 = "7f21a3691d9666da7b5c0fba6250e697980b798992f574bbc4843e8a827f9095"

PREFIX_TMPL = (
    "订正(改于 {ts}) 上一条 status 里点的语料 magnet_corpus_v2/y_hard.jsonl（sha16 6c6e4166004109df）"
    "是按【内容对齐】挑的替代件 · ⛔ 不是 §2.239 指名的原件 · 正文语料应为 "
    "arms_L0_rat/y_hard.jsonl sha256 " + ARMS_SHA256 +
    "（1212 行 · 160 字段字典 · 19 键名 · 逐名向量与 §2.239 一致）· 该字节已对它自己 4 个 TRAIN_MANIFEST"
    "（arms_L0_rat / _s2 / _s3 / _s4）记的 corpus_sha256.y_hard.jsonl 逐一核对 ⇒ 4/4 一致 · "
    "「该路径不在盘上」是我用 find 不遍历 Windows junction 造成的假阴性 · "
    "⭐ 读数未变：未见 15/16 · 全键题 0/60 ⇒ 本次只订正语料归属，不改判据格 · "
)


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def die(msg: str) -> int:
    print(f"⛔ {msg}")
    return 41


def main() -> int:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    raw = LEDGER.read_bytes()
    print(f"账本 {LEDGER.relative_to(REPO)} · {len(raw)} B · sha16 {sha16(raw)} · 时刻 {ts}")
    if sha16(raw) != BASELINE_SHA16:
        return die(f"改前 sha16 {sha16(raw)} ≠ 基线 {BASELINE_SHA16}（账本已被别的改动动过）⇒ 不写")

    text = raw.decode("utf-8")
    lines = text.split("\n")
    if len(lines) != 192:
        return die(f"行数 {len(lines)} ≠ 192 ⇒ 不写")

    old_line = lines[ROW_IDX]
    if not old_line.startswith("C91,"):
        return die(f"第 {ROW_IDX + 1} 行不是 C91（以 {old_line[:12]!r} 开头）⇒ 不写")
    if old_line.count(ANCHOR) != 1:
        return die(f"锚点串出现了 {old_line.count(ANCHOR)} 次（应为 1）⇒ 不写")
    if ARMS_SHA256[:16] in old_line:
        return die("这一行已经带 arms_L0_rat 的 sha16 ⇒ 本轮订正已做过，不重复写")

    prefix = PREFIX_TMPL.format(ts=ts)
    bad = [ch for ch in (',', '"', '\n', '\r') if ch in prefix]
    if bad:
        return die(f"新增文本含会破坏 CSV 分栏的字符 {bad} ⇒ 不写")

    new_line = old_line.replace(ANCHOR, prefix + ANCHOR, 1)
    new_lines = lines[:]
    new_lines[ROW_IDX] = new_line
    new_text = "\n".join(new_lines)
    new_raw = new_text.encode("utf-8")

    # ---- 自检（写盘前，对内存中的新内容）----
    if new_raw.decode("utf-8").split("\n")[ROW_IDX].count(prefix) != 1:
        return die("新行里找不到新增串")
    if new_raw.decode("utf-8").split("\n")[ROW_IDX].count(ANCHOR) != 1:
        return die("旧锚点串被破坏")
    changed = [i for i in range(192) if lines[i] != new_lines[i]]
    if changed != [ROW_IDX]:
        return die(f"变更行集合 {changed} ≠ [{ROW_IDX}]")
    old_cols = old_line.count(",")
    new_cols = new_line.count(",")
    if old_cols != new_cols:
        return die(f"逗号数 {old_cols} → {new_cols}（列数会变）")
    if raw.count(b"\r") != new_raw.count(b"\r"):
        return die("CR 计数变化")

    # ---- 备份 + 写盘 ----
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    if not BACKUP.exists():
        shutil.copy2(LEDGER, BACKUP)
        print(f"备份 {BACKUP.relative_to(REPO)} · sha16 {sha16(BACKUP.read_bytes())}")
    else:
        print(f"备份已存在（不覆盖） {BACKUP.relative_to(REPO)} · sha16 {sha16(BACKUP.read_bytes())}")

    LEDGER.write_bytes(new_raw)

    # ---- 写后复核：从盘上重读 ----
    after = LEDGER.read_bytes()
    after_line = after.decode("utf-8").split("\n")[ROW_IDX]
    checks = {
        "新增串在盘上": prefix in after_line,
        "旧 superseded 串仍在": after_line.count(ANCHOR) == 1,
        "arms_L0_rat sha16 在盘上": ARMS_SHA256[:16] in after_line,
        "claim_text 未动": after_line.split(",")[2] == old_line.split(",")[2],
        "列数 8": after_line.count(",") == old_cols,
        "CR 0": after.count(b"\r") == 0,
        "只有第 92 行变":
            [i for i in range(192)
             if after.decode("utf-8").split("\n")[i] != lines[i]] == [ROW_IDX],
    }
    print(f"\n写后 {len(after)} B · sha16 {sha16(after)}（{len(after) - len(raw):+d} B）")
    ok = True
    for k, v in checks.items():
        print(f"  {'✅' if v else '⛔'} {k}")
        ok &= bool(v)
    if not ok:
        return die("写后复核失败 —— 备份在 " + str(BACKUP))
    print("\n✅ 自检全绿")
    return 0


if __name__ == "__main__":
    sys.exit(main())
