#!/usr/bin/env python
"""回补基本面指标: akshare stock_financial_analysis_indicator → fundamental_indicators 表。

为什么: PandaAI 参考库最大新家族 = 财报基本面(~600字段)。baostock 财报API只有~40个比率且
6次调用/季(5000股×10季=30万次, 受日限~5万=6天)。akshare 一次调用返回86字段全历史, 5000只≈5000次
调用(~2小时), 快60倍。已核实: 600519 拉出14期, 覆盖盈利/成长/营运/偿债/现金流/每股/规模。

字段映射(东财中文列 → 英文, 已对照 600519 实测列名):
  盈利能力: 净资产收益率/销售毛利率/销售净利率/营业利润率/总资产净利润率/加权ROE
  成长:    主营业务收入增长率/净利润增长率/净资产增长率/总资产增长率
  营运:    应收账款周转率/存货周转率/总资产周转率
  偿债:    流动比率/速动比率/资产负债率/股东权益比率
  现金流:  经营现金净流量对销售收入比率/与净利润比率/资产现金流回报率
  每股/规模: 摊薄EPS/每股净资产/每股经营现金流/每股资本公积/总资产/主营业务利润/扣非净利润

⚠️ 点-in-time 铁律(与龙虎榜 shift(1) 同源): '日期' 是**报告期**(如2026-06-30), 不是公告日。
A股法定披露截止: 一季报4/30、半年报8/31、三季报10/31、年报次年4/30。信号日 t 只能见
「报告期+法定截止」已过去的报告。此表只存报告期(report_date), 滞后逻辑在 factor_library
的因子计算层统一处理(见 _fundamental_lagged), 切勿在回测器里按报告期当日就用。

节流: ~1.2s/只 + jitter ≈ 0.7只/s, 远低于东财封禁红线。异常 → 冷却 120s 再续。
断点续跑: 已有该股任意 report_date 行即跳过。

用法:
  python scripts/backfill_fundamental_indicators.py            # 全量续跑
  python scripts/backfill_fundamental_indicators.py --limit 20 # 冒烟/分片
"""
from __future__ import annotations

import argparse
import random
import sqlite3
import sys
import time
from datetime import datetime

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
START_YEAR = 2016          # 起始年(09-02 用户指令「所有数据回补10年」, 一调用返回全历史故成本不变)
MIN_INTERVAL = 1.2         # 秒/只, + jitter ≈ 0.7只/s
BAN_COOLDOWN = 120.0       # 封禁冷却秒

# 英文名 → 东财中文列名(akshare 实测)。列名对不上则跳过该字段(容错)。
FIELD_MAP = {
    # 盈利能力
    "roe_avg":            "净资产收益率(%)",
    "roe_weighted":       "加权净资产收益率(%)",
    "gross_margin":       "销售毛利率(%)",
    "net_margin":         "销售净利率(%)",
    "operating_margin":   "营业利润率(%)",
    "roa":                "总资产净利润率(%)",
    "capital_remuneration": "股本报酬率(%)",
    "asset_remuneration":   "资产报酬率(%)",
    # 成长
    "revenue_growth":     "主营业务收入增长率(%)",
    "profit_growth":      "净利润增长率(%)",
    "equity_growth":      "净资产增长率(%)",
    "asset_growth":       "总资产增长率(%)",
    # 营运
    "ar_turnover":        "应收账款周转率(次)",
    "inventory_turnover": "存货周转率(次)",
    "total_asset_turnover": "总资产周转率(次)",
    # 偿债/杠杆
    "current_ratio":      "流动比率",
    "quick_ratio":        "速动比率",
    "debt_to_asset":      "资产负债率(%)",
    "equity_ratio":       "股东权益比率(%)",
    # 现金流
    "cfo_to_sales":       "经营现金净流量对销售收入比率(%)",
    "cfo_to_np":          "经营现金净流量与净利润的比率(%)",
    "cfo_to_assets":      "资产的经营现金流量回报率(%)",
    # 每股 / 规模
    "eps_diluted":        "摊薄每股收益(元)",
    "bvps":               "每股净资产_调整前(元)",
    "ocfps":              "每股经营性现金流(元)",
    "capex_ps":           "每股资本公积金(元)",
    "total_assets":       "总资产(元)",
    "main_biz_profit":    "主营业务利润(元)",
    "deducted_net_profit": "扣除非经常性损益后的净利润(元)",
}
DATE_COL = "日期"


def universe(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT code FROM stock_daily_qfq "
        "WHERE code NOT LIKE '5%' AND code NOT LIKE '1%' ORDER BY code").fetchall()
    return [r[0] for r in rows]


def already_done(conn: sqlite3.Connection, code: str) -> bool:
    # 已回补到 START_YEAR 年(有 ≤ START_YEAR-12-31 的报告)才算 done; 否则重拉
    # (akshare 一次返回全历史, INSERT OR REPLACE 幂等, 会补上更早年份, 续跑安全)。
    n = conn.execute(
        "SELECT COUNT(*) FROM fundamental_indicators WHERE code=? AND report_date <= ?",
        (code, f"{START_YEAR}-12-31")).fetchone()[0]
    return n > 0


