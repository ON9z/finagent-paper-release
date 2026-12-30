#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""A5 · LLM 落地实例化（M1′，P2.5 裁决后）—— 从【已有工件】实例化出「预测的那个可测量」。

本脚本【只读】，⛔ 不训练 · ⛔ 不占 GPU · ⛔ 不写任何文件 · ⛔ 不碰冻结件 · ⛔ 不造语料。

读入（全部冻结件）：
  logs/tmp/_mc4/distill_v2_corpus_mix71/tasks.jsonl        控制臂（ctrl8）
  logs/tmp/_mc4/magnet_corpus_v2/tasks.jsonl               处理臂（magnet）
  logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261015/TRAIN_MANIFEST.json
                                                           冻结配置（epochs/grad_accum/batch）
  ⚠ 该 manifest 属【ctrl8 臂】；磁铁侧 manifest 尚不存在 ⇒ 记为【借来的】（P2.5 §1 B1）
导入（对象自己的构造器，⛔ 不自造尺子）：
  docs/marathon/sim/model.py  —— A3 可跑模拟器（impulse_response / acwr_* / weekly_growth_flags）

M1′（P2.5-reconciliation §4 裁决后的形状）：
  四臂 = 同一多集（1212 行）的四种【排列】，零新增行、零删行、零改措辞。
    ⭐ G4 用【两个】口径分开验（第三轮加，见下）：multiset_sha = id 集 · rows_sha = 全行含 payload。
    ⚠ 单靠 id 集口径**证不了**「零改措辞」（改一行 payload 而 id 不变 ⇒ 它照样绿）⇒ 两个都要。
    L ∈ {0, 16, 31, 48}   —— ⭐ 同时覆盖两个候选 argmax（plain=31 与 lrweighted=48），
                             ⛔ 不再排除自己的第 4 镜（R3）。
  F(L) = head[:871 − 16L] + block + head[871 − 16L:] ；block = 末 341 行目标族块。
    ⭐ 2026-10-16 用户裁「顺序臂基座语料用 v2(1212)」⇒ 基座 v1(1195)→**v2(1212)**，block 324→**341**
       （head 仍 **871** · 实测 v2 末 341 行全为目标族 · cuts=[871,615,375,103] 不变）——
       此举闭合 P2.5-addendum-20261016.md §6.6-2 登记的下游待办（⛔ 该件不执行、只登记）。
  预注册主镜 = plain（⛔ 唯一出口）；anytool / relset / lrweighted = sensitivity（⛔ 不作出口）。
  主判据（唯一出口）= plain 镜下 trend（flat vs f(L)）达 α ∧ 8 簇簇校正 p<0.05 ∧ n/n seed 同向（仅稳健性门）。
  OT 出口 = |Δ| ≤ δ ∧ 簇校正等价 p<α ⇒ OT 层胜；δ 设计时钉死 = 0.15。
  ⛔ p>0.05 只写「不显著」，⛔ 不许写成 OT 胜。

L=0 锚点（A5R 2026-10-16 修订）：
  ⭐ G5 现在是【逐字节】锚点 —— 把 build(L=0) 重新序列化，与【盘上冻结文件的字节】逐字节比。
  ⚠ 旧写法 `build(L=0) == treat` 是【恒真】的（head+block 按构造就是 treat ⇒ 拿构造比它自己的输入）：
     实测喂靶证明它在语料被重排后仍绿（--selftest anchor_drift）⇒ ⛔ 不再用它当锚点，只留作记录。

P2.5 三条待裁的裁定落地（A5R 2026-10-16 第二轮 · 算式见 P2.5-addendum-20261016.md）：
  ⭐ ① seed 数 **不是 4** —— 由【这道闸自己的多重性】算出：m = 声明 α 的出口数 = 2
     （主判据 1 + OT 出口 1；三镜与 Δ 记录 = 预注册为 ⛔ 不作出口 ⇒ 0；「8 簇校正」是同一 contrast 的
      【簇口径】⇒ ⛔ 不另计，另计 = 双重计数）⇒ 解 1/2^n ≤ α/m = 0.025 ⇒ n0 = 6
     ⇒ n = max(5, n0) = **6**（⭐ 自证：同式代入 m=1 得 5 = 用户 10-14 丙裁定的数）。
     ⚠ 4/4 → 6/6 使 G3 里「种子门地板 > α」这条【理由】失效（1/2^6=0.0156 < α）
        ⇒ R4 的降级保留，但改记为【预注册的选择】⛔ 不再记成【地板逼出来的】。
  ⭐ ③ 评测集规模 N **不是 48** —— 配对 McNemar 的 MDE：Δ = (z_{1−α_eff}+z_{0.8})·sqrt(π/N)
     ⇒ N ≥ 348.8·π/… ⇒ 取 π 的分布无关上界 π ≤ min(p+q,2−p−q) = 0.666（老师 32/48 一手）
     ⇒ N ≥ 233 ⇒ 设计 **240 = 8 簇 × 30**；⚠ 现况 48 题的 MDE = 0.330 **>** δ=0.15（够不着）。
     ⚠ 簇轴同权重：功效受限于【簇数】(8)，⛔ 只增题不增簇 = 白做一半（附则 A1 §5.1）。
  ⚠ ②（P2.6 小 LM 代理）**只写计划**，⛔ 本件不跑、⛔ 不占 GPU —— 见附则 ②。

已知坏喂靶面（A5R 2026-10-16 第三轮）：
  ⭐ 每个闸都要有一条【真的把它打红】的已知坏 —— ⛔ 「没跑」≠「通过」（准则 10）。
  声明写在 KNOWN_BAD（闸 → 模式）；`--selftest all` 跑完后拿【实测 red_gates】逐条回对声明，
  并把结果落成【字段】（⛔ 不是散文）：[KNOWN_BAD-FIELD] gate=… reddened=… / [KNOWN_BAD-COVERAGE] / [KNOWN_BAD-VERDICT]。
  ⚠ 该覆盖检查自己也被喂过坏声明（清空某闸的声明 · 声明一个打不红它的模式）⇒ 它会双向变红。

CLI:
  python -X utf8 docs/marathon/a5_llm_instantiation.py
  python -X utf8 docs/marathon/a5_llm_instantiation.py --selftest all        # 11 个已知坏全跑
  python -X utf8 docs/marathon/a5_llm_instantiation.py --selftest <一个模式>

退出码：0 = 判据成立（all 时还要求覆盖声明全部被复现）；1 = 判据变红（含喂靶已知坏）；
        2 = 入口条件不成立（⛔ 不等于通过）
