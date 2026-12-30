"""极端情绪反向回测框架 — 09-04 第4部分「极端情绪反向指标(极值法, 非连续 regime 预测)」。

定位: 极值法, 不是连续 regime 预测(连续 regime 预测 08-30 已证伪「方向≈掷硬币」)。
  只在情绪打到极值时行动:
    - 亢奋顶(涨停家数极端高)→ 押反转下跌;
    - 恐慌(跌停家数极端高)→ 押反弹上涨。

诚实靶子: **极值之后市场反转了没有, 还是继续走极端**。极值反向 = 做空动量, 唯一死穴是
「极值≠拐点」——极端情绪可以更极端(涨到怀疑人生/跌到绝望), 反向就变成接飞刀。所以报告
的核心不是「极值信号多准」, 而是「亢奋顶后 N 日市场是跌了还是涨了 / 恐慌后是涨了还是跌了」。

尺度翻转(反面, 必须认清):
  1. 极值反向只在「均值回归 regime」有效, 在「动量/趋势 regime」是慢性自杀。A股短线偏反转、
     长线偏动量, 所以极值反向是**短线工具**(5/10/20日), 不是长线。
  2. 极值可能更极(情绪正反馈自我强化), 接飞刀接在半山腰。
  3. 涨停家数极值可能不是「市场顶」而是「行情启动」——牛市初期涨停家数暴涨, 反向做空=踏空。
  4. 不对称性: A股「涨多跌少」, 恐慌反弹(买跌停潮)可能比亢奋顶回落(空涨停潮)更可靠 → 双向分开报。
  5. **恐慌信号用「跌停家数高」而非「涨停家数低」**: 涨停家数有下限 0(右偏), 左尾 z<-2 几乎无样本;
     恐慌的本质是「跌停多」(踩踏出逃), 不是「涨停少」。两个信号都取右尾 z, 对称。

数据: 涨停/跌停家数从 stock_daily.change_pct 派生(板级涨跌停阈值: 主板±9.8% / 科创688±19.8% /
  创业板30 在 2020-08-24 注册制后±19.8%、之前±9.8%), 个股日线已回补 2016 → 10 年样本。
  市场指数用 index_daily(上证 000001 1990 年起)。极值定义 = 滚动 250 日 z-score(点-in-time, 无前视)。

用法:
  python -m src.agent.sentiment_extreme_backtester
  python -m src.agent.sentiment_extreme_backtester --market 000852 --sigma 2.0 --roll 250
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 创业板注册制 20% 涨跌停生效日(此前创业板与主板同为 10%)
GEM_20PCT_DATE = "2020-08-24"

_LIMITUP_SQL = """
SELECT date,
  SUM(CASE WHEN (code LIKE '60%' OR code LIKE '00%') AND change_pct >= 9.8 THEN 1 ELSE 0 END) AS lu_main,
  SUM(CASE WHEN code LIKE '688%' AND change_pct >= 19.8 THEN 1 ELSE 0 END) AS lu_star,
  SUM(CASE WHEN code LIKE '30%' AND change_pct >= 19.8 AND date >= ? THEN 1 ELSE 0 END) AS lu_gem20,
  SUM(CASE WHEN code LIKE '30%' AND change_pct >= 9.8 AND date < ? THEN 1 ELSE 0 END) AS lu_gem10,
  SUM(CASE WHEN (code LIKE '60%' OR code LIKE '00%') AND change_pct <= -9.8 THEN 1 ELSE 0 END) AS ld_main,
  SUM(CASE WHEN code LIKE '688%' AND change_pct <= -19.8 THEN 1 ELSE 0 END) AS ld_star,
  SUM(CASE WHEN code LIKE '30%' AND change_pct <= -19.8 AND date >= ? THEN 1 ELSE 0 END) AS ld_gem20,
  SUM(CASE WHEN code LIKE '30%' AND change_pct <= -9.8 AND date < ? THEN 1 ELSE 0 END) AS ld_gem10,
  SUM(CASE WHEN change_pct > 0 THEN 1 ELSE 0 END) AS adv,
  SUM(CASE WHEN change_pct < 0 THEN 1 ELSE 0 END) AS dec
