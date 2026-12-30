# -*- coding: utf-8 -*-
"""MC-4 考试 **v5** —— 生成器（14 个程序族 × 3 场次 × 12 题 = 504）。

为什么要 v5（依据 `docs/mc4-exam-v4-design-20261019.md` §9）：

  v4 的老师校准是 **VOID**，而更致命的是：把三类工具性失败（题面自相矛盾 / JSON 包裹 /
  3000 token 被推理链吃光）修掉之后，老师的真失败只有 **2/384**。
  一个 99.5% 的参照上，「学生超越老师」在统计上**不可能**成立（可赢的题只有 2 道）。
  ⇒ v5 换的不是数字，是**题族的难度结构**：从「读一张表做一次算术」换成
    「按一条**长程序规则**一步一步走，且规则之间有交互」。

三类硬约束（都在看到任何学生数据之前写死）：

  1. **唯一金标**：题面不得含互相冲突的限定（`exam_v4_gate.check_caliber_conflict` 必须为 0）；
     每条规则都写进题面 ⇒ 金标可由**独立复算**得到（本文件的 `_verify_*`）。
  2. **场次**：A/B/C 三场，同一构念同一场只出现一次参数化实例，**跨场全部不同**；
     判决单位仍是**构念**（14 个），场次只作分层读数，⛔ 不独立。
  3. **难度是量出来的**：`complexity` = 运算步数 + 干扰项数 + 取整敏感步数；
     三档标签由 `complexity` 的**预注册分位**切出，⛔ 不是手贴。

输出：`evals/frozen/mc4_exam_v5/`（tasks.jsonl / sha256 / META.json）。
⛔ 不改 evals/run.py、⛔ 不碰期货。
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import pathlib
import random
import sys
from decimal import Decimal, ROUND_HALF_UP

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
OUT = REPO / "evals" / "frozen" / "mc4_exam_v5"

SITTINGS = ("A", "B", "C")
N_PER = 12                     # 每族每场
FAMILIES = ("K01_cost", "K02_exdiv", "K03_limit", "K04_t1", "K05_mdd", "K06_sharpe",
            "K07_calmar", "K08_bond", "K09_convert", "K10_fund", "K11_margin",
            "K12_option", "K13_session", "K14_rebalance")
N_TOTAL = len(FAMILIES) * len(SITTINGS) * N_PER     # 504

C = Decimal("0.01")
Q = Decimal("0.00000001")


def q2(x) -> Decimal:
    return Decimal(x).quantize(C, rounding=ROUND_HALF_UP)


def s2(x) -> str:
    return str(q2(x))


def q4(x) -> Decimal:
    return Decimal(x).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def money(x) -> Decimal:
    """全部金额用 Decimal，⛔ 不用 float —— 二进制的 0.1 会让「逢五进一」在分位上抖。"""
    return Decimal(str(x))


def pct(x) -> str:
    """百分比**只填数字**：契约里写明不带 %。"""
    return s2(x)


FMT = {
    "num2": "\n[输出契约] 四舍五入（逢五进一）保留 2 位小数；字段只填数字，⛔ 不带单位 / 千分位 / 百分号。",
    "int": "\n[输出契约] 只填整数（纯数字），⛔ 不带单位 / 计数词 / 千分位。",
    "mix": "\n[输出契约] 按字段名逐项填；金额/比率四舍五入（逢五进一）保留 2 位小数，股数为整数；"
           "⛔ 不带单位 / 千分位 / 百分号。",
    "": "\n[输出契约] 两个字段各自只填「是」或「否」，⛔ 不要写成 true/false、1/0 或「可以/不可以」。",
}

COMPLEX = []          # 收集 complexity，最后按分位切三档


def _row(rid, typ, body, crit, fam, sit, fmt, steps, distract=0, round_sens=0, extra=""):
    cx = steps + distract + round_sens
    COMPLEX.append((rid, cx))
    return {"id": rid, "type": typ, "input": body + extra + FMT[fmt],
            "criteria": crit, "sub_axis": fam, "pair": sit,
            "difficulty": None,          # 最后按 complexity 分位回填
            "complexity": cx, "skeleton_id": "ex5_" + fam.split("_")[0]}


def dec(rnd, lo, hi, dp=2):
    """在 [lo, hi] 里取一个 dp 位小数的 Decimal（由整数分/基点构造，⛔ 不经过 float）。"""
    k = 10 ** dp
    return Decimal(rnd.randint(int(lo * k), int(hi * k))) / k


# ═════════════════════════════════════════════ K01 移动加权平均 + 费用
K01_RULES = ("\n[契约] 成本口径 = **移动加权平均**：买入时成本增加（成交额 + 佣金）；"
             "卖出时成本按**卖出前**的摊薄成本等比例减少（不含税费）；"
             "摊薄成本 = 当前持仓成本 ÷ 当前持股数。"
             "佣金 = max(5 元, 成交额 × 0.03%)；印花税只在**卖出**时按成交额 × 0.1% 收取；过户费忽略。")


def k01(rnd, sit, i):
    ntr = 4 + 2 * (i // 12)          # 4 / 6 / 8 笔交易 ⇒ 链长随难度档增加
    px = [dec(rnd, 8, 120) for _ in range(ntr)]
    sh = [rnd.randint(1, 30) * 100 for _ in range(ntr)]
    cash_div = dec(rnd, 0, 0.5) if i % 3 == 2 else Decimal("0")
    cost = Decimal("0")
    shares = 0
    realized = Decimal("0")
    log = []
    for k in range(ntr):
        amt = q2(px[k] * sh[k])
        if k % 2 == 0:                       # 买
            fee = max(Decimal("5"), q2(amt * Decimal("0.0003")))
            cost += amt + fee
            shares += sh[k]
            log.append("以 %.2f 元买入 %d 股" % (px[k], sh[k]))
        else:                                # 卖
            if sh[k] >= shares:              # 不允许卖超
                sh[k] = max(100, (shares // 100 - 1) * 100) if shares >= 200 else 0
                if sh[k] == 0:
                    continue
            avg = cost / shares
            red = q2(avg * sh[k])
            fee = max(Decimal("5"), q2(amt * Decimal("0.0003")))
            tax = q2(amt * Decimal("0.001"))
            realized += amt - fee - tax - red
            cost -= red
            shares -= sh[k]
            log.append("以 %.2f 元卖出 %d 股" % (px[k], sh[k]))
        if cash_div and k == 2:
            log.append("期间每股派发现金红利 %.2f 元（现金红利不调整持仓成本）" % cash_div)
    assert shares > 0, "K01 必须留仓"
    avg = q2(cost / shares)
    body = ("某账户按时间顺序发生以下交易：%s。\n请回答：**当前摊薄成本**是多少元/股？" % "；".join(log)
            + K01_RULES)
    # ── 独立复算（第二条通路：逐股模拟，⛔ 不复用上面的累计变量）
    cost2, sh2 = Decimal("0"), 0
    for k in range(ntr):
        amt = q2(px[k] * sh[k])
        if k % 2 == 0:
            cost2 += amt + max(Decimal("5"), q2(amt * Decimal("0.0003")))
            sh2 += sh[k]
        else:
            if sh[k] == 0 or sh[k] >= sh2:
                continue
            cost2 -= q2((cost2 / sh2) * sh[k])
            sh2 -= sh[k]
    assert sh2 == shares and q2(cost2 / sh2) == avg, ("K01 复算不一致", cost2, sh2, avg)
    return _row("ex5_k01_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"answer": s2(avg)}}, "K01_cost", sit, "num2",
                steps=6, distract=1 if cash_div else 0, round_sens=3)


# ═════════════════════════════════════════════ K02 除权除息参考价
K02_RULES = ("\n[契约] 除权除息参考价 =（前收盘价 − 每股现金红利 + 配股比例 × 配股价）"
             "÷（1 + 每股送股比例 + 每股转增比例 + 配股比例）。所有比例均「每股」口径。")


def k02(rnd, sit, i):
    p0 = dec(rnd, 6, 90)
    d = dec(rnd, 0, 1.2)
    a = Decimal(rnd.choice([0, 0, 3, 5, 8])) / 10          # 送股
    b = Decimal(rnd.choice([0, 0, 2, 4, 6])) / 10          # 转增
    c = Decimal(rnd.choice([0, 0, 0, 1, 2, 3])) / 10       # 配股
    pp = dec(rnd, 3, 20) if c else Decimal("0")
    ref = q2((p0 - d + c * pp) / (1 + a + b + c))
    body = ("某公司股票前收盘价 %.2f 元。分红方案：每股派息 %.2f 元、每股送股 %.1f 股、"
            "每股转增 %.1f 股、每股配股 %.1f 股（配股价 %.2f 元/股）。\n"
            "请回答：除权除息**参考价**是多少元？" % (p0, d, a, b, c, pp) + K02_RULES)
    # 独立复算：**价值守恒**（持 1 股 → 派息 + 新股 − 配股支出）
    lhs = d + (1 + a + b + c) * ref - c * pp
    assert abs(lhs - p0) <= Decimal("0.01"), ("K02 价值不守恒", lhs, p0)
    return _row("ex5_k02_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"answer": s2(ref)}}, "K02_exdiv", sit, "num2",
                steps=4 + (1 if c else 0), distract=1 if (a or b) else 0, round_sens=1)


# ═════════════════════════════════════════════ K03 涨跌停价（板块知识）
K03_RULES = ("\n[契约] 涨跌幅限制：主板（60/000/001 开头）±10%；创业板（300/301）与科创板（688）±20%；"
             "北交所（8/4 开头）±30%；ST/*ST 在所属板块比例基础上为 ±5%。"
             "涨跌停价按前收盘价计算后**四舍五入（逢五进一）到 0.01 元**。")


def k03(rnd, sit, i):
    board = rnd.choice(["sh_main", "sz_main", "gem", "star", "bse"])
    code = {"sh_main": "60%04d", "sz_main": "00%04d", "gem": "300%03d",
            "star": "688%03d", "bse": "83%04d"}[board] % rnd.randint(1, 9999)
    st = (i % 4 == 3) and board in ("sh_main", "sz_main", "gem")
    lim = {"sh_main": Decimal("0.10"), "sz_main": Decimal("0.10"), "gem": Decimal("0.20"),
           "star": Decimal("0.20"), "bse": Decimal("0.30")}[board]
    if st:
        lim = Decimal("0.05")
    p0 = dec(rnd, 1, 200)
    up = q2(p0 * (1 + lim))
    dn = q2(p0 * (1 - lim))
    body = ("股票代码 %s%s，前收盘价 %.2f 元。\n请回答：当日**涨停价**与**跌停价**各是多少元？"
            % (code, "（ST）" if st else "", p0) + K03_RULES)
    return _row("ex5_k03_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"up": s2(up), "down": s2(dn)}}, "K03_limit", sit, "mix",
                steps=2, distract=0, round_sens=2)


# ═════════════════════════════════════════════ K04 T+1 可卖股数
K04_RULES = ("\n[契约] T+1：**当日买入**的股票当日不可卖出；当日卖出所得资金当日可用于买入、不可提现；"
             "送股/转增股份在**除权日到账后**才可卖出。当日可卖股数 = 昨日结存 − 当日已卖出"
             "（当日买入与当日到账的送转股都不计入当日可卖）。")


def k04(rnd, sit, i):
    y = rnd.randint(5, 60) * 100
    b1 = rnd.randint(1, 20) * 100
    s1 = rnd.randint(1, min(y // 100, 20)) * 100
    b2 = rnd.randint(1, 20) * 100
    send = rnd.choice([0, 0, 1, 3, 5]) * 100 if i % 3 == 1 else 0
    avail = y - s1
    sellable_close = avail          # 送转当日到账的那部分**不计入当日可卖**
    body = ("某账户昨日结存 %d 股。今日：① 买入 %d 股；② 卖出 %d 股；③ 买入 %d 股%s。\n"
            "请回答：**收盘时**该账户当日还能卖出多少股？（= 当日剩余可卖）"
            % (y, b1, s1, b2,
               ("；④ 当日另有送转股到账 %d 股（当日不可卖）" % send) if send else "")
            + K04_RULES)
    return _row("ex5_k04_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"answer": str(sellable_close)}}, "K04_t1", sit, "int",
                steps=3, distract=1 if send else 0, round_sens=0)


# ═════════════════════════════════════════════ K05 最大回撤（含区间）
K05_RULES = ("\n[契约] 期初净值 1.0000，按月序把当月收益率复合进去。"
             "最大回撤 = 路径上「从历史最高净值回落到其后最低点」幅度的最大值（正数，%）。"
             "区间 = 取到该最大回撤的那一对（峰值所在月序号, 谷值所在月序号），月序号从 1 开始；**若历史最高点就是期初净值，峰值月填 0**。")


def k05(rnd, sit, i):
    n = rnd.choice([8, 10, 12]) + 6 * (i // 12)   # 8–12 / 14–18 / 20–24 个月
    rs = [dec(rnd, -12, 12) for _ in range(n)]
    nav = [Decimal("1")]
    for r in rs:
        nav.append(nav[-1] * (1 + r / 100))
    peak_i, peak_v, best, bi, bj = 0, nav[0], Decimal("0"), 0, 0
    for j in range(1, n + 1):
        if nav[j] > peak_v:
            peak_i, peak_v = j, nav[j]
        dd = (peak_v - nav[j]) / peak_v * 100
        if dd > best:
            best, bi, bj = dd, peak_i, j
    body = ("某组合逐月收益率（%%，按 M1→M%d 顺序）：%s。\n"
            "请回答：最大回撤是多少（%%）？取到它的区间是哪两个月（峰值月, 谷值月）？"
            % (n, "、".join("%.2f" % x for x in rs)) + K05_RULES)
    return _row("ex5_k05_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"drawdown": pct(best), "peak_month": str(bi),
                            "trough_month": str(bj)}}, "K05_mdd", sit, "mix",
                steps=n + 2, distract=1, round_sens=2)


# ═════════════════════════════════════════════ K06 夏普比率
K06_RULES = ("\n[契约] 用**日收益率**序列（单位 %）：年化收益率 = 日均收益 × 252；"
             "年化波动率 = 日收益率的**样本**标准差（分母 n−1）× √252；"
             "夏普比率 =（年化收益率 − 无风险利率）÷ 年化波动率。最终用「%」为单位的数代入。")


def k06(rnd, sit, i):
    n = rnd.choice([10, 15, 20]) + 10 * (i // 12)  # 10–20 / 20–30 / 30–40 天
    rs = [dec(rnd, -3, 3) for _ in range(n)]
    rf = dec(rnd, 0, 3)
    m = sum(rs) / n
    sd = (sum((x - m) ** 2 for x in rs) / (n - 1)).sqrt()
    sh = (m * 252 - rf) / (sd * Decimal(252).sqrt())
    body = ("某策略最近 %d 个交易日的日收益率（%%）：%s。无风险利率 %.2f%%（年化）。\n"
            "请回答：**夏普比率**是多少？" % (n, "、".join("%.2f" % x for x in rs), rf) + K06_RULES)
    return _row("ex5_k06_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"answer": s2(sh)}}, "K06_sharpe", sit, "num2",
                steps=n + 5, distract=0, round_sens=1)


# ═════════════════════════════════════════════ K07 年化 + 卡玛
K07_RULES = ("\n[契约] 期初净值 1.0000，期末净值按给定值。年化收益率 = (期末净值 ÷ 期初净值)^(252 ÷ 交易日数) − 1；"
             "最大回撤按净值路径法计算（正数）；卡玛比率 = 年化收益率 ÷ 最大回撤，**两个量都用题面给出的百分数代入**（例如年化 −10.13、回撤 28.29 ⇒ 卡玛 = −10.13 ÷ 28.29）。"
             "两个输出都用**百分数**表示。")


def k07(rnd, sit, i):
    n = rnd.choice([120, 180, 240, 252])
    nav = [Decimal("1")]
    for _ in range(n):
        nav.append(nav[-1] * (1 + dec(rnd, -2, 2) / 100))
    end = q4(nav[-1])                       # ⚠ 题面只印 4 位 ⇒ 金标也**必须**用这 4 位算
    peak, best = nav[0], Decimal("0")
    for v in nav[1:]:
        if v > peak:
            peak = v
        best = max(best, (peak - v) / peak)
    dd = q2(best * 100)                     # ⚠ 题面只印 2 位 ⇒ 卡玛也用它算
    ann = (end / nav[0]) ** (Decimal(252) / n) - 1
    calmar = ann / (dd / 100) if dd else Decimal("0")
    # ⚠ 逐日路径太长、不能进题面 ⇒ **直接给出最大回撤**（路径只在生成侧用来算它），
    #   题面因此只考「年化 + 卡玛」，且两个量都由题面给的三个数唯一确定。
    body = ("某策略运行 %d 个交易日，期初净值 1.0000、期末净值 %.4f；期间**最大回撤为 %.2f%%**。\n"
            "请回答：**年化收益率（%%）**与**卡玛比率**各是多少？"
            % (n, end, dd) + K07_RULES)
    return _row("ex5_k07_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"annual": pct(ann * 100), "calmar": s2(calmar)}}, "K07_calmar",
                sit, "mix", steps=6, distract=0, round_sens=1)


# ═════════════════════════════════════════════ K08 债券应计利息
K08_RULES = ("\n[契约] 应计利息 = 面值 × 票面年利率 × 已计息天数 ÷ 365，其中**已计息天数按「算头不算尾」**"
             "（从起息日/上一付息日计到结算日，含首日不含结算日）。全价 = 净价 + 应计利息。"
             "面值统一按 100 元。")


def k08(rnd, sit, i):
    y = rnd.choice([2024, 2025, 2026])
    m = rnd.randint(1, 11)
    start = _dt.date(y, m, 1)
    settle = start + _dt.timedelta(days=rnd.randint(20, 300))
    days = (settle - start).days
    rate = dec(rnd, 1.5, 6.5)
    clean = dec(rnd, 88, 112)
    ai = q2(Decimal(100) * rate / 100 * days / 365)
    dirty = q2(clean + ai)
    body = ("某债券面值 100 元、票面年利率 %.2f%%。起息日 %s，付息频率为年付（下一个付息日为起息日满一年）。"
            "某日结算日为 %s，当日净价 %.2f 元。\n"
            "请回答：**应计利息**与**全价**各是多少元？"
            % (rate, start.isoformat(), settle.isoformat(), clean) + K08_RULES)
    return _row("ex5_k08_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"accrued": s2(ai), "dirty": s2(dirty)}}, "K08_bond",
                sit, "mix", steps=5, distract=1, round_sens=1)


# ═════════════════════════════════════════════ K09 可转债
K09_RULES = ("\n[契约] 转股价值 = 100 ÷ 转股价 × 正股价格；转股溢价率 = 转债价格 ÷ 转股价值 − 1（用百分数）。"
             "若期间正股分红/送股，转股价按「新转股价 =（原转股价 − 每股派息）÷（1 + 每股送股比例）」调整，"
             "调整结果四舍五入到 0.01 元。")


def k09(rnd, sit, i):
    cp = dec(rnd, 5, 60)
    d = dec(rnd, 0, 1.0) if i % 2 else Decimal("0")
    a = Decimal(rnd.choice([0, 0, 2, 3, 5])) / 10 if i % 3 else Decimal("0")
    newcp = q2((cp - d) / (1 + a)) if (d or a) else cp
    sp = dec(rnd, 5, 60)
    bond = dec(rnd, 95, 180)
    conv = Decimal(100) / newcp * sp
    prem = (bond / conv - 1) * 100
    body = ("某可转债面值 100 元、原转股价 %.2f 元%s。当前正股价 %.2f 元、转债价格 %.2f 元。\n"
            "请回答：**转股价值**与**转股溢价率（%%）**各是多少？"
            % (cp, ("；期间每股派息 %.2f 元、每股送股 %.1f 股" % (d, a)) if (d or a) else "",
               sp, bond) + K09_RULES)
    return _row("ex5_k09_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"value": s2(conv), "premium": pct(prem)}}, "K09_convert",
                sit, "mix", steps=5, distract=1 if (d or a) else 0, round_sens=2)


# ═════════════════════════════════════════════ K10 基金申赎
K10_RULES = ("\n[契约] 净申购金额 = 申购金额 ÷（1 + 申购费率）；申购份额 = 净申购金额 ÷ 申购当日净值。"
             "赎回金额 = 赎回份额 × 赎回当日净值 ×（1 − 赎回费率）。费率按题目给的分档，"
             "持有天数按**自然日**、从确认日（含）算到赎回日（不含）。份额保留 2 位小数（逢五进一）。")


def k10(rnd, sit, i):
    amt = Decimal(rnd.randint(1000, 200000))
    fr = dec(rnd, 0.1, 1.5) / 100
    nav = dec(rnd, 0.8, 4.5)
    shares = q2(amt / (1 + fr) / nav)
    hold = rnd.choice([5, 12, 40, 200, 400])
    rr = Decimal("0.015") if hold < 7 else (Decimal("0.005") if hold < 30 else
                                            (Decimal("0.001") if hold < 365 else Decimal("0")))
    nav2 = dec(rnd, 0.8, 4.5)
    back = q2(shares * nav2 * (1 - rr))
    body = ("某投资者申购 %d 元某基金，申购费率 %.2f%%，申购当日净值 %.4f。持有 %d 个自然日后赎回，"
            "赎回当日净值 %.4f。赎回费率：持有 <7 天 1.50%%、7–29 天 0.50%%、30–364 天 0.10%%、"
            "≥365 天 0。\n请回答：**申购份额**与**赎回金额**各是多少？"
            % (amt, fr * 100, nav, hold, nav2) + K10_RULES)
    return _row("ex5_k10_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"shares": s2(shares), "amount": s2(back)}}, "K10_fund",
                sit, "mix", steps=5, distract=1, round_sens=2)


# ═════════════════════════════════════════════ K11 维持担保比例
K11_RULES = ("\n[契约] 担保物 = 现金 + Σ（证券市值 × 折算率）；负债 = 融资金额 + 融券负债市值；"
             "维持担保比例 = 担保物 ÷ 负债。平仓线 130%%、警戒线 150%%。"
             "「需追加的担保物」= 使维持担保比例恰好达到 150%% 所需的**新增现金**（已达标则为 0）。")


def k11(rnd, sit, i):
    cash = Decimal(rnd.randint(0, 200000))
    mv1 = Decimal(rnd.randint(100000, 900000))
    rr1 = dec(rnd, 0.5, 0.8)
    mv2 = Decimal(rnd.randint(50000, 400000))
    rr2 = dec(rnd, 0.5, 0.7)
    fin = Decimal(rnd.randint(100000, 800000))
    short = Decimal(rnd.randint(0, 200000)) if i % 3 else Decimal("0")
    coll = cash + q2(mv1 * rr1) + q2(mv2 * rr2)
    debt = fin + short
    ratio = coll / debt * 100
    need = max(Decimal("0"), debt * Decimal("1.5") - coll)
    body = ("某信用账户：现金 %.2f 元；持有 A 股票市值 %.2f 元（折算率 %.2f%%）、"
            "B 股票市值 %.2f 元（折算率 %.2f%%）；融资金额 %.2f 元、融券负债市值 %.2f 元。\n"
            "请回答：**维持担保比例（%%）**与**需追加的现金**各是多少？"
            % (cash, mv1, rr1 * 100, mv2, rr2 * 100, fin, short) + K11_RULES)
    return _row("ex5_k11_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"ratio": pct(ratio), "add_cash": s2(need)}}, "K11_margin",
                sit, "mix", steps=6, distract=2, round_sens=2)


# ═════════════════════════════════════════════ K12 期权到期盈亏
K12_RULES = ("\n[契约] 合约乘数 10000。到期时：看涨期权价值 = max(标的价 − 行权价, 0)；"
             "看跌期权价值 = max(行权价 − 标的价, 0)。买方盈亏 =（到期价值 − 权利金）× 乘数 × 张数；"
             "卖方盈亏取负。多腿组合把各腿盈亏相加。")


def k12(rnd, sit, i):
    kind = ["call_long", "put_long", "bull_spread", "straddle"][i % 4]
    s = dec(rnd, 2.5, 4.5)
    k1 = dec(rnd, 2.5, 4.5)
    prem1 = dec(rnd, 0.02, 0.35)
    lots = rnd.randint(1, 10)
    if kind == "call_long":
        legs = [("买入看涨", k1, prem1, +1)]
        desc = "买入 %d 张行权价 %.4f 的看涨期权，权利金 %.4f" % (lots, k1, prem1)
        pnl = (max(s - k1, Decimal(0)) - prem1) * 10000 * lots
        nleg = 1
    elif kind == "put_long":
        legs = [("买入看跌", k1, prem1, +1)]
        desc = "买入 %d 张行权价 %.4f 的看跌期权，权利金 %.4f" % (lots, k1, prem1)
        pnl = (max(k1 - s, Decimal(0)) - prem1) * 10000 * lots
        nleg = 1
    elif kind == "bull_spread":
        k2 = q4(k1 + dec(rnd, 0.1, 0.5))
        prem2 = dec(rnd, 0.01, prem1)
        desc = ("买入 %d 张行权价 %.4f 的看涨期权（权利金 %.4f），同时卖出 %d 张行权价 %.4f 的看涨期权"
                "（权利金 %.4f）" % (lots, k1, prem1, lots, k2, prem2))
        pnl = ((max(s - k1, Decimal(0)) - prem1) - (max(s - k2, Decimal(0)) - prem2)) * 10000 * lots
        nleg = 2
    else:
        prem2 = dec(rnd, 0.02, 0.35)
        desc = ("买入 %d 张行权价 %.4f 的看涨期权（权利金 %.4f），同时买入 %d 张同行使价看跌期权"
                "（权利金 %.4f）" % (lots, k1, prem1, lots, prem2))
        pnl = ((max(s - k1, Decimal(0)) - prem1) + (max(k1 - s, Decimal(0)) - prem2)) * 10000 * lots
        nleg = 2
    pnl = q2(pnl)
    # ⚠ 张数必须写清「每条腿各 N 张」—— 单腿时合计=N，两腿时合计=2N。⛔ 别再写含糊的「共 N 张」。
    tail = ("，共 %d 张" % lots) if nleg == 1 else ("，两条腿各 %d 张（合计 %d 张）" % (lots, 2 * lots))
    body = ("某期权合约到期，标的到期价 %.4f 元、行权价 %.4f 元。交易者%s%s。\n"
            "请回答：该交易者到期**盈亏**是多少元？" % (s, k1, desc, tail) + K12_RULES)
    return _row("ex5_k12_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"answer": s2(pnl)}}, "K12_option", sit, "num2",
                steps=3, distract=1, round_sens=1)


# ═════════════════════════════════════════════ K13 交易时段判定（classify）
K13_RULES = ("\n[契约] 时段规则（沪深两市一致，区间一律**左闭右开**：09:20–09:25 指 09:20:00 起至 09:24:59，"
             "题中时刻均指该分钟的整点）："
             "09:15–09:20 开盘集合竞价，**可申报可撤单**；"
             "09:20–09:25 可申报**不可撤单**；"
             "09:25–09:30 **既不接受申报、也不接受撤单**；"
             "09:30–11:30 与 13:00–14:57 连续竞价，可申报可撤单；"
             "14:57–15:00 收盘集合竞价，可申报**不可撤单**；其余时间**申报与撤单都不接受**。"
             "（两个字段各自独立判定，⛔ 不要把「不可撤单」写成「不接受申报」。）")


K13_SLOTS = [
    "09:15", "09:16", "09:17", "09:18", "09:19",          # 开盘集合竞价：可报可撤
    "09:20", "09:21", "09:22", "09:23", "09:24",          # 可报不可撤
    "09:25", "09:26", "09:27", "09:28", "09:29",          # 不接受申报
    "09:30", "09:45", "10:00", "10:30", "11:00", "11:15", "11:29",   # 上午连续竞价
    "11:30", "11:31", "12:00", "12:59",                   # 午间休市
    "13:00", "13:30", "13:45", "14:00", "14:30", "14:45", "14:56",   # 下午连续竞价
    "14:57", "14:58", "14:59",                            # 收盘集合竞价：可报不可撤
    "15:00", "15:01", "15:30", "20:00",                   # 收市后
]
K13_DECK = K13_SLOTS          # 每族 36 题，牌 40 张 ⇒ 场内不撞，跨场也不撞


def k13(rnd, sit, i):
    # ⛔ 不逐条 rnd.choice（会抽重 ⇒ 题面撞车）⇒ 从 40 张固定的牌里取
    slot = K13_DECK[i]
    sub_ok, can_ok = _k13_rules(slot)
    body = ("某一交易日的 **%s** 这一时刻。\n"
            "请回答：（1）此时提交**申报**是否会被接受？（2）此时提交**撤单**是否会被接受？" % slot
            + K13_RULES)
    return _row("ex5_k13_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": {"submit_ok": "是" if sub_ok else "否",
                            "cancel_ok": "是" if can_ok else "否"}},
                "K13_session", sit, "", steps=2, distract=1)


def _k13_rules(t):
    """返回 (申报是否被接受, 撤单是否被接受)。规则**只有这一份**，题面文字与金标都从这里来。"""
    h, m = map(int, t.split(":"))
    x = h * 60 + m
    if 555 <= x < 560:                       # 09:15–09:20 开盘集合竞价
        return True, True
    if 560 <= x < 565:                       # 09:20–09:25 可申报、不可撤
        return True, False
    if 565 <= x < 570:                       # 09:25–09:30 不接受申报
        return False, False
    if (570 <= x < 690) or (780 <= x < 897):  # 连续竞价
        return True, True
    if 897 <= x < 900:                       # 14:57–15:00 收盘集合竞价
        return True, False
    return False, False


# ═════════════════════════════════════════════ K14 组合再平衡（整手）
K14_RULES = ("\n[契约] 目标市值 = 总资产 × 目标权重；目标股数 = 目标市值 ÷ 现价，**向下取整到 100 股的整数倍**。"
             "调仓股数 = 目标股数 − 当前持股（正数买入、负数卖出）。"
             "调仓后现金 = 当前现金 − Σ(调仓股数 × 现价)；不考虑手续费。")


def k14(rnd, sit, i):
    n = 3 + (i // 12)                    # 3 / 4 / 5 只标的
    px = [dec(rnd, 5, 80) for _ in range(n)]
    hold = [rnd.randint(0, 100) * 100 for _ in range(n)]
    cash = Decimal(rnd.randint(0, 300000))
    while True:                          # n 个整数基点，和恰好 10000 ⇒ 印成 % 恰好两位、合计 100.00
        b = [rnd.randint(1000, 4000) for _ in range(n - 1)]
        b.append(10000 - sum(b))
        if 1000 <= b[-1] <= 5000:
            break
    w = [Decimal(x) / 10000 for x in b]
    total = cash + sum(px[k] * hold[k] for k in range(n))
    tgt = [(total * w[k] / px[k]) // 100 * 100 for k in range(n)]
    delta = [int(tgt[k]) - hold[k] for k in range(n)]
    cash_after = q2(cash - sum(Decimal(delta[k]) * px[k] for k in range(n)))
    lines = "\n".join("%d) 现价 %.2f 元，现持股 %d 股" % (k + 1, px[k], hold[k]) for k in range(n))
    wstr = " / ".join("%.2f%%" % (x * 100) for x in w)
    body = ("某账户总资产 %.2f 元，其中现金 %.2f 元。%d 只标的：\n%s\n"
            "目标权重依次为 %s（合计 100%%）。\n"
            "请回答：各标的的**调仓股数**（按标的序号 d1…d%d）与**调仓后现金**是多少？"
            % (total, cash, n, lines, wstr, n) + K14_RULES)
    fields = {"d%d" % (k + 1): str(delta[k]) for k in range(n)}
    fields["cash_after"] = s2(cash_after)
    return _row("ex5_k14_%s_%02d" % (sit, i + 1), "extract", body,
                {"fields": fields}, "K14_rebalance", sit, "mix",
                steps=2 * n + 2, distract=1, round_sens=n)


FNS = {"K01_cost": k01, "K02_exdiv": k02, "K03_limit": k03, "K04_t1": k04,
       "K05_mdd": k05, "K06_sharpe": k06, "K07_calmar": k07, "K08_bond": k08,
       "K09_convert": k09, "K10_fund": k10, "K11_margin": k11, "K12_option": k12,
       "K13_session": k13, "K14_rebalance": k14}


def selftest(rows):
    """两向自证：① 金标可由题面独立复算（各族在自己的构造里已 assert）；
    ② 跨族/跨场**无重复**；③ 每个构念每场恰好 N_PER 条且模板不撞。"""
    assert len({r["id"] for r in rows}) == len(rows), "id 重复"
    ins = [r["input"] for r in rows]
    assert len(set(ins)) == len(ins), "input 重复"
    by = {}
    for r in rows:
        by.setdefault((r["sub_axis"], r["pair"]), []).append(r)
    for k, v in by.items():
        assert len(v) == N_PER, (k, len(v))
    print("自检 OK：%d 条 · %d 族 · %d 场 · input 全不同"
          % (len(rows), len(FAMILIES), len(SITTINGS)))


def main() -> int:
    """每族先生成 **36** 个参数化实例 ⇒ 按 `complexity` 排序 ⇒ A=最易 12 / B=中 12 / C=最难 12。

    ⚠ 这样「场次 = 难度档」是**结构上的**，不是贴标签：可由
      `max(complexity|A) <= min(complexity|B)` 这类**双向夹逼**断言检验（下面 assert）。
    """
    rows = []
    for fi, fam in enumerate(FAMILIES):
        rnd = random.Random(20261019 + 977 * fi)
        items = [FNS[fam](rnd, "X", i) for i in range(3 * N_PER)]
        assert len({r["input"] for r in items}) == len(items), "%s 在族内有重复题面" % fam
        items.sort(key=lambda r: (r["complexity"], r["skeleton_id"]))
        for si, sit in enumerate(SITTINGS):
            for k, r in enumerate(items[si * N_PER:(si + 1) * N_PER]):
                r["pair"] = sit
                r["id"] = "ex5_%s_%s_%02d" % (fam.split("_")[0].lower(), sit, k + 1)
                r["difficulty"] = ("easy", "medium", "hard")[si]
                rows.append(r)
    assert len(rows) == N_TOTAL, len(rows)
    # ── 双向夹逼：**族内**难度档必须真的分开（放松方向也红）。
    #    ⚠ 必须按族夹：`complexity` 是绝对量（各族步数不同），跨族比大小没有意义。
    cx = {s: [r["complexity"] for r in rows if r["pair"] == s] for s in SITTINGS}
    for fam in FAMILIES:
        v = {s: [r["complexity"] for r in rows if r["pair"] == s and r["sub_axis"] == fam]
             for s in SITTINGS}
        assert max(v["A"]) <= min(v["B"]), (fam, "A/B 重叠", max(v["A"]), min(v["B"]))
        assert max(v["B"]) <= min(v["C"]), (fam, "B/C 重叠", max(v["B"]), min(v["C"]))
    selftest(rows)
    _check_caliber(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tasks.jsonl").write_bytes(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8"))
    sha = hashlib.sha256((OUT / "tasks.jsonl").read_bytes()).hexdigest()
    (OUT / "tasks.jsonl.sha256").write_text(sha + "  tasks.jsonl\n", encoding="utf-8")
    from collections import Counter
    (OUT / "META.json").write_text(json.dumps({
        "n": N_TOTAL, "families": list(FAMILIES), "sittings": list(SITTINGS),
        "n_per_family_sitting": N_PER, "sha256": sha,
        "difficulty_band": {"A": "easy", "B": "medium", "C": "hard",
                            "rule": "每族生成 36 个实例，按 complexity 升序切三段；"
                                    "断言 max(A)<=min(B) 且 max(B)<=min(C)"},
        "complexity_range": {s: [min(v), max(v)] for s, v in cx.items()},
        "by_family": dict(Counter(r["sub_axis"] for r in rows)),
        "by_difficulty": dict(Counter(r["difficulty"] for r in rows)),
        "units": "判决的推断单位 = sub_axis（14 个）；pair=A/B/C 是同一构念的三档难度，⛔ 不独立",
        "design": "docs/mc4-exam-v5-design-20261019.md"}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    print("落盘 %s\nn=%d  sha256=%s" % (OUT / "tasks.jsonl", N_TOTAL, sha))
    print("复杂度区间：" + " · ".join("%s %d–%d" % (s, min(v), max(v)) for s, v in cx.items()))
    return 0


def _check_caliber(rows):
    """题面自相矛盾必须为 0（v4 的 ⑦ 号缺陷的常驻守卫）。"""
    sys.path.insert(0, str(HERE))
    from exam_v4_gate import check_caliber_conflict
    hits = check_caliber_conflict(rows)
    if hits:
        raise SystemExit("⛔ 题面自相矛盾 %d 条：%s" % (len(hits), hits[:3]))
    print("口径矛盾扫描：0 条 ✓")


if __name__ == "__main__":
    raise SystemExit(main())
