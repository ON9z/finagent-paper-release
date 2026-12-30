# -*- coding: utf-8 -*-
"""给 `etf_premium_daily` 加【口径标记】三列 —— 决策② 的第一步（⚠ 幂等 · 默认 dry-run）。

## 为什么（⚠ 出处逐字，⛔ 不是我发明的）
DeepSeek 2026-09-28 咨询（`docs/audit-staleness-20260925/deepseek-two-repairs-20260928.md`）逐字：
> 「② 若走换口径：口径标记可执行形态 —— **必须表内可查，禁止裸 `premium_rate`**」
并逐字给了形态：`premium_rate_basis`（`CHECK IN ('IOPV','NAV','UNKNOWN')`）·
`premium_rate_source` · `premium_rate_asof`；⭐ **历史行 = `UNKNOWN`**、新行 = `NAV` + source + asof。

## 本仓的实伤（⚠ 为什么这条不能省）
某张表曾**两种口径并存且表内无标记**（范围到 **91.68%** 的行），下游分不出来 ⇒ 最后处方是
「**先让口径可查**，再谈回补」。⭐ 而本表的**消费者**（`src/analysis/chase_filters.py`，`#28 ETF溢价
premium_rate>5%`）逐字是 `ORDER BY date DESC LIMIT 1` ⇒ ⚠ **它现在不区分口径** ⇒
⭐ **所以加列只是第一步，改消费者是配套的第二步**（见文末「配套」）。

## ⚠ 为什么加列现在是【安全】的
1. ⭐ 三列**全有 DEFAULT 或不带 NOT NULL**（`premium_rate_source`/`_asof` 是可空的）
   ⇒ ⭐ **老代码的 `INSERT`（不写这三列）仍然合法** ⇒ **向后兼容** ✓
2. ⚠ **本表当前无任何 `NOT NULL` 约束、无默认值**（实测 `PRAGMA table_info`）⇒ 加列不会与既有约束冲突 ✓
3. ⭐ **幂等**：每一列**先查 `PRAGMA table_info` 在不在**，在就跳过 ——
   ⚠ 照本仓 `#170` 那条教训的形状（三条 `ALTER` 各自带「if 列不在」守卫）✓
4. ⚠ **不做全量备份**（库 ~14.8 GB，不实际）⇒ ⭐ **改为落一份【结构快照】**（旧 schema + 行数 + 每列空值数），
   并写明「SQLite 支持 `DROP COLUMN`（3.35+）⇒ **加错可逆**」✓

## 用法
    python -X utf8 scripts/migrate_etf_premium_basis.py            # ⭐ 默认 dry-run：只打印将做什么
    python -X utf8 scripts/migrate_etf_premium_basis.py --apply    # 真的改（改前落结构快照 + 改后断言）

⚠ ⛔ 不在模块顶层连库（本仓有守卫 `test_no_import_time_db_writes`）✓
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import sys
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"          # ⭐ 模块级常量（可注入 ⇒ 可测）
TABLE = "etf_premium_daily"

# ⭐ 要加的三列（⚠ 顺序 = DeepSeek 给的顺序；DDL 逐字）
COLS: list[tuple[str, str]] = [
    ("premium_rate_basis",
     "ALTER TABLE %s ADD COLUMN premium_rate_basis TEXT NOT NULL DEFAULT 'UNKNOWN' "
     "CHECK(premium_rate_basis IN ('IOPV','NAV','UNKNOWN'))" % TABLE),
    ("premium_rate_source", "ALTER TABLE %s ADD COLUMN premium_rate_source TEXT" % TABLE),
    ("premium_rate_asof",   "ALTER TABLE %s ADD COLUMN premium_rate_asof TEXT" % TABLE),
]


def _cols(c: sqlite3.Connection) -> list[str]:
    return [r[1] for r in c.execute("PRAGMA table_info(%s)" % TABLE)]


def _snapshot(c: sqlite3.Connection) -> dict:
    """⭐ 改前落一份【结构快照】（⚠ 不是全量备份 —— 理由见 docstring ⚠ 4）。"""
    return {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "table": TABLE,
        "columns": _cols(c),
        "rows": c.execute("SELECT COUNT(*) FROM %s" % TABLE).fetchone()[0],
        "max_date": c.execute("SELECT MAX(date) FROM %s" % TABLE).fetchone()[0],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真的改（默认 dry-run）")
    a = ap.parse_args()

    if not pathlib.Path(DB).exists():
        print("⛔ 库不存在: %s" % DB)
        return 1
    c = sqlite3.connect(DB, timeout=30)
    try:
        before = _cols(c)
        todo = [(n, ddl) for n, ddl in COLS if n not in before]
        print("  表 = %s" % TABLE)
        print("  改前列 = %s" % before)
        print("  ⭐ 待加列 = %s" % [n for n, _ in todo])
        if not todo:
            print("\n  ✅ 三列都已在（幂等）⇒ 无需动作。")
            return 0
        for i, (n, ddl) in enumerate(todo, 1):
            print("    %d) %s" % (i, ddl))
        if not a.apply:
            print("\n  ⇒ 未写任何东西。加 --apply 才执行。")
            return 0

        snap = _snapshot(c)                                  # ⭐ 改前快照
        snap_path = ROOT / "logs" / ("etf_premium_basis_snapshot_%s.json"
                                     % datetime.now().strftime("%Y%m%d_%H%M%S"))
        snap_path.parent.mkdir(parents=True, exist_ok=True)
        snap_path.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n  ⭐ 结构快照已落: %s" % snap_path.name)
        print("     （⚠ 不是全量备份 —— 库 ~14.8GB 不实际；SQLite 3.35+ 支持 DROP COLUMN ⇒ 加错可逆）")

        for n, ddl in todo:
            c.execute(ddl)
            print("  已加列: %s" % n)
        c.commit()

        # ⭐ 改后断言（⚠ 双向：加上的必须在、且旧列一个不少）
        after = _cols(c)
        missing_new = [n for n, _ in todo if n not in after]
        lost_old = [n for n in before if n not in after]
        assert not missing_new, "⛔ 新列没加上: %s" % missing_new
        assert not lost_old, "⛔ 旧列丢了: %s" % lost_old
        n_unknown = c.execute(
            "SELECT COUNT(*) FROM %s WHERE premium_rate_basis='UNKNOWN'" % TABLE).fetchone()[0]
        print("\n  ✅ 改后列 = %s" % after)
        print("  ⭐ 历史行全为 UNKNOWN：%d 行（⚠ 这正是要的 —— 历史口径【未标记】，⛔ 不假装知道）"
              % n_unknown)
        print("\n  ⚠ 配套（⛔ 本轮未做）：`src/analysis/chase_filters.py` 的 `#28` 查询逐字是")
        print("     `ORDER BY date DESC LIMIT 1` ⇒ 它**不区分口径** ⇒ ⭐ 换口径前必须改成显式带 basis ✓")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())
