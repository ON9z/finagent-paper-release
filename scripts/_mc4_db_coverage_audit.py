# -*- coding: utf-8 -*-
"""本地市场 DB 覆盖审计（只读，零 API/GPU）：按表、时间窗、horizon 估计可用规模与空桶。
用法: python -X utf8 scripts/_mc4_db_coverage_audit.py --out docs/mc4-db-coverage-audit-20261216.md --json logs/tmp/_mc4/_db_coverage_audit_20261216.json
注意：horizon 可用量是按 stock_daily 每股票交易日数的近似上界（未扣停牌/退市/未来缺失），只作覆盖规划，不作金标。
"""
from __future__ import annotations
import argparse, json, pathlib, sqlite3, time

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
WINDOWS = {
    "train_le_2024-06-30": ("2020-01-01", "2024-06-30"),
    "dev_2024-07-01..2025-06-30": ("2024-07-01", "2025-06-30"),
    "blind_2025-07-01..2026-12-15": ("2025-07-01", "2026-12-15"),
}
HORIZONS = [1, 5, 10, 20, 60, 250]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/mc4-db-coverage-audit-20261216.md")
    ap.add_argument("--json", default="logs/tmp/_mc4/_db_coverage_audit_20261216.json")
    a = ap.parse_args()
    con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
    res = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "db": DB, "tables": {}, "windows": {}, "notes": []}
    tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'").fetchall()]
    for t in ["stock_daily", "stock_daily_qfq", "stock_daily_qfq_adj", "finance_pit", "money_flow_daily",
              "analyst_rating", "apocdata_announcements", "index_daily"]:
        if t not in tables:
            res["tables"][t] = {"exists": False}; continue
        cols = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
        dcol = ("date" if "date" in cols else ("pubDate" if "pubDate" in cols else
                ("ann_date" if "ann_date" in cols else ("report_date" if "report_date" in cols else None))))
        ccol = "code" if "code" in cols else ("symbol" if "symbol" in cols else ("ts_code" if "ts_code" in cols else None))
        info = {"exists": True, "cols_head": cols[:8]}
        try:
            info["rows"] = con.execute(f"select count(*) from {t}").fetchone()[0]
            if dcol:
                info["min_date"], info["max_date"] = con.execute(f"select min({dcol}),max({dcol}) from {t}").fetchone()
            if ccol:
                info["distinct_codes"] = con.execute(f"select count(distinct {ccol}) from {t}").fetchone()[0]
        except Exception as e:
            info["error"] = str(e)
        res["tables"][t] = info
    # finance_pit by table
    if "finance_pit" in tables:
        res["finance_pit_by_table"] = [{"table_name": r[0], "rows": r[1], "min_pub": r[2], "max_pub": r[3],
                                        "codes": r[4]} for r in con.execute(
            "select table_name,count(*),min(pubDate),max(pubDate),count(distinct code) from finance_pit group by table_name").fetchall()]
    # windows + horizon approximate availability on stock_daily
    for wname, (lo, hi) in WINDOWS.items():
        w = {"lo": lo, "hi": hi}
        try:
            w["rows"] = con.execute("select count(*) from stock_daily where date between ? and ?", (lo, hi)).fetchone()[0]
            w["dates"] = con.execute("select count(distinct date) from stock_daily where date between ? and ?", (lo, hi)).fetchone()[0]
            w["codes"] = con.execute("select count(distinct code) from stock_daily where date between ? and ?", (lo, hi)).fetchone()[0]
            counts = [r[0] for r in con.execute("select count(*) from stock_daily where date between ? and ? group by code", (lo, hi)).fetchall()]
            w["horizon_approx"] = {}
            for h in HORIZONS:
                eligible_codes = sum(1 for n in counts if n > h)
                approx_pairs = sum(max(0, n - h) for n in counts)
                w["horizon_approx"][str(h)] = {
                    "eligible_codes": eligible_codes,
                    "approx_available_code_dates": approx_pairs,
                    "fraction_of_rows": round(approx_pairs / max(1, w["rows"]), 4)}
        except Exception as e:
            w["error"] = str(e)
        res["windows"][wname] = w
    # yearly stock_daily rows/codes
    try:
        res["stock_daily_by_year"] = [{"year": r[0], "rows": r[1], "codes": r[2], "dates": r[3]} for r in con.execute(
            "select substr(date,1,4) y,count(*),count(distinct code),count(distinct date) from stock_daily group by y order by y").fetchall()]
    except Exception as e:
        res["stock_daily_by_year_error"] = str(e)
    con.close()
    # report
    lines = ["# 本地 DB 覆盖审计（2026-12-16，只读）", "",
             "> 工具：`scripts/_mc4_db_coverage_audit.py`；DB `<EXCLUDED_DATA_ROOT>/database/market_data.db`。零 API/GPU/i问财额度。",
             "> ⚠ horizon 可用量为按每股票交易日数减 H 的**近似上界**，未扣停牌/退市/未来缺失；只作扩样规划，不是金标或可用题数。", ""]
    lines += ["## 1. 表级覆盖", "", "| 表 | 行数 | 最小日期 | 最大日期 | 不同代码 |", "|---|---:|---|---|---:|---|"]
    for t, v in res["tables"].items():
        if not v.get("exists"):
            lines.append(f"| {t} | — | — | — | — |（表不存在）")
        else:
            lines.append(f"| {t} | {v.get('rows','NA')} | {v.get('min_date','NA')} | {v.get('max_date','NA')} | {v.get('distinct_codes','NA')} |")
    if "finance_pit_by_table" in res:
        lines += ["", "### finance_pit 分表", "", "| table_name | rows | min_pub | max_pub | codes |", "|---|---:|---|---|---:|"]
        for r in res["finance_pit_by_table"]:
            lines.append(f"| {r['table_name']} | {r['rows']} | {r['min_pub']} | {r['max_pub']} | {r['codes']} |")
    lines += ["", "## 2. 时间窗 × horizon 近似可用量（stock_daily）", ""]
    for wname, w in res["windows"].items():
        lines.append(f"### {wname}（rows={w.get('rows')}, dates={w.get('dates')}, codes={w.get('codes')}）")
        lines += ["| horizon(交易日) | 有足够后续日的股票数 | 近似可用 code-date 数 | 占窗口行比例 |", "|---:|---:|---:|---:|"]
        for h, d in w.get("horizon_approx", {}).items():
            lines.append(f"| {h} | {d['eligible_codes']} | {d['approx_available_code_dates']} | {d['fraction_of_rows']} |")
        lines.append("")
    if res.get("stock_daily_by_year"):
        lines += ["## 3. stock_daily 按年", "", "| year | rows | codes | dates |", "|---|---:|---:|---:|"]
        for r in res["stock_daily_by_year"]:
            lines.append(f"| {r['year']} | {r['rows']} | {r['codes']} | {r['dates']} |")
        lines.append("")
    lines += ["## 4. 结论与边界（不是全景/泛化证明）",
              "- 本地表能支持多 horizon（1/5/10/20/60/250 日）候选题面/台账的**数量上界**；具体可用题还需 PIT 台账、缺失/拒答、去重、分组 split 与人工/规则审核。",
              "- `stock_daily_qfq_adj` 覆盖很短（见上表 max_date 仅 2026-11 起）⇒ 历史复权因子 as-of 仍不可证，价格特征默认 raw；PE/PB 跨源/口径未统一前不得进主表排名。",
              "- `finance_pit` 有缺口（E0 本轮只读核查：600519.SH / 000858.SZ 的 indicator 在 2023 年只有 Q1/Q2/Q3，无 statDate 2023-12-31 年报；扩样前须跑缺口审计并标 unknown，不能拿最新年报补历史）。",
              "- `apocdata_announcements` 从 2026-05 起，此前公告 unknown；`money_flow_daily`/`analyst_rating` 可用但单位/口径先登记。",
              "- 当前 v3 语料只有 horizon 20（schema 269/CoT 367 行，20/5 独立题），本地 DB 有数据≠已有合格语料；扩样必须另建独立题、固定 PIT 协议、按 stock/date 分组 split，不能把现有 20 题切开冒充覆盖。",
              "- 本审计未调用 i问财/DeepSeek/GPU；i问财今日账本 used=0。"]
    pathlib.Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    pathlib.Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("DB_COVERAGE_AUDIT", json.dumps({"out": a.out, "json": a.json, "tables": {k: v.get("rows") for k, v in res["tables"].items()}}, ensure_ascii=False))

if __name__ == "__main__":
    raise SystemExit(main())
