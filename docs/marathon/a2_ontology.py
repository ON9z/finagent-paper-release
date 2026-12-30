#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
MARATHON-FORMAL / A2 —— 本体与单位（机器可读本体 + 量纲检查）
================================================================

本模块把马拉松训练学编码成 (状态量 / 控制量 / 观测量) 三分类表，每条含
    sym        符号（稳定、可 grep —— A3 按此名对账）
    name       中文名
    cls        state | control | observable
    unit       单位（量纲表达式，本模块可解析）
    protocol   测量协议（哪个设备/字段）
    proxy      观测量专用：DIRECT（自身即被测）或「被代理量的符号」
    err_mode   代理误差模式（proxy != DIRECT 时必填）
    group      子类
    source     出处

⚠ 2026-10-15 修订（裁决落地，⛔ 只动本件）：
    · 收编 `load` ⇒ 新增控制量 `load_synth`（无量纲 · 来源 synthetic_history() · 与 TSS/TRIMP 关系=未接）；
      E3/E4 的驱动量由 `TSS` 改为 `load_synth`，`Load_7/28` 别名改指 `load_synth`，
      `ALIAS` 里的 `"TSS_t"` 删掉（留着会让假归属静默通过）。
    · 新增 R7：尺度分歧行的换算断言（往返 + **锚点**双夹逼；⚠ 往返对任意因子恒真）。
    · 新增判据⑤ `--verify-doc`：把「md §8 的输出块 == 实跑输出」这条断言从【只由人工核对】
      改成【一条可执行命令 + rc≠0】。⚠ 诚实边界：给的是【通路】，⛔ 不是【调度】——
      没有任何东西会去跑它（原先写「搬上自动通路」把这两件事混成了一件，已订正）。
      （起因：A3 一改 sim/model.py，④ 块里的活行号就漂，而没有任何东西会变红。）

用法（⚠ 本机 bash 是 MSYS，python 是原生 Windows ⇒ 必须 `python -X utf8`）：
    python -X utf8 docs/marathon/a2_ontology.py --table      # 打印三张表
    python -X utf8 docs/marathon/a2_ontology.py --check      # 跑一致性 + 量纲断言 + 换算断言(R7)
    python -X utf8 docs/marathon/a2_ontology.py --coverage   # 对账：A2 声明 vs A3 实现（读 sim/model.py）
    python -X utf8 docs/marathon/a2_ontology.py --selftest   # 喂坏样本，证明检查会红
    python -X utf8 docs/marathon/a2_ontology.py --verify-doc # ⭐ 判据⑤：md §8 的输出块 == 实跑输出？

⚠ 已知边界（本检查的定义域，见 --check 末尾打印）：
    ① 对【量纲】敏感；对【尺度】失明（mL vs L 检查不到，因两者同为 L³）。
       ⇒ --selftest 里有一条 `scale_blind` 样本【故意】要求它【不变红】——
         「不红」在这里是【声明过的失明】，不是「通过」。
    ② AU 与无量纲同量纲（AU 是命名，不是量纲）⇒ CTL(AU) 与 load_synth(1) 相减会【通过】。
    ③ 尺度分歧由 R7 的【锚点】钉住；R7 的【往返】那半对任意因子恒真（抓不到写错的因子）。
    ④ `--verify-doc` 的扫描域【只有 §8】；且命令是【解析后】用 `sys.executable` 重跑的，⛔ 不经 shell
       （本机从原生 Windows 进程起 `bash -c` 会失败 —— 实测 rc=1、输出为空）⇒ 它核的是
       「md 块 == **本工具**的输出」，⛔ 不是「md 块 == 那条 bash 行在读者终端里的输出」。
    ⑤ `--verify-doc` 块【自指】：执行它 ⇒ 它会去跑 --verify-doc ⇒ 无限递归。⇒ 本模式【不执行】它，
       改为把「本模式将要打印的正文」与它【渲染复算】（⛔ 不是排除它 —— 排除 = 那一块的逐字性
       掉出通路，正是本模式要治的病）。自指块恰好 1 个：少了会递归、多了会漏核，两种都判红
       （`n_self != 1` 与 `n_checked + n_self == n_out` 两条等式断言）。
    ⑥ ⚠⚠ **自指回环：本块不得引用【任何依赖本块】的量** —— 内容与行数都算。两条实测撞出来的回路：
       · 回路 A（内容）：自指块的错误消息若引本块内容 ⇒ 消息把上一次的渲染嵌进下一次 ⇒ 一层套一层、
         连跑 7 轮不收敛（md 里长成 `md='…首个不同在第 10 行：md=\'…`）。
       · 回路 B（行数）：`--selftest` 的输出块含 ⑬a（它跑一次本模式看真 doc 绿不绿），⑬a 的红/绿
         取决于本块内容；而本模式的行数又印在 `--selftest` 那一行 ⇒ 互为条件。
         实测：③ 的 md 在 125/126 行、⑤ 在 12/14 行之间来回跳，12 轮不收敛 —— 而每轮都「看起来在修」。
       ⇒ 本块的错误消息不引内容、不引行数；`--selftest`/`--verify-doc` 两行的行数一律不印
         （`_NOCOUNT_MODES`）。判据 = 本块不得引用依赖本块的量。
    ⑦ 本模式 ⛔ **不写任何文件**（只读 md、只起子进程、只打印）⇒ 它不可能落进它自己扫描的命名空间
       （「生成物落进自己的 glob」那类病在本模式上结构性地不成立）。
    ⑧ ⚠ 夹具（`_doc_self_live`）的 RC **从块自己记的那一行取**（⛔ 不写死 0）：写死 0 时，md 里若记着
       一次红的 run（`RC=1`），夹具与块【恒不符】⇒ ⑬a 恒红 ⇒ `--selftest` 恒红 ⇒ 它的实跑输出永远
       是「❌」⇒ md 的③块只能记那个 ⇒ 再喂还是恒红 —— **一个出来不来的死锁**（实测满 10 轮）。
