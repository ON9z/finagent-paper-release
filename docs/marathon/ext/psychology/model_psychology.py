"""
model_psychology.py -- 心理面（D10）= 作用在 A3 状态向量上的【算子】+ 一个【动机 MDP】

归属：docs/marathon/ext/psychology/**（A2 §2 D10 / §4.3 B5）。⛔ 本目录**不写** docs/marathon/sim/**。
依赖：**只 import、只读复用** A3 的 `docs/marathon/sim/model.py`（`import model as M`）。
     本文件每一个算子最终都落到 M 的某个函数上；**本文件不复制 A3 的方程**。

── 为什么需要算子（而不是形容词）────────────────────────────────────────
「意志力强」「心态好」这类话**算不出数**（GOAL §0 判据）⇒ 本文件把每条心理干预写成
**对 A3 输入序列 `w_t`（日负荷）的一个算子**，形如

    w'_t = G(w_t; θ(d))        θ = 被【剂量 d】改变的那个位置

三种算子族（每一族只改一个位置，故三族给出**可区分的预测**）：

  Ω_A  (依从稀释) : w_t -> a·w_t             症状：整条 ATL/CTL 轨迹**等比缩放**，形状不变
  Ω_S  (效能上限) : w_t -> min(w_t, cap)     症状：只**削掉超上限的日子**，低日子逐位不动
  Ω_P  (努力耐受限): w_t -> w_t 或 0          症状：整日**清零**（二值），前段逐位不动

⚠ 三族的**可区分性**不是修辞，是三条会红的断言（见 `check_operator_laws` L5/L6/L7）：
   Ω_S 当 cap >= max(w) 时与恒等算子**逐位相等**，而 Ω_A 不是（除非 a=1）；
   Ω_P 会把日子**清零**（count(w'==0) > 0），而 Ω_S 只会**削顶**（count(w'==0) == 0）。
   ⇒ 观测到「有整日归零」即排除 Ω_S；观测到「低强度日也变了」即排除 Ω_S。

── 剂量-响应：阈值 + 饱和（本文件的第二个核心）─────────────────────────
每条剂量-响应写成**分段线性**（⛔ 不是 sigmoid —— sigmoid 没有真正的阈值）：

    e(d) = 0                                       d <= d_min      ← 阈值
         = e_max·(d - d_min)/(d_sat - d_min)       d_min < d < d_sat
         = e_max                                   d >= d_sat      ← 饱和

`d_min` / `d_sat` 的**出处**逐条记在 `DOSE_RESPONSES` 里，且**必须**区分两类：
    ("LIT", 一手文献值)  vs  ("PRED", 本模型作出的**可测预测**，⛔ 不许伪装成文献值)

── 第三个核心：动机 = 奖励（A4 的 L5），并用 A3 之外的一个**有限 MDP** 证伪它 ──
动机那一层不是「对 w_t 的算子」，而是**对奖励结构的算子**。故本文件带一个小的
**有限时域 MDP**（配速/进度），用**逆向归纳**精确求解，然后断言 Ng/Harada/Russell 1999 的定理：

    若 shaping 是 potential-based（F = γΦ(s') − Φ(s)）⇒ **最优策略逐位不变**（定理）
    若 shaping 不是 potential-based（如「检查点前达标给中间奖励」）⇒ **最优策略会移动**，且
    移动的**方向可预计算**（只在检查点**之前**的状态上，动作**不慢于**基线）。

⚠ 两条断言都不是修辞：L10 断言策略**逐位相等**，L11 用**残差**判「是不是 potential-based」，
   L12 断言「移动了」且「只在检查点前的状态上」且「方向是更快」。见 `check_operator_laws`。

── 三条硬规矩（写在代码里，不是写在文档里）──────────────────────────
1. `e(d)` 必须**单调不减**、`0 <= e <= e_max`、`e(d<=d_min)==0`、`e(d>=d_sat)==e_max`。
2. **阈值恒等**：`d <= d_min` 时算子输出必须与**基线逐元素相等**（不是"差不多"）。
3. **饱和恒等**：`d >= d_sat` 时输出必须与 `d == d_sat` **逐元素相等**。
"""
from __future__ import annotations

import dataclasses
import math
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
# kind: CTRL=控制量(教练/运动员能下) · OBS=观测量(只能测) · STATE=状态量 · DERIV=派生量
# proxy_of: 非空 ⇒ 它是观测量且是【代理量】，必须给 err_mode（哪个方向骗你）
@dataclass(frozen=True)
class V:
    sym: str
    cn: str
    unit: str
    kind: str
    group: str
    protocol: str
    proxy_of: str = ""
    err_mode: str = ""


