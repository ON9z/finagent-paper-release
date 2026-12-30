"""
model_coach.py -- 教练 / 组织 (D15) 的**名字普查**与**算子**。

归属：docs/marathon/ext/coach/**（B10）。⛔ 本目录**不写** docs/marathon/sim/**。
依赖：**只 import、只读复用** A3 的 `docs/marathon/sim/model.py`（`import model as M`）。
      本文件里每个算子最终都落到 M 的某个函数上（`impulse_response` / `block_then_taper`）；
      **本文件不复制 A3 的方程**。

── 本域存在的理由（B10 的任务）──────────────────────────────────────
正面回答：**本域有没有「教练能事前下决定」的控制量？**
判据逐字取自 `docs/marathon/A2-ontology-units.md:144`：
    「**控制量 = 「教练/运动员能在事前下决定」的量**。
      ⛔ 控制量与状态量的区别不是「谁重要」，是**谁在决策者的手里**。」
⇒ 本文件把这个判据落成**两个字段**（`kind` 与 `src_kind`），并让 `facts_coach.py` 里的
  `K11` 变成一条**会红的断言**：关系簇里的名字**不许**被标成 CTRL。

── 结论（先写在这里，逐条证据见 README §4）────────────────────────
* **关系簇（CART-Q 的 3Cs）**：⛔ **不是**控制量。CART-Q 自己逐字声明是
  "a **self-report** instrument"（doi:10.1111/j.1600-0838.2003.00338.x）⇒ 它量的是
  **自评潜变量**，教练**下不了**「closeness=7」这个决定。⇒ 全簇 `kind=OBS`。
* **行为「风格」面**（自主支持 / 控制型 / 动机气候）：⛔ **不是**控制量 ——
  文献里的可测值是**知觉到的**气候（EDMCQ-C / PMCSQ-2，运动员填答）⇒ `OBS`。
  ⭐ 而**唯一的控制量是【剂量】**：`n_ws`(工作坊次数) · `t_ws`(小时) · `t_contact`(接触时长)。
* **组织/训练营簇**：✅ **是**控制量，且**带一手定量锚**：`rho_sup`(教练:运动员比) 与
  `T_camp`(营期天数)。见 README §4。

── 两条**结构性**事实（不是修辞）────────────────────────────────────
1. `op_fidelity` 只改**有效**负荷，⛔ **不改处方负荷** ⇒ 它**结构上**对「处方量/出勤」是恒等的
   （那条恒等式的**内容**是**否定**的：任何**会**动处方量的通道，都会在源研究里表现成
   一个量差，而源研究**明确报告没有**）。
2. 报告者轴（coach vs athlete）有 **非零偏置 + 零耦合**：⇒ 教练**改不动**
   运动员侧的那个测量值。这两半各自有一手出处（`K5` / `K6`）。
"""
from __future__ import annotations

import dataclasses
import os
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# READ-ONLY reuse of A3's simulator.  Nothing under sim/ is written here.
# ----------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.normpath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M  # noqa: E402  (A3, read-only)


# ======================================================================
# 0. 名字普查（准则 24）—— 进任何域之前先**列出它的名字**
# ======================================================================
# 判据：grep 只在你猜对了词时有效。故本表是**先列的清单**，不是搜出来的。
#
# kind 四值（判据 = A2-ontology-units.md:144）：
#   CTRL  控制量 —— 教练/组织**能在事前下决定**的量
#   OBS   观测量 —— 只能**测**的量（含**自评潜变量**：问卷得到的值）
#   STATE 状态量
#   DERIV 派生量
# src_kind 三值（⭐ 这一栏是 `K11` 的喂靶面，⛔ 不是注释）：
#   DECISION    —— 该名字的定义源头就是一个**决定**（教练/组织下的）
#   SELF_REPORT —— 该名字的定义源头是一个**自评问卷**（⇒ 只能是 OBS）
#   INSTRUMENT  —— 该名字是一个**仪器/结构**属性（⛔ 既不是决定也不是测量）
# proxy_of / err_mode：非空 ⇒ 它**代理**别的东西，必须写明**往哪个方向骗你**。
@dataclass(frozen=True)
class V:
    sym: str
    cn: str
    unit: str
    kind: str
    group: str
    src_kind: str
    protocol: str
    src: str = ""
    proxy_of: str = ""
    err_mode: str = ""


