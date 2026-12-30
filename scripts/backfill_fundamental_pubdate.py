"""回补 fundamental_indicators.pub_date(真实披露日) via zzshare finance_indicator。

背景 (2026-09-12): factor_backtester 的基本面 PIT 现在用法定披露截止(_report_avail)近似,
有两个方向的问题:
  1. 早披露者: 截止日(如 Q1 4/30)前 20 天才披露, 却被当成 4/30 才可用 → 数据晚到 ~20 天, 漏测早披露 alpha。
  2. 晚披露者(逾期): 截止日已过却还没披露, 却被当成截止日就可用 → 未来函数泄露。

zzshare `finance_indicator(date_value="YYYYqQ")` 返回该季度全市场每只股票的 pubDate(真实财报
发布日期, 盘后公告), 根治以上两个方向。本脚本 43 季度 × 1 次调用(轻量), 把 pub_date 回填进
fundamental_indicators(只补 pub_date 列, 不碰指标值本身)。

幂等: ALTER TABLE 加列 if not exists; UPDATE 覆盖写(重跑安全)。code 格式: zzshare "000001.SZ"
→ 本地 "000001"(去后缀)。2018-12-30 是历史 typo, 匹配不上 zzshare 的 2018-12-31, 落 NULL 回退
截止日(少数几行, 无影响)。
"""

from __future__ import annotations

import sqlite3
import time

from src.utils.env_boot import load_env_for

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SLEEP = 0.3          # 季度间限频
START_Y, START_Q = 2016, 1
END_Y, END_Q = 2026, 2   # 数据已到 2026-06-30(Q2)


def _quarters() -> list[str]:
    """2016q1 .. 2026q2 的季度标签列表。"""
    out = []
    y, q = START_Y, START_Q
    while (y, q) <= (END_Y, END_Q):
        out.append(f"{y}q{q}")
        q += 1
        if q > 4:
            q = 1
            y += 1
    return out


def _strip_suffix(code: str) -> str:
    return str(code).split(".")[0]


def main() -> None:
    # ⚠ 2026-10-08：原来是裸 load_dotenv(".env") —— ⛔ cwd 相关（cwd≠仓根 ⇒ ZZSHARE_TOKEN="" ⇒ 退成匿名）。
    #   ⇒ 锚定【项目根】（口径 `A-5e` D：「相对路径锚定项目根，⛔ 不是 cwd」）。
    import os

    load_env_for(__file__)
    from zzshare import DataApi
    api = DataApi(token=os.getenv("ZZSHARE_TOKEN", ""), timeout=30)

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=10000")
    # 加列(幂等)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(fundamental_indicators)")}
    if "pub_date" not in cols:
        conn.execute("ALTER TABLE fundamental_indicators ADD COLUMN pub_date TEXT")
        conn.commit()
        print("已加列 fundamental_indicators.pub_date")
    else:
        print("pub_date 列已存在, 继续覆盖回填")

    total_updated = 0
    quarters = _quarters()
    for i, qq in enumerate(quarters):
        try:
            df = api.finance_indicator(date_value=qq)
        except Exception as e:  # noqa: BLE001
            print(f"[{i+1}/{len(quarters)}] {qq} 失败: {str(e)[:120]}")
            time.sleep(SLEEP)
            continue
        if df is None or df.empty or "pubDate" not in df.columns:
            print(f"[{i+1}/{len(quarters)}] {qq} 空/无 pubDate, 跳过")
            time.sleep(SLEEP)
            continue
        n = 0
        for _, r in df.iterrows():
            code = _strip_suffix(r.get("code", ""))
            sd = r.get("statDate")
            pd_ = r.get("pubDate")
            if not code or not sd or not pd_:
                continue
            cur = conn.execute(
                "UPDATE fundamental_indicators SET pub_date=? "
                "WHERE code=? AND report_date=?", (str(pd_), code, str(sd)))
            n += cur.rowcount
        conn.commit()
        total_updated += n
        print(f"[{i+1}/{len(quarters)}] {qq}: 取回 {len(df)} 行, 回填 {n} 行")
        time.sleep(SLEEP)

    # 覆盖率统计
    total = conn.execute("SELECT COUNT(*) FROM fundamental_indicators").fetchone()[0]
    filled = conn.execute(
        "SELECT COUNT(*) FROM fundamental_indicators WHERE pub_date IS NOT NULL").fetchone()[0]
    print(f"\n完成: 回填 {total_updated} 行; 总行 {total}, 有 pub_date {filled} "
          f"({filled/total*100:.1f}%), 回退截止日 {total-filled} 行")
    conn.close()


if __name__ == "__main__":
    main()
