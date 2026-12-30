# -*- coding: utf-8 -*-
"""一次性清理（幂等）：从**生产**判定日志里删掉【非 hex 形状 session】的行。

账本 `A27`③（S1 片已授权）：「夹具污染已清 … 判据 = **session 非 hex 形状**（按【类】，⛔ 不按已知串）」。

尺子与 `scripts/defect_claim_gate._is_real_session` **同一把**（`^[0-9a-f-]+$`，
对 `session[:16]`）—— ⚠ 直接 import 它，⛔ 不另抄一份（准则 32：量到的那份 = 写下那份）。

⚠ 默认 `--dry-run`（只报不改）。`--apply` 才写盘：
  先备份到 `logs/tmp/_a27_clean_bak_*.jsonl`，再用 tmp + `os.replace` **原子替换**。
⚠ 不可解析的行【保留】（⛔ 不顺手删看不懂的）。

用法：
  python -X utf8 scripts/_a27_clean_nonhex_sessions.py            # dry-run
  python -X utf8 scripts/_a27_clean_nonhex_sessions.py --apply    # 落盘
"""
from __future__ import annotations
import argparse
import json
import os
import pathlib
import shutil
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOG = ROOT / "logs" / "defect_claim_gate_decisions.jsonl"

from scripts.defect_claim_gate import _is_real_session   # ⭐ 单一事实源，⛔ 不重写尺子


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真写盘（默认只报）")
    a = ap.parse_args()

    if not LOG.is_file():
        print("⛔ 日志不存在：%s ⇒ 读不到 ≠ 没有" % LOG)
        return 1
    raw = LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    keep, drop, unpar = [], [], 0
    for ln in raw:
        if not ln.strip():
            continue
        try:
            d = json.loads(ln)
        except Exception:
            keep.append(ln)          # ⚠ 看不懂 ⇒ 保留（别顺手删）
            unpar += 1
            continue
        if _is_real_session(str(d.get("session") or "")):
            keep.append(ln)
        else:
            drop.append(ln)

    print("原行数 = %d · 保留 = %d · 待删（非 hex session）= %d · 不可解析(保留) = %d"
          % (len(raw), len(keep), len(drop), unpar))
    for ln in drop:
        try:
            d = json.loads(ln)
            print("   删: session=%-18s ts=%s" % (d.get("session"), d.get("ts")))
        except Exception:
            print("   删: (不可解析) %s" % ln[:80])

    if not a.apply:
        print("（dry-run ⇒ 未写盘；加 --apply 才落盘）")
        return 0
    if not drop:
        print("⚠ 无待删行 ⇒ 什么都不做（幂等）")
        return 0

    bak = ROOT / "logs" / "tmp" / ("_a27_clean_bak_%s.jsonl" % time.strftime("%Y%m%d-%H%M%S"))
    bak.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(LOG, bak)
    print("备份 ⇒ %s" % bak)

    tmp = LOG.with_name(LOG.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(keep) + "\n")
    os.replace(tmp, LOG)          # ⭐ 原子替换
    after = LOG.read_text(encoding="utf-8").splitlines()
    bad = sum(1 for ln in after if ln.strip() and not _is_real_session(
        str(json.loads(ln).get("session") or "")))
    print("写盘后 = %d 行 · 其中非 hex = %d" % (len(after), bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