PSY_VOCAB: Tuple[V, ...] = (
    # ---------------- 动机 (A2 D10 名①) ----------------
    V("MOT_type", "动机定向(处方)", "1", "CTRL", "动机",
      "自主支持 vs 受控：教练设置的奖励/压力的来源（自我决定理论 SDT 的口径）"),
    V("MOT_int", "内化程度(处方)", "1", "CTRL", "动机",
      "把外部要求转成个人认同的训练安排（参与决策/解释理由）"),
    V("REW_struct", "奖励结构", "1", "CTRL", "动机",
      "类别：无奖励 / 结果奖励(名次奖金) / 中间目标奖励(检查点) / 过程奖励(执行动作)"),
    V("REW_c", "中间目标奖励额度", "1", "CTRL", "动机",
      "每达成一个检查点给的**相对**奖励额度（与结果奖励同尺度）"),
    V("REW_period", "中间目标间距", "km", "CTRL", "动机",
      "检查点之间的距离（⛔ 是**事前可定**的，故属控制量）"),
    V("REW_deadline", "检查点达标时限", "s", "CTRL", "动机",
      "中间目标奖励**是否附带时限**（无时限 ⇒ 奖励对所有策略等值 ⇒ 无策略效应）"),
    V("AUT_support", "自主支持型执教", "1", "CTRL", "动机",
      "提供选择/给出理由/承认感受 的执教行为清单（自评或观察编码）"),
    V("MOT_state", "动机状态", "1", "STATE", "动机", "当前的任务动机水平（模型内部状态）"),
    V("BRSQ", "行为调节量表", "1-7", "OBS", "动机",
      "BRSQ：内在/整合/认同/内摄/外部/无动机 六维自评", proxy_of="MOT_state",
      err_mode="**自报**：受社会期望与回忆偏差影响 ⇒ 系统性偏『更内生』"),
    V("SMS", "运动动机量表", "1-7", "OBS", "动机", "SMS-28 / SMS-6 七维自评",
      proxy_of="MOT_state", err_mode="同上；⛔ 与 BRSQ 口径不可混（不同维度切法）"),

    # ---------------- 目标设定 (A2 D10 名②) ----------------
    V("GOAL_type", "目标类型", "1", "CTRL", "目标设定",
      "过程目标(执行动作) / 表现目标(个人最好) / 结果目标(名次) 三选一或多选"),
    V("GOAL_n", "目标个数", "n", "CTRL", "目标设定", "同时设定的目标条数"),
    V("GOAL_diff", "目标难度", "%", "CTRL", "目标设定",
      "相对当前基线的提升幅度（事前可定的百分比）"),
    V("GOAL_prox", "目标时间邻近度", "day", "CTRL", "目标设定",
      "近端(周内) vs 远端(赛季末) 的截止时间距离"),
    V("GOAL_spec", "目标具体性", "1-5", "CTRL", "目标设定",
      "『跑进 3:30』(高) vs 『尽力而为』(低) —— 由能否判真假定义"),
    V("GOAL_fb", "反馈频率", "n/week", "CTRL", "目标设定",
      "教练给目标进展反馈的频次（事前可定的安排）"),
    V("GOAL_src", "目标来源", "1", "CTRL", "目标设定",
      "自定 / 教练指定 / 协商 —— 事前可定的归属安排"),
    V("GOAL_written", "目标书面化", "bool", "CTRL", "目标设定", "是否书面记录并公开"),
    V("GAQ", "目标达成问卷", "1-7", "OBS", "目标设定", "目标承诺/达成感的自评",
      proxy_of="MOT_state", err_mode="达成感是**回溯**自评 ⇒ 被最终结果污染（沾光的记忆重构）"),

    # ---------------- 自我效能 (A2 D10 名③) ----------------
    V("SE_src", "效能信息来源", "1", "CTRL", "自我效能",
      "类别：掌握体验 / 替代经验 / 言语说服 / 生理状态解读（Bandura 四源，事前可选）"),
    V("SE_boost", "效能提升幅度(处方)", "1", "CTRL", "自我效能",
      "通过四源中某一源**设计的**效能提升量（模型输入 φ）"),
    V("SE_state", "自我效能状态", "1", "STATE", "自我效能", "当前任务自我效能（模型内部状态）"),
    V("GSES", "一般自我效能感量表", "1-4", "OBS", "自我效能",
      "10 题自评（跨情境的一般效能）", proxy_of="SE_state",
      err_mode="**一般**效能 ≠ **任务**效能：跨到马拉松配速上时相关性弱 ⇒ 会骗你"),
    V("SEQ", "运动自我效能问卷", "0-100", "OBS", "自我效能",
      "任务特定效能（对完成某距离/配速的信心 0-100）", proxy_of="SE_state",
      err_mode="**双向**：赛前高估（乐观偏差）、赛后低估（结果污染）"),
    V("SE_task_slope", "效能-配速斜率", "1", "DERIV", "自我效能",
      "由 SE_boost 到可持续强度的映射斜率（模型内部派生量）"),

    # ---------------- 心理技能 (A2 D10 名④) ----------------
    V("PSY_skill", "心理技能类别", "1", "CTRL", "心理技能",
      "意象 / 自我对话 / 放松 / 无 —— 事前可定的训练内容"),
    V("n_psy_ses", "心理技能课次", "n", "CTRL", "心理技能", "心理技能训练的课次（剂量）"),
    V("t_psy_ses", "单次课时长", "min", "CTRL", "心理技能", "单次心理技能训练时长"),
    V("PSY_when", "心理技能运用时机", "1", "CTRL", "心理技能",
      "类别：日常训练 / 赛前 / 赛中 —— 事前可定的安排"),
    V("PSY_comb", "多技能组合", "1", "CTRL", "心理技能",
      "同时训练几种技能（组合方式事前可定）"),
    V("IMAG_view", "意象视角", "1", "CTRL", "心理技能",
      "内部(第一人称) / 外部(第三人称) —— 事前可选"),
    V("IMAG_speed", "意象速度", "1", "CTRL", "心理技能", "实时 / 慢速 / 加速 —— 事前可选"),
    V("IMAG_script", "意象脚本覆盖", "%", "CTRL", "心理技能",
      "脚本覆盖的比赛情境比例（起点/中程/极点/终点）"),
    V("ST_type", "自我对话类型", "1", "CTRL", "心理技能",
      "激励型 / 指导型 / 负性 —— 事前可定的措辞类别"),
    V("ST_n", "自我对话次数", "n/次", "CTRL", "心理技能", "每场/每次课使用的自我对话次数"),
    V("REL_type", "放松技术类别", "1", "CTRL", "心理技能",
      "渐进肌肉放松(PMR) / 呼吸控制 / 自生训练 / 无"),
    V("t_relax", "放松时长", "min", "CTRL", "心理技能", "单次放松练习时长"),

    # ---------------- 比赛焦虑 (A2 D10 名⑤) ----------------
    V("ANX_target", "焦虑干预靶点", "1", "CTRL", "比赛焦虑",
      "认知焦虑 / 躯体焦虑 / 自信 —— 事前可定的干预靶"),
    V("ANX_reapp", "重评训练剂量", "n", "CTRL", "比赛焦虑",
      "认知重评（reappraisal）训练的课次 —— 事前可定"),
    V("ANX_taper", "赛前减量期的焦虑管理", "1", "CTRL", "比赛焦虑",
      "减量期（有更多空闲时间）安排的焦虑管理内容"),
    V("ANX_state", "比赛状态焦虑", "1", "STATE", "比赛焦虑", "赛前/赛中的状态焦虑（模型内部状态）"),
    V("CSAI2_cog", "认知焦虑", "9-36", "OBS", "比赛焦虑",
      "CSAI-2 / CSAI-2R 认知焦虑分（赛前当场填）", proxy_of="ANX_state",
      err_mode="⭐ **非单调**：与表现呈个体化倒 U（IZOF）⇒ 同一分值在两个人身上方向相反；"
               "且 **预测区间宽**（Sports 2026 逐字）⇒ 点估计不可外推"),
    V("CSAI2_som", "躯体焦虑", "9-36", "OBS", "比赛焦虑",
      "CSAI-2 / CSAI-2R 躯体焦虑分", proxy_of="ANX_state",
      err_mode="同上；且躯体唤醒与『准备感』共用生理信号 ⇒ 解释方向因人而异"),
    V("CSAI2_sc", "自信", "9-36", "OBS", "比赛焦虑",
      "CSAI-2 / CSAI-2R 自信分（⚠ 方向与焦虑两维**相反**）", proxy_of="SE_state",
      err_mode="⚠ 与 SE 量表**不同构**：CSAI-2 自信是**状态**量，GSES 是**特质**量"),
    V("POMS_ten", "紧张", "T 分", "OBS", "比赛焦虑", "POMS 紧张维",
      proxy_of="ANX_state", err_mode="量表时长是『最近一周』⇒ 与赛前当场状态有**窗口错配**"),
    V("POMS_vig", "活力", "T 分", "OBS", "比赛焦虑", "POMS 活力维（与焦虑**反向**）",
      proxy_of="READINESS", err_mode="活力高 ≠ 疲劳低（两维可同时高）"),
    V("POMS_fat", "疲劳", "T 分", "OBS", "比赛焦虑", "POMS 疲劳维", proxy_of="ATL",
      err_mode="主观疲劳 ≠ 生理疲劳（心理技能可使其脱钩，见 RPE 行）"),
    V("DASS21_anx", "抑郁-焦虑-压力量表 焦虑维", "0-21", "OBS", "比赛焦虑",
      "DASS-21 焦虑维（**特质**口径）", proxy_of="ANX_state",
      err_mode="⚠ 特质 ≠ 状态：DASS 问『过去一周』，赛前当场状态有量级差"),

    # ---------------- 疼痛耐受 / 忍耐 (A2 D10 名⑥) ----------------
    V("PAIN_attn", "疼痛应对策略", "1", "CTRL", "疼痛耐受",
      "类别：注意力转移 / 分离(dissociation) / 接受 / 无 —— 事前可定"),
    V("PAIN_accept", "接受训练剂量", "n", "CTRL", "疼痛耐受",
      "接受取向（ACT 式）训练课次 —— 事前可定"),
    V("NOCICE_alc", "痛觉调制干预", "1", "CTRL", "疼痛耐受",
      "⚠ 与恢复面重叠：冷/薄荷醇/电刺激等**生理**手段归 recovery 包，本表只留**心理**手段"),
    V("HPT_seg", "热痛阈", "degC", "OBS", "疼痛耐受",
      "定量感觉测试(QST)：热刺激首次报告疼痛的温度", proxy_of="PAIN_tol",
      err_mode="⭐ 阈值与耐受是**两个不同量**且方向可以**相反**（Eur J Pain 2019 "
               "doi:10.1002/ejp.1335 实测：力量运动员阈更高、耐力运动员耐更高）"
               "⇒ 拿阈值当耐受会骗你"),
    V("HPTol_seg", "热痛耐受", "degC", "OBS", "疼痛耐受",
      "QST：受试者要求停止加热的温度", proxy_of="PAIN_tol",
      err_mode="受**停止规则**影响（谁喊停、何时喊停）⇒ 更像行为决策而非纯感觉"),
    V("CPM", "条件性痛调制", "1", "OBS", "疼痛耐受",
      "条件刺激前后的痛评分下降幅度（内源镇痛效率）", proxy_of="PAIN_tol",
      err_mode="范式不统一（条件刺激/时长/部位各异）⇒ 跨研究数值不可直接比"),
    V("PCS", "疼痛灾难化量表", "0-52", "OBS", "疼痛耐受",
      "PCS：反复思虑/放大/无助 三维自评", proxy_of="PAIN_tol",
      err_mode="**自报**且与特质焦虑共线 ⇒ 有**共线混杂**，不宜当独立因子"),
    V("FPQ", "恐惧疼痛问卷", "1-5", "OBS", "疼痛耐受", "FPQ-III 自评",
      proxy_of="PAIN_tol", err_mode="测的是**预期**恐惧，与当场耐受常常脱钩"),
    V("RPE_Borg", "主观用力程度", "6-20", "OBS", "疼痛耐受",
      "Borg 6-20 / CR10，赛中间隔报数", proxy_of="INTENSITY",
      err_mode="⭐ **双向脱钩**：心理技能（意象/自我对话）可在**代谢不变**下降低 RPE ⇒ "
               "「RPE 降了」既可能是真适应，也可能只是重标定；反向亦然"),

    # ---------------- 正念 / 接受 ----------------
    V("MIND_type", "正念干预类别", "1", "CTRL", "正念",
      "MBSR / MSPE(运动专项) / 正念-接受-投入(MAC) / 无 —— 事前可定"),
    V("n_mind", "正念课次/周", "n/week", "CTRL", "正念", "每周正式练习课次"),
    V("t_mind", "正念单次时长", "min", "CTRL", "正念", "单次正式练习时长（剂量）"),
    V("d_mind", "正念干预总周数", "week", "CTRL", "正念", "干预持续周数"),
    V("FFMQ", "五因素正念量表", "1-5", "OBS", "正念",
      "FFMQ：观察/描述/有觉知行动/不评判/不反应", proxy_of="MIND_state",
      err_mode="⭐ **练习量≠特质变化**：短期干预可提高自评分而无行为改变（期待效应）"),
    V("MIND_state", "正念状态", "1", "STATE", "正念", "当前正念水平（模型内部状态）"),
    V("MAAS", "正念注意觉知量表", "1-6", "OBS", "正念", "MAAS 15 题自评",
      proxy_of="MIND_state", err_mode="与 FFMQ 因子结构不同 ⇒ ⛔ 两表不可互换"),

    # ---------------- 依从性 (A2 D10 名⑦) ----------------
    V("ADH_plan", "依从性计划", "1", "CTRL", "依从性",
      "事前可定的实施意图（implementation intention：何时/何地/怎么做）"),
    V("LOG_self", "自我记录安排", "1", "CTRL", "依从性", "训练日志/打卡的**事前**安排"),
    V("ADH_support", "社会支持安排", "1", "CTRL", "依从性",
      "训练伙伴/群组/教练跟进的**事前**安排"),
    V("ADH_barrier", "障碍应对计划", "1", "CTRL", "依从性",
      "事前写下的『如果 X 就 Y』清单条数"),
    V("ADH_rate", "依从率", "%", "DERIV", "依从性",
      "完成课次 / 计划课次 —— 由 LOG 与计划定义（模型输入 a）"),
    V("SES_done", "完成课次(自报)", "n", "OBS", "依从性",
      "自报完成的课次", proxy_of="ADH_rate",
      err_mode="⭐ **单向**高估：自报依从率系统性高于客观记录（回忆偏差 + 社会期望）"),
    V("DROP_rate", "退出率", "%", "OBS", "依从性",
      "干预研究中途退出比例（客观可数）", proxy_of="ADH_rate",
      err_mode="退出者不填问卷 ⇒ 分析样本里依从**系统性偏高**（幸存者偏差）"),
    V("TQR", "训练质量评分", "1-10", "OBS", "依从性", "教练对单次课质量的评分",
      proxy_of="ADH_rate", err_mode="与『完成』不同：**完成 ≠ 达标**，两口径常被混为一谈"),

    # ---------------- 与 A3 的状态接口（本包**只读**这几个量）----------------
    V("CTL_psy", "心理面作用后的慢性负荷", "AU", "DERIV", "接口",
      "Ω_A/Ω_S/Ω_P 作用后经 A3 impulse_response 得到的 CTL"),
    V("ATL_psy", "心理面作用后的急性负荷", "AU", "DERIV", "接口", "同上，ATL"),
    V("perf_index", "可承受强度指数", "1", "DERIV", "接口",
      "由各心理增益相乘得到（1.0 = 无干预）—— 事实断言读它"),
)

# ⭐ A2 §2 的 D10 行逐字点名的那些名字 —— 它们必须**各自**成为一个 group。
#   这是一条**计数闸**（run_psychology.check_coverage）：任何一个名字掉出词表 ⇒ rc != 0。
#   ⚠ 与 ext/recovery 的 VOCAB_REQUIRED_GROUPS 同形。
VOCAB_REQUIRED_GROUPS = ("动机", "目标设定", "自我效能", "心理技能", "比赛焦虑",
                         "疼痛耐受", "正念", "依从性", "接口")