def _f(v) -> float | None:
    if v is None:
        return None
    try:
        s = str(v).strip()
        if s in ("", "nan", "None", "--"):
            return None
        return round(float(s), 6)
    except (TypeError, ValueError):
        return None


def fetch_one(ak, code: str) -> list[dict]:
    """拉一只股的全历史指标, 返回 [{report_date, code, ...字段}]。失败抛异常。"""
    df = ak.stock_financial_analysis_indicator(symbol=code, start_year=str(START_YEAR))
    if df is None or df.empty:
        return []
    rows = []
    for _, r in df.iterrows():
        rd = str(r.get(DATE_COL, "")).strip()
        if not rd or rd in ("nan", "None"):
            continue
        rd = rd[:10]  # '2026-06-30' (东财格式已 ISO)
        rec = {"code": code, "report_date": rd}
        for en, cn in FIELD_MAP.items():
            if cn in df.columns:
                rec[en] = _f(r.get(cn))
            else:
                rec[en] = None
        # 东财已停更「销售毛利率(%)」(全 NaN, 源数据缺口) → 由「主营业务成本率(%)」精确推导:
        #   毛利率 = 100 - 主营业务成本率 (已对 600519/000333/002594 与同花顺口径逐位核对一致)
        if rec.get("gross_margin") is None and "主营业务成本率(%)" in df.columns:
            cost_rate = _f(r.get("主营业务成本率(%)"))
            if cost_rate is not None:
                rec["gross_margin"] = round(100.0 - cost_rate, 6)
        rows.append(rec)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 只(0=全量)")
    ap.add_argument("--fix-field", type=str, default="",
                    help="只重拉某字段为 NULL 的股票(如 gross_margin), 跳过 already_done")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    conn = sqlite3.connect(DB); conn.execute("PRAGMA busy_timeout=30000")
    # 建表(幂等)
    cols = ", ".join(f'"{f}" REAL' for f in FIELD_MAP)
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS fundamental_indicators (
            code TEXT NOT NULL,
            report_date TEXT NOT NULL,
            {cols},
            PRIMARY KEY (code, report_date)
        )""")
    conn.commit()

    codes = universe(conn)
    if args.fix_field:
        if args.fix_field not in FIELD_MAP:
            print(f"✗ --fix-field 未知字段 {args.fix_field!r}, 可选: {', '.join(FIELD_MAP)}")
            sys.exit(1)
        null_codes = [r[0] for r in conn.execute(
            f"SELECT DISTINCT code FROM fundamental_indicators WHERE {args.fix_field} IS NULL")]
        todo = [c for c in codes if c in set(null_codes)]
        print(f"[fix-field] 字段 {args.fix_field} 为 NULL 的股票 {len(null_codes)} 只, "
              f"宇宙内待重拉 {len(todo)} 只", flush=True)
    else:
        todo = [c for c in codes if not already_done(conn, c)]
    if args.limit:
        todo = todo[:args.limit]
    print(f"宇宙 {len(codes)} 只, 待回补 {len(todo)} 只  @ {datetime.now():%Y-%m-%d %H:%M:%S}",
          flush=True)

    import akshare as ak

    fields = list(FIELD_MAP)
    placeholders = ", ".join("?" for _ in fields)
    sql = (f"INSERT OR REPLACE INTO fundamental_indicators "
           f"(code, report_date, {', '.join(fields)}) VALUES (?, ?, {placeholders})")

    banned_until = 0.0
    done = skipped = failed = 0
    t0 = time.time()
    for i, code in enumerate(todo):
        now = time.time()
        if now < banned_until:
            wait = banned_until - now
            print(f"  [封禁冷却] 睡 {wait:.0f}s  @ {datetime.now():%H:%M:%S}", flush=True)
            time.sleep(wait)
        try:
            rows = fetch_one(ak, code)
            if rows:
                conn.executemany(sql, [
                    (r["code"], r["report_date"], *(r.get(f) for f in fields)) for r in rows
                ])
                conn.commit()
                done += 1
            else:
                skipped += 1
        except Exception as e:
            failed += 1
            es = str(e)
            if "Remote" in es or "timeout" in es.lower() or "403" in es or "456" in es:
                banned_until = time.time() + BAN_COOLDOWN
                print(f"  ⚠ 疑似封禁({es[:60]}) @ {datetime.now():%H:%M:%S}, 冷却 {BAN_COOLDOWN}s",
                      flush=True)
            else:
                if failed <= 10:
                    print(f"  ✗ {code}: {type(e).__name__} {es[:80]}", flush=True)
        if (i + 1) % 100 == 0:
            rate = (i + 1) / max(time.time() - t0, 1e-9)
            print(f"  进度 {i+1}/{len(todo)} done={done} skip={skipped} fail={failed} "
                  f"({rate:.2f}只/s) @ {datetime.now():%H:%M:%S}", flush=True)
        time.sleep(MIN_INTERVAL + random.uniform(0, 0.6))

    print(f"完成: done={done} skip={skipped} fail={failed} 耗时 {(time.time()-t0)/60:.1f}min",
          flush=True)
    conn.close()


if __name__ == "__main__":
    main()