"""

from __future__ import annotations

import argparse
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Tuple

# =====================================================================
# 1. 量纲代数
# =====================================================================
# 基本量纲：L 长度 · M 质量 · T 时间 · AMT 物质量(摩尔)
DIM_KEYS = ("L", "M", "T", "AMT")
Dim = Dict[str, int]


def dim_mul(a: Dim, b: Dim) -> Dim:
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, 0) + v
        if out[k] == 0:
            del out[k]
    return out


def dim_pow(a: Dim, n: int) -> Dim:
    return {k: v * n for k, v in a.items() if v * n != 0}


def dim_str(d: Dim) -> str:
    if not d:
        return "1"
    return "·".join(f"{k}^{d[k]}" for k in DIM_KEYS if k in d)


# --- 单位基表（unit 名 -> 量纲）---
# ⚠ 注意：mL 与 L 在此【都记为 L³】⇒ 尺度差(1e-3)本检查【看不到】。这是声明的失明。
UNIT_BASE: Dict[str, Dim] = {
    "1": {}, "AU": {}, "%": {}, "pct": {},
    "L": {"L": 3}, "mL": {"L": 3}, "dL": {"L": 3},
    "m": {"L": 1}, "km": {"L": 1}, "cm": {"L": 1}, "mm": {"L": 1},
    "s": {"T": 1}, "min": {"T": 1}, "h": {"T": 1}, "day": {"T": 1}, "ms": {"T": 1},
    "g": {"M": 1}, "kg": {"M": 1}, "mg": {"M": 1}, "µg": {"M": 1},
    "mol": {"AMT": 1}, "mmol": {"AMT": 1}, "mosmol": {"AMT": 1}, "µmol": {"AMT": 1},
    "U": {"AMT": 1, "T": -1},                      # 酶活单位 µmol/min
    "J": {"M": 1, "L": 2, "T": -2}, "kJ": {"M": 1, "L": 2, "T": -2},
    "W": {"M": 1, "L": 2, "T": -3},
    "N": {"M": 1, "L": 1, "T": -2},
    "bpm": {"T": -1},
    "step": {}, "beat": {},
    "°C": {},
}

SUPERS = {'⁰': 0, '¹': 1, '²': 2, '³': 3, '⁴': 4, '⁵': 5,
          '⁶': 6, '⁷': 7, '⁸': 8, '⁹': 9, '⁻': -1, '⁺': 1}

_RE_NAME = re.compile(r"[A-Za-zµμ%°][A-Za-z0-9_']*")
_RE_NUM = re.compile(r"\d+(?:\.\d+)?")
_RE_SUP = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+")


class UnitError(Exception):
    pass


class DimMismatch(Exception):
    pass


def _sup_int(run: str) -> int:
    sign = -1 if run.startswith('⁻') else 1
    digits = "".join(str(SUPERS[c]) for c in run if c in "⁰¹²³⁴⁵⁶⁷⁸⁹")
    if not digits:
        raise UnitError(f"坏上标 {run!r}")
    return sign * int(digits)


def tokenize(s: str) -> List[Tuple[str, object]]:
    toks: List[Tuple[str, object]] = []
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c.isspace():
            i += 1
            continue
        if c in '·*':
            toks.append(('mul', None)); i += 1; continue
        if c == '/':
            toks.append(('div', None)); i += 1; continue
        if c == '^':
            i += 1
            m = re.match(r'[+\-]?\d+', s[i:])
            if not m:
                raise UnitError(f"`^` 后缺指数: {s!r}")
            toks.append(('exp', int(m.group(0)))); i += m.end(); continue
        if c in SUPERS:
            m = _RE_SUP.match(s[i:])
            toks.append(('exp', _sup_int(m.group(0)))); i += m.end(); continue
        if c in '()':
            toks.append((c, None)); i += 1; continue
        if c in '+-':
            toks.append((c, None)); i += 1; continue
        m = _RE_NAME.match(s[i:])
        if m:
            toks.append(('name', m.group(0))); i += m.end(); continue
        m = _RE_NUM.match(s[i:])
        if m:
            toks.append(('num', float(m.group(0)))); i += m.end(); continue
        raise UnitError(f"无法识别的字符 {c!r} in {s!r}")
    return toks


# =====================================================================
# 2. 表达式求值（返回量纲；+/- 两侧量纲必须相等，否则 DimMismatch）
# =====================================================================
def eval_dim(expr: str) -> Dim:
    toks = tokenize(expr)
    pos = [0]

    def peek(k: int = 0):
        j = pos[0] + k
        return toks[j] if j < len(toks) else (None, None)

    def expr_():
        d = term()
        while peek()[0] in ('+', '-'):
            op = peek()[0]; pos[0] += 1
            d2 = term()
            if d != d2:
                raise DimMismatch(
                    f"`{op}` 两侧量纲不等: {dim_str(d)} vs {dim_str(d2)}  (in {expr!r})")
        return d

    def term():
        d = factor()
        while True:
            t = peek()[0]
            if t in ('mul', 'div'):
                pos[0] += 1
                d2 = factor()
                d = dim_mul(d, d2) if t == 'mul' else dim_mul(d, dim_pow(d2, -1))
            elif t in ('num', 'name', '('):          # 隐式乘法
                d = dim_mul(d, factor())
            else:
                break
        return d

    def factor() -> Dim:
        t, v = peek()
        if t == '-':
            pos[0] += 1; return factor()
        if t == '+':
            pos[0] += 1; return factor()
        if t == '(':
            pos[0] += 1
            d = expr_()
            if peek()[0] != ')':
                raise UnitError(f"缺右括号 in {expr!r}")
            pos[0] += 1
        elif t == 'num':
            pos[0] += 1; d = {}
        elif t == 'name':
            pos[0] += 1
            if v == 'exp':                            # exp(x)：x 必须无量纲
                if peek()[0] != '(':
                    raise UnitError(f"exp 后缺 ( in {expr!r}")
                pos[0] += 1
                arg = expr_()
                if peek()[0] != ')':
                    raise UnitError(f"exp( 缺右括号 in {expr!r}")
                pos[0] += 1
                if arg != {}:
                    raise DimMismatch(
                        f"exp 的指数不是无量纲: {dim_str(arg)}  (in {expr!r})")
                d = {}
            else:
                if v not in UNIT_BASE:
                    raise UnitError(f"未知单位/符号 {v!r} in {expr!r}")
                d = dict(UNIT_BASE[v])
        else:
            raise UnitError(f"意外的 token {t!r} in {expr!r}")
        t2, v2 = peek()
        if t2 == 'exp':
            pos[0] += 1
            d = dim_pow(d, int(v2))
        return d

    d = expr_()
    if pos[0] != len(toks):
        raise UnitError(f"表达式有剩余 token（可能漏了运算符）: {expr!r}")
    return d


# =====================================================================
# 3. 三分类表
# =====================================================================
STATE, CONTROL, OBSERVABLE = "state", "control", "observable"
CLASSES = (STATE, CONTROL, OBSERVABLE)
CLASS_CN = {STATE: "状态量", CONTROL: "控制量", OBSERVABLE: "观测量"}


@dataclass(frozen=True)
class Quantity:
    sym: str
    name: str
    cls: str
    unit: str
    protocol: str
    group: str = ""
    proxy: str = ""        # 观测量专用：DIRECT 或 被代理量符号
    err_mode: str = ""     # 代理误差模式
    source: str = ""
    levels: Tuple[Tuple[str, str, str, str], ...] = ()   # 类别型控制量的取值表


# ---------- 状态量 ----------
STATE_Q: List[Quantity] = [
    # —— 有氧能力类 ——
    Quantity("VO2max_rel", "最大摄氧量(相对)", STATE, "mL·kg⁻¹·min⁻¹",
             "递增负荷至力竭，逐口气体分析，取 30 s 最高滑动均值（VO2peak 判据）", "有氧能力",
             source="Levine 2008; 前作 §6.3(VO2max 是 OTS 的显著预测因子)"),
    Quantity("VO2max_abs", "最大摄氧量(绝对)", STATE, "L·min⁻¹",
             "同上，但不按体重归一", "有氧能力", source="同 VO2max_rel"),
    Quantity("vVO2max", "最大摄氧量速度", STATE, "m·min⁻¹",
             "递增跑台达到 VO2max 时的最小速度；田野替代 = 6 min 全力跑平均速度", "有氧能力",
             source="Billat; 前作 §2.2(I 区 95-100% VO2max)"),
    Quantity("LT1", "第一乳酸阈/有氧阈", STATE, "mmol·L⁻¹",
             "递增负荷血乳酸曲线第一个拐点（+0.4~0.5 mmol/L 于基线）；无创替代 = 通气阈 VT1", "有氧能力",
             source="前作 §2.2；⚠ 个体变异见 §2.3.4"),
    Quantity("LT2", "第二乳酸阈/无氧阈", STATE, "mmol·L⁻¹",
             "递增负荷曲线第二拐点（Dmax 法）；或固定 4 mmol/L (OBLA)", "有氧能力",
             source="前作 §2.2；对标 MLSS 的解释度 79-83%"),
    Quantity("MLSS", "最大乳酸稳态", STATE, "mmol·L⁻¹",
             "30 min 恒功率/恒速，最后 20 min 乳酸上升 < 1 mmol/L 的最高负荷", "有氧能力",
             source="前作 §2.2（LT2 对 MLSS 的一致度 ICC≥0.698，IJSM 2025）"),
    Quantity("vLT2", "乳酸阈速度", STATE, "m·min⁻¹",
             "LT2 对应的速度（递增试验插值或 30 min 计时后段配速）", "有氧能力",
             source="前作 §15.2（阈值速度解释成绩 65.9%/71.41%，JSCR 2021, n=16）"),
    Quantity("FTP", "功能阈值功率", STATE, "W",
             "20 min 全力计时 × 0.95；或 CP 实测替代", "有氧能力",
             source="Coggan & Allen（FTP 是 TSS/IF 的分母 ⇒ 它漂则整套 PMC 漂）"),
    Quantity("p_perf", "表现指数", STATE, "AU",
             "比赛成绩/计时测试折算的复合表现分（越高越好）", "有氧能力",
             source="Banister 1991（冲量-响应的输出端）"),
    Quantity("CP", "临界功率", STATE, "W",
             "3-5 次力竭试验的功率-力竭时间双曲关系拟合（2 参数）：P = CP + W'/t", "有氧能力",
             source="Monod & Scherrer 1965; Morton 1996"),
    Quantity("W_prime", "W' 无氧储备(曲率常数)", STATE, "kJ",
             "同一 CP 模型拟合的常数项（(P-CP)·t 的渐近值）", "有氧能力",
             source="Monod & Scherrer 1965; Skiba 2012"),
    Quantity("W_bal", "W' 余额", STATE, "kJ",
             "逐点用 Skiba W'BAL 模型积分（见方程 E9/E10）；归零时预测任务失败", "有氧能力",
             source="Skiba et al. 2012 MSSE; 逐字式见 Front Physiol 2022 PMC9549135"),
    Quantity("RE", "跑步经济性", STATE, "mL·kg⁻¹·m⁻¹",
             "次最大稳态跑（3-4 个速度）的气体分析，取单位距离净耗氧", "有氧能力",
             source="Sports Med 2024 meta doi:10.1007/s40279-023-01978-y"),
    Quantity("FatMax", "最大脂肪氧化强度", STATE, "g·min⁻¹",
             "分级递增试验中脂肪氧化率最大的点（间接测热法算 RER）", "有氧能力",
             source="前作 §2.2（Z2 脂肪氧化率接近最大）"),
    Quantity("DURA", "耐久性(durability)", STATE, "%",
             "长课前后测【同一指标】（RE / 阈值速度）的相对衰减率", "有氧能力",
             source="JFMK 2026 doi:10.3390/jfmk11030291; EJSS 2025 doi:10.1002/ejsc.70073"),
    Quantity("O2kin_tau", "VO2 动力学时间常数", STATE, "s",
             "阶跃负荷起始的逐口气体分析，一阶指数拟合的 tau", "有氧能力",
             source="前作 §15.2（VO2 动力学与被检量，MSSE 2026 doi:10.1249/mss.0000000000003991）"),

    # —— 疲劳类（冲量-响应 / PMC / ACWR）——
    Quantity("TRIMP", "训练冲量", STATE, "min",
             "由 HR 时间序列按 Banister 权重积分（见方程 E1）", "疲劳",
             source="Banister 1991; ⚠ 量纲 = 时间，文献常记作 AU"),
    Quantity("TSS", "训练压力分数", STATE, "AU",
             "由功率/配速与 FTP/阈值算（见方程 E2）; 跑步替代 = rTSS", "疲劳",
             source="Coggan & Allen《Training and Racing with a Power Meter》"),
    Quantity("CTL", "慢性训练负荷(体能)", STATE, "AU",
             "`load_synth` 的 42 天指数加权平均（见方程 E3）。"
             "⚠ 驱动量是【合成、无量纲】的 `load_synth`，⛔ **不是 TSS** —— "
             "与 TSS / TRIMP 的关系 = **未接**（见 load_synth 行与 E3 的 note）", "疲劳",
             source="Coggan PMC; tau=42 d（与实现一致：A3 Params.tau1（行号由 --coverage 现打，⛔ 不写死）；Kontro 2026 PLoS ONE："
                    "平台常取 42 d 体能 / 7 d 疲劳；文献拟合值 35-51 d）。"
                    "⚠ 量纲上的 AU ≡ 无量纲（本检查看不到这个差别 —— 见 §7.1 失明表）"),
    Quantity("ATL", "急性训练负荷(疲劳)", STATE, "AU",
             "`load_synth` 的 12 天指数加权平均（见方程 E4）⚠ 实现取 tau=12 d，"
             "⛔ 与 Coggan PMC 的 tau=7 d 不是同一个量、不可互换；"
             "⚠ 驱动量是合成 `load_synth`（⛔ 非 TSS，与 TSS 的关系 = **未接**）", "疲劳",
             source="tau=12 d 取实现约定（A3 Params.tau2；行号由 --coverage 现打，⛔ 不写死）；"
                    "12 d 落在文献拟合值 8-13 d 内（Kontro 2026 PLoS ONE Table 2：Busso 2003 13±3 / Morton 1990 11）；"
                    "⚠ Coggan PMC = 7 d（Kontro 2026 原文：平台常取 42 d 体能 / 7 d 疲劳）⇒ 两条谱系的同一位置【不同数】"),
    Quantity("TSB", "训练压力余额(form)", STATE, "AU",
             "= 前一日 CTL − 前一日 ATL（见方程 E5）", "疲劳",
             source="Coggan PMC"),
    Quantity("ACWR", "急慢性负荷比", STATE, "1",
             "短期负荷 / 长期负荷；⚠ 四种算法差异 16.2%~33.4%（见方程 E6）", "疲劳",
             source="前作 §7.2, J Athl Train 2024 doi:10.4085/1062-6050-0430.23"),
    Quantity("MONOT", "单调性", STATE, "1",
             "周内每日负荷均值 / 标准差（Foster 单调性）", "疲劳",
             source="Foster 1998"),
    Quantity("STRAIN", "应变", STATE, "1",
             "周负荷 × 单调性（Foster strain）", "疲劳", source="Foster 1998"),
    Quantity("sRPE_load", "课次 RPE 负荷", STATE, "AU",
             "RPE(CR10) × 课次时长(min)（Foster 法）", "疲劳",
             source="Foster 2001; ⚠ 训练 vs 比赛有系统偏差（前作 §6.3）"),
    Quantity("F_OR", "过度训练状态", STATE, "1",
             "分类：0=正常 1=功能性过度reach 2=非功能性过度训练", "疲劳",
             source="MSSE 2014 doi:10.1249/mss.0000000000000301; ⚠ OTS 无诊断阈值（IJSM 2025）"),
    Quantity("MUS_damage", "肌肉损伤状态", STATE, "AU",
             "由 CK / 离心负荷推算的损伤-修复状态（A3 建模用）", "疲劳",
             source="自建状态（A3 待实现）；观测代理 = CK"),

    # —— 底物类 ——
    Quantity("Gly_m", "肌糖原", STATE, "mmol·kg⁻¹",
             "肌肉活检（金标准）; 替代 = ¹³C-MRS 或糖原耗竭模型推算", "底物",
             source="Bergström & Hultman 1967; Front Physiol 2025 meta doi:10.3389/fphys.2025.1620943"),
    Quantity("Gly_l", "肝糖原", STATE, "g",
             "¹³C-MRS / 建模推算；直接活检不可行", "底物",
             source="J Appl Physiol 2024 doi:10.1152/japplphysiol.00521.2023（糖原耗竭建模）"),
    Quantity("TBW", "总体水", STATE, "L",
             "生物电阻抗或稀释法；训练中替代 = 体重差法", "底物", source="ACSM 补水立场声明"),
    Quantity("Na_bal", "钠平衡", STATE, "mmol",
             "汗钠损失（汗贴/ 汗液分析）− 摄入钠", "底物", source="ACSM 立场声明"),
    Quantity("Osm_pl", "血浆渗透压", STATE, "mosmol·kg⁻¹",
             "血样渗透压计；反映水合状态的直接量", "底物",
             source="前作 §7.1（脱水是 HR 漂移的混杂源之一）"),

    # —— 结构类 ——
    Quantity("DAM_tendon", "肌腱累积损伤", STATE, "AU",
             "由累积负荷与恢复缺口推算（A3 建模用）；观测代理 = 肌腱刚度 + 疼痛", "结构",
             source="自建；观测锚点见 Sports Med Int Open 2026 doi:10.1055/a-2930-7880"),
    Quantity("DAM_bone", "骨累积损伤", STATE, "AU",
             "由峰值冲击与载荷率推算（A3 建模用）", "结构",
             source="自建；⚠ 负荷-损伤因果方向不清（前作 §9.3.1）"),
    Quantity("ADAPT_tendon", "肌腱适应度", STATE, "AU",
             "结构性适应（胶原更新）的时间积分", "结构", source="自建（A3 待实现）"),
    Quantity("ADAPT_bone", "骨适应度", STATE, "AU",
             "骨结构对重复载荷的适应积分", "结构", source="自建（A3 待实现）"),

    # —— 神经肌肉类 ——
    Quantity("F_1RM", "最大力量(1RM)", STATE, "kg",
             "1RM 直接测试；或等长/等动向心峰值力矩", "神经肌肉",
             source="Sports Med 2024 meta doi:10.1007/s40279-023-01978-y"),
    Quantity("RFD", "力量发展速率", STATE, "N·s⁻¹",
             "力台/等动测力计的力矩-时间曲线斜率（0-200 ms）", "神经肌肉",
             source="JSCR 2025 umbrella doi:10.1519/jsc.0000000000005033"),
    Quantity("P_max_neu", "最大输出功率", STATE, "W",
             "跳跃（SJ/CMJ）测力台或短跑功率-速度剖面", "神经肌肉",
             source="前作 §2.2（神经肌肉区 = R 区/坡跑的价值）"),
    Quantity("RSI", "反应力量指数", STATE, "m·s⁻¹",
             "跌落跳：跳高/触地时间（RSI = h/t_c）", "神经肌肉",
             source="BMC SSMR 2026 meta doi:10.1186/s13102-026-01840-4（超等长）"),
    Quantity("STIFF", "肌腱刚度", STATE, "N·m⁻¹",
             "超声剪切波 / Myoton / 力台-超声联合", "神经肌肉",
             source="Sports Med Int Open 2026（⚠ 完整率崩塌：训练后仅 66%）"),
    Quantity("SSC_eff", "弹性回缩效率", STATE, "1",
             "含/不含预拉长的跳高差（肌肉-肌腱弹性储能利用）", "神经肌肉",
             source="自建派生；锚点同 RSI"),
]

# ---------- 控制量 ----------
CONTROL_Q: List[Quantity] = [
    # —— 跑量 ——
    Quantity("D_week", "周跑量", CONTROL, "km", "手表/APP 的周累计距离字段", "跑量",
             source="前作 §3.2b（92 份课表：峰值周 108/59/43 km）"),
    Quantity("T_week", "周训练时长", CONTROL, "min", "周累计 moving time（非 elapsed）", "跑量",
             source="前作 §4.1（LSD：时间 > 强度 > 距离）"),
    Quantity("D_30d", "月跑量", CONTROL, "km", "月累计距离", "跑量",
             source="EJAP 2023 doi:10.1007/s00421-022-05062-7（量/频率/单次距离交互）"),
    Quantity("n_ses_wk", "周课次", CONTROL, "1", "周内训练次数计数", "跑量",
             source="EJAP 2023（频率是独立于总量的变量）"),
    Quantity("D_LR", "单次最长距离", CONTROL, "km", "当周最长单次距离 (LRD)", "跑量",
             source="EJAP 2023（LRD 是独立变量）"),
    Quantity("D_avg", "单次平均距离", CONTROL, "km", "周总距离 / 周课次 (ARD)", "跑量",
             source="EJAP 2023（ARD 是独立变量）"),

    # —— 强度分布 ——
    Quantity("T_Z1", "Z1 主动恢复时长", CONTROL, "min", "心率/配速分区的累计时长（<72% HRmax）", "强度分布",
             source="IJSPP 2025 共识 doi:10.1123/ijspp.2024-0303"),
    Quantity("T_Z2", "Z2 基础有氧时长", CONTROL, "min", "73-80% HRmax 累计时长", "强度分布",
             source="同 T_Z1；⚠ 真实课表 Z2 占 63-67%（Sports Med Open 2024）"),
    Quantity("T_Z3", "Z3 节奏区时长", CONTROL, "min", "81-86% HRmax（M 配速域）累计时长", "强度分布",
             source="同 T_Z1"),
    Quantity("T_Z4", "Z4 阈值区时长", CONTROL, "min", "87-92% HRmax 累计时长", "强度分布",
             source="同 T_Z1；⚠ 真实课表仅 2-5%"),
    Quantity("T_Z5", "Z5 高强度时长", CONTROL, "min", ">93% HRmax 累计时长", "强度分布",
             source="同 T_Z1"),
    Quantity("F_hi", "高强度占比", CONTROL, "1", "Z4+Z5 时长 / 总时长", "强度分布",
             source="前作 §3.2（80/20 是观察性结论，非处方）"),
    Quantity("TID_model", "强度分布模型", CONTROL, "1", "分类：PYR 金字塔 / THR 阈值型 / POL 极化", "强度分布",
             source="Front Physiol 2025 doi:10.3389/fphys.2025.1657892（三模型随阶段迁移）"),

    # —— 单课结构 ——
    Quantity("t_ses", "单课时长", CONTROL, "min", "课次 moving time", "单课结构", source="—"),
    Quantity("n_rep", "组数", CONTROL, "1", "间歇课的工作段计数", "单课结构", source="—"),
    Quantity("d_rep", "单组距离", CONTROL, "m", "单个工作段距离", "单课结构", source="—"),
    Quantity("t_rec", "间歇时长", CONTROL, "s", "工作段之间的恢复时长", "单课结构",
             source="MSSE 2014 doi:10.1249/mss.0000000000000226（工作/恢复时长决定 W' 恢复）"),
    Quantity("v_work", "工作段配速", CONTROL, "m·min⁻¹", "工作段目标/实测速度", "单课结构", source="—"),
    Quantity("v_rec", "恢复段配速", CONTROL, "m·min⁻¹", "恢复段速度（决定 W' 恢复速率）", "单课结构",
             source="Skiba 2012（D_CP = 恢复功率 − CP）"),
    Quantity("SLOPE", "坡度", CONTROL, "%", "跑台坡度或 GPS 高程增益/距离", "单课结构",
             source="前作 §4（坡跑 = 低速度下取高负荷）"),
    Quantity("RPE_tgt", "目标 RPE", CONTROL, "1", "课次处方的目标主观用力（Borg CR10）", "单课结构",
             source="前作 §7.5"),

    # —— 课型（类别型控制量，每个取值带出处）——
    Quantity("SES_type", "课型", CONTROL, "1",
             "课次所属训练类型（类别变量，取值见 levels）", "课型",
             source="见 levels 逐条；★=用户清单中【无对应项】、由 A2 补全的类别（⛔ 不是「逐字没出现」）",
             levels=(
                 ("EZ", "轻松跑/有氧跑", "Z1-Z2", "Daniels E 跑；前作 §2.1b"),
                 ("REC", "恢复跑", "Z1", "Seiler Z1（区制出处：Seiler-Viken, Mentzoni, Seiler et al. 2025 Sci Rep doi:10.1038/s41598-025-17023-z（挪威标准化强度区框架）；Tønnessen, Sandbakk, Seiler & Haugen 2024 Sports Med doi:10.1007/s40279-024-02067-4（训练课模型·挪威最佳实践））；前作 §2.1a；★补全"),
                 ("LR", "长距离慢跑 LSD", "Z2", "前作 §4（60-150 min；时间>强度>距离）；★补全"),
                 ("MP", "马拉松配速跑", "Z3", "Daniels M 跑；前作 §2.1b；★补全（出处：Daniels J.《Daniels' Running Formula》第 4 版·Human Kinetics（⛔ 书·无 doi；VDOT E/M/T/I/R 五档））"),
                 ("TEMPO", "节奏跑", "Z3-Z4", "用户清单；前作 §4"),
                 ("THR", "乳酸阈跑", "Z4", "用户清单；Daniels T 跑"),
                 ("CV", "巡航间歇 cruise intervals", "Z4", "Daniels（阈值的分段化）；★补全（出处：Daniels J.《Daniels' Running Formula》第 4 版·Human Kinetics（⛔ 书·无 doi；VDOT E/M/T/I/R 五档））"),
                 ("INT", "间歇跑", "Z5", "用户清单；Daniels I 跑"),
                 ("REP", "重复跑", "Z5", "Daniels R 跑（跑步经济性/速度储备）；★补全（用户清单未列举此档；出处：Daniels J.《Daniels' Running Formula》第 4 版·Human Kinetics（⛔ 书·无 doi；VDOT E/M/T/I/R 五档））"),
                 ("HILL", "跑坡", "I-R", "用户清单；前作 §4"),
                 ("FARTLEK", "法特莱克跑", "混合", "用户清单；前作 §4（强度可变性本身）"),
                 ("PROG", "渐进跑 progression", "E→M→T", "前作 §4；★补全"),
                 ("SPRINT", "冲刺跑", "Z5+", "用户清单"),
                 ("ACC", "加速跑", "Z5+", "用户清单（渐进加速至近全速）"),
                 ("VAR", "变速跑", "混合", "用户清单"),
                 ("STRIDES", "上坡冲刺 strides", "Z5+", "短时 20-30 s 神经肌肉唤醒；★补全（⚠ 出处：⛔ 无同行评审**课型**出处 —— Europe PMC 2026-10-16 查 TITLE:strides 335 条、逐条读过标题、无一为课型研究；该名词只见于教练术语表（USTFCCCA Training Terminology / NSCA / 80/20 Endurance / Canadian Running 三分法，见 A2-DOMAINS-EXTERNAL-20261016.md:37）⇒ 准「术语级」；⚠ 机制近源（⛔ **非**本课型出处，覆盖 priming 一类）：Pereira et al. 2025 J Hum Kinet doi:10.5114/jhk/204371。⚠⚠ 待裁：本行写「**上坡**冲刺 strides」，而术语表把 strides 与 hill sprints **分列** ⇒ 疑与 HILL 混同）"),
                 ("YASSO", "Yasso 800", "Z4-Z5", "800 m 重复，以完赛时间做等价预测；★补全（用户写作「亚索」；⚠ 出处：⛔ 无同行评审验证 —— Europe PMC 2026-10-16 查 Yasso 66 条、**全为作者姓氏**（Yasso A.）、无一为 Yasso-800 预测效度研究；唯一一手 = 1 篇硕士论文（UCLouvain n=15，3 周前测，见 A2-DOMAINS-EXTERNAL-20261016.md:53）⇒ 性质近「评估工具·非课型」。⚠⚠ 待裁：宜否从 SES_type 移入 D12 评估域）"),
                 ("DT", "双阈值 double-threshold", "Z4", "同一天两节阈值课（挪威法核心）；★补全（出处：Kjøsen Talsnes, Torvik, Skovereng & Sandbakk 2024 Front Physiol doi:10.3389/fphys.2024.1428536 —— 同强度的「一节长课 vs 两节短课」急性生理反应对照 = 双阈值的一手证据；Sandbakk et al. 2025 Sports Med Open doi:10.1186/s40798-025-00848-3）"),
                 ("NRW", "挪威法 Norwegian method", "Z2+Z4", "乳酸引导(2-3.5 mmol/L)+大低强度量；★补全"
                  "（⚠ 2026-10-16 订正：原写「2.5-3.5」；出处 Casado/Foster/Bakken/Tjelta 2023 IJERPH 20(5):3782 "
                  "doi:10.3390/ijerph20053782 Table 1 `MIT (2)` 行 = 2–3.5 mmol·L⁻¹（3 区制第 2 区·马拉松配速）；"
                  "正文总目标区间 = `2 to 4.5`。⚠ 原值来源 = 同文 Table 2（Bakken 周计划）的上午课 2.5 / 下午课 3.5 "
                  "被当成一个区间的上下界）"),
                 ("CANOVA", "Canova 变速/专项块", "混合", "Canova 的变速与专项化周期；★补全（Sport Med Open 2022 doi:10.1186/s40798-022-00438-7）"),
                 ("B2B", "背靠背长跑", "Z2", "连续两天长距离（模拟比赛后段疲劳）；★补全（⚠ 出处：本轮**未核到**外部文献 —— Europe PMC 2026-10-16 查 consecutive long runs **0 条**、back-to-back AND runs 全为噪声 ⇒ ⛔ **不写成「不存在」**，只是本轮检索式未命中；一手出处现为跑者/教练实践）"),
                 ("TRAIL", "越野/下坡跑", "Z2-Z4", "离心负荷与地形适应；★补全（出处：García-Valiente et al. 2026 Muscles doi:10.3390/muscles5010009（越野跑肌肉/神经肌肉/心肌损伤系统综述）；Muñoz de la Cruz et al. 2026 IJSPP doi:10.1123/ijspp.2025-0544（越野跑神经肌肉疲劳系统综述）；Looney, Hoogkamer & Kram 2026 Eur J Appl Physiol doi:10.1007/s00421-025-05999-5（平地/上坡/下坡跑的代谢能耗）。⚠ 与 ext/assessment 的 DHR 存在**归域冲突**（见 ext/assessment/README.md §5.4）·待裁）"),
                 ("RACE", "比赛/模拟赛", "混合", "前作 §11（配速执行）"),
             )),

    # —— 力量训练 ——
    Quantity("STR_type", "力量课型", CONTROL, "1",
             "力量训练类型（类别变量，取值见 levels）", "力量",
             source="见 levels 逐条；★=用户清单中【无对应项】、由 A2 补全的类别",
             levels=(
                 ("HEAVY", "大负荷 ≥80% 1RM", "max strength", "Sports Med 2024 meta（moderate 确定性）；前作 §5.1"),
                 ("SUBMAX", "次最大 40-79% 1RM", "hypertrophy/endurance", "Sports Med 2024 meta"),
                 ("PLYO", "超等长 plyometric", "SSC/RFD", "BMC SSMR 2026 doi:10.1186/s13102-026-01840-4；★补全"),
                 ("ISO", "等长 isometric", "tendon/角度特异力量", "Sports Med Open 2026 doi:10.1186/s40798-026-01105-x；★补全"),
                 ("ECC", "离心 eccentric", "肌腱/损伤耐受", "前作 §5.3（超等长对跟腱/足底的附加负荷）；★补全"),
                 ("CON", "向心 concentric", "基础力量", "★补全"),
                 ("SINGLE", "单腿 single-leg", "平衡/专项特异性", "★补全"),
                 ("NEURO", "神经肌肉控制训练", "防伤(降 RRI 47%)", "RCT 264 人 doi:10.1080/15438627.2025.2558950；★补全"),
                 ("COMPLEX", "复合/组合 complex training", "力量+爆发配对", "Front Sports Act Living 2026 doi:10.3389/fspor.2026.1875978；★补全"),
                 ("CORE", "核心力量", "躯干稳定", "用户清单（核心）；防伤 RCT 成分之一"),
                 ("ANKLE", "脚踝力量/刚度", "落地控制", "用户清单（脚踝）；A2 补全其量化形式（STIFF/RSI）"),
                 ("HIP", "臀部力量/髋外展", "控制对侧骨盆下沉(CPD)", "用户清单（臀部）；J Appl Biomech 2026（CPD 与损伤部位负荷）"),
             )),
    Quantity("p_1RM", "负荷强度", CONTROL, "1", "该组负荷 / 1RM（%1RM，以比例存）", "力量",
             source="Sports Med 2024 meta"),
    Quantity("n_sets", "组数", CONTROL, "1", "力量动作的组数", "力量", source="—"),
    Quantity("n_reps", "每组次数", CONTROL, "1", "力量动作的每组重复数", "力量", source="—"),
    Quantity("t_ecc", "离心时长", CONTROL, "s", "向心-离心节奏中的离心段时长（tempo）", "力量",
             source="★A2 补全；与 SJMSS 2026 速度损失论述同族"),
    Quantity("VL_str", "力量负荷量", CONTROL, "kg", "∑(负荷 × 次数)（volume-load，单位 kg）", "力量",
             source="SJMSS 2026（速度损失与同期训练适应）"),
    Quantity("RI_s", "组间间歇", CONTROL, "s", "力量动作的组间休息", "力量", source="—"),

    # —— 恢复手段 ——
    Quantity("t_sleep", "睡眠时长", CONTROL, "h", "可穿戴/自报的睡眠总时长", "恢复",
             source="前作 §6.2（睡眠是恢复输入）；Sports 2026 doi:10.3390/sports14090412"),
    Quantity("n_rest", "完全休息日", CONTROL, "1", "周内 0 训练的日数", "恢复",
             source="前作 §3.1（至少 1 天完全休息）"),
    Quantity("T_actrec", "主动恢复时长", CONTROL, "min", "Z1 恢复跑/交叉训练的时长", "恢复",
             source="前作 §6.1（主动恢复 = Z1）"),
    Quantity("REC_type", "恢复手段类型", CONTROL, "1",
             "类别：睡眠/冷热疗/压缩/按摩/营养/主动恢复", "恢复",
             source="Front Physiol 2026（micro-recovery dosing）；★A2 补全其分类"),
    Quantity("T_taper", "减量时长", CONTROL, "day", "减量期天数（与 2-4 周大负荷配对）", "减量",
             source="SJMSS 2019 doi:10.1111/sms.13536; MSSE 2014"),
    Quantity("f_taper_vol", "减量期量削减比例", CONTROL, "1", "1 − (减量期量 / 基线量)", "减量",
             source="前作 §12.1（砍量）"),
    Quantity("f_taper_int", "减量期强度保留比例", CONTROL, "1", "减量期强度 / 基线强度（应≈1）", "减量",
             source="前作 §12.1（保强度/频率）"),

    # —— 营养时序 ——
    Quantity("CHO_race", "赛中碳水速率", CONTROL, "g·h⁻¹", "能量胶+饮料的实测摄入 g/h", "营养",
             source="J Appl Physiol 2024 doi:10.1152/japplphysiol.00521.2023（现行 30-90 g/h）"),
    Quantity("CHO_day", "日碳水摄入", CONTROL, "g·kg⁻¹·day⁻¹", "饮食记录", "营养",
             source="IJSNEM 2026 doi:10.1123/ijsnem.2025-0073（营养周期化）"),
    Quantity("PRO_day", "日蛋白摄入", CONTROL, "g·kg⁻¹·day⁻¹", "饮食记录", "营养",
             source="IJSNEM 2026"),
    Quantity("FLUID_rate", "补液速率", CONTROL, "mL·h⁻¹", "赛中计划/实测的液体摄入速率", "营养",
             source="ACSM 立场声明；⚠ 受胃排空上限约束"),
    Quantity("Na_rate", "补钠速率", CONTROL, "mg·h⁻¹", "电解质片/饮料的钠摄入", "营养",
             source="ACSM 立场声明"),
    Quantity("CAF", "咖啡因剂量", CONTROL, "mg·kg⁻¹", "赛前/赛中摄入量", "营养",
             source="⚠ 咖啡因是 HR 观测量的混杂源（见 HR 的 err_mode）"),
    Quantity("CHO_ox_rate", "外源碳水氧化率", CONTROL, "g·h⁻¹", "¹³C 标记底物呼出比（金标准）", "营养",
             source="J Appl Physiol 2024（男 5.1±0.5 / 女 4.4±0.5 g/h）"),

    # —— 模型驱动量（⚠ 合成，⛔ 非实测、非教练决定）——
    Quantity("load_synth", "合成训练负荷（模型驱动序列）", CONTROL, "1",
             "[来源]=A3 `synthetic_history(seed=7, base=60.0)` 生成的每日负荷序列（28 周 3:1 节奏）"
             "—— ⛔ 不是实测、也不是教练能下的决定；[单位]=无量纲（`1`）；"
             "[与 TSS/TRIMP 的关系]=**未接**（⛔ 逐字「未接」，不是留空：本团队里没有任何一处把 "
             "load 与 TSS / TRIMP 做过标定或换算 —— 换个名字不改变这一点）", "模型驱动（合成）",
             source="⛔ 无文献（它是合成序列，不是训练学量）；对应 A3 的 `load`，"
                    "由 `--coverage` 的 R6 逐 token 核"),
]

# ---------- 观测量 ----------
OBSERVABLE_Q: List[Quantity] = [
    Quantity("HR", "心率", OBSERVABLE, "bpm",
             "胸带 ECG / 腕式 PPG，逐拍或 1 s 平均", "心血管",
             proxy="LOAD_int", err_mode="①热应激：同一代谢负荷下 HR 偏高，被读成负荷上升；"
                                      "②咖啡因/交感兴奋：静息与运动 HR 均偏高；"
                                      "③心率漂移(cardiac drift)：长课同配速下 HR 上漂，被读成负荷上升。"
                                      "反向：疲劳/副交感亢进时同配速 HR 偏低 ⇒ 把「状态差」读成「负荷降低」",
             source="前作 §7.1/§7.3(a)；Front Physiol 2026 doi:10.3389/fphys.2026.1807399"),
    Quantity("HR_rest", "晨起静息心率", OBSERVABLE, "bpm",
             "晨起卧位/立位 1-5 min 平均", "心血管",
             proxy="AUTON", err_mode="双向：过度训练时可能【升高也可能不升】⇒ 任何单向阈值规则必漏检",
             source="前作 §6.3（EJAP 2024 doi:10.1007/s00421-024-05601-4）"),
    Quantity("HR_max", "最大心率", OBSERVABLE, "bpm",
             "递增跑台实测峰值；或比赛末段峰值", "心血管",
             proxy="EFFORT_max", err_mode="项目特异性（跑 vs 骑差数 bpm）+ 当日状态 ⇒ 单次测量系统性低估，"
                                        "且【低估 HRmax 会把所有分区边界整体下移】",
             source="前作 §2.1（分区以 %HRmax 定义）"),
    Quantity("HRr", "心率储备比", OBSERVABLE, "1",
             "= (HR − HR_rest) / (HR_max − HR_rest)，派生自 HR", "心血管",
             proxy="LOAD_int", err_mode="继承 HR 的全部误差，且叠加 HR_rest/HR_max 两个分母的误差（误差放大）",
             source="Banister 1991；前作 §2.1"),
    Quantity("v", "配速/速度", OBSERVABLE, "m·min⁻¹",
             "GPS/加速度计/跑台；分段配速字段", "外部负荷",
             proxy="LOAD_ext", err_mode="不含内部代价：同一配速在不同人/天气/疲劳下代价差数倍；"
                                       "坡度、风、地面未知时偏得更远；GPS 在林荫/弯道系统性低估距离",
             source="前作 §7.1（配速 = 外部负荷的低成本代理）"),
    Quantity("P_ext", "外部功率", OBSERVABLE, "W",
             "跑步功率计 / 骑行功率计", "外部负荷",
             proxy="LOAD_ext", err_mode="功率计标定漂移；跑步功率的算法差异（风/坡的建模方式）；"
                                       "室内外不一致 ⇒ 跨情境不可比",
             source="Coggan & Allen（TSS 以功率为输入）"),
    Quantity("NP", "标准化功率", OBSERVABLE, "W",
             "由逐秒功率做 30 s 滚动平均后再取 4 次方平均、开 4 次方（Coggan 法）", "外部负荷",
             proxy="LOAD_ext", err_mode="30 s/4 次方是【人为定义】的加权 ⇒ 变异性越高，NP 与平均功率差越大"
                                       "（这是设计意图，同时也是误差源）；功率计漂移被 4 次方放大",
             source="Coggan & Allen《Training and Racing with a Power Meter》"),
    Quantity("IF", "强度因子", OBSERVABLE, "1",
             "= NP / FTP（设备/软件自动给出）", "外部负荷",
             proxy="LOAD_int", err_mode="由【两个都会漂的量】相除得到 ⇒ 误差相乘；"
                                       "FTP 若用 20 min 测试估算，则它随训练状态移动 ⇒ IF 会同时反映状态与努力",
             source="Coggan & Allen"),
    Quantity("RPE", "主观用力感", OBSERVABLE, "1",
             "Borg CR10 或 6-20 量表，课后 30 min 内自报", "内部负荷",
             proxy="LOAD_int", err_mode="训练 vs 比赛存在【系统性差异】⇒ 不能跨情境混用；"
                                       "个体标定不同；会被目标配速反向锚定（知道该跑多少 ⇒ 报该报的数）",
             source="前作 §6.3/§7.5（IJSPP 2026 sRPE 系统偏差）"),
    Quantity("La", "血乳酸", OBSERVABLE, "mmol·L⁻¹",
             "指尖/耳垂毛细血管血，乳酸仪", "代谢",
             proxy="LT2", err_mode="采血时点与部位不同会改值；MLSS 处乳酸浓度存在【真实个体差异且可重复】"
                                  "⇒ 用群体阈值(4 mmol/L)替代个体阈值会双向错",
             source="前作 §2.2/§2.3.4"),
    Quantity("HRV", "心率变异性 RMSSD", OBSERVABLE, "ms",
             "晨起 1-5 min 卧位 ECG/PPG，逐日采集", "自主神经",
             proxy="AUTON", err_mode="①只反映【副交感】，对交感亢进型过度训练失明；"
                                    "②易受呼吸/体位/酒精/睡眠混杂；③单次测量价值低（须周平均+CV）",
             source="前作 §7.4（Sensors 2025 doi:10.3390/s26010003）"),
    Quantity("HRV_CV", "HRV 周变异系数", OBSERVABLE, "1",
             "周内 RMSSD 的 SD/均值", "自主神经",
             proxy="AUTON", err_mode="继承 HRV 的混杂，且对采样缺失极敏感（周内少几天就失真）",
             source="前作 §7.4（建议用周平均与 CV）"),
    Quantity("DFA_a1", "HRV 分形标度指数", OBSERVABLE, "1",
             "逐拍 HRV 的 DFA alpha1（设备/软件实时计算）", "自主神经",
             proxy="VT1", err_mode="较新：α1=0.75↔HRVT1、0.5↔HRVT2 的对应仍在验证；对伪迹极敏感",
             source="前作 §7.4（Front Sports Act Living 2021）"),
    Quantity("Sleep_h", "睡眠时长(实测)", OBSERVABLE, "h",
             "可穿戴（体动/心率）或自报", "恢复",
             proxy="RECOVERY", err_mode="可穿戴的睡眠分期准确度有争议；自报受情绪与前夜影响 ⇒ 系统性偏离",
             source="前作 §6.2"),
    Quantity("Sleep_q", "睡眠质量(主观)", OBSERVABLE, "1",
             "1-5 或 1-10 自评量表", "恢复",
             proxy="RECOVERY", err_mode="主观量表与客观睡眠参数相关弱；人群间标定不同",
             source="前作 §6.2"),
    Quantity("BF_sick", "感染/患病事件", OBSERVABLE, "1",
             "症状自报（每次 0/1）", "恢复",
             proxy="DIRECT",
             source="MSSE 2014（F-OR 组感染 70% vs AF 20% vs CTL 10%）"),
    Quantity("CK", "肌酸激酶", OBSERVABLE, "U·L⁻¹",
             "静脉血或指尖血 CK 检测", "结构",
             proxy="MUS_damage", err_mode="个体间差异极大；与损伤程度非线性（相同 CK 对应不同损伤）"
                                         "⇒ 既不宜作绝对阈值，也不宜跨个体比较",
             source="前作 §5.3/§6（EIMD 标志物）"),
    Quantity("Stiff_tendon", "肌腱刚度(实测)", OBSERVABLE, "N·m⁻¹",
             "超声剪切波弹性成像 / Myoton", "结构",
             proxy="DAM_tendon", err_mode="测量完整率崩塌：训练后仅 66%、内部负荷 52%、外部负荷 38%"
                                         "⇒ 缺失不产生任何告警（前作 §13.2b）",
             source="Sports Med Int Open 2026 doi:10.1055/a-2930-7880"),
    Quantity("PACE_split", "分段配速", OBSERVABLE, "s·km⁻¹",
             "比赛/训练的分段计时点（5K…40K）", "外部负荷",
             proxy="LOAD_ext", err_mode="分段点位置本身是人为的；同一天气变化被并入「后段变慢」",
             source="前作 §11.2（78,912 人配速模式）"),
    Quantity("CAD", "步频", OBSERVABLE, "step·min⁻¹",
             "可穿戴/手表步频字段", "生物力学",
             proxy="IMPACT", err_mode="提高步频改善的是【生物力学代理指标】（冲击、负荷率），"
                                     "从代理到【损伤发生率】的推论链未被补上",
             source="前作 §9.2c（Cureus 2025，18 研究）"),
    Quantity("GCT", "触地时间", OBSERVABLE, "ms",
             "可穿戴/惯性传感器", "生物力学",
             proxy="IMPACT", err_mode="与步频高度共线 ⇒ 同时作为两个自变量会引入共线性；"
                                     "不同设备的定义不一致",
             source="前作 §9.2（步态证据相互矛盾）"),
    Quantity("Sweat_rate", "出汗率", OBSERVABLE, "L·h⁻¹",
             "训练前后称重法（校正摄入/排汗）", "环境/水合",
             proxy="TBW", err_mode="称重法假设条件稳定；个体内变异可达 2 倍 ⇒ 单次测量不足以定处方",
             source="ACSM 立场声明"),
    Quantity("T_amb", "环境温度/热指数", OBSERVABLE, "°C",
             "气象台/手表温度", "环境",
             proxy="DIRECT",
             source="前作 §11.2(d-1)（气温独立解释完赛时间约 11% 变异）"),
    Quantity("NO2", "二氧化氮浓度", OBSERVABLE, "µg·m⁻³",
             "空气质量监测/CAMS 再分析", "环境",
             proxy="DIRECT",
             source="前作 §11.2(d-2)（NO₂ 每 +1 µg/m³ → 慢 1.43-1.56 min）"),
    Quantity("PM25", "PM2.5 浓度", OBSERVABLE, "µg·m⁻³",
             "空气质量监测/CAMS 再分析", "环境",
             proxy="DIRECT",
             source="前作 §11.2(d-2)（关联弱于 NO₂）"),
    Quantity("AQI_heat", "热指数 HI", OBSERVABLE, "°C",
             "气温+湿度合成", "环境",
             proxy="DIRECT",
             source="Sports Med Open 2026（校正项之一）"),
]

ALL_Q: List[Quantity] = STATE_Q + CONTROL_Q + OBSERVABLE_Q


# =====================================================================
# 4. 方程（量纲检查对象）
# =====================================================================
# 方程里可出现的标识符：
#   · 本体符号（Quantity.sym）
#   · 单位名（UNIT_BASE）
#   · EQ_PARAMS 里的模型参数（不在三张表里，单位在此声明）
#   · 数字
#   · exp(·) 函数（参数必须无量纲 —— 这是一条真实断言）

EQ_PARAMS: Dict[str, Tuple[str, str]] = {
    # name: (unit, 说明)
    # ⚠ tau_CTL / tau_ATL 的值是【约定】，不是可调旋钮：⛔ 不给开关（加开关 = 事后挑口径，
    #    本仓明令禁止）。取值来源与分歧见对应 Quantity 的 source 字段。
    "tau_CTL": ("day", "体能时间常数 = 42 d（Coggan PMC；与 A3 Params.tau1 一致）"),
    "tau_ATL": ("day", "疲劳时间常数 = 12 d（实现约定，A3 Params.tau2）；"
                       "⛔ Coggan PMC 用 7 d —— 不是同一个量"),
    "tau_W":   ("s", "W' 恢复时间常数（Skiba 模型）⚠ 尺度分歧：A3 Params.tau_wprime_min 用【分钟】(6.0)"),
    "D_CP":    ("W", "恢复功率 − CP（Skiba 模型）"),
    "c_tau":   ("1/W", "τ_W' 经验式的系数 0.01 —— ⚠ 它【带单位】W⁻¹，去掉单位则量纲检查变红"),
    "k_1":     ("AU·min⁻¹", "Banister 体能增益系数"),
    "k_2":     ("AU·min⁻¹", "Banister 疲劳增益系数"),
    "p0":      ("AU", "Banister 基线表现"),
    "CHO_in":  ("mmol·kg⁻¹·min⁻¹", "肌糖原输入速率（血葡萄糖摄取）"),
    "CHO_out": ("mmol·kg⁻¹·min⁻¹", "肌糖原输出速率（氧化+糖酵解）"),
}

# 下标别名 -> 本体符号（显式列出，不用隐式规则，避免悄悄漂移）
ALIAS: Dict[str, str] = {
    "CTL_t": "CTL", "CTL_{t-1}": "CTL",
    "ATL_t": "ATL", "ATL_{t-1}": "ATL",
    # ⛔ 这里【故意没有】"TSS_t": "TSS" —— 见 E3/E4：驱动量是 load_synth，⛔ 不是 TSS。
    #    删掉这条别名的理由：留着它，任何方程写下 TSS_t 都会【静默】被换成 TSS 而检查通过
    #    （也就是把「假归属」留在定义域里）。删掉后，若谁再把 TSS_t 写进方程，
    #    substitute 找不到符号 ⇒ 当场 UnitError ⇒ 红。
    "HR_1": "HR", "HR_2": "HR",
    "v_1": "v", "v_2": "v",
    "VO2max_rel": "VO2max_rel",
    "Load_7": "load_synth", "Load_28": "load_synth",
}


@dataclass(frozen=True)
class Equation:
    name: str
    expr: str      # "LHS = RHS"
    note: str = ""
    source: str = ""


EQUATIONS: List[Equation] = [
    Equation("E1 TRIMP(Banister)",
             "TRIMP = t_ses · HRr · 0.64 · exp(1.92 · HRr)",
             "男性版；女性版 0.86·exp(1.67·HRr)。⚠ LHS 量纲 = 时间(min)，文献常写 AU ⇒ "
             "【AU 是命名，不是量纲】。exp 的指数必须无量纲 —— 这是真断言。",
             "Banister 1991; 前作 §7.1"),
    Equation("E2 TSS(Coggan)",
             "TSS = (t_ses · NP · IF) / (FTP · 60 · min) · 100",
             "60 = min/h 的换算（纯数）。要求 NP/FTP 同为 W、IF 无量纲。",
             "Coggan & Allen《Training and Racing with a Power Meter》"),
    Equation("E3 CTL 递推(EWMA, τ=42 d)",
             "CTL_t = CTL_{t-1} + (load_synth - CTL_{t-1}) · day / tau_CTL",
             "离散递推；步长 1 天。tau_CTL = 42 day ⇒ RHS 的 day/day = 1 ⇒ 与 LHS 的 AU 相容。"
             "⚠ 若把 τ 写成无量纲 42，则增量带上 1/day，与 CTL 不相容。"
             "⚠⚠ **驱动量 = load_synth（无量纲合成负荷），⛔ 不是 TSS**：Coggan 原式以 TSS 驱动，"
             "而本团队的实现里 load 与 TSS/TRIMP 的关系 = **未接**（没有标定、没有换算）。"
             "⚠ 本检查看不见 AU ↔ 无量纲 的差别（UNIT_BASE 里二者同记为空量纲 ⇒ 属声明过的失明）。"
             "⚠ 与 A3 一致：Params.tau1 = 42.0。",
             "结构 = Coggan PMC；驱动量 = 实现约定（A3 `load` ⇒ 本表 load_synth）"),
    Equation("E4 ATL 递推(EWMA, τ=12 d —— ⚠ 与 Coggan PMC 的 7 d 不同)",
             "ATL_t = ATL_{t-1} + (load_synth - ATL_{t-1}) · day / tau_ATL",
             "同 E3 的量纲结构，但 tau_ATL = **12 day**。"
             "⚠ 本条是与 A3 对账后的【裁决】结果：以可执行件为准（A3 Params.tau2 = 12.0）。"
             "⛔ 12 与 Coggan PMC 的 7【不是同一个量、不可互换】；12 d 落在文献拟合值 8-13 d 内。"
             "⚠ 驱动量同 E3 = load_synth（与 TSS 的关系 = **未接**）。",
             "实现约定（A3 Params.tau2）；文献区间 Kontro 2026 PLoS ONE Table 2（Busso 2003 13±3 / Morton 1990 11）"),
    Equation("E5 TSB",
             "TSB = CTL - ATL",
             "PMC 用的是【前一日】的 CTL/ATL；量纲上三者同单位。", "Coggan PMC"),
    Equation("E6 ACWR",
             "ACWR = Load_7 / Load_28",
             "⚠ 四种算法（周负荷/耦合 RA/非耦合 RA/EWMA）判定比例 16.2%~33.4% —— "
             "量纲检查对它们【全部通过】，因为差异在【算法】不在【量纲】。"
             "⚠ 两个 Load 的驱动量 = load_synth（无量纲合成负荷），⛔ 不是 sRPE_load："
             "A3 的 acwr_* 四个函数实测都吃同一个 `loads` 序列 ⇒ 此前把 Load_7/Load_28 当 sRPE_load"
             "是**同一处假归属的第二个落点**（已订正）。",
             "前作 §7.2；驱动量订正见 --coverage 对账"),
    Equation("E7 Banister 冲量-响应",
             "p_perf = p0 + (k_1 · TRIMP) - (k_2 · TRIMP)",
             "k1/k2 带单位 AU·min⁻¹ ⇒ 乘积回到 AU。⚠ 这里两个 TRIMP 指【不同指数加权的和】，"
             "不在本式展开。",
             "Banister 1991; PLoS ONE 2026 doi:10.1371/journal.pone.0341721"),
    Equation("E8 CP 两参数模型",
             "P_ext = CP + W_prime / (1 · s)",
             "kJ/s = kW ⇒ 与 W 相容（尺度差 1000 本检查看不到）。",
             "Monod & Scherrer 1965; Morton 1996"),
    Equation("E9 W'bal(Skiba)",
             "W_bal = W_prime - (P_ext · tau_W)",
             "积分项的一次近似：W·s = J，与 kJ 同量纲。逐字式见 PMC9549135。",
             "Skiba et al. 2012 MSSE"),
    Equation("E10 τ_W' 经验式",
             "tau_W = (546 · s) · exp(-(c_tau · D_CP)) + (316 · s)",
             "⭐ 这是本检查最有价值的一条：系数 0.01 的量纲是 W⁻¹。"
             "若把它当纯数（不声明 1/W），exp 的指数就带 W ⇒ 本条变红。",
             "Skiba et al. 2012; 逐字见 Front Physiol 2022 PMC9549135"),
    Equation("E11 肌糖原收支",
             "Gly_m = Gly_m + (CHO_in - CHO_out) · min",
             "(mmol·kg⁻¹·min⁻¹)(min) = mmol·kg⁻¹ ⇒ 与 LHS 相容。",
             "自建（A3 待实现）；锚点 Front Physiol 2025 meta"),
    Equation("E12 心率漂移/解耦",
             "(1 · pct) = ((HR_2 / v_2) / (HR_1 / v_1) - 1) · 100",
             "Pw:HR 解耦百分比：两侧比值的比无量纲 ⇒ 可乘 100 写成 %。",
             "Front Physiol 2026 doi:10.3389/fphys.2026.1807399"),
    Equation("E13 跑步经济性定义",
             "RE = VO2max_rel / v",
             "(mL·kg⁻¹·min⁻¹)/(m·min⁻¹) = mL·kg⁻¹·m⁻¹。"
             "⚠ 习惯写法 mL·kg⁻¹·km⁻¹ 与之只差尺度 1000 —— 本检查【看不到】（声明过的失明）。",
             "Sports Med 2024 meta"),
    Equation("E14 vVO2max 反解",
             "vVO2max = VO2max_rel / RE",
             "(mL·kg⁻¹·min⁻¹)/(mL·kg⁻¹·m⁻¹) = m·min⁻¹ ⇒ 与 LHS 相容。",
             "Billat; 派生自 E13"),
    Equation("E15 结构损伤累积(自建假设)",
             "DAM_tendon = DAM_tendon · (1 - k_rep · day) + IMPACT_t · day",
             "⚠ 本条含【自建】假设：k_rep 带 1/day、IMPACT_t 带 AU/day。"
             "K 未定 ⇒ 本式只声明【量纲齐】，不声明【预测力】（按 S3，未标定前不得称为成果）。",
             "自建（A3 待实现）"),
]

# E15 用到的额外 EQ_PARAMS
EQ_PARAMS.update({
    "k_rep":    ("1/day", "损伤修复速率常数（自建，未标定）"),
    "IMPACT_t": ("AU/day", "单位时间的冲击输入（自建，未标定）"),
})

# 本体里需要但只作为【内部载荷名】出现的符号（用于 proxy 目标校验）
LOAD_NODES = {
    "LOAD_int": "内部负荷（代谢/生理代价）—— 本身不是可测量，是可观测的代理目标",
    "LOAD_ext": "外部负荷（做功）—— 同上",
    "AUTON": "自主神经状态",
    "EFFORT_max": "最大用力能力",
    "VT1": "通气阈 1",
    "RECOVERY": "恢复状态",
    "IMPACT": "冲击/生物力学载荷",
    "MUS_damage": "肌肉损伤状态（本体中的状态量）",
    "DAM_tendon": "肌腱累积损伤（本体中的状态量）",
    "TBW": "总体水（本体中的状态量）",
    "LT2": "第二乳酸阈（本体中的状态量）",
}


# =====================================================================
# 4b. A3 模拟器落地对账表（⭐ 声明 ≠ 实现 —— 本表把二者分开）
#     ⚠ 本表的每一行都由 `--coverage` **回到 A3 的源文件里逐 token 核**，
#       ⛔ 不是我在散文里声称的。A3 改了 token ⇒ 本表变红（这正是要的）。
# =====================================================================
import os as _os

SIM_MODEL_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                               "sim", "model.py")

# A2 符号 -> [(A3 里的 token, 落地程度)]
#   程度三值：FULL = 同一量、同粒度；PARTIAL = 机制在但【粒度/口径不同】；见 notes
SIM_IMPLEMENTED: Dict[str, List[Tuple[str, str]]] = {
    # ---- 模型驱动量（A3 §3 的输入）----
    "load_synth":     [("load", "FULL")],   # ⚠ 同一量：无量纲合成负荷序列（本表 2026-10-15 收编）
    # ---- 冲量-响应（A3 §3）----
    "CTL":            [("ctl", "FULL"), ("tau1", "FULL")],
    "ATL":            [("atl", "FULL"), ("tau2", "FULL")],
    "TSB":            [("tsb", "FULL")],
    # ---- 临界功率 / W'bal（A3 §4）----
    "CP":             [("cp_watts", "FULL")],
    "W_prime":        [("w_prime_kj", "FULL")],
    "W_bal":          [("wbal_kj", "FULL")],
    "tau_W":          [("tau_wprime_min", "PARTIAL")],   # ⚠ 尺度：A3 用【分钟】，A2 声明【秒】
    # ---- 糖原（A3 §5）----
    "Gly_m":          [("glycogen_store_g", "PARTIAL")],  # ⚠ 量纲近似：A3 用 g，A2 声明 mmol·kg⁻¹
    "CHO_ox_rate":    [("cho_ox_rate_g_per_min", "PARTIAL")],  # ⚠ 尺度：A3 g/min，A2 g/h（×60）
    # ---- ACWR（A3 §7）----
    "ACWR":           [("acwr_rolling_coupled", "FULL"), ("acwr_ewma", "FULL")],
    # ---- 累积损伤（A3 §6）----
    "DAM_tendon":     [("damage_series", "PARTIAL")],  # ⚠ A3 只有【一个】合并 damage，未拆分
    "DAM_bone":       [("damage_series", "PARTIAL")],  # ⚠ 同上：与本行共享同一个 A3 量
}

# ⚠ 反向：A3 里【有】、而 A2 表里【没有】对应符号的量（对账的另一半方向）
A3_WITHOUT_A2: List[Tuple[str, str]] = [
    # ⚠ `load` 曾在本表里（2026-10-15 之前）—— 已【收编】：本表现在有 load_synth 对应它，
    #    ⛔ 所以它【不在】这一节，而在上面的 SIM_IMPLEMENTED（同一个对象只许出现一次）。
    ("riegel_k",                "Riegel 幂律指数；A2 表未收（属赛前预测式，非训练量）"),
    ("daniels_enabled",         "入口开关"),
    ("supercomp_factor",        "糖原超量恢复倍数（机制参数）"),
    ("dmg_k",                   "损伤增益（ASSUME）"),
    ("dmg_capacity",            "损伤容量阈值（ASSUME）"),
    ("dmg_exponent",            "损伤非线性指数（ASSUME）"),
    ("dmg_recovery",            "日修复比例（ASSUME）"),
    ("acwr_acute",              "ACWR 急性窗长 = 7 d"),
    ("acwr_chronic",            "ACWR 慢性窗长 = 28 d"),
    ("acwr_threshold",          "ACWR 阈值 1.5（Gabbett）"),
    ("drift_hr_base",           "热漂移基准 HR（ASSUME）"),
    ("drift_bpm_per_degc",      "每 +1℃ 核心温的 bpm（CANON）"),
    ("drift_core_rise_per_h",   "核心温上升率（CANON）"),
    ("synthetic_history",       "⭐ 负荷序列【是合成的】，不是实测训练数据"),
]

# ⚠ 已知【尺度】分歧（A2 声明 vs A3 实现）—— 本模块的量纲检查对这些【失明】（同量纲），
#   故在此显式登记 + 单独断言（R7），⛔ 不靠量纲检查兜底。
#
# ⭐ 统一到【一个自洽相量纲】（lead 2026-10-15 裁决）：
#     时间基 = s（⛔ 不用 min/h）· 质量基 = kg（⛔ 不用 g/mg）
#   ⚠ 但 A3 的实现用了 min / g ⇒ 分歧留在 A3 那侧，A2 这侧一律按基单位声明，
#     并对每一行给出【由 A3 口径 -> A2 口径】的因子（纯尺度行才有因子）。
#
# 行 = (符号, A2 声明单位, A3 实现单位, 因子 f（A2值 = A3值 × f）, 是否纯尺度, 说明)
SCALE_DIVERGENCES: List[Tuple[str, str, str, Optional[float], bool, str]] = [
    ("tau_W", "s", "min", 60.0, True,
     "纯尺度（时间基统一到 s）：1 min = 60 s；A3 值 tau_wprime_min = 6.0 ⇒ 360 s"),
    ("CHO_ox_rate", "g·h⁻¹", "g·min⁻¹", 60.0, True,
     "纯尺度（时间基统一到 s：1 h = 60 min = 3600 s）：A3 的默认 3.0 g/min ≡ 180 g/h"),
    ("Gly_m", "mmol·kg⁻¹", "g", None, False,
     "⛔ **非纯尺度**：g → mmol 要葡萄糖摩尔质量 180.156 g·mol⁻¹，g ÷ (mmol·kg⁻¹) 还要【肌肉质量】"
     " ⇒ 这是【口径】分歧（物质计量 vs 质量计量），不是尺度分歧 ⇒ f 必须为 None（不可用标量因子接）"),
]

# ⚠⚠ 纯换算的「去 → 回」对【任意】 f 都成立 ⇒ 往返本身是**恒真**的（一个错因子都抓不到）。
#   ⭐ 能变红的只有【锚点】那一步：喂一个【独立陈述过】的已知值对，看它换回来 = 原值。
#   锚点 = [(A3 口径的值, A2 口径的值)]，⛔ 不由上面的 f 推出来（推出来就又变成恒真）。
SCALE_ANCHORS: Dict[str, List[Tuple[float, float]]] = {
    "tau_W":       [(6.0, 360.0), (1.0, 60.0)],    # A3 注释的 6.0 min ≡ 360 s（1 min = 60 s）
    "CHO_ox_rate": [(3.0, 180.0), (1.0, 60.0)],    # A3 注释的 3.0 g/min ≡ 180 g/h（1 h = 60 min）
}


# =====================================================================
# 5. 检查
# =====================================================================
def symbol_units(quantities: List[Quantity]) -> Dict[str, str]:
    d = {q.sym: q.unit for q in quantities}
    for k, (u, _) in EQ_PARAMS.items():
        d[k] = u
    return d


def substitute(expr: str, syms: Dict[str, str]) -> str:
    names = sorted(set(syms) | set(ALIAS), key=len, reverse=True)
    out = expr
    for nm in names:
        if nm in ALIAS:
            out = re.sub(r'(?<![A-Za-z0-9_])' + re.escape(nm) + r'(?![A-Za-z0-9_])',
                         "(" + syms[ALIAS[nm]] + ")", out)
    for nm in names:
        if nm in syms and nm not in ALIAS:
            out = re.sub(r'(?<![A-Za-z0-9_])' + re.escape(nm) + r'(?![A-Za-z0-9_])',
                         "(" + syms[nm] + ")", out)
    return out


# ⭐ R7 的唯一产出点：尺度分歧行的【换算断言】（lead 2026-10-15 裁决：统一相量纲 + 换算断言）
#   三条断言缺一不可 —— 只留①会变成恒真：
#     ① 往返     喂已知值 a3 ⇒ a2 = a3·f ⇒ 回 a3 = a2/f，必须 = 原值
#     ② 锚点     拿【独立陈述过】的已知值对 (a3, a2) 断言 a3·f == a2
#     ③ 分类     纯尺度 vs 口径分歧：非纯尺度行必须 f=None；且两侧量纲须与它的分类自洽
#   ⚠ 声明：① 对【任意】 f 都成立（a2 = a3·f，再除以 f 就回到 a3）⇒ **它抓不到「因子写错」**。
#     能变红的是 ②（和 ③）。--selftest 的 ⑪a 正是把这一区分打出来：因子写错时 ① 绿、② 红。
def check_conversions(divergences=None, anchors=None) -> List[Tuple[str, str]]:
    table = SCALE_DIVERGENCES if divergences is None else divergences
    anch = SCALE_ANCHORS if anchors is None else anchors
    errs: List[Tuple[str, str]] = []
    for row in table:
        sym, u2, u3, f, pure, _note = row
        try:
            d2, d3 = eval_dim(u2), eval_dim(u3)
        except (UnitError, DimMismatch) as e:
            errs.append(("R7", f"{sym}: 单位不可解析（{u2!r} / {u3!r}）— {e}"))
            continue
        if not pure:
            if f is not None:
                errs.append(("R7", f"{sym}: 标为【非纯尺度】却给了因子 {f} "
                                   f"—— 口径分歧不许用标量因子接（那是把错的说成对的）"))
            if d2 == d3:
                errs.append(("R7", f"{sym}: 标为【非纯尺度】但两侧同量纲（{dim_str(d2)}）"
                                   f"⇒ 那它就是纯尺度（只差一个因子），分类错"))
            continue
        if f is None:
            errs.append(("R7", f"{sym}: 标为【纯尺度】却没有因子 ⇒ 断言无从施加"))
            continue
        if d2 != d3:
            errs.append(("R7", f"{sym}: 标为【纯尺度】但两侧量纲不同（{dim_str(d2)} ≠ {dim_str(d3)}）"
                               f"⇒ 不是尺度分歧，是量纲分歧"))
            continue
        if f == 0:
            errs.append(("R7", f"{sym}: 因子为 0 ⇒ 换算不可逆"))
            continue
        # ① 往返（恒真的那半；含 0 与负数，防写反）
        for probe in (0.0, 1.0, 3.0, 6.0, 123.5, -2.5):
            back = (probe * f) / f
            if abs(back - probe) > 1e-9 * max(1.0, abs(probe)):
                errs.append(("R7", f"{sym}: 往返不回原值 {probe} -> {probe * f} -> {back}"
                                   f"（换算不可逆/写反）"))
        # ② 锚点（能变红的那半）
        if sym not in anch:
            errs.append(("R7", f"{sym}: 纯尺度行【没有锚点】⇒ 只剩恒真的往返断言 ⇒ 该行的换算无证"
                               f"（请补 SCALE_ANCHORS[{sym!r}]）"))
            continue
        for a3v, a2v in anch[sym]:
            got = a3v * f
            if abs(got - a2v) > 1e-9 * max(1.0, abs(a2v)):
                errs.append(("R7", f"{sym}: 锚点不符 {a3v} {u3} × {f} = {got} {u2} ≠ {a2v} {u2}"
                                   f" —— 因子与【独立陈述的已知值】对不上"))
    return errs


def run_all_checks(quantities: List[Quantity], equations: List[Equation]) -> List[Tuple[str, str]]:
    errs: List[Tuple[str, str]] = []
    syms = symbol_units(quantities)
    # R0：方程符号不得与单位名撞名（否则 substitute 会静默改错）
    for nm in list(syms) + list(EQ_PARAMS):
        if nm in UNIT_BASE:
            errs.append(("R0", f"符号 {nm!r} 与单位名撞名 ⇒ substitute 会静默出错"))

    # R1：每个量都有非空且可解析的单位
    for q in quantities:
        if not q.unit.strip():
            errs.append(("R1", f"{q.sym}: 单位为空"))
        else:
            try:
                eval_dim(q.unit)
            except (UnitError, DimMismatch) as e:
                errs.append(("R1", f"{q.sym}: 单位不可解析 ({q.unit!r}) — {e}"))

    # R2：类别合法
    for q in quantities:
        if q.cls not in CLASSES:
            errs.append(("R2", f"{q.sym}: 非法类别 {q.cls!r}"))

    # R3/R4：观测量必须声明代理关系；代理量必须有非空误差模式
    for q in quantities:
        if q.cls != OBSERVABLE:
            continue
        if not q.proxy.strip():
            errs.append(("R3", f"{q.sym}: 观测量未声明【是不是代理量】"))
            continue
        if q.proxy == "DIRECT":
            if q.err_mode.strip():
                errs.append(("R3", f"{q.sym}: 标为 DIRECT 却填了 err_mode（自相矛盾）"))
            continue
        if q.proxy not in syms and q.proxy not in LOAD_NODES:
            errs.append(("R3", f"{q.sym}: 代理目标 {q.proxy!r} 不在本体中"))
        if not q.err_mode.strip():
            errs.append(("R4", f"{q.sym}: 代理量（→{q.proxy}）未给出误差模式"))
        if len(q.err_mode.strip()) < 10:
            errs.append(("R4", f"{q.sym}: 误差模式过短（{len(q.err_mode.strip())} 字符）—— 疑似占位符"))

    # R5：方程量纲一致
    for eq in equations:
        if eq.expr.count("=") != 1:
            errs.append(("R5", f"{eq.name}: 方程必须恰含一个 '='"))
            continue
        lhs, rhs = eq.expr.split("=")
        try:
            dl = eval_dim(substitute(lhs, syms))
            dr = eval_dim(substitute(rhs, syms))
            if dl != dr:
                errs.append(("R5", f"{eq.name}: 量纲不一致 LHS={dim_str(dl)} ≠ RHS={dim_str(dr)}"))
        except DimMismatch as e:
            errs.append(("R5", f"{eq.name}: {e}"))
        except UnitError as e:
            errs.append(("R5", f"{eq.name}: {e}"))

    # R7：尺度分歧行的换算断言（量纲检查对尺度失明 ⇒ 必须单独钉）
    errs.extend(check_conversions())
    return errs


# =====================================================================
# 6. 打印
# =====================================================================
def print_table(quantities: List[Quantity], cls: str) -> int:
    rows = [q for q in quantities if q.cls == cls]
    print(f"\n===== {CLASS_CN[cls]}（{len(rows)} 行）=====")
    for q in rows:
        print(f"[{q.group}] {q.sym} — {q.name}")
        print(f"    单位: {q.unit}")
        print(f"    测量协议: {q.protocol}")
        if cls == OBSERVABLE:
            tag = "直接观测(非代理)" if q.proxy == "DIRECT" else f"代理量 → {q.proxy}"
            print(f"    代理判定: {tag}")
            if q.err_mode:
                print(f"    代理误差模式: {q.err_mode}")
        if q.source:
            print(f"    出处: {q.source}")
        if q.levels:
            print(f"    取值({len(q.levels)}):")
            for code, cn, zone, src in q.levels:
                print(f"      - {code:8s} {cn}  [{zone}]  ← {src}")
    return len(rows)


def cmd_table() -> int:
    n_s = print_table(ALL_Q, STATE)
    n_c = print_table(ALL_Q, CONTROL)
    n_o = print_table(ALL_Q, OBSERVABLE)
    print(f"\n【分母】状态量 {n_s} + 控制量 {n_c} + 观测量 {n_o} = 共 {len(ALL_Q)} 个量")
    print(f"【分母】声明方程 {len(EQUATIONS)} 条；模型参数 {len(EQ_PARAMS)} 个（不在三张表里）")
    ext = [l for q in ALL_Q for l in q.levels]
    print(f"【分母】类别型控制量的取值 {len(ext)} 个（其中标记 ★ 的为用户清单中无对应项、由 A2 补全）")
    for q in ALL_Q:
        if q.levels:
            k = sum(1 for l in q.levels if any("★" in str(x) for x in l))
            print(f"【分母】  {q.sym}: 取值 {len(q.levels)} 个，其中 ★ 补全 {k} 个")
    n_rowstar = sum(1 for q in ALL_Q if not q.levels
                    and any("★" in str(x) for x in (q.source, q.protocol, q.err_mode)))
    print(f"【分母】  行级 ★（非类别取值）: {n_rowstar} 个")
    return 0


def cmd_check() -> int:
    qs = ALL_Q
    syms = symbol_units(qs)
    n_obs_proxy = sum(1 for q in qs if q.cls == OBSERVABLE and q.proxy != "DIRECT")
    n_obs_direct = sum(1 for q in qs if q.cls == OBSERVABLE and q.proxy == "DIRECT")
    n_state = sum(1 for q in qs if q.cls == STATE)
    n_ctrl = sum(1 for q in qs if q.cls == CONTROL)
    n_obs = sum(1 for q in qs if q.cls == OBSERVABLE)

    print("========== A2 本体一致性 + 量纲检查 ==========")
    print(f"【分母】状态量 {n_state} · 控制量 {n_ctrl} · 观测量 {n_obs}"
          f"（其中代理量 {n_obs_proxy} · 直接观测 {n_obs_direct}）· 合计 {len(qs)}")
    print(f"【分母】检查方程 {len(EQUATIONS)} 条；符号表 {len(syms)} 项")
    print(f"【分母】R0 撞名 {len(syms)} 项 · R1 单位 {len(qs)} 项 · R2 类别 {len(qs)} 项"
          f" · R3/R4 观测量 {n_obs} 项 · R5 方程 {len(EQUATIONS)} 条"
          f" · R7 换算行 {len(SCALE_DIVERGENCES)} 行（纯尺度 "
          f"{sum(1 for r in SCALE_DIVERGENCES if r[4])} · 锚点 "
          f"{sum(len(v) for v in SCALE_ANCHORS.values())} 对）")

    errs = run_all_checks(qs, EQUATIONS)
    if errs:
        print(f"\n结果: FAIL —— {len(errs)} 条不通过")
        for rid, msg in errs:
            print(f"  [{rid}] {msg}")
        return 1
    print("\n结果: PASS —— 0 条不通过")
    print(f"  R1 单位非空且可解析: {len(qs)}/{len(qs)}")
    print(f"  R2 类别合法: {len(qs)}/{len(qs)}")
    print(f"  R3 观测量均声明代理关系: {n_obs}/{n_obs}（代理 {n_obs_proxy} 个均给出误差模式）")
    print(f"  R5 方程量纲一致: {len(EQUATIONS)}/{len(EQUATIONS)}")
    n_pure = sum(1 for r in SCALE_DIVERGENCES if r[4])
    print(f"  R7 换算断言: {len(SCALE_DIVERGENCES)} 行（纯尺度 {n_pure} 行）⇒ 0 条不通过")
    print("\n⚠ 声明过的边界（定义域，不是 bug）:")
    print("  ① 本检查对【量纲】敏感，对【尺度】失明：mL·kg⁻¹·min⁻¹ 与 L·kg⁻¹·min⁻¹ 被判为相等。")
    print("  ② AU 与无量纲在本检查里【同量纲】（UNIT_BASE 把 AU 记为空量纲）⇒ "
          "CTL(AU) 与 load_synth(1) 相减【通过】——「AU 是命名，不是量纲」。")
    print("  ③ 尺度分歧不由量纲检查兜底，由 R7 的【锚点】兜底；而 R7 的【往返】那半对任意因子恒真、")
    print("     抓不到「因子写错」—— 见 --selftest ⑪a 打出的那一区分。")
    print("  ---- 已知失明样本（--selftest 的 ⑨ scale_blind 分支会复跑它并断言【不变红】）----")
    return 0


def cmd_selftest() -> int:
    qs = ALL_Q
    syms = symbol_units(qs)
    ok = True

    print("========== A2 --selftest：喂坏样本，证明检查会红 ==========")
    print(f"【分母】基样本 {len(qs)} 个量 / {len(EQUATIONS)} 条方程"
          f" / {len(SCALE_DIVERGENCES)} 行换算\n")
    # ⚠ 样本计数由 report() 自己累加（⛔ 不写死在汇总句里 —— 那正是「计数住在散文里」的病）
    n_all = n_red = n_green = 0

    def report(tag: str, expect_red: bool, errs, extra: str = "") -> None:
        nonlocal ok, n_all, n_red, n_green
        n_all += 1
        if expect_red:
            n_red += 1
        else:
            n_green += 1
        red = len(errs) > 0
        good = (red == expect_red)
        ok = ok and good
        print(f"[{'PASS' if good else 'FAIL'}] {tag}")
        print(f"        期望{'变红' if expect_red else '不变红'} / 实测{'变红' if red else '绿'} "
              f"—— 命中 {len(errs)} 条")
        if red:
            for rid, msg in errs[:6]:
                print(f"        - [{rid}] {msg}")
            if len(errs) > 6:
                print(f"        …（其余 {len(errs)-6} 条略）")
        if extra:
            print(f"        ⓘ {extra}")
        print()

    # 0) 基线必须绿（双向之一：证明它【不是恒红】）
    report("基线（未改动）", expect_red=False, errs=run_all_checks(qs, EQUATIONS),
           extra="若此处变红，说明本体本身有错，后续样本全部无效")

    # 1) 单位被改错（CP: W -> mL·kg⁻¹·min⁻¹）⇒ E8 必须红
    bad = [replace(q, unit="mL·kg⁻¹·min⁻¹") if q.sym == "CP" else q for q in qs]
    report("坏样本① CP 单位 W → mL·kg⁻¹·min⁻¹", True, run_all_checks(bad, EQUATIONS),
           extra="预期由 R5/E8、E9 变红")

    # 2) 单位被改错（RE: mL·kg⁻¹·m⁻¹ -> s）⇒ E13/E14 必须红
    bad = [replace(q, unit="s") if q.sym == "RE" else q for q in qs]
    report("坏样本② RE 单位 → s", True, run_all_checks(bad, EQUATIONS),
           extra="预期由 R5/E13、E14 变红")

    # 3) 观测量未声明代理关系
    bad = [replace(q, proxy="") if q.sym == "HR" else q for q in qs]
    report("坏样本③ HR 未声明【是不是代理量】", True, run_all_checks(bad, EQUATIONS),
           extra="预期由 R3 变红")

    # 4) 声明为代理量但不给误差模式
    bad = [replace(q, err_mode="") if q.sym == "La" else q for q in qs]
    report("坏样本④ La 是代理量但误差模式为空", True, run_all_checks(bad, EQUATIONS),
           extra="预期由 R4 变红")

    # 5) 单位为空
    bad = [replace(q, unit="") if q.sym == "VO2max_rel" else q for q in qs]
    report("坏样本⑤ VO2max_rel 单位为空", True, run_all_checks(bad, EQUATIONS),
           extra="预期由 R1 变红")

    # 6) 非法类别
    bad = [replace(q, cls="misc") if q.sym == "CTL" else q for q in qs]
    report("坏样本⑥ CTL 类别 → 'misc'", True, run_all_checks(bad, EQUATIONS),
           extra="预期由 R2 变红")

    # 7) 方程被改坏（改的是【方程】不是【单位】）⇒ 证明判据的方程通路是活的
    bad_eq = []
    for e in EQUATIONS:
        if e.name.startswith("E8"):
            bad_eq.append(replace(e, expr="P_ext = CP + W_prime · (1 · s)"))
        else:
            bad_eq.append(e)
    report("坏样本⑦ E8 的 W'/t 改成 W'·t", True, run_all_checks(qs, bad_eq),
           extra="预期由 R5/E8 变红")

    # 8) 常数 0.01 被当成纯数（丢掉 1/W）⇒ E10 必须红
    bad_eq = []
    for e in EQUATIONS:
        if e.name.startswith("E10"):
            bad_eq.append(replace(e, expr="tau_W = (546 · s) · exp(-(0.01 · D_CP)) + (316 · s)"))
        else:
            bad_eq.append(e)
    report("坏样本⑧ τ_W' 式里 0.01 被当纯数（丢掉 W⁻¹）", True, run_all_checks(qs, bad_eq),
           extra="预期由 R5/E10 的 exp-指数断言变红")

    # 9) ⚠ 反向样本：尺度错【不应该】被抓 —— 这是声明过的失明，不是通过
    bad = [replace(q, unit="L·kg⁻¹·min⁻¹") if q.sym == "VO2max_rel" else q for q in qs]
    report("失明样本⑨ VO2max_rel mL → L（差 1000 倍尺度）", expect_red=False,
           errs=run_all_checks(bad, EQUATIONS),
           extra="⚠ 本检查【量纲】敏感、【尺度】失明 ⇒ 它不变红是【预期】的，"
                 "不得读成「本体没问题」")

    # 10) ⭐ 对账判据 R6 的自证（正反两向）—— 拿已知坏 token 喂 coverage_results
    _syms = set(symbol_units(ALL_Q))
    _fake_src = "cp_watts = 250.0  ctl = 0.0  atl = 0.0"
    _good = {"CP": [("cp_watts", "FULL")]}
    _bad = {"CP": [("cp_wattz", "FULL")]}                 # 已知坏：token 拼错一个字母
    _miss = {"NOT_A_SYMBOL": [("cp_watts", "FULL")]}      # 已知坏：符号不在 A2 表里
    _r1 = [("R6", s) for s in coverage_results(_good, _fake_src, _syms)[1]]
    _r2 = [("R6", s) for s in coverage_results(_bad, _fake_src, _syms)[1]]
    _r3 = [("R6", s) for s in coverage_results(_miss, _fake_src, _syms)[1]]
    report("对账样本⑩a R6 正向：token 存在 ⇒ 不报错", expect_red=False, errs=_r1,
           extra="预期绿（否则判据恒红）")
    report("对账样本⑩b R6 反向：token 拼错 'cp_watts'→'cp_wattz' ⇒ 必红", True, _r2,
           extra="预期由 R6 变红")
    report("对账样本⑩c R6 反向：对账表里放了不在 A2 表的符号 ⇒ 必红", True, _r3,
           extra="预期由 R6 的『表已漂移』分支变红")

    # 11) ⭐ R7 换算断言的三条自证（lead 2026-10-15：喂一个已知值，看它换回来 = 原值）
    _bad_tab = [("tau_W", "s", "min", 1000.0, True, "坏样本：因子写错 60 -> 1000")
                if r[0] == "tau_W" else r for r in SCALE_DIVERGENCES]
    _e = check_conversions(_bad_tab)
    _n_rt = sum(1 for _, m in _e if "往返" in m)
    _n_an = sum(1 for _, m in _e if "锚点不符" in m)
    report("换算样本⑪a τ_W 因子 60 → 1000（写错）⇒ 必红", True, _e,
           extra=f"⭐ 变红的是【锚点】那半（{_n_an} 条）；【往返】那半 {_n_rt} 条 —— "
                 f"它恒真、抓不到写错的因子（这一区分就是本样本存在的理由）")
    _bad_tab = [("Gly_m", "mmol·kg⁻¹", "g", 1.0, False, "坏样本：给口径分歧硬塞因子")
                if r[0] == "Gly_m" else r for r in SCALE_DIVERGENCES]
    report("换算样本⑪b Gly_m 标为非纯尺度却给了因子 ⇒ 必红", True, check_conversions(_bad_tab),
           extra="预期由 R7 的『非纯尺度不许有因子』分支变红")
    _few_anchor = {k: v for k, v in SCALE_ANCHORS.items() if k != "tau_W"}
    report("换算样本⑪c 纯尺度行删掉锚点 ⇒ 必红（只剩恒真的往返 = 无证）", True,
           check_conversions(SCALE_DIVERGENCES, _few_anchor),
           extra="预期由 R7 的『没有锚点 ⇒ 换算无证』分支变红")

    # 12) ⭐ 接线≠生效：E3/E4 真的吃 load_synth 吗？（把它单位改坏 ⇒ 必须红）
    #     本题的存在理由：E3/E4 的驱动量从 TSS 换成 load_synth 后，若 substitute 没接上，
    #     R5 只会报「意外 token」—— 也能红，但那证明不了【消费关系】。喂一个【能解析】的坏单位，
    #     若 E3/E4 红 ⇒ 它确实把 load_synth 的单位读进去了（真接线，不是摆设）。
    bad = [replace(q, unit="W") if q.sym == "load_synth" else q for q in qs]
    _e12 = run_all_checks(bad, EQUATIONS)
    report("接线样本⑫ load_synth 单位 1 → W ⇒ E3/E4 必红（证明它真的被消费）", True, _e12,
           extra="⭐ 这是「接线 ≠ 生效」那一条：不喂它，就分不清「E3 吃 load_synth」与「load_synth 只是躺在表里」")

    # 13) ⭐ 判据⑤ 的自证：把「md 块 == 实跑输出」这条断言喂靶
    #     ⚠⚠ 这里【必须注入夹具】（live=）—— 本进程就是 md 判据③ 的被核对象，
    #        若它去起子进程跑 --selftest 就会无限递归（--selftest → --verify-doc → --selftest → …）。
    #     ⚠ 夹具 = md 自己的块 ⇒ ⑬a 是【自反的】（⛔ 它不证明 md == 真实跑，那由 --verify-doc 负责）；
    #        真正承重的是 ⑬b —— 把 ④ 块退回 2026-10-15 之前的【节选】形态（= 被 lead 机核抓到的那个真状态）。
    try:
        _doc = open(DOC_PATH, encoding="utf-8").read()
    except OSError as e:
        _doc = ""
        report("文档样本⑬ 判据⑤ 自证", True, [("R8", f"读不到 {DOC_PATH}：{e}")],
               extra="⛔ 读不到判据文档 ⇒ 这一组【判不了】，⛔ 不得读成通过")
    if _doc:
        _fx = _doc_self_live(_doc)
        report("文档样本⑬a 判据⑤【结构往返烟测】：真 doc 的每一个块都能原样穿过夹具表示 ⇒ 不报错",
               expect_red=False, errs=verify_doc(_doc, _fx).errs,
               extra="⚠ 本条【基本自反】—— 夹具就是 doc 自己的块，所以它绿是构造性的。"
                     "⭐ 但它【不是恒真】：它能抓「块 ↔ 夹具」往返坏掉（实测抓到过："
                     "`_doc_self_live` 曾把 RC 写死 0，于是记着 RC=1 的块一喂就红）。"
                     "⛔ 它【不证】md == 真实跑 —— 那是 `--verify-doc` 的实跑负责的；"
                     "承重的负向样本是 ⑬b/c/d/e")
        _abbrev = re.sub(r"(  \[OK \] riegel_k[^\n]*\n)(?:  \[OK \][^\n]*\n)+",
                         lambda m: m.group(1) + "  ...（另 13 个参数/机制量，见 §7.5）\n",
                         _doc, count=1)
        report("文档样本⑬b 判据⑤ 负向：④ 块退回【节选】形态 ⇒ 必红", True,
               errs=verify_doc(_abbrev, _fx).errs,
               extra="⭐ 这正是 2026-10-15 被 lead 机核抓到的真状态（工件诚实、转述夸大）")
        _broken = _doc.replace("docs/marathon/a2_ontology.py --check",
                               "docs/marathon/OTHER_TOOL.py --check")
        report("文档样本⑬c 判据⑤ 入口不成立：命令认不出模式 ⇒ 必红", True,
               errs=verify_doc(_broken, _fx).errs,
               extra="⛔ 「判不了」必须变红 —— 静默跳过就会把「没核」包装成「通过」")

        # ⭐⑬d【隔离】喂靶：只动 ⑤ 自己那一块，别的块全用真 doc 的夹具 ⇒ 能红的【只有自指那一条】。
        #   ⚠ 理由：⑬b 红了可能是 ④ 那条红的 ⇒ 被别条蕴含的断言恒真、喂了也证不了它。
        _L = _doc.replace("\r\n", "\n").split("\n")
        _, _, _blks, _ = _walk_sec8(_L)
        _pair = None
        for _i in range(1, len(_blks), 2):
            _c = "\n".join(_L[_blks[_i-1][0]+1:_blks[_i-1][1]]).strip()
            _m = _CMD_MODE_RE.search(_c.split(";")[0].strip())
            if _m and _m.group(1) == "--verify-doc":
                _pair = (_blks[_i-1][0], _blks[_i][1]); break
        if _pair is None:
            report("文档样本⑬d 判据⑤ 自指行【隔离】喂靶", True,
                   [("R8", "⛔ 真 doc 里找不到 --verify-doc 那一对围栏 ⇒ 样本没法构造")])
        else:
            _selfbad = "\n".join(_L[:_pair[1]] + ["  （多出来的一行 —— 只动⑤自己）"] + _L[_pair[1]:])
            _e14 = verify_doc(_selfbad, _fx).errs
            _iso = [e for e in _e14 if "--verify-doc 的输出块" in e[1]]
            # ⚠ 两条分开报：`report` 只能表达「红/绿」，一条【合起来】的断言会退化成恒真。
            #   ⑬d① 钉【它红了】（否则「它没红」会被读成「隔离成功」）；⑬d② 钉【只红它那一条】。
            report("文档样本⑬d① 判据⑤ 自指行：只把 ⑤ 块改坏一行 ⇒ 自指那条必红", True,
                   errs=_iso,
                   extra="⭐ 隔离的意义：⑬b 红了可能是 ④ 那条红的 —— "
                         "⛔ 被别条蕴含的断言，喂了也证不了它")
            _strict = (len(_e14) == 1 and len(_iso) == 1)
            report("文档样本⑬d② 判据⑤ 自指行【隔离】：改坏 ⑤ 后【恰好】只有它那一条红", expect_red=False,
                   errs=([] if _strict else
                         [("R8", f"⛔ 不是【恰好 1 条、且就是自指那条】：实测 {len(_e14)} 条红、"
                                 f"其中自指 {len(_iso)} 条 ⇒ 别的条被带红了，这条断言不是被【单独】喂到的")]),
                   extra="⭐ 双向夹逼：⑬d① 管「它没红」（空集也红），⑬d② 管「红在别条上」")

        # ⭐⑬e 入口不成立：把 ⑤ 的【命令块 + 输出块】整对删掉 ⇒ 自指块 0 个
        #   ⚠ 这正是「加 ⑤ 之前」的真状态；也钉住「少了会递归/漏核」那个方向。
        if _pair is not None:
            _noself = "\n".join(_L[:_pair[0]] + _L[_pair[1]+1:])
            report("文档样本⑬e 判据⑤ 入口不成立：⑤ 那一对围栏被删 ⇒ 自指块 0 个 ⇒ 必红", True,
                   errs=verify_doc(_noself, _fx).errs,
                   extra="⛔ 「少了」与「多了」是两个方向，都得红：少了会【递归/漏核】、多了会【漏核】")

    print("========== --selftest 汇总 ==========")
    print(f"总样本 {n_all} 条（期望变红 {n_red} + 期望绿 {n_green}：基线 / 声明失明 / 对账正向 / "
          f"文档自核〔往返烟测·自反正向〕＋〔⑤ 块负向 ⑬b/⑬c/⑬e·隔离 ⑬d①②〕）；"
          f"{'全部符合预期 ✅' if ok else '有样本不符合预期 ❌'}")
    return 0 if ok else 1


def coverage_results(mapping: Dict[str, List[Tuple[str, str]]], src: str, syms):
    """⭐ 判据 R6 的唯一产出点：{每行的 (sym, tok, degree, ok, note)} + 错误列表。
    ⛔ 显示与判决【同源】—— 不在这里算一遍、再在别处算一遍（那样两处会漂）。"""
    rows: List[Tuple[str, str, str, bool, str]] = []
    errs: List[str] = []
    for sym in sorted(mapping):
        if sym not in syms:
            note = "不在 A2 符号表里（表已漂移）"
            rows.append((sym, "-", "-", False, note))
            errs.append(f"对账表里的 '{sym}' {note}")
            continue
        for tok, degree in mapping[sym]:
            ok = tok in src
            rows.append((sym, tok, degree, ok, "" if ok else "⛔ A3 源文件里找不到这个 token"))
            if not ok:
                errs.append(f"{sym} 的落地声明 '{tok}' 在 A3 源文件里不存在")
    return rows, errs


# ⭐ 判据 R6-反向 closure（2026-10-16 加；属【新增判据】，依据 = 用户 2026-10-16 指示
#   「给 --coverage 补反向 closure 断言（含显式豁免集 + 喂假字段证明会红）」）。
#   A3 `Params` 的**每个字段**必须被【分类】：∈ 正向 token（SIM_IMPLEMENTED）
#   ∪ 反向表（A3_WITHOUT_A2）∪ 本豁免集。⛔ 不许有「没人认领」的字段静默存在。
# ⚠ 存在理由（实测，⛔ 不是设想）：`A3_WITHOUT_A2` 是**手写**的 ⇒ 上游往 `Params`
#   加一个字段时，此前**没有任何检查会红**。本断言落地时**当场**抓出 2 个未分类字段
#   （`daniels_dists_km` · `fault_pctmax_scale`）—— 它**自证了不是恒真**。
# ⚠⚠ 2026-10-16 归属订正：`daniels_dists_km` **不进反向表，进本豁免集** —— 依据 =
#   `A2-DOMAINS-AUDIT-20261016.md:139` 的规格逐字「`EXEMPT` … 今日口径下应为
#   `daniels_dists_km`（F2 fit set）· `fault_pctmax_scale`（喂靶旋钮），即 22 − 20 = **2** 条」。
#   ⛔ 我最初把它归进了反向表（⇒ 反向表 14→15、豁免集 1），那把**一个配置**说成了
#   「A2 该收而没收的**量**」（本文件 :1409 逐字：反向表的语义 = 「A3 有、A2 未收的**量**」）
#   —— 且会连带让 md `:476`/`:720`/`:826` 三处「14」看起来过期（其实是我的分类错，
#   ⛔ 不是文档过期）。⇒ 判据 = 归桶前先读该桶**自己声明的成员资格**（[[work-style-read-artifact-own-rules]]）。
# ⚠ 准入 ≠ 清理（[[work-style-guard-admission-vs-reclaim]]）：本集**只做准入**，
#   一个字段一旦进来就永久驻留、且它「每一秒都看起来在工作」⇒ 每个成员必须带
#   **逐条理由**，且必须是「**⛔ 不是量**」的（是「量」的该进反向表）。
#   ⭐ 另断言：豁免的名字必须**真的**出现在 A3 的 `Params` 里 ⇒ 挡住「给一个不存在的
#   字段写豁免」（准则 05 双向夹逼：单向断言对「放松」方向失明）。
A3_PARAMS_EXEMPT: List[Tuple[str, str]] = [
    ("fault_pctmax_scale",
     "⛔ **不是量**：故障注入旋钮。A3 自注逐字「FAULT-INJECTION knob … Always 1.0 in "
     "normal runs; only --selftest moves it, to prove F1/F2/F3 are falsifiable」"
     " ⇒ 它**没有**「A2 侧对应的量」可言 ⇒ 只能豁免，⛔ 不能进反向表"
     "（反向表的语义 = 「A3 有、A2 未收的**量**」）"),
    ("daniels_dists_km",
     "⛔ **不是量**：Daniels F2 的**拟合配置**（A3 自注逐字「F2 fit set」= 拿哪几个距离去拟合）。"
     "⚠ 它**同族** `daniels_enabled` 也在反向表里，但那不构成理由 —— `daniels_enabled` 是 2026-10-15"
     " 之前就登记的老成员（口径未定义时进的），⛔ 不是「配置该进反向表」的先例。"
     "⭐ 定归此桶的依据 = `A2-DOMAINS-AUDIT-20261016.md:126` 逐字「这 2 条**都不是「量」**"
     "（一个配置、一个故障旋钮）」+ `:139` 的规格把本条列进 `EXEMPT`"),
]


def a3_params_fields(src: str) -> List[str]:
    """A3 源里 `class Params` 的字段名（按声明顺序）。
    ⭐ 纯函数（吃 src **字符串**，⛔ 不自己读文件）⇒ 喂靶可塞一个假字段进去。
    ⚠ 就地 `import ast`（本模块顶部无 ast，而 :854 处已有 `import os as _os` 同款先例）。"""
    import ast as _ast
    tree = _ast.parse(src)
    for n in tree.body:
        if isinstance(n, _ast.ClassDef) and n.name == "Params":
            return [st.target.id for st in n.body
                    if isinstance(st, _ast.AnnAssign) and isinstance(st.target, _ast.Name)]
    return []          # ⛔ 找不到（上游改了类名）⇒ 由调用点判 RED，⛔ 不静默当空集通过


def a3_params_closure(src: str,
                      exempt: Optional[List[Tuple[str, str]]] = None
                      ) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]]]:
    """⭐ 反向 closure：A3 `Params` 每个字段是否被分类。返回 (rows, errs)。
    rows = [(字段, 归类)]，归类 ∈ {正向, 反向, 豁免}，未分类时为 ""。"""
    exempt = A3_PARAMS_EXEMPT if exempt is None else exempt
    fwd = {tok for v in SIM_IMPLEMENTED.values() for tok, _ in v}
    rev = {tok for tok, _ in A3_WITHOUT_A2}
    ex = {tok for tok, _ in exempt}
    fields = a3_params_fields(src)
    if not fields:
        return [], [("R6", "⛔ A3 源里找不到 `class Params` ⇒ closure **判不了**"
                           "（⛔ 不许把「判不了」当「通过」）")]
    rows: List[Tuple[str, str]] = []
    errs: List[Tuple[str, str]] = []
    for f in fields:
        where = "正向" if f in fwd else "反向" if f in rev else "豁免" if f in ex else ""
        rows.append((f, where))
        if not where:
            errs.append(("R6", f"A3 `Params` 字段 '{f}' **未分类** —— ⛔ 不在 正向 token /"
                               f" 反向表 / 豁免集 任一处。三选一：补进 SIM_IMPLEMENTED"
                               f"（它是 A2 该收的量）· 补进 A3_WITHOUT_A2（A3 有、A2 未收）·"
                               f" 进 A3_PARAMS_EXEMPT（⛔ 它不是量）并写理由"))
    for tok, _why in exempt:          # ⭐ 反向：豁免的名字必须真的存在（挡幻影豁免）
        if tok not in fields:
            errs.append(("R6", f"豁免集中的 '{tok}' **不在** A3 `Params` 里 ⇒ 该豁免是幻影"
                               f"（⛔ 名字写错、或字段已删 ⇒ 该条豁免应一并删）"))
    return rows, errs


def cmd_coverage() -> int:
    """对账 A2 声明 vs A3 实现 —— ⭐ 每一行都回 A3 源文件逐 token 核，⛔ 不靠散文。"""
    print("========== A2 声明 vs A3 实现（对账）==========")
    try:
        src = open(SIM_MODEL_PATH, encoding="utf-8").read()
    except OSError as e:
        print(f"[RED] 读不到 A3 源文件 {SIM_MODEL_PATH}: {e}")
        return 1

    syms = set(symbol_units(ALL_Q))   # A2 符号 ∪ EQ_PARAMS（tau_W 属后者 ⇒ ⛔ 别只查 ALL_Q）
    n_full = sum(1 for v in SIM_IMPLEMENTED.values() for _, d in v if d == "FULL")
    n_part = sum(1 for v in SIM_IMPLEMENTED.values() for _, d in v if d == "PARTIAL")
    n_sym_full = sum(1 for v in SIM_IMPLEMENTED.values() if any(d == "FULL" for _, d in v))
    n_sym_part = len(SIM_IMPLEMENTED) - n_sym_full
    print(f"【分母】A2 声明符号 {len(ALL_Q)} 个 · 其中被 A3 落地 {len(SIM_IMPLEMENTED)} 个"
          f"（FULL {n_sym_full} · PARTIAL {n_sym_part}）· ⛔ **只声明未实现 {len(ALL_Q) - len(SIM_IMPLEMENTED)} 个**")
    print(f"【分母】核对 token {n_full + n_part} 个（FULL {n_full} · PARTIAL {n_part}）"
          f"，逐个回 {_os.path.relpath(SIM_MODEL_PATH).replace(chr(92), '/')} 里核")
    print(f"【分母】反向表 {len(A3_WITHOUT_A2)} 条（A3 有、本表没有对应符号的量）"
          f"· 尺度分歧 {len(SCALE_DIVERGENCES)} 行（纯尺度 {sum(1 for r in SCALE_DIVERGENCES if r[4])}）")
    print()

    rows, _r6 = coverage_results(SIM_IMPLEMENTED, src, syms)
    errs: List[Tuple[str, str]] = [("R6", m) for m in _r6]   # ⚠ 带 rid，⛔ 不混贴同一个标签
    for sym, tok, degree, ok, note in rows:
        print(f"  [{'OK ' if ok else 'RED'}] {sym:12s} -> {tok:24s} {degree}"
              + ("" if ok else f"   {note}"))

    # 裁决证据：把 A3 里 τ 的那两行原文打出来（⛔ 不转述）
    print("\n---- 裁决证据（A3 源文件原文，逐字）----")
    for ln, line in enumerate(src.splitlines(), 1):
        if "tau1" in line or "tau2" in line:
            print(f"  sim/model.py:{ln}: {line.strip()}")
    for ln, line in enumerate(src.splitlines(), 1):
        if "atl = prev_atl" in line or "ctl = prev_ctl" in line:
            print(f"  sim/model.py:{ln}: {line.strip()}")

    print("\n---- 反向：A3 有、A2 表里没有对应符号的量 ----")
    for tok, note in A3_WITHOUT_A2:
        present = tok in src
        print(f"  [{'OK ' if present else 'RED'}] {tok:24s} {note}")
        if not present:
            errs.append(("R6", f"反向表中的 '{tok}' 在 A3 源文件里不存在"))

    print("\n---- ⚠ 已知【尺度】分歧（同量纲 ⇒ 上面的量纲检查【失明】）+ 统一约定 ----")
    print("  统一相量纲（A2 侧）：时间基 = s · 质量基 = kg；换算断言 = R7（--check 跑，--selftest 喂靶）")
    for sym, a2u, a3u, f, pure, note in SCALE_DIVERGENCES:
        fac = "⛔ 不可用标量因子接" if (not pure or f is None) else f"A3×{f:g} = A2"
        print(f"  {sym:12s} A2: {a2u:10s} | A3: {a3u:10s} | {fac}")
        print(f"               {note}")
    _conv = check_conversions()
    print(f"  [{'OK ' if not _conv else 'RED'}] R7 换算断言：{len(SCALE_DIVERGENCES)} 行"
          f"（纯尺度 {sum(1 for r in SCALE_DIVERGENCES if r[4])} 行）"
          f" —— {len(_conv)} 条不通过")
    for _, m in _conv[:5]:
        print(f"        - [R7] {m}")
    errs.extend(_conv)   # ⚠ R7 红了 ⇒ 本节也应 rc=1（它是对账的另一半，⛔ 不是装饰）

    # ⭐ 反向 closure：A3 `Params` 的【每个字段】是否被分类（2026-10-16 加，见 a3_params_closure）
    _cl_rows, _cl_errs = a3_params_closure(src)
    print("\n---- ⭐ 反向 closure：A3 `Params` 的每个字段是否都被【分类】----")
    print("  （分类 = 正向 token ∪ 反向表 ∪ 豁免集；⛔ 不许有「没人认领」的字段静默存在）")
    for _f, _w in _cl_rows:
        print(f"  [{'OK ' if _w else 'RED'}] {_f:26s} {_w or '⛔ 未分类'}")
    print(f"  [{'OK ' if not _cl_errs else 'RED'}] closure 汇总：{len(_cl_rows)} 字段 = "
          f"正向 {sum(1 for _, w in _cl_rows if w == '正向')} · "
          f"反向 {sum(1 for _, w in _cl_rows if w == '反向')} · "
          f"豁免 {sum(1 for _, w in _cl_rows if w == '豁免')}"
          f"（豁免集 {len(A3_PARAMS_EXEMPT)} 条，逐条带理由）")
    errs.extend(_cl_errs)

    if errs:
        print(f"\n结果: FAIL —— {len(errs)} 条不通过")
        for rid, msg in errs:
            print(f"  [{rid}] {msg}")
        return 1
    print("\n结果: PASS —— 0 条不通过（A2 的落地声明与 A3 源文件一致）")
    return 0


# =====================================================================
# 5. 判据⑤ —— 文档自核：md §8 的每个【输出】围栏块 == 那条命令的实跑输出
# =====================================================================
# ⚠ 存在理由（2026-10-15，lead 机核抓到）：这条「md 块 == 实跑」的断言原先【不在任何自动通路上】——
#   A3 一编辑 sim/model.py，④ 块里的活行号就漂，而没有任何东西变红，只有块首那句快照声明
#   悄悄变假。⇒ ⭐ 一条不在自动通路上的断言 = 不存在。
# ⚠ 本模式【不写任何文件】⇒ 也就不可能落进它自己扫描的命名空间。
DOC_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                         "A2-ontology-units.md")
_REPO_ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(
    _os.path.abspath(__file__))))

_SEC8_RE = re.compile(r"^##\s*8[\.、 ]")
_SEC9_RE = re.compile(r"^##\s*9[\.、 ]")
_CMD_MODE_RE = re.compile(r"a2_ontology\.py\s+(--[a-z][a-z-]*)")
_ANNOT_LAST_RE = re.compile(r"expect-last=(\d+)")
# ⚠ 自指块那一行在渲染里的固定形态（⛔ 不含行数 —— 含了就是个不动点）
_SELF_SHAPE = "md == 本模式将打印的正文（渲染复算；⛔ 不执行它 ⇒ 不递归）"
# ⛔⛔ 这两个 mode 的行【一律不印行数】—— 实测的**互相喂**回路（不是洁癖）：
#   `--selftest` 的输出块里含 ⑬a（它跑一次本模式看真 doc 绿不绿），而 ⑬a 的红/绿
#   取决于本块（⑤）的内容；反过来本块的【行数】又印在 `--selftest` 那一行上
#   ⇒ 「⑤ 说 ③ 有 126 行」⇄「③ 因为有错多一行 ⇒ 126 行」**互为条件**。
#   实测表现：③ 的 md 在 125/126 行之间来回跳，⑤ 在 12/14 行之间来回跳，12 轮不收敛。
#   ⇒ 本块【不得引用任何依赖本块的量】—— 行数就是其中之一。
_NOCOUNT_MODES = ("--selftest", "--verify-doc")


def _walk_sec8(lines: List[str]):
    """切出 §8 并列出围栏块。返回 (i8, i9, blocks, errs)，blocks = [(开索引, 闭索引, info串)]。
    ⚠ 扫描域【只有 §8】—— 正文里若再出现代码围栏，⛔ 不会被误当成判据块。"""
    errs: List[Tuple[str, str]] = []
    i8 = next((i for i, l in enumerate(lines) if _SEC8_RE.match(l)), None)
    if i8 is None:
        return None, None, [], [("R8", "找不到 §8 标题行（`## 8. 可执行判据`）⇒ 判不了，⛔ 不当作通过")]
    i9 = next((i for i, l in enumerate(lines) if i > i8 and _SEC9_RE.match(l)), len(lines))
    blocks: List[Tuple[int, int, str]] = []
    k = i8
    while k < i9:
        if lines[k].startswith("```"):
            j = k + 1
            while j < i9 and not lines[j].startswith("```"):
                j += 1
            if j >= i9:
                errs.append(("R8", f"§8 第 {k+1} 行的围栏没有闭合 ⇒ 判不了，⛔ 不当作通过"))
                break
            blocks.append((k, j, lines[k][3:].strip()))
            k = j + 1
        else:
            k += 1
    if blocks and len(blocks) % 2 != 0:
        errs.append(("R8", f"§8 的围栏块 {len(blocks)} 个（奇数）⇒ 有块没配到命令或输出"))
    return i8, i9, blocks, errs


@dataclass
class DocVerify:
    """判据⑤ 的产出（⭐ 显示与判决【同源】—— 都在 verify_doc 里算一次）。"""
    errs: List[Tuple[str, str]]
    rows: List[Tuple[bool, str, int, int, str, str]]   # (ok, mode, md 行数, 实跑行数, 比法, 详情)
    n_cmd: int
    n_out: int
    n_self: int        # ⛔ 自指块（--verify-doc 自己）—— 恰好 1 个，多了漏核、少了递归
    n_checked: int
    n_suffix: int      # 按围栏注解（expect-last=N）比末 N 行的块数
    sec: Tuple[int, int]                              # §8 的行号范围（1-based）


def verify_doc(doc_text: Optional[str] = None,
               live: Optional[Dict[str, Tuple[List[str], int]]] = None) -> DocVerify:
    """⭐ 判据⑤ 的唯一产出点。

    live=None  ⇒ 真起子进程跑 §8 里那条命令（⚠ 用 `sys.executable` 替换 `python`，⛔ 不经 shell）。
    live={mode: (stdout 行, rc)} ⇒ 用【注入的夹具】。
      ⛔ `--selftest` 必须走注入这条：它自己就是 md 判据③ 的被核对象，若它去跑 --selftest ⇒ 无限递归。
    """
    if doc_text is None:
        try:
            doc_text = open(DOC_PATH, encoding="utf-8").read()
        except OSError as e:
            return DocVerify([("R8", f"读不到判据文档 {DOC_PATH}：{e}")], [], 0, 0, 0, 0, 0, (0, 0))
    lines = doc_text.replace("\r\n", "\n").split("\n")
    i8, i9, blocks, errs = _walk_sec8(lines)
    if i8 is None:
        return DocVerify(errs, [], 0, 0, 0, 0, 0, (0, 0))
    sec = (i8 + 1, i9 if i9 < len(lines) else len(lines))
    n_cmd = sum(1 for _, _, info in blocks if info == "bash")
    n_self = n_checked = n_suffix = 0
    rows: List[Tuple[bool, str, int, int, str, str]] = []
    self_block: Optional[List[str]] = None
    self_rc = False

    for idx, (a, b, info) in enumerate(blocks):
        if idx % 2 == 0:                      # §8 的顺序 = 命令、输出、命令、输出 …
            if info != "bash":
                errs.append(("R8", f"§8 第 {a+1} 块不是 bash 命令块（info={info!r}）"
                                   f" ⇒ ⛔ 它后面的输出块没被核"))
            elif idx + 1 >= len(blocks):
                errs.append(("R8", f"§8 第 {a+1} 行的命令块后面没有输出块"))
            continue
        if info == "bash":
            errs.append(("R8", f"§8 第 {a+1} 行的输出块前不是命令块 ⇒ ⛔ 它没被核"))
            continue

        ca, cb, _ = blocks[idx - 1]
        cmd = "\n".join(lines[ca+1:cb]).strip()
        seg = cmd.split(";")[0].strip()
        m = _CMD_MODE_RE.search(seg)
        if not m:
            errs.append(("R8", f"§8 第 {ca+1} 行的命令认不出模式：{seg!r} ⇒ 判不了，⛔ 不当作通过"))
            continue
        mode = m.group(1)
        if mode == "--verify-doc":
            n_self += 1        # ⛔ 自指 ⇒ 【不执行】它（会递归），改用渲染复算（见 after-loop）
            self_block, self_rc = lines[a+1:b], ('echo "RC=$?"' in cmd)
            continue
        argv = shlex.split(seg)
        if len(argv) < 2 or argv[-1] != mode or not argv[0].startswith("python"):
            errs.append(("R8", f"§8 第 {ca+1} 行的命令形状不认识：{seg!r} ⇒ 判不了，⛔ 不当作通过"))
            continue

        md_block = lines[a+1:b]
        want_rc = 'echo "RC=$?"' in cmd          # 命令里有 ; echo "RC=$?" ⇒ 实跑输出末行是 RC 行
        if live is not None:
            got = live.get(mode)
            if got is None:
                errs.append(("R8", f"注入的夹具里没有 {mode} 的实跑输出 ⇒ 判不了"))
                continue
            out_lines, rc = list(got[0]), got[1]
        else:
            p = subprocess.run([sys.executable, *argv[1:]], capture_output=True,
                               text=True, encoding="utf-8", cwd=_REPO_ROOT)
            out_lines = p.stdout.replace("\r\n", "\n").rstrip("\n").split("\n")
            if out_lines == [""]:
                out_lines = []
            rc = p.returncode
        if want_rc:
            out_lines = out_lines + [f"RC={rc}"]

        ann = _ANNOT_LAST_RE.search(info)
        if ann:
            n = int(ann.group(1))
            tgt, shape = out_lines[-n:], f"末 {n} 行（围栏注解 expect-last={n}）"
            n_suffix += 1
        else:
            tgt, shape = out_lines, "全长逐字"

        n_checked += 1
        ok = (md_block == tgt)
        detail = ""
        if not ok:
            d = next((i for i in range(max(len(md_block), len(tgt)))
                      if (md_block[i] if i < len(md_block) else None)
                      != (tgt[i] if i < len(tgt) else None)), 0)
            _m = md_block[d] if d < len(md_block) else "<无>"
            _l = tgt[d] if d < len(tgt) else "<无>"
            detail = f"首个不同在第 {d+1} 行：md={_m!r} / 实跑={_l!r}"
            errs.append(("R8", f"{mode} 的输出块与实跑不符：md {len(md_block)} 行 vs 实跑 {len(tgt)} 行，"
                               f"首个不同在第 {d+1} 行"))
        rows.append((ok, mode, len(md_block), len(tgt), shape, detail))

    # ⚠ 两条【闭合】断言（⛔ 否则「多了漏核 / 少了递归」都会静默通过）
    n_out = len(blocks) - n_cmd
    if n_self != 1:
        errs.append(("R8", f"自指块（--verify-doc）应为【恰好】1 个，实测 {n_self} 个 —— "
                           f"少了会递归、多了会漏核；两种都不许静默通过"))
    if n_checked + n_self != n_out:
        errs.append(("R8", f"输出块没核完：§8 输出块 {n_out} 个 · 执行核 {n_checked} 个 · "
                           f"渲染核 {n_self} 个 ⇒ 有块既没被执行核、也没被渲染核"))

    # ---- ⭐ 自指块：⛔ 不执行它（会递归），改为把【本模式将要打印的正文】与它比 ----
    #      ⚠ 这不是「不核」：它的逐字性同样在本通路上，只是换成渲染复算。
    #      ⚠⚠ 三条防【自指回环】的硬规矩（实测踩过）：
    #        ① 该行【不带行数】⇒ 渲染不依赖自身长度（否则是个不动点，还可能来回振荡）；
    #        ② 该行【不带 detail】、错误消息【不引本块内容】—— 引了就会把本块的上一次内容
    #           嵌套进下一次渲染（实测：详情里再引详情，一层套一层，永不收敛）；
    #        ③ 错误消息【也不引本块行数】—— ⚠⚠ 这一条是实测逼出来的：本块行数 L5 会经
    #           `--selftest` 的 ⑬b 样本（它把真 md 改坏后跑一次本模式、把错误文本印出来）
    #           回流进 §8 判据③ 的输出块；而本块的【长度】又取决于「判据③ 是否红的」
    #           （红 ⇒ 渲染多两行）⇒ 两条线互相喂 ⇒ **周期 2 的振荡**：
    #           L5=12 → ③ 说「md 12 行」而块里写着 14 → ③ 红 → 渲染 14 行 → 本块改 14
    #           → ③ 说「md 14 行」→ ③ 绿 → 渲染 12 行 → 本块改 12 → 回到第一步。
    #           实测连跑 8 轮都没收敛（每轮都「看起来在修」）。⇒ 本消息【只报「不符」】。
    #        ④ 比对基准 = 「自指块也一致时本模式要打印的正文」，⛔ 不是「本次实际打印的正文」
    #           （后者含失败详情 ⇒ 又回到 ② 的病）。
    if self_block is not None:
        rows_ok = rows + [(True, "--verify-doc", 0, 0, _SELF_SHAPE, "")]
        exp = (_render_verify(DocVerify(errs, rows_ok, n_cmd, n_out, n_self, n_checked,
                                        n_suffix, sec)).split("\n")
               + (["RC=0"] if self_rc else []))
        if self_block == exp:
            rows = rows_ok
        else:
            rows = rows + [(False, "--verify-doc", len(self_block), len(exp), _SELF_SHAPE, "")]
            errs.append(("R8", "--verify-doc 的输出块与本模式将打印的正文不符"
                               "（⛔ 按防自指规矩：不引本块内容、也不引本块行数 —— 引了会成 2-周期振荡；"
                               "要看实际值 ⇒ 直接跑 `--verify-doc`）"))
    return DocVerify(errs, rows, n_cmd, n_out, n_self, n_checked, n_suffix, sec)


def _doc_self_live(doc_text: str) -> Dict[str, Tuple[List[str], int]]:
    """⚠ 只给 `--selftest` 当【夹具】：把 md 自己的输出块当成「实跑输出」。
    ⛔ 它【不证明】md == 实跑（那是自反的）—— 只让比较器在【真 doc 的真实块结构】上被喂靶；
       真 doc == 真实跑由 `--verify-doc` 的实跑负责。
    ⚠⚠ RC **必须从块自己记的那一行取**（⛔ 不许写死 0）—— 实测过的死锁：
        写死 0 时，md 里若记着一次【红的】run（`RC=1`），夹具就与块恒不符 ⇒ ⑬a 恒红
        ⇒ `--selftest` 恒红 ⇒ 它的实跑输出永远是「❌ RC=1」⇒ md 的③块只能记那个
        ⇒ 再喂一次还是恒红 …… **永远出不来**。
        取块自己的 RC 之后，这条退化成【结构往返烟测】：它证「块能原样穿过夹具表示」，
        ⛔ 不证「md == 真实跑」（那仍由 `--verify-doc` 的实跑负责）。
    """
    lines = doc_text.replace("\r\n", "\n").split("\n")
    _, _, blocks, _ = _walk_sec8(lines)
    out: Dict[str, Tuple[List[str], int]] = {}
    for idx, (a, b, info) in enumerate(blocks):
        if info == "bash" or idx == 0:
            continue
        cmd = "\n".join(lines[blocks[idx-1][0]+1:blocks[idx-1][1]])
        m = _CMD_MODE_RE.search(cmd.split(";")[0].strip())
        if not m:
            continue
        blk = lines[a+1:b]
        rc = 0
        if 'echo "RC=$?"' in cmd and blk and blk[-1].startswith("RC="):
            try:
                rc = int(blk[-1][3:].strip())
            except ValueError:
                rc = 0
            blk = blk[:-1]                      # ⛔ RC 行由 verify_doc 自己补，夹具里要剥掉
        out[m.group(1)] = (blk, rc)
    return out


def _render_verify(r: DocVerify) -> str:
    """⭐ 判据⑤ 的**唯一渲染点** —— `cmd_verify_doc` 打印它，自指块【也与它比】。
    ⛔ 两处各算一遍就会漂（「量到的那一份必须就是写下的那一份」）。"""
    out = ["========== A2 --verify-doc：§8 的输出块 == 实跑输出？ =========="]
    if r.sec == (0, 0):
        out += [f"  [RED] {m}" for _, m in r.errs]
        out += ["", "结果: FAIL —— 判不了（⛔ 不得读成通过）"]
        return "\n".join(out)
    # ⚠ 这里【不打行号】—— 打了就成自指数：本块一长（哪怕只加一行），行号就变、本块就过期，
    #   而成的是个不动点（改一行 ⇒ 行号变 ⇒ 本块变 ⇒ 行号再变）。⛔ 行号属于「活引用」，不许进粘贴块。
    out.append(f"【分母】扫描域 = §8（`## 8.` 与 `## 9.` 之间）· 围栏块 {r.n_cmd + r.n_out} 个"
               f"（命令 {r.n_cmd} · 输出 {r.n_out}）· 自指块 {r.n_self} 个"
               f"（--verify-doc：⛔ 不执行它 ⇒ 不递归，改与它下面那一行渲染复算）")
    out.append(f"【分母】逐字核 {r.n_checked} 个块（执行子进程）＋ 渲染核 {r.n_self} 个块"
               f"· 其中 {r.n_suffix} 个按围栏注解（expect-last=N）比末 N 行、"
               f"{r.n_checked - r.n_suffix} 个全长比")
    out.append("")
    for ok, mode, n_md, n_live, shape, detail in r.rows:
        if mode in _NOCOUNT_MODES:     # ⚠ 本行【不带行数】⇒ 渲染不依赖自身长度（否则是不动点/振荡）
            out.append(f"  [{'OK ' if ok else 'RED'}] {mode:14s} {shape}")
        else:
            out.append(f"  [{'OK ' if ok else 'RED'}] {mode:14s} md {n_md:3d} 行 / 实跑 {n_live:3d} 行 · {shape}")
        if detail:
            out.append(f"        {detail}")
    n_bad = sum(1 for row in r.rows if not row[0])
    n_tot = len(r.rows)
    if r.errs:
        out += ["", f"结果: FAIL —— {len(r.errs)} 条不通过（逐字相同的块 {n_tot - n_bad}/{n_tot}）"]
        out += [f"  [R8] {m}" for _, m in r.errs]
    else:
        out += ["", f"结果: PASS —— 0 条不通过（逐字相同的块 {n_tot}/{n_tot}）"]
    return "\n".join(out)


def cmd_verify_doc() -> int:
    """判据⑤：md §8 的输出块 == 实跑输出。⛔ 不写文件；判不了 ⇒ 变红（⛔ 不是绿）。"""
    r = verify_doc()
    print(_render_verify(r))
    return 1 if r.errs else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="MARATHON-FORMAL A2 本体与单位")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--table", action="store_true", help="打印三张表")
    g.add_argument("--check", action="store_true", help="一致性 + 量纲检查")
    g.add_argument("--coverage", action="store_true", help="⭐ 对账：A2 声明 vs A3 实现（读 sim/model.py）")
    g.add_argument("--selftest", action="store_true", help="喂坏样本，证明检查会红")
    g.add_argument("--verify-doc", action="store_true",
                   help="⭐ 判据⑤：md §8 的输出块 == 实跑输出？（⛔ 不写文件）")
    ns = ap.parse_args()
    if ns.table:
        return cmd_table()
    if ns.check:
        return cmd_check()
    if ns.coverage:
        return cmd_coverage()
    if ns.verify_doc:
        return cmd_verify_doc()
    return cmd_selftest()


if __name__ == "__main__":
    sys.exit(main())