# ======================================================================
# 1. 剂量-响应
# ======================================================================
@dataclass(frozen=True)
class DoseResponse:
    """分段线性剂量-响应。⛔ 不用 sigmoid —— sigmoid 没有真正的阈值，故无法回答
    「低于它无效应」这个问题（准则 06：判据必须有能为假的输入）。"""
    key: str
    channel: str          # PERF | ATL | RPE | ANX —— 它作用在哪个量上
    dose_unit: str
    d_min: float          # 阈值：d <= d_min ⇒ 效应**恰好**为 0
    d_sat: float          # 饱和：d >= d_sat ⇒ 效应**恰好**为 e_max
    e_max: float
    thr_prov: str         # LIT | PRED
    thr_src: str
    sat_prov: str
    sat_src: str
    polarity: int = +1    # +1: 剂量越大越"好"  -1: 剂量越大越"有害"

    def e(self, d: float) -> float:
        if d != d and d is not None:      # NaN guard
            raise ValueError(f"{self.key}: NaN dose")
        if d <= self.d_min:
            return 0.0
        if d >= self.d_sat:
            return self.e_max
        return self.e_max * (d - self.d_min) / (self.d_sat - self.d_min)

    def __post_init__(self) -> None:
        if not (self.d_min < self.d_sat):
            raise ValueError(f"{self.key}: need d_min < d_sat")
        if self.e_max <= 0:
            raise ValueError(f"{self.key}: need e_max > 0")


# ----------------------------------------------------------------------
# 出处标签：
#   LIT  = 一手文献（本轮**逐字**读到摘要原文，见 README §出处）
#   PRED = **本模型作出的可测预测**（⛔ 不许伪装成文献值，准则 08）
# ----------------------------------------------------------------------
DOSE_RESPONSES: Dict[str, DoseResponse] = {
    # ---- 意象：唯一有一条**定量**一手效应量的心理技能 ----
    # IRSEP 2020 (doi:10.1080/1750984x.2020.1780627) 逐字：
    #   "The overall effect of imagery interventions was medium in magnitude with
    #    d = 0.431 (95% CI [0.298, 0.563])."
    "imagery_gain": DoseResponse(
        key="imagery_gain", channel="PERF", dose_unit="session",
        d_min=1.0, d_sat=8.0, e_max=0.431,
        thr_prov="PRED",
        thr_src="模型预测：< 1 次课不构成干预（⛔ 该 meta 未报告剂量-响应曲线）",
        sat_prov="LIT",
        sat_src="⭐ e_max 锚 = Int Rev Sport Exerc Psychol 2020 "
                "doi:10.1080/1750984x.2020.1780627 的合并效应量 d=0.431 [0.298, 0.563]；"
                "⚠ 饱和**剂量**（8 次课）仍是 PRED —— 该 meta 只给了合并 d，未给剂量-响应曲线",
        polarity=+1),
    # ---- 自我对话 / 目标设定：有**方向**支持（McCormick 2015 逐字），⛔ 无独立效应量 ----
    "selftalk_gain": DoseResponse(
        key="selftalk_gain", channel="PERF", dose_unit="session",
        d_min=1.0, d_sat=8.0, e_max=0.30,
        thr_prov="PRED", thr_src="模型预测：同 imagery_gain 的阈值形状",
        sat_prov="PRED",
        sat_src="模型预测 e_max=0.30：⛔ 本包**未取得**自我对话的独立一手效应量 "
                "（McCormick 2015 只给方向性结论）⇒ 该值不可当作文献值引用",
        polarity=+1),
    "goalset_gain": DoseResponse(
        key="goalset_gain", channel="PERF", dose_unit="session",
        d_min=1.0, d_sat=6.0, e_max=0.34,
        thr_prov="PRED", thr_src="模型预测：同 imagery_gain 的阈值形状",
        sat_prov="PRED",
        sat_src="模型预测 e_max=0.34：⛔ 未取得独立一手效应量（IRSEP 2021 逐字说证据"
                "在 goal characteristics 上『mixed』）⇒ 该值不可当作文献值引用",
        polarity=+1),
    # ---- 正念：对**情绪调节**有定量一手值（⚠ 该结局是情绪调节，⛔ 不是配速）----
    # Frontiers in Psychology 2026 (doi:10.3389/fpsyg.2026.1875000) 逐字：
    #   "Mindfulness interventions produced a statistically significant, moderate
    #    effect on athletes' emotion regulation (Hedges' g = 0.81, 95% CI [0.51, 1.11])."
    "mindfulness_gain": DoseResponse(
        key="mindfulness_gain", channel="PERF", dose_unit="min/session",
        d_min=10.0, d_sat=30.0, e_max=0.81,
        thr_prov="PRED",
        thr_src="模型预测：< 10 min 单次练习不构成正式干预（⛔ 无文献阈值）",
        sat_prov="LIT",
        sat_src="⭐ e_max 锚 = Front Psychol 2026 doi:10.3389/fpsyg.2026.1875000 的 "
                "Hedges g=0.81 [0.51, 1.11]（7 studies / 273 participants）；"
                "⚠ 该结局是 emotion regulation，⛔ 不是运动表现 ⇒ 本通道是把**情绪调节**的"
                "效应量**外推（EXTRAPOLATED）**到 PERF；饱和剂量（30 min）仍是 PRED",
        polarity=+1),
    # ---- 心理疲劳：**方向**有一手支持，幅度 PRED ----
    # McCormick 2015 (doi:10.1007/s40279-015-0319-6) 逐字：
    #   "mental fatigue undermines endurance performance"
    "mentalfatigue_loss": DoseResponse(
        key="mentalfatigue_loss", channel="PERF", dose_unit="min",
        d_min=15.0, d_sat=45.0, e_max=0.35,
        thr_prov="PRED",
        thr_src="模型预测：< 15 min 认知负荷任务不足以诱发心理疲劳 "
                "（⚠ 本轮未取得一手阈值；45 min 是常规诱导时长量级）",
        sat_prov="PRED", sat_src="模型预测 e_max=0.35（⛔ 无文献值，待检验）",
        polarity=-1),
    # ---- 口头鼓励 / 头对头：**方向**有一手支持，幅度 PRED ----
    "verbenc_gain": DoseResponse(
        key="verbenc_gain", channel="PERF", dose_unit="1 (存在)",
        d_min=0.0, d_sat=1.0, e_max=0.10,
        thr_prov="PRED", thr_src="模型预测：这是一个**存在性**剂量（0/1），无阈值",
        sat_prov="PRED", sat_src="模型预测 e_max=0.10（⛔ 无文献值；"
                                 "McCormick 2015 逐字只说 'can have a beneficial effect'）",
        polarity=+1),
    "headtohead_gain": DoseResponse(
        key="headtohead_gain", channel="PERF", dose_unit="1 (存在)",
        d_min=0.0, d_sat=1.0, e_max=0.15,
        thr_prov="PRED", thr_src="模型预测：存在性剂量，无阈值",
        sat_prov="PRED", sat_src="模型预测 e_max=0.15（⛔ 无文献值；"
                                 "⚠ 其**机制**在 D11 包（博弈/配速）里被重新处理",
        polarity=+1),
    # ---- 自我效能：**方向**有强理论支持，幅度 PRED ----
    "se_ceiling": DoseResponse(
        key="se_ceiling", channel="PERF", dose_unit="1 (效能提升)",
        d_min=0.0, d_sat=0.20, e_max=0.12,
        thr_prov="PRED",
        thr_src="模型预测：这是一个**线性通道**（无阈值）：效能提升 0 则效应 0",
        sat_prov="PRED",
        sat_src="模型预测 e_max=0.12：效能提升 +0.20（量表单位）处饱和 "
                "（⛔ 无文献值；2026 Beijing 马拉松研究 doi:10.3389/fspor.2026.1765908 "
                "只给出『自我效能经流畅中介影响主观表现』的**结构**，n=542，"
                "⛔ 未给效应量，且结局是**主观**表现）",
        polarity=+1),
}


def dose_response(key: str) -> DoseResponse:
    return DOSE_RESPONSES[key]


# ======================================================================
# 2. 疼痛画像（Eur J Pain 2019 doi:10.1002/ejp.1335 的**方向**，幅度 PRED）
# ======================================================================
# ⚠ 这是**模型输入**（可被喂靶覆盖），⛔ 不是期望值。期望（方向）住在 facts_psychology.PUB_*。
PAIN_PROFILE: Dict[str, Dict[str, float]] = {
    #                 HPT   HPTol  fear   pain_rating
    "endurance": {"HPT": 1.00, "HPTol": 1.15, "fear": 0.80, "pain": 0.85, "CPM": 1.20},
    "strength":  {"HPT": 1.08, "HPTol": 1.02, "fear": 1.00, "pain": 0.90, "CPM": 0.95},
    "control":   {"HPT": 0.96, "HPTol": 0.95, "fear": 1.05, "pain": 1.00, "CPM": 0.90},
}