"""

from __future__ import annotations

import sys as _sys
_sys.dont_write_bytecode = True          # ⛔ 不在别人目录里留 .pyc（本件只读）

import argparse
import hashlib
import importlib.util
import json
import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]          # docs/marathon/x.py -> <repo>
MC = ROOT / "logs" / "tmp" / "_mc4"
SIM = ROOT / "docs" / "marathon" / "sim" / "model.py"
CORPUS_CTRL = MC / "distill_v2_corpus_mix71" / "tasks.jsonl"
CORPUS_TREAT = MC / "magnet_corpus_v2" / "tasks.jsonl"
MANIFEST = MC / "distill_v2_scale71_arm_7b_s15_18" / "s20261015" / "TRAIN_MANIFEST.json"

# ── G9 的输入（用户 2026-10-17 要求：「收线台账行须有非空复活条件」）──
A5_MD = ROOT / "docs" / "marathon" / "A5-llm-instantiation.md"     # §3 收线台账（本闸读它）
A4_LINT = ROOT / "docs" / "marathon" / "a4_abstractions.py"        # ⛔ 复用它的 EMPTY_MARKERS/is_empty
LEDGER_HEAD = re.compile(r"^##\s*3\.\s*收线台账")
REVIVAL_COL_NAME = "复活条件"          # §3 表第 4 列的【表头名】（按名字找列，⛔ 不按位置）
LEDGER_MIN_ROWS = 22                   # 行数下界（as-of 2026-10-17：原 17 行 + §2.5.1c 补 5 = 22）
                                       # —— 收线【单调】（只增不减）⇒ 固定下界不是定时炸弹

# ── G9b 的输入（2026-10-17：把同一条义务接到 `A2-DOMAINS` 的【判否行】上；A1 由 `a1_prior_audit.py` 自管）──
A2_DOMAINS_MD = ROOT / "docs" / "marathon" / "A2-DOMAINS-AUDIT-20261016.md"
A2_TABLE_HEAD = re.compile(r"^#{2,3}\s*4\.4\b")
A2_SECT_END = re.compile(r"^#{2,3}\s")
A2_CLOSE_COL = "处置"                  # 「处置」列 = 域处置的权威落点（本件 `:292` 自述）
A2_CLOSE_MARK = "收线"                 # ⚠ 口径逐字来自本件 `:316`：「收线，附**复活条件**」

# ── G10 的输入（⭐ 2026-10-17：修 §2.5.1 的【分母错配】—— `GOAL §0.3` 自列的目标面清单）──
GOAL03_HEAD = re.compile(r"^###\s*2\.5\.1c\b")
# ⛔ 逐字抄 `GOAL.md §0.3` 的两张表（用户点名 4 + 我方补 12 = 16）—— ⛔ 不在此处增删
GOAL03_FACES = ("设计", "蒸馏", "结构", "部署",
                "语料/数据构建", "对齐/RLHF", "推理/解码", "评测/课程", "上下文/记忆",
                "量化/压缩", "持续学习/抗遗忘", "多模态", "安全/护栏", "服务化/观测",
                "版本管理", "硬件/拓扑")

# ── G11 的输入（⭐ 2026-10-17 20:0x：用户硬要求「每条映射必须声明它禁止什么、强制作出什么可测差别」──
#    ⚠ 此前这条要求**只由散文承载**（§2.5.1b 声明面 + §2.5.1d 执行面），没有任何东西能让它退化时变红）
MAPPING_B_HEAD = re.compile(r"^###\s*2\.5\.1b\b")     # 「存活映射的四件套」（声明面）
MAPPING_D_HEAD = re.compile(r"^###\s*2\.5\.1d\b")     # 「强制作出可测差别的执行面」（谁生产 / 谁判）
MAPPING_KEY_COL = "映射"                # ⚠ 两张表的映射列都按【表头名】找（b 第 1 列 / d 第 2 列）
MAPPING_FORBID_COL = "禁止什么"
MAPPING_DIFF_COL = "可测差别"
MAPPING_PROD_COL = "谁在生产"
MAPPING_JUDGE_COL = "谁在判它"
MAPPING_MIN_ROWS = 1                    # ⚠ 地板：两张表各至少 1 行（0 行 ⇒ 红，⛔ 不静默通过）
MAP_KEY_RE = re.compile(r"M\d+[′']?∩[^\s|*]+")

# ── G11h 的输入（⭐ 2026-10-17 晚：`GOAL §0.3` 的 16 面【之外】的标准 LLM 生命周期面 = 第二个分母）──
#    ⚠ 为什么必须单列一张表：`§2.5.1c/.1f` 的分母被 `G10` **双向钉死**在 16 面上（删一面红 · 多一面也红）
#      ⇒ 那 16 面之外的面**结构上不可能出现在任何一张账里**。⛔ 两个分母**不可相加**。
MAPPING_H_HEAD = re.compile(r"^###\s*2\.5\.1h\b")
MAPPING_LEDGER_COL = "台账"              # 本表的台账列（挂 `C-M<id>` = 收线条目）
MAPPING_H_MIN_ROWS = 5                   # ⚠ 下界是【固定】的（16 面之外的标准面 = 5，⛔ 不随工作向下漂）
_H_ID_RE = re.compile(r"C-M\d+")

# ── 冻结的靶族（A5 声明的口径，⛔ 非拟合）：轴 magnet_collq 的两个工具 ──
TARGET_TOOLS = ("get_industry_stocks", "query_iwencai_stocks")
EXTRA_REL = ("search_iwencai", "query_index_data", "search_news",
             "get_stock_industry", "get_related_stocks")

TAU1, TAU2 = 42.0, 12.0          # A3 运行时真值（P1.5 §1 已裁：以可执行件为准）

# ── M1′ 四臂（P2.5 §4）L = 目标块尾边距文件末的【优化步】数 ─────────
ARMS: List[Tuple[str, int]] = [("A0", 0), ("A1", 16), ("A2", 31), ("A3", 48)]
PRIMARY_LENS = "plain"                        # ⛔ 唯一出口（R3）
SENSITIVITY_LENSES = ("anytool", "relset", "lrweighted")   # ⛔ 不作出口

ALPHA = 0.05
DELTA_EFFECT = 0.15              # 降为次：⭐【继承】冻结预注册 §3（⛔ 非本框架推导）
DELTA_EQUIV = 0.15               # ⭐ R5：设计时【钉死】，与效应阈值同幅对称，⛔ 跑后不许再挑

# 预注册的判决可行性（纯组合数，⛔ 与任何运行输出无关）
N_ARMS = 4
P_TREND_FLOOR = 1.0 / 24.0       # trend 的精确置换地板 1/4! = 0.0417 < α ⇒ 判决可达 α
N_CLUSTERS = 8
P_CLUSTER_FLOOR = 1.0 / 256.0    # 8 簇符号翻转精确置换地板 1/2^8 = 0.0039 < α

# ══ ① seed 数 —— 用户 2026-10-16 裁定「要排（加），且必须【算】」（算式见 P2.5 附则 ①）══
# 多重性 m = 声明 α 的【出口数】。⛔ 数的是「出口/比较」，⛔ 不是臂数、⛔ 不是镜数、⛔ 不是 seed 数：
#   主判据（唯一出口）trend ∧ 簇校正 p ∧ n/n seed 同向 .............. 1 个比较
#     ⚠「8 簇校正」= 同一 contrast 的【簇口径】，⛔ 不另计 —— 另计就是双重计数
#       （与附则 A1 §2「⛔ 不许把 48 当独立 N / 禁 pooled」同族）
#   次级三镜 anytool/relset/lrweighted（R3 预注册为 ⛔ 不作出口）...... 0
#   Δ(A3−A0)（R5 降为【记录】）..................................... 0
#   OT 出口：簇校正【等价】p < α（等价 ≠ 差异 ⇒ 是另一个比较）........ 1
M_EXITS = 2
ALPHA_EFF = ALPHA / M_EXITS      # 0.05 / 2 = 0.025
N_SEEDS_PRECEDENT = 5            # 用户 10-14 丙（附则 A2）划下的下限：n ≥ 5


def n_seeds_min(m: int, alpha: float = ALPHA) -> int:
    """解 `1/2^n ≤ alpha/m` 的最小整数 n ⇒ 种子级方向门（n/n 同向）的地板可达 alpha。

    ⭐ 自证（准则 10 的「已知该绿的」那一半）：代入 (m=1, alpha=0.05) 得 **5** ——
       与用户 10-14 丙（附则 A2「磁铁 n4→5 ⇒ 判据 A 地板 1/32<α」）**逐字一致**
       ⇒ 本算式在【已裁决过的那一格】上复现了当局的答案，⛔ 不是我为这次现编的尺子。
    """
    if m < 1:
        raise ValueError("m >= 1")
    n, a = 1, alpha / m
    while 2.0 ** (-n) > a:
        n += 1
    return n


N_SEEDS_SOLVED = n_seeds_min(M_EXITS)            # = 6（2^-6=0.015625 ≤ 0.025 < 2^-5=0.03125）
N_SEEDS_DESIGN = max(N_SEEDS_PRECEDENT, N_SEEDS_SOLVED)   # = max(5, 6) = 6 ← 落地的设计值

# ══ ③ 评测集规模 —— 用户 2026-10-16 裁定「必须扩大」，且要与主判据 δ=0.15 对齐 ══
# 配对 McNemar：Δ 的 MDE(N; π) = (z_{1−α_eff} + z_{1−β}) · sqrt(π / N)；π = 不一致率（b+c)/N。
# ⚠ 用 α_eff（⛔ 不是 α）—— 与 ① 同一把尺子，否则两条裁定互相打架。
Z_1MA = 1.959963984540054       # z_{1−0.025}
Z_POW = 0.8416212335729143      # z_{0.80}
Z_SUM_AEFF = Z_1MA + Z_POW      # 2.8015852…
MDE_K = Z_SUM_AEFF ** 2         # 7.8488… ⇒ N ≥ MDE_K · π / Δ²
# π 的分布无关上界：π ≤ min(p+q, 2−p−q)（coupling 界）。
# 已知一手量：老师在该 48 题上 32/48 = 0.667 ⇒ 取 p=q=0.667 ⇒ π_max = min(1.334, 0.666) = 0.666
PI_MAX = 2.0 / 3.0
PI_MAX_SOURCE = "老师 32/48=0.667（附则 A1 §6.1 一手）⇒ π ≤ min(p+q,2−p−q)=0.666"
N_EVAL_CURRENT = 48             # 冻结的 magnet_collq 轴（8 簇，4–12 题/簇）
N_EVAL_NEEDED = int(math.ceil(MDE_K * PI_MAX / (DELTA_EFFECT ** 2)))   # 233
N_EVAL_DESIGN = 240             # 8 簇 × 30（⛔ 只增题不增簇 = 白做一半，见附则 ③）
N_CLUSTERS_DESIGN = 16          # ⚠ 簇轴：现 8 簇 ⇒ 功效受限于 8 个单位（附则 A1 §5.1 逐字）

FAIL = 0

# ══ 已知坏喂靶面（⭐ 这是【声明】，⛔ 不是证据）══════════════════════
#   闸 → 喂过它的已知坏模式。`--selftest all` 会把【实测红掉的闸】逐条回对这张表
#   （未复现的配对 = 打红，见 [KNOWN_BAD-COVERAGE]）—— 判据是【字段】不是散文。
KNOWN_BAD: Dict[str, List[str]] = {
    "G1": ["arms_excl"],
    "G2": ["identity", "uniform"],
    "G3": ["seed_floor"],
    "G4": ["row_added", "payload_drift", "id_dup"],   # G4 是合取 ⇒ 三条子句各喂一个
    "G5": ["anchor_drift"],
    "G6": ["delta_drift"],
    "G7": ["seed_floor"],
    "G8": ["eval_48"],
    "G9": ["revival_empty"],          # ⭐ 2026-10-17 用户点名新增：§3 收线台账行须有非空「复活条件」
    "G9b": ["a2_revival_drop"],       # ⭐ 同一条义务接到 A2-DOMAINS §4.4 的判否行（A1 半边由 a1_prior_audit.py 自管）
    "G10": ["goal03_drop"],           # ⭐ 2026-10-17：§2.5.1c 须逐面覆盖 GOAL §0.3 自列清单
    "G11": ["mapping_empty", "mapping_orphan"],   # ⭐ 用户硬要求：禁止什么 + 可测差别 + 执行面有登记
    "G11h": ["mapping_empty_h", "mapping_dangle_h", "mapping_rowdrop_h"],
    #        ⭐ `§2.5.1h`（16 面之外的面）：①禁「无可测差别」白写 ②禁挂一个 §3 里不存在的 C-M id
    #        （= 反「自满足」喂靶：那几行的合法性【就是】靠一个可解析的收线 id）③禁表塌到下界以下
}
KNOWN_BAD_ENTRY = ["missing"]     # ⚠ 只喂【入口条件】（rc=2）⇒ ⛔ 不落在任何闸上，另列
SELFTEST_MODES = ("identity", "uniform", "arms_excl", "missing", "anchor_drift",
                  "seed_floor", "eval_48", "row_added", "payload_drift", "id_dup",
                  "delta_drift", "revival_empty", "a2_revival_drop", "goal03_drop",
                  "mapping_empty", "mapping_orphan",
                  "mapping_empty_h", "mapping_dangle_h", "mapping_rowdrop_h")
RECORD: List[Tuple[str, List[str], int]] = []     # (mode, 实测红掉的闸, rc)


def say(s: str = "") -> None:
    print(s)


def note_known_bad(mode: str, red_gates: List[str], rc: int, path: str = "") -> None:
    """⭐ 喂靶结果必须落成【字段】（⛔ 不只在散文里说一句）：mode / reddened / red_gates / rc。"""
    say("[KNOWN_BAD-FIELD] mode=%s known_bad_tested=true reddened=%s red_gates=[%s] rc=%d%s"
        % (mode, "true" if rc != 0 else "false", ",".join(red_gates), rc,
           (" red_path=%s" % path) if path else ""))
    RECORD.append((mode, list(red_gates), rc))


# ══════════════════════════════════════════════════════════════════════
# 载入
# ══════════════════════════════════════════════════════════════════════
def load_sim():
    """⛔ 不许手搓 A3 的公式 —— 必须 import A3 自己的构造器（准则：探针用被评对象原装构造器）。"""
    spec = importlib.util.spec_from_file_location("a3_model", str(SIM))
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {SIM}")
    mod = importlib.util.module_from_spec(spec)
    _sys.modules[spec.name] = mod        # @dataclass 需要模块先入 sys.modules
    spec.loader.exec_module(mod)
    return mod


def load_a4():
    """⛔ 不另写一把「什么算空」的尺子 —— 复用 A4 lint 自己的 EMPTY_MARKERS/is_empty
    （准则：判据公式从【产出它的那一份】读，⛔ 不是两边各写一份再赌它们相等）。"""
    spec = importlib.util.spec_from_file_location("a4_lint", str(A4_LINT))
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {A4_LINT}")
    mod = importlib.util.module_from_spec(spec)
    _sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def ledger_revival(text: str, a4) -> Tuple[List[List[str]], List[Tuple[int, str, Optional[str]]]]:
    """§3 收线台账 → (`见过的表头` 列表, [(文件行号, 行 id, 「复活条件」单元格 或 None)])。

    列的**位置**按表头名 `复活条件` 现找（准则：第 N 格是什么由表头定，⛔ 不按位置取列）；
    ⚠ 出表 ⇒ `cols` 作废（⛔ 不跨表沿用）**但 `headers` 保留** —— 否则「读到了行」会被误报成「表未找到」。
    """
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if LEDGER_HEAD.match(ln.strip())), None)
    if start is None:
        return [], []
    headers: List[List[str]] = []
    cols: Optional[List[str]] = None
    out: List[Tuple[int, str, Optional[str]]] = []
    for j in range(start + 1, len(lines)):
        if lines[j].strip().startswith("## "):
            break                                        # 出了 §3
        cells = a4.table_cells(lines[j])
        if cells is None:
            cols = None                                  # 出了表格 ⇒ 该表头作废
            continue
        if set("".join(cells)) <= set("-: "):
            continue                                     # 分隔行 |---|---|
        if cols is None:
            cols = cells                                 # ← 本表表头
            headers.append(cells)
            continue
        m = re.search(r"C-[MR]\d+", " ".join(cells[:2])) or re.search(r"\bC\d+\b", cells[0])
        rid = m.group(0) if m else ("行%d" % (j + 1))
        idx = next((k for k, c in enumerate(cols) if REVIVAL_COL_NAME in c), None)
        val = cells[idx] if (idx is not None and idx < len(cells)) else None
        out.append((j + 1, rid, val))
    return headers, out


def a2_closed_rows(text: str, a4) -> List[Tuple[int, str, str]]:
    """`A2-DOMAINS` §4.4 → [(行号, 行 id, 行文本 + 其后 ≤8 行)]，**只取【`处置`格含「收线」】的行**。

    ⚠ 口径**逐字来自被评件自己**（`:316`「收线，附**复活条件**」）—— ⛔ 不是我新造的谓词；
    ⛔ 也不按位置取列（按表头名 `处置` 现找；找不到列 ⇒ 该表整段跳过 ⇒ 由调用方判「未核 = 红」）。
    """
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if A2_TABLE_HEAD.match(ln.strip())), None)
    if start is None:
        return []
    out: List[Tuple[int, str, str]] = []
    cols: Optional[List[str]] = None
    ci: Optional[int] = None
    for j in range(start + 1, len(lines)):
        if A2_SECT_END.match(lines[j].strip()):
            break                                    # 出了 §4.4（## 或 ### 同级/更高级标题）
        cells = a4.table_cells(lines[j])
        if cells is None:
            cols = None
            ci = None                                # 出了表格 ⇒ 表头作废（⛔ 不跨表沿用）
            continue
        if set("".join(cells)) <= set("-: "):
            continue                                 # 分隔行
        if cols is None:
            cols = cells
            ci = next((k for k, c in enumerate(cols) if A2_CLOSE_COL in c), None)
            continue
        if ci is None or ci >= len(cells):
            continue
        if A2_CLOSE_MARK not in cells[ci]:
            continue
        rid = cells[0].strip() or ("行%d" % (j + 1))
        out.append((j + 1, rid, "\n".join(lines[j:min(len(lines), j + 9)])))
    return out


def _mangle_a2_revival(text: str) -> str:
    """已知坏注入：把 A2 §4.4 整段里的「复活条件」抹成「〈已抹〉」（⛔ 其余逐字不变）。"""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if A2_TABLE_HEAD.match(ln.strip())), None)
    if start is None:
        return text
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if A2_SECT_END.match(lines[j].strip()):
            end = j
            break
    for j in range(start, end):
        lines[j] = lines[j].replace("复活条件", "〈已抹〉").replace("复活", "〈已抹〉")
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def _mangle_revival(text: str, row_id: str = "C-M2") -> str:
    """已知坏注入：把 §3 表里 `row_id` 那一行的【最后一格】（= 复活条件列）清成「—」。
    ⛔ 其余逐字不变 ⇒ 红必须落在 G9 这条判据上（准则 10）。

    ⚠ **2026-10-17 22:5x 修**：原实现扫**全文**任何 `|` 行 —— `C-M2` 在 `§2.5.1h` 的台账格里也出现
    ⇒ 它打中的是**那张表**（把 G11h 的 id 清掉、G9 反而没红）⇒ 已知坏**没喂到它要喂的那道闸**
    （`--selftest all` 当场抓到：`mode=revival_empty red_gates=[G11h]`）。现在**只在 §3 节内**生效。
    """
    out, hit, insec = [], False, False
    for ln in text.splitlines():
        s = ln.strip()
        if LEDGER_HEAD.match(s):
            insec = True
        elif insec and s.startswith("## "):
            insec = False
        if insec and (not hit) and s.startswith("|") and re.search(r"\b%s\b" % re.escape(row_id), s):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= 4:
                cells[-1] = "—"
                ln = "| " + " | ".join(cells) + " |"
                hit = True
        out.append(ln)
    return "\n".join(out)


def _cell_name(c: str) -> str:
    """表头/首格归一：去空白、去 `*` 强调符。⚠ 两边的尺都用它 ⇒ 量到的和写下的同一份（准则 32）。"""
    return c.strip().strip("*").strip()


def goal03_faces(text: str, a4) -> List[str]:
    """`§2.5.1c` 表 → 第一列（`GOAL §0.3` 的面名）列表。

    ⚠ 只读该小节，出节即停（⛔ 不跨节沿用表头 —— 与 `ledger_revival` 同一纪律）。
    """
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if GOAL03_HEAD.match(ln.strip())), None)
    if start is None:
        return []
    cols: Optional[List[str]] = None
    out: List[str] = []
    for j in range(start + 1, len(lines)):
        s = lines[j].strip()
        if s.startswith("### ") or s.startswith("## "):
            break                                        # 出了 §2.5.1c
        cells = a4.table_cells(lines[j])
        if cells is None:
            cols = None                                  # 出了表格 ⇒ 该表头作废
            continue
        if set("".join(cells)) <= set("-: "):
            continue                                     # 分隔行 |---|---|
        if cols is None:
            cols = cells                                 # ← 本表表头
            continue
        out.append(_cell_name(cells[0]))
    return out


def _mangle_goal03(text: str, face: str) -> str:
    """已知坏注入：删掉 `§2.5.1c` 表里首格 = `face` 的那一行。⛔ 其余逐字不变 ⇒ 红必须落在 G10（准则 10）。"""
    out, insec, hit = [], False, False
    for ln in text.splitlines():
        s = ln.strip()
        if GOAL03_HEAD.match(s):
            insec = True
            out.append(ln)
            continue
        if insec and (s.startswith("### ") or s.startswith("## ")):
            insec = False
        if insec and (not hit) and s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cells and _cell_name(cells[0]) == face:
                hit = True
                continue
        out.append(ln)
    return "\n".join(out)


def _map_key(c: str) -> str:
    """单元格 → 映射 id（例：`**M1′∩D2/D12** 课型/评估` → `M1′∩D2/D12`）。

    ⚠ 两表的映射列写法不同（b = 首格、d = 第 2 格且带 `面 → ` 前缀）⇒ 一律用【id 形状】提取，
    ⛔ 不按位置取、⛔ 不按字符串全等比（那会把 `**…** 课型/评估` 与 `…` 判成两条）。
    """
    m = MAP_KEY_RE.search(c or "")
    return m.group(0) if m else _cell_name(c)


def mapping_rows(text: str, a4, head_re) -> Tuple[List[List[str]], List[Tuple[int, str, List[str]]]]:
    """`§2.5.1b`/`§2.5.1d` 表 → (见过的表头列表, [(文件行号, 映射 id, 全部单元格)])。

    ⚠ 出节即停、出表即作废表头 —— 与 `goal03_faces` 同一纪律（⛔ 不跨节沿用表头）。
    """
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if head_re.match(ln.strip())), None)
    if start is None:
        return [], []
    headers: List[List[str]] = []
    cols: Optional[List[str]] = None
    ki: Optional[int] = None
    out: List[Tuple[int, str, List[str]]] = []
    for j in range(start + 1, len(lines)):
        s = lines[j].strip()
        if s.startswith("### ") or s.startswith("## "):
            break                                        # 出了本节
        cells = a4.table_cells(lines[j])
        if cells is None:
            if cols is not None:
                break            # ⚠ 2026-10-17 22:5x：本闸只读该节【第一张】表。
                #   ⚠ 病因（当时被 `--selftest all` 之外的主跑当场抓到）：`§2.5.1h` 的第一张表之后
                #   还有一张「判据表」；改前这里只把 cols 置 None，于是第二张表的行**也被收进 out**，
                #   而 `_blank` 只用 `headers[0]` 的列序 ⇒ 拿「禁止什么/可测差别」的列号去切**另一张表**
                #   ⇒ 主跑 `G11h` FAIL、`[分母] 表内 9 行 · 未收线=①,②,③,④`（一排看不出错的读数）。
            cols = None                                  # 出了表格 ⇒ 表头作废
            ki = None
            continue
        if set("".join(cells)) <= set("-: "):
            continue                                     # 分隔行 |---|---|
        if cols is None:
            cols = cells                                 # ← 本表表头
            ki = next((k for k, c in enumerate(cols) if MAPPING_KEY_COL in c), 0)
            headers.append(cells)
            continue
        out.append((j + 1, _map_key(cells[ki]) if ki < len(cells) else _map_key(cells[0]), cells))
    return headers, out


def _col_idx(headers: List[List[str]], name: str) -> Optional[int]:
    if not headers:
        return None
    return next((k for k, c in enumerate(headers[0]) if name in c), None)


def _mangle_mapping(text: str, head_re, mode: str) -> str:
    """已知坏注入（⛔ 其余逐字不变）：
      `mapping_empty`  —— 把 `§2.5.1b` 首条数据行的「一条可测差别」格清成「—」
      `mapping_orphan` —— 删掉 `§2.5.1d` 的首条登记行（声明面仍在、执行面不再登记它）
    """
    lines = text.splitlines()
    insec, hdr, done = False, None, False
    drop = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if head_re.match(s):
            insec, hdr = True, None
            continue
        if insec and (s.startswith("### ") or s.startswith("## ")):
            insec = False
        if not insec or done or not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if set("".join(cells)) <= set("-: "):
            continue
        if hdr is None:
            hdr = cells
            continue
        if mode == "mapping_orphan":
            drop.append(i)
            done = True
            continue
        idx = _col_idx([hdr], MAPPING_DIFF_COL)
        if idx is None or idx >= len(cells):
            continue
        cells[idx] = "—"
        lines[i] = "| " + " | ".join(cells) + " |"
        done = True
    return "\n".join(ln for i, ln in enumerate(lines) if i not in set(drop))


def _says_none(c: str, a4) -> bool:
    """这个格是不是在说「没有」？

    ⚠ ⛔ 不能只用 `A4.is_empty`：`⛔ 无（理由…）` 不在 `EMPTY_MARKERS` 里 ⇒ 会被当成【有】。
    ⚠ 也⛔ 判「字符串在不在」（`无` 出现在句中很常见）—— 判的是**领起词**（剥掉行首标记符后的第一个词）。
    """
    if a4.is_empty(c):
        return True
    t = re.sub(r"^[\s⛔⚠✅*_`·]+", "", c or "")
    return t.startswith("无") or t.startswith("判不了")


def _mangle_h(text: str, mode: str) -> str:
    """`§2.5.1h` 的已知坏注入（⛔ 其余逐字不变）：
      `mapping_empty_h`    —— 把【台账列没有 C-M id】的那一行（= 唯一靠「真可测差别」站着的那行）的
                              「一条可测差别」清成「—」 ⇒ 它既无差别又无收线 id ⇒ 必须红
      `mapping_dangle_h`   —— 把该节**首个** `C-M<id>` 改成 `C-M99`（`§3` 里不存在）⇒ 悬空 ⇒ 必须红
      `mapping_rowdrop_h`  —— 删掉一条数据行 ⇒ 表塌到下界以下 ⇒ 必须红
    """
    lines = text.splitlines()
    insec, hdr, done, drop = False, None, False, None
    d_idx = p_idx = l_idx = None
    for i, ln in enumerate(lines):
        s = ln.strip()
        if MAPPING_H_HEAD.match(s):
            insec, hdr = True, None
            continue
        if insec and (s.startswith("### ") or s.startswith("## ")):
            break
        if not insec or (done and mode != "mapping_dangle_h"):
            continue
        if mode == "mapping_dangle_h":
            m = _H_ID_RE.search(ln)
            if m and not done:
                lines[i] = lines[i][:m.start()] + "C-M99" + lines[i][m.end():]
                done = True
            continue
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if set("".join(cells)) <= set("-: "):
            continue
        if hdr is None:
            hdr = cells
            d_idx = _col_idx([hdr], MAPPING_DIFF_COL)
            p_idx = _col_idx([hdr], MAPPING_PROD_COL)
            l_idx = _col_idx([hdr], MAPPING_LEDGER_COL)
            continue
        if done:
            continue
        if mode == "mapping_rowdrop_h":
            drop, done = i, True
            continue
        if mode == "mapping_empty_h":
            has_id = bool(l_idx is not None and l_idx < len(cells) and _H_ID_RE.search(cells[l_idx]))
            if has_id or d_idx is None or d_idx >= len(cells):
                continue                                   # 有收线 id 的行【故意不动】
            cells[d_idx] = "—"
            lines[i] = "| " + " | ".join(cells) + " |"
            done = True
    return "\n".join(ln for i, ln in enumerate(lines) if i != drop)


def read_jsonl(p: Path) -> List[dict]:
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def tool_of(r: dict) -> Optional[str]:
    return (r.get("criteria") or {}).get("tool")


def multiset_sha(rows: Sequence[dict]) -> str:
    """⚠ 口径 = 【id 集】。⭐ 它【看不出「改了措辞」】—— 别拿它证「零改措辞」，用 rows_sha。"""
    return hashlib.sha256(("\n".join(sorted(str(r.get("id")) for r in rows)))
                          .encode("utf-8")).hexdigest()


def rows_sha(rows: Sequence[dict]) -> str:
    """⭐ 口径 = 【全行含 payload】（规范化 JSON 后排序）—— 这个才配得上「多集逐字相同」。"""
    return hashlib.sha256("\n".join(sorted(
        json.dumps(r, sort_keys=True, ensure_ascii=False, separators=(",", ":")) for r in rows
    )).encode("utf-8")).hexdigest()


def line_term(raw: bytes) -> bytes:
    """从冻结文件【自身的字节】读出换行符（⛔ 不假设 \r\n）。"""
    return b"\r\n" if b"\r\n" in raw else b"\n"


def serialize_rows(rows: Sequence[dict], term: bytes) -> bytes:
    """把行重新序列化成字节 —— 口径 = `json.dumps(..., ensure_ascii=False)` + 原换行符 + 末尾换行。

    ⚠ 实测（2026-10-16）：冻结件正是这个口径写的 ⇒ 逐字节可重建（**v2 基座 = 369100 B**，sha256 见 [ANCHOR]；
    v1 基座时为 364102 B —— 第四轮换基座 见本件 docstring 的 ⭐ 订正行）。
    """
    return term.join(json.dumps(r, ensure_ascii=False).encode("utf-8") for r in rows) + term


# ══════════════════════════════════════════════════════════════════════
# 载荷序列：把「文件顺序」映成「每优化步的载荷」
#   —— 训练器 (batch=1, grad_accum=G) 按 tasks.jsonl 的【文件顺序】读，无 shuffle；
#      每个 epoch 重放一次 ⇒ 文件顺序 = 训练顺序，文件尾 = 全局尾。（P2.5 §1 V8 已一手核）
# ══════════════════════════════════════════════════════════════════════
def load_series(rows: Sequence[dict], fam, G: int, E: int) -> List[float]:
    seq = list(rows) * E
    n_use = (len(seq) // G) * G
    seq = seq[:n_use]
    return [float(sum(1 for r in seq[i * G:(i + 1) * G] if fam(r))) for i in range(n_use // G)]


def lr_mult(total: int, warm: int):
    """逐字复刻冻结训练器的 lr_at：warmup 线性 → cosine 到 0。"""
    def f(step: int) -> float:
        if step < warm:
            return step / max(1, warm)
        prog = min(1.0, (step - warm) / max(1, total - warm))
        return 0.5 * (1.0 + math.cos(math.pi * prog))
    return f


def tsb_of(model, w: Sequence[float]) -> Tuple[float, float, float]:
    st = model.impulse_response(list(w), TAU1, TAU2)[-1]
    return st.ctl, st.atl, st.tsb


def build_perm(head: Sequence[dict], block: Sequence[dict], L: int, G: int) -> Optional[List[dict]]:
    """L=0 ⇒ 逐字节等于冻结的 magnet_corpus_v2（自一致性锚点）。"""
    cut = len(head) - L * G
    if cut < 0:
        return None
    return list(head[:cut]) + list(block) + list(head[cut:])


def lenses() -> List[Tuple[str, object, bool]]:
    return [
        ("plain", lambda r: tool_of(r) in TARGET_TOOLS, False),          # ⭐ 预注册主镜
        ("anytool", lambda r: tool_of(r) is not None, False),            # sensitivity
        ("relset", lambda r: tool_of(r) in (TARGET_TOOLS + EXTRA_REL), False),  # sensitivity
        ("lrweighted", lambda r: tool_of(r) in TARGET_TOOLS, True),      # sensitivity
    ]


def trend_contrast(vals: Sequence[float]) -> Optional[List[float]]:
    """预注册 contrast：由【预测形状】唯一决定，⊥ 截距，单位化。⛔ 不含任何运行输出。

    c(L) = (TSB(L) − mean TSB) / ‖·‖ ；Σc = 0 ⇒ 与 flat 模型正交 ⇒ 检验 = flat vs f(L)。
    """
    m = sum(vals) / len(vals)
    c = [v - m for v in vals]
    nrm = math.sqrt(sum(x * x for x in c))
    if nrm < 1e-12:
        return None                      # 形状退化 ⇒ trend 检验不可定义（⛔ 不是「通过」）
    return [x / nrm for x in c]


# ══════════════════════════════════════════════════════════════════════
def run_case(args) -> int:
    say("=== A5 · LLM 落地实例化（M1′ · 只读 · ⛔ 不训练 / 不占 GPU）"
        + ("  [SELFTEST=%s]" % args.selftest if args.selftest else "") + " ===")
    if args.selftest:
        say("[SELFTEST] 喂【已知坏】：%s ⇒ 判据必须变红" % {
            "identity": "四臂都不置换（= 内容-only 理论的预测，形状退化）",
            "uniform": "载荷恒为 1（顺序无信息）",
            "arms_excl": "四臂 = M1 原设计的 {0,10,21,31}（⭐ 排除掉 lrweighted 镜的 argmax=48）",
            "missing": "入口件缺失（入口条件不成立 ⇒ 也必须红，⛔ 不等于通过）",
            "anchor_drift": "构建器把语料重排了两行（多集逐字不变、解析比对自洽）"
                            " ⇒ ⭐ 旧的恒真 [ANCHOR] 照样绿，只有逐字节锚点看得出来",
            "seed_floor": "seed 数退回 M1′ 现行写法 4（R4 的「4/4」）"
                          " ⇒ ⭐ 2^-4=0.0625 > α_eff=0.025 ⇒ 种子级方向门地板高于检验水准",
            "eval_48": "评测集退回【冻结的现况】48 题"
                       " ⇒ ⭐ MDE(48; π≤0.666)=0.330 > δ=0.15 ⇒ 够不着主判据的效应阈值",
            "row_added": "构建器让 A1(L=16) 臂多一行（id 多出现一次）"
                         " ⇒ ⭐ 打 G4 的【零新增行】子句",
            "payload_drift": "构建器让 A1(L=16) 臂的第 8 行【改了措辞】（id 逐字不变）"
                             " ⇒ ⭐ 旧口径（只哈希 id 集）【看不出来】，打 G4 的【零改措辞】子句",
            "id_dup": "语料里两支题共用同一个 id ⇒ ⭐ 打 G4 的【id 唯一非空】子句",
            "delta_drift": "等价带被偷偷放宽成 δ_equiv=0.20 ≠ δ_effect=0.15"
                           " ⇒ ⭐ 打 G6（跑后挑口径的形状）",
            "revival_empty": "§3 收线台账里 C-M2 那一行的「复活条件」格清成「—」"
                             " ⇒ ⭐ 打 G9（⛔ 其余逐字不变 ⇒ 红必须落在这一条上）",
            "a2_revival_drop": "A2-DOMAINS §4.4 里 D15（唯一的「收线」行）的「复活条件」被抹掉"
                               " ⇒ ⭐ 打 G9b（⛔ 其余逐字不变 ⇒ 红必须落在这一条上）",
            "goal03_drop": "§2.5.1c 表里「多模态」那一【行】被整行删掉"
                           " ⇒ ⭐ 打 G10（⛔ 其余逐字不变 ⇒ 红必须落在这一条上）",
            "mapping_empty": "§2.5.1b 首条映射的「一条可测差别」格清成「—」"
                             " ⇒ ⭐ 打 G11（用户硬要求：声明面不得留空）",
            "mapping_orphan": "§2.5.1d 删掉首条登记行（声明面仍在）"
                              " ⇒ ⭐ 打 G11（声明了但执行面没有「谁生产/谁判」= 操作意义上的隐喻层）",
            "mapping_empty_h": "§2.5.1h 里【台账列无 C-M id】那一行（工具/智能体）的「一条可测差别」清成「—」"
                               " ⇒ ⭐ 打 G11h（既无可测差别、又没有收线 id ⇒ 「无」不许白写）",
            "mapping_dangle_h": "§2.5.1h 的首个 `C-M<id>` 改成 `C-M99`（§3 里不存在）"
                                " ⇒ ⭐ 打 G11h（反自满足：那几行的合法性【就是】靠一个能解析到的收线 id）",
            "mapping_rowdrop_h": "§2.5.1h 删掉一条数据行 ⇒ 5 行塌到 4 行"
                                 " ⇒ ⭐ 打 G11h（下界是【固定】的，⛔ 塌到 1 也全绿）"
        }[args.selftest])

    arms = ARMS
    if args.selftest == "arms_excl":
        arms = [("A0", 0), ("A1", 10), ("A2", 21), ("A3", 31)]   # ← M1 原形，已知坏

    # ①/③ 的【已知坏】注入点（默认 = 算出来的设计值）
    n_seeds = N_SEEDS_DESIGN
    n_eval = N_EVAL_DESIGN
    if args.selftest == "seed_floor":
        n_seeds = 4                       # ← 已知坏：M1′ 现行写法
    if args.selftest == "eval_48":
        n_eval = N_EVAL_CURRENT           # ← 已知坏：冻结的 48 题筒
    delta_equiv = DELTA_EQUIV             # ⭐ G6 读【本局部量】（已知坏可注入），⛔ 不散读模块常量
    if args.selftest == "delta_drift":
        delta_equiv = 0.20                # ← 已知坏：等价带被放宽（= 跑后挑口径的形状）
    p_sign_floor = 2.0 ** (-n_seeds)
    mde = Z_SUM_AEFF * math.sqrt(PI_MAX / n_eval)

    # ── [ENTRY] 入口条件（⛔ 不成立 = RED，不是通过）──────────────
    need = [("sim(A3)", SIM), ("corpus_ctrl", CORPUS_CTRL),
            ("corpus_treat", CORPUS_TREAT), ("manifest", MANIFEST),
            ("a5_md(§3 收线台账)", A5_MD), ("a4_lint(空值尺)", A4_LINT)]
    missing = [n for n, p in need if not p.exists()]
    if args.selftest == "missing":
        missing.append("__forced_by_selftest__")
    say("[ENTRY] 入口件 %d 个：%s" % (len(need), ", ".join(
        "%s=%s" % (n, "OK" if p.exists() else "MISSING") for n, p in need)))
    if missing:
        say("[ENTRY] ✗ 缺 %s ⇒ 未核（⛔ 不是通过）" % ", ".join(missing))
        say("       ⚠ 磁铁侧 manifest 尚不存在 ⇒ 配置借自 ctrl8（P2.5 §1 B1，记为【借来的】）")
        if args.selftest:
            note_known_bad(args.selftest, [], 2, path="entry-condition")
        say("RESULT: ENTRY-CONDITION-FAILED (rc=2)")
        return 2

    model = load_sim()
    sim_fns = ["impulse_response", "acwr_rolling_coupled", "acwr_rolling_uncoupled",
               "acwr_ewma", "weekly_growth_flags"]
    have = [f for f in sim_fns if hasattr(model, f)]
    say("[EXEC] A3 model.py 载入：%d/%d 构造器可用 %s" % (len(have), len(sim_fns), have))
    if len(have) != len(sim_fns):
        say("[ENTRY] ✗ A3 构造器不齐 ⇒ 未核")
        if args.selftest:
            note_known_bad(args.selftest, [], 2, path="entry-constructors")
        say("RESULT: ENTRY-CONDITION-FAILED (rc=2)")
        return 2

    ctrl = read_jsonl(CORPUS_CTRL)
    treat = read_jsonl(CORPUS_TREAT)
    raw_frozen = CORPUS_TREAT.read_bytes()          # ⭐ 锚点的基准 = 【盘上的字节】，⛔ 不是解析后的对象
    term = line_term(raw_frozen)
    sha_frozen = hashlib.sha256(raw_frozen).hexdigest()
    if args.selftest == "anchor_drift":
        # 已知坏：构建器重排两行（多集不变 ⇒ G4 仍绿；解析比对自洽 ⇒ 旧 [ANCHOR] 仍绿）
        treat = list(treat)
        treat[500], treat[501] = treat[501], treat[500]
        say("[SELFTEST] ⚠ 生效：语料第 500/501 行已互换（多集逐字不变，⛔ 只有逐字节锚点能看出来）")
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    cfg = man["config"]
    G, E, B = int(cfg["grad_accum"]), int(cfg["epochs"]), int(man.get("batch", 1))
    say("[MANIFEST] config=%s epochs=%d grad_accum=%d batch=%d n_train=%d total_opt_steps=%d"
        % (man.get("config_name"), E, G, B, man["n_train"], man["total_opt_steps"]))
    say("           ⚠ 逐字读自冻结 manifest，⛔ 本脚本不自推配置")
    say("           ⚠⚠ 【借来的】：该 manifest 属 ctrl8 臂；磁铁侧真 manifest 须在 P3 首臂训完后重读"
        "（P2.5 §1 B1 / §3 R2）")

    T_ctrl = max(1, (man["n_train"] * E) // G)
    chk = (T_ctrl == int(man["total_opt_steps"]))
    say("[CHECK] T == (n_train*epochs)//grad_accum : %d == %d  %s   [denominator 1/1]"
        % (T_ctrl, man["total_opt_steps"], "OK" if chk else "MISMATCH"))
    say("        ⚠ steps 是【推导】非实测：:203-207 有超长丢弃、:233 末段不足也 step ⇒ 真值须重读（B2）")

    fam0 = lenses()[0][1]
    w_ctrl, w_treat = load_series(ctrl, fam0, G, E), load_series(treat, fam0, G, E)
    for nm, w in (("mix71(ctrl8)", w_ctrl), ("magnet(filed)", w_treat)):
        c, a, t = tsb_of(model, w)
        say("[REF] %-14s steps=%3d w_mean=%.3f CTL=%7.4f ATL=%8.4f TSB=%+8.4f  %s"
            % (nm, len(w), sum(w) / len(w), c, a, t, "NEG" if t < 0 else "POS"))

    n_block = 341          # v2 末块（= v2 META 的 n_new_magnet；v1 为 324）—— 见本件 docstring 的 ⭐ 订正行
    block, head = treat[-n_block:], treat[:-n_block]
    blk_targets = sum(1 for r in block if tool_of(r) in TARGET_TOOLS)
    say("[FAMILY] 文件 %d 行 = head %d + 末块 %d（末块内目标行 %d）"
        % (len(treat), len(head), n_block, blk_targets))
    l0_rows = build_perm(head, block, 0, G)
    same0_parsed = (l0_rows == treat)         # ⚠ 恒真（拿构造比它自己的输入）⇒ ⛔ 只作记录，不构成证据
    same0_bytes = (serialize_rows(l0_rows, term) == raw_frozen)   # ⭐ 真锚点：与【盘上的冻结字节】比
    say("[ANCHOR] build(L=0) 与冻结件（逐字节 · 基准 = 盘上字节）：%s"
        % ("OK" if same0_bytes else "MISMATCH"))
    say("         重建 %d B sha256=%s… ; 冻结 %d B sha256=%s… ; 换行符=%r"
        % (len(serialize_rows(l0_rows, term)), hashlib.sha256(serialize_rows(l0_rows, term)).hexdigest()[:12],
           len(raw_frozen), sha_frozen[:12], term))
    say("         ⚠ 记录（⛔ 不作锚点）：解析比对 build(L=0)==treat = %s —— 该式【恒真】"
        "（head+block 按构造即 treat ⇒ 拿构造比自己的输入），喂靶已证其在重排后仍绿"
        % ("True" if same0_parsed else "False"))

    # ── 自由扫描（只用来定 argmax；臂集由裁决定，⛔ 不由扫描定）────
    lmax = len(head) // G
    lens_list = lenses()
    if args.selftest == "uniform":
        say("[SELFTEST] ⚠ 生效：四镜载荷被强制为恒 1（⚠ [REF] 两行仍按真口径，⛔ 未被扰动）")
        lens_list = [(n, (lambda r: True), lrw) for n, _, lrw in lens_list]

    sweep: Dict[str, Dict[int, float]] = {}
    argmax: Dict[str, int] = {}
    for lname, lfam, lrw in lens_list:
        curve: Dict[int, float] = {}
        f = lr_mult(len(treat) * E // G, max(1, int(0.03 * (len(treat) * E // G))))
        for L in range(0, lmax + 1):
            rows = build_perm(head, block, L, G)
            if rows is None:
                continue
            w = load_series(rows, lfam, G, E)
            if lrw:
                w = [x * f(i) for i, x in enumerate(w)]
            curve[L] = tsb_of(model, w)[2]
        sweep[lname] = curve
        argmax[lname] = max(curve, key=lambda k: curve[k])
        say("[SWEEP] lens=%-11s candidates=%d L in 0..%d ; argmax L*=%d (%d rows) TSB*=%+.4f ; TSB(L=0)=%+.4f"
            % (lname, len(curve), lmax, argmax[lname], argmax[lname] * G,
               curve[argmax[lname]], curve[0]))

    # ── 四臂（裁决定的臂集，⛔ 不由 argmax 取）──────────────────
    arm_L = [L for _, L in arms]
    tsb_by_lens: Dict[str, List[float]] = {}
    for lname, lfam, lrw in lens_list:
        vals = []
        for _, L in arms:
            Lx = 0 if args.selftest == "identity" else L
            w = load_series(build_perm(head, block, Lx, G), lfam, G, E)
            if lrw:
                f = lr_mult(len(w), max(1, int(0.03 * len(w))))
                w = [x * f(i) for i, x in enumerate(w)]
            vals.append(tsb_of(model, w)[2])
        tsb_by_lens[lname] = vals
        peak = arms[max(range(len(vals)), key=lambda i: vals[i])]
        say("[ARMS] lens=%-11s %s | 峰=%s(L=%d)"
            % (lname, "  ".join("%s(L=%d)=%+.4f" % (a[0], a[1], v) for a, v in zip(arms, vals)),
               peak[0], peak[1]))

    # ── 预注册 contrast（由主镜的预测形状定，⛔ 不含任何运行输出）──
    cvec = trend_contrast(tsb_by_lens[PRIMARY_LENS])
    say("[CONTRAST] 主镜=%s ⇒ c(L) = %s   (Σc=%.1e, ‖c‖=1 ⇒ ⊥ flat)"
        % (PRIMARY_LENS, " ".join("%s:%+.3f" % (a[0], cv) for a, cv in zip(arms, cvec or [])),
           sum(cvec) if cvec else float("nan")))
    pred_contrast = {}
    for lname in ("plain",) + SENSITIVITY_LENSES:
        if cvec is None:
            pred_contrast[lname] = None
            continue
        pred_contrast[lname] = sum(cv * v for cv, v in zip(cvec, tsb_by_lens[lname]))
    say("[CONTRAST] 预测对比值 Σc·TSB（形状 × 各镜）：%s"
        % "  ".join("%s=%s" % (k, ("%+.4f" % v) if v is not None else "n/a")
                    for k, v in pred_contrast.items()))
    pos_n = sum(1 for v in pred_contrast.values() if v is not None and v > 0)
    say("           主镜=%s ⇒ 预注册方向 = %s（sensitivity 三镜 ⛔ 不作出口，仅记录）"
        % (PRIMARY_LENS, ">0" if (pred_contrast.get(PRIMARY_LENS) or 0) > 0 else "≤0（框架在主镜下不预测向上）"))
    say("           记录：对比值符号四镜一致 = %d/4（⚠ 与 G1 无关；⛔ lrweighted 不作出口，其裕度见下）"
        % pos_n)
    say("           ⚠ 主镜预测形状是【单峰】不是单调：峰在 %s(L=%d) —— 因 L=48 是 lrweighted 的 argmax，"
        "在主镜下已过峰" % (arms[max(range(len(arms)), key=lambda i: tsb_by_lens[PRIMARY_LENS][i])][0],
                        arms[max(range(len(arms)), key=lambda i: tsb_by_lens[PRIMARY_LENS][i])][1]))

    # ── 判据闸 ─────────────────────────────────────────────────
    checks: List[Tuple[str, bool, str]] = []

    # G1 臂集覆盖【两个】候选 argmax（R3：⛔ 不排除自己的第 4 镜）
    need_L = sorted({argmax["plain"], argmax["lrweighted"]})
    cov = [L for L in need_L if L in arm_L]
    g1 = len(cov) == len(need_L)
    checks.append(("G1 臂集覆盖两个候选 argmax（plain=%d / lrweighted=%d）"
                   % (argmax["plain"], argmax["lrweighted"]), g1,
                   "臂 L=%s ; 覆盖 %d/%d" % (arm_L, len(cov), len(need_L))))

    # G2 contrast 可定义且非退化，且主镜预测方向 > 0
    if cvec is None:
        g2, g2d = False, "c 不可定义（预测形状退化）⇒ ⛔ 不是通过"
    else:
        orth = abs(sum(cvec)) < 1e-9
        unit = abs(math.sqrt(sum(x * x for x in cvec)) - 1.0) < 1e-9
        pos = (pred_contrast.get(PRIMARY_LENS) or 0) > 0
        g2 = orth and unit and pos
        g2d = ("Σc=0:%s ‖c‖=1:%s 主镜预测值=%+.4f>0:%s"
               % (orth, unit, pred_contrast[PRIMARY_LENS], pos))
    checks.append(("G2 预注册 contrast ⊥ flat 且单位化；主镜预测方向 > 0", g2, g2d + "  [denominator 3/3]"))

    # G3 判决可达 α：三条【精确置换地板】全须 < α
    #   ⚠ 种子门地板是 n 的函数（⛔ 不再是常数 1/16）⇒ 本闸随 n 变红/变绿
    g3 = (P_TREND_FLOOR < ALPHA) and (P_CLUSTER_FLOOR < ALPHA) and (p_sign_floor < ALPHA)
    checks.append(("G3 判决可达 α：trend 1/4!=%.4f · 簇 1/2^8=%.4f · %d/%d seed 1/2^%d=%.5f —— 三条地板须【全】< α=%.2f"
                   % (P_TREND_FLOOR, P_CLUSTER_FLOOR, n_seeds, n_seeds, n_seeds, p_sign_floor, ALPHA), g3,
                   "任一条 ≥ α ⇒ 那一格【结构性】够不着 α（⛔ 不是「保守」而是「判不了」） [denominator 3/3]"))

    # G4 四臂多集逐字相同（零新增行 · 零改措辞）+ id 唯一非空
    #   ⚠ 两条子句分开报：multiset_sha = 【id 集】（= 列进 V6 的旧值）；rows_sha = 【全行含 payload】
    #   ⭐ 只报 id 集的那个口径【证不了】自己声明的「零改措辞」⇒ 另立全行口径
    base_sha, base_rows = multiset_sha(treat), rows_sha(treat)
    arm_rows = [build_perm(head, block, max(L, 0), G) for _, L in arms]
    arm_ms = [multiset_sha(r) for r in arm_rows]
    arm_rs = [rows_sha(r) for r in arm_rows]
    if args.selftest == "row_added":          # ← 已知坏①：A1 臂多一行（id 多出现一次）
        arm_ms[1] = multiset_sha(list(arm_rows[1]) + [arm_rows[1][0]])
    if args.selftest == "payload_drift":      # ← 已知坏②：A1 臂第 8 行改措辞（id ⛔ 不变）
        r7 = json.loads(json.dumps(arm_rows[1][7]))       # 深拷贝（⛔ 不碰 treat 的共享对象）
        r7["input"] = "__payload_drift__"
        arm_rs[1] = rows_sha(list(arm_rows[1][:7]) + [r7] + list(arm_rows[1][8:]))
    ids = [r.get("id") for r in treat]
    if args.selftest == "id_dup":             # ← 已知坏③：id 撞号（⚠ 必须是【改写】不是【前置】：
        ids = list(ids)                       #     [ids[0]] + ids[1:] 与原表逐字相同 ⇒ 恒绿的假喂靶）
        ids[1] = ids[0]
    ms_ok = all(s == base_sha for s in arm_ms)
    rs_ok = all(s == base_rows for s in arm_rs)
    id_ok = (len(set(ids)) == len(ids)) and (None not in ids)
    g4 = ms_ok and rs_ok and id_ok
    checks.append(("G4 四臂多集逐字相同（零新增行·零改措辞）+ id 唯一非空", g4,
                   "multiset_sha(id 集)=%s(%s) ; rows_sha(全行)=%s(%s) ; ids=%d uniq=%d null=%d"
                   "  [denominator 4+4+3]"
                   % (base_sha[:12], "4/4 臂一致" if ms_ok else "★乱",
                      base_rows[:12], "4/4 臂一致" if rs_ok else "★乱",
                      len(ids), len(set(ids)), ids.count(None))))

    # G5 锚点（⭐ 逐字节 vs 盘上字节；⛔ 不再用恒真的 `build(L=0)==treat`）
    checks.append(("G5 构造在 L=0 处逐字节还原冻结件（基准 = 盘上字节）", bool(same0_bytes),
                   "serialize(build(L=0))==frozen_bytes ; %d B sha256=%s…  [denominator 2/2]"
                   % (len(raw_frozen), sha_frozen[:12])))

    # G6 δ 在设计时钉死且与效应阈值同幅对称（⛔ 跑后不许再挑）
    g6 = (delta_equiv == DELTA_EFFECT) and (delta_equiv > 0)
    checks.append(("G6 等价带 δ 钉死 = 效应阈值（同幅对称）", g6,
                   "δ_equiv=%.2f == δ_effect=%.2f ; band=[-δ,+δ]  [denominator 3/3]"
                   % (delta_equiv, DELTA_EFFECT)))

    # G7 ① seed 数：由【这道闸自己的多重性】算出，⛔ 不是猜的（用户 2026-10-16 裁定 ①）
    g7 = ((n_seeds >= N_SEEDS_SOLVED) and (n_seeds >= N_SEEDS_PRECEDENT)
          and (p_sign_floor <= ALPHA_EFF))
    checks.append(("G7 ①seed 数 = 【算出来】的（m=%d 出口 ⇒ n0=%d；取 max(5,n0)=%d；设计 n=%d）"
                   % (M_EXITS, N_SEEDS_SOLVED, N_SEEDS_DESIGN, n_seeds), g7,
                   "α_eff=α/m=%.4f ; 2^-%d=%.5f ≤ α_eff:%s ; n≥5（用户 10-14 丙）:%s ; "
                   "⭐自证 m=1⇒n0=%d（= 丙裁定逐字）  [denominator 5/5]"
                   % (ALPHA_EFF, n_seeds, p_sign_floor, p_sign_floor <= ALPHA_EFF,
                      n_seeds >= N_SEEDS_PRECEDENT, n_seeds_min(1))))

    # G8 ③ 评测集规模：MDE(N; π≤π_max) ≤ δ
    # ⭐ 2026-10-17 用户裁决 item 12：**理由文本订正** —— δ 约束的是【次出口 / OT / LOSE−Δ】三支，
    #   ⛔ 不是主出口（主出口是趋势检验 p<α，**没有 δ**）。闸的判定与阈值 ⛔ 一个都没动（仍 N=240）。
    g8 = (mde <= DELTA_EFFECT)
    checks.append(("G8 ③评测集 N=%d 能分辨 δ=%.2f（MDE=%.4f ≤ δ）" % (n_eval, DELTA_EFFECT, mde), g8,
                   "δ=%.2f 约束的是【次出口 Δ(A3−A0) / OT 等价 / LOSE−Δ】三支（⛔ 非主出口的趋势检验）; "
                   "MDE=(z_{1-α_eff}+z_{0.8})·sqrt(π_max/N)=%.5f·sqrt(%.4f/%d)=%.4f ; "
                   "需要 N ≥ %d（= ceil(z_sum²·π_max/δ²) = %.1f·π_max，⭐ z_sum²/δ² 已折进该系数）  [denominator 4/4]"
                   % (DELTA_EFFECT, Z_SUM_AEFF, PI_MAX, n_eval, mde, N_EVAL_NEEDED,
                      MDE_K / (DELTA_EFFECT ** 2))))

    # ── G9 §3 收线台账：每一行都须有非空「复活条件」（用户 2026-10-17 点名）──
    ledger_text = A5_MD.read_text(encoding="utf-8")
    A4 = load_a4()
    if args.selftest == "revival_empty":
        ledger_text = _mangle_revival(ledger_text, "C-M2")
        say("[SELFTEST] ⚠ 生效：§3 表里 C-M2 行的「复活条件」已清成「—」（⛔ 其余逐字不变）")
    hdrs9, rows9 = ledger_revival(ledger_text, A4)
    if not hdrs9:
        g9, g9d = False, "[分母] 行数=0 · ⛔ §3「收线台账」表未找到（或该节被改名）⇒ 未核（⛔ 不是通过）"
    else:
        has_col = all(any(REVIVAL_COL_NAME in c for c in h) for h in hdrs9)
        miss9 = [rid for _l, rid, v in rows9 if A4.is_empty(v)]
        g9 = bool(has_col) and len(rows9) >= LEDGER_MIN_ROWS and not miss9
        g9d = ("[分母] 行数=%d（下界 %d）· 表头 %d 张=%s · 「复活条件」列=%s · 缺该格的收线行=%s"
               % (len(rows9), LEDGER_MIN_ROWS, len(hdrs9), hdrs9[0], "有" if has_col else "⛔无",
                  (",".join(miss9) if miss9 else "无")))
        if not has_col:
            g9d += " ; ⚠ 表里根本没有「复活条件」列 ⇒ 照 A4 同款：宁可判「缺」红出来，⛔ 不静默读别格"
    checks.append(("G9 §3 收线台账 %d 行，每行须有非空「复活条件」" % len(rows9), g9, g9d))

    # ── G9b 同一条义务接到 `A2-DOMAINS` 的判否行（2026-10-17；A1 的半边由 `a1_prior_audit.py` 自管）──
    a2_text = A2_DOMAINS_MD.read_text(encoding="utf-8") if A2_DOMAINS_MD.exists() else ""
    if args.selftest == "a2_revival_drop":
        a2_text = _mangle_a2_revival(a2_text)
        say("[SELFTEST] ⚠ 生效：A2-DOMAINS §4.4 的「复活条件」已抹成「〈已抹〉」（⛔ 其余逐字不变）")
    a2rows = a2_closed_rows(a2_text, A4)
    miss9b = [rid for _l, rid, blk in a2rows if "复活条件" not in blk]
    g9b = bool(a2rows) and not miss9b
    checks.append(("G9b A2-DOMAINS §4.4 判否行（`处置`含「收线」）%d 行，每行须带「复活条件」" % len(a2rows), g9b,
                   ("[分母] 表=%s · 行数=%d（下界 1）· 缺「复活条件」的行=%s · "
                    "⚠ 0 行 ⇒ 红（表未找到/表头改名/全被重开都得显式改本闸，⛔ 不许静默降到 0 行）")
                   % (A2_DOMAINS_MD.name, len(a2rows), (",".join(miss9b) if miss9b else "无"))))

    # ── G10 §2.5.1c：GOAL §0.3 自列的 16 面【逐面都在表里】（⭐ 修 §2.5.1 的【分母错配】）──
    g10_text = ledger_text
    if args.selftest == "goal03_drop":
        g10_text = _mangle_goal03(ledger_text, "多模态")
        say("[SELFTEST] ⚠ 生效：§2.5.1c 里「多模态」那一行已删除（⛔ 其余逐字不变）")
    got10 = goal03_faces(g10_text, A4)
    miss10 = [f for f in GOAL03_FACES if f not in got10]
    extra10 = [c for c in got10 if c not in GOAL03_FACES]
    g10 = bool(got10) and (not miss10) and (not extra10)
    checks.append(("G10 §2.5.1c 逐面覆盖 GOAL §0.3 自列 %d 面（按名 · ⛔ 双向）" % len(GOAL03_FACES), g10,
                   "[分母] 表内=%d · 应有=%d · 缺=%s · 多=%s（⛔ 删一面红 · 凭空多一面也红）"
                   % (len(got10), len(GOAL03_FACES),
                      (",".join(miss10) if miss10 else "无"),
                      (",".join(extra10) if extra10 else "无"))))

    # ── G11 §2.5.1b/§2.5.1d：用户硬要求「每条映射须声明禁止什么 + 强制作出可测差别」的【自动承载】──
    #    ⚠ 此前这条要求只有散文（§2.5.1b 的声明面 + §2.5.1d 的执行面），**没有任何东西能让它退化时变红**。
    #    判据三合一（⛔ 缺一不可）：① b 每条都填了「禁止什么」与「可测差别」；② d 每条都填了「谁在生产 / 谁在判它」；
    #    ③ b 的每条映射在 d 里**都有登记** —— 否则「声明了但没有任何东西能算出它」= 操作意义上的隐喻层
    #       （口径逐字来自 §2.5.1d 自己：「一条不在任何自动通路上的断言 = 不存在」）。
    g11_text = ledger_text
    if args.selftest == "mapping_empty":
        g11_text = _mangle_mapping(g11_text, MAPPING_B_HEAD, "mapping_empty")
        say("[SELFTEST] ⚠ 生效：§2.5.1b 首条数据行的「一条可测差别」已清成「—」（⛔ 其余逐字不变）")
    if args.selftest == "mapping_orphan":
        g11_text = _mangle_mapping(g11_text, MAPPING_D_HEAD, "mapping_orphan")
        say("[SELFTEST] ⚠ 生效：§2.5.1d 的首条登记行已删除（⛔ 其余逐字不变）")
    if args.selftest == "mapping_empty_h":
        g11_text = _mangle_h(g11_text, "mapping_empty_h")
        say("[SELFTEST] ⚠ 生效：§2.5.1h 里【台账列无 C-M id】那一行的「一条可测差别」已清成「—」"
            "（⛔ 其余逐字不变）")
    if args.selftest == "mapping_dangle_h":
        g11_text = _mangle_h(g11_text, "mapping_dangle_h")
        say("[SELFTEST] ⚠ 生效：§2.5.1h 的首个 `C-M<id>` 已改成 `C-M99`（§3 里不存在）（⛔ 其余逐字不变）")
    if args.selftest == "mapping_rowdrop_h":
        g11_text = _mangle_h(g11_text, "mapping_rowdrop_h")
        say("[SELFTEST] ⚠ 生效：§2.5.1h 已删掉一条数据行（表塌到下界以下）（⛔ 其余逐字不变）")
    hb11, rb11 = mapping_rows(g11_text, A4, MAPPING_B_HEAD)
    hd11, rd11 = mapping_rows(g11_text, A4, MAPPING_D_HEAD)

    def _blank(rows, hdrs, col):
        idx = _col_idx(hdrs, col)
        if not rows:
            return []
        if idx is None:
            return ["⛔表头无「%s」列" % col]
        return [k for _l, k, c in rows if idx >= len(c) or A4.is_empty(c[idx])]

    b_blank = _blank(rb11, hb11, MAPPING_FORBID_COL) + _blank(rb11, hb11, MAPPING_DIFF_COL)
    d_blank = _blank(rd11, hd11, MAPPING_PROD_COL) + _blank(rd11, hd11, MAPPING_JUDGE_COL)
    keys_b = [k for _l, k, _c in rb11]
    keys_d = {k for _l, k, _c in rd11}
    orphan11 = [k for k in keys_b if k not in keys_d]
    g11 = (len(rb11) >= MAPPING_MIN_ROWS and len(rd11) >= MAPPING_MIN_ROWS
           and not b_blank and not d_blank and not orphan11)
    checks.append(("G11 §2.5.1b/§2.5.1d：每条映射须有「禁止什么 + 可测差别」，且在执行面有「谁生产/谁判」登记",
                   g11,
                   "[分母] 声明面 %d 行 · 执行面 %d 行（下界 %d）· 空格=%s · 执行面缺登记=%s"
                   % (len(rb11), len(rd11), MAPPING_MIN_ROWS,
                      (",".join(b_blank + d_blank) if (b_blank or d_blank) else "无"),
                      (",".join(orphan11) if orphan11 else "无"))))

    # ── G11h §2.5.1h：`GOAL §0.3` 的 16 面【之外】的面（⭐ 2026-10-17 晚新补 · 第二个分母）──
    #    判据四合一（⛔ 缺一不可）：① 行数 ≥ 下界（`§0.3` 之外的固定面清单）；② 每行「禁止什么」非空；
    #    ③ 「说没有」的行（无可测差别 / 无生产者）**必须挂一个在 §3 能解析到的 `C-M<id>`**
    #       —— ⚠ 这是本闸的反自满足核心：`⛔ 无` 这三个字本身**不算声明**，它只有在【已收线 + 写明复活条件】时才算；
    #    ④ 本表不得混进 `§0.3` 的 16 面（两个分母**不可相加**，混进来就是双重计数）。
    hh11, rh11 = mapping_rows(g11_text, A4, MAPPING_H_HEAD)
    h_di = _col_idx(hh11, MAPPING_DIFF_COL)
    h_pi = _col_idx(hh11, MAPPING_PROD_COL)
    h_li = _col_idx(hh11, MAPPING_LEDGER_COL)
    ledger_ids = {rid for _l, rid, _v in rows9}

    def _hcell(c, idx):
        return c[idx] if (idx is not None and idx < len(c)) else ""

    h_forbid_blank = _blank(rh11, hh11, MAPPING_FORBID_COL)
    h_unclosed, h_dangling = [], []
    for _l, k, c in rh11:
        ids = _H_ID_RE.findall(_hcell(c, h_li))
        if (_says_none(_hcell(c, h_di), A4) or _says_none(_hcell(c, h_pi), A4)) and not ids:
            h_unclosed.append(k)
        h_dangling += ["%s→%s" % (k, i) for i in ids if i not in ledger_ids]
    h_overlap = [k for _l, k, _c in rh11 for f in GOAL03_FACES if f in k]
    g11h = (len(rh11) >= MAPPING_H_MIN_ROWS and not h_forbid_blank
            and not h_unclosed and not h_dangling and not h_overlap)
    checks.append(("G11h §2.5.1h：`§0.3` 16 面【之外】的面须逐条声明「禁止什么」，"
                   "且「无可测差别/无生产者」的行必须挂一个可解析的收线 id",
                   g11h,
                   "[分母] 表内 %d 行（下界 %d）· 「禁止什么」空格=%s · 未收线=%s · 悬空 id=%s · 撞 16 面=%s"
                   % (len(rh11), MAPPING_H_MIN_ROWS,
                      (",".join(h_forbid_blank) if h_forbid_blank else "无"),
                      (",".join(h_unclosed) if h_unclosed else "无"),
                      (",".join(h_dangling) if h_dangling else "无"),
                      (",".join(h_overlap) if h_overlap else "无"))))

    rc = 0
    for name, ok, detail in checks:
        say("[GATE] %s : %s" % (name, "PASS" if ok else "FAIL"))
        say("       %s" % detail)
        if not ok:
            rc = 1
    red_gates = [name.split()[0] for name, ok, _ in checks if not ok]
    if args.selftest:
        note_known_bad(args.selftest, red_gates, rc)

    # ── ACWR 四算法（维数无关；None 显式计数，⛔ 不静默丢）────────
    n_none = 0
    for anm, w in (("magnet", w_treat), ("mix71", w_ctrl)):
        cell = [getattr(model, fn)(w, 7, 28)[-1] for fn in
                ("acwr_rolling_coupled", "acwr_rolling_uncoupled")]
        cell.append(model.acwr_ewma(w, 7, 28)[-1])
        cell.append(sum(model.weekly_growth_flags(w, 0.30)[-28:]) / 28.0)
        n_none += sum(1 for v in cell if v is None)
        say("[ACWR] %-7s %s" % (anm, " ".join(
            "%s=%-8s" % (n, ("%.4f" % v) if isinstance(v, float) else "None") for n, v in
            zip(("coupled", "uncoupled", "ewma", "weekly_growth_rate"), cell))))
    say("       None 格 = %d / 8（None = 该窗口慢性载荷为 0 ⇒ ACWR 无定义，计入分母）" % n_none)

    # ── 判决表（M1′）──────────────────────────────────────────
    say("[MEASURABLE] hard_ruler_v1 轴 sub_axis=magnet_collq：**现况** n=%d 题 / %d 个申万一级簇"
        % (N_EVAL_CURRENT, N_CLUSTERS))
    say("             簇校正 = %d 簇符号翻转精确置换（地板 1/2^%d=%.5f）"
        % (N_CLUSTERS, N_CLUSTERS, P_CLUSTER_FLOOR))
    say("             ⚠ 功效受限于【簇数】不是题数（附则 A1 §5.1 逐字）⇒ **设计** N=%d 题 / ≥%d 簇"
        % (n_eval, N_CLUSTERS_DESIGN))
    say("[EXIT-主·唯一] 主镜 plain 的 trend（flat vs f(L)）= Σc·score 达 α")
    say("               ∧ 簇校正 p<0.05 ∧ %d/%d seed 同向（R4 预注册为稳健性门）" % (n_seeds, n_seeds))
    say("               ⚠ R4 的理由已随 n 变：n=4 地板 1/16=0.0625>α【结构上够不着】；n=%d 地板 "
        "1/2^%d=%.5f<α ⇒ 该门现在【可达 α】" % (n_seeds, n_seeds, p_sign_floor))
    say("                 ⛔ 但降级是【预注册的选择】，不随地板翻转（改它 = 事后挑口径）")
    say("                 ⚠ 若要把该门提升为显著性载体 ⇒ m: %d→%d ⇒ n≥%d（= 设计值 ⇒ 提升不追加 seed）"
        % (M_EXITS, M_EXITS + 1, n_seeds_min(M_EXITS + 1)))
    say("[EXIT-次·记录] Δ(A3−A0) = Δ(L48−L0) ≥ %+.2f（⭐【继承】冻结预注册 §3，⛔ 非本框架推导）"
        % DELTA_EFFECT)
    say("               · 观测的剂量-反应复现主镜【单峰】形状（峰在 A2=L31）—— ⛔ 不再写「阶梯严格单调」：")
    say("                 L=48 是 lrweighted 的 argmax，在主镜（plain）下已过峰 ⇒ 单调在四臂上本来就【不成立】")
    say("[EXIT-OT]     |Δ| ≤ δ=%.2f ∧ 簇校正等价 p<α ⇒ **OT 层胜**（δ 设计时钉死，⛔ 跑后不许再挑）"
        % delta_equiv)
    say("              ⛔ p>0.05 只写「不显著」，⛔ 不许写成 OT 胜")
    say("[LOSE]        Δ ≤ %+.2f，或**严格反序 ∧ 6/6 seed 同向**（幅度门仅记录）⇒ LOSE；其余 = UNRESOLVED"
        % (-DELTA_EFFECT))
    say("[NULL]        内容-only 理论对四臂的预测量 = 0（同一多集、零新增行）")
    say("[DENOM] lens=%d(主=%s,sens=%d) arms=%d(L=%s) adjacent_pairs=%d sweep_candidates=%d "
        "artifacts=%d sim_fns=%d acwr_algorithms=%d acwr_cells=%d eval_N=%d(现况%d) "
        "clusters=%d(设计%d) seeds=%d(解出%d) m_exits=%d alpha_eff=%.4f axes=9 "
        "p_trend_floor=%.4f p_sign_floor=%.5f mde=%.4f(delta=%.2f,pi_max=%.4f) frozen_bytes=%d frozen_sha=%s"
        % (len(lens_list), PRIMARY_LENS, len(SENSITIVITY_LENSES), len(arms), arm_L,
           len(arms) - 1, len(sweep[PRIMARY_LENS]), len(need), len(sim_fns), 4, 8,
           n_eval, N_EVAL_CURRENT, N_CLUSTERS, N_CLUSTERS_DESIGN,
           n_seeds, N_SEEDS_SOLVED, M_EXITS, ALPHA_EFF,
           P_TREND_FLOOR, p_sign_floor, mde, DELTA_EFFECT, PI_MAX,
           len(raw_frozen), sha_frozen[:12]))

    if args.selftest:
        say("[SELFTEST] 判定：%s"
            % ("红 ✓（已知坏被拦下 —— 满足准则 10）" if rc != 0 else
               "★ 绿 ✗✗ —— 已知坏竟然通过了，本判据是【恒真】的，必须重做"))
    say("RESULT: %s (rc=%d)" % ("INSTANTIATED" if rc == 0 else "GATE-FAILED", rc))
    return rc


def main() -> int:
    ap = argparse.ArgumentParser(description="A5 LLM instantiation M1' (read-only)")
    ap.add_argument("--selftest",
                    choices=list(SELFTEST_MODES) + ["all"],
                    default=None)
    args = ap.parse_args()
    if args.selftest != "all":
        return run_case(args)
    rcs = []
    RECORD.clear()
    for mode in SELFTEST_MODES:
        say("")
        rcs.append(run_case(argparse.Namespace(selftest=mode)))
    # ⭐ 声明（KNOWN_BAD）↔ 实测（RECORD）逐条回对 —— 未复现的配对 = 打红本行
    unreal = [(g, m) for g, modes in sorted(KNOWN_BAD.items()) for m in modes
              if not any(mo == m and g in reds for mo, reds, _ in RECORD)]
    say("")
    for g in sorted(KNOWN_BAD):
        modes = KNOWN_BAD[g]
        hit = [m for m in modes if any(mo == m and g in reds for mo, reds, _ in RECORD)]
        say("[KNOWN_BAD-FIELD] gate=%s known_bad_tested=%s reddened=%s fed_by=%s"
            % (g, "true" if modes else "false", "true" if hit else "false",
               ",".join(modes) if modes else "-"))
    say("[KNOWN_BAD-FIELD] gate=ENTRY known_bad_tested=true reddened=%s fed_by=%s"
        % ("true" if any(mo in KNOWN_BAD_ENTRY and rc != 0 for mo, _, rc in RECORD) else "false",
           ",".join(KNOWN_BAD_ENTRY)))
    no_bad = [g for g in sorted(KNOWN_BAD) if not KNOWN_BAD[g]]
    say("[KNOWN_BAD-COVERAGE] 闸 %d 个 · 声明配对 %d 条（另 %d 条只喂入口）· 实测红掉的闸 = %d 个 %s"
        % (len(KNOWN_BAD), sum(len(v) for v in KNOWN_BAD.values()), len(KNOWN_BAD_ENTRY),
           len({g for _, reds, _ in RECORD for g in reds}), sorted({g for _, reds, _ in RECORD for g in reds})))
    #   ⚠ ok 必须同时否掉【空声明】（无已知坏的闸）—— 否则把某闸的声明清空就恒绿（= 准入即通过）
    ok = all(r != 0 for r in rcs) and not unreal and not no_bad
    why = ([] + (["无已知坏的闸 %s" % no_bad] if no_bad else [])
              + (["声明未复现 %s" % unreal] if unreal else [])
              + (["有假绿 %s" % rcs] if not all(r != 0 for r in rcs) else []))
    say("[KNOWN_BAD-VERDICT] %s" % ("绿 —— 每个闸都有【真的把它打红】的已知坏"
                                    if ok else "★红：" + " · ".join(why)))
    say("[SELFTEST-ALL] %d 个已知坏的 rc = %s ⇒ %s"
        % (len(rcs), rcs, "全部变红 ✓（满足准则 10）" if ok else "★ 有假绿 / 声明未复现 ✗✗"))
    say("RESULT: %s (rc=%d)" % ("SELFTEST-OK" if ok else "SELFTEST-HAS-FALSE-GREEN", 0 if ok else 1))
    return 0 if ok else 1


if __name__ == "__main__":
    if _sys.platform == "win32":
        try:
            _sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    _sys.exit(main())