COACH_VOCAB: Tuple[V, ...] = (
    # ================= A. 教练-运动员关系（CART-Q 的 3Cs）=================
    # ⭐ 全簇 OBS：CART-Q 逐字是 "a self-report instrument"
    V("CARTQ_close", "亲密性(Closeness/情感)", "1-7", "OBS", "A关系", "SELF_REPORT",
      "CART-Q 直接版·运动员填答：对教练的情感亲近自评",
      "doi:10.1111/j.1600-0838.2003.00338.x",
      proxy_of="REL_quality",
      err_mode="自评受**当下情绪**与前一次互动影响；教练意图**不进入**该读数"),
    V("CARTQ_commit", "承诺(Commitment/认知)", "1-7", "OBS", "A关系", "SELF_REPORT",
      "CART-Q 直接版·运动员填答：对关系长期投入的自评",
      "doi:10.1111/j.1600-0838.2003.00338.x",
      proxy_of="REL_quality", err_mode="与**留队行为**（客观）相关弱；换帅期系统性跳变"),
    V("CARTQ_compl", "互补性(Complementarity/行为)", "1-7", "OBS", "A关系", "SELF_REPORT",
      "CART-Q 直接版·运动员填答：与教练配合效率的自评",
      "doi:10.1111/j.1600-0838.2003.00338.x",
      proxy_of="REL_quality", err_mode="⭐ 它是**行为**维，却是**自评**得到 —— 行为与自评之间无一致性保证"),
    V("CARTQ_direct", "关系(直接视角)", "1-7", "OBS", "A关系", "SELF_REPORT",
      "CART-Q direct 版：填答者**自己**怎么看这段关系"),
    V("CARTQ_meta", "关系(元视角)", "1-7", "OBS", "A关系", "SELF_REPORT",
      "CART-Q meta 版：填答者**以为对方**怎么看这段关系",
      "doi:10.3390/ijerph17103487"),
    V("CO_ORIENT", "共向性(Co-orientation)", "1-7", "OBS", "A关系", "SELF_REPORT",
      "direct 与 meta 两个版本的配对读数（不是新测量，是**配对结构**）"),
    V("REL_gap_abs", "视角差 |direct-meta|", "1-7", "DERIV", "A关系", "INSTRUMENT",
      "由 direct 与 meta 相减派生；⚠ 见 err_mode",
      "doi:10.3389/fspor.2026.1902953",
      proxy_of="REL_alignment",
      err_mode="⭐ 源研究**自己**逐字说该差「无法区分 self-verification / self-enhancement / "
               "结构性角色偏好」⇒ **双向**，方向不可判"),
    V("REL_reciprocity", "关系互惠性", "1", "OBS", "A关系", "SELF_REPORT",
      "教练侧与运动员侧读数的互惠（交叉滞后 SEM 的系数）",
      "doi:10.3390/sports9080116", err_mode="教练侧与运动员侧**不重合**（见 K6）"),
    V("PSYCH_SAFETY", "心理安全", "1-7", "OBS", "A关系", "SELF_REPORT",
      "自评量表（如 SPSI 类）", err_mode="与其他自评变量共线；区分效度依赖样本"),
    V("REL_reporter", "报告者身份", "1", "DERIV", "A关系", "INSTRUMENT",
      "⭐ **结构性轴**：同一个构念被【谁】报告（教练 / 运动员）—— 它不是尺度，是**下标**",
      "doi:10.3389/fpsyg.2017.00109",
      err_mode="⛔ 把两个报告者的读数当同一个量 ⇒ 系统性偏差（见 K5）"),
    V("REL_n_item", "量表的题项数", "1", "DERIV", "A关系", "INSTRUMENT",
      "仪器的结构属性（CART-Q 的题项数按版本而变）",
      "⚠ 本轮**未取到**逐版本题项数的**一手**字面 ⇒ 记未核，⛔ 不写具体数"),

    # ================= B. 教练行为 =================
    V("CLIMATE_intent", "教练声明的气候意图", "1", "CTRL", "B行为", "DECISION",
      "教练**事前选定**的训练气候目标（掌握导向 / 成绩导向）—— ⭐ 这是本簇**唯一**的控制量",
      err_mode="⛔⛔ 它**不决定**被测量的气候（见 K5/K6）—— 这正是本域的核心障碍"),
    V("EDMCQ_emp", "赋能型气候(知觉)", "1-7", "OBS", "B行为", "SELF_REPORT",
      "EDMCQ-C【运动员填答】的 empowering 因子", "doi:10.3390/ijerph17103487",
      proxy_of="CLIMATE_intent",
      err_mode="⭐ 它是**运动员知觉**，⛔ 不是教练意图；两因子只解释部分方差"),
    V("EDMCQ_disemp", "去能型气候(知觉)", "1-7", "OBS", "B行为", "SELF_REPORT",
      "EDMCQ-C【运动员填答】的 disempowering 因子", "doi:10.3390/ijerph17103487",
      proxy_of="CLIMATE_intent", err_mode="与 empowering 负相关但**不互斥**（非单轴）"),
    V("STYLE_auto", "自主支持型执教(知觉)", "1-7", "OBS", "B行为", "SELF_REPORT",
      "运动员知觉的自主支持行为",
      "doi:10.3389/fpsyg.2017.00109", err_mode="与 STYLE_ctrl **不是**同一轴的两端"),
    V("STYLE_ctrl", "控制型执教(知觉)", "1-7", "OBS", "B行为", "SELF_REPORT",
      "运动员知觉的控制型行为",
      "doi:10.3389/fpsyg.2017.00109", err_mode="⭐ 一个教练可以同时被知觉为高自主**与**高控制"),
    V("PMCSQ_mastery", "掌握(任务)气候(知觉)", "1-5", "OBS", "B行为", "SELF_REPORT",
      "PMCSQ-2 mastery 因子",
      "doi:10.3389/fpsyg.2017.00109",
      err_mode="⭐ 运动员**系统性**低于教练自评（K5 的锚）"),
    V("PMCSQ_perf", "成绩(自我)气候(知觉)", "1-5", "OBS", "B行为", "SELF_REPORT",
      "PMCSQ-2 performance 因子",
      "doi:10.3389/fpsyg.2017.00109",
      err_mode="⭐ 运动员**系统性**高于教练自评（K5 的锚）"),
    V("n_ws", "教练教育/工作坊次数", "1", "CTRL", "B行为", "DECISION",
      "教练**事前**排定的教育工作坊场次（如 CoachMADE = 2 场）",
      "doi:10.1136/bjsports-2019-101963"),
    V("t_ws", "单场工作坊时长", "min", "CTRL", "B行为", "DECISION", "每场的净授课时长"),
    V("t_contact", "教练接触/观察时长", "h/wk", "CTRL", "B行为", "DECISION",
      "每周教练**实际在场**观察与指导的时长", err_mode="⚠ 自报易高估（社会期望）"),
    V("FB_rate", "反馈频率", "1/h", "CTRL", "B行为", "DECISION",
      "单位时间内的反馈条数", err_mode="⚠ 本轮**未取到**定量的剂量-响应 ⇒ 记未核"),
    V("FB_mode", "反馈方式(指令 vs 发现式)", "1", "CTRL", "B行为", "DECISION",
      "教练事前选定的信息给予方式（指令式 / 约束引导式 CLA）",
      "doi:10.3389/fpsyg.2020.01444",
      err_mode="⚠ 该源是**立场论文**（position paper），⛔ 不给定量效应量"),
    V("SUP_mode", "督导方式(现场/远程/录像)", "1", "CTRL", "B行为", "DECISION",
      "教练督导的介质选择"),

    # ================= C. 训练营 / 组织 =================
    V("T_camp", "训练营营期", "day", "CTRL", "C组织", "DECISION",
      "教练/组织**事前**排定的集中训练天数",
      "doi:10.1136/bjsports-2013-092749"),
    V("w_camp", "营期日负荷", "AU/day", "CTRL", "C组织", "DECISION",
      "营期内每日的处方训练负荷（AU = 任一口径的 session load）"),
    V("n_camp", "周期内营次数", "1", "CTRL", "C组织", "DECISION", "一个大周期里排几个营"),
    V("T_camp_gap", "营末→比赛间隔", "day", "CTRL", "C组织", "DECISION",
      "营期结束日到目标比赛的间隔天数"),
    V("rho_sup", "监督比(运动员/教练)", "1", "CTRL", "C组织", "DECISION",
      "⭐ 每名教练**事前**负责的运动员数 —— 本域**唯一带 RCT 定量锚**的组织控制量",
      "doi:10.1519/JSC.0b013e3181ad3373"),
    V("n_squad", "训练组/队规模", "1", "CTRL", "C组织", "DECISION",
      "同一课次内的在册人数", err_mode="⚠ 与 rho_sup 不同：规模≠监督密度"),
    V("n_staff", "支持人员编制", "1", "CTRL", "C组织", "DECISION",
      "理疗/营养/心理等支持人员数", err_mode="⚠ 本轮**未取到**定量剂量-响应 ⇒ 记未核"),
    V("STAFF_mix", "支持人员构成", "1", "CTRL", "C组织", "DECISION",
      "支持人员的专业配比（理疗:营养:心理）", err_mode="⚠ 构成是**名义量**，⛔ 不能当连续量回归"),
    V("T_meeting", "团队会议时长", "min/wk", "CTRL", "C组织", "DECISION", "每周团队沟通会议时长"),
    V("CAMP_setting", "营地环境类别", "1", "CTRL", "C组织", "DECISION",
      "主场/高原/热环境 —— ⚠ **与 D9 环境域重叠**，本域只用**营期长短**那一维",
      "doi:10.1136/bjsports-2013-092749",
      err_mode="⚠ 高原营的效应里**混着低氧**（属 D9）⇒ 本域必须逐条标出这个混杂"),

    # ============ D. 依从性（⭐ 2026-10-16 用户裁定：**留在 D15**）============
    # ⭐ 口径反转：原先本簇按 `A2-DOMAINS-AUDIT-20261016.md:285` 标成 FOREIGN（归 D10 心理），
    #    用户 2026-10-16 裁定**依从性 ∈ D15** ⇒ 本簇现在**是本域的量**，且**本包有实现**。
    #    `A2-DOMAINS-EXTERNAL-20261016.md:116` 把依从性列在 D15 名表那个写法**是对的**。
    # ⚠ 一手锚（本条簇的承重来源）：
    #    Clin J Sport Med 2022 doi:10.1097/jsm.0000000000000936（**cluster-RCT**，教练教育工作坊
    #    → 依从；带效应量**与 95% CI**）· Clin Interv Aging 2023 doi:10.2147/cia.s389967（null 面）。
    V("adherence_a", "依从率(处方完成率)", "1", "CTRL", "D依从性", "DECISION",
      "教练/运动员事前决定要完成的那份处方（`:144`：控制量含『运动员能事前下决定』）",
      "Clin J Sport Med 2022 doi:10.1097/jsm.0000000000000936（REPRO 面：教练教育→依从 OR=4.62）",
      err_mode="⚠⚠ **双重身份，必须这么读**：作为「事前要完成多少」它是 CTRL；"
               "作为**实测到的完成率**它是 OBS（源研究由 8 名受训数据采集员**观察**得到，"
               "⛔ 不是自评）⇒ 具体某一轮的读数落在哪一面，由 K14/K15 的喂靶面决定，"
               "⛔ 不许用本行的一个标签代替那个判断"),
    V("n_psy_ses", "心理技能课次", "1", "CTRL", "D依从性", "DECISION",
      "教练/项目事前排定的课次（`:144`）",
      "⚠ 与本域同形；实现见 ext/psychology/ (P16) —— 本行**只登记**，⛔ 不搬实现"),
    V("TQR", "总质量恢复自评", "1-7", "OBS", "D依从性", "SELF_REPORT",
      "运动员自评",
      "⚠ 它是 wellness/TQR 簇（与 D14 监测量同形）⇒ 本行只登记",
      err_mode="⚠ 与依从性**不同源**：TQR 是自评，而依从率是仪器观察 ⇒ ⛔ 不可互相替代"),
    V("adh_obs_full", "观察到『完整执行整套方案』的队数比例", "1", "OBS", "D依从性",
      "INSTRUMENT",
      "8 名受训数据采集员每队每周观察 2–3 次练习/比赛（一手：399 次观察 / 2 个赛季）",
      "Clin J Sport Med 2022 doi:10.1097/jsm.0000000000000936（KS: 全方案完成 OR=4.62 (1.22,17.50)）",
      err_mode="⚠ **观察面**：它测的是「教练有没有把整套方案做完」，⛔ 不是「运动员出勤」"
               "⇒ 两个都叫 adherence，但**不是同一个量**"),
    V("adh_or_ws", "工作坊剂量 → 完整执行的比值比", "1", "DERIV", "D依从性", "INSTRUMENT",
      "OR(d)；d = 教练教育工作坊时长(min) ⇒ 由 K14 的剂量核算出",
      "Clin J Sport Med 2022 doi:10.1097/jsm.0000000000000936（60-min 工作坊，OR=4.62）",
      err_mode="⚠ 一手只给**一个剂量点**（60 min）⇒ 曲线形状是 **PRED**；"
               "而该 OR 的 95% CI = (1.22, 17.50) **宽达 14.3×** ⇒ 「命中」是弱证据"),
    V("adh_cue_diff", "『提供对齐提示』的比例差（干预−对照）", "1", "OBS", "D依从性",
      "INSTRUMENT",
      "同一批观察问卷（yes/no）",
      "Clin J Sport Med 2022 doi:10.1097/jsm.0000000000000936：0.04 [95% CI 0.01–0.07], P=0.006",
      err_mode="⚠ 这是**两个通道里动的那个** ⇒ 它证明工作坊**不是**全线无差别地抬一波"),
    V("adh_instr_diff", "『提供动作指导』的比例差（干预−对照）", "1", "OBS", "D依从性",
      "INSTRUMENT",
      "同一批观察问卷（yes/no）",
      "Clin J Sport Med 2022 doi:10.1097/jsm.0000000000000936：0.01 [95% CI −0.02–0.04], P=0.44",
      err_mode="⚠⚠ **这是那个不动的通道**（CI 跨 0）—— ⛔ 不许把「工作坊有效」推广成"
               "「所有教练行为通道都抬升」（准则：净额为正 ⛔ 不等于处处为正）"),

    # ================= 元（本包自己的结构量）=================
    V("vocab_kind", "名字的类别标签", "1", "DERIV", "E元", "INSTRUMENT",
      "⭐ `kind ∈ {CTRL,OBS,STATE,DERIV}` 这一栏本身 —— K8/K11 的喂靶面"),
    V("vocab_src_kind", "名字的来源类别", "1", "DERIV", "E元", "INSTRUMENT",
      "⭐ `src_kind ∈ {DECISION,SELF_REPORT,INSTRUMENT}` —— 它把「谁在决策者手里」"
      "变成**可喂靶的字段**（⛔ 不是靠散文）"),
)

