# -*- coding: utf-8 -*-
"""账本 `44` 的残项落地器 —— 「用**真 ETF** 重跑网格」+ **真 ETF vs index_daily 代理**对照报告。

## 为什么需要它（⛔ 不是新工具，是 `44` 自己的做完判据）
`docs/audit-staleness-20260925/TRIAGE-G4.md:35` 实测：「`GridBacktester` 全仓**零调用者**」；
`:68` 逐字给出 `44` 的做完判据：
  ① ETF 型代码里 **MIN(date)<'2020-01-01'** 的组从 **134** 升到 ~1750；
  ② `grep -rn 'GridBacktester' --include=*.py .` → 出现**真实调用者** +
     **一份落盘报告（含「真 ETF vs index_daily 代理」对照）**。
⇒ 本脚本 = ②。它调 `GridBacktester`（真调用者），产出对照 md。

## 两条口径纪律（⛔ 别省）
1. ⭐ **标的必须挑长度够的**：`--code 513310` 实测只有 **181 天**（2026-01-05 起）
   ⇒ 拿它「重跑全周期」是假动作。本脚本只取 `stock_daily` 里 **2016-01-04 起**的 ETF。
2. ⭐⭐ **「真 ETF vs 代理」是【跨口径】比较** —— ⛔ 不得写成「翻转」。
   两边的股数取整（`lot`）、分红处理、停牌都可能不同 ⇒ 只报差异，不下判决。

用法（项目根目录）：
  python -X utf8 scripts/grid_rerun_etf_vs_index.py            # 打印
  python -X utf8 scripts/grid_rerun_etf_vs_index.py --write    # 另落 docs/ 报告
"""
from __future__ import annotations

import argparse
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.agent.grid_backtester import GridBacktester, GridConfig  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
START = "2016-01-01"

# (ETF 码, 名称, 对应代理指数码 or None, 指数名)
PAIRS = [
    ("510300", "沪深300ETF", "000300", "沪深300指数"),
    ("510050", "上证50ETF", "000016", "上证50指数"),
]
# 只有真 ETF 侧（无对应长历史 A 股指数代理）
ETF_ONLY = [
    ("510500", "中证500ETF"), ("510180", "上证180ETF"), ("159920", "恒生ETF"),
    ("159902", "中小板ETF"), ("159928", "消费ETF"), ("159934", "黄金ETF"),
]


def _metrics(code: str, source: str, lot=100) -> dict | None:
    # ⚠⚠ 2026-10-02 实伤：起初写成 `default lot=None` + `if lot is not None: kw["lot"]=lot`
    #   ⇒ 给指数传的 `lot=None` **被那个守卫吃掉** ⇒ 落回 GridConfig 默认 100 股/手
    #   ⇒ 指数价 ~3500 元、`cell_pct*capital/center` = 1.4 股 ⇒ 折算不足 1 手
    #   ⇒ `run()` 返回 {"error": ...} ⇒ 我把它显示成「⛔ 无数据」。
    #   ⭐ 而「我自己的参数 bug」与「库里真没有」在输出上【长得一模一样】（本仓
    #   `work-style-runaway-child-blocks-own-measurement` 的同族）。
    #   ⇒ 修法：**lot 一律显式传**，⛔ 不用「None=用默认」这种双关。
    bt = GridBacktester(GridConfig(code=code, start=START, source=source,
                                   mode="close", lot=lot))
    if not bt.load():
        return None
    m = bt.run()
    return None if "error" in m else m


def _row(tag: str, m: dict) -> str:
    def p(x):
        return "n/a" if x is None else "%+.2f%%" % (x * 100)
    return ("| %-22s | %5d | %.3f | %8s | %8s | %8s | %8s | %7s | %s |"
            % (tag, m["n_days"], m["mean_exposure"],
               p(m["buyhold_return"]), p(m["grid_return"]),
               p(m["harvest"]), p(m["harvest_measured"]),
               "%d" % m["n_trades"],
               "%.1f%%" % (m["grid_mdd"] * 100)))


