"""LLM 事件阅读器可行性探针: 读龙虎榜「对手盘结构」vs 读「机构净买额」标量 (dt_inst_net)。

核心问题: dt_inst_net 因子只取 `SUM(net) WHERE seat_type='机构'` 一个标量(机构净买额),
丢弃了龙虎榜 80% 的信息 —— 游资营业部、拉萨天团(散户)、沪深股通的方向与金额。
本探针回答: 让 LLM 读完整席位结构(谁在买/谁在卖), 能否比「机构净买额」标量多榨出信号?

实验设计(聚焦增量, 控制 dt_inst_net 符号):
  样本 = 「机构净买额 > 0」的事件(dt_inst_net 一律看多)。
  LLM 读完整结构 → 输出 up/down/neutral。
  若 LLM 判断 down 的事件里次日真跌的比例显著 > 50%, 说明 LLM 识别出了
  「机构小买但游资/散户大卖」等 dt_inst_net 标量无法表达的结构 → 读博弈有增量。

防 look-ahead: 只用 2026-06 之后样本(DeepSeek 训练大概率不含), 且 prompt 只喂
「当日已知」信息(席位 + 当日涨跌 + 上榜原因), 绝不给次日收益。
"""
import argparse
import json
import os
import random
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd
from src.utils.env_boot import load_env_for

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2026-06-01"
BEFORE = "2026-09-01"   # 排除 09-02(次日无数据)


def prepare(n: int, seed: int = 42) -> str:
    """取「机构净买额>0」的事件样本, 构造对手盘结构 + 标量 + 次日收益, 落 CSV。"""
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")

    # 事件级: 机构净买额(SUM net) 聚合
    events = pd.read_sql_query(
        """
        SELECT date, code, name,
               SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) AS inst_net,
               SUM(CASE WHEN seat_type='游资' THEN net ELSE 0 END) AS hot_net,
               SUM(CASE WHEN seat_type='拉萨天团' THEN net ELSE 0 END) AS lhasa_net,
               SUM(CASE WHEN seat_type='沪深股通' THEN net ELSE 0 END) AS north_net,
               SUM(CASE WHEN seat_type='机构' THEN buy ELSE 0 END) AS inst_buy,
               SUM(CASE WHEN seat_type='机构' THEN sell ELSE 0 END) AS inst_sell,
               COUNT(DISTINCT seat_name) AS n_seats,
               MAX(reason) AS reason
        FROM dragon_tiger_seat
        WHERE date >= ? AND date <= ?
        GROUP BY date, code
        HAVING SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) > 0
        ORDER BY date
        """,
        conn, params=(SINCE, BEFORE),
    )

    # 当日涨跌 + 成交额(用于 dt_inst_net 口径) + 次日涨跌
    px = pd.read_sql_query(
        f"""
        SELECT code, date, change_pct, amount, close,
               LEAD(change_pct) OVER (PARTITION BY code ORDER BY date) AS next_chg
        FROM stock_daily WHERE date >= '{SINCE}'
        """,
        conn,
    )
    conn.close()

    px["date"] = px["date"].astype(str)
    events = events.merge(px, on=["date", "code"], how="left")

    # dt_inst_net 口径(单日): 机构净买额 / 成交额
    events["inst_ratio"] = events["inst_net"] / events["amount"].replace(0, np.nan)
    # 万元单位(便于 LLM 读)
    for c in ["inst_net", "hot_net", "lhasa_net", "north_net", "inst_buy", "inst_sell"]:
        events[c + "_w"] = (events[c] / 10000).round(0)

    # 只留「有次日收益」的事件
    events = events[events["next_chg"].notna()].reset_index(drop=True)

    if n and len(events) > n:
        random.seed(seed)
        events = events.sample(n=n, random_state=seed).sort_values("date").reset_index(drop=True)

    out = "llm_event_reader_sample.csv"
    events.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"样本 {len(events)} 个事件(机构净买>0, 有次日收益) → {out}", flush=True)
    print(f"  机构净买额(万): 中位 {events['inst_net_w'].median():.0f} "
          f"min {events['inst_net_w'].min():.0f} max {events['inst_net_w'].max():.0f}", flush=True)
    print(f"  游资净买额(万): 中位 {events['hot_net_w'].median():.0f}", flush=True)
    print(f"  次日涨跌: 均值 {events['next_chg'].mean():+.3f}%  上涨占比 {(events['next_chg']>0).mean()*100:.1f}%", flush=True)
    return out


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