COACH_GROUPS: Tuple[str, ...] = ("A关系", "B行为", "C组织", "D依从性", "E元")
VOCAB_KINDS: Tuple[str, ...] = ("CTRL", "OBS", "STATE", "DERIV")
VOCAB_SRC_KINDS: Tuple[str, ...] = ("DECISION", "SELF_REPORT", "INSTRUMENT")


def vocab_stats() -> Dict[str, object]:
    """⭐ 计数**下界**闸要的是「条数 + 分母」，不是一个裸数（见 run_coach.check_coverage）。"""
    by_group: Dict[str, int] = {g: 0 for g in COACH_GROUPS}
    by_kind: Dict[str, int] = {k: 0 for k in VOCAB_KINDS}
    for v in COACH_VOCAB:
        by_group[v.group] = by_group.get(v.group, 0) + 1
        by_kind[v.kind] = by_kind.get(v.kind, 0) + 1
    return {"n": len(COACH_VOCAB), "groups": len(by_group),
            "by_group": by_group, "by_kind": by_kind}


def group_names(group: str) -> List[str]:
    return [v.sym for v in COACH_VOCAB if v.group == group]


# ======================================================================
# 1. 监督比 -> 执行保真（分段线性；⛔ 不用 sigmoid）
# ======================================================================
# φ(ρ) = 1                                             ρ <= ρ_lo     ← 阈值
#      = 1 - (1-φ_floor)(ρ-ρ_lo)/(ρ_hi-ρ_lo)           ρ_lo < ρ < ρ_hi
#      = φ_floor                                       ρ >= ρ_hi     ← 饱和
# ⚠ **PRED**：本形状**没有**一手文献曲线。源研究（JSCR 2010）只给**两个点**
#   （1:5 与 1:25）与一个**方向**。⇒ 阈值/饱和点的**出处 = PRED**，逐条标出。
@dataclass(frozen=True)
class RatioResponse:
    key: str
    dose_unit: str
    rho_lo: float
    rho_hi: float
    phi_floor: float
    prov: str
    src: str

    def phi(self, rho: float) -> float:
        if rho != rho:                       # NaN guard
            raise ValueError(f"{self.key}: NaN density")
        if rho <= self.rho_lo:
            return 1.0
        if rho >= self.rho_hi:
            return self.phi_floor
        return 1.0 - (1.0 - self.phi_floor) * (rho - self.rho_lo) / (self.rho_hi - self.rho_lo)

    def __post_init__(self) -> None:
        if not (self.rho_lo < self.rho_hi):
            raise ValueError(f"{self.key}: need rho_lo < rho_hi")
        if not (0.0 < self.phi_floor < 1.0):
            raise ValueError(f"{self.key}: need 0 < phi_floor < 1")