@dataclass
class PsyParams:
    """A3 的 `Params` **+** 心理面自己的可调量。

    ⛔ 设计约束（准则 10）：**每一个"本模型没有文献值"的常数都必须住在这里**，
       否则它既不能被喂靶、也就不能被证伪 —— 一条不可喂靶的常数 = 一条不可证伪的断言。
    `base` 之外的所有字段都必须在 `BAD_INPUTS` 里至少出现一次（run_psychology 断言）。
    """
    base: M.Params = field(default_factory=M.Params)
    # ⚠ 口径（与 ext/recovery 的 RecParams 逐字同构）：**默认值 = 参考场景的剂量**，
    #   ⛔ 不是"无干预"。每条事实都拿 `pp.<knob>` 当**处置臂**、拿一个显式构造的
    #   对照臂去比 —— 所以参考剂量为 0 的旋钮会让那条事实**恒真**（无法被喂红）。
    #   ⇒ 凡是要被断言方向的旋钮，默认值都必须落在**效应不为零**的那一侧。
    # ---- 心理技能剂量 ----
    n_psy_ses: float = 6.0        # 心理技能课次（DOE 的横轴）
    # ⭐ 参考场景：单次 30 min（= saturation 剂量 ⇒ 锚值落在发表 CI 内 ⇒ 见 F-P9）。
    #   20 min 会让参考场景的增益 0.405 **落在**发表 CI [0.51, 1.11] **之外** ⇒ 参考场景
    #   本身就与文献不符。
    t_mind_min: float = 30.0      # 正念单次时长（min）
    # ⭐ 参考场景：赛前 30 min 认知负荷（心理疲劳的**处置臂**；模型 d_sat=45）
    mf_pre_min: float = 30.0
    # ---- 自我效能 ----
    # ⭐ 效能提升幅度。**参考场景 = 运动员已做该干预**（与 `n_psy_ses=6.0` 同一约定：
    #   默认值是"参考场景剂量"，⛔ 不是"无干预"）。0.20 恰在 se_ceiling 的 d_sat=0.20 上
    #   ⇒ 参考场景下效能增益 = e_max = 0.12（饱和）。喂靶设 0.0 ⇒ 那条效能事实变红。
    eff_phi: float = 0.20
    # ---- Ω_A 依从 ----
    # ⭐ 参考场景：依从率 0.75（⚠ 0.75 是本包**选定的参考点**，⛔ 不是一手测量值；
    #   选非 1.0 是为了让 Ω_A 通道在参考场景下**不为恒等** ⇒ 那条事实可被喂红）。
    adherence_a: float = 0.75
    # ---- Ω_S 上限 ----
    ceiling_load: float = 1e9     # 可持续强度上限（默认 1e9 ⇒ 恒等；⛔ 不是 0）
    # ---- Ω_P 努力耐受限 ----
    rpe_int: float = 6.0          # RPE 截距（Borg 6-20 的下界）
    rpe_slope: float = 0.14       # RPE 斜率（0.14 ⇒ w=100 时为 20）
    # ⭐ 参考场景：RPE 上限 13（Borg 口径 'somewhat hard'）。⚠ 13 是本包**选定的参考点**，
    #   ⛔ 不是一手阈值；选 13（而非 Borg 满量程 20）是为了让 Ω_P 在参考场景下**真的咬住**。
    rpe_cap: float = 13.0
    # ---- RPE 中介通道（McCormick 2015 那句的**可执行版本**）----
    rpe_channel_open: bool = True   # 关掉它 ⇒ 所有心理技能效应**必须恰好为 0**
    rpe_bypass_gain: float = 0.0    # ⭐ 旁路：非零 ⇒ 即使通道关闭效应仍泄漏 ⇒ 断言会红
    # ---- 多技能组合规则 ----
    multi_skill_rule: str = "max"   # "max"(模型预测) | "sum"(被喂靶用来证伪)
    goal_type_gain: float = 0.0     # ⭐ 结构性：目标**类型**本身不带增益（见 README §5）
    # ⭐ 依从×技能的交叉项。默认 0.0 ⇒ perf_index 对 (a, skills) **可分离**（见 LIMIT 事实）。
    #   ⚠ 这个旋钮是**限制事实的入口条件探针**（与 A3 恢复面 `volume_curvature` 同族）：
    #     默认 0 使得「限制存在」这句话可断言；把它改成非零 ⇒ 限制消失 ⇒ 那条事实变红。
    adh_skill_coupling: float = 0.0
    # ---- 个体化先验（A4 L8）----
    tau2_ind: float = 1.0           # 个体间方差 τ²
    sig2_within: float = 1.0        # 个体内方差 σ²
    # ---- 焦虑的**发表量作为模型输入**（与 recovery 的 ox_male_g_per_min 同一约定：
    #      一手数值一旦进了模型就是**输入**，⛔ 不是期望；期望住 facts 的 PUB_*）----
    # CSAI-2 meta (Sports 2026 doi:10.3390/sports14080334) Table 2 的 CA 行逐字：
    #   g = -0.52, 95% CI [-0.78, -0.26]  ⇒ CI 半宽 0.26 ; Tau^2 = 0.32
    anx_ci_half_pub: float = 0.26
    anx_tau2_pub: float = 0.32
    # 同一张表的 SA 行逐字：g = -0.37, 95% CI [-0.61, -0.13] => CI 半宽 0.24 ;
    #   Tau^2 = 0.25 ; PI [-1.44, 0.71] => 左半宽 1.07（右半宽 1.08，取整差）
    anx_sa_ci_half_pub: float = 0.24
    anx_sa_tau2_pub: float = 0.25
    # ---- 焦虑（IZOF）----
    anx_model: str = "izof"         # "izof"(倒U) | "linear"(全局单调 —— 被喂靶用来证伪)
    izof_width: float = 8.0         # 倒 U 的宽度（⚠ 个体化参数）
    izof_opt: float = 12.0          # 参考个体 A 的最优唤醒（个体化参数；⛔ 不是全体常数）
    # ⭐ 焦虑的**时间常数**。默认 0.0 ⇒ 焦虑是**静态标量**（⛔ 没有时间演化）；
    #   非零 ⇒ 模型能表示赛前焦虑的时间过程 ⇒ 「无动力学」那条 LIMIT 事实变红。
    anx_dyn_tau: float = 0.0
    # ---- 疼痛画像的**覆盖入口**（喂靶用）----
    pain_mod: Dict[str, Dict[str, float]] = field(default_factory=dict)
    # ---- MDP（动机=奖励）----
    # ⚠ ⛔ 这里**没有** mdp_gamma：有限时域 + 固定步数 ⇒ γ=1（模块常数 GAMMA）。
    #   留一个 γ 旋钮会变成一个**死参数**（它不影响任何断言，⛔ 不可证伪的常数）。
    # ⭐ 参考场景：中间目标奖励**开启**（c=1.0）。⚠ 若默认 0.0，"检查点奖励会移动策略"
    #   那条事实在参考场景下**恒真**（两支完全相同）⇒ 不可喂红。见 F-P14。
    mdp_bonus_c: float = 1.0
    mdp_slack: float = 0.0          # 检查点达标时限的松紧（0 = 按均匀配速的期望时间设限）
    mdp_checkpoints: Tuple[int, ...] = (2, 4, 6)
    mdp_n_seg: int = 6
    mdp_energy: int = 20
    # ---- 元（喂靶用）----
    drs_override: Dict[str, Dict] = field(default_factory=dict)

    def drs(self) -> Dict[str, DoseResponse]:
        return dose_responses(**self.drs_override)


def dose_responses(**over: Dict) -> Dict[str, DoseResponse]:
    """注册表的一份副本，可**逐条**覆盖字段（⛔ 只给喂靶用，⛔ 不改生产默认）。"""
    out: Dict[str, DoseResponse] = {}
    for k, dr in DOSE_RESPONSES.items():
        o = over.get(k)
        out[k] = dataclasses.replace(dr, **o) if o else dr
    return out


def pain_profile(group: str, pp: Optional["PsyParams"] = None) -> Dict[str, float]:
    """疼痛画像；`pain_mod` 逐组逐键覆盖（喂靶入口）。未知组 ⇒ 抛异常（⛔ 不静默）。"""
    if group not in PAIN_PROFILE:
        raise KeyError(f"pain_profile: no such group {group!r}")
    out = dict(PAIN_PROFILE[group])
    if pp is not None:
        for g, kv in (pp.pain_mod or {}).items():
            if g != group:
                continue
            for k, v in kv.items():
                if k not in out:
                    raise KeyError(f"pain_mod[{g!r}]: no such key {k!r}")
                out[k] = v
    return out


# ======================================================================
# 3. 算子族  Ω_A · Ω_S · Ω_P
# ======================================================================
@dataclass
class OpTrace:
    """算子作用后的轨迹 + 诊断。"""
    label: str
    days: List[int] = field(default_factory=list)
    load_in: List[float] = field(default_factory=list)
    load_out: List[float] = field(default_factory=list)
    ctl: List[float] = field(default_factory=list)
    atl: List[float] = field(default_factory=list)
    tsb: List[float] = field(default_factory=list)
    dose: float = 0.0
    effect: float = 0.0
    theta: Dict[str, float] = field(default_factory=dict)


def _trace_from_loads(label: str, loads_out: Sequence[float], loads_in: Sequence[float],
                      dose: float, effect: float, theta: Dict[str, float],
                      params: Optional[M.Params] = None) -> OpTrace:
    p = params or M.Params()
    states = M.impulse_response(loads_out, tau1=p.tau1, tau2=p.tau2)
    return OpTrace(label=label,
                   days=[s.day for s in states],
                   load_in=[float(w) for w in loads_in],
                   load_out=[float(w) for w in loads_out],
                   ctl=[s.ctl for s in states],
                   atl=[s.atl for s in states],
                   tsb=[s.tsb for s in states],
                   dose=dose, effect=effect, theta=theta)


def sustainable_load_trace(loads: Sequence[float], pp: "PsyParams",
                          params: Optional[M.Params] = None) -> OpTrace:
    """Omega_S with the model's **own** ceiling (`pp.ceiling_load`).

    ⚠ Why this function exists: `ceiling_load` was declared but never consumed --
    a constant that is *recorded in the deliverable* yet cannot be fed red is an
    unfalsifiable assertion.  Routing Omega_S through it here makes the knob live.
    Reference value 1e9 >= max(load) => the operator is the identity (see F-P16).
    """
    return op_ceiling(loads, pp.ceiling_load, params)


def rpe_of(w: float, pp: "PsyParams") -> float:
    """RPE(w) = rpe_int + rpe_slope·w（Borg 6-20 口径的线性重标定）。"""
    return pp.rpe_int + pp.rpe_slope * float(w)


def op_adherence(loads: Sequence[float], a: float,
                 params: Optional[M.Params] = None) -> OpTrace:
    """Ω_A —— 依从稀释：`w_t -> a·w_t`。症状：整条轨迹**等比缩放**，形状不变。

    ⭐ 这不是修辞：A3 的 `impulse_response` 对 `w` 是**线性**的 ⇒ CTL/ATL 逐点 == a·基线。
       见 `check_operator_laws` L8（把这条线性性当成一条**可独立复核**的断言）。
    """
    if not (0.0 <= a <= 1.0):
        raise ValueError(f"adherence a must be in [0,1], got {a}")
    out = [a * float(w) for w in loads]
    return _trace_from_loads("Omega_A/adherence", out, loads, a, 1.0 - a,
                             {"a": a}, params)


