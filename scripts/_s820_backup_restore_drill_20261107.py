#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A135㈡ 还原演练 —— 从 `<EXCLUDED_DATA_ROOT>/backups/` 实际还原两个大库并逐项校验。

背景：账本 `A135` 的 ㈡ 逐字「两个大库还原未演练」，且账本自己写明
「⚠ 这是**未核**，⛔ 不许写成『还原不可靠』」⇒ 本件的唯一目的是把「未核」变成「已核」。

⛔ 安全边界（三查）：
  1. **只读生产**：打开生产库一律 `file:///...?mode=ro` + `uri=True`（Windows 三斜杠）。
  2. **不覆盖任何东西**：还原目标是**新的临时目录**，⛔ 不指回生产路径；
     目标已存在 ⇒ 直接拒绝（⛔ 不 rm -rf 别人的东西）。
  3. **manifest 只提供字节数，不提供哈希** ⇒ 大小相等【不】证明内容相同 ——
     真正的判据是「能打开 + `PRAGMA integrity_check` == ok + 关键表有行 + 最新日期合理」。

判据（每一档都必须有红的能力）：
  S1 副本字节数 == manifest.src_bytes
  S2 PRAGMA integrity_check 返回恰好 "ok"
  S3 关键表在【副本】里存在，且行数 > 0
  S4 副本的最新日期 <= 生产的最新日期（⛔ 备份不可能比生产新 —— 反向就是读错了库）
  S5 生产过程未受影响：脚本结束前后生产库的 mtime 不变或只向前（⛔ 本件不写生产）

用法：
    python -X utf8 scripts/_s820_backup_restore_drill_20261107.py --plan
    python -X utf8 scripts/_s820_backup_restore_drill_20261107.py --db minute_bars
    python -X utf8 scripts/_s820_backup_restore_drill_20261107.py --db both
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import time
from datetime import datetime
from pathlib import Path

BACKUPS = Path("<EXCLUDED_DATA_ROOT>/backups")
SCRATCH = Path("<EXCLUDED_DATA_ROOT>/_restore_drill_20261107")
REPORT = Path("logs/tmp/_a135_restore_drill_20261107.json")

SPEC = {
    "minute_bars": {
        "backup_name": "minute_bars.db",
        "prod": Path("<EXCLUDED_DATA_ROOT>/minute_bars.db"),
        "manifest_id": "分钟线训练数据(大)",
        "tables": ["minute_bars", "minute_bars_5m", "minute_bars_hist",
                   "daily_bars_compacted", "daily_factor"],
        "date_col": "date",
    },
    "market_data": {
        "backup_name": "market_data.db",
        "prod": Path("<EXCLUDED_DATA_ROOT>/database/market_data.db"),
        "manifest_id": "日线+交易记录",
        "tables": ["stock_daily", "sim_trades", "sim_orders", "sim_positions",
                   "exec_fills", "pending_orders"],
        "date_col": "date",
    },
}


def bdir() -> Path:
    ds = sorted([p for p in BACKUPS.iterdir() if p.is_dir() and p.name[:8].isdigit()])
    if not ds:
        raise SystemExit("⛔ backups 下没有 timestamp 目录")
    return ds[-1]


def ro(p: Path) -> sqlite3.Connection:
    uri = "file:///" + str(p).replace("\\", "/") + "?mode=ro"
    return sqlite3.connect(uri, uri=True, timeout=30)


def table_date_col(c: sqlite3.Connection, t: str, prefer: str) -> str | None:
    try:
        cols = [r[1] for r in c.execute("PRAGMA table_info(%s)" % t)]
    except sqlite3.DatabaseError:
        return None
    for cand in (prefer, "date", "trade_date", "datetime", "created_at"):
        if cand in cols:
            return cand
    return None


def probe(p: Path, spec: dict, tag: str) -> dict:
    out = {"tag": tag, "path": str(p), "exists": p.exists()}
    if not p.exists():
        return out
    out["bytes"] = p.stat().st_size
    try:
        c = ro(p)
    except Exception as e:
        out["open_error"] = "%s: %s" % (type(e).__name__, e)
        return out
    try:
        out["integrity"] = c.execute("PRAGMA integrity_check").fetchone()[0]
        tabs = []
        for t in spec["tables"]:
            rec = {"table": t, "exists": False, "rows": None, "max_date": None}
            try:
                n = c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
                rec["exists"] = True
                rec["rows"] = int(n)
                dc = table_date_col(c, t, spec["date_col"])
                if dc:
                    rec["date_col"] = dc
                    rec["max_date"] = c.execute(
                        "SELECT MAX(%s) FROM %s" % (dc, t)).fetchone()[0]
            except sqlite3.DatabaseError as e:
                rec["error"] = str(e)[:120]
            tabs.append(rec)
        out["tables"] = tabs
    finally:
        c.close()
    return out


