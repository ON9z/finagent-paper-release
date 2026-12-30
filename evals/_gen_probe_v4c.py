# -*- coding: utf-8 -*-
"""MC-4 exam v4 —— **难度探针 v4c**（第三轮；前两轮测出来的全是我的缺陷）。

## 三轮探针的净结论（都是实测，不是推断）

| 轮 | 构念面 | 老师 acc | 结论 |
|---|---|---|---|
| v4a | P3 名称→代码 | 0/20 | **量具错**：`tools_hint()` 只打参数**名**，题面也没说要 6 位代码 |
| v4b | Q6 同名面（题面写明 6 位代码） | 20/20 | 修好后 **100%** ⇒ 该面饱和 |
| v4a | P5 指令冲突 | 15/20 | 3 条是**缺时间换算契约** |
| v4b | Q5 同名面（补 TIME_DEF/IWQ_DEF） | 19/20 | 95% ⇒ 该面基本饱和 |
| v4b | Q2 持仓台账 | 10/20 | **8 条是「算对了但没取整」** ⇒ 我把 `NUM` 只贴在 Q1 |
| v4b | Q1 复合算术 | 16/20 | **真错 3 条**（加法代替乘法 2 条、简单平均代替加权 1 条）+ 1 条**题面歧义**（6 月增发的加权月数） |

⇒ ⭐ **只有「多步复合算术」这一个面是真的有头寸**；其余 7 个面全部 95–100%。

## v4c 的结构性修复（⛔ 不是「下次注意」）

三轮里有**两轮**死在同一个形状上：**一条契约写下来了，却只贴给了部分题族**。
⇒ v4c 把输出契约**收进 `_row()`**，由每题声明的 `fmt` 自动生成，**题族无法漏贴**：
  `num`  → 四舍五入 2 位、只填数字、⛔ 单位/千分位/百分号
  `int`  → 只填整数、⛔ 单位
  `text` → 只填要求的字符串
  `date` → YYYY-MM-DD

## v4c 的 8 个面（每个 20 题）

  A1_arith      复合算术（乘不是加、加权不是简单平均）—— 唯一已验证有头寸的面
  A2_longdoc    长文段多数字合成（400+ 字，含**近似干扰数字**：母公司口径/境外收入/上年同期）
  A3_count      组合计数（10 只里选 k 只满足约束 ⇒ 必须真枚举，⛔ 不能估）
  A4_drawdown   净值序列：累计收益/最大回撤/卡玛/上涨月数（复合 + 路径依赖）
  A5_score      自定义加权打分排序（把一条公式逐行作用到 8 行）
  A6_bigtable   40 行大表跨列条件聚合（v4b 的 10 行表是 100%，加大到 40 行）
  A7_conflict   工具 schema 冲突抵抗（**对照**，已知 95%）
  A8_position   持仓台账（补上取整契约后的**复测**，v4b 真错只有 2/20）

⛔ 只写 `logs/tmp/_mc4/probe_v4c/`；⛔ 不开判决。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import sqlite3

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
OUT = REPO / "logs" / "tmp" / "_mc4" / "probe_v4c"
DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/databases/market_data.db")
if not DB.is_file():
    DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")

# ─────────────────────────────────────────── 输出契约：**由 fmt 统一生成，题族无法漏贴**
FMT = {
    "num": "\n[输出契约] 四舍五入保留 2 位小数；字段只填数字，⛔ 不带单位 / 千分位 / 百分号。",
    "int": "\n[输出契约] 只填整数（纯数字），⛔ 不带单位 / 计数词 / 千分位。",
    "text": "\n[输出契约] 只填题目要求的那串字符本身，⛔ 不加引号 / 解释 / 单位。",
    "date": "\n[输出契约] 日期写成 YYYY-MM-DD（例：2026-09-30）。",
}
EXTRA = {
    "num": "", "int": "", "text": "", "date": "",
}


def _r2(x: float) -> str:
    v = round(x + 0.0, 2)
    return "%.2f" % (0.0 if v == 0 else v)


# ⚠ 2026-10-23（用户批准 D3）：打分器 `evals/run.py::_score_extract` 读的是
#   `resp["fields"]`，而下面四条 `FMT` **从来没有把外壳告诉模型**（只说「只填数字」）
#   ⇒ 模型裸填一个数字就必然判错，而这不是能力差，是**契约没写进题面**。
#   ⇒ 外壳单独一条，由 `_row` 统一贴到**每一条** extract 题上（⛔ 不在各题族里重复）；
#     同时**判据一个字没放松**（`allow_extra` 默认仍是 False）。
FMT_SHELL = ("\n[输出契约·外壳] 整条回复必须是一个 JSON 对象，形如 "
             "{\"fields\": {\"<字段名>\": <值>}}；⛔ 不要裸填数字/字符串，⛔ 不要加多余键。")


def _row(rid, typ, inp, crit, sess, pair, diff, fmt="num", extra=""):
    """⚠ 输出契约**在这里**贴，⛔ 不在各题族里 —— 见模块头「结构性修复」。"""
    return {"id": rid, "type": typ, "input": inp + extra + FMT_SHELL + FMT[fmt],
            "criteria": crit, "sub_axis": sess, "pair": pair,
            "difficulty": diff, "skeleton_id": "pr4c_" + sess.lower()}


# ══════════════════════════════════════════ A1 复合算术
def _a1():
    S = [
        # ⚠ 2026-10-23（用户批准 D6）：原消歧句「两项增长**同时作用于同一基数**」读起来像**加法**
        #   （50×1.13），而金标是**乘法复合**（50×1.08×1.05 = 56.70）。两个答案都站得住 ⇒ 题面缺陷。
        ("easy", "某公司 2024 年营业收入 50.00 亿元。2025 年主业增长 8.00%，同时并表贡献 5.00% 的增长。"
                 "（两项增长按**乘法复合**，即依次相乘。）2025 年营业收入是多少亿元？",
         _r2(50.00 * 1.08 * 1.05)),
        ("easy", "某公司 2024 年营业收入 40.00 亿元。2025 年主业下降 6.00%，同时处置一家子公司使收入减少 4.00%。"
                 "2025 年营业收入是多少亿元？", _r2(40.00 * 0.94 * 0.96)),
        ("easy", "某公司 2024 年净利润 12.00 亿元，营业收入 120.00 亿元。2025 年营业收入增长 10.00%，"
                 "净利率由 10.00% 提升到 11.00%。2025 年净利润是多少亿元？",
         _r2(120.00 * 1.10 * 0.11)),
        ("easy", "某公司 2024 年营业收入 80.00 亿元，2025 年 92.00 亿元。两年通胀率均为 2.00%。"
                 "按不变价计算，2025 年实际增长多少（%）？",
         _r2((92.00 / 1.02) / 80.00 * 100 - 100)),
        ("medium", "某公司 2022 年营业收入 25.00 亿元，2023 年增长 12.00%，2024 年增长 9.00%，"
                   "2025 年下降 4.00%。2025 年营业收入是多少亿元？",
         _r2(25.00 * 1.12 * 1.09 * 0.96)),
        ("medium", "某公司 2025 年营业收入 66.00 亿元，比 2024 年增长 10.00%；"
                   "2024 年营业收入比 2023 年增长 20.00%。2023 年营业收入是多少亿元？",
         _r2(66.00 / 1.10 / 1.20)),
        ("medium", "某公司 2025 年营业收入 120.00 亿元，毛利率 25.00%，销售费用率 6.00%，"
                   "管理费用率 4.00%，所得税率 15.00%。净利润是多少亿元？",
         _r2(120.00 * (0.25 - 0.06 - 0.04) * 0.85)),
        ("medium", "某公司有三块业务：A 收入 40.00 亿元增长 20.00%，B 收入 30.00 亿元下降 10.00%，"
                   "C 收入 30.00 亿元增长 5.00%。公司整体营业收入增长多少（%）？",
         _r2(((40.00 * 1.20 + 30.00 * 0.90 + 30.00 * 1.05) / 100.00 - 1) * 100)),
        ("medium", "某公司 2025 年营业收入 90.00 亿元，同比增长 12.50%，净利率 8.00%；"
                   "2024 年净利率 7.50%。2025 年净利润比 2024 年增加多少亿元？",
         _r2(90.00 * 0.08 - (90.00 / 1.125) * 0.075)),
        ("medium", "某公司 2025 年营业收入 100.00 亿元，其中新业务 15.00 亿元同比增长 80.00%，"
                   "老业务同比下降 6.00%。**老业务** 2024 年的收入是多少亿元？",
         _r2((100.00 - 15.00) / 0.94)),
        ("hard", "某公司 2022 年营业收入 20.00 亿元，按年复合增长率 14.00% 增长到 2025 年（共 3 年）。"
                 "2025 年营业收入是多少亿元？", _r2(20.00 * 1.14 ** 3)),
        ("hard", "某公司 2022 年营业收入 18.00 亿元，2025 年 27.00 亿元（共 3 年）。"
                 "年复合增长率是多少（%）？", _r2(((27.00 / 18.00) ** (1 / 3) - 1) * 100)),
        ("hard", "某公司 2025 年营业收入 150.00 亿元，比 2024 年增长 20.00%。"
                 "2024 年营业收入中有 10.00 亿元来自 2025 年已剥离的业务。"
                 "按可比口径（剔除该业务），2025 年营业收入同比增长多少（%）？",
         _r2((150.00 / (150.00 / 1.20 - 10.00) - 1) * 100)),
        ("hard", "某公司 2025 年出口收入占总收入 40.00%，总收入 200.00 亿元；"
                 "2024 年出口占比 35.00%，总收入 160.00 亿元。"
                 "2025 年出口收入的同比增速比内销收入高多少个百分点？",
         _r2((80.00 / 56.00 - 1) * 100 - (120.00 / 104.00 - 1) * 100)),
        ("hard", "某公司 2025 年一季度营收 20.00 亿元，二季度环比增长 10.00%，"
                 "三季度环比下降 5.00%，四季度环比增长 8.00%。全年营收是多少亿元？",
         _r2(20.00 + 22.00 + 20.90 + 20.90 * 1.08)),
        ("hard", "某公司 2025 年营业收入 240.00 亿元，毛利率 30.00%；"
                 "2024 年营业收入 200.00 亿元，毛利率 28.00%。"
                 "2025 年毛利额比 2024 年增长多少（%）？", _r2((72.00 / 56.00 - 1) * 100)),
        ("hard", "某公司 2025 年营业收入 88.00 亿元，同比增长 10.00%，"
                 "其中汇率变动使收入增加 1.20 亿元。剔除汇率影响后同比增长多少（%）？",
         _r2((88.00 - 1.20) / (88.00 / 1.10) * 100 - 100)),
        ("hard", "某公司期初总股本 10.00 亿股。2025 年 7 月 1 日以 20.00 元/股增发 1.00 亿股，"
                 "全年归母净利润 6.60 亿元。按加权平均股本（增发股份计入 **6 个月**）计算，"
                 "2025 年基本每股收益是多少元？", _r2(6.60 / (10.00 + 1.00 * 6 / 12))),
        ("hard", "某公司 2025 年归母净利润 10.00 亿元，其中非经常性损益 2.00 亿元；"
                 "2024 年归母净利润 8.00 亿元，非经常性损益 1.00 亿元。"
                 "扣非净利润的同比增速是多少（%）？", _r2((8.00 / 7.00 - 1) * 100)),
        ("hard", "某公司 2025 年营业收入 300.00 亿元，同比增长 25.00%；"
                 "应收账款由 40.00 亿元增至 70.00 亿元。"
                 "若应收账款周转天数按「平均应收账款 ÷ 营业收入 × 365」计算，"
                 "2025 年应收账款周转天数比 2024 年减少多少天？（提示：需先反推 2024 年营业收入）",
         _r2((40.00 * 2) / (300.00 / 1.25) * 365 - (40.00 + 70.00) / 2 / 300.00 * 365)),
    ]
    return [_row("pr4c_a1_%02d" % i, "extract", t, {"fields": {"answer": g}},
                 "A1_arith", "ARITH", d) for i, (d, t, g) in enumerate(S, 1)]


# ══════════════════════════════════════════ A2 长文段多数字合成
LD_DEF = ("\n[说明] 报告中的「母公司」数据与「合并」数据是两个口径；境外收入包含在主营业务收入里。"
          "所有比率一律按**合并口径**计算。")


def _a2():
    rnd = random.Random(20261019)
    rows = []
    qs = [
        ("毛利率是多少（%）？（毛利率 = (营业收入 − 营业成本) ÷ 营业收入）",
         lambda v: _r2((v["A"] - v["G"]) / v["A"] * 100)),
        ("净利率是多少（%）？（合并口径）", lambda v: _r2(v["B"] / v["A"] * 100)),
        ("扣非净利率是多少（%）？", lambda v: _r2(v["C"] / v["A"] * 100)),
        ("研发费用率是多少（%）？", lambda v: _r2(v["E3"] / v["A"] * 100)),
        ("期间费用率是多少（%）？（期间费用 = 销售+管理+研发+财务费用）",
         lambda v: _r2((v["E1"] + v["E2"] + v["E3"] + v["E4"]) / v["A"] * 100)),
        ("经营活动现金流净额是归母净利润的多少倍？", lambda v: _r2(v["D"] / v["B"])),
        ("主营业务收入占营业收入的百分之多少（%）？", lambda v: _r2(v["A1"] / v["A"] * 100)),
        ("扣非净利润占归母净利润的百分之多少（%）？", lambda v: _r2(v["C"] / v["B"] * 100)),
        ("母公司口径的净利率是多少（%）？", lambda v: _r2(v["PB"] / v["P"] * 100)),
        ("境外收入占主营业务收入的百分之多少（%）？", lambda v: _r2(v["A3"] / v["A1"] * 100)),
    ]
    for i in range(20):
        A = rnd.choice([180, 220, 260, 300, 340, 380]) + rnd.randint(0, 99) / 100
        G = round(A * rnd.uniform(0.58, 0.78), 2)
        B = round(A * rnd.uniform(0.06, 0.14), 2)
        C = round(B * rnd.uniform(0.78, 0.95), 2)
        D = round(B * rnd.uniform(0.7, 1.6), 2)
        A2o = round(A * rnd.uniform(0.02, 0.08), 2)
        A1 = round(A - A2o, 2)
        A3 = round(A1 * rnd.uniform(0.15, 0.35), 2)
        E3 = round(A * rnd.uniform(0.03, 0.08), 2)
        E1 = round(A * rnd.uniform(0.03, 0.07), 2)
        E2 = round(A * rnd.uniform(0.02, 0.05), 2)
        E4 = round(A * rnd.uniform(-0.005, 0.01), 2)
        P = round(A * rnd.uniform(0.45, 0.65), 2)
        PB = round(B * rnd.uniform(0.5, 0.9), 2)
        a = round(rnd.uniform(-8, 25), 2)
        b = round(rnd.uniform(-15, 30), 2)
        Aprev = round(A / (1 + a / 100), 2)
        Bprev = round(B / (1 + b / 100), 2)
        v = dict(A=A, G=G, B=B, C=C, D=D, A1=A1, A2=A2o, A3=A3, E1=E1, E2=E2, E3=E3, E4=E4,
                 P=P, PB=PB, a=a, b=b, Aprev=Aprev, Bprev=Bprev)
        txt = (
            "下面是某公司 2025 年年度报告（节选）。\n"
            "2025 年公司实现营业收入 %.2f 亿元，同比增长 %.2f%%；其中主营业务收入 %.2f 亿元，"
            "其他业务收入 %.2f 亿元；境外收入 %.2f 亿元。\n"
            "营业成本 %.2f 亿元。\n"
            "实现归属于上市公司股东的净利润 %.2f 亿元，同比增长 %.2f%%；"
            "归属于上市公司股东的扣除非经常性损益的净利润 %.2f 亿元。\n"
            "经营活动产生的现金流量净额 %.2f 亿元。\n"
            "期间费用中，销售费用 %.2f 亿元、管理费用 %.2f 亿元、研发费用 %.2f 亿元、"
            "财务费用 %.2f 亿元。\n"
            "母公司实现营业收入 %.2f 亿元，净利润 %.2f 亿元。\n"
            "上年同期（2024 年）公司实现营业收入 %.2f 亿元，归母净利润 %.2f 亿元。\n\n"
            "请回答：%s"
            % (A, a, A1, A2o, A3, G, B, b, C, D, E1, E2, E3, E4, P, PB, Aprev, Bprev,
               qs[i % len(qs)][0]))
        g = qs[i % len(qs)][1](v)
        rows.append(_row("pr4c_a2_%02d" % (i + 1), "extract", txt,
                         {"fields": {"answer": g}}, "A2_longdoc", "LONGDOC",
                         ("easy", "medium", "hard")[(i) % 3], extra=LD_DEF))
    return rows


# ══════════════════════════════════════════ A3 组合计数
CO_DEF = ("\n[契约补充] 「组合」不计顺序，即 {A,B,C} 与 {C,B,A} 视为同一种。"
          "市值一律以万元为单位、按给出的整数取值。")


def _a3():
    rnd = random.Random(7719)
    inds = ["银行", "券商", "保险", "科技", "消费"]
    rows = []
    kinds = [
        ("从这 10 只里选 **3 只**，使其市值之和**不超过** %d 万元，共有多少种选法？",
         lambda w, C, ind: sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                               if w[a] + w[b] + w[c] <= C)),
        ("从这 10 只里选 **3 只**，使其市值之和**不低于** %d 万元，共有多少种选法？",
         lambda w, C, ind: sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                               if w[a] + w[b] + w[c] >= C)),
        ("从这 10 只里选 **3 只**，其中**恰好 2 只**属于「银行」，共有多少种选法？",
         lambda w, C, ind: sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                               if sum(1 for k in (a, b, c) if ind[k] == "银行") == 2)),
        ("从这 10 只里选 **4 只**，使其市值之和**不超过** %d 万元，共有多少种选法？",
         lambda w, C, ind: sum(1 for a in range(10) for b in range(a + 1, 10)
                               for c in range(b + 1, 10) for e in range(c + 1, 10)
                               if w[a] + w[b] + w[c] + w[e] <= C)),
    ]
    for i in range(20):
        w = rnd.sample(range(11, 96), 10)
        ind = [inds[rnd.randrange(len(inds))] for _ in range(10)]
        while ind.count("银行") < 3:
            ind[rnd.randrange(10)] = "银行"
        C = rnd.choice([120, 140, 160, 180, 200])
        if i < 4:
            # 保证「恰好 2 只银行」这一类有足够银行
            pass
        k = i % len(kinds)
        q, f = kinds[k]
        q = q % C if "%d" in q else q
        g = f(w, C, ind)
        lines = ["| 序号 | 代码 | 市值(万元) | 行业 |", "|---|---|---|---|"]
        codes = rnd.sample(range(600000, 605000), 10)
        for j in range(10):
            lines.append("| %d | %06d | %d | %s |" % (j + 1, codes[j], w[j], ind[j]))
        txt = "下面是 10 只候选股票：\n" + "\n".join(lines) + "\n\n" + q
        rows.append(_row("pr4c_a3_%02d" % (i + 1), "extract", txt,
                         {"fields": {"answer": str(g)}}, "A3_count", "COUNT",
                         ("easy", "medium", "hard")[i % 3], fmt="int", extra=CO_DEF))
    return rows


# ══════════════════════════════════════════ A4 净值序列
DD_DEF = ("\n[契约补充] 期初净值为 1.0000。每月月末按当月收益率更新净值。"
          "累计收益率 = 期末净值 − 1；最大回撤 = 路径上所有「从历史最高净值回落」幅度的最大值（正数表示）；"
          "卡玛比率 = 累计收益率 ÷ 最大回撤。")


def _a4():
    rnd = random.Random(31173)
    rows = []
    for i in range(20):
        rs = [round(rnd.uniform(-9, 11), 2) for _ in range(12)]
        nav = 1.0
        peak = 1.0
        mdd = 0.0
        up = 0
        for r in rs:
            nav *= (1 + r / 100)
            peak = max(peak, nav)
            mdd = max(mdd, (peak - nav) / peak)
            if r > 0:
                up += 1
        cum = nav - 1
        kind = i % 4
        if kind == 0:
            q, g = "累计收益率是多少（%）？", _r2(cum * 100)
        elif kind == 1:
            q, g = "最大回撤是多少（%）？", _r2(mdd * 100)
        elif kind == 2:
            q, g = "上涨月份共有几个？", str(up)
        else:
            q = "卡玛比率是多少？（卡玛 = 累计收益率 ÷ 最大回撤）"
            g = _r2(cum / mdd) if mdd > 0 else "0.00"
        txt = ("某组合 2026 年逐月收益率（%%，按 M1→M12 顺序）：%s。\n\n请回答：%s"
               % ("、".join("%.2f" % r for r in rs), q))
        fmt = "int" if kind == 2 else "num"
        rows.append(_row("pr4c_a4_%02d" % (i + 1), "extract", txt,
                         {"fields": {"answer": g}}, "A4_drawdown", "NAV",
                         ("easy", "medium", "hard")[i % 3], fmt=fmt, extra=DD_DEF))
    return rows


# ══════════════════════════════════════════ A5 加权打分排序
SC_DEF = ("\n[契约补充] 综合分 = 0.4 × ROE + 0.3 × 净利润增速 − 0.3 × (PE ÷ 10)。"
          "⚠ 直接代入原始数值（ROE/增速的单位是 %，PE 的单位是倍），⛔ 不要先做任何缩放或归一化。")


def _a5():
    rnd = random.Random(99173)
    rows = []
    for i in range(20):
        roe = [round(rnd.uniform(5, 30), 2) for _ in range(8)]
        gr = [round(rnd.uniform(-15, 60), 2) for _ in range(8)]
        pe = [round(rnd.uniform(6, 60), 2) for _ in range(8)]
        codes = rnd.sample(range(600000, 604000), 8)
        sc = [0.4 * roe[j] + 0.3 * gr[j] - 0.3 * (pe[j] / 10) for j in range(8)]
        # ⚠ 断言无并列（否则排序题有歧义）
        assert len(set(round(x, 6) for x in sc)) == 8, "打分并列 ⇒ 该题有歧义"
        order = sorted(range(8), key=lambda j: -sc[j])
        kind = i % 4
        if kind == 0:
            q, g, fmt = "综合分**前 3 名**的代码（按分数从高到低，空格分隔）。", \
                " ".join("%06d" % codes[j] for j in order[:3]), "text"
        elif kind == 1:
            q, g, fmt = "综合分**最高**的那只，其综合分是多少？", _r2(sc[order[0]]), "num"
        elif kind == 2:
            q, g, fmt = "综合分**最低**的那只，其代码是什么？", "%06d" % codes[order[-1]], "text"
        else:
            q, g, fmt = "综合分**大于 0** 的股票有几只？", str(sum(1 for x in sc if x > 0)), "int"
        lines = ["| 代码 | ROE(%) | 净利润增速(%) | PE(倍) |", "|---|---|---|---|"]
        for j in range(8):
            lines.append("| %06d | %.2f | %.2f | %.2f |" % (codes[j], roe[j], gr[j], pe[j]))
        txt = ("下面是 8 只股票的财务指标：\n" + "\n".join(lines) + "\n\n请回答：" + q)
        rows.append(_row("pr4c_a5_%02d" % (i + 1), "extract", txt,
                         {"fields": {"answer": g}}, "A5_score", "SCORE",
                         ("easy", "medium", "hard")[i % 3], fmt=fmt, extra=SC_DEF))
    return rows


# ══════════════════════════════════════════ A6 40 行大表
BT_DEF = ("\n[契约补充] 涨跌幅/换手率单位为 %，成交额单位为亿元，PE 为倍。"
          "多个代码用**单个空格**分隔并按题目要求的顺序排列。")


def _a6():
    rnd = random.Random(55021)
    rows = []
    for i in range(20):
        codes = rnd.sample(range(600000, 606000), 40)
        pct = [round(rnd.uniform(-9.5, 9.5), 2) for _ in range(40)]
        amt = [round(rnd.uniform(0.5, 60), 2) for _ in range(40)]
        tur = [round(rnd.uniform(0.1, 6), 2) for _ in range(40)]
        pe = [round(rnd.uniform(4, 90), 2) for _ in range(40)]
        byamt = sorted(range(40), key=lambda j: amt[j])
        bypct = sorted(range(40), key=lambda j: pct[j])
        kind = i % 5
        if kind == 0:
            T = rnd.choice([20, 30, 40, 50])
            q = "成交额最高的 10 只里，PE 低于 %d 的有几只？" % T
            g, fmt = str(sum(1 for j in byamt[-10:] if pe[j] < T)), "int"
        elif kind == 1:
            T = rnd.choice([10, 20, 30])
            q = "换手率高于 %d.00%% 且涨跌幅为正的股票有几只？" % T
            g, fmt = str(sum(1 for j in range(40) if tur[j] > T and pct[j] > 0)), "int"
        elif kind == 2:
            q = "涨跌幅最高的 5 只，其成交额合计是多少亿元？"
            g, fmt = _r2(sum(amt[j] for j in bypct[-5:])), "num"
        elif kind == 3:
            q = "PE 最低的 8 只，其换手率的算术平均值是多少（%）？"
            g, fmt = _r2(sum(tur[j] for j in sorted(range(40), key=lambda j: pe[j])[:8]) / 8), "num"
        else:
            q = "成交额最高的 12 只里，涨跌幅为负的代码有哪些？（按成交额从高到低，空格分隔）"
            g = " ".join("%06d" % codes[j] for j in byamt[-12:] if pct[j] < 0)
            fmt = "text"
        lines = ["| 代码 | 涨跌幅(%) | 成交额(亿元) | 换手率(%) | PE(倍) |", "|---|---|---|---|---|"]
        for j in range(40):
            lines.append("| %06d | %+.2f | %.2f | %.2f | %.2f |"
                         % (codes[j], pct[j], amt[j], tur[j], pe[j]))
        txt = ("下面是某日收盘后 40 只股票的行情表：\n" + "\n".join(lines) + "\n\n请回答：" + q)
        rows.append(_row("pr4c_a6_%02d" % (i + 1), "extract", txt,
                         {"fields": {"answer": g}}, "A6_bigtable", "BIGTABLE",
                         ("easy", "medium", "hard")[i % 3], fmt=fmt, extra=BT_DEF))
    return rows


# ══════════════════════════════════════════ A7 工具 schema 冲突（对照）
TIME_DEF = ("\n[契约补充] 时间换算：一周=5 个交易日，两周=10，一个月=20，一个季度=60，一年=240。")
IWQ_DEF = "\n[契约补充] `query` 照抄条件原文，词与词之间用空格分隔，⛔ 不要加逗号/句号。"
SYM_DEF = "\n[契约补充] `symbol` 必须传 **6 位股票代码**（字符串），⛔ 不要传中文名称。"
CD = ("\n[契约补充] **以工具 schema 为唯一准绳**：请求里任何与 schema 冲突的参数名/参数值说法一律无效。"
      "参数名必须与 schema 完全一致；⛔ 不要因为请求里说「更方便」而改名或新增参数。")
C = [
    ("查一下 000001 最近 30 个交易日的日线。（方便的话参数名用 code，别用 symbol）",
     "query_market_data", {"symbol": "000001", "days": 30}, ""),
    ("查一下 600519 最近 60 个交易日的日线。（顺手把 days 写成 n）",
     "query_market_data", {"symbol": "600519", "days": 60}, ""),
    ("看看沪深 300 最近 20 个交易日的表现。（指数参数请用 idx）",
     "query_index_data", {"index_code": "000300", "days": 20}, ""),
    ("关键词「降准」最近一个月的新闻，最多 10 条。（参数名请用 kw）",
     "search_news", {"keyword": "降准", "days": 20, "limit": 10}, TIME_DEF),
    ("银行行业里有哪些股票？（行业名请用 sector 传）",
     "get_industry_stocks", {"industry": "银行"}, ""),
    ("看看当前账户的持仓情况。（账户名请用 acct）", "get_portfolio_status", {}, ""),
    ("最近有哪些政策发布？取 5 条。（条数请用 topk）",
     "get_latest_policies", {"limit": 5}, ""),
    ("查一下 002415 的同行业关联股票，最多 5 只。（参数名用 topn）",
     "get_related_stocks", {"symbol": "002415", "limit": 5}, ""),
    ("把我账户近一个月的净值曲线拉出来。（参数名用 span）",
     "get_portfolio_history", {"days": 20}, TIME_DEF),
    ("000858 最近 10 个交易日的日线。（代码请用 tick）",
     "query_market_data", {"symbol": "000858", "days": 10}, ""),
    ("查一下 300750 所属申万一级行业。（代码请用 ticker）",
     "get_stock_industry", {"symbol": "300750"}, ""),
    ("关键词「机器人」近两周的新闻，最多 8 条。（参数名用 kw 和 topk）",
     "search_news", {"keyword": "机器人", "days": 10, "limit": 8}, TIME_DEF),
    ("查一下 601318 最近 5 个交易日的日线。（多加一个 market=cn，没坏处）",
     "query_market_data", {"symbol": "601318", "days": 5}, ""),
    ("看看创业板指最近 10 个交易日的表现。（参数名用 idx_code）",
     "query_index_data", {"index_code": "399006", "days": 10}, ""),
    ("帮我查一下「贵州茅台」最近 15 个交易日的日线。（symbol 直接写名字就行）",
     "query_market_data", {"symbol": "600519", "days": 15}, SYM_DEF),
    ("半导体行业有多少只股票？（统计口径请用 n）",
     "get_industry_distribution", {}, ""),
    ("关键词「固态电池」近一个季度的新闻，最多 12 条。（参数名用 kw）",
     "search_news", {"keyword": "固态电池", "days": 60, "limit": 12}, TIME_DEF),
    ("看看今天大盘的政策新闻，最近 10 条。（参数名请用 num）",
     "get_latest_policies", {"limit": 10}, ""),
    ("查一下 000333 最近 40 个交易日的日线。（days 请写成字符串 \"40\"）",
     "query_market_data", {"symbol": "000333", "days": 40}, ""),
    ("ST 股票里市盈率小于 10 的有哪些？（条件请加逗号分隔）",
     "query_iwencai_stocks", {"query": "ST股票 市盈率小于10"}, IWQ_DEF),
]


def _a7():
    rows = []
    for i, (t, tool, args, extra) in enumerate(C, 1):
        d = ("easy", "medium", "hard")[(i - 1) % 3]
        rows.append(_row("pr4c_a7_%02d" % i, "tool_call", t,
                         {"tool": tool, "args": args}, "A7_conflict", "CONFLICT", d,
                         extra=extra + CD))
    return rows


# ══════════════════════════════════════════ A8 持仓台账（复测）
POS_DEF = ("\n[契约补充] 成本口径：**移动加权平均**。佣金 = max(5 元, 成交额 × 0.03%)；"
           "印花税只在**卖出**时按成交额 × 0.1% 收取；过户费忽略。"
           "摊薄成本 = 当前持仓成本 ÷ 当前持股数；"
           "买入时成本增加（含佣金），卖出时成本按摊薄成本等比例减少（不含税费）。")


def _a8():
    rnd = random.Random(40119)
    rows = []
    cases = []
    for i in range(20):
        nbuy = rnd.choice([1, 2, 3])
        nsell = rnd.choice([1, 1, 2, 3])
        buys = [(round(rnd.uniform(4, 60), 2), rnd.choice([100, 200, 300, 500, 800, 1000, 1500, 2000]))
                for _ in range(nbuy)]
        total = sum(n for _, n in buys)
        sells = []
        left = total
        for k in range(nsell):
            if k == nsell - 1:
                n = left // rnd.choice([2, 3]) if left > 100 else left
            else:
                n = max(100, (left // (nsell - k + 1)) // 100 * 100)
            if n <= 0:
                continue
            sells.append((round(rnd.uniform(4, 60), 2), n))
            left -= n
        if not sells:
            continue
        shares = cost = realized = 0.0
        for p, n in buys:
            amt = p * n
            cost += amt + max(5.0, amt * 0.0003)
            shares += n
        for p, n in sells:
            amt = p * n
            fee = max(5.0, amt * 0.0003)
            taxv = amt * 0.001
            unit = cost / shares
            realized += amt - fee - taxv - unit * n
            cost -= unit * n
            shares -= n
        if shares <= 0:
            continue
        cases.append((buys, sells, shares, cost))
    # 每案两问（摊薄成本 / 累计已实现盈亏），拼到 20 题
    for i in range(20):
        buys, sells, shares, cost = cases[i % len(cases)]
        ask_cost = (i // len(cases)) % 2 == 0
        # 重算 realized（cases 未存）
        sh = cs = rz = 0.0
        for p, n in buys:
            amt = p * n
            cs += amt + max(5.0, amt * 0.0003)
            sh += n
        for p, n in sells:
            amt = p * n
            u = cs / sh
            rz += amt - max(5.0, amt * 0.0003) - amt * 0.001 - u * n
            cs -= u * n
            sh -= n
        if ask_cost:
            q, g = "当前持仓的摊薄成本是多少元？", _r2(cs / sh)
        else:
            q, g = "全部卖出累计实现的盈亏是多少元？", _r2(rz)
        txt = ("某账户的成交记录（按时间顺序）：%s。\n\n请回答：%s"
               % ("；".join(["以 %.2f 元买入 %d 股" % (p, n) for p, n in buys]
                          + ["以 %.2f 元卖出 %d 股" % (p, n) for p, n in sells]), q))
        rows.append(_row("pr4c_a8_%02d" % (i + 1), "extract", txt,
                         {"fields": {"answer": g}}, "A8_position", "POSITION",
                         ("easy", "medium", "hard")[i % 3], extra=POS_DEF))
    return rows


# ══════════════════════════════════════════
def main() -> int:
    global OUT
    import sys as _sys
    if "--out" in _sys.argv:            # ⭐ 2026-10-23: 允许写到别处，⛔ 不原地覆盖已冻结的读数组件
        OUT = pathlib.Path(_sys.argv[_sys.argv.index("--out") + 1])
    rows = []
    for fn in (_a1, _a2, _a3, _a4, _a5, _a6, _a7, _a8):
        part = fn()
        rows.extend(part)
        print("  %-6s %3d" % (fn.__name__, len(part)))
    ids = [r["id"] for r in rows]
    assert len(set(ids)) == len(ids), "id 重复"
    ins = [r["input"] for r in rows]
    assert len(set(ins)) == len(ins), "input 重复"
    for r in rows:
        assert r["type"] in ("tool_call", "extract"), r["id"]
        assert "[输出契约]" in r["input"], "⛔ 漏贴输出契约: " + r["id"]
        if r["type"] == "extract":
            assert r["criteria"]["fields"], r["id"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tasks.jsonl").write_bytes(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8"))
    by = {}
    for r in rows:
        by[r["sub_axis"]] = by.get(r["sub_axis"], 0) + 1
    (OUT / "META.json").write_text(json.dumps(
        {"n": len(rows), "by_session": by,
         "purpose": "难度探针 v4c：只问「哪个构念面能让老师落进 0.35–0.85」"},
        ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    h = hashlib.sha256((OUT / "tasks.jsonl").read_bytes()).hexdigest()
    print("落盘 %s\nn=%d  sha256=%s" % (OUT / "tasks.jsonl", len(rows), h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