FROM stock_daily
WHERE date >= ? AND (code LIKE '60%' OR code LIKE '00%' OR code LIKE '30%' OR code LIKE '688%')
GROUP BY date ORDER BY date
"""


@dataclass
class SentimentConfig:
    market: str = "000001"   # 市场指数(上证=大盘; 000852 中证1000=小盘, 更情绪敏感)
    start: str = "2016-01-01"
    end: str = "2099-12-31"
    roll: int = 250          # 滚动窗口(交易日)算 z-score
    sigma: float = 2.0       # 极值阈值(z-score)
    horizons: tuple = (5, 10, 20)  # 前向 N 日


class SentimentExtremeBacktester:
    def __init__(self, cfg: SentimentConfig):
        self.cfg = cfg
        self.breadth: pd.DataFrame | None = None  # date, limit_up, limit_down, adv, dec, close

    # ---- 数据 ----
    def load(self) -> bool:
        c = sqlite3.connect(DB)
        c.execute("PRAGMA busy_timeout=60000")
        gd = GEM_20PCT_DATE
        self.breadth = pd.read_sql_query(
            _LIMITUP_SQL, c, params=(gd, gd, gd, gd, self.cfg.start))
        idx = pd.read_sql_query(
            "SELECT date, close FROM index_daily WHERE code=? AND date>=? ORDER BY date",
            c, params=(self.cfg.market, self.cfg.start))
        c.close()
        if self.breadth.empty:
            print("[sentiment] stock_daily 无数据(先跑 #31 回补)")
            return False
        if idx.empty:
            print(f"[sentiment] index_daily 无 {self.cfg.market} 数据")
            return False
        self.breadth["limit_up"] = (self.breadth["lu_main"] + self.breadth["lu_star"]
                                    + self.breadth["lu_gem20"] + self.breadth["lu_gem10"])
        self.breadth["limit_down"] = (self.breadth["ld_main"] + self.breadth["ld_star"]
                                      + self.breadth["ld_gem20"] + self.breadth["ld_gem10"])
        # 对齐到指数交易日
        self.breadth = self.breadth.merge(idx, on="date", how="inner")
        return len(self.breadth) >= self.cfg.roll + 30

    # ---- 极值识别(点-in-time 滚动 z-score, 无前视) ----
    def run(self) -> dict:
        b = self.breadth.copy()
        roll = self.cfg.roll
        # 两个信号都用右尾 z: 涨停家数(亢奋) / 跌停家数(恐慌)
        for col in ("limit_up", "limit_down"):
            s = b[col]
            mu = s.rolling(roll, min_periods=roll).mean().shift(1)
            sd = s.rolling(roll, min_periods=roll).std().shift(1)
            b[f"z_{col}"] = (s - mu) / sd.replace(0, np.nan)

        idx_close = b["close"].values
        dates = b["date"].values
        n = len(b)

        def fwd_ret(i: int, h: int) -> float | None:
            j = i + h
            if j >= n:
                return None
            return idx_close[j] / idx_close[i] - 1

        res = {"n_days": n, "start": dates[0], "end": dates[-1],
               "lu_min": int(b["limit_up"].min()), "lu_max": int(b["limit_up"].max()),
               "lu_mean": float(b["limit_up"].mean()),
               "ld_min": int(b["limit_down"].min()), "ld_max": int(b["limit_down"].max()),
               "ld_mean": float(b["limit_down"].mean()),
               "roll": roll, "sigma": self.cfg.sigma, "market": self.cfg.market}
        # 无条件前向收益基线 + 无条件正收益概率(对比反转命中率)
        for h in self.cfg.horizons:
            base = [fwd_ret(i, h) for i in range(n - h)]
            res[f"base_{h}"] = float(np.mean(base))
            res[f"base_pos_{h}"] = float(np.mean([x > 0 for x in base]))

        # 亢奋顶 = 涨停 z > σ(押跌, 前向<0 算反转); 恐慌 = 跌停 z > σ(押涨, 前向>0 算反转)
        for label, zcol, want_up in [("亢奋顶", "z_limit_up", False),
                                     ("恐慌", "z_limit_down", True)]:
            idxs = np.where((b[zcol] > self.cfg.sigma).values)[0]
            res[f"n_{label}"] = len(idxs)
            for h in self.cfg.horizons:
                fr = [x for x in (fwd_ret(i, h) for i in idxs) if x is not None]
                if fr:
                    res[f"{label}_{h}"] = float(np.mean(fr))
                    hit = np.mean([x > 0 for x in fr]) if want_up else np.mean([x < 0 for x in fr])
                    res[f"{label}_hit_{h}"] = float(hit)
                else:
                    res[f"{label}_{h}"] = np.nan
                    res[f"{label}_hit_{h}"] = np.nan
        return res

    # ---- 报告 ----
    def report(self, m: dict) -> str:
        L = []
        L.append(f"=== 极端情绪反向: 市场 {m['market']} ({m['start']}~{m['end']}, {m['n_days']} 天) ===")
        L.append(f"涨停家数 min {m['lu_min']} / max {m['lu_max']} / 均 {m['lu_mean']:.0f} | "
                 f"跌停家数 min {m['ld_min']} / max {m['ld_max']} / 均 {m['ld_mean']:.0f}")
        L.append(f"滚动 {m['roll']} 日 z-score, 极值 > +{m['sigma']}σ (点-in-time 无前视)")
        L.append("")
        L.append("--- 诚实靶子: 极值之后市场反转了吗 ---")
        L.append(f"{'':>8}" + "".join(f"{h}日前向{'':>3}" for h in self.cfg.horizons))
        L.append(f"{'无条件基线':>8}" + "".join(f"{m[f'base_{h}']*100:+6.2f}%" for h in self.cfg.horizons))
        L.append(f"{'基线涨概率':>8}" + "".join(f"{m[f'base_pos_{h}']*100:6.0f}%" for h in self.cfg.horizons))
        for key, display, want_up in [("亢奋顶", "亢奋顶(押跌)", False),
                                       ("恐慌", "恐慌(押涨)", True)]:
            n = m[f"n_{key}"]
            row = f"{display}(n={n}):".rjust(8)
            for h in self.cfg.horizons:
                v = m[f"{key}_{h}"]
                row += f"{v*100:+6.2f}%" if not np.isnan(v) else "   NaN "
            L.append(row)
            hit = " / ".join(f"{m[f'{key}_hit_{h}']*100:.0f}%" for h in self.cfg.horizons)
            L.append(f"{'  反转命中率':>10} {hit}")
        L.append("")
        L.append("--- 判读 ---")
        h = self.cfg.horizons[1]  # 10 日主判
        base = m[f"base_{h}"]
        for label, want_up in [("亢奋顶", False), ("恐慌", True)]:
            n = m[f"n_{label}"]
            if n == 0:
                L.append(f"  {label}: 无事件(阈值太严)")
                continue
            v = m[f"{label}_{h}"]
            base_hit = m[f"base_pos_{h}"]
            hit = m[f"{label}_hit_{h}"]
            # 反向成立 = 前向收益方向符合押注(亢奋押跌→v<base; 恐慌押涨→v>base)
            ok = (v < base) if not want_up else (v > base)
            L.append(f"  {label}后 10 日市场 {v*100:+.2f}% (基线 {base*100:+.2f}%) → "
                     f"{'反向成立(极值后市场回头)' if ok else '反向失败(极值后市场延续=接飞刀)'}")
            L.append(f"    反转命中率 {hit*100:.0f}% vs 基线涨概率 {base_hit*100:.0f}%"
                     f" → {'有边际' if (hit > base_hit if want_up else hit > (1-base_hit)) else '无边际/反边际'}")
        L.append("")
        L.append("⚠ 极值反向是短线工具(5-20日), 极值定义用滚动 z-score(点-in-time, 无前视)。")
        L.append("  若某方向「反转命中率」≈基线 或「前向收益」方向同向, 说明极值≠拐点, 该方向证伪。")
        return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="极端情绪反向回测框架")
    ap.add_argument("--market", default="000001", help="市场指数(000001上证/000852中证1000)")
    ap.add_argument("--start", default="2016-01-01")
    ap.add_argument("--roll", type=int, default=250)
    ap.add_argument("--sigma", type=float, default=2.0)
    args = ap.parse_args()

    cfg = SentimentConfig(market=args.market, start=args.start, roll=args.roll, sigma=args.sigma)
    bt = SentimentExtremeBacktester(cfg)
    if not bt.load():
        return
    m = bt.run()
    print(bt.report(m))


if __name__ == "__main__":
    main()