# ⚠⚠ 这两个参数的**选择时刻**必须如实交代（准则 02/08）：
#    ρ_hi=30 / φ_floor=0.55 是在**我读到 1:5 vs 1:25 这个设计之后**写的
#    ⇒ 它们**不是**盲选 ⇒ K3 因此**只能是 PRED**，⛔ 不许写成 REPRO。
#    而 K3 的 detail 里逐字给出「这个区间里有多少比例的参数也能对上」——
#    ⚠⚠ **2026-10-16 实伤**：那一句原先印成 `15/81 = 18.5%`，而它在**它自己声明的那个格子上不复现**。
#    ⇒ 改成**当场算**（本文件下面的 `box_hit_rate()` 是该数**唯一**的产出地）·
#       且打印出来的网格与函数里用的网格是**同一份常量**（⛔ 不许两处各写一份）。
RATIO_RESPONSES: Dict[str, RatioResponse] = {
    "sup_fidelity": RatioResponse(
        key="sup_fidelity", dose_unit="athletes/coach",
        rho_lo=1.0, rho_hi=30.0, phi_floor=0.55,
        prov="PRED",
        src="⚠ 本形状**无一手文献出处**。锚只有 JSCR 2010 "
            "doi:10.1519/JSC.0b013e3181ad3373 的**两个点**：(1:5, 1:25)。"
            "ρ_hi/φ_floor 是在已知该设计之后选的 ⇒ 见 README §8 未核清单"),
}