def op_ceiling(loads: Sequence[float], cap: float,
               params: Optional[M.Params] = None) -> OpTrace:
    """Ω_S —— 效能上限：`w_t -> min(w_t, cap)`。症状：只**削顶**，⛔ 不产生 0。"""
    out = [min(float(w), float(cap)) for w in loads]
    mx = max((float(w) for w in loads), default=0.0)
    return _trace_from_loads("Omega_S/ceiling", out, loads, cap,
                             1.0 if cap >= mx else max(0.0, 1.0 - cap / mx) if mx else 0.0,
                             {"cap": float(cap), "max_load": mx}, params)


def op_truncate(loads: Sequence[float], cap_rpe: float, pp: "PsyParams",
                params: Optional[M.Params] = None) -> OpTrace:
    """Ω_P —— 努力耐受限：`w_t -> w_t` 若 RPE(w_t) <= cap，否则 `w_t -> 0`。

    症状：整日**清零**（二值），而**前段逐位不动**。
    ⭐ 与 Ω_S 的可区分点：`count(load_out == 0)` 在 Ω_P 下 > 0、在 Ω_S 下 == 0。
       ⇒ 观测到「有整日归零」即排除 Ω_S（见 L7）。
    """
    out: List[float] = []
    n_zero = 0
    for w in loads:
        if rpe_of(w, pp) <= cap_rpe:
            out.append(float(w))
        else:
            out.append(0.0)
            n_zero += 1
    return _trace_from_loads("Omega_P/rpe_truncate", out, loads, cap_rpe,
                             1.0 - n_zero / max(1, len(out)),
                             {"rpe_cap": float(cap_rpe), "n_zeroed": float(n_zero)},
                             params)


# ======================================================================
# 4. 表现的**心理增益**（perf_index）—— 事实断言读它
# ======================================================================
SKILLS: Tuple[str, ...] = ("imagery", "selftalk", "goalset")
_SKILL_DR = {"imagery": "imagery_gain", "selftalk": "selftalk_gain",
             "goalset": "goalset_gain"}


def skill_gain(skill: str, pp: "PsyParams") -> float:
    """单技能在**当前剂量**下的增益（分数）。⛔ 经 RPE 中介通道。"""
    if skill not in _SKILL_DR:
        raise KeyError(f"skill_gain: no such skill {skill!r}")
    drs = pp.drs()
    g = drs[_SKILL_DR[skill]].e(pp.n_psy_ses)
    if not pp.rpe_channel_open:
        # ⭐ McCormick 2015 逐字：「Interventions that influenced perception of effort
        #   consistently affected endurance performance」⇒ 把 RPE 通道当**唯一**通路。
        #   通道关闭 ⇒ 效应必须**恰好**为 0（⛔ 不是"变小"）。
        return pp.rpe_bypass_gain
    return g


def multi_skill_gain(skills: Sequence[str], pp: "PsyParams") -> float:
    """多技能组合。⭐ 模型规则 = **max**（⛔ 不是 sum）—— 这是一条**可证伪的预测**：
    McCormick 2015 逐字「it is unclear whether learning multiple psychological skills is
    more beneficial than learning one psychological skill」⇒ 模型押「**次可加**」。
    喂靶把 `multi_skill_rule="sum"` ⇒ L9 变红（即该预测被换掉时会红）。
    """
    gs = [skill_gain(s, pp) for s in skills]
    if not gs:
        return 0.0
    if pp.multi_skill_rule == "max":
        return max(gs)
    if pp.multi_skill_rule == "sum":
        return sum(gs)
    raise ValueError(f"multi_skill_rule must be 'max'|'sum', got {pp.multi_skill_rule!r}")


def perf_index(pp: "PsyParams", skills: Sequence[str] = SKILLS) -> float:
    """可承受强度指数。1.0 = 无干预。

    = (1 + 技能增益) · (1 + 效能增益) · (1 + 正念增益) · (1 − 心理疲劳损失)
      · (1 + 口头鼓励) · (1 + 头对头)
    ⚠ 每一项都来自它自己的 DoseResponse；⇒ 删掉任一通道，对应的 L 会红。

    ⭐ 心理疲劳项读 DoseResponse 自己的 `polarity`（⛔ 不写死符号）：
      polarity<0 ⇒ 该项是**损失**（乘 1−e）；polarity>0 ⇒ 被误标成增益。
      喂靶把 polarity 翻正 ⇒ 「方向为负」那条事实变红。
    """
    drs = pp.drs()
    g_skill = multi_skill_gain(skills, pp)
    g_se = drs["se_ceiling"].e(pp.eff_phi) if pp.rpe_channel_open else pp.rpe_bypass_gain
    g_mind = drs["mindfulness_gain"].e(pp.t_mind_min) if pp.rpe_channel_open else 0.0
    dr_mf = drs["mentalfatigue_loss"]
    m_mf = dr_mf.e(pp.mf_pre_min)
    g_ve = drs["verbenc_gain"].e(1.0)
    g_h2h = drs["headtohead_gain"].e(1.0)
    idx = (1.0 + g_skill) * (1.0 + g_se) * (1.0 + g_mind)
    idx *= (1.0 + dr_mf.polarity * m_mf)      # polarity=-1 ⇒ (1−e)；翻正 ⇒ (1+e) ⇒ 事实变红
    idx *= (1.0 + g_ve) * (1.0 + g_h2h)
    idx *= (1.0 + pp.goal_type_gain)          # ⛔ 默认 0：类型本身不带增益
    if not pp.rpe_channel_open:
        # 技能/效能/正念三者已按通道关闭处理；鼓励与头对头**不经过** RPE 通道
        # （它们是**外部**刺激，不是知觉重标定）—— 这一点由 L8 双向断言钉住。
        idx = (1.0 + pp.rpe_bypass_gain) * (1.0 + dr_mf.polarity * m_mf)
        idx *= (1.0 + g_ve) * (1.0 + g_h2h)
        idx *= (1.0 + pp.goal_type_gain)
    # ⭐ 依从 × 技能的交叉项（默认 0 ⇒ 可分离）。
    idx *= (1.0 + pp.adh_skill_coupling * pp.adherence_a * g_skill)
    return idx


def anxiety_series(pp: "PsyParams", anx0: float = 25.0, n: int = 10,
                   dt: float = 1.0) -> List[float]:
    """赛前焦虑的**时间序列**。⭐ 默认 `anx_dyn_tau<=0` ⇒ 常数序列（无动力学）。

    模型**没有**焦虑的动力学 —— 这是一条被写下来的 LIMIT（README §6）：
      焦虑只是**静态输入**，⛔ 不是状态。`anx_dyn_tau>0` 才给出指数弛豫
      `opt + (anx0-opt)·exp(-t/τ)`。喂靶把它设成非零 ⇒ 那条 LIMIT 事实变红。
    """
    if n < 2:
        raise ValueError("anxiety_series needs n >= 2")
    if pp.anx_dyn_tau <= 0.0:
        return [anx0] * n
    opt = pp.izof_opt
    return [opt + (anx0 - opt) * math.exp(-(k * dt) / pp.anx_dyn_tau)
            for k in range(n)]


# ======================================================================
# 5. 焦虑：个体化倒 U（IZOF）—— 一条**不许全局单调**的断言
# ======================================================================
def izof_perf(anx: float, opt: float, width: float) -> float:
    """个体化倒 U：`1 - ((anx-opt)/width)^2`。opt 是**个体**参数 ⇒ 同一 anx 下符号可相反。"""
    if width <= 0:
        raise ValueError("izof width must be > 0")
    return 1.0 - ((anx - opt) / width) ** 2


def anx_perf_bias(anx: float, pp: "PsyParams", opt: Optional[float] = None) -> float:
    """焦虑对表现的偏差（>0 有帮助，<0 有害）。`anx_model="linear"` ⇒ 全局单调（被喂靶证伪）。"""
    o = pp.izof_opt if opt is None else opt
    if pp.anx_model == "izof":
        return izof_perf(anx, o, pp.izof_width)
    if pp.anx_model == "linear":
        return (o - anx) / pp.izof_width
    raise ValueError(f"anx_model must be 'izof'|'linear', got {pp.anx_model!r}")


def anx_perf_slope(anx: float, pp: "PsyParams", opt: Optional[float] = None) -> float:
    """⭐ 焦虑对表现的**斜率**（d perf / d anx）。IZOF 的**可证伪内容**在斜率上，⛔ 不在水平上。

    ⚠ 为什么不能用「水平」：倒 U 相对**自己**的峰永远是 ≤ 0 ⇒ 拿水平判符号会得到一个
      **恒同号**的结果（本文件第一版就是这样，L15 因此假红）。
      正确的口径：**同一个焦虑水平**下，两个 opt 不同的个体，斜率**符号相反**
      （一个在最优**之前**、一个在**之后**）—— 这正是 IZOF 的那句话。
    """
    o = pp.izof_opt if opt is None else opt
    if pp.anx_model == "izof":
        return -2.0 * (anx - o) / (pp.izof_width ** 2)
    if pp.anx_model == "linear":
        return -1.0 / pp.izof_width          # ⛔ 与 opt 无关 ⇒ 全局同号 ⇒ 被排除
    raise ValueError(f"anx_model must be 'izof'|'linear', got {pp.anx_model!r}")


def re_pi_halfwidth(ci_half: float, tau2: float, z: float = 1.96) -> float:
    """⭐ 随机效应 meta 的 95% **预测区间**半宽，从**同一行**的 CI 半宽与 τ² 算出来。

        PI_half = z·sqrt(τ² + SE²),   SE = CI_half / z

    ⛔ 不是置信区间（CI_half = z·SE），也**没有自由参数** —— 两个量都取自同一张表。
    ⇒ 它是把 Sports 2026 那句『Prediction intervals were wide』**落成一个可算、可核的数**：
       预测区间 ⊃ 置信区间，且「PI 跨零而 CI 不跨零」是一条**双向可判**的断言。
    """
    if ci_half <= 0:
        raise ValueError("ci_half must be > 0")
    if tau2 < 0:
        raise ValueError("tau2 must be >= 0")
    se = ci_half / z
    return z * math.sqrt(tau2 + se * se)


def anxiety_pi_width(pp: "PsyParams") -> float:
    """模型**自己**的个体层 95% 预测区间半宽 = 1.96·sqrt(τ²_ind + σ²_within)。

    ⚠ 它与 `re_pi_halfwidth` 是**两条不同的通路**：后者按发表表的 τ² 复算发表的 PI，
      前者按本模型自己的方差假设给出个体层 PI。模型必须**更宽**（保守）—— 见 F-P10。
    """
    if pp.tau2_ind < 0 or pp.sig2_within < 0:
        raise ValueError("tau2_ind / sig2_within must be >= 0")
    return 1.96 * math.sqrt(pp.tau2_ind + pp.sig2_within)