def probe(csv: str):
    load_env_for(__file__)
    from src.agent.llm_client import LLMClient
    llm = LLMClient()
    df = pd.read_csv(csv)
    print(f"\n加载 {len(df)} 个样本, 开始 LLM 判断...", flush=True)

    results = []
    for i, r in df.iterrows():
        raw = llm.chat(_prompt(r), json_mode=True, temperature=0.0, max_tokens=200)
        try:
            j = json.loads(raw)
        except Exception:
            # 容错: 从文本里抠 JSON
            import re
            m = re.search(r"\{.*\}", raw, re.S)
            j = json.loads(m.group(0)) if m else {"direction": "neutral", "confidence": 0.5, "reason": raw[:80]}
        results.append(j)
        if (i + 1) % 10 == 0:
            print(f"  [{i+1}/{len(df)}]", flush=True)

    df["llm_dir"] = [j.get("direction", "neutral") for j in results]
    df["llm_conf"] = [float(j.get("confidence", 0.5)) for j in results]
    df["llm_reason"] = [j.get("reason", "") for j in results]

    # ── 对比 ──
    up = df["next_chg"] > 0
    # 基线: dt_inst_net 一律看多(机构净买>0)
    base_hit = up.mean()
    # LLM 命中(up 命中 + down 命中, neutral 不算)
    llm_up = df["llm_dir"] == "up"
    llm_down = df["llm_dir"] == "down"
    llm_neutral = df["llm_dir"] == "neutral"
    llm_hit = (llm_up & up) | (llm_down & ~up)
    llm_decided = llm_up | llm_down

    print("\n== 对比结果 ==", flush=True)
    print(f"样本 {len(df)} 个(机构净买均>0)", flush=True)
    print(f"基线(dt_inst_net 一律看多) 命中率: {base_hit*100:.1f}%", flush=True)
    print(f"LLM 判断分布: up {llm_up.sum()} / down {llm_down.sum()} / neutral {llm_neutral.sum()}", flush=True)
    print(f"LLM 命中率(去掉 neutral): {llm_hit.sum()}/{llm_decided.sum()} = "
          f"{llm_hit.sum()/max(llm_decided.sum(),1)*100:.1f}%", flush=True)

    # 关键: LLM 判断 down 的事件(推翻 dt_inst_net), 次日真跌比例
    if llm_down.sum() > 0:
        down_correct = (llm_down & ~up).sum()
        print(f"\n[增量检验] LLM 判断 down 的 {llm_down.sum()} 个事件里, "
              f"次日真跌 {down_correct} 个 = {down_correct/llm_down.sum()*100:.1f}%", flush=True)
        print(f"  → 若 >50%, 说明 LLM 识别出「机构净买但会跌」的结构(dt_inst_net 无法表达)", flush=True)
        print(f"\n  LLM 判 down 的事件明细:", flush=True)
        for _, r in df[llm_down].iterrows():
            print(f"    {r['date']} {r['name']}({r['code']}) 机构+{r['inst_net_w']:.0f}万 "
                  f"游资{r['hot_net_w']:+.0f}万 拉萨{r['lhasa_net_w']:+.0f}万 "
                  f"次日{r['next_chg']:+.2f}% | {r['llm_reason'][:40]}", flush=True)

    # 关键: LLM 判 up(与 dt_inst_net 一致) 的命中
    if llm_up.sum() > 0:
        up_correct = (llm_up & up).sum()
        print(f"\n[对照] LLM 判 up 的 {llm_up.sum()} 个事件里, 次日真涨 {up_correct} 个 = "
              f"{up_correct/llm_up.sum()*100:.1f}%", flush=True)

    out = "llm_event_reader_result.csv"
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"\n结果 → {out}", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=40, help="样本数")
    p.add_argument("--probe", action="store_true", help="调 LLM(否则只 prepare)")
    p.add_argument("--csv", default="llm_event_reader_sample.csv")
    args = p.parse_args()
    if args.probe:
        probe(args.csv)
    else:
        prepare(args.n)