def ratio_response(key: str) -> RatioResponse:
    return RATIO_RESPONSES[key]


# ======================================================================
# 1b. K3 的**基率**：这个 ±10% 盒子有多容易被【别的参数选择】撞上？
#     ⛔ 这个函数是该数**唯一**的产出地 —— 打印它的那句话必须调它（准则 32）。
# ======================================================================
K3_BOX_RHO_LO: float = 1.0
K3_BOX_RHO_HI: Tuple[float, ...] = (10.0, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 75.0, 100.0)
K3_BOX_PHI_FLOOR: Tuple[float, ...] = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)


def k3_box_grid() -> str:
    """⚠ 与调用方打印出来的那串**逐字一致**（⛔ 不许别处另写一份网格）。"""
    return (f"ρ_hi∈{{{','.join('%g' % h for h in K3_BOX_RHO_HI)}}} × "
            f"φ_floor∈{{{','.join('%g' % f for f in K3_BOX_PHI_FLOOR)}}}")


def box_hit_rate(target_ratio: float, tol: float = 0.10) -> Tuple[int, int]:
    """在第 1b 节声明的网格上数「phi(5)/phi(25) 落在 target*(1±tol) 内」的格子数。"""
    lo, hi = target_ratio * (1.0 - tol), target_ratio * (1.0 + tol)
    hit = tot = 0
    for h in K3_BOX_RHO_HI:
        for f in K3_BOX_PHI_FLOOR:
            rr = RatioResponse("k3_box", "athletes/coach", K3_BOX_RHO_LO, h, f, "PRED", "")
            tot += 1
            hit += int(lo <= rr.phi(5.0) / rr.phi(25.0) <= hi)
    return hit, tot


# ======================================================================
# 1c. ⭐ 依从性通道（2026-10-16 用户裁定「依从性 ∈ D15」后**新建**）
#     ⚠ 形状选**分段线性 + 两个端点恒等**（照 RATIO_RESPONSES 的取舍）：
#        · d = 0（不给工作坊）⇒ OR **恰好 = 1**（无干预 ⇒ 无优势差）—— 这是**恒等式**，
#          ⛔ 不是拟合出来的：任何"工作坊有效"的模型都必须先过这个端点。
#        · d ≥ d_sat ⇒ OR **恰好 = or_sat**（饱和恒等）。
#     ⛔ 一手只给**一个剂量点**（60 min 工作坊）⇒ 曲线形状 = PRED，⛔ 不是 REPRO。
# ======================================================================
@dataclass(frozen=True)
class OddsDose:
    key: str
    dose_unit: str
    d_sat_min: float          # 饱和剂量（min）；一手 = 60 min 工作坊
    or_sat: float             # 饱和时的 OR
    prov: str
    src: str

    def or_at(self, d: float) -> float:
        if d != d:                                     # NaN guard
            raise ValueError(f"{self.key}: NaN dose")
        if not (self.d_sat_min > 0.0):
            raise ValueError(f"{self.key}: need d_sat_min > 0")
        if d <= 0.0:
            return 1.0                                 # 端点恒等：无剂量 ⇒ OR 恰为 1
        if d >= self.d_sat_min:
            return self.or_sat                         # 饱和恒等
        return 1.0 + (self.or_sat - 1.0) * (d / self.d_sat_min)

    def __post_init__(self) -> None:
        if not (self.or_sat > 1.0):
            raise ValueError(f"{self.key}: need or_sat > 1")


ADH_DOSE = OddsDose(
    key="adh_or_ws", dose_unit="min", d_sat_min=60.0, or_sat=4.62,
    prov="PRED",
    src="⚠ 形状无一手出处：一手只给**一个剂量点**（60-min 工作坊 ⇒ OR=4.62 (1.22,17.50)），"
        "Clin J Sport Med 2022 doi:10.1097/jsm.0000000000000936。"
        "d_sat=60 与线性形状都是 PRED ⇒ 承重的是**两个端点恒等**（见 K14）。",
)


def adh_or_at(d_min: float, cp: "CoachParams" = None) -> float:
    """工作坊时长(min) ⇒ 完整执行整套方案的比值比。⚠ 两个旋钮都住在 CoachParams 里。"""
    cp = cp or CoachParams()
    return OddsDose("adh_or_ws", "min", float(cp.w_d_sat_min),
                    float(cp.w_or_sat), "PRED", "").or_at(float(d_min))