# ======================================================================
# 6. 个体化先验（A4 L8）：闭式 vs 数值层次模型
# ======================================================================
def shrinkage_factor(n: float, tau2: float, sig2: float = 1.0) -> float:
    """正态-正态层次模型里，个体均值**吸收**个体观测的比例 = n/(n + σ²/τ²)。

    ⚠ 与 A4 L8 写的 `n/(n+τ²)` 同形 —— 那是 σ²=1 的口径。本文件把 σ² 显式留着，
      并由 `hierarchical_posterior_mean_numeric` **独立**算出同一个比例（两条通路）。
    """
    if n < 0:
        raise ValueError("n must be >= 0")
    if tau2 <= 0:
        raise ValueError("tau2 must be > 0")
    if sig2 <= 0:
        raise ValueError("sig2 must be > 0")
    return n / (n + sig2 / tau2)


def hierarchical_posterior_mean_numeric(xbar: float, n: float, mu0: float,
                                        tau2: float, sig2: float) -> float:
    """数值通路：精度加权的后验均值（⛔ 不使用 shrinkage_factor 的闭式）。"""
    prec_data = n / sig2
    prec_prior = 1.0 / tau2
    return (prec_data * xbar + prec_prior * mu0) / (prec_data + prec_prior)


def shrinkage_weight_numeric(xbar: float, n: float, mu0: float,
                             tau2: float, sig2: float) -> float:
    """把数值后验均值反解成 `w·x̄ + (1-w)·μ0` 的那个 w（⚠ 用两个探针点解出来，⛔ 不复用闭式）。"""
    a = hierarchical_posterior_mean_numeric(0.0, n, 0.0, tau2, sig2)
    b = hierarchical_posterior_mean_numeric(1.0, n, 0.0, tau2, sig2)
    return b - a


# ======================================================================
# 7. 动机 MDP（A4 L5）—— 有限时域，逆向归纳，potential shaping 的可证伪断言
# ======================================================================
SPEEDS: Tuple[float, ...] = (1.00, 1.25, 1.60)      # 每段覆盖的距离单位
BASE_COST: Tuple[float, ...] = (2.0, 3.0, 5.0)      # 每段能量消耗
LOW_E_THRESHOLD: float = 6.0                        # 剩余能量低于它 ⇒ 中/快额外耗能 1
T_QUANT: float = 0.025                              # 时间离散单位（1.0/0.8/0.625 都是它的整数倍）
# 有限时域 + 固定步数 ⇒ γ=1。⭐ 它是**模块常数**，⛔ 不是 PsyParams 的旋钮 ——
# 一个不影响任何断言的 γ 旋钮会变成死参数（不可证伪的常数）。
GAMMA: float = 1.0


def seg_time(a: int) -> float:
    return 1.0 / SPEEDS[a]


def seg_cost(a: int, e: float) -> float:
    c = BASE_COST[a]
    if a >= 1 and e < LOW_E_THRESHOLD:
        c += 1.0
    return c


def t_bins(n_seg: int = 6) -> int:
    """最大可能用时 = n_seg / min(speed)。默认 6 段 ⇒ 6.0 时间单位 ⇒ 240 个 0.025 格。

    ⚠ 它**必须**跟着 `pp.mdp_n_seg` 走：第一版把 6.0 写死 ⇒ 改 n_seg 会让检查点索引
      落到时域之外而**静默无事发生**（一条看起来在工作、实际恒真的闸）。
    """
    return int(round(n_seg / min(SPEEDS) / T_QUANT)) + 1


def build_states(n_seg: int, energy: int) -> List[Tuple[int, int, int]]:
    """状态 = (段号 i, 剩余能量 e, 已用时间格 t)。有限 ⇒ 可精确逆向归纳。"""
    nt = t_bins(n_seg)
    out: List[Tuple[int, int, int]] = []
    for i in range(n_seg + 1):
        for e in range(energy + 1):
            for t in range(nt):
                out.append((i, e, t))
    return out


def deadline_of(k: int, slack: float) -> float:
    """检查点 k 的达标时限 = k · (均匀中速每段用时) · (1+slack)。"""
    return k * seg_time(1) * (1.0 + slack)


def _reward(i: int, e: int, t: int, a: int, pp: "PsyParams") -> float:
    """奖励 = −用时 + （中间目标奖励：落在检查点上且**达标**时 +c）。"""
    tt = t * T_QUANT + seg_time(a)
    r = -seg_time(a)
    if pp.mdp_bonus_c != 0.0 and (i + 1) in pp.mdp_checkpoints:
        if tt <= deadline_of(i + 1, pp.mdp_slack) + 1e-12:
            r += pp.mdp_bonus_c
    return r


def backward_induction(pp: "PsyParams") -> Dict[Tuple[int, int, int], Tuple[float, List[float]]]:
    """精确求解（有限时域 ⇒ 逆向归纳 = 精确，⛔ 不用迭代近似）。

    返回 {state: (V, [Q_a for a in range(3)])}。不可行动作 Q = −inf。
    """
    n_seg = pp.mdp_n_seg
    E = pp.mdp_energy
    nt = t_bins(pp.mdp_n_seg)
    V: Dict[Tuple[int, int, int], float] = {}
    Q: Dict[Tuple[int, int, int], List[float]] = {}
    # 终局：i == n_seg ⇒ 价值 0（⛔ 不奖励"完赛"本身 —— 那样会把"完赛 vs 不完赛"混进来）
    for e in range(E + 1):
        for t in range(nt):
            V[(n_seg, e, t)] = 0.0
            Q[(n_seg, e, t)] = [0.0, 0.0, 0.0]
    for i in range(n_seg - 1, -1, -1):
        for e in range(E + 1):
            for t in range(nt):
                qs: List[float] = []
                for a in range(3):
                    c = seg_cost(a, float(e))
                    e2 = e - int(round(c))
                    t2 = t + int(round(seg_time(a) / T_QUANT))
                    if e2 < 0 or t2 >= nt:
                        qs.append(float("-inf"))          # 能量不足 = 不可行
                        continue
                    qs.append(_reward(i, e, t, a, pp) + V[(i + 1, e2, t2)])
                V[(i, e, t)] = max(qs)
                Q[(i, e, t)] = qs
    return {s: (V[s], Q[s]) for s in V}


def policy_of(vi: Dict[Tuple[int, int, int], Tuple[float, List[float]]],
              ) -> Dict[Tuple[int, int, int], int]:
    """argmax 策略。不可行状态（全 −inf）⇒ −1。"""
    out: Dict[Tuple[int, int, int], int] = {}
    for s, (_v, qs) in vi.items():
        best, ba = float("-inf"), -1
        for a, q in enumerate(qs):
            if q > best + 1e-12:
                best, ba = q, a
        out[s] = ba
    return out


def potential_shaping(pp: "PsyParams", phi, gamma: float = 1.0,
                      ) -> Dict[Tuple[int, int, int], List[float]]:
    """F(s,a) = γΦ(s') − Φ(s)（每个 (s,a) 一个数，因为转移是**确定**的）。

    ⭐ Ng/Harada/Russell 1999 的定理：加这样的 F ⇒ **最优策略逐位不变**。
       L10 用数值**精确**复核这条定理（⛔ 不是引用它）。
    """
    n_seg = pp.mdp_n_seg
    E = pp.mdp_energy
    nt = t_bins(pp.mdp_n_seg)
    F: Dict[Tuple[int, int, int], List[float]] = {}
    for i in range(n_seg):
        for e in range(E + 1):
            for t in range(nt):
                row: List[float] = []
                for a in range(3):
                    c = seg_cost(a, float(e))
                    e2 = e - int(round(c))
                    t2 = t + int(round(seg_time(a) / T_QUANT))
                    if e2 < 0 or t2 >= nt:
                        row.append(0.0)
                        continue
                    row.append(gamma * phi((i + 1, e2, t2)) - phi((i, e, t)))
                F[(i, e, t)] = row
    return F


def shaped_rewards(pp: "PsyParams",
                   F: Dict[Tuple[int, int, int], List[float]],
                   phi,
                   gamma: float = 1.0) -> Dict[Tuple[int, int, int], Tuple[float, List[float]]]:
    """把 F 加进奖励后**重新**逆向归纳。

    ⚠ **边界条件是这条断言最容易写错的地方**（本文件第一版就在这里红了）：
      若 shaping 是 `F = γΦ(s') − Φ(s)`，那么**整个**价值函数平移 `V'(s) = V(s) − Φ(s)`，
      这**包括终局** ⇒ 终局的 V' 必须是 `−Φ(s_term)`（⛔ 不是 0）。
      把终局也置 0 ⇒ 归纳假设在最后一步破掉 ⇒ argmax 会**假红**（看起来像"定理不成立"）。
    """
    n_seg = pp.mdp_n_seg
    E = pp.mdp_energy
    nt = t_bins(pp.mdp_n_seg)
    V: Dict[Tuple[int, int, int], float] = {}
    Q: Dict[Tuple[int, int, int], List[float]] = {}
    for e in range(E + 1):
        for t in range(nt):
            V[(n_seg, e, t)] = -phi((n_seg, e, t))      # ⭐ 终局也必须平移
            Q[(n_seg, e, t)] = [0.0, 0.0, 0.0]
    for i in range(n_seg - 1, -1, -1):
        for e in range(E + 1):
            for t in range(nt):
                qs: List[float] = []
                for a in range(3):
                    c = seg_cost(a, float(e))
                    e2 = e - int(round(c))
                    t2 = t + int(round(seg_time(a) / T_QUANT))
                    if e2 < 0 or t2 >= nt:
                        qs.append(float("-inf"))
                        continue
                    qs.append(_reward(i, e, t, a, pp) + gamma * F[(i, e, t)][a]
                              + V[(i + 1, e2, t2)])
                V[(i, e, t)] = max(qs)
                Q[(i, e, t)] = qs
    return {s: (V[s], Q[s]) for s in V}


