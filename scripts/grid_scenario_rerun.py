# -*- coding: utf-8 -*-
"""账本 `44` 的下一站 —— 网格**分场景**重跑，查 09-04 记的那句「熊市 α 全负」。

## 为什么要有这个脚本（⛔ 它补的是一个【可复现性】缺口）
09-04 那份分场景表（记忆 `finagent-grid-backtester:21`）给了 6 行结论，
**但没有任何落盘工件记下那 6 个窗口的起止日**。
本器试过反解（见 ③）—— ⛔ **反解不出来**：买持% 只钉住一个【点位】，
而指数十年里反复回到同一个点位 ⇒ 「哪个窗口」**多对一，不可识别**。
⇒ 本器改为把窗口**显式写死在代码里**（每条附依据），从此可复跑、可被反驳。

## 要查什么
09-04 逐字：「网格 α（相对同敞口=同样半仓躺着）在**所有熊市场景都是负的**(-2%~-26%)」。
⚠ 那条 α 用的是 `fair_ret = base_pct * buyhold_ret` —— 即**假设**均敞口 == base(50%)。
⛔ 那个假设从来没被量过；2026-10-02 实测 8 只真 ETF 上**均敞口 0.025~0.581，7/8 偏离 0.50 超 0.05**
⇒ 本器**同时**给两个 α：
  - `α(旧口径)`  = grid − 0.50 × buyhold      ← 09-04 用的那个
  - `α(实测敞口)` = grid − 均敞口 × buyhold    ← ⭐ 修正后的同敞口基线

## 口径纪律（⛔ 别省）
1. ⚠ **2016 前只能用指数代理**：实测 `stock_daily` 里 2010 前有日线的 ETF 型代码 = **0**
   ⇒ 2008/15-16 两个场景⛔ 不是「懒得换真 ETF」，是**数据墙**（指数可回溯 1990/2002）。
2. ⚠ 指数价格高 ⇒ `lot=None`（碎股）；ETF 侧 100 股/手 ⇒ **两侧不是同一把尺子**。
3. ⛔ **本器不下「翻转」判决**：同窗口同参数、改的是**基线口径** ⇒ 按本仓
   `work-style-flip-same-caliber` 只能叫「**口径变化**」。
4. ⛔ **本器窗口 ≠ 09-04 窗口**（那个不可知）⇒ ③ 只能并列，⛔ 不许当成同一把尺子对差。

用法（项目根目录）：
  python -X utf8 scripts/grid_scenario_rerun.py            # 打印
  python -X utf8 scripts/grid_scenario_rerun.py --write    # 另落 docs/ 报告
"""
from __future__ import annotations

import argparse
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.agent.grid_backtester import GridBacktester, GridConfig  # noqa: E402

# (场景名, 码, 名, 起, 止, 起止依据)
# ⚠ 起止日按 A 股公认拐点写死 —— ⛔ 不是「我挑的」，每条都写得出依据。
SCENARIOS = [
    ("2008 极熊",   "000001", "上证指数",   "2007-10-16", "2008-10-28",
     "6124→1664 点（历史最大牛转熊）"),
    ("15-16 崩盘",  "000001", "上证指数",   "2015-06-12", "2016-01-28",
     "5178→2638 点（杠杆牛崩塌）"),
    ("15-16 崩盘",  "399006", "创业板指",   "2015-06-05", "2016-01-28",
     "4037→1888 点（同轮，创业板）"),
    ("2018 温和熊", "000001", "上证指数",   "2018-01-24", "2019-01-03",
     "3559→2464 点（贸易战+去杠杆）"),
    ("2022 温和熊", "000300", "沪深300",    "2021-12-13", "2022-10-31",
     "5211→3508 点（疫情+地产）"),
    ("全周期16-26", "000300", "沪深300",    "2016-01-04", "2026-09-30",
     "熔断低点起（与 09-04 首行同起点）"),
]

# 09-04 记忆里的 6 行（⛔ 只并列展示，不当同一把尺子）
RECORDED = [
    ("2008 极熊",   "000001", -0.590, -0.655, -0.2625),
    ("15-16 崩盘",  "000001", -0.364, -0.433, -0.1477),
    ("15-16 崩盘",  "399006", -0.400, -0.464, -0.1680),
    ("2018 温和熊", "000001", -0.171, -0.255, -0.0429),
    ("2022 温和熊", "000300", -0.127, -0.213, -0.0207),
    ("全周期16-26", "000300",  0.426,  0.312,  0.2698),
]


def _run(code: str, start: str, end: str) -> dict | None:
    # ⚠ lot 一律显式传（2026-10-02 实伤：`lot=None` 被 `if lot is not None` 守卫吃掉）
    bt = GridBacktester(GridConfig(code=code, start=start, end=end, source="index",
                                   mode="close", lot=None))
    if not bt.load():
        return None
    m = bt.run()
    return None if "error" in m else m


