"""回补 index_daily 缺的 5 个中证(CSI)指数(09-07 起)。

背景(09-08): 检查昨日数据发现 index_daily 09-07 只有 7 个核心指数, 缺 5 个中证指数:
  000922 中证红利 / 930955 / H20269 红利低波全收益 / H20955 / H30269 红利低波价格,
  全停在 09-04。这 5 个不在每日采集 pipeline(只采 7 核心, 见 pipeline.py major_idx),
  靠一次性回补脚本喂(如 backfill_index_2016_2017.py), 故会滞后。

铁律: tushare trade_date 是 YYYYMMDD, index_daily.date 是 YYYY-MM-DD。
幂等: 只补 >= START 的缺失日期 + INSERT OR IGNORE(UNIQUE(code,date)), 重跑无害。
总收益指数(H20269/H20955)无 open/high/low/vol(不交易), tushare 返回 NaN→存 None, 与现有行一致。
"""
import os
import sqlite3
import sys

from src.utils.env_boot import load_env_for

# ⚠ 2026-10-08：原来是裸 load_dotenv(".env") —— ⛔ cwd 相关（cwd≠仓根 ⇒ token="" ⇒ 下面 [FAIL] 退出）。
#   ⇒ 锚定【项目根】（口径 `A-5e` D：「相对路径锚定项目根，⛔ 不是 cwd」）。
load_env_for(__file__)
import tushare as ts

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CODES = ["000922", "930955", "H20269", "H20955", "H30269"]
START = "2026-09-05"  # 09-04(周五)之后
START_TS = "20260905"


def _f(v):
    """tushare 返回的 numpy 值 → float 或 None(NaN/None 都归 None)。"""
    try:
        if v is None:
            return None
        import math
        fv = float(v)
        return None if math.isnan(fv) else fv
    except (TypeError, ValueError):
        return None


def main() -> int:
    token = os.getenv("TUSHARE_TOKEN", "")
    if not token:
        print("[FAIL] 无 TUSHARE_TOKEN")
        return 1
    ts.set_token(token)
    pro = ts.pro_api()

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=5000")
    total = 0
    for code in CODES:
        try:
            df = pro.index_daily(ts_code=code + ".CSI",
                                 start_date=START_TS, end_date="20260909")
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {code} ({code}.CSI): {e}", file=sys.stderr)
            continue
        if df is None or len(df) == 0:
            print(f"{code}: {START} 起无数据")
            continue
        rows = []
        for _, r in df.iterrows():
            d = str(r["trade_date"])
            iso = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
            if iso < START:
                continue
            rows.append((code, iso,
                         _f(r.get("open")), _f(r.get("high")), _f(r.get("low")),
                         _f(r.get("close")), _f(r.get("pre_close")),
                         _f(r.get("vol")), _f(r.get("amount")),
                         _f(r.get("pct_chg")), None, None))
        if rows:
            conn.executemany(
                "INSERT OR IGNORE INTO index_daily"
                "(code,date,open,high,low,close,pre_close,volume,amount,change_pct,pe,pb) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            print(f"{code}: 补 {len(rows)} 行 {[r[1] for r in rows]}")
            total += len(rows)
        else:
            print(f"{code}: 无缺失日期")
    conn.commit()

    # 验证
    print("\n验证 index_daily 09-07 现有指数:")
    for code in ["000001", "000300", "000852", "000922", "930955",
                 "H20269", "H20955", "H30269"]:
        r = conn.execute(
            "SELECT date, close FROM index_daily WHERE code=? AND date>=? ORDER BY date DESC LIMIT 1",
            (code, START)).fetchone()
        print(f"  {code}: {'最近 ' + str(r) if r else '仍缺失'}")
    conn.close()
    print(f"\n合计补 {total} 行")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