def is_potential_based(pp: "PsyParams",
                       F: Dict[Tuple[int, int, int], List[float]],
                       gamma: float = 1.0, tol: float = 1e-9) -> Tuple[bool, float]:
    """⭐ F 是不是 potential-based？**解**出来，⛔ 不靠肉眼看。

    确定性转移下，F(s,a) = γΦ(s') − Φ(s) ⇒ Φ(s) = γΦ(s') − F(s,a) 必须对**所有可行 a** 给同一个值。
    从终局往回传播（终局 Φ 可任取，取 0），逐状态检查各动作给出的候选 Φ 是否一致。
    返回 (是否 potential-based, 最大不一致量)。
    """
    n_seg = pp.mdp_n_seg
    E = pp.mdp_energy
    nt = t_bins(pp.mdp_n_seg)
    PHI: Dict[Tuple[int, int, int], float] = {}
    for e in range(E + 1):
        for t in range(nt):
            PHI[(n_seg, e, t)] = 0.0
    worst = 0.0
    for i in range(n_seg - 1, -1, -1):
        for e in range(E + 1):
            for t in range(nt):
                cands: List[float] = []
                for a in range(3):
                    c = seg_cost(a, float(e))
                    e2 = e - int(round(c))
                    t2 = t + int(round(seg_time(a) / T_QUANT))
                    if e2 < 0 or t2 >= nt:
                        continue
                    cands.append(gamma * PHI[(i + 1, e2, t2)] - F[(i, e, t)][a])
                if not cands:
                    PHI[(i, e, t)] = 0.0
                    continue
                lo, hi = min(cands), max(cands)
                worst = max(worst, hi - lo)
                PHI[(i, e, t)] = cands[0]
    return (worst <= tol), worst


def checkpoint_shaping(pp: "PsyParams", c: float, gamma: float = 1.0,
                       ) -> Dict[Tuple[int, int, int], List[float]]:
    """⭐ **非** potential-based 的中间目标奖励：落在检查点且达标 ⇒ +c。

    ⚠ 为什么它**不是** potential-based：它依赖 (s, a) 的**联合**（要看落点的段号是否达标），
      而 potential-based 只允许依赖 s 与 s' ⇒ 一般**解不出** Φ（由 `is_potential_based` 判）。
    """
    n_seg = pp.mdp_n_seg
    E = pp.mdp_energy
    nt = t_bins(pp.mdp_n_seg)
    F: Dict[Tuple[int, int, int], List[float]] = {}
    for i in range(n_seg):
        for e in range(E + 1):
            for t in range(nt):
                row: List[float] = []
                for a in range(3):
                    cst = seg_cost(a, float(e))
                    e2 = e - int(round(cst))
                    t2 = t + int(round(seg_time(a) / T_QUANT))
                    if e2 < 0 or t2 >= nt:
                        row.append(0.0)
                        continue
                    tt = t2 * T_QUANT
                    bonus = 0.0
                    if (i + 1) in pp.mdp_checkpoints and tt <= deadline_of(i + 1, pp.mdp_slack) + 1e-12:
                        bonus = c
                    row.append(bonus)
                F[(i, e, t)] = row
    return F


def checkpoint_preceding_states(pp: "PsyParams") -> List[Tuple[int, int, int]]:
    """检查点**之前**那一段的状态（i = k-1）。"""
    n_seg = pp.mdp_n_seg
    E = pp.mdp_energy
    nt = t_bins(pp.mdp_n_seg)
    return [(k - 1, e, t) for k in pp.mdp_checkpoints if 0 <= k - 1 < n_seg
            for e in range(E + 1) for t in range(nt)]


# ======================================================================
# 8. 算子律
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


