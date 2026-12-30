"""股东户数(筹码集中度)历史采集 — 数据墙新维度 #1。

tushare stk_holdernumber 按股返回全历史(ann_date=公告日, end_date=数据截止日, holder_num=户数)。
ann_date 是 PIT 锚(市场在 ann_date 才知道户数)。按股拉全历史(诚实, 不按月漏月内多次披露)。

落库 holder_number(code, ann_date, end_date, holder_num), PRIMARY KEY(code,ann_date,end_date) 幂等。
断点续跑: 已采集 code 跳过。限速 0.25s/只(~240/min, tushare 安全)。

运行(重活, detach 别 run_in_background, 见 run_researched_detached.bat):
  python -m scripts.backfill_holder_number --limit 99999 --resume
"""
from __future__ import annotations
import argparse, os, sqlite3, sys, time

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _REPO_ROOT)
from src.utils.env_boot import load_env_for
# ⚠ 2026-10-08：原来是裸 load_dotenv(".env") —— ⛔ cwd 相关。⚠ 本文件**上一行**已经把 sys.path 锚到
#   仓根，却把凭据读点留在 cwd 上（同一文件两种锚法）。⇒ 与 sys.path 同锚（口径 `A-5e` D）。
load_env_for(__file__)
import tushare as ts

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SLEEP = 0.25


def to_ts_code(code6: str) -> str:
    if code6.startswith("920"):
        return code6 + ".BJ"   # 北交所新代码段 920xxx, 原被 9→.SH 误分类
    if code6[0] in "69":
        return code6 + ".SH"
    if code6[0] in "023":
        return code6 + ".SZ"
    if code6[0] in "48":
        return code6 + ".BJ"
    return code6 + ".SZ"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=800, help="本批最多采集股票数(断点续跑)")
    ap.add_argument("--resume", action="store_true", help="跳过已采集 code")
    args = ap.parse_args()

    token = os.getenv("TUSHARE_TOKEN", "")
    if not token:
        print("[holder] no TUSHARE_TOKEN"); return 1
    ts.set_token(token)
    pro = ts.pro_api()

    db = sqlite3.connect(DB, timeout=30)
    c = db.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS holder_number (
        code TEXT NOT NULL, ann_date TEXT NOT NULL, end_date TEXT NOT NULL,
        holder_num REAL, PRIMARY KEY (code, ann_date, end_date))""")
    db.commit()

    codes = [r[0] for r in c.execute(
        "SELECT DISTINCT code FROM stock_daily ORDER BY code").fetchall()]
    done = set(r[0] for r in c.execute("SELECT DISTINCT code FROM holder_number").fetchall())
    todo = [x for x in codes if not args.resume or x not in done]
    todo = todo[: args.limit]

    print(f"[holder] 宇宙 {len(codes)} 只, 已采集 {len(done)}, 本批 {len(todo)}", flush=True)
    ok = fail = empty = 0
    t0 = time.time()
    for i, code in enumerate(todo):
        try:
            df = pro.stk_holdernumber(ts_code=to_ts_code(code))
            if df is None or len(df) == 0:
                empty += 1
            else:
                for _, r in df.iterrows():
                    c.execute("INSERT OR REPLACE INTO holder_number VALUES (?,?,?,?)",
                              (code, str(r["ann_date"]), str(r["end_date"]),
                               None if r["holder_num"] is None else float(r["holder_num"])))
                ok += 1
            db.commit()
        except Exception as e:
            fail += 1
            if fail <= 20:
                print(f"  [{i}/{len(todo)}] {code} 失败: {str(e)[:100]}", flush=True)
        time.sleep(SLEEP)
        if (i + 1) % 200 == 0:
            el = time.time() - t0
            print(f"  [{i+1}/{len(todo)}] 成功 {ok} 失败 {fail} 空 {empty} "
                  f"| {(i+1)/el:.1f}/min ETA {el/(i+1)*(len(todo)-i-1)/60:.0f}min", flush=True)

    el = time.time() - t0
    total = c.execute("SELECT COUNT(*) FROM holder_number").fetchone()[0]
    print(f"[holder] 完成: 成功 {ok} 失败 {fail} 空 {empty} (共 {len(todo)} 只, "
          f"耗时 {el/60:.0f}min), 表累计 {total} 行", flush=True)
    db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
