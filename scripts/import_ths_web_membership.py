# -*- coding: utf-8 -*-
"""导入问财网页版的「全部A股 + 所属概念」表为 dated membership 快照。

输入是浏览器抓下来的 merged rows JSON：每行
``[序号, checkbox, code, name, price, change, 所属概念, 上市地点, 行业, 板块]``。
只保留「同花顺概念名 + 以『概念』结尾的新概念」，地域/行业/属性被过滤。

    python -X utf8 scripts/import_ths_web_membership.py \
        --date 2026-12-06 --input logs/iwencai/2026-12-06/rows.json

⚠ 网页版导出限 100 条/2 次/天；本导入器吃的是**逐页抓取**的完整行（5,585 股）。
⚠ 这是人工登录后的快照，不会自动日更；日更走东财 slist（em_board_membership）。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SCHEMA = """
CREATE TABLE IF NOT EXISTS ths_web_membership_snapshot (
  snapshot_date TEXT NOT NULL, code TEXT NOT NULL, concept_name TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'iwencai_web',
  PRIMARY KEY (snapshot_date, code, concept_name)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS idx_ths_web_date_concept
  ON ths_web_membership_snapshot(snapshot_date, concept_name);
"""


def concept_universe() -> set[str]:
    import akshare as ak
    df = ak.stock_board_concept_name_ths()
    col = next((c for c in df.columns if "名称" in c or "name" in str(c).lower()),
               df.columns[0])
    return {str(x).strip() for x in df[col].tolist()}


def import_rows(rows: list[list], *, date: str, db: str,
                concepts: set[str], extra_suffix: str = "概念") -> dict:
    tokens = set()
    for row in rows:
        if len(row) < 7:
            continue
        tokens.update(p for p in str(row[6]).split("-") if p)
    keep = set(concepts) | {t for t in tokens if t.endswith(extra_suffix)}
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA busy_timeout=30000")
    conn.executescript(SCHEMA)
    inserted = stocks = 0
    try:
        for row in rows:
            if len(row) < 7:
                continue
            code = str(row[2]).strip()
            cs = sorted({p for p in str(row[6]).split("-") if p in keep})
            if not cs:
                continue
            stocks += 1
            for concept in cs:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO ths_web_membership_snapshot"
                    " VALUES(?,?,?,?)", (date, code, concept, "iwencai_web"))
                inserted += cur.rowcount
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "date": date, "stocks": stocks, "rows": inserted,
            "concepts": len(keep)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="import iwencai web membership")
    parser.add_argument("--date", required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--concepts", default=None,
                        help="JSON list of allowed concept names (skip akshare)")
    args = parser.parse_args(argv)
    rows = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if args.concepts:
        concepts = set(json.loads(Path(args.concepts).read_text(encoding="utf-8")))
    else:
        try:
            concepts = concept_universe()
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR: 取概念清单失败: {type(exc).__name__}: {exc}",
                  file=sys.stderr)
            return 2
    print(json.dumps(import_rows(rows, date=args.date, db=args.db,
                                 concepts=concepts), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