# ======================================================================
# 2. 可调参数（每一个都必须被至少一条坏输入动过 —— 见 run_coach.check_coverage）
# ======================================================================
@dataclass
class CoachParams:
    """A3 的 `Params` **+** 教练/组织面自己的可调量。

    ⛔ 设计约束（准则 10）：**每一个"本模型没有文献值"的常数都必须住在这里**，
       否则它既不能被喂靶、也就不能被证伪。
    """
    base: M.Params = field(default_factory=M.Params)
    # ---- 监督保真 ----
    rho_lo: float = 1.0
    rho_hi: float = 30.0
    phi_floor: float = 0.55
    # ---- 训练营 ----
    camp_days: int = 14          # 源研究的营期（2 周）
    camp_uplift: float = 1.50    # 营期日负荷 / 基线日负荷 —— PRED
    camp_taper_f: float = 0.55   # 营后减量期的负荷比 —— PRED
    # ---- 报告者轴 ----
    rep_delta_ath: float = -0.40  # 运动员侧相对教练侧的系统偏置(掌握导向上,PRED 的**符号**有出处)
    rep_coupling: float = 0.0     # ⭐ 0.0 = 两侧**解耦**（K6 的锚）
    # ---- 工作坊剂量 ----
    ws_n_sat: int = 2            # 剂量饱和点（CoachMADE = 2 场）
    ws_dmax: float = 0.45        # 饱和时意图位移上限 —— CALIB
    # ---- 肌肉群特异性（K4 的喂靶面）----
    mg_specific: float = 0.0     # ⭐ 0.0 = **没有**肌肉群轴（单一标量保真）—— 见 K4
    # ---- ⭐ 依从性通道（2026-10-16 用户裁定「依从性 ∈ D15」后新建）----
    w_d_sat_min: float = 60.0    # 工作坊剂量的饱和点(min) —— 一手 = 60-min 工作坊
    w_or_sat: float = 4.62       # 饱和 OR —— ⚠ 取自一手的**点估计** ⇒ 见 K14 的基率披露
    # ---- 检索证据的记录栏（⭐ 住在 Params 里是为了**可喂靶**，⛔ 不是模型常数）----
    #   ⚠ 它们是「本包对检索结果作出的断言」，故必须是**能被喂红**的字段（准则 10）。
    endurance_outcome_found: bool = False   # 是否取到「教练行为 → 耐力/马拉松成绩」的 RCT
    cm_abstract_ci_count: int = 0           # CoachMADE 摘要里的 CI 记号数（实测 0）
    cm_abstract_es_count: int = 6           # CoachMADE 摘要里的效应量记号数（实测 6）
    # ⭐ K15 的三个**已发表区间**（一手逐字抄下来；⛔ 不许改数值，只许被喂靶）
    #    ⚠ 它们住这里**同样**是「本包对检索结果的断言」那一类（同 K12/K13 的先例），
    #      ⛔ 不是模型常数 —— 模型的常数是上面的 w_or_sat / w_d_sat_min。
    adh_cue_ci: Tuple[float, float] = (0.01, 0.07)      # 对齐提示 差 0.04 的 95% CI
    adh_instr_ci: Tuple[float, float] = (-0.02, 0.04)   # 动作指导 差 0.01 的 95% CI
    adh_full_or_ci: Tuple[float, float] = (1.22, 17.50)  # 全方案完成 OR=4.62 的 95% CI
    # ---- 元（喂靶用）----
    rr_override: Dict[str, Dict] = field(default_factory=dict)
    vocab_override: Dict[str, str] = field(default_factory=dict)  # 只改 kind 标签，供 K8/K11 喂靶

    def rrs(self) -> Dict[str, RatioResponse]:
        """⭐ 本对象的 `rho_lo/rho_hi/phi_floor` **必须真的接进来**。

        ⚠ 实伤（B10 自检抓到）：初版写成 `ratio_responses(**self.rr_override)` ⇒ 三个字段
          **只被定义、从没被读**（准则 09「接线 ≠ 生效」）：喂 `{"rho_hi": 8.0}` 时
          模型比值**纹丝不动**，于是 K3 的两条坏输入**都没变红**，而输出看起来完全正常。
        """
        over = self.rr_override or {}
        out: Dict[str, RatioResponse] = {}
        for k, rr in RATIO_RESPONSES.items():
            o = {"rho_lo": self.rho_lo, "rho_hi": self.rho_hi, "phi_floor": self.phi_floor}
            o.update(over.get(k) or {})
            out[k] = dataclasses.replace(rr, **o)
        return out


def ratio_responses(**over: Dict) -> Dict[str, RatioResponse]:
    """⚠ 保留给**外部**调用（不带 CoachParams 时）；`CoachParams.rrs()` 走上面那条。"""
    out: Dict[str, RatioResponse] = {}
    for k, rr in RATIO_RESPONSES.items():
        o = over.get(k)
        out[k] = dataclasses.replace(rr, **o) if o else rr
    return out


def kind_of(sym: str, cp: Optional["CoachParams"] = None) -> str:
    """取一个名字的 `kind`；`vocab_override` 允许喂靶改写标签（K8/K11 的入口）。"""
    if cp is not None and sym in cp.vocab_override:
        return cp.vocab_override[sym]
    for v in COACH_VOCAB:
        if v.sym == sym:
            return v.kind
    raise KeyError(f"kind_of: no such name {sym!r}")


def src_kind_of(sym: str) -> str:
    for v in COACH_VOCAB:
        if v.sym == sym:
            return v.src_kind
    raise KeyError(f"src_kind_of: no such name {sym!r}")


# ======================================================================
# 3. 算子  Ω_F (执行保真) · Ω_K (训练营) · Ω_R (报告者) · Ω_W (工作坊剂量)
# ======================================================================
@dataclass
class FidelityTrace:
    prescribed: List[float]       # ⛔ 原样透传 —— 见 law LK4
    effective: List[float]
    phi: float
    states: List[M.DayState]


# ⭐⭐ **实现开关**（⛔ 不是模型常数）—— 存在的唯一理由是让 `K2` 那条**结构断言**
#    **能被喂红**（准则 10：一条从没红过的断言等于不存在）。
#    `prescribed_scale != 1.0` 代表「有人把保真实现成**直接缩放处方序列**」这个**已知会违反
#    源研究零结果**的实现形状（源研究逐字报两组处方量与出勤**无差异**）。
IMPL_KNOBS: Dict[str, float] = {
    "prescribed_scale": 1.0,     # 1.0 = 本包的实现（处方原样透传）；≠1.0 = 被喂靶的坏实现
}


def reset_impl_knobs() -> None:
    IMPL_KNOBS["prescribed_scale"] = 1.0


