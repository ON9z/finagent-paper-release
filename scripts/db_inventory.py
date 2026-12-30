# -*- coding: utf-8 -*-
"""全库盘点: 每张表的行数 / 列名+类型 / 主键 / 关联键, 并导出 Markdown。

用途（用户 2026-09-17 指令）：删除 11.6GB baseline 前，先摸清主库的全貌与**关联性**。
北向相关表按要求跳过（已停止公布）。

用法:
    python scripts/db_inventory.py                 # 打印摘要
    python scripts/db_inventory.py --md PATH       # 另导出 Markdown
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 关联键的候选（跨表 join 的公共列）
KEY_COLS = ("code", "symbol", "ts_code", "date", "trade_date", "end_date",
            "portfolio_id", "ann_date", "report_date", "ex_date", "event_date")
IGNORE_SUBSTR = ("north", "northbound")   # 北向：按要求跳过


def main() -> None:
    md_path = None
    if "--md" in sys.argv:
        md_path = sys.argv[sys.argv.index("--md") + 1]

    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=120)
    tabs = [r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]

    rows_out, key_index = [], {}
    n_ignored = 0
    for t in tabs:
        if any(s in t.lower() for s in IGNORE_SUBSTR):
            n_ignored += 1
            continue
        info = c.execute(f'PRAGMA table_info("{t}")').fetchall()
        cols = [(r[1], r[2], bool(r[3]), bool(r[5])) for r in info]  # name,type,notnull,pk
        try:
            n = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        except Exception:
            n = -1
        pk = [x[0] for x in cols if x[3]]
        keys = [x[0] for x in cols if x[0].lower() in KEY_COLS]
        for k in keys:
            key_index.setdefault(k.lower(), []).append(t)
        rows_out.append({"t": t, "n": n, "cols": cols, "pk": pk, "keys": keys})

    # ── 摘要 ──
    print("=" * 90)
    print(f"全库盘点: {len(rows_out)} 张表（跳过北向 {n_ignored} 张）")
    print("=" * 90)
    tot = sum(r["n"] for r in rows_out if r["n"] > 0)
    print(f"总行数(非负) = {tot:,}\n")

    print(f"{'表':<34}{'行数':>13}{'列':>4}{'主键':>26}  关联键")
    for r in sorted(rows_out, key=lambda x: -x["n"]):
        pk = ",".join(r["pk"])[:24] or "-"
        print(f"{r['t']:<34}{r['n']:>13,}{len(r['cols']):>4}{pk:>26}  {','.join(r['keys']) or '-'}")

    # ── 关联性：哪些表共享同一键 ──
    print("\n" + "=" * 90)
    print("关联键 → 涉及表（跨表 join 的公共列）")
    print("=" * 90)
    for k, ts in sorted(key_index.items(), key=lambda x: -len(x[1])):
        print(f"\n  [{k}]  {len(ts)} 张表")
        print("     " + ", ".join(sorted(ts)[:18]) + (" …" if len(ts) > 18 else ""))

    # ── 没有关联键的表（孤立） ──
    orphans = [r["t"] for r in rows_out if not r["keys"]]
    print(f"\n孤立表（无任何关联键）= {len(orphans)}: {', '.join(sorted(orphans)[:20])}")

    if md_path:
        p = Path(md_path)
        L = ["# 主库全表盘点（market_data.db）", "",
             f"> 生成: `scripts/db_inventory.py` · 共 {len(rows_out)} 表（跳过北向 {n_ignored} 张）· 总行数 {tot:,}", "",
             "| 表 | 行数 | 列数 | 主键 | 关联键 |", "|---|---:|---:|---|---|"]
        for r in sorted(rows_out, key=lambda x: -x["n"]):
            L.append(f"| `{r['t']}` | {r['n']:,} | {len(r['cols'])} | "
                     f"{','.join(r['pk']) or '-'} | {','.join(r['keys']) or '-'} |")
        L += ["", "## 列定义", ""]
        for r in sorted(rows_out, key=lambda x: x["t"]):
            L.append(f"### `{r['t']}`  ({r['n']:,} 行)")
            L.append("| 列 | 类型 | NOT NULL | 主键 |")
            L.append("|---|---|---|---|")
            for name, typ, nn, pk in r["cols"]:
                L.append(f"| `{name}` | {typ or '-'} | {'✓' if nn else ''} | {'✓' if pk else ''} |")
            L.append("")
        L += ["## 关联键 → 涉及表", ""]
        for k, ts in sorted(key_index.items(), key=lambda x: -len(x[1])):
            L.append(f"- **`{k}`** ({len(ts)}): " + ", ".join(f"`{x}`" for x in sorted(ts)))
        L += ["", f"## 孤立表（无关联键, {len(orphans)}）", "", ", ".join(f"`{x}`" for x in sorted(orphans))]
        p.write_text("\n".join(L), encoding="utf-8")
        print(f"\n✅ Markdown 已导出: {p}  ({len(L)} 行)")
    c.close()


if __name__ == "__main__":
    main()
