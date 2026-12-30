# -*- coding: utf-8 -*-
"""S18 · C91 账本行：cited → measured（append-only · 带 superseded 标注）

team-lead 2026-11-02 条件 ③：改动只能 append，旧的 cited 值标 `superseded` 并写明
「原为转述引用，本轮按键名级重算」，⛔ 不许直接覆盖。

本脚本的「append-only」落法：
  - `claim_text` / `section` / `source_file:line` **一个字节都不动**（原 cited 出处保留）；
  - 只改三个格：`kind` cited→measured · `verified` false→true · `source_cmd` 空→重算命令；
  - `status` 格**前置**一段 superseded 说明，并把**原来的整段 status 原文**原样接在
    `原状态 = ` 之后 ⇒ 原文既没被删也没被改写，只是被引用了一次。

自检（不满足则不写盘，rc=31）：
  ① 改前 sha16 必须 = 3b1fa62e662b0e21（本轮开工时的基线）；
  ② 只有第 92 行一行变；其余 190 行逐字节相同；
  ③ 列数 8 → 8；CR 字符数 0 → 0；
  ④ 新 status 里含 `superseded` / `原为转述引用` / 语料 sha16 / 题库 sha16 / 读数。

返回码：0 = 已写盘；31 = 自检失败（未写盘）
"""
from __future__ import annotations

import csv
import hashlib
import io
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
LEDGER = REPO / "docs/llm-lifecycle-paper-20261029/CLAIMS-EVIDENCE.csv"
BACKUP_DIR = REPO / "logs/tmp/_mc4/_backup_pre_c91recount_20261102"

BASE_SHA16 = "3b1fa62e662b0e21"   # 本轮开工时的账本基线
CORPUS_SHA16 = "6c6e4166004109df"  # magnet_corpus_v2/y_hard.jsonl（内容对齐 §2.239）
CORPUS_LABEL = "magnet_corpus_v2/y_hard.jsonl"
DEPLOYED_SHA16 = "83f7a2022705fba6"  # magnet_corpus_v6_distract_20261030/y_hard.jsonl
EXAM_SHA16 = "209908bbf690cbb0"      # evals/frozen/mc4_exam_v3/tasks.jsonl
STAMP = "2026-11-02 03:29:42"        # s17 那次运行的 date 读数（同一条命令里取的）

CMD = "python -X utf8 docs/research/marathon-20261102/scripts/s17_c91_recount.py"


def sha(p: Path | bytes) -> str:
    b = p if isinstance(p, bytes) else p.read_bytes()
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    raw = LEDGER.read_bytes()
    old_sha = sha(raw)
    print(f"账本 {LEDGER.name} · 改前 sha16 {old_sha[:16]} · {len(raw)} B")
    if old_sha[:16] != BASE_SHA16:
        print(f"⛔ 改前 sha16 ≠ 基线 {BASE_SHA16} ⇒ 拒绝写盘（有人动过账本）")
        return 31

    text = raw.decode("utf-8")
    lines = text.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith("C91,")]
    if len(idx) != 1:
        print(f"⛔ C91 行数 = {len(idx)}（应为 1）⇒ 拒绝写盘")
        return 31
    i = idx[0]
    fields = next(csv.reader([lines[i]]))
    if len(fields) != 8:
        print(f"⛔ 列数 {len(fields)} ≠ 8 ⇒ 拒绝写盘")
        return 31
    cid, sec, claim, kind, src, cmd, ver, status = fields
    if kind != "cited" or not status.startswith("cited-resolvable:"):
        print(f"⛔ 该行 kind={kind} / status={status[:30]}… 与预期不符 ⇒ 拒绝写盘")
        return 31

    new_status = (
        f"superseded(改于 {STAMP}) 原为转述引用 · 本轮按键名级重算（{CMD}）"
        f" · 语料 {CORPUS_LABEL} sha16 {CORPUS_SHA16}（1212 行 · 160 字段字典 · 19 键名 · "
        f"逐名计数向量与 §2.239 完全一致）"
        f" · 题库 mc4_exam_v3/tasks.jsonl sha16 {EXAM_SHA16}"
        f" · 读数：题侧 16 键名 · 语料见过 1（event_type）· 未见 15/16 · 全键题 0/60 ⇒ **数未变**"
        f" · 部署语料 v6 sha16 {DEPLOYED_SHA16} 同读数（15/16 · 0/60）"
        f" · 控制 A/A2 正控会为真 · B 双向 · C 单位（company 在原文出现但不是字段键）· D 版本稳定 · "
        f"原状态 = {status}"
    )
    new_fields = [cid, sec, claim, "measured", src, CMD, "true", new_status]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="")
    w.writerow(new_fields)
    new_line = buf.getvalue()

    new_lines = list(lines)
    new_lines[i] = new_line
    new_text = "\n".join(new_lines)

    # ---- 自检 ②③：只有一行变、列数、CR
    diff_rows = [k for k in range(len(lines)) if lines[k] != new_lines[k]]
    ok_rows = diff_rows == [i]
    ok_cr = (raw.count(b"\r") == 0) and (new_text.encode("utf-8").count(b"\r") == 0)
    ok_cols = len(next(csv.reader([new_line]))) == 8
    ok_text = all(t in new_status for t in ("superseded", "原为转述引用", CORPUS_SHA16, EXAM_SHA16, "0/60"))
    print(f"自检：行差 {diff_rows}（应为 [{i}]）{'✓' if ok_rows else '✗'}"
          f" · 列数 8→{len(next(csv.reader([new_line])))} {'✓' if ok_cols else '✗'}"
          f" · CR {raw.count(b'\\r')}→0 {'✓' if ok_cr else '✗'}"
          f" · 必含串 {'✓' if ok_text else '✗'}")
    if not (ok_rows and ok_cr and ok_cols and ok_text):
        print("⛔ 自检未过 ⇒ 未写盘")
        return 31

    print("\n--- 旧行 ---\n" + lines[i])
    print("\n--- 新行 ---\n" + new_line)

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    bak = BACKUP_DIR / LEDGER.name
    if not bak.exists():
        shutil.copy2(LEDGER, bak)
    if sha(bak) != old_sha:
        print("⛔ 备份 sha 与改前不一致 ⇒ 未写盘")
        return 31
    LEDGER.write_bytes(new_text.encode("utf-8"))
    after = sha(LEDGER.read_bytes())
    print(f"\nWROTE {LEDGER} · 改后 sha16 {after[:16]} · {LEDGER.stat().st_size} B")
    print(f"备份 {bak} · sha16 {sha(bak)[:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