def op_fidelity(loads: Sequence[float], rho: float,
                cp: Optional[CoachParams] = None) -> FidelityTrace:
    """监督比 ρ → **有效**负荷 `w_eff = w·φ(ρ)`，再喂 A3 的 `impulse_response`。

    ⭐ 结构要点（K2 的断言）：**处方负荷 `loads` 原样透传**。
       算子只改 A3 **看到**的负荷，⛔ 不改「开了多少课 / 出了多少勤」。
    """
    cp = cp or CoachParams()
    rr = cp.rrs()["sup_fidelity"]
    phi = rr.phi(rho)
    ps = float(IMPL_KNOBS.get("prescribed_scale", 1.0))
    presc = [float(w) * ps for w in loads]
    eff = [w * phi * ps for w in presc]
    st = M.impulse_response(eff, tau1=cp.base.tau1, tau2=cp.base.tau2)
    return FidelityTrace(prescribed=presc, effective=eff, phi=phi, states=st)


def camp_states(T_camp: int, w_base: float, cp: Optional[CoachParams] = None,
                taper_days: int = 0) -> List[M.DayState]:
    """训练营 = 14 d 的集中块 + 可选减量期。落到 A3 的 `block_then_taper` 上。

    ⚠ `block_then_taper` 的 `block_weeks` 是**周**粒度 ⇒ 本函数为**天**粒度，
       故直接用 `impulse_response`（同一个递推，⛔ 不复制方程）。
    起始状态取**基线稳态**（CTL0=ATL0=w_base）—— 这就是「进营前已练到稳态」。
    """
    cp = cp or CoachParams()
    w_camp = w_base * cp.camp_uplift
    loads = [w_camp] * int(T_camp)
    if taper_days > 0:
        loads = loads + [w_camp * cp.camp_taper_f] * int(taper_days)
    return M.impulse_response(loads, tau1=cp.base.tau1, tau2=cp.base.tau2,
                              ctl0=w_base, atl0=w_base)


@dataclass
class ReporterReading:
    intent: float
    athlete: float
    coach: float
    gap: float                    # athlete - coach


def reporter_climate(intent: float, cp: Optional[CoachParams] = None,
                     coach_report_shift: float = 0.0) -> ReporterReading:
    """同一份「气候」被两侧分别报告：

        coach   = intent + shift
        athlete = intent + delta_ath + coupling · shift

    ⭐ `delta_ath != 0` ⇒ **系统偏置**（K5 的锚：PMC5285385）
    ⭐ `coupling == 0` ⇒ **解耦**（K6 的锚：PMC8402535）—— 两半**各自**有一手出处：
       教练教育方案把**教练侧的自评**抬高（`shift > 0`），而 `coupling = 0`
       ⇒ **运动员侧的读数逐位不动**。

    ⚠⚠ 实伤（B10 自检抓到）：初版写成 `athlete = intent + delta + coupling·intent`，
      `coach = intent + coupling·intent` ⇒ 改 `intent` 时**两侧一起动**
      ⇒ 「教练侧升、运动员侧不动」**在结构上不可表达** ⇒ K6 在**任何**输入下都红
      （而一条恒红的事实**同样没有区分力** —— 与恒绿是同一种病）。
      ⇒ 正解 = 给**教练侧**一条自己的驱动通道（`shift`），耦合系数作用在 **shift 上**。
    """
    cp = cp or CoachParams()
    coach = intent + coach_report_shift
    ath = intent + cp.rep_delta_ath + cp.rep_coupling * coach_report_shift
    return ReporterReading(intent=intent, athlete=ath, coach=coach, gap=ath - coach)


def workshop_intent(n_ws: int, cp: Optional[CoachParams] = None) -> float:
    """工作坊剂量 → 教练**声明的意图**位移（分段线性，⛔ 不是 sigmoid）：

        Δ(n) = 0                                  n <= 0
             = ws_dmax·n/ws_n_sat                 0 < n < ws_n_sat
             = ws_dmax                             n >= ws_n_sat
    """
    cp = cp or CoachParams()
    n = int(n_ws)
    if n <= 0:
        return 0.0
    if n >= cp.ws_n_sat:
        return cp.ws_dmax
    return cp.ws_dmax * n / cp.ws_n_sat


# ======================================================================
# 4. 算子律（每条**会红** —— 见 run_coach --laws）
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


