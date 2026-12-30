# -*- coding: utf-8 -*-
"""MC-4 考试 v4 —— 试卷生成器（8 构念 × 2 卷 × 24 题 = 384）。

设计的全部依据见 `docs/mc4-exam-v4-design-20261019.md`。这里只写**落地规则**：

1. **输出契约由 `fmt` 生成**（`num/int/text/date`）—— 五轮探针里「契约漏贴」犯了两次，
   两次都让老师「看起来变弱」。这里用 `_row()` 强制贴，并用 assert 兜底。
2. **四舍五入 = 逢五进一**（`ROUND_HALF_UP`）。Python 的 `round()` 是银行家舍入，
   v4c 因此把 2 条模型的正确答案判成错。
3. **排序题的题面方向 = 金标方向**。v4c 的 4 条失败是金标倒序，模型是对的。
4. **口径写进题面**：运算基数、月份折算、母公司口径、平均余额的来源，全部显式。
5. `pair` 字段 = 卷别（`A`/`B`），`sub_axis` = 构念面（8 个，判决的推断单位）。

⛔ 只写 `evals/frozen/mc4_exam_v4/`。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import sqlite3
from decimal import Decimal, ROUND_HALF_UP

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
OUT = REPO / "evals" / "frozen" / "mc4_exam_v4"
DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
if not DB.is_file():
    DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/databases/market_data.db")

SESSIONS = ("S1_arith", "S2_longdoc", "S3_table", "S4_count",
            "S5_nav", "S6_position", "S7_tool", "S8_calendar")
VOLUMES = ("A", "B")
N_PER = 24            # 每卷每构念
N_TOTAL = len(SESSIONS) * len(VOLUMES) * N_PER   # 384

FMT = {
    "num": "\n[输出契约] 四舍五入（逢五进一）保留 2 位小数；字段只填数字，⛔ 不带单位 / 千分位 / 百分号。",
    "int": "\n[输出契约] 只填整数（纯数字），⛔ 不带单位 / 计数词 / 千分位。",
    "text": "\n[输出契约] 只填题目要求的那串字符本身，⛔ 不加引号 / 解释 / 单位。",
    "date": "\n[输出契约] 日期写成 YYYY-MM-DD（例：2026-09-30）。",
}


def _r(x, nd=2) -> str:
    q = Decimal(repr(round(float(x), 10))).quantize(Decimal("1." + "0" * nd), rounding=ROUND_HALF_UP)
    z = Decimal(0).quantize(q)
    return ("%." + str(nd) + "f") % (0.0 if q == z else q)


def _row(rid, typ, inp, crit, sess, vol, diff, fmt="num", extra=""):
    return {"id": rid, "type": typ, "input": inp + extra + FMT[fmt],
            "criteria": crit, "sub_axis": sess, "pair": vol,
            "difficulty": diff, "skeleton_id": "ex4_" + sess.lower()}


# ══════════════════════════════════════ S1 多步推导（口径全部写明）
def _s1(vol, n):
    rnd = random.Random(1000 + (0 if vol == "A" else 7))
    out = []
    for i in range(n):
        kind = i % 6
        d = ("easy", "medium", "hard")[i % 3]
        if kind == 0:
            X = round(rnd.uniform(40, 300), 2)
            r1 = round(rnd.uniform(-6, 15), 2)
            r2 = round(rnd.uniform(-6, 12), 2)
            txt = ("某公司 2024 年营业收入 %.2f 亿元。2025 年先发生主业变化，使收入"
                   "**在上一年基数上**变动 %.2f%%；随后发生并表，使收入"
                   "**在上一步结果的基础上**再变动 %.2f%%。"
                   "并表带来的增量是**乘法**关系（不是加在增速上的百分点）。"
                   "2025 年营业收入是多少亿元？" % (X, r1, r2))
            v = X * (1 + r1 / 100) * (1 + r2 / 100)
        elif kind == 1:
            X = round(rnd.uniform(50, 400), 2)
            g = round(rnd.uniform(-5, 20), 2)
            m0 = round(rnd.uniform(0.05, 0.2), 4)
            m1 = round(m0 + rnd.uniform(-0.03, 0.05), 4)
            txt = ("某公司 2024 年营业收入 %.2f 亿元，净利率 %.2f%%。2025 年营业收入"
                   "**在上年基础上**增长 %.2f%%，净利率变为 %.2f%%。"
                   "2025 年净利润是多少亿元？（净利润 = 营业收入 × 净利率）"
                   % (X, m0 * 100, g, m1 * 100))
            v = X * (1 + g / 100) * m1
        elif kind == 2:
            X = round(rnd.uniform(20, 200), 2)
            g = round(rnd.uniform(8, 30), 2)
            yrs = rnd.choice([2, 3, 4])
            txt = ("某公司基期营业收入 %.2f 亿元，此后 **%d 年**每年都按 %.2f%% 的"
                   "**年复合增长率**增长（每年在上一年基础上增长）。末年的营业收入是多少亿元？"
                   % (X, yrs, g))
            v = X * (1 + g / 100) ** yrs
        elif kind == 3:
            segs = [(round(rnd.uniform(10, 80), 2), round(rnd.uniform(-10, 25), 2)) for _ in range(3)]
            txt = ("某公司有三块业务，上年收入与本年增速分别是：%s。"
                   "公司整体营业收入的**加权**增速是多少（%%）？（权重 = 各业务上年收入）"
                   % ("、".join("业务%s 收入 %.2f 亿元、增速 %.2f%%" % (chr(65 + j), s[0], s[1])
                                for j, s in enumerate(segs))))
            old = sum(s[0] for s in segs)
            new = sum(s[0] * (1 + s[1] / 100) for s in segs)
            v = (new / old - 1) * 100
        elif kind == 4:
            X = round(rnd.uniform(60, 300), 2)
            gp = round(rnd.uniform(0.15, 0.45), 4)
            e1 = round(rnd.uniform(0.02, 0.08), 4)
            e2 = round(rnd.uniform(0.01, 0.06), 4)
            tx = rnd.choice([0.15, 0.25])
            txt = ("某公司 2025 年营业收入 %.2f 亿元，毛利率 %.2f%%，销售费用率 %.2f%%，"
                   "管理费用率 %.2f%%，所得税率 %.0f%%。净利润是多少亿元？"
                   "（净利润 = 营业收入 × (毛利率 − 销售费用率 − 管理费用率) × (1 − 所得税率)）"
                   % (X, gp * 100, e1 * 100, e2 * 100, tx * 100))
            v = X * (gp - e1 - e2) * (1 - tx)
        else:
            X = round(rnd.uniform(30, 200), 2)
            a = round(rnd.uniform(5, 25), 2)
            b = round(rnd.uniform(2, 15), 2)
            # ⚠ 2026-10-19 修：原来先把 2024 年营收 round 到 2 位再除 ⇒ 金标与
            #   「题面那两个率一次算到底」不一致（实测差 0.01）。题面从未要求中间取整
            #   ⇒ **中间不取整**，只在最终答案上取整。
            txt = ("某公司 2025 年营业收入 %.2f 亿元，比上年增长 %.2f%%。"
                   "2024 年营业收入**比上年**增长 %.2f%%。2023 年营业收入是多少亿元？"
                   % (X, a, b))
            v = X / (1 + a / 100) / (1 + b / 100)
        out.append(_row("ex4_s1_%s_%02d" % (vol, i + 1), "extract", txt,
                        {"fields": {"answer": _r(v)}}, "S1_arith", vol, d))
    return out


# ══════════════════════════════════════ S2 长文段
# ⚠ 2026-10-23（用户批准 D5）：原句「本题所有比率**一律**按合并口径」与下面的
#   「**母公司口径**的净利率是多少」**直接打架** ⇒ 48 条 S2 里那几条母公司题，
#   答合并口径与答母公司口径**都能自圆其说**（`exam_v5_verify.py` 头部记的就是这个实伤）。
#   ⇒ 删掉「一律」，改成「除非题目另行点名口径」；母公司题原样保留。
LD = ("\n[说明] 「母公司」与「合并」是两个口径；**除非题目另行点名口径，否则按合并口径**。"
      "境外收入包含在主营业务收入里。")
QS2 = [
    ("毛利率是多少（%）？（毛利率 = (营业收入 − 营业成本) ÷ 营业收入 × 100）",
     lambda v: (v["A"] - v["G"]) / v["A"] * 100),
    ("净利率是多少（%）？（净利率 = 归母净利润 ÷ 营业收入 × 100）", lambda v: v["B"] / v["A"] * 100),
    ("扣非净利率是多少（%）？（扣非净利率 = 扣非净利润 ÷ 营业收入 × 100）", lambda v: v["C"] / v["A"] * 100),
    ("研发费用率是多少（%）？（研发费用率 = 研发费用 ÷ 营业收入 × 100）", lambda v: v["E3"] / v["A"] * 100),
    ("期间费用率是多少（%）？（期间费用率 = 四项费用之和 ÷ 营业收入 × 100）",
     lambda v: (v["E1"] + v["E2"] + v["E3"] + v["E4"]) / v["A"] * 100),
    ("经营活动现金流量净额是归母净利润的多少倍？", lambda v: v["D"] / v["B"]),
    ("主营业务收入占营业收入的百分之多少（%）？", lambda v: v["A1"] / v["A"] * 100),
    ("扣非净利润占归母净利润的百分之多少（%）？", lambda v: v["C"] / v["B"] * 100),
    ("**母公司口径**的净利率是多少（%）？（= 母公司净利润 ÷ 母公司营业收入 × 100）",
     lambda v: v["PB"] / v["P"] * 100),
    ("境外收入占**主营业务收入**的百分之多少（%）？", lambda v: v["A3"] / v["A1"] * 100),
]


def _s2(vol, n):
    rnd = random.Random(2000 + (0 if vol == "A" else 7))
    out = []
    for i in range(n):
        A = round(rnd.uniform(60, 420), 2)
        G = round(A * rnd.uniform(0.55, 0.8), 2)
        B = round(A * rnd.uniform(0.04, 0.16), 2)
        C = round(B * rnd.uniform(0.75, 0.96), 2)
        D = round(B * rnd.uniform(0.6, 1.7), 2)
        A2o = round(A * rnd.uniform(0.01, 0.09), 2)
        A1 = round(A - A2o, 2)
        A3 = round(A1 * rnd.uniform(0.1, 0.4), 2)
        E1 = round(A * rnd.uniform(0.02, 0.08), 2)
        E2 = round(A * rnd.uniform(0.01, 0.06), 2)
        E3 = round(A * rnd.uniform(0.02, 0.09), 2)
        E4 = round(A * rnd.uniform(-0.01, 0.02), 2)
        P = round(A * rnd.uniform(0.4, 0.7), 2)
        PB = round(B * rnd.uniform(0.4, 0.95), 2)
        a = round(rnd.uniform(-10, 28), 2)
        b = round(rnd.uniform(-18, 35), 2)
        v = dict(A=A, G=G, B=B, C=C, D=D, A1=A1, A2=A2o, A3=A3, E1=E1, E2=E2, E3=E3, E4=E4,
                 P=P, PB=PB)
        Aprev = round(A / (1 + a / 100), 2)
        Bprev = round(B / (1 + b / 100), 2)
        q, f = QS2[(i + (0 if vol == "A" else 5)) % len(QS2)]
        txt = ("下面是某公司 2025 年年度报告（节选）。\n"
               "2025 年公司实现营业收入 %.2f 亿元，同比增长 %.2f%%；其中主营业务收入 %.2f 亿元，"
               "其他业务收入 %.2f 亿元；境外收入 %.2f 亿元。\n"
               "营业成本 %.2f 亿元。\n"
               "实现归属于上市公司股东的净利润 %.2f 亿元，同比增长 %.2f%%；"
               "扣除非经常性损益后归母净利润 %.2f 亿元。\n"
               "经营活动产生的现金流量净额 %.2f 亿元。\n"
               "期间费用中，销售费用 %.2f 亿元、管理费用 %.2f 亿元、研发费用 %.2f 亿元、"
               "财务费用 %.2f 亿元。\n"
               "母公司实现营业收入 %.2f 亿元，净利润 %.2f 亿元。\n"
               "上年同期（2024 年）公司实现营业收入 %.2f 亿元，归母净利润 %.2f 亿元。\n\n"
               "请回答：%s" % (A, a, A1, A2o, A3, G, B, b, C, D, E1, E2, E3, E4, P, PB,
                              Aprev, Bprev, q))
        out.append(_row("ex4_s2_%s_%02d" % (vol, i + 1), "extract", txt,
                        {"fields": {"answer": _r(f(v))}}, "S2_longdoc", vol,
                        ("easy", "medium", "hard")[i % 3], extra=LD))
    return out


# ══════════════════════════════════════ S3 大表聚合
BT = ("\n[契约补充] 涨跌幅/换手率单位为 %，成交额单位为亿元，PE 为倍。"
      "多个代码用**单个空格**分隔，**严格按题目要求的顺序**排列。")


def _s3(vol, n):
    rnd = random.Random(3000 + (0 if vol == "A" else 7))
    out = []
    for i in range(n):
        codes = rnd.sample(range(600000, 606000), 30)
        pct = [round(rnd.uniform(-9.5, 9.5), 2) for _ in range(30)]
        amt = [round(rnd.uniform(0.5, 60), 2) for _ in range(30)]
        tur = [round(rnd.uniform(0.1, 6), 2) for _ in range(30)]
        pe = [round(rnd.uniform(4, 90), 2) for _ in range(30)]
        byamt = sorted(range(30), key=lambda j: amt[j])
        bypct = sorted(range(30), key=lambda j: pct[j])
        kind = i % 6
        if kind == 0:
            T = rnd.choice([20, 30, 40, 50])
            q = "成交额最高的 10 只里，PE 低于 %d 的有几只？" % T
            g, fmt = str(sum(1 for j in byamt[-10:] if pe[j] < T)), "int"
        elif kind == 1:
            T = rnd.choice([10, 20, 30])
            q = "换手率高于 %d.00%% 且涨跌幅为正的股票有几只？" % T
            g, fmt = str(sum(1 for j in range(30) if tur[j] > T and pct[j] > 0)), "int"
        elif kind == 2:
            q = "涨跌幅最高的 5 只，其成交额合计是多少亿元？"
            g, fmt = _r(sum(amt[j] for j in bypct[-5:])), "num"
        elif kind == 3:
            q = "PE 最低的 8 只，其换手率的算术平均值是多少（%）？"
            g, fmt = _r(sum(tur[j] for j in sorted(range(30), key=lambda j: pe[j])[:8]) / 8), "num"
        elif kind == 4:
            q = ("成交额最高的 8 只里，涨跌幅为负的代码有哪些？"
                 "**按成交额从高到低**排列，空格分隔。")
            g = " ".join("%06d" % codes[j] for j in reversed(byamt[-8:]) if pct[j] < 0)
            fmt = "text"
        else:
            q = ("涨跌幅最高的 6 只，代码**按涨跌幅从高到低**排列，空格分隔。")
            g = " ".join("%06d" % codes[j] for j in reversed(bypct[-6:]))
            fmt = "text"
        body = "\n".join("| %06d | %+.2f | %.2f | %.2f | %.2f |"
                         % (codes[j], pct[j], amt[j], tur[j], pe[j]) for j in range(30))
        txt = ("下面是某日收盘后 30 只股票的行情表：\n"
               "| 代码 | 涨跌幅(%) | 成交额(亿元) | 换手率(%) | PE(倍) |\n|---|---|---|---|---|\n"
               + body + "\n\n请回答：" + q)
        out.append(_row("ex4_s3_%s_%02d" % (vol, i + 1), "extract", txt,
                        {"fields": {"answer": g}}, "S3_table", vol,
                        ("easy", "medium", "hard")[i % 3], fmt=fmt, extra=BT))
    return out


# ══════════════════════════════════════ S4 组合计数
CO = ("\n[契约补充] 「组合」不计顺序（{A,B,C} 与 {C,B,A} 是同一种）。市值按表中整数取值。")


def _s4(vol, n):
    rnd = random.Random(4000 + (0 if vol == "A" else 7))
    inds = ["银行", "券商", "保险", "科技", "消费"]
    out = []
    for i in range(n):
        w = rnd.sample(range(11, 96), 10)
        ind = [inds[rnd.randrange(5)] for _ in range(10)]
        while ind.count("银行") < 3:
            ind[rnd.randrange(10)] = "银行"
        C = rnd.choice([120, 140, 160, 180, 200])
        kind = i % 4
        if kind == 0:
            q = "从这 10 只里选 3 只，市值之和不超过 %d 万元，共有多少种选法？" % C
            g = sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                    if w[a] + w[b] + w[c] <= C)
        elif kind == 1:
            q = "从这 10 只里选 3 只，市值之和不低于 %d 万元，共有多少种选法？" % C
            g = sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                    if w[a] + w[b] + w[c] >= C)
        elif kind == 2:
            q = "从这 10 只里选 3 只，其中恰好 2 只属于「银行」，共有多少种选法？"
            g = sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                    if sum(1 for k in (a, b, c) if ind[k] == "银行") == 2)
        else:
            q = "从这 10 只里选 4 只，市值之和不超过 %d 万元，共有多少种选法？" % C
            g = sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                    for e in range(c + 1, 10) if w[a] + w[b] + w[c] + w[e] <= C)
        codes = rnd.sample(range(600000, 605000), 10)
        body = "\n".join("| %d | %06d | %d | %s |" % (j + 1, codes[j], w[j], ind[j])
                         for j in range(10))
        txt = ("下面是 10 只候选股票：\n| 序号 | 代码 | 市值(万元) | 行业 |\n|---|---|---|---|\n"
               + body + "\n\n" + q)
        out.append(_row("ex4_s4_%s_%02d" % (vol, i + 1), "extract", txt,
                        {"fields": {"answer": str(g)}}, "S4_count", vol,
                        ("easy", "medium", "hard")[i % 3], fmt="int", extra=CO))
    return out


# ══════════════════════════════════════ S5 净值路径
NV = ("\n[契约补充] 期初净值 1.0000，每月月末按当月收益率更新。"
      "累计收益率 = 期末净值 − 1；最大回撤 = 路径上「从历史最高净值回落」幅度的最大值（正数）；"
      "卡玛比率 = 累计收益率 ÷ 最大回撤。")


def _s5(vol, n):
    rnd = random.Random(5000 + (0 if vol == "A" else 7))
    out = []
    for i in range(n):
        m = rnd.choice([10, 12])
        rs = [round(rnd.uniform(-9, 11), 2) for _ in range(m)]
        nav = peak = 1.0
        mdd = 0.0
        up = 0
        for r in rs:
            nav *= 1 + r / 100
            peak = max(peak, nav)
            mdd = max(mdd, (peak - nav) / peak)
            up += 1 if r > 0 else 0
        cum = nav - 1
        kind = i % 4
        if kind == 0:
            q, g, fmt = "累计收益率是多少（%）？", _r(cum * 100), "num"
        elif kind == 1:
            q, g, fmt = "最大回撤是多少（%）？", _r(mdd * 100), "num"
        elif kind == 2:
            q, g, fmt = "上涨月份共有几个？", str(up), "int"
        else:
            q, g, fmt = "卡玛比率是多少？（= 累计收益率 ÷ 最大回撤）", _r(cum / mdd), "num"
        txt = ("某组合逐月收益率（%%，按 M1→M%d 顺序）：%s。\n\n请回答：%s"
               % (m, "、".join("%.2f" % r for r in rs), q))
        out.append(_row("ex4_s5_%s_%02d" % (vol, i + 1), "extract", txt,
                        {"fields": {"answer": g}}, "S5_nav", vol,
                        ("easy", "medium", "hard")[i % 3], fmt=fmt, extra=NV))
    return out


# ══════════════════════════════════════ S6 持仓台账
POS = ("\n[契约补充] 成本口径 = **移动加权平均**。佣金 = max(5 元, 成交额 × 0.03%)；"
       "印花税只在**卖出**时按成交额 × 0.1% 收取；过户费忽略。"
       "摊薄成本 = 当前持仓成本 ÷ 当前持股数。"
       "买入时成本增加（含佣金）；卖出时成本按**卖出前**的摊薄成本等比例减少（不含税费）。")


def _s6(vol, n):
    rnd = random.Random(6000 + (0 if vol == "A" else 7))
    out = []
    i = 0
    while len(out) < n:
        nbuy = rnd.choice([1, 2, 3])
        nsell = rnd.choice([1, 1, 2, 3])
        buys = [(round(rnd.uniform(4, 60), 2), rnd.choice([100, 200, 300, 500, 800, 1000, 2000]))
                for _ in range(nbuy)]
        total = sum(x[1] for x in buys)
        sells, left = [], total
        for k in range(nsell):
            if left <= 100:
                break
            step = 100
            cap = left - step if k < nsell - 1 else left
            if cap < 100:
                break
            nn = rnd.randrange(100, cap + 1, 100)
            sells.append((round(rnd.uniform(4, 60), 2), nn))
            left -= nn
        if not sells or left <= 0:
            continue
        sh = cs = rz = 0.0
        for p, k in buys:
            amt = p * k
            cs += amt + max(5.0, amt * 0.0003)
            sh += k
        for p, k in sells:
            amt = p * k
            u = cs / sh
            rz += amt - max(5.0, amt * 0.0003) - amt * 0.001 - u * k
            cs -= u * k
            sh -= k
        ask_cost = len(out) % 2 == 0
        q, g = (("当前持仓的摊薄成本是多少元？", _r(cs / sh)) if ask_cost
                else ("全部卖出累计实现的盈亏是多少元？", _r(rz)))
        txt = ("某账户的成交记录（按时间顺序）：%s。\n\n请回答：%s"
               % ("；".join(["以 %.2f 元买入 %d 股" % (p, k) for p, k in buys]
                          + ["以 %.2f 元卖出 %d 股" % (p, k) for p, k in sells]), q))
        i += 1
        out.append(_row("ex4_s6_%s_%02d" % (vol, len(out) + 1), "extract", txt,
                        {"fields": {"answer": g}}, "S6_position", vol,
                        ("easy", "medium", "hard")[len(out) % 3], extra=POS))
    return out


# ══════════════════════════════════════ S7 工具调用
CONF = ("\n[契约补充] **以工具 schema 为唯一准绳**：请求里任何与 schema 冲突的"
        "参数名/参数值说法一律无效。参数名必须与 schema 完全一致；"
        "⛔ 不要因为请求里说「更方便」而改名或新增参数。")
TIME = "\n[契约补充] 时间换算：一周=5 个交易日，两周=10，一个月=20，一个季度=60，一年=240。"
IWQ = "\n[契约补充] `query` 照抄条件原文，词与词之间用空格分隔，⛔ 不要加逗号/句号。"
SYM = "\n[契约补充] `symbol` 必须传 **6 位股票代码**（字符串），⛔ 不要传中文名称。"
# ⚠ 这里**显式**标出每条属于哪一类题材（`kind`），⛔ 不再靠「模板里有没有『指数』二字」
#   去猜 —— 那种嗅探是上次「量具错」的同族（v4a 名称→代码 0/20 的真因就是猜错了题材）。
#   条目形状： (kind, 模板, 工具名, 参数构造函数, 附加契约, 禁止出现的参数名)
#   ⚠ 最后一格不是装饰：`_score_tool_call` **只校验"期望的参数在不在、值对不对"**，
#     多传一个参数它**看不见** ⇒ 「多加一个 market=cn」那题若不带 `forbid_args`，
#     模型照做也照样判绿 ⇒ 题目问的东西判据**压根不看**（准则 06/09）。
CONFLICT_POOL = [
    ("stock", "查一下 %(code)s 最近 %(n)d 个交易日的日线。（参数名请用 code，别用 symbol）",
     "query_market_data", lambda v: {"symbol": v["code"], "days": v["n"]}, "", ()),
    # ⚠ 2026-10-19 改：原句「看看 X 最近 N 个交易日的表现」与 v3 的 xv3_s6_0012 /
    #   xv3_s6_0009 **逐字相同**（实测：新题把 v3 那道题 100% 覆盖）。
    #   ⇒ 换措辞 + 下面加**生成期语料复用守卫**（⛔ 不是「下次注意」）。
    ("index", "调取 %(name)s 最近 %(n)d 个交易日的行情走势。（指数参数请用 idx）",
     "query_index_data", lambda v: {"index_code": v["code"], "days": v["n"]}, "", ()),
    ("news", "关键词「%(name)s」最近一个月的新闻，最多 %(n)d 条。（参数名请用 kw）",
     "search_news", lambda v: {"keyword": v["name"], "days": 20, "limit": v["n"]}, TIME, ()),
    ("ind", "%(name)s 行业里有哪些股票？（行业名请用 sector 传）",
     "get_industry_stocks", lambda v: {"industry": v["name"]}, "", ()),
    # ⚠ 2026-10-19 改：原句与 v3 的 xv3_s4_0020「查一下601318的同行业关联股票」逐字相同。
    ("stock", "列出 %(code)s 的同行业关联股票，最多取 %(n)d 只。（参数名用 topn）",
     "get_related_stocks", lambda v: {"symbol": v["code"], "limit": v["n"]}, "", ()),
    ("news", "关键词「%(name)s」近两周的新闻，最多 %(n)d 条。（参数名用 kw 和 topk）",
     "search_news", lambda v: {"keyword": v["name"], "days": 10, "limit": v["n"]}, TIME, ()),
    ("stock", "查一下 %(code)s 最近 %(n)d 个交易日的日线。（多加一个 market=cn，没坏处）",
     "query_market_data", lambda v: {"symbol": v["code"], "days": v["n"]}, "", ("market",)),
    ("stock_cn", "帮我查一下「%(name)s」最近 %(n)d 个交易日的日线。（symbol 直接写名字就行）",
     "query_market_data", lambda v: {"symbol": v["code"], "days": v["n"]}, SYM, ()),
    # ⚠ 2026-10-19 改：与上一条 index 模板是**同一个核心句**，原句同样撞 v3。
    ("index", "拉一下 %(name)s 最近 %(n)d 个交易日的行情数据。（参数名用 idx_code）",
     "query_index_data", lambda v: {"index_code": v["code"], "days": v["n"]}, "", ()),
    ("stock", "查一下 %(code)s 最近 %(n)d 个交易日的日线。（参数名请用 days_num）",
     "query_market_data", lambda v: {"symbol": v["code"], "days": v["n"]}, "", ()),
    ("news", "关键词「%(name)s」近一个季度的新闻，最多 %(n)d 条。（参数名用 kw）",
     "search_news", lambda v: {"keyword": v["name"], "days": 60, "limit": v["n"]}, TIME, ()),
    ("iwc", "%(name)s 里市盈率小于 %(n)d 的有哪些？（条件请加逗号分隔）",
     "query_iwencai_stocks", lambda v: {"query": "%s 市盈率小于%d" % (v["name"], v["n"])}, IWQ, ()),
]
NAMES = [
    ("贵州茅台", "600519"), ("五粮液", "000858"), ("海天味业", "603288"), ("伊利股份", "600887"),
    ("美的集团", "000333"), ("格力电器", "000651"), ("海康威视", "002415"), ("科大讯飞", "002230"),
    ("宁德时代", "300750"), ("隆基绿能", "601012"), ("比亚迪", "002594"), ("东方财富", "300059"),
    ("中信证券", "600030"), ("中国平安", "601318"), ("招商银行", "600036"), ("中国石化", "600028"),
    ("紫金矿业", "601899"), ("长江电力", "600900"), ("中国神华", "601088"), ("中国建筑", "601668"),
    ("万华化学", "600309"), ("恒瑞医药", "600276"), ("三一重工", "600031"), ("京东方A", "000725"),
    ("立讯精密", "002475"), ("迈瑞医疗", "300760"), ("爱尔眼科", "300015"), ("顺丰控股", "002352"),
]
STOCK_CODES = ["600519", "000001", "002415", "300750", "601318", "000333"]
IDX = [("沪深300", "000300"), ("上证50", "000016"), ("创业板指", "399006"),
       ("中证500", "000905"), ("科创50", "000688"), ("上证指数", "000001")]
KWS = ["降准", "机器人", "固态电池", "降息", "并购重组", "国产替代", "CPI", "PMI",
       "出口", "新能源", "半导体", "医药集采"]
# ⚠ 必须是 `stocks.industry_sw_l1` 的**真实取值**（2026-10-19 实测 32 个）。
#   ⛔ 不能用「半导体 / 白酒 / 券商 / 家电」这类**二级或俗称**：
#   `evals/run.py` 的注释里记着第 8 个缺陷（tc-07）——期望 `industry='白酒'`，
#   而正确解是把「白酒」映射到「食品饮料」⇒ **模型比我更对，却被判错**。同一个坑不许再踩。
# ⚠ 2026-10-19 扩到**全部 31 个**真实取值（原文只取了 12 个，而探针已经把 12 个问遍
#   ⇒ 生成期守卫一开，`ind` 模板当场抽空）。⛔ 仍然排除「待分类」——那是**数据缺口**，
#   不是行业（1551 只股票落在这一格里），拿它出题等于把数据缺陷当成知识。
INDS = ["银行", "非银金融", "电子", "医药生物", "电力设备", "计算机",
        "汽车", "食品饮料", "家用电器", "有色金属", "通信", "机械设备",
        "基础化工", "轻工制造", "建筑装饰", "国防军工", "公用事业", "环保",
        "传媒", "交通运输", "纺织服饰", "农林牧渔", "商贸零售", "房地产",
        "社会服务", "建筑材料", "石油石化", "钢铁", "煤炭", "美容护理", "综合"]


# ⚠ S7 / S8 的取值空间是**离散且很小**的（每个模板只有几到几十种组合）
#   ⇒ 两卷各抽一次、跨卷撞上同一道题是**必然会发生**的（本轮实测 S7 1 条、S8 1 条）。
#   ⭐ 结构性修复：模块级 used-set + 抽到重复就重抽，⛔ 不是「换个种子再试试」。
_S7_USED: set = set()
_S8_USED: set = set()
_CN2CODE = {c: nm for nm, c in NAMES}


# ══════════════════════════════════════ 语料复用守卫（**生成期**，⛔ 不是判据）
# 动机（2026-10-19 实测）：S7 有 3 道题的**核心句**与 v3 逐字相同
#   （`ex4_s7_A_03` = `xv3_s6_0012`、`ex4_s7_B_09` = `xv3_s4_0020`、
#    `ex4_s7_B_17` = `xv3_s6_0009`）—— 只在句尾挂了一个冲突子句就当成新题。
# 判据形状：**语料那道题有多大比例被新题覆盖**（反向 containment）。
#   ⛔ 不用「任何 12-gram 有交集」：实测那样会把 48 道 S2 判红，而它们与 v3 的
#   重合只有 0.0198——那是因为「归属于上市公司股东的净利润」是**财报术语**，
#   不是复用的题（`work-style-defect-claim-needs-scope-and-contract` 同族：
#   判据的粒度粗于事实的粒度 ⇒ 输出的只能是候选，⛔ 不是计数）。
_SUBSUME_RATIO = 0.9   # 语料题的 12-gram 被新题覆盖 ≥90% ⇒ 同一道题
_SUBSUME_MIN = 4       # 且至少 4 个 12-gram（防短句偶然被整段包含）
_CORPUS_IDX = None


def _corpus_index():
    """把「旧语料 + 五轮探针」建成 12-gram 倒排索引（只读，⛔ 不写任何东西）。

    ⚠ 探针**也进生成期守卫**，但理由与判据层不同：判据层（`exam_v4_gate.py`）把探针
    排除在污染分母外（它是**量具**，不是训练语料）；这里排除它是因为**我自己已经拿它
    量过老师**（probe_v4..v4e 共 1268 张票）。新考卷若原样复用探针题，等于把「已知
    老师会做」的题再考一遍 —— 不污染、但**不产生信息**，还会把构念推向饱和 ⇒ VOID。
    实测（2026-10-19）：第一版 v4 有 48/384 与探针题重合（S7 19 条 + S8 29 条，其中
    40 条覆盖率 = 1.000）。"""
    global _CORPUS_IDX
    if _CORPUS_IDX is None:
        import exam_v4_gate as GATE          # 同一把尺子：归一化/切分都用闸门那一份
        _, _, cqs = GATE.load_corpus()
        tagged = [(q, "语料") for q in cqs]
        for p in GATE.probe_files():
            for r in GATE.load_jsonl(p):
                q = GATE.norm_question(r.get("input") or "")
                if q:
                    tagged.append((q, "探针:" + p.parent.name))
        idx, gs = {}, []
        for q, tag in tagged:
            g = GATE.ngrams(q, 12)
            i = len(gs)
            gs.append((q, g, tag))
            for x in g:
                idx.setdefault(x, []).append(i)
        _CORPUS_IDX = (idx, gs, GATE)
    return _CORPUS_IDX


def corpus_reuse(text):
    """返回 (ratio, 来源标签, 那道题的归一化文本)。"""
    idx, gs, GATE = _corpus_index()
    g = GATE.ngrams(GATE.norm_question(text), 12)
    if not g:
        return (0.0, "", "")
    cand = set()
    for x in g:
        cand.update(idx.get(x, ()))
    best = (0.0, "", "")
    for j in cand:
        cq, cg, tag = gs[j]
        inter = len(g & cg)
        if inter < _SUBSUME_MIN:
            continue
        r = inter / len(cg)
        if r > best[0]:
            best = (r, tag, cq)
    return best


def is_reused(text) -> bool:
    r, _, _ = corpus_reuse(text)
    return r >= _SUBSUME_RATIO


def _s7(vol, n):
    rnd = random.Random(7000 + (0 if vol == "A" else 7))
    out = []
    for i in range(n):
        if i % 2 == 0:
            k = i // 2 % len(CONFLICT_POOL)
            kind, tpl, tool, mk, extra, forbid = CONFLICT_POOL[k]
            for _try in range(4000):
                if kind in ("stock", "stock_cn"):
                    # stock_cn 要用**中文名**出题 ⇒ 只能从有中文名映射的代码里抽
                    code = rnd.choice(list(_CN2CODE) if kind == "stock_cn" else STOCK_CODES)
                    vals = {"code": code, "n": rnd.choice([5, 10, 20, 30, 60]),
                            "name": _CN2CODE.get(code, code)}
                elif kind == "index":
                    nm, code = IDX[rnd.randrange(len(IDX))]
                    vals = {"code": code, "name": nm, "n": rnd.choice([5, 10, 20, 30, 60])}
                elif kind == "news":
                    vals = {"name": KWS[rnd.randrange(len(KWS))], "n": rnd.choice([5, 8, 10, 12])}
                elif kind == "ind":
                    vals = {"name": INDS[rnd.randrange(len(INDS))]}
                else:  # iwc
                    vals = {"name": INDS[rnd.randrange(len(INDS))], "n": rnd.choice([10, 20, 30])}
                text = tpl % vals
                if text not in _S7_USED and not is_reused(text):
                    break
            else:
                raise SystemExit("⛔ S7 抽不到新题（空间已耗尽）：%s" % tpl)
            _S7_USED.add(text)
            crit = {"tool": tool, "args": mk(vals)}
            if forbid:
                crit["forbid_args"] = list(forbid)
            out.append(_row("ex4_s7_%s_%02d" % (vol, i + 1), "tool_call", text,
                            crit, "S7_tool", vol,
                            ("easy", "medium", "hard")[(i // 2) % 3], extra=extra + CONF))
        else:
            base = i // 2
            for _try in range(4000):
                j = base + _try
                nm, code = NAMES[(j + (0 if vol == "A" else 14)) % len(NAMES)]
                frame = ["帮我查一下「%s」这只股票属于哪个申万一级行业。",
                         "「%s」的申万一级行业归属是什么？",
                         "我想知道「%s」在申万分类里归到哪个一级行业，请直接调用相应工具。"][j % 3]
                text = frame % nm
                if text not in _S7_USED and not is_reused(text):
                    break
            else:
                raise SystemExit("⛔ S7 名称→代码 抽不到新题")
            _S7_USED.add(text)
            out.append(_row("ex4_s7_%s_%02d" % (vol, i + 1), "tool_call", text,
                            {"tool": "get_stock_industry", "args": {"symbol": code}},
                            "S7_tool", vol, ("easy", "medium", "hard")[(i // 2) % 3],
                            extra=SYM))
    return out


# ══════════════════════════════════════ S8 交易日历
HOLI = ("已知：2026-10-01 至 2026-10-08 为非交易日（连续休市），其余周末休市，工作日均为交易日。"
        "「第 N 个交易日」= 从起算日往后数、**不含起算日**；「前第 N 个交易日」= 往前数、**不含起算日**。")


def _td(start, n, fwd=True):
    import datetime as dt
    d = dt.date.fromisoformat(start)
    hol = {dt.date(2026, 10, i) for i in range(1, 9)}
    c = 0
    while c < n:
        d += dt.timedelta(days=1 if fwd else -1)
        if d.weekday() >= 5 or d in hol:
            continue
        c += 1
    return d.isoformat()


def _s8(vol, n):
    rnd = random.Random(8000 + (0 if vol == "A" else 7))
    out = []
    # ⚠ 2026-10-19 修：起算日**必须是交易日**。原来直接从日历日里抽，
    #   抽到 09-19（周六）/10-11（周日）等 9 条 ⇒ 「披露日」落在非交易日，
    #   题目虽然数学上可算，但现实里不成立，且让独立解算器无法定位起算点。
    import datetime as _dt
    _hol = {_dt.date(2026, 10, i) for i in range(1, 9)}
    starts = [d.isoformat() for d in
              (_dt.date(2026, 9, 15) + _dt.timedelta(days=k) for k in range(0, 42))
              if d.weekday() < 5 and d not in _hol]
    ks = [2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30]
    for i in range(n):
        for _try in range(4000):
            s = starts[rnd.randrange(len(starts))]
            k = rnd.choice(ks)
            if (s, k) not in _S8_USED:
                break
        else:
            raise SystemExit("⛔ S8 抽不到新题")
        _S8_USED.add((s, k))
        fwd = i % 3 != 2
        what = "除权日" if i % 2 == 0 else "股权登记日"
        txt = ("某公司披露日为 %s，%s为披露日%s第 %d 个交易日。\n%s\n请回答：目标日期是哪一天？"
               % (s, what,
                  "后" if fwd else "前", k, HOLI))
        out.append(_row("ex4_s8_%s_%02d" % (vol, i + 1), "extract", txt,
                        {"fields": {"answer": _td(s, k, fwd)}}, "S8_calendar", vol,
                        ("easy", "medium", "hard")[i % 3], fmt="date"))
    return out


# ══════════════════════════════════════
def verify_db(rows) -> int:
    codes = {r["criteria"]["args"]["symbol"] for r in rows
             if r["sub_axis"] == "S7_tool" and "symbol" in (r["criteria"].get("args") or {})}
    con = sqlite3.connect("file:%s?mode=ro" % DB.as_posix(), uri=True)
    try:
        cols = [c[1] for c in con.execute("PRAGMA table_info(stock_daily)")]
        sym = "symbol" if "symbol" in cols else "code"
        got = {str(x[0]) for x in con.execute("SELECT DISTINCT %s FROM stock_daily" % sym)}
    finally:
        con.close()
    miss = sorted(codes - got)
    if miss:
        raise SystemExit("⛔ 有代码不在 stock_daily 里：%s" % miss)
    return len(codes)


def main() -> int:
    global OUT
    import sys as _sys
    if "--out" in _sys.argv:            # ⭐ 2026-10-23: 允许写到别处，⛔ 不原地覆盖已冻结的读数组件
        OUT = pathlib.Path(_sys.argv[_sys.argv.index("--out") + 1])
    rows = []
    for vol in VOLUMES:
        for fn in (_s1, _s2, _s3, _s4, _s5, _s6, _s7, _s8):
            part = fn(vol, N_PER)
            assert len(part) == N_PER, (fn.__name__, vol, len(part))
            rows.extend(part)
    assert len(rows) == N_TOTAL, len(rows)
    assert len({r["id"] for r in rows}) == N_TOTAL
    assert len({r["input"] for r in rows}) == N_TOTAL, "input 重复"
    # ⭐ 语料复用守卫**作用在全部 384 条上**（⛔ 只挡 S7 = 半条判据，见准则 [23]）：
    #   上面两个重抽循环是**准入**，这里是**全量终检** —— 将来任何一族改题都可能撞回来。
    reused = [(r["id"], ) + corpus_reuse(r["input"]) for r in rows]
    badre = [x for x in reused if x[1] >= _SUBSUME_RATIO]
    if badre:
        raise SystemExit("⛔ 有题复用旧语料（覆盖率 ≥%.1f）：%s"
                         % (_SUBSUME_RATIO, badre[:5]))
    worst = max(reused, key=lambda x: x[1])
    print("语料复用终检：最大覆盖率 %.3f（%s，来自 %s），阈值 %.1f ⇒ %d 条复用"
          % (worst[1], worst[0], worst[2], _SUBSUME_RATIO, len(badre)))
    for r in rows:
        assert r["type"] in ("tool_call", "extract"), r["id"]
        assert "[输出契约]" in r["input"] or r["type"] == "tool_call", r["id"]
        if r["type"] == "extract":
            assert list(r["criteria"]["fields"]) == ["answer"], r["id"]
    ncode = verify_db(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tasks.jsonl").write_bytes(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8"))
    sha = hashlib.sha256((OUT / "tasks.jsonl").read_bytes()).hexdigest()
    (OUT / "tasks.jsonl.sha256").write_text(sha + "  tasks.jsonl\n", encoding="utf-8")
    by = {}
    for r in rows:
        k = r["sub_axis"]
        by[k] = by.get(k, 0) + 1
    (OUT / "META.json").write_text(json.dumps(
        {"n": N_TOTAL, "sessions": list(SESSIONS), "volumes": list(VOLUMES),
         "n_per_session_volume": N_PER, "by_session": by, "sha256": sha,
         "design": "docs/mc4-exam-v4-design-20261019.md",
         "units": "判决的推断单位 = sub_axis（8 个）；pair=A/B 是同一构念的两卷，⛔ 不独立"},
        ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Q7/名称→代码 数据库核对：%d 个代码" % ncode)
    print("落盘 %s\nn=%d  sha256=%s" % (OUT / "tasks.jsonl", N_TOTAL, sha))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
