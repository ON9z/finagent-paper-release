"""LLM 事件阅读器 v2: 扩大样本 + 同口径量化基线对比。

v1 结论: 40 样本 LLM 判 down 命中 6/8=75%, 但量化特征(游资净卖等)全量 740 样本仅 ~52%。
问题: 口径不同(LLM 40 vs 量化全量) + 8 样本太小(若真实 52%, 出现 6/8 的概率 ~17%, 不算罕见)。

v2: 同一批 200 样本上, 同时算 LLM 判断 + 各量化基线判断, 同口径对比 down 命中率。
量化基线(看空条件, 在机构净买>0 样本上):
  q1 游资净卖(hot_net<0)
  q2 北向净卖(north_net<0)
  q3 跌幅+游资净卖(低位抄底但游资跑)
  q4 跌幅+北向净卖(低位抄底但北向跑)  ← v1 意外发现最强(67.9%)
  q5 分歧(游资+北向净卖>机构买)
"""
import argparse
import json
import random
import re
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import pandas as pd
from src.utils.env_boot import load_env_for

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2026-06-01"
BEFORE = "2026-09-01"


def _cls(r: str) -> str:
    r = str(r)
    if "跌幅" in r or "跌停" in r:
        return "跌幅"
    if "涨幅" in r or "涨停" in r:
        return "涨幅"
    if "换手" in r:
        return "换手"
    return "振幅"


def load_sample(n: int, seed: int) -> pd.DataFrame:
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")
    d = pd.read_sql_query(
        """
        SELECT date, code, name, MAX(reason) AS reason,
               SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) AS inst_net,
               SUM(CASE WHEN seat_type='游资' THEN net ELSE 0 END) AS hot_net,
               SUM(CASE WHEN seat_type='拉萨天团' THEN net ELSE 0 END) AS lhasa_net,
               SUM(CASE WHEN seat_type='沪深股通' THEN net ELSE 0 END) AS north_net,
               COUNT(DISTINCT seat_name) AS n_seats
        FROM dragon_tiger_seat
        WHERE date >= ? AND date <= ?
        GROUP BY date, code
        HAVING SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) > 0
        """,
        conn, params=(SINCE, BEFORE),
    )
    px = pd.read_sql_query(
        f"""SELECT code, date, change_pct,
               LEAD(change_pct) OVER (PARTITION BY code ORDER BY date) AS next_chg
            FROM stock_daily WHERE date >= '{SINCE}'""",
        conn,
    )
    conn.close()
    px["date"] = px["date"].astype(str)
    d = d.merge(px, on=["date", "code"], how="left").dropna(subset=["next_chg"])
    d["cls"] = d["reason"].apply(_cls)
    for c in ["inst_net", "hot_net", "lhasa_net", "north_net"]:
        d[c + "_w"] = (d[c] / 10000).round(0)
    if n and len(d) > n:
        d = d.sample(n=n, random_state=seed).sort_values("date").reset_index(drop=True)
    return d


def _prompt(r) -> str:
    return (
        "你是一个 A 股龙虎榜博弈分析师。以下是某只股票某一交易日的龙虎榜席位结构"
        "(均为当日已知信息), 请基于「谁在买、谁在卖」的对手盘结构判断该股"
        "「下一交易日」的涨跌方向。\n\n"
        f"股票: {r['name']} ({r['code']})\n"
        f"日期: {r['date']}\n"
        f"当日涨跌: {r['change_pct']:+.2f}%\n"
        f"上榜原因: {r['reason']}\n\n"
        "席位净买入(万元, 正=净买 负=净卖):\n"
        f"- 机构专用: {r['inst_net_w']:+.0f}\n"
        f"- 游资营业部: {r['hot_net_w']:+.0f}\n"
        f"- 拉萨天团(散户大本营): {r['lhasa_net_w']:+.0f}\n"
        f"- 沪深股通(北向): {r['north_net_w']:+.0f}\n"
        f"(共 {r['n_seats']} 个买卖席位)\n\n"
        "只输出一个 JSON 对象, 不要输出任何其他文字:\n"
        '{"direction": "up" 或 "down" 或 "neutral", "confidence": 0到1, "reason": "一句话理由"}'
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", default="llm_event_reader_v2_result.csv")
    args = p.parse_args()

    d = load_sample(args.n, args.seed)
    up = d["next_chg"] > 0
    print(f"样本 {len(d)} 个(机构净买>0), 基线(一律看多)命中 {up.mean()*100:.1f}%", flush=True)

    # ── 量化基线(看空条件) ──
    d["q1_hot卖"] = d["hot_net"] < 0
    d["q2_北向卖"] = d["north_net"] < 0
    d["q3_跌幅+游资卖"] = (d["cls"] == "跌幅") & (d["hot_net"] < 0)
    d["q4_跌幅+北向卖"] = (d["cls"] == "跌幅") & (d["north_net"] < 0)
    d["q5_分歧"] = (d["hot_net"] + d["north_net"]) < -d["inst_net"]

    # ── LLM 判断 ──
    load_env_for(__file__)
    from src.agent.llm_client import LLMClient
    llm = LLMClient()
    print("开始 LLM 判断...", flush=True)
    dirs, confs = [], []
    for i, r in d.iterrows():
        raw = llm.chat(_prompt(r), json_mode=True, temperature=0.0, max_tokens=200)
        try:
            j = json.loads(raw)
        except Exception:
            m = re.search(r"\{.*\}", raw, re.S)
            j = json.loads(m.group(0)) if m else {"direction": "neutral", "confidence": 0.5}
        dirs.append(j.get("direction", "neutral"))
        confs.append(float(j.get("confidence", 0.5)))
        if (i + 1) % 25 == 0:
            print(f"  [{i+1}/{len(d)}]", flush=True)
    d["llm_dir"] = dirs

    # ── 同口径对比: down 命中率(看空→次日真跌) ──
    print("\n== down 命中率(看空 → 次日真跌) ==", flush=True)
    rows = [("LLM", d["llm_dir"] == "down")]
    for name, col in [
        ("q1 游资净卖", "q1_hot卖"), ("q2 北向净卖", "q2_北向卖"),
        ("q3 跌幅+游资卖", "q3_跌幅+游资卖"), ("q4 跌幅+北向卖", "q4_跌幅+北向卖"),
        ("q5 分歧", "q5_分歧"),
    ]:
        rows.append((name, d[col]))
    for name, cond in rows:
        k = int(cond.sum())
        if k == 0:
            print(f"  {name:18s}: 0 个", flush=True)
            continue
        hit = int((cond & ~up).sum())
        print(f"  {name:18s}: {hit}/{k} = {hit/k*100:.1f}%", flush=True)

    # up 命中率(看多→次日真涨)
    print("\n== up 命中率(看多 → 次日真涨) ==", flush=True)
    llu = d["llm_dir"] == "up"
    k = int(llu.sum())
    print(f"  LLM up: {(llu & up).sum()}/{k} = {(llu & up).sum()/max(k,1)*100:.1f}%", flush=True)

    d.to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"\n结果 → {args.out}", flush=True)


if __name__ == "__main__":
    main()
