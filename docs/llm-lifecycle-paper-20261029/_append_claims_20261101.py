# -*- coding: utf-8 -*-
"""把一批新证据行**追加**进 `CLAIMS-EVIDENCE.csv`（⛔ 不重排、⛔ 不改已有行）。

## 为什么要一道脚本而不是手打 csv

`ID-NAMESPACE.md` 规则 4 自己记着一次实伤：那份文件写着「下一个空闲 id 是 C107」，
而 C107–C111 已经存在 ⇒ **五个 id 会撞**。手打 csv 有同一族风险（引号、逗号、BOM、列序）。
本件把三件事做成断言：

1. **id 连续且不撞**：新行必须正好是 `max(现有 id)+1 … +k`，且与现有 id 无交集。
2. **列完全一致**：新行的键集合必须**等于**现有表头（⛔ 不许新增/丢列）。
3. **落盘后复核**：写完后重新读一遍，断言 `行数 == 旧行数 + k`、`max id == 期望`、
   且**前 旧行数 行的 (id, claim_text) 逐行不变**（⚠ 前五行做全量比对，其余只比 id）。

用法：
  python -X utf8 _append_claims_20261101.py --rows rows.json       # 干跑，只打印
  python -X utf8 _append_claims_20261101.py --rows rows.json --write

退出：0 · 4 任一断言不成立 · 2 输入缺失
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CSV = HERE / "CLAIMS-EVIDENCE.csv"
COLS = ["claim_id", "section", "claim_text", "kind", "source_file:line",
        "source_cmd", "verified", "status"]


def load() -> tuple[list[str], list[dict]]:
    with open(CSV, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        head = rd.fieldnames or []
        rows = list(rd)
    return head, rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    head, rows = load()
    if head != COLS:
        print(f"[FATAL] 表头与预期不符\n  实际 {head}\n  预期 {COLS}")
        return 4
    old_ids = [r["claim_id"].strip() for r in rows]
    mx = max(int(i[1:]) for i in old_ids)
    new = json.loads(Path(a.rows).read_text(encoding="utf-8"))
    want = [f"C{mx + 1 + k}" for k in range(len(new))]
    got = [r["claim_id"] for r in new]
    print(f"现有 {len(rows)} 行 · max={old_ids[-1]} · 新行 {len(new)} 条 · "
          f"期望 id {want[0]}…{want[-1]}")
    bad = []
    if got != want:
        bad.append(f"id 不连续: 实际 {got[:3]}… 期望 {want[:3]}…")
    if set(got) & set(old_ids):
        bad.append(f"id 撞车: {sorted(set(got) & set(old_ids))}")
    for r in new:
        if list(r.keys()) != COLS:
            bad.append(f"{r.get('claim_id')} 列不符: {list(r.keys())}")
        for c in ("claim_text", "source_cmd", "verified", "status", "section", "kind"):
            if not str(r.get(c) or "").strip():
                bad.append(f"{r.get('claim_id')} 空列 {c}")
        if not str(r.get("claim_text", "")).rstrip().endswith((".", "。", ")", "`", ":")) \
                and not str(r.get("claim_text", "")).endswith("」"):
            bad.append(f"{r.get('claim_id')} claim_text 不像**整句**（结尾 {str(r.get('claim_text'))[-12:]!r}）")
    if bad:
        print("[FATAL] " + "\n        ".join(bad))
        return 4
    print("断言① id 连续不撞 ✓  断言② 列一致 ✓  断言③ claim_text 为整句 ✓")
    for r in new:
        print(f"  {r['claim_id']} [{r['section']}] {r['claim_text'][:90]}…")
    if not a.write:
        print("（干跑；加 --write 才落盘）")
        return 0

    buf = io.StringIO()
    # ⚠ 文件是 **无 BOM / LF / QUOTE_MINIMAL**（2026-11-01 实测 158,589 B / 162 行）。
    #    ⛔ 不整份重写 —— 重写会把每一行重新引号化（全表 diff），
    #    而 csv 对嵌入换行的字段本来就允许跨行 ⇒ 整份重写的风险不对称。
    #    只追加，并按 **字节前缀不变** 复核。
    pre = CSV.read_bytes()
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLS, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    for r in new:
        w.writerow(r)
    blk = buf.getvalue().encode("utf-8")
    if not pre.endswith(b"\n"):
        blk = b"\n" + blk
    with open(CSV, "ab") as f:
        f.write(blk)

    # 落盘后复核（⛔ 不信内存，重新读字节）
    post = CSV.read_bytes()
    head2, rows2 = load()
    pre_ok = post[:len(pre)] == pre
    ok = (len(rows2) == len(rows) + len(new)
          and rows2[-1]["claim_id"] == want[-1]
          and [r["claim_id"] for r in rows2[:len(rows)]] == old_ids)
    same5 = all(rows2[i]["claim_text"] == rows[i]["claim_text"] for i in range(min(5, len(rows))))
    print(f"落盘：+{len(post)-len(pre)} B（块 {len(blk)} B）· 前缀不变={pre_ok}")
    print(f"       行数 {len(rows2)}（期望 {len(rows) + len(new)}）· max={rows2[-1]['claim_id']} "
          f"· 旧 id 序列不变={[r['claim_id'] for r in rows2[:len(rows)]] == old_ids} "
          f"· 前5行正文不变={same5}")
    if not (ok and same5 and pre_ok):
        print("[FATAL] 落盘后复核失败")
        return 4
    print("✓ 追加完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