def _allclose(a: Sequence[float], b: Sequence[float], tol: float = 1e-12) -> bool:
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def check_operator_laws(cp: Optional[CoachParams] = None,
                        loads: Optional[Sequence[float]] = None) -> List[LawResult]:
    cp = cp or CoachParams()
    loads = list(loads) if loads is not None else M.synthetic_history()
    out: List[LawResult] = []
    rr = cp.rrs()["sup_fidelity"]

    # LK1 φ 单调不减(在 ρ 上单调不增) + 端点恰好
    rhos = [0.5 + 0.25 * i for i in range(0, 160)]
    phis = [rr.phi(r) for r in rhos]
    mono = all(phis[i] >= phis[i + 1] - 1e-15 for i in range(len(phis) - 1))
    end_lo = rr.phi(rr.rho_lo) == 1.0
    end_hi = rr.phi(rr.rho_hi) == rr.phi_floor
    bounded = all(rr.phi_floor - 1e-15 <= p <= 1.0 + 1e-15 for p in phis)
    out.append(LawResult(
        "LK1 phi monotone in density / exact endpoints / bounded",
        mono and end_lo and end_hi and bounded,
        f"mono={mono} phi(rho_lo)={rr.phi(rr.rho_lo)} (==1 恰好={end_lo}) "
        f"phi(rho_hi)={rr.phi(rr.rho_hi)} (==floor 恰好={end_hi}) bounded={bounded}"))

    # LK2 阈值恒等：ρ <= ρ_lo ⇒ 有效负荷与处方**逐位**相等
    id_lo = _allclose([w * rr.phi(rr.rho_lo - 0.5) for w in loads], list(loads))
    out.append(LawResult(
        "LK2 threshold identity (dose<=rho_lo => effective == prescribed, element-wise)",
        id_lo, f"rho={rr.rho_lo - 0.5} => phi=1 逐位相等={id_lo}"))

    # LK3 饱和恒等：ρ >= ρ_hi ⇒ 与 ρ=ρ_hi 逐位相等
    a = [w * rr.phi(rr.rho_hi) for w in loads]
    b = [w * rr.phi(rr.rho_hi + 40.0) for w in loads]
    out.append(LawResult(
        "LK3 saturation identity (dose>=rho_hi => same as rho_hi, element-wise)",
        _allclose(a, b), f"rho_hi={rr.rho_hi} vs rho_hi+40 ⇒ 逐位相等={_allclose(a, b)}"))

    # LK4 ⭐ 处方量恒等（**否定**的内容）：算子对「处方负荷 / 出勤」恒等
    tr = op_fidelity(loads, 25.0, cp)
    same = _allclose(tr.prescribed, list(loads))
    # 而**有效**负荷必须**真的**变了（⛔ 否则本条是空喂 ⇒ 恒真）
    changed = not _allclose(tr.effective, list(loads), tol=1e-9)
    out.append(LawResult(
        "LK4 prescribed-volume identity AND effective load really moves",
        same and changed,
        f"prescribed 逐位不变={same} ; effective 真的变了={changed} "
        f"(phi={tr.phi:.5f})  ←⚠ 后半句是**非平凡性**物证，缺它本条恒真"))

    # LK5 训练营：TSB 在营期内**恒为负**（T>=2）且**单峰**（先深后回升）；T=0 ⇒ 空（恒等）
    # ⚠⚠ B10 实伤订正：初版写「TSB 对营期天数**严格**递减」—— **这条是假的**：
    #    实测序列在 T≈21 d 触底后**回升**（ctl 追上来、atl 饱和，两者都趋向 w_camp ⇒ TSB→0）。
    #    ⇒ 把它换成**真**的那条（下界 + 单峰），并把假的那条记进 README 未核/订正清单。
    seq = [camp_states(T, 60.0, cp)[-1].tsb for T in range(1, 61)]
    neg_all = all(x < 0.0 for x in seq[1:])          # T>=2 全部严格为负
    d = [seq[i + 1] - seq[i] for i in range(len(seq) - 1)]
    signs = [1 if x > 0 else (-1 if x < 0 else 0) for x in d]
    # 单峰 = 差分符号只从 -1 翻到 +1 **一次**（不许翻回来）
    turns = sum(1 for i in range(len(signs) - 1) if signs[i] != signs[i + 1])
    unimodal = (turns == 1 and signs[0] < 0 and signs[-1] > 0)
    z = camp_states(0, 60.0, cp)
    zero_id = (len(z) == 0)
    out.append(LawResult(
        "LK5 camp: TSB<0 for every T>=2 (single interior minimum); T=0 => empty (identity)",
        neg_all and unimodal and zero_id and abs(seq[0]) <= 1e-12,
        f"TSB(1..60d) 起={seq[0]:.3f} 触底={min(seq):.3f}@T={seq.index(min(seq)) + 1} "
        f"末={seq[-1]:.3f} ; T>=2 全负={neg_all} 单峰(转点={turns})= {unimodal} "
        f"T=0 恒等={zero_id} TSB(1)==0 恰好={abs(seq[0]) <= 1e-12}"))

    # LK6 报告者：偏置非零且**有符号**；且**与意图无关**（改意图不改变 gap）
    r1 = reporter_climate(0.0, cp)
    r2 = reporter_climate(10.0, cp)
    signed = abs(r1.gap) > 1e-12
    gap_invariant = abs(r1.gap - r2.gap) <= 1e-12
    out.append(LawResult(
        "LK6 reporter offset nonzero & signed, and gap invariant to intent",
        signed and gap_invariant,
        f"gap(intent=0)={r1.gap:.4f} gap(intent=10)={r2.gap:.4f} "
        f"有符号={signed} 与意图无关={gap_invariant}"))

    # LK7 工作坊剂量：端点恒等（n=0 ⇒ 恰好 0；n>=n_sat ⇒ 恰好 ws_dmax）+ 单调
    z0 = workshop_intent(0, cp) == 0.0
    sat = workshop_intent(cp.ws_n_sat, cp) == cp.ws_dmax and \
        workshop_intent(cp.ws_n_sat + 9, cp) == cp.ws_dmax
    ws_mono = all(workshop_intent(n, cp) <= workshop_intent(n + 1, cp) for n in range(0, 6))
    out.append(LawResult(
        "LK7 workshop dose: exact endpoints (0 / dmax) + monotone",
        z0 and sat and ws_mono,
        f"d(0)={workshop_intent(0, cp)} (==0 恰好={z0}) d(n_sat)={workshop_intent(cp.ws_n_sat, cp)} "
        f"(==dmax 恰好={sat}) mono={ws_mono}"))

    # LK8 两族**可区分**：Ω_F 与 Ω_K 在同「规模」下给出**不同**轨迹
    f_traj = [s.atl for s in op_fidelity(loads[:56], 25.0, cp).states]
    k_traj = [s.atl for s in camp_states(14, 60.0, cp)]
    diff = not _allclose(f_traj[:14], k_traj[:14], tol=1e-6)
    out.append(LawResult(
        "LK8 Omega_F != Omega_K (distinguishable at equal horizon)",
        diff, f"前 14 d 的 ATL 逐位相同={not diff} (⇒ 可区分={diff})"))

    return out