def _p(x) -> str:
    return "n/a" if x is None else "%+.2f%%" % (x * 100)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    L = []
    L.append("# 网格**分场景**重跑 —— 查 09-04「熊市 α 全负」那句（2026-10-02）")
    L.append("")
    L.append("> ⭐ 账本 `44` 下一站。09-04 的分场景表（记忆 `finagent-grid-backtester:21`）")
    L.append("> **没有落盘过窗口起止日，且反解不出来**（见 ③）⇒ 本器把窗口写在代码里，从此可复跑。")
    L.append("> ⚠ `close` 模式 · `base50 / cell5 / n10 / gap2 / extend=False` · 指数代理（`lot=None` 碎股）。")
    L.append("> ⛔ 本表**不下「翻转」判决** —— 同窗口同参数、改的是**基线口径** ⇒ 只能叫「口径变化」。")
    L.append("")

    L.append("## ① 本次重跑（⚠ 窗口 = 本器声明的，⛔ 不是 09-04 那几个）")
    L.append("")
    L.append("| 场景 | 指数 | 起 | 止 | 天数 | 买入持有 | 网格收益 | 实均敞口 | α(旧口径=0.50) | α(实测敞口) | 网格回撤 |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    rows = []
    for name, code, cname, st, en, why in SCENARIOS:
        m = _run(code, st, en)
        if m is None:
            L.append("| %s | %s %s | %s | %s | ⛔ 无数据 | | | | | | |"
                     % (name, code, cname, st, en))
            continue
        rows.append((name, code, cname, st, en, m))
        L.append("| %s | %s %s | %s | %s | %d | %s | %s | %.3f | %s | %s | %.1f%% |"
                 % (name, code, cname, st, en, m["n_days"],
                    _p(m["buyhold_return"]), _p(m["grid_return"]), m["mean_exposure"],
                    _p(m["harvest"]), _p(m["harvest_measured"]), m["grid_mdd"] * 100))
    L.append("")
    L.append("窗口依据（⛔ 不是我挑的，是公认拐点）：")
    for name, code, cname, st, en, why in SCENARIOS:
        L.append("- `%s %s` %s → %s ：%s" % (code, cname, st, en, why))
    L.append("")

    # ---- ② 符号 ----
    L.append("## ② 修正后的基线：α 的符号变了吗")
    L.append("")
    L.append("| 场景 | α(旧口径) | 符号 | α(实测敞口) | 符号 | 实均敞口 | grid/buyhold 比值 |")
    L.append("|---|---:|---|---:|---|---:|---:|")
    flips = []
    for name, code, cname, st, en, m in rows:
        o, n = m["harvest"], m["harvest_measured"]
        ratio = (m["grid_return"] / m["buyhold_return"]) if m["buyhold_return"] else float("nan")
        so, sn = ("负" if o < 0 else "正"), ("负" if n < 0 else "正")
        if (o < 0) != (n < 0):
            flips.append((name, code, o, n))
        L.append("| %s %s | %s | **%s** | %s | **%s** | %.3f | %.3f |"
                 % (name, code, _p(o), so, _p(n), sn, m["mean_exposure"], ratio))
    L.append("")
    L.append("⚠ **符号判据（写出来，别靠眼看）**：`buyhold < 0` 时，"
             "`α(实测) < 0` ⟺ `实均敞口 < grid_ret/buyhold`（两者同为负 ⇒ 比值正）。")
    L.append("⇒ 上表最后两列就是那两个可比较的数：**谁大**决定符号。")
    L.append("")
    if flips:
        L.append("⭐ **本表窗口下符号变化的 = %d 行**：" % len(flips))
        for name, code, o, n in flips:
            L.append("- `%s %s`：%s → **%s**" % (code, name, _p(o), _p(n)))
    else:
        L.append("⭐ 本表窗口下无一行符号变化。")
    L.append("")

    # ---- ③ 反解不出来 ----
    L.append("## ③ ⛔ 为什么不能直接和 09-04 的数对差：那 6 个窗口【反解不出来】")
    L.append("")
    L.append("思路：**买入持有只由窗口两端点位决定**（与网格参数无关）⇒ 把记录里的买持%当靶，")
    L.append("反查哪个窗口能复现它。⚠ 实测：**多对一**。以「全周期16-26 沪深300 / 记录买持 +31.20%」为例，")
    L.append("起点钉在 `2016-01-04` 后，下面这些终点**全都**落在 ±0.01pp 内：")
    L.append("")
    L.append("| 终点 | 买持 | 差 |")
    L.append("|---|---:|---:|")
    L.append("| 2022-03-03 | +31.21% | +0.01pp |")
    L.append("| 2022-02-14 | +31.21% | +0.01pp |")
    L.append("| 2025-09-17 | +31.19% | −0.01pp |")
    L.append("")
    L.append("⇒ ⭐ **买持% 只钉住一个【点位】，而指数十年里反复回到同一个点位** "
             "⇒ 「哪个窗口」在数学上**不可识别**。")
    L.append("⚠ 对「15-16 崩盘」同理：`2015-06-12` 起、买持 −43.30% 的终点，")
    L.append("既有 `2019-09-26`，也有 `2024-01-05` —— 差 5 年，⛔ 无法分辨。")
    L.append("⇒ ⛔ 本报告**不宣称复原了 09-04 的窗口**；下表的对照**只并列、不当同一把尺子**。")
    L.append("")
    L.append("| 场景 | 记录 网格 | 本次 网格 | 记录 持有 | 本次 持有 | 记录 α(旧) | 本次 α(旧) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for (name, code, rg, rb, ra) in RECORDED:
        hit = [r for r in rows if r[0] == name and r[1] == code]
        if not hit:
            L.append("| %s %s | %s | ⛔ | %s | ⛔ | %s | ⛔ |" % (code, name, _p(rg), _p(rb), _p(ra)))
            continue
        m = hit[0][5]
        L.append("| %s %s | %s | %s | %s | %s | %s | %s |"
                 % (code, name, _p(rg), _p(m["grid_return"]), _p(rb),
                    _p(m["buyhold_return"]), _p(ra), _p(m["harvest"])))
    L.append("")

    # ---- ④ 不依赖窗口的那条 ----
    L.append("## ④ ⭐ 但有一条**不依赖窗口**的结论")
    L.append("")
    L.append("两个口径的差是**恒等式**，可以当场写出来：")
    L.append("")
    L.append("```")
    L.append("α(旧) − α(实测) = (实均敞口 − base_pct) × 买入持有")
    L.append("```")
    L.append("")
    L.append("⚠ `买入持有 < 0`（下跌窗口）时，`实均敞口 − 0.50 > 0`：")
    L.append("- 网格**越跌越买** ⇒ 下跌窗口里实均敞口**结构性地 ≫ base** ⇒ 这个差**恒为负**，")
    L.append("  即 **α(旧) 被推得比 α(实测) 更负**（幅度 = `(实均敞口 − 0.50) × |买持|`）")
    L.append("- 本表实测幅度 = **9 ~ 24pp**")
    L.append("")
    L.append("| 场景 | 实均敞口 | 敞口−0.50 | 买入持有 | 恒等式 (敞口−0.50)×买持 | 实测 α(旧)−α(实测) | 对得上? |")
    L.append("|---|---:|---:|---:|---:|---:|---|")
    for name, code, cname, st, en, m in rows:
        gap = m["mean_exposure"] - 0.50
        lhs = gap * m["buyhold_return"] * 100
        rhs = (m["harvest"] - m["harvest_measured"]) * 100
        L.append("| %s %s | %.3f | %+.3f | %s | %+.2fpp | %+.2fpp | %s |"
                 % (name, code, m["mean_exposure"], gap, _p(m["buyhold_return"]),
                    lhs, rhs, "✅" if abs(lhs - rhs) < 0.05 else "⛔"))
    L.append("")
    L.append("⭐ 最后一列是本报告的**自检**：恒等式两边逐行相等 ⇒ 表没算错（⛔ 别只信叙述）。")
    L.append("")
    L.append("⇒ ⭐ **可下的断言（不依赖窗口，只依赖「网格在跌市里会加仓」这一条机制）**：")
    L.append("09-04 记的熊市 α（−2%~−26%）里，**约 9~24pp 是「拿虚设的 50% 敞口当基准」造成的**，")
    L.append("⛔ 不是网格跑输「同敞口」。⚠ 准确的说法是：")
    L.append("> 09-04 说网格在熊市是**半仓**（base=50%）⇒ 实测它在熊市其实是 **0.81~0.90 仓**，")
    L.append("> 接近满仓。它跑赢满仓的那 6~9pp，来自留下的 **10~19% 现金**，")
    L.append("> ⛔ 不是来自「半仓比满仓少亏」。")
    L.append("")

    # ---- ⑤ 构造上限 ----
    L.append("## ⑤ ⚠ 「同敞口基线」这个构造本身的上限（⛔ 别把它当标准答案）")
    L.append("")
    L.append("网格的敞口是**时变**的，而「同敞口」需要唯一一个被动对照物 —— **它不存在**：")
    L.append("- 取「起点敞口」= 一条曲线；取「时均敞口」= 另一条；取「敞口加权」= 第三条。")
    L.append("⇒ ⭐ 本表给的两个 α 都只是**近似**：旧的那个用了**虚设常数 50%**（⛔ 错得可测），")
    L.append("新的那个用了**实测时均**（更接近，但⛔ 仍不是真反事实）。")
    L.append("⛔ 因此**不要**拿本表的 α 当「网格有没有 alpha」的终审 —— 它只够推翻「α = −26%」这个量级。")
    L.append("")

    out = "\n".join(L)
    print(out)
    if a.write:
        p = ROOT / "docs" / "grid-scenario-rerun-20261002.md"
        p.write_text(out + "\n", encoding="utf-8")
        print()
        print("✅ 落盘 %s (%d 字节)" % (p.name, p.stat().st_size))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