def _allclose(a: Sequence[float], b: Sequence[float], tol: float = 1e-12) -> bool:
    if len(a) != len(b):
        return False
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def check_operator_laws(loads: Optional[Sequence[float]] = None,
                        params: Optional[M.Params] = None,
                        pp: Optional[PsyParams] = None) -> List[LawResult]:
    """逐条断言算子律。每条都**能红**（见 run_psychology.py --selftest）。"""
    p = params or M.Params()
    P0 = pp or PsyParams()
    loads = list(loads) if loads is not None else M.synthetic_history()
    base = op_adherence(loads, 1.0, p)          # a=1 ⇒ 恒等基线
    res: List[LawResult] = []

    # L1 —— 剂量-响应自身：单调 + 端点 + 有界
    ok = True
    det = []
    for key, dr in DOSE_RESPONSES.items():
        # ⚠ 横轴必须**先排序**再判单调 —— 否则测的是"表里顺序"，不是"单调性"
        ds = sorted({dr.d_min - 1.0, dr.d_min, dr.d_min + 1e-9,
                     (dr.d_min + dr.d_sat) / 2.0, dr.d_sat, dr.d_sat + 10.0})
        assert ds == sorted(ds), "probe abscissa must be sorted"
        es = [dr.e(d) for d in ds]
        mono = all(es[i] <= es[i + 1] + 1e-15 for i in range(len(es) - 1))
        rng = all(-1e-15 <= e <= dr.e_max + 1e-15 for e in es)
        lo = abs(dr.e(dr.d_min)) <= 1e-15
        hi = abs(dr.e(dr.d_sat) - dr.e_max) <= 1e-15
        good = mono and rng and lo and hi
        ok = ok and good
        det.append(f"{key}:mono={mono},range={rng},e(d_min)=0:{lo},e(d_sat)=e_max:{hi}")
    res.append(LawResult("L1 dose-response monotone/endpoints/bounded", ok, " | ".join(det)))

    # L2 —— Ω_A 的阈值恒等（剂量落在 d_min 之下 ⇒ 逐位相同）
    #   用 se_ceiling（d_min=0.0）之外的 imagery_gain（d_min=1.0）作探针：n_psy_ses=1.0 ⇒ e=0
    thr_pp = dataclasses.replace(P0, n_psy_ses=1.0)
    same = abs(skill_gain("imagery", thr_pp)) <= 1e-15
    # ⚠ 这里必须**显式写 a=1.0**，⛔ 不能写 `thr_pp.adherence_a` —— 后者一旦参考场景的
    #   依从率不是 1，本律就等价于"Ω_A 恒等"，而它要断言的是**阈值恒等**（另一件事）。
    t_arm = op_adherence(loads, 1.0, p)
    res.append(LawResult("L2 Omega_A threshold identity (e(d_min)=0; a=1 ⇒ byte-identical)",
                         same and _allclose(t_arm.ctl, base.ctl) and _allclose(t_arm.atl, base.atl),
                         f"skill_gain(imagery,n=1.0)={skill_gain('imagery', thr_pp):.3e} "
                         f"(e(d_min)={DOSE_RESPONSES['imagery_gain'].e(1.0)}); "
                         f"ATL identical={_allclose(t_arm.atl, base.atl)}"))

    # L3 —— Ω_A 的饱和恒等（d >= d_sat ⇒ 与 d == d_sat 相同）
    sat_pp = dataclasses.replace(P0, n_psy_ses=DOSE_RESPONSES["imagery_gain"].d_sat)
    over_pp = dataclasses.replace(P0, n_psy_ses=99.0)
    res.append(LawResult("L3 Omega_A saturation identity (d>=d_sat ⇒ same as d_sat)",
                         abs(skill_gain("imagery", sat_pp) - skill_gain("imagery", over_pp)) <= 1e-15,
                         f"e(d_sat)={skill_gain('imagery', sat_pp):.6f} "
                         f"e(99)={skill_gain('imagery', over_pp):.6f}"))

    # L4 —— Ω_S 的**恒等条件**：cap >= max(load) ⇒ 与恒等算子**逐位相等**
    mx = max(loads)
    ceil_free = op_ceiling(loads, mx, p)
    res.append(LawResult("L4 Omega_S identity iff cap >= max(load) (byte-identical)",
                         _allclose(ceil_free.load_out, [float(w) for w in loads])
                         and _allclose(ceil_free.ctl, base.ctl)
                         and _allclose(ceil_free.atl, base.atl),
                         f"max(load)={mx:.2f} ; cap=max ⇒ load_out identical="
                         f"{_allclose(ceil_free.load_out, [float(w) for w in loads])}"))

    # L5 —— ⭐ 可区分性 ①：Ω_S ≢ Ω_A（cap 真的咬住时，轨迹必须**不同**）
    cap = 0.7 * mx
    ceil_bind = op_ceiling(loads, cap, p)
    adh = op_adherence(loads, 0.7, p)
    differ = not _allclose(ceil_bind.ctl, adh.ctl, tol=1e-9)
    res.append(LawResult("L5 Omega_S != Omega_A (different trajectories when cap binds)",
                         differ,
                         f"cap={cap:.2f} vs a=0.7 ; CTL differ={differ} "
                         f"(Ω_S 只削顶 ⇒ 低负荷日**不动**；Ω_A 等比缩放 ⇒ 每天都动)"))

    # L6 —— ⭐ 可区分性 ②：Ω_S 只会**削顶**，⛔ 不产生 0；而 Ω_P 会把整日**清零**
    n_zero_S = sum(1 for w in ceil_bind.load_out if abs(w) <= 1e-15)
    trunc_pp = dataclasses.replace(P0, rpe_cap=13.0)      # RPE(w)<=13 ⇒ w <= 50
    trunc = op_truncate(loads, trunc_pp.rpe_cap, trunc_pp, p)
    n_zero_P = sum(1 for w in trunc.load_out if abs(w) <= 1e-15)
    res.append(LawResult("L6 Omega_S trims (zeroed==0) vs Omega_P zeroes days (zeroed>0)",
                         n_zero_S == 0 and n_zero_P > 0,
                         f"Ω_S zeroed_days={n_zero_S} (cap={cap:.2f}>0 ⇒ 恒无 0) ; "
                         f"Ω_P zeroed_days={n_zero_P} (RPE cap={trunc_pp.rpe_cap})"))

    # L7 —— Ω_P 的**前缀恒等**：第一个被清零的日子之前，逐位与基线相同
    first0 = next((i for i, w in enumerate(trunc.load_out) if abs(w) <= 1e-15), None)
    prefix_ok = (first0 is None) or _allclose(trunc.load_out[:first0],
                                             [float(w) for w in loads[:first0]])
    post_changed = (first0 is not None and any(
        abs(trunc.load_out[j] - float(loads[j])) > 1e-15 for j in range(first0, len(loads))))
    res.append(LawResult("L7 Omega_P prefix identity (nothing before the first cut changes)",
                         prefix_ok and post_changed,
                         f"first_zero_index={first0} ; prefix identical={prefix_ok} ; "
                         f"changed after cut={post_changed}"))

    # L8 —— ⭐ RPE 中介通道（McCormick 2015 那句的可执行版本），**双向**断言
    open_pp = dataclasses.replace(P0, rpe_channel_open=True, rpe_bypass_gain=0.0)
    shut_pp = dataclasses.replace(P0, rpe_channel_open=False, rpe_bypass_gain=0.0)
    g_open = multi_skill_gain(["imagery"], open_pp)
    g_shut = multi_skill_gain(["imagery"], shut_pp)
    res.append(LawResult("L8 RPE mediation is the SOLE route (blocked ⇒ exactly 0; open ⇒ >0)",
                         g_open > 0.0 and abs(g_shut) <= 1e-15 and LEAK_CHECK_PASSES(P0),
                         f"open={g_open:.4f} (>0) ; blocked={g_shut:.3e} (==0) ; "
                         f"bypass_gain 非零时**必须**泄漏 ⇒ 见 --selftest 的 leak 探针"))

    # L9 —— ⭐ 多技能规则 = max（**次可加**预测），⛔ 不是 sum
    three = multi_skill_gain(list(SKILLS), P0)
    parts = [skill_gain(s, P0) for s in SKILLS]
    res.append(LawResult("L9 multi-skill rule is MAX (sub-additive), not SUM",
                         abs(three - max(parts)) <= 1e-15 and three < sum(parts) - 1e-12,
                         f"max={max(parts):.4f} sum={sum(parts):.4f} model={three:.4f} "
                         f"⇒ 模型押『次可加』(McCormick 2015 说这是 unclear ⇒ 可证伪)"))

    # L10 —— ⭐ Ng 定理的数值复核：potential-based shaping ⇒ 策略**逐位不变**
    # --- baseline for the MDP laws -------------------------------------
    # NOTE (why the base arm is built explicitly): P0's *reference* dose now has
    # mdp_bonus_c = 1.0 (a reference scenario, not a null point).  If the base arm
    # were read off P0 itself, the treatment arm of L12/L12b (which turns the bonus
    # ON) would coincide with it, and the "policy moves" assertion would be
    # vacuously false-detecting: it would be measuring nothing.  The bonus-off arm
    # is therefore constructed here, once, and every MDP law compares against it.
    P_ck0 = dataclasses.replace(P0, mdp_bonus_c=0.0)
    vi0 = backward_induction(P_ck0)
    pi0 = policy_of(vi0)
    phi = lambda s: 0.5 * s[1] - 0.25 * s[2] * T_QUANT + 0.1 * s[0]   # 任一非平凡 Φ
    F_pot = potential_shaping(P_ck0, phi, GAMMA)
    vi_pot = shaped_rewards(P_ck0, F_pot, phi, GAMMA)
    pi_pot = policy_of(vi_pot)
    n_diff_pot = sum(1 for s in pi0 if pi0[s] != pi_pot.get(s))
    res.append(LawResult("L10 potential-based shaping leaves argmax policy IDENTICAL (Ng 1999)",
                         n_diff_pot == 0,
                         f"differing states={n_diff_pot} / {len(pi0)} "
                         f"(⛔ 这是**定理**的数值复核，不是引用；"
                         f"⚠ 终局 V'=-Φ 是必须的边界条件，见 shaped_rewards)"))

    # L10b —— ⭐ 反向：**换一个 Φ** 也仍然不动（⛔ 防止 L10 是「这一个 Φ 恰好不动」的巧合）
    phi2 = lambda s: 3.0 * math.sin(0.05 * s[0]) + 0.01 * s[1] ** 2 - 0.7 * s[2] * T_QUANT
    F_pot2 = potential_shaping(P_ck0, phi2, GAMMA)
    pi_pot2 = policy_of(shaped_rewards(P_ck0, F_pot2, phi2, GAMMA))
    n_diff_pot2 = sum(1 for s in pi0 if pi0[s] != pi_pot2.get(s))
    res.append(LawResult("L10b a SECOND, unrelated Phi also leaves the policy identical",
                         n_diff_pot2 == 0,
                         f"differing states={n_diff_pot2} / {len(pi0)} (第二个 Φ)"))

    # L10c —— ⭐ 而**加一个常数**到 Φ 上必须**毫无影响**（potential-based 的定义性质）
    phi3 = lambda s: phi(s) + 12.5
    pi_pot3 = policy_of(shaped_rewards(P_ck0, potential_shaping(P_ck0, phi3, GAMMA), phi3,
                                       GAMMA))
    n_diff_pot3 = sum(1 for s in pi0 if pi0[s] != pi_pot3.get(s))
    res.append(LawResult("L10c Phi + const has NO effect (definition property, both directions)",
                         n_diff_pot3 == 0,
                         f"differing states={n_diff_pot3} / {len(pi0)} (Φ+12.5)"))

    # L11 —— ⭐ 中间目标奖励**不是** potential-based（**解**出来，⛔ 不靠肉眼）
    F_ck = checkpoint_shaping(P_ck0, 1.0, GAMMA)
    pot_ck, resid = is_potential_based(P0, F_ck, GAMMA)
    res.append(LawResult("L11 checkpoint bonus is NOT potential-based (residual > tol)",
                         (not pot_ck) and resid > 1e-6,
                         f"potential_based={pot_ck} residual_max={resid:.6f} (>1e-6)"))

    # L12 —— ⭐ 它会**移动**策略，方向**不慢于**基线，且**移动的范围**逐检查点可界
    #   ⚠ 移动**不止**发生在 i=k-1：检查点 k 的奖励落在「i=k-1 → k」这一步上，
    #     但价值变化会**沿 i 反向传播**到所有 i <= k-1 ⇒ 正确的界是「⊆ ∪{i <= k-1}」。
    #     故用**单检查点**配置隔离出这个界（⛔ 默认三检查点下 ∪{i<=5} 几乎是全空间，近于恒真）。
    pp_ck = dataclasses.replace(P0, mdp_bonus_c=1.0)
    pi_ck = policy_of(backward_induction(pp_ck))
    moved = [s for s in pi0 if pi_ck.get(s, -1) != pi0[s]]
    faster = sum(1 for s in moved if pi_ck[s] > pi0[s])
    slower = sum(1 for s in moved if pi_ck[s] < pi0[s])
    hits_preceding = any(s in set(checkpoint_preceding_states(P_ck0)) for s in moved)
    res.append(LawResult("L12 checkpoint reward MOVES policy; direction not-slower; hits k-1",
                         len(moved) > 0 and slower == 0 and hits_preceding,
                         f"moved={len(moved)} states, faster={faster}, slower={slower}, "
                         f"touches some i=k-1={hits_preceding}"))

    # L12b —— ⭐ **逐检查点**的紧界：只留检查点 k=4 ⇒ 变化必须**落在 i <= 3 内**
    pp_one = dataclasses.replace(P0, mdp_bonus_c=1.0, mdp_checkpoints=(4,))
    pi_one = policy_of(backward_induction(pp_one))
    moved_one = [s for s in pi0 if pi_one.get(s, -1) != pi0[s]]
    outside = [s for s in moved_one if s[0] > 3]
    res.append(LawResult("L12b single checkpoint k=4 => ALL changes confined to i <= 3",
                         len(moved_one) > 0 and len(outside) == 0,
                         f"checkpoints=(4,): moved={len(moved_one)} states, outside i<=3 = "
                         f"{len(outside)} ⇒ 界是紧的（⛔ 默认三检查点的 ∪{{i<=5}} 几乎恒真）"))

    # L13 —— 个体化先验：闭式 vs 数值（**两条独立通路**）
    w_closed = shrinkage_factor(4.0, P0.tau2_ind, P0.sig2_within)
    w_num = shrinkage_weight_numeric(0.0, 4.0, 0.0, P0.tau2_ind, P0.sig2_within)
    res.append(LawResult("L13 shrinkage closed form == numeric hierarchical posterior",
                         abs(w_closed - w_num) <= 1e-12,
                         f"closed n/(n+s2/t2)={w_closed:.6f} ; numeric probe={w_num:.6f}"))

    # L14 —— 个体化先验的**两个极限**（两面都断言，⛔ 只断言一边 = 对放松方向失明）
    f0 = shrinkage_factor(0.0, P0.tau2_ind, P0.sig2_within)
    finf = shrinkage_factor(1e9, P0.tau2_ind, P0.sig2_within)
    fsame = shrinkage_factor(3.0, 1e12, P0.sig2_within)      # τ²→∞ ⇒ 完全个体化
    res.append(LawResult("L14 shrinkage limits (n=0 => 0 ; n->inf => 1 ; tau2->inf => 1)",
                         abs(f0) <= 1e-15 and abs(finf - 1.0) <= 1e-9
                         and abs(fsame - 1.0) <= 1e-6,
                         f"w(n=0)={f0:.3e} w(n=1e9)={finf:.9f} w(tau2=1e12,n=3)={fsame:.9f}"))

    # L15 —— 焦虑：IZOF 下**斜率符号会翻**；全局单调模型下**不会**（⇒ 这条断言有区分力）
    anx_probe = 20.0
    s_a = anx_perf_slope(anx_probe, P0, opt=10.0)
    s_b = anx_perf_slope(anx_probe, P0, opt=30.0)
    flip = s_a * s_b < 0
    lin = dataclasses.replace(P0, anx_model="linear")
    flip_lin = (anx_perf_slope(anx_probe, lin, opt=10.0)
                * anx_perf_slope(anx_probe, lin, opt=30.0)) < 0
    res.append(LawResult("L15 anxiety is IZOF (slope sign flips across individuals); linear cannot",
                         flip and not flip_lin,
                         f"@anx={anx_probe}: slope(opt=10)={s_a:+.5f} slope(opt=30)={s_b:+.5f} "
                         f"⇒ 符号相反={flip} ; linear 模型符号相反={flip_lin} "
                         f"⇒ ⛔『全局单调』被排除是**这条断言的内容**，不是修辞"))
    return res


def LEAK_CHECK_PASSES(P0: "PsyParams") -> bool:
    """辅助：确认旁路参数**真的**能泄漏（若它泄漏不动，L8 的后半句就是空话）。"""
    leak = dataclasses.replace(P0, rpe_channel_open=False, rpe_bypass_gain=0.05)
    return abs(multi_skill_gain(["imagery"], leak) - 0.05) <= 1e-15