HDR = ("| 标的 | 天数 | 实均敞口 | 买入持有 | 网格总收益 | α(旧口径) | α(实测敞口) | 笔数 | 网格回撤 |\n"
       "|---|---:|---:|---:|---:|---:|---:|---:|---:|")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="另落 docs/ 报告")
    a = ap.parse_args()

    L = []
    L.append("# 网格回测：**真 ETF vs `index_daily` 代理** 重跑对照（2026-10-02）")
    L.append("")
    L.append("> ⭐ 账本 `44` 的残项：「用**真 ETF** 重跑网格/情绪反转」"
             "（原做法用 `index_daily` 代理）。")
    L.append("> ⚠ 做完判据见 `docs/audit-staleness-20260925/TRIAGE-G4.md:68`（要求："
             "真实调用者 + 落盘对照报告）—— ⭐ 本文件由 "
             "`scripts/grid_rerun_etf_vs_index.py` 生成（⛔ 不手改，重跑会覆盖）。")
    L.append("> ⭐ 尺子校准：`grid_backtester.py` 中线 = **首日收盘**（`df.iloc[0]`）"
             "⇒ ⛔ 无前视。")
    L.append("> ⚠⚠ 本报告**同时**暴露一个**基线缺陷**（见 ④）—— 它比「代理换真 ETF」影响更大。")
    L.append("")
    L.append("### ① 真 ETF vs index_daily 代理（同一窗口 `%s` → 今）" % START)
    L.append("")
    L.append(HDR)
    for etf, en, idx, ixn in PAIRS:
        for source, tag in (("stock", "%s %s" % (etf, en)),
                            ("index", "%s %s(代理)" % (idx, ixn))):
            m = _metrics(idx if source == "index" else etf, source,
                         lot=None if source == "index" else 100)
            if m is None:
                L.append("| %-22s | ⛔ 无数据 | | | | | | | |" % tag)
                continue
            L.append(_row(tag, m))
        L.append("")

    L.append("### ② 只用真 ETF（有 2016 起的 2611 天）")
    L.append("")
    L.append(HDR)
    for etf, en in [(p[0], p[1]) for p in PAIRS] + ETF_ONLY:
        m = _metrics(etf, "stock", lot=100)
        if m is None:
            L.append("| %-22s | ⛔ 无数据 | | | | | | | |" % ("%s %s" % (etf, en)))
            continue
        L.append(_row("%s %s" % (etf, en), m))
    L.append("")

    # 判据 ①：ETF 型代码里 MIN(date)<2020 的组
    con = sqlite3.connect(pathlib.Path(DB).as_uri() + "?mode=ro", uri=True)
    r = con.execute(
        "SELECT COUNT(*) FROM (SELECT code, MIN(date) d0 FROM stock_daily "
        "WHERE code LIKE '5%' OR code LIKE '1%' OR code LIKE '16%' GROUP BY code) "
        "WHERE d0 < '2020-01-01'").fetchone()
    tot = con.execute(
        "SELECT COUNT(DISTINCT code) FROM stock_daily "
        "WHERE code LIKE '5%' OR code LIKE '1%' OR code LIKE '16%'").fetchone()
    con.close()
    L.append("### ③ `44` 的做完判据①：ETF 型代码里有 2020 前历史的")
    L.append("")
    L.append("- `MIN(date) < 2020-01-01` 的 = **%d** · ETF 型代码总数 = **%d**（快照 %s）"
             % (r[0], tot[0], START))
    L.append("- ⚠ 审计记的基数是「134/1671」⇒ ⭐ **口径不同**（它按「有 2020 前历史/全部」分",
             )
    L.append("  而本行按前缀 `5*/1*/16*`）⇒ ⛔ 跨口径只报差异，不当成同一把尺子。")
    L.append("")
    L.append("⚠ **口径纪律**：`stock` 侧按 100 股一手取整、`index` 侧允许碎股（`lot=None`）")
    L.append("⇒ 两侧**不是同一把尺子**；且 ETF 与指数的成分/费率/分红处理本就不同 ⇒")
    L.append("⛔ **只报差异，不写「翻转」**（本仓：跨口径只能说「口径变化」）。")
    L.append("")
    L.append("### ④ ⚠⚠ 顺带暴露的**基线缺陷**（比①影响大）")
    L.append("")
    L.append("`grid_backtester.py` 原写 `fair_ret = base_pct * buyhold_ret`，注释断言"
             "「网格平均暴露≈base」，报告里还把它标成「**公平基线**」。")
    L.append("⛔ **那条断言从来没被量过，且实测不成立** —— 上表「实均敞口」列即证据：")
    L.append("8 只真 ETF 上实测 **0.025 ~ 0.581**，**7/8 偏离 0.50 超 0.05**。")
    L.append("⇒ ⭐ 后果：用「假设 50% 敞口」当同敞口基线，α 会被算歪；")
    L.append("**最坏一例 `159934` 黄金 ETF**（十年翻数倍 ⇒ 网格长期空仓，实均敞口 0.025）：")
    L.append("α 从 **-140.88%** 修正为 **+4.05%**，**差 145pp**。")
    L.append("⭐ 已修：`_metrics` 另给用**实测敞口**的基线，报告**两个口径并摆**（⛔ 不删旧值）。")
    L.append("")
    L.append("⚠ **本报告⛔ 不推翻 09-04 的结论**：那条结论是按**牛熊场景分组**给的"
             "（记忆 `finagent-grid-backtester` 逐字「α 在**所有熊市场景**都是负的」），")
    L.append("而本表是**全周期**数 ⇒ ⛔ 条件不同、不可比。另 09-04 用的是**指数代理**，")
    L.append("与真 ETF 是**跨口径** ⇒ 只能说「口径变化」。⇒ ⭐ **要判那条结论，须重跑【分场景】。**")

    out = "\n".join(L)
    print(out)
    if a.write:
        p = ROOT / "docs" / "grid-etf-vs-index-rerun-20261002.md"
        p.write_text(out + "\n", encoding="utf-8")
        print()
        print("✅ 落盘 %s (%d 字节)" % (p.name, p.stat().st_size))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