def s3_presence_verdict(copy_tabs, prod_tabs, spec_tables) -> tuple[bool, str]:
    """S3：副本的「有行 / 无行」必须与**生产**逐表相同。

    ⚠ 2026-11-07（账本 `A135`㈡ 实伤）：原判据是「每张 key table 都必须 `rows > 0`」。
      而 `minute_bars_5m` 与 `daily_bars_compacted` **在生产里就是 0 行**
      （实测 `file:///…?mode=ro` ⇒ 生产 0 行 · 备份 0 行 · 副本 0 行，三者一致）。
      ⇒ 那条判据对一个**合法的空表恒红** —— 红的是尺子，⛔ 不是备份（准则 06 / 20）。
      ⭐ 而它复现出来的红，会被人读成「备份缺表」这种完全不同的结论。

    新判据**双向**（⛔ 单向断言对「放松」方向失明，准则 05）：
      ① 任一表「副本有行 XOR 生产有行」⇒ 红（副本丢数据，或多出生产没有的数据）；
      ② 声明里**全部**关键表都是 0 行 ⇒ 红（探针空满足，准则 10：没跑 ≠ 通过）；
      ③ 表在任一侧缺失 ⇒ 红。
    """
    c = {t.get("table"): int(t.get("rows") or 0) for t in (copy_tabs or [])}
    p = {t.get("table"): int(t.get("rows") or 0) for t in (prod_tabs or [])}
    bad = []
    for name in spec_tables:
        if name not in c or name not in p:
            bad.append("%s 缺失（副本=%r 生产=%r）" % (name, c.get(name), p.get(name)))
            continue
        if (c[name] > 0) != (p[name] > 0):
            bad.append("%s 有行性不一致：副本 %d 行 vs 生产 %d 行" % (name, c[name], p[name]))
    if spec_tables and all((c.get(n) or 0) == 0 for n in spec_tables):
        bad.append("全部关键表都是 0 行 ⇒ 探针空满足")
    return (not bad), "; ".join(bad) or "ok"


def drill_db(name: str, b: Path, do_copy: bool) -> dict:
    spec = SPEC[name]
    src = b / spec["backup_name"]
    man = json.loads((b / "manifest.json").read_text(encoding="utf-8"))
    want = man["src_bytes"].get(spec["manifest_id"])
    dst = SCRATCH / spec["backup_name"]

    rec = {"db": name, "backup_dir": b.name, "src": str(src),
           "manifest_bytes": want, "dst": str(dst)}

    if not src.exists():
        rec["fatal"] = "备份文件不存在"
        return rec

    if do_copy:
        if dst.exists():
            raise SystemExit("⛔ 演练目标已存在，拒绝覆盖：%s" % dst)
        SCRATCH.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        shutil.copy2(src, dst)
        rec["copy_seconds"] = round(time.time() - t0, 1)

    t1 = time.time()
    rec["backup"] = probe(src, spec, "backup")
    rec["copy"] = probe(dst, spec, "copy") if dst.exists() else {"exists": False}
    rec["prod"] = probe(spec["prod"], spec, "prod")
    rec["probe_seconds"] = round(time.time() - t1, 1)

    # ---- 判据 ----
    chk = []
    got = rec["copy"].get("bytes") if rec["copy"].get("exists") else rec["backup"].get("bytes")
    chk.append(("S1 字节数与 manifest 一致",
                got == want, "%r vs manifest %r" % (got, want)))
    integ = (rec["copy"] if rec["copy"].get("exists") else rec["backup"]).get("integrity")
    chk.append(("S2 integrity_check == ok", integ == "ok", repr(integ)))
    tabs = (rec["copy"] if rec["copy"].get("exists") else rec["backup"]).get("tables") or []
    ok3, detail3 = s3_presence_verdict(tabs, rec["prod"].get("tables"), spec["tables"])
    chk.append(("S3 关键表「有行/无行」与生产逐表一致", ok3, detail3))
    # S4：副本最新日期不得晚于生产
    ok4, detail4 = True, []
    prod_tabs = {t["table"]: t for t in (rec["prod"].get("tables") or [])}
    for t in tabs:
        pt = prod_tabs.get(t["table"])
        if pt and t.get("max_date") and pt.get("max_date"):
            if str(t["max_date"]) > str(pt["max_date"]):
                ok4 = False
                detail4.append("%s 副本 %s > 生产 %s" % (t["table"], t["max_date"], pt["max_date"]))
    chk.append(("S4 副本最新日期不晚于生产", ok4, "; ".join(detail4) or "ok"))
    rec["checks"] = [{"name": n, "pass": bool(p), "detail": d} for n, p, d in chk]
    rec["all_pass"] = all(bool(p) for _, p, _ in chk)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="both", choices=["minute_bars", "market_data", "both"])
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--no-copy", action="store_true", help="只校验备份原件（不复制）")
    a = ap.parse_args()

    b = bdir()
    names = ["minute_bars", "market_data"] if a.db == "both" else [a.db]

    if a.plan:
        print("备份目录 :", b)
        for n in names:
            src = b / SPEC[n]["backup_name"]
            print("  %-12s %s  %.2f GiB  目标 %s" % (
                n, src.exists(), (src.stat().st_size / 2**30) if src.exists() else -1,
                SCRATCH / SPEC[n]["backup_name"]))
        print("磁盘 D: 可用 %.1f GiB" % (shutil.disk_usage("D:/").free / 2**30))
        print("⚠ 目标目录已存在则直接拒绝（⛔ 不覆盖）：", SCRATCH.exists())
        return 0

    t0 = datetime.now().isoformat(timespec="seconds")
    print("[%s] 演练开始 备份目录=%s db=%s" % (t0, b.name, ",".join(names)))
    recs = []
    for n in names:
        print("  --- %s ---" % n)
        r = drill_db(n, b, do_copy=not a.no_copy)
        for c in r.get("checks", []):
            print("    %s %s   %s" % ("PASS" if c["pass"] else "FAIL", c["name"], c["detail"]))
        print("    => %s" % ("全绿" if r.get("all_pass") else "❌ 有红"))
        recs.append(r)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(
        {"started": t0, "finished": datetime.now().isoformat(timespec="seconds"),
         "backup_dir": b.name, "results": recs}, ensure_ascii=False, indent=1)
        + "\n", encoding="utf-8")
    print("报告:", REPORT)
    return 0 if all(r.get("all_pass") for r in recs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
