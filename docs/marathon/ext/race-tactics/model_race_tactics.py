"""
model_race_tactics.py -- 比赛/战术/配速（D11）= 段速度剖面上的【算子】 + 一个【配速博弈/最优停时】

归属：docs/marathon/ext/race-tactics/**（A2-DOMAINS-AUDIT-20261016 §1 F6 的 D11 行 / §4.3 B5）。
⛔ 本目录**不写** docs/marathon/sim/**、⛔ 不写 A2/A4/A5。
依赖：**只 import、只读复用** A3 的 `docs/marathon/sim/model.py`（`import model as M`）。

── ⛔ 与 `SES_type` 的分工（A2 `:335` 逐字）──────────────────────────────
A2 逐字：「**其余 10 个取值** = ……+ `RACE`（**比赛/模拟赛，⛔ 不是训练课型，故不标 ★**）」。
⇒ **本包接手这一层**：比赛/战术/配速在**本包**里有自己的词表、自己的算子、自己的动力学。
  ⛔ 本包**不把** `RACE` 塞回 `SES_type`；本包与课型表的关系是**并列**，不是包含。

── 为什么需要算子（而不是形容词）────────────────────────────────────────
「负分割更好」「跟跑省力」这类话**算不出数**。⇒ 本文件把每条战术写成
**对段速度剖面 `v = (v_1..v_n)`（或对每日负荷 `w_t`）的一个算子**。

两族、五个算子（每一族只改一个位置 ⇒ 给出**可区分**的预测）：

  Ω_T  (配速倾斜)  : v_i -> v_i·(1 + tilt·u_i)   u_i 线性在 [-1,+1]
                    ⚠ tilt=0 ⇒ **恒等**（逐位）；tilt≠0 ⇒ 剖面**严格单调**
  Ω_D  (集团跟跑)  : v_i -> v_i·(1 + g·w_i)     w_i = 位置权重（**内部极大**，非单调）
                    ⚠ 与 Ω_T 的判别点：Ω_T 的剖面单调，Ω_D 的剖面在**中间位次**取最大
  Ω_G  (赛道坡度)  : 作用在**代价**上：m_i -> m_i·(1 + up·max(s,0) - dn·max(-s,0))
                    ⚠ 判别点：Ω_G 在**倒赛道**下与 Ω_T **可分离**（见 L7/L8）
  Ω_F  (补给)      : 作用在**糖原预算**上：仅改变**撞墙点之后**的段
  Ω_U  (热身赛)    : 作用在**每日负荷序列**上：w_k -> w_k + L（经 A3 的 impulse_response）

── 第二个核心：段同质性 ⇒ 匀速最优（**可算的定理**，⛔ 不是口号）──────────
把代价写成 `m_i·(c0 + b·v^γ)`（每公里代谢代价），预算 `E` 固定，求 `min T = Σ d_i/v_i`。
一阶条件：`-d_i/v_i² + λ·b·γ·m_i·d_i·v_i^(γ-1) = 0` ⇒ `v_i^(γ+1) = 1/(λ·b·γ·m_i)`
⇒ `v_i ∝ m_i^(-1/(γ+1))`。**m 全部相等 ⇒ 所有 v_i 相等（匀速）**，且这条**与 γ、c0、d_i 无关**。
⇒ 定理的内容精确是「**段同质**（代价函数不随段号变）⇒ 匀速最优」，
  ⛔ 不是「凸性 ⇒ 匀速」（见 L1/L2 把两件事分别断言）。
⭐ 而**打破同质性**（前面的段额外贵 —— 糖原/W' 的早段不对称消耗）⇒ 最优剖面**移动**，
  且方向可预计算（**前段更慢**），见 L3/L4。

── 第三个核心：博弈（A4 F8-3）—— 配速是**多体**对决 ────────────────────
L1/L5 是**单机**最优。⚠ 但「多体」的真落点**不是**配速剖面：由上面那条定理，匀速已经是
**时间最优**，故任何"偏离匀速"的战术都不可能比它更快 ⇒ 「名次回报会把人推离匀速」这类
断言在本模型里**结构上恒真**（准则 16：⛔ 别断言一个在你要的方向上恒真的东西）。

⭐ 真落点在**角色**上：有了跟跑，**跟在别人后面的人**比**领跑的人**省力 ——
而这两个角色**不能同时给两个人**。本文件带一个 2x2 的**领跑/跟跑**博弈
（收益 = 负的完赛时间，由**同一套**能量预算模型算出，⛔ 不是拍的效用），断言：

  L12  参考场景下**纯策略均衡全是"不对称"格**（(L,F) 与 (F,L)）—— 两个对称格都**不是**均衡
  L13  这个不对称结构由**两只承重腿**各扛一只：`side_penalty`（并排更差）与 `draft_gain`
       —— 拿掉任一只，**各自**都变红（⛔ 联合断言会掩盖"谁在承重"）
  L14  **事前**合作（轮流领跑 = **配速员制度**）严格优于均衡，且增益**恰好**在
       `draft_gain == 0` 时归零 ⇒ 「为什么要雇配速员」是一个**算出来的**结论

⚠ 这个结构的**含义**：赛中的角色分配**没有对称均衡** ⇒ 角色必须在**事前**定好
  （配速员/兔子/团队分工）。Kipchoge 的 sub-2 尝试正是把这个博弈换成了一份**雇佣合同**。

── 第四个核心：最优停时（A4 L10）—— 冲刺时刻是不可逆决策 ────────────────
「什么时候开始冲刺」是一条**承诺**（一旦 kick，余下各段都按 kick 速度跑）。
⇒ 有限时域最优停时，逆向归纳**精确**求解；断言存在**剩余距离阈值**且阈值随剩余能量单调（L15/L16）。

── 三条硬规矩（写在代码里，不是写在文档里）──────────────────────────
1. `e(d)` 必须单调不减、`0 <= e <= e_max`、`e(d<=d_min)==0`、`e(d>=d_sat)==e_max`。
2. **恒等条件**：`tilt==0` ⇒ 剖面与基线**逐位相等**（不是"差不多"）。
3. **代价只走它自己的通道**：补给只改撞墙点之后的段；跟跑只改被尾流覆盖的位次。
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
# kind: CTRL=控制量(教练/运动员能在事前下决定) · OBS=观测量(只能测) · STATE=状态量 · DERIV=派生量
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


RACE_VOCAB: Tuple[V, ...] = (
    # ---------------- 配速策略 (A2 审计 F6 名①) ----------------
    V("PACE_strategy", "配速策略类别", "1", "CTRL", "配速策略",
      "匀速 / 负分割 / 正分割 / 过冲起跑 —— 四选一，**事前可定**"),
    V("PACE_target", "目标配速", "s/km", "CTRL", "配速策略", "事前定的配速（或目标完赛时间换算）"),
    V("PACE_tilt", "前后半程速度倾斜度", "1", "CTRL", "配速策略",
      "线性倾斜系数：0 = 匀速；**>0 = 负分割**（前半慢、后半快）；<0 = 正分割（前半快）"
      "（⚠ 符号口径来自 `tilt_factors`：u_i 从 -1(前) 到 +1(后)，v_i = V0·(1+tilt·u_i)）"),
    V("PACE_h1h2", "前后半程用时比", "1", "DERIV", "配速策略",
      "后半用时 / 前半用时（Boston 2026 的定义口径：first-half to second-half ratio）"),
    V("PACE_surge_at", "过冲发生的段号", "n", "CTRL", "配速策略", "在哪一段做 surge（事前可定）"),
    V("PACE_surge_mag", "过冲幅度", "%", "CTRL", "配速策略", "过冲段相对目标配速的提速百分比"),
    V("PACE_kick_at", "冲刺启动距离", "km", "CTRL", "配速策略", "还剩多少公里开始终点冲刺（事前可定）"),
    V("PACE_var_cap", "段间配速变异上限", "1", "CTRL", "配速策略",
      "事前定下的段间速度变异系数上限（把「不许忽快忽慢」变成一条赛前约束）"),
    V("PACE_HR_cap", "前半程心率上限", "bpm", "CTRL", "配速策略", "前半程的心率闸（事前可定）"),
    V("PACE_effort_cap", "前半程努力上限", "1", "CTRL", "配速策略",
      "前半程的 RPE 上限（Borg 口径；事前可定）"),
    V("PACE_rehearse", "配速演练课次", "n", "CTRL", "配速策略",
      "按目标配速的整段演练次数（事前可定的备战安排）"),
    V("SPLIT_5k", "5 km 分段用时", "s", "OBS", "配速策略", "计时点分段用时（客观记录）"),
    V("SPLIT_cv", "段间配速变异系数", "1", "OBS", "配速策略",
      "分段速度的 CV（客观可算）", proxy_of="PACE_var_cap",
      err_mode="⚠ **分段密度**决定它：5 km 分段会把 1 km 的抖动**抹平** ⇒ 同一场比赛换一个"
               "分段间距，CV 会系统性**偏低**；跨比赛比 CV 必须同分段间距"),
    V("DECEL_pct", "后半程减速幅度", "%", "OBS", "配速策略",
      "后半相对前半的减速百分比（Berlin 2026 口径：percentage slowdown in the second half）",
      proxy_of="PACE_h1h2",
      err_mode="⭐ **同一个名字两个窗口**：Berlin 873k 用**后半 vs 前半**，Boston 78.9k 用"
               "**末段** ⇒ 两篇的『撞墙率』不可直接比（⚠ 这不是精度问题，是**定义**不同）"),
    V("WALL_hit", "是否撞墙", "bool", "DERIV", "配速策略",
      "减速 >= 20% 的二值标记 —— ⚠ 阈值与窗口都必须跟着出处一起写"),
    V("PACE_adher", "配速计划执行率", "1", "DERIV", "配速策略",
      "实际分段配速与计划的吻合度（模型内部派生）"),
    V("RACE_T", "完赛时间", "s", "OBS", "配速策略", "芯片计时（客观）"),

    # ---------------- 赛道 (A2 审计 F6 名②) ----------------
    V("COURSE_gain_m", "累计爬升", "m", "OBS", "赛道",
      "赛道累计上升（赛事公布；对已报名的比赛**不可控** ⇒ 是观测量）"),
    V("COURSE_loss_m", "累计下降", "m", "OBS", "赛道", "赛道累计下降（赛事公布）"),
    V("COURSE_grades", "分段坡度序列", "%", "OBS", "赛道", "逐段平均坡度（赛事公布或实测）"),
    V("COURSE_turns", "弯道数", "n", "OBS", "赛道", "转弯次数（影响实际跑距与配速）"),
    V("COURSE_turn_r", "弯道半径", "m", "OBS", "赛道", "弯道半径（越小越要减速）"),
    V("COURSE_surface", "路面类别", "1", "OBS", "赛道", "沥青/水泥/石板/土路"),
    V("COURSE_pick", "报哪一场比赛", "1", "CTRL", "赛道",
      "⭐ 这是**事前可定**的：赛道本身就进决策（平坦赛道 vs 坡道赛道）"),
    V("COURSE_sim_ses", "赛道模拟训练课次", "n", "CTRL", "赛道",
      "按目标赛道的坡度/路面安排的模拟训练（事前可定）"),
    V("COURSE_recon", "赛前踏勘", "1", "CTRL", "赛道", "是否实地踏勘赛道（事前可定）"),
    V("GRADE_rule", "坡度调整规则", "1", "CTRL", "赛道",
      "类别：等配速 / 等努力 / 等代价 —— 事前可定的调整规则"),
    V("GRADE_up_cost", "上坡代价系数", "1", "DERIV", "赛道", "上坡每 1% 坡度的代谢代价倍数"),
    V("GRADE_dn_save", "下坡省力系数", "1", "DERIV", "赛道", "下坡每 1% 坡度的代谢代价折扣"),
    V("GRADE_net_penalty", "净坡道惩罚", "1", "DERIV", "赛道",
      "同升降累计下坡道的完赛时间相对平坦赛道的倍数（>1 ⇒ 坡道更慢）"),
    V("GRADE_vcap", "下坡配速上限", "1", "DERIV", "赛道",
      "⭐ 模型里**必须**有的那条机制：下坡不可能无限提速（离心/制动约束）"),

    # ---------------- 集团跟跑 (A2 审计 F6 名③) ----------------
    V("DRAFT", "是否利用跟跑", "bool", "CTRL", "集团跟跑", "是否采用跟跑/编队战术（事前可定）"),
    V("DRAFT_pos", "编队位次", "n", "CTRL", "集团跟跑",
      "⭐ 在编队里排第几（1 = 领跑）—— 这是**事前可定的战术**，不是比赛中的意外"),
    V("GROUP_size", "编队规模", "n", "CTRL", "集团跟跑", "编队人数（含配速员；事前可定）"),
    V("DRAFT_pacer_n", "配速员人数", "n", "CTRL", "集团跟跑", "为本次比赛安排的配速员数量"),
    V("DRAFT_formation", "编队形状", "1", "CTRL", "集团跟跑",
      "单列 / 箭形 / 包夹（V 形） / 交错 —— 事前可定的队形"),
    V("DRAFT_share", "领跑时间占比", "1", "CTRL", "集团跟跑",
      "轮流领跑时自己领跑的时间比例（事前可定的分工）"),
    V("DRAFT_join", "中途入团安排", "1", "CTRL", "集团跟跑", "在哪一段并入某个集团（事前可定）"),
    V("DRAFT_side", "侧向位置", "1", "DERIV", "集团跟跑",
      "是否与别人并排（>0 = 并排）—— ⚠ J Biomech 2021 逐字：侧向的人会**加重**阻力"),
    V("DRAG_red", "阻力下降幅度", "%", "OBS", "集团跟跑",
      "实测/仿真的气动阻力下降百分比", proxy_of="DRAFT",
      err_mode="⭐ **取值完全取决于编队与位次**：同一篇里最好编队 75.6%、"
               "单列第 2 位 63.3% ⇒ 拿一个『跟跑省 X%』的常数去代任何编队都会骗你"),
    V("AERO_frac", "空气阻力占总能耗比例", "%", "OBS", "集团跟跑",
      "CFD 给出的空气阻力功率占总能耗的比例", proxy_of="DRAFT",
      err_mode="⚠ **随速度变**：J Biomech 2021 逐字给的是 2.6%-8.5%（15-36 km/h）⇒ "
               "在慢速下跟跑几乎没有意义，而这正是**群众组**的情形"),

    # ---------------- 补给站 (A2 审计 F6 名④) ----------------
    V("FUEL_plan", "补给计划", "1", "CTRL", "补给",
      "类别：自带 / 赛会站点 / 混合 / 无 —— 事前可定"),
    V("CHO_target", "目标摄入速率", "g/h", "CTRL", "补给",
      "事前定的碳水摄入速率（赛前写在计划里的那个数）"),
    V("CHO_per_station", "每站摄入量", "g", "CTRL", "补给", "每个补给站取的碳水量（事前可定）"),
    V("STATION_n", "经停补给站数", "n", "CTRL", "补给", "计划取补给/补水的站点数（事前可定）"),
    V("FUEL_carry", "自带补给安排", "1", "CTRL", "补给", "自带胶/水的携带方式（腰包/手持/寄存）"),
    V("FUEL_caff", "咖啡因胶安排", "1", "CTRL", "补给", "含咖啡因胶的使用时机与剂量（事前可定）"),
    V("FLUID_rate", "目标补液速率", "mL/h", "CTRL", "补给", "事前定的补液速率"),
    V("FUEL_gut_train", "肠道训练课次", "n", "CTRL", "补给",
      "在训练中按比赛速率摄入的演练次数（事前可定的备战安排）"),
    V("CHO_actual", "实测摄入速率", "g/h", "OBS", "补给",
      "**称重法**实测的摄入速率", proxy_of="CHO_target",
      err_mode="⭐ **单向**：计划/自报系统性**高于**实测（EJSS 2025 逐字：实际 31.7±23.5 vs "
               "计划 38.0±27.3 g/hr，缺口 ~16-17%）⇒ 拿自报当实测会高估补给充足度"),
    V("CHO_absorb_max", "碳水吸收上限", "g/h", "DERIV", "补给",
      "多转运碳水（葡萄糖/果糖）的吸收-氧化天花板（ACSM 2016 口径 <=90）"),
    V("GLY_store", "赛前肌糖原储量", "g", "STATE", "补给", "起跑时的可用糖原（A3 的状态量）"),
    V("GLY_avail", "某时刻可用糖原", "g", "DERIV", "补给", "扣除氧化、加回摄入后的余额"),
    V("WALL_km", "撞墙距离", "km", "DERIV", "补给", "糖原归零处对应的距离（A3 的 wall_distance_km）"),
    V("GI_symptom", "胃肠道症状评分", "1-5", "OBS", "补给",
      "赛中胃肠道症状自评", proxy_of="CHO_absorb_max",
      err_mode="⚠ 测的是**症状**不是**吸收**：症状轻不等于吸收率高（也常见于摄入量低）"),

    # ---------------- 热身赛 / 计时赛 (A2 审计 F6 名⑤) ----------------
    V("n_tuneup", "热身赛次数", "n", "CTRL", "热身赛", "比赛前安排的比赛/计时赛次数（事前可定）"),
    V("TUNE_dist", "热身赛距离", "km", "CTRL", "热身赛", "热身赛的距离（事前可定）"),
    V("TUNE_days", "热身赛距比赛天数", "day", "CTRL", "热身赛",
      "⭐ 这是**最关键**的那一个：它决定打断还落在减量期里（事前可定）"),
    V("TUNE_intensity", "热身赛强度", "1", "CTRL", "热身赛",
      "比赛强度 / 次最大 / 分段（事前可定）"),
    V("TUNE_type", "热身赛类别", "1", "CTRL", "热身赛",
      "全马 / 半马 / 10 km / 场地计时赛 / 队内测试（事前可定）"),
    V("TUNE_load", "热身赛折算负荷", "AU", "DERIV", "热身赛",
      "把热身赛折算成 A3 口径的日负荷 `w`（模型内部派生）"),
    V("TUNE_CTL", "热身赛后的 CTL", "AU", "DERIV", "接口", "经 A3 impulse_response 的慢性负荷"),
    V("TUNE_ATL", "比赛日残留的 ATL", "AU", "DERIV", "接口",
      "⭐ 热身赛的真正代价：比赛日仍有未消退的急性负荷"),
    V("TUNE_T", "热身赛成绩", "s", "OBS", "热身赛", "热身赛完赛时间（客观）"),

    # ---------------- 比赛日流程 (A2 审计 F6 名⑥) ----------------
    V("RACEDAY_wake_h", "起床时刻", "h", "CTRL", "比赛日流程",
      "起跑前多少小时起床（事前可定的日程）"),
    V("RACEDAY_meal_h", "赛前正餐时刻", "h", "CTRL", "比赛日流程", "正餐距起跑的小时数"),
    V("RACEDAY_meal_cho", "赛前正餐碳水", "g", "CTRL", "比赛日流程", "赛前正餐的碳水量"),
    V("WARMUP_min", "热身时长", "min", "CTRL", "比赛日流程", "起跑前的热身时长（事前可定）"),
    V("WARMUP_type", "热身类别", "1", "CTRL", "比赛日流程",
      "慢跑+动态拉伸 / 仅慢跑 / 仅动态 / 无 —— 事前可定"),
    V("CAFF_mgkg", "咖啡因剂量", "mg/kg", "CTRL", "比赛日流程", "赛前咖啡因剂量（事前可定）"),
    V("KIT_check", "装备检查清单", "1", "CTRL", "比赛日流程",
      "号码/芯片/胶/水袋/防摩擦 的赛前检查清单（事前可定）"),
    V("RACEDAY_written", "比赛日书面流程", "bool", "CTRL", "比赛日流程",
      "是否把当天时间线写下来（事前可定）"),
    V("RACEDAY_travel", "到场安排", "1", "CTRL", "比赛日流程",
      "赴赛交通/住宿的安排（事前可定）"),
    V("TOILET_plan", "如厕计划", "1", "CTRL", "比赛日流程", "赛前如厕时点安排（事前可定）"),
    V("RACEDAY_HR_rest", "晨起静息心率", "bpm", "OBS", "比赛日流程",
      "比赛日晨起的静息心率", proxy_of="RACE_READINESS",
      err_mode="⚠ 单次晨脉的**日间变异大**（睡眠/情绪/咖啡因都能动它）⇒ 单点读数不足以判断'状态好'"),
    # ⚠⭐ 这一条**先**是 `RACEDAY_HR_rest.proxy_of` 的目标（一个**悬空的名字**）——
    #   2026-10-16 实测：`proxy_of` 指向的符号**不在**本表里（8 条代理里恰好这 1 条）。
    #   ⇒ 两种修法里选了「**把目标补进表内**」而不是「把 `proxy_of` 改成别的名字」：
    #   ⛔ 后者是把一个真的缺口抹掉（准则 17）。
    #   ⚠ 它的 `DERIV` 身份是**登记**：本包**没有**「晨脉/主观感觉/睡眠 → 状态」的合成算子
    #   （见 README §8.3）—— 名字与代理关系是真的，**算子**是缺的。
    V("RACE_READINESS", "赛前状态判定", "1", "DERIV", "比赛日流程",
      "把晨脉/主观感觉/睡眠等**合成**为一个赛前状态判定（0..1）；⚠ 本包未建此算子，仅登记"),


    # ---------------- 成绩预测 (A2 审计 F6 名⑦) ----------------
    V("PRED_model", "预测模型类别", "1", "CTRL", "成绩预测",
      "Riegel 幂律 / Daniels VDOT / 个体化（含既往比赛） —— 事前可选"),
    V("PRED_input_dist", "外推用的参照距离", "km", "CTRL", "成绩预测",
      "用哪一场的距离去外推（事前可选）"),
    V("PRED_prior_n", "使用的既往比赛数", "n", "CTRL", "成绩预测",
      "预测里用了本人几场既往比赛（事前可选）"),
    V("PRED_k", "幂律指数", "1", "DERIV", "成绩预测", "T2 = T1·(d2/d1)^k 里的 k"),
    V("PRED_VDOT", "VDOT", "mL/kg/min", "DERIV", "成绩预测", "Daniels 等效 VDOT"),
    V("PRED_T", "预测完赛时间", "s", "DERIV", "成绩预测", "模型给出的预测完赛时间"),
    V("PRED_err", "预测误差", "s", "OBS", "成绩预测",
      "预测与实际的差（客观可算）", proxy_of="PRED_T",
      err_mode="⭐ **单向**：幂律从**短距离**外推到全马系统性**偏快**（BMC 2016 逐字："
               "dramatically underestimated marathon time，半数跑者快 >=10 min）⇒ "
               "拿预测当目标配速会让前半程超速"),
    V("PRED_ci_half", "预测区间半宽", "s", "DERIV", "成绩预测",
      "个体层 95% 预测区间（模型内部派生）"),
    V("PRED_bias", "系统性偏差方向", "1", "DERIV", "成绩预测",
      ">0 = 预测偏快（低估完赛时间）"),
    V("RACE_T_pb", "个人最好成绩", "s", "OBS", "成绩预测", "本人既往最快完赛时间"),

    # ---------------- 与 A3 的接口（本包**只读**这几个量）----------------
    V("COST_gamma", "代价-速度指数", "1", "DERIV", "接口",
      "代价 c(v) = c0 + b·v^gamma 的 gamma（本包的核心常数，见 L5 的两篇交叉核对）"),
    V("SEG_v", "段速度剖面", "1", "DERIV", "接口", "每段的相对速度（1.0 = 目标配速）"),
    V("SEG_cost", "段代价剖面", "1", "DERIV", "接口", "每段的单位距离代谢代价倍数"),
    V("RACE_budget", "比赛能量预算", "AU", "DERIV", "接口", "比赛可用的总代谢能量（约束右端）"),
    V("RACE_time", "剖面的完赛时间", "AU", "DERIV", "接口", "给定剖面与预算下的时间（事实断言读它）"),
)

# ⭐ A2 审计 §1 F6 的 D11 行逐字点名的名字 —— 它们必须**各自**成为一个 group。
#   「配速策略（匀速 / 负分割 / 正分割 / 过冲起跑）· 赛道特定（坡度/弯道）· 集团跟跑 drafting ·
#     补给站策略 · 热身赛/计时赛 · 比赛日流程 · 成绩预测（Riegel / Daniels）」
#   这是一条**计数闸**（run_race_tactics.check_coverage）：任何一个名字掉出词表 ⇒ rc != 0。
VOCAB_REQUIRED_GROUPS = ("配速策略", "赛道", "集团跟跑", "补给", "热身赛",
                         "比赛日流程", "成绩预测", "接口")


# ======================================================================
# 1. 剂量-响应
# ======================================================================
@dataclass(frozen=True)
class DoseResponse:
    """分段线性剂量-响应。⛔ 不用 sigmoid —— sigmoid 没有真正的阈值，故无法回答
    「低于它无效应」这个问题（准则 06：判据必须有能为假的输入）。"""
    key: str
    channel: str          # PERF | COST | ENERGY | ABSORB | TIME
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
#   LIT  = 一手文献（本轮**逐字**读到摘要/正文原文，见 README §出处）
#   PRED = **本模型作出的可测预测**（⛔ 不许伪装成文献值，准则 08）
# ----------------------------------------------------------------------
DOSE_RESPONSES: Dict[str, DoseResponse] = {
    # ---- 跟跑：**有定量一手锚**（两篇 CFD 论文，见 L5 的交叉核对）----
    "draft_gain": DoseResponse(
        key="draft_gain", channel="COST", dose_unit="1 (尾流覆盖度 0..1)",
        d_min=0.0, d_sat=1.0, e_max=0.044,
        thr_prov="PRED", thr_src="模型预测：覆盖度 0（领跑）⇒ 增益恰好 0（结构性，非拟合）",
        sat_prov="LIT",
        sat_src="⭐ e_max 锚 = Sports Biomech 2024 doi:10.1080/14763141.2021.2006295 逐字："
                "'Running second in a group of 5 runners would be the most effective drafting "
                "strategy, with a reduction of aerodynamic drag reaching 63.3%, corresponding "
                "to an improvement of 4.4% of the running economy.'（⇒ e_max=0.044）"
                "⚠ 另一篇 J Biomech 2021 doi:10.1016/j.jbiomech.2021.110457 逐字给"
                "'Improvements in running economy are up to 3.5% for the best formation' "
                "⇒ **两篇的经济性增益不同（4.4% vs 3.5%）**，本表取前者为锚、"
                "后者进 facts 做交叉核对（见 R5），⛔ 不把两者混成一个数",
        polarity=+1),
    # ---- 补给：不是"增益"，是**糖原赤字的按比例消除**（比值口径，故阈值是结构性的）----
    "fuel_sparing": DoseResponse(
        key="fuel_sparing", channel="ENERGY", dose_unit="g/min",
        d_min=0.0, d_sat=3.0, e_max=1.0,
        thr_prov="PRED",
        thr_src="模型预测：摄入 0 ⇒ 赤字消除比例恰好 0（否则模型中会出现无中生有的糖）",
        sat_prov="PRED",
        sat_src="模型预测 d_sat = A3 的 `cho_ox_rate_g_per_min`（默认 3.0 g/min = 180 g/h）："
                "摄入速率追平总氧化速率 ⇒ 赤字消除比例 = 1（不再掉糖原）。"
                "⚠ 该饱和点是**结构性**的（赤字比例不能超过 1），⛔ 不是文献测量的剂量-响应",
        polarity=+1),
    # ---- 碳水**吸收天花板**：这一条有 ACSM 一手口径 ----
    "gut_absorb": DoseResponse(
        key="gut_absorb", channel="ABSORB", dose_unit="g/h",
        d_min=0.0, d_sat=90.0, e_max=90.0,
        thr_prov="PRED", thr_src="模型预测：0 摄入 ⇒ 0 吸收（结构性）",
        sat_prov="LIT",
        sat_src="⭐ 天花板锚 = J Nutr 2026 doi:10.1016/j.tjnut.2026.101442 逐字："
                "'the 2016 sport nutrition guidelines from the American College of Sports "
                "Medicine recommend CHO intakes <=90 g/h (from multiple-transportable CHOs, "
                "e.g., glucose/fructose mixtures), as targeted to exercise that is >2.5-3 h in "
                "duration'；⚠ 同文又说 'the upper limit of CHO intake could increase from 90 to "
                "120 g/h (at least for trained participants)' ⇒ 上限本身在**移动**，"
                "本表用 90 作**旧口径锚**、把 120 写进 facts 做敏感性（见 R9）",
        polarity=+1),
    # ---- 配速变异的惩罚：**方向**有大规模一手支持，形状 PRED ----
    "pace_var_penalty": DoseResponse(
        key="pace_var_penalty", channel="TIME", dose_unit="1 (段间 CV)",
        d_min=0.02, d_sat=0.12, e_max=0.15,
        thr_prov="PRED",
        thr_src="模型预测：CV <= 0.02 不构成『忽快忽慢』（⚠ 无一手阈值）",
        sat_prov="PRED",
        sat_src="模型预测 e_max=0.15（⛔ 无文献值）。"
                "⭐ 方向锚 = PLOS ONE 2026 doi:10.1371/journal.pone.0352808 逐字："
                "'Variable-pacing was associated with the highest incidence of \"hitting the "
                "wall\" (pace decline >20% in the final segment; 85.4%).' "
                "⚠ 该文只给**关联**（观测数据），⛔ 不给剂量-响应曲线；"
                "把关联读成因果正是本表要标出来的那一步",
        polarity=-1),
    # ---- 热身赛：**⛔ 本轮未取得任何剂量-响应一手证据** ----
    "tuneup_gain": DoseResponse(
        key="tuneup_gain", channel="PERF", dose_unit="n (场次)",
        d_min=0.5, d_sat=1.5, e_max=0.015,
        thr_prov="PRED", thr_src="模型预测：0 场 ⇒ 0 效应（结构性）",
        sat_prov="PRED",
        sat_src="模型预测 e_max=0.015。⚠⚠ **本轮外部检索没有找到「热身赛剂量-响应」的一手"
                "研究**（见 README §8 未核）⇒ 该值**不可**当作文献值引用，它是一条待检验的预测",
        polarity=+1),
    # ---- 咖啡因：**方向**有共识，剂量-响应 PRED ----
    "caffeine_gain": DoseResponse(
        key="caffeine_gain", channel="PERF", dose_unit="mg/kg",
        d_min=1.0, d_sat=3.0, e_max=0.03,
        thr_prov="PRED", thr_src="模型预测：< 1 mg/kg 视为安慰剂剂量（⛔ 无一手阈值）",
        sat_prov="PRED",
        sat_src="模型预测 3 mg/kg 处饱和、e_max=0.03（⛔ 无一手效应量；"
                "⚠ 本包**未**为咖啡因单独取一手 meta ⇒ 见 README §8）",
        polarity=+1),
    # ---- 热身：**代价**通道（消耗糖原），方向 PRED ----
    "warmup_cost": DoseResponse(
        key="warmup_cost", channel="ENERGY", dose_unit="min",
        d_min=5.0, d_sat=30.0, e_max=0.02,
        thr_prov="PRED", thr_src="模型预测：< 5 min 不计入糖原预算（⛔ 无一手阈值）",
        sat_prov="PRED",
        sat_src="模型预测 e_max=0.02（热身最多吃掉 2% 的糖原预算；⛔ 无一手值）",
        polarity=-1),
}


def dose_response(key: str) -> DoseResponse:
    return DOSE_RESPONSES[key]


def dose_responses(**over: Dict) -> Dict[str, DoseResponse]:
    """注册表的一份副本，可**逐条**覆盖字段（⛔ 只给喂靶用，⛔ 不改生产默认）。"""
    out: Dict[str, DoseResponse] = {}
    for k, dr in DOSE_RESPONSES.items():
        o = over.get(k)
        out[k] = dataclasses.replace(dr, **o) if o else dr
    return out


# ======================================================================
# 2. 段位次权重（跟跑的**空间结构**）—— 与 Ω_T 的可判别性就住在这里
# ======================================================================
# ⚠ 这是一张**模型结构**（PRED），不是测量值。它要复现的是两篇 CFD 论文的**定性结构**：
#   (a) 领跑者拿不到尾流（位置 0 的权重 = 0）；
#   (b) 单列里**紧跟领跑者**的位次最好（Sports Biomech 2024：第 2 位 63.3%）；
#   (c) 越靠后权重越低（尾流沿列衰减）；
#   (d) 侧向并排会**加重**阻力（J Biomech 2021 逐字：'certain factors, such as runners on
#       the sides, can have a detrimental effect on drag reduction'）。
INLINE_SHAPE: Tuple[float, ...] = (0.00, 1.00, 0.76, 0.62, 0.55, 0.50, 0.46, 0.43)


def draft_factors(pattern: str, n_seg: int, g: float,
                  side_penalty: float = 0.0) -> List[float]:
    """每个位次的**经济性增益**（>=0 = 省力）。`n_seg` 在这里是**编队位次**，不是比赛分段。

    ⚠ 名字里的 n_seg 是复用（与其它算子的签名一致）；语义由 `pattern` 决定。
    """
    if pattern == "uniform":
        return [g] * n_seg
    if pattern == "inline":
        out: List[float] = []
        for i in range(n_seg):
            f = INLINE_SHAPE[i] if i < len(INLINE_SHAPE) else (
                INLINE_SHAPE[-1] * (0.92 ** (i - len(INLINE_SHAPE) + 1)))
            out.append(g * f)
        return out
    if pattern == "inline_sides":
        base = draft_factors("inline", n_seg, g, 0.0)
        # 第 3 位及以后：两侧都有人 ⇒ 局部加速 ⇒ 该位次**变差**
        return [b - (side_penalty if i >= 2 else 0.0) for i, b in enumerate(base)]
    if pattern == "front":
        # 领跑位次（模型里"跟在配速员后面"= 有人替你挡风 ⇒ 你拿满增益）
        return [g] * n_seg
    raise ValueError(f"draft_factors: no such pattern {pattern!r}")


# ======================================================================
# 3. 算子族  Ω_T / Ω_D / Ω_G / Ω_F / Ω_U
# ======================================================================
def tilt_factors(n_seg: int, tilt: float) -> List[float]:
    """Ω_T 的**形状**：u_i = 2i/(n-1) - 1 线性在 [-1, +1]；剖面 = 1 + tilt·u_i。

    ⚠ tilt=0 ⇒ 恒等（逐位）—— 这是 L2 的双向断言的一半。
    ⚠ 线性倾斜是**模型选择**（PRED）：文献里的『负分割』没有统一的倾斜函数形式。
    """
    if n_seg < 2:
        raise ValueError("tilt_factors: n_seg must be >= 2")
    return [1.0 + tilt * (2.0 * i / (n_seg - 1) - 1.0) for i in range(n_seg)]


def is_strictly_monotone(xs: Sequence[float]) -> bool:
    return all(xs[i] < xs[i + 1] for i in range(len(xs) - 1)) or \
           all(xs[i] > xs[i + 1] for i in range(len(xs) - 1))


def interior_max_index(xs: Sequence[float]) -> int:
    """剖面最大值所在的**最早的**位次（用于判 Ω_D 的"内部极大"）。"""
    best = max(xs)
    return xs.index(best)


def grade_cost_factors(grades: Sequence[float], coef_a: float,
                       coef_b: float) -> List[float]:
    """Ω_G：把坡度变成**每公里的代谢代价倍数**（二次式 —— Minetti 形式的对称化）。

        m(s) = 1 + a·s + b·s^2          （s = 坡度**分数**；0.03 = 3%）

    ⚠ 为什么必须是**二次**而不是线性（⭐ 这一步是我先算过才定的，见 L9 的分解）：
      · `a·s` 项给出**上下坡的不对称**（a>0 ⇒ 上坡贵于下坡省）；
      · `b·s^2` 项给出**凸性**（±s 都变贵）。
      ⚠ 只有 `a·s` 一项时，对称的上下坡会因**幂均值不等式**反而**更快**（见 L9 的 sym 腿）
        ⇒ 「坡道更慢」这件事在本模型里是**两个 ~0.3% 效应相抵**的结果，⛔ 不是自动成立的。
    ⭐ 参考值 (a=5.405, b=12.83) 按 **3% 坡度**校准：m(+3%) = 1.1737、m(-3%) = 0.8494。
      ⛔ 这两个系数是 **PRED** —— 本轮**未**取得坡度代价幅度的一手数值（见 README §8）；
         可引的一手只有**方向**（Front Bioeng 2025 doi:10.3389/fbioe.2025.1690023 逐字：
         'Uphill running requires great propulsion and energy expenditure ... By contrast,
         downhill running relies heavily on eccentric muscle contractions'）。
    """
    out: List[float] = []
    for s in grades:
        sf = float(s)
        m = 1.0 + coef_a * sf + coef_b * sf * sf
        if m <= 0.0:
            # 一个 <=0 的代价倍数在物理上无意义（下坡不可能"免费到负"）⇒ 抛，不静默截断
            raise ValueError(f"grade_cost_factors: non-positive cost factor {m} at grade {s}")
        out.append(m)
    return out


def reverse_course(xs: Sequence[float]) -> List[float]:
    """倒着跑同一条赛道（用于 L7 的**赛道反转**判据）。"""
    return list(reversed(xs))


# ======================================================================
# 4. 代价 / 时间 / 能量（本包的核心方程，⛔ 全部显式写出来，不藏在别处）
# ======================================================================
def cost_per_km(v: float, gamma: float, c0: float, b: float = 1.0) -> float:
    """每公里代谢代价 = c0 + b·v^gamma（v 是相对速度，1.0 = 目标配速）。"""
    if v <= 0:
        raise ValueError(f"cost_per_km: speed must be > 0, got {v}")
    if gamma <= 0:
        raise ValueError(f"cost_per_km: gamma must be > 0, got {gamma}")
    return c0 + b * v ** gamma


def profile_energy(seg_km: Sequence[float], mults: Sequence[float],
                   speeds: Sequence[float], gamma: float, c0: float,
                   b: float = 1.0) -> float:
    """E = Σ d_i · m_i · (c0 + b·v_i^gamma)"""
    return sum(d * m * cost_per_km(v, gamma, c0, b)
               for d, m, v in zip(seg_km, mults, speeds))


def profile_time(seg_km: Sequence[float], speeds: Sequence[float]) -> float:
    """T = Σ d_i / v_i（'AU' 时间单位；由**相对**速度给出，故与 s/km 差一个常数倍）"""
    return sum(d / v for d, v in zip(seg_km, speeds))


def optimal_speeds_closed(seg_km: Sequence[float], mults: Sequence[float],
                          gamma: float, c0: float, budget: float,
                          b: float = 1.0) -> List[float]:
    """⭐ 闭式解（Lagrange）：`v_i = V0 · m_i^(-1/(gamma+1))`，V0 由**预算**二分定出。

    ⚠ 这条**与 γ、c0、d_i 无关** —— 一阶条件里 `c0` 直接消掉，`d_i` 两侧同除。
      这正是「段同质 ⇒ 匀速最优」那条定理的内容（见模块 docstring）。
    """
    p = -1.0 / (gamma + 1.0)
    shape = [m ** p for m in mults]

    def energy(v0: float) -> float:
        return profile_energy(seg_km, mults, [v0 * s for s in shape], gamma, c0, b)

    lo, hi = 1e-6, 1e6
    if energy(lo) > budget:
        raise ValueError("optimal_speeds_closed: budget below the minimum-energy profile")
    if energy(hi) < budget:
        raise ValueError("optimal_speeds_closed: budget above the maximum-energy profile")
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if energy(mid) < budget:
            lo = mid
        else:
            hi = mid
    return [(0.5 * (lo + hi)) * s for s in shape]


def optimal_speeds_numeric(seg_km: Sequence[float], mults: Sequence[float],
                           gamma: float, c0: float, budget: float,
                           n_restart: int = 24, n_iter: int = 400,
                           seed: int = 7, b: float = 1.0) -> List[float]:
    """数值通路：**独立于**闭式解，用对数空间坐标下降最小化 T（约束 E <= budget 恒紧）。

    ⚠ 这条**不是**为了"更准"，是为了让 `optimal_speeds_closed` 有一条**独立**的通路去
      对拍（准则 32：量到的那一份必须就是写下的那一份 —— 两条路各自算、当场比）。
    参数化：剖面 = V0 · exp(z_i)，z 的坐标下降；V0 由**预算二分**钉住（约束恒紧）。
    """
    n = len(seg_km)
    if n < 2:
        raise ValueError("optimal_speeds_numeric: need n >= 2")
    rng = _LCG(seed)

    def speeds_from_z(z: Sequence[float]) -> List[float]:
        shape = [math.exp(x) for x in z]
        lo, hi = 1e-6, 1e6
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            e = profile_energy(seg_km, mults, [mid * s for s in shape], gamma, c0, b)
            if e < budget:
                lo = mid
            else:
                hi = mid
        v0 = 0.5 * (lo + hi)
        return [v0 * s for s in shape]

    best_z: Optional[List[float]] = None
    best_t = float("inf")
    for r in range(n_restart):
        if r == 0:
            z = [0.0] * n
        else:
            z = [0.6 * (rng.next() - 0.5) for _ in range(n)]
        step = 0.25
        t_cur = profile_time(seg_km, speeds_from_z(z))
        for _ in range(n_iter):
            improved = False
            for i in range(n):
                for sgn in (+1.0, -1.0):
                    z2 = list(z)
                    z2[i] += sgn * step
                    t2 = profile_time(seg_km, speeds_from_z(z2))
                    if t2 < t_cur - 1e-15:
                        z, t_cur, improved = z2, t2, True
            if not improved:
                step *= 0.5
                if step < 1e-9:
                    break
        if t_cur < best_t:
            best_t, best_z = t_cur, list(z)
    assert best_z is not None
    return speeds_from_z(best_z)


class _LCG:
    """极小的确定性伪随机（避免 import random 带来的跨版本差异）。"""

    def __init__(self, seed: int) -> None:
        self.s = (seed * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)

    def next(self) -> float:
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        return ((self.s >> 11) & ((1 << 53) - 1)) / float(1 << 53)


def tilt_of_profile(speeds: Sequence[float]) -> float:
    """把一个剖面反解成 (tilt, V0)：对 i 做最小二乘 ⇒ 只对**线性倾斜**族有意义。"""
    n = len(speeds)
    if n < 2:
        raise ValueError("tilt_of_profile: need n >= 2")
    us = [2.0 * i / (n - 1) - 1.0 for i in range(n)]
    mu = sum(us) / n
    mv = sum(speeds) / n
    num = sum((u - mu) * (v - mv) for u, v in zip(us, speeds))
    den = sum((u - mu) ** 2 for u in us)
    if den <= 0:
        raise ValueError("tilt_of_profile: degenerate abscissa")
    return num / den


def early_penalty_mults(n_seg: int, early_penalty: float,
                        central: float = 0.0, width: float = 0.5) -> List[float]:
    """早段额外代价的**形状**：`m_i = 1 + early_penalty · exp(-((i/(n-1) - central)/width)^2)`。

    ⚠ 公式只有**这一处**（准则 32）：facts_race_tactics 要拿**同一套** m_i 去算
      「同代价模型下的匀速」对照，⛔ 不许在 facts 里重抄一遍这个式子 ——
      重抄会让"两条通路"变成"两次抄写"。
    """
    if n_seg < 2:
        raise ValueError("early_penalty_mults: n_seg must be >= 2")
    return [1.0 + early_penalty * math.exp(-(((i / (n_seg - 1)) - central) / width) ** 2)
            for i in range(n_seg)]


def optim_with_early_penalty(seg_km: Sequence[float], gamma: float, c0: float,
                             budget: float, early_penalty: float,
                             central: float = 0.0, width: float = 0.5,
                             b: float = 1.0) -> List[float]:
    """⭐ 打破**段同质性**：前面的段额外贵 `early_penalty`（糖原/W' 的早段消耗）。

    ⚠ 这条**不是**从文献抄的（PRED）—— 它的作用是让「段同质 ⇒ 匀速最优」那条定理
      **有一个真的反例**：`early_penalty > 0` ⇒ 最优剖面**不再是匀速**，且方向是
      **前段更慢**（见 L3/L4）。喂靶把它设回 0 ⇒ 那两条律变红。
    ⚠ `early_penalty < 0` ⇒ 前段**更便宜** ⇒ 最优剖面**前快后慢 = 正分割 / 过冲起跑**
      （见 R2 的第二条腿）。
    """
    mults = early_penalty_mults(len(seg_km), early_penalty, central, width)
    return optimal_speeds_closed(seg_km, mults, gamma, c0, budget, b)


# ======================================================================
# 5. Ω_U（热身赛）—— 作用在**每日负荷序列**上，经 A3 的 impulse_response
#    ⚠ 这一族是本包与 A3（以及 ext/recovery / ext/psychology）**同形**的锚点。
# ======================================================================
@dataclass
class OpTrace:
    """算子作用后的轨迹 + 诊断（与 ext/recovery / ext/psychology 逐字同构）。"""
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


def op_tuneup(loads: Sequence[float], day: int, add_load: float,
              params: Optional[M.Params] = None) -> OpTrace:
    """Ω_U —— 热身赛：`w_day -> w_day + add_load`，其余日子**逐位不动**。

    症状：**单日尖峰**，且经 tau2 ⇒ 其急性余波**单调衰减**。
    ⭐ 与 Ω_T（配速倾斜，作用在段剖面上）的判别点：Ω_U 只动**一天**，
      ⛔ 不产生"天天都动一点"的形状（那是 Ω_A 的症状）。
    """
    n = len(loads)
    if not (0 <= day < n):
        raise ValueError(f"op_tuneup: day {day} outside [0, {n})")
    out = [float(w) for w in loads]
    out[day] += float(add_load)
    return _trace_from_loads("Omega_U/tuneup", out, loads, add_load, 1.0,
                             {"day": float(day), "add_load": float(add_load)}, params)


def op_scale(loads: Sequence[float], a: float,
             params: Optional[M.Params] = None) -> OpTrace:
    """Ω_A（对照组）—— 全身等比缩放：`w_t -> a·w_t`。用它可以证明 Ω_U **不是**它。"""
    if not (0.0 <= a <= 1.0):
        raise ValueError(f"op_scale: a must be in [0,1], got {a}")
    out = [a * float(w) for w in loads]
    return _trace_from_loads("Omega_A/scale", out, loads, a, 1.0 - a, {"a": a}, params)


# ======================================================================
# 6. 博弈（A4 F8-3）：**集团里的「谁领跑」**是一个没有对称均衡的博弈
# ======================================================================
# ⚠⚠ 设计的来由（准则 16/06：⛔ 别断言一个在你要的方向上恒真的东西）：
#   最初的版本想断言「名次回报把两人一起推离匀速」。**那条断言在本模型里结构上不可能成立**：
#   由 L3 的定理，匀速是**时间最优**的 ⇒ 任何剖面都不可能比匀速更快 ⇒ 名次回报只会更偏爱匀速。
#   ⇒ 「配速是**多体**对决」这句话的**真**落点不在配速剖面上，而在**角色**上：
#     ⭐ 有了跟跑，**跟在别人后面的人**比**领跑的人**省力 —— 而这两个角色**不能同时给两个人**。
#   ⇒ 于是「谁领跑」是一个**反协调（Chicken）博弈**：唯一的纯策略均衡全是**不对称**的。
#   ⭐ 这正是 A4 F8-3 那句「配速是**多体对决**，不是单机最优」的可计算形态，
#     也是**配速员（pacer）这个制度**存在的理由：它把一个没有对称均衡的博弈
#     换成一个**事前已分配好的角色**（Kipchoge 的 sub-2 尝试就是外部配速员）。

LEAD = "L"
FOLLOW = "F"
ROLE_ACTIONS: Tuple[str, ...] = (LEAD, FOLLOW)


def work_multiplier(my_act: str, opp_act: str, rp: "RaceParams") -> float:
    """一个**工作段**上，我这一侧的代谢代价倍数。

    · 我领跑、对手跟跑 ⇒ 我 1.0（无尾流），对手 1-g
    · 我领跑、对手也领跑 ⇒ 两人**并排**在队首 ⇒ 1 + side_penalty
      （⭐ J Biomech 2021 doi:10.1016/j.jbiomech.2021.110457 逐字：'certain factors, such as
        runners on the sides, can have a detrimental effect on drag reduction'）
    · 我领跑/跟跑与对手**相反** ⇒ 跟跑的一侧拿 1-g
    · 两人都选择跟跑 ⇒ **没有人真的在前面** ⇒ 只能并排 ⇒ 1 + side_penalty
      ⚠ 这一条是**模型的物理选择**（PRED），也是本博弈不对称结构的**唯一来源**：
        把 side_penalty 设成 0，(F,F) 就变成一个"两人白拿尾流"的荒谬但良定义的格子（见 L13）。
    """
    if my_act not in ROLE_ACTIONS or opp_act not in ROLE_ACTIONS:
        raise ValueError(f"work_multiplier: bad action {my_act!r}/{opp_act!r}")
    if my_act != opp_act:
        return 1.0 if my_act == LEAD else 1.0 - rp.draft_gain
    return 1.0 + rp.draft_side_penalty


def pair_times(my_acts: Sequence[str], opp_acts: Sequence[str],
               rp: "RaceParams") -> Tuple[float, float]:
    """双方在**前 n_seg-1 个工作段**上的动作序列 ⇒ (T_me, T_opp)。

    模型（⛔ 与 L3 的预算约束**同一套**，不是另造一个时间账）：
      E_budget = 参考配速匀速跑完全程的能量（= D·(c0+1)）；
      工作段消耗 Σ d·m_i·(c0+1)；**剩下的全部**投到**最后一段** ⇒
        `v_last = ((E_budget - E_work)/d - c0)^(1/gamma)`
      ⇒ 省下来的能量**全部**兑现成最后一段的速度（这就是"跟跑省力"能变成成绩的机制）。
    """
    n_work = rp.n_seg - 1
    if len(my_acts) != n_work or len(opp_acts) != n_work:
        raise ValueError(f"pair_times: need {n_work} work segments")
    if not (0.0 <= rp.draft_gain < 1.0):
        raise ValueError(f"pair_times: draft_gain out of range {rp.draft_gain}")

    total_km = rp.race_distance_km
    d = total_km / rp.n_seg
    budget = total_km * (rp.cost_c0 + 1.0)

    out: List[float] = []
    # ⚠⚠ 对手必须**逐位换过来** —— 2026-10-16 实伤：初版写成 `for acts in (my_acts, opp_acts)`
    #    而 zip 的第二个参数**始终是 opp_acts** ⇒ 算第二个人时把 opp 和自己配对 ⇒
    #    每一格都落进"动作相同"分支 ⇒ **列的收益是常数**（44.382），
    #    而 NE 判定里"列那一侧无可改进"于是**恒真**。结论碰巧对，理由是错的（准则 09：接线 != 生效）。
    for acts, other in ((my_acts, opp_acts), (opp_acts, my_acts)):
        mults = [work_multiplier(a, b_, rp) for a, b_ in zip(acts, other)]
        e_work = sum(d * m * (rp.cost_c0 + 1.0) for m in mults)
        e_last = budget - e_work
        inner = e_last / d - rp.cost_c0
        if inner <= 0.0:
            raise ValueError(
                f"pair_times: infeasible role profile (e_last={e_last:.4f} <= {rp.cost_c0}"
                f"*d) -- lower side_penalty/draft_gain or the pairing cannot finish")
        v_last = inner ** (1.0 / rp.cost_gamma)
        out.append(n_work * d / 1.0 + d / v_last)
    return out[0], out[1]


def stage_game(rp: "RaceParams") -> List[List[Tuple[float, float]]]:
    """**单段静态博弈**的收益矩阵（收益 = **负的完赛时间**，双方都想最小化自己的时间）。

    ⚠ 用"重复一整个工作段"的**长期均价**来生成静态矩阵（把 n_seg-1 段全部设成同一个动作）
      ⇒ 矩阵的两格仍然是**可复算的完赛时间**，⛔ 不是拍出来的效用。
    """
    n_work = rp.n_seg - 1
    mat: List[List[Tuple[float, float]]] = []
    for a in ROLE_ACTIONS:
        row: List[Tuple[float, float]] = []
        for b_ in ROLE_ACTIONS:
            t_me, t_opp = pair_times([a] * n_work, [b_] * n_work, rp)
            row.append((-t_me, -t_opp))
        mat.append(row)
    return mat


def pure_nash(mat: List[List[Tuple[float, float]]], tol: float = 1e-12
              ) -> List[Tuple[int, int]]:
    """**精确枚举**纯策略纳什均衡（2x2 ⇒ 全枚举 = 精确，⛔ 不用迭代近似）。"""
    m = len(mat)
    out: List[Tuple[int, int]] = []
    for i in range(m):
        for j in range(m):
            if any(mat[k][j][0] > mat[i][j][0] + tol for k in range(m)):
                continue
            if any(mat[i][k][1] > mat[i][j][1] + tol for k in range(m)):
                continue
            out.append((i, j))
    return out


def ne_cells(mat: List[List[Tuple[float, float]]]) -> List[Tuple[str, str]]:
    return [(ROLE_ACTIONS[i], ROLE_ACTIONS[j]) for i, j in pure_nash(mat)]


def exante_expectation(mat: List[List[Tuple[float, float]]],
                       ne: Sequence[Tuple[int, int]]) -> float:
    """**事前对称**的选手的期望收益（他有一半概率当行、一半当列）。

    ⚠ 这一条是必须的：均衡格 (L,F) 与 (F,L) 对**具体某个人**是不对称的，
      但两个人在**事前**是对称的 ⇒ 只有期望值才是两个人的共同比较对象。
    """
    if not ne:
        raise ValueError("exante_expectation: empty equilibrium set")
    vals = []
    for i, j in ne:
        vals.append(0.5 * mat[i][j][0] + 0.5 * mat[i][j][1])
    return sum(vals) / len(vals)


def share_the_lead_times(rp: "RaceParams", share: float = 0.5) -> Tuple[float, float]:
    """**合作**方案：两人按 `share` 的比例**轮流领跑**（事前分配角色，⛔ 不在赛中博弈）。

    ⚠ 这是**配速员制度**在模型里的对应物：把一个"没有对称均衡"的博弈替换成
      一条**事前定好的角色分配规则**。
    ⚠⚠ 「轮流」的段数是整数 ⇒ 奇数个工作段**一定**分不匀（7 段 ⇒ 一人领 4、一人领 3），
      而**领跑多的那个人一定更慢** ⇒ 只算一种分法 = 把这份人为的不对称**塞进**"合作收益"里。
      （2026-10-16 实伤：初版还把 opp 的动作序列写成 my 的**逐位取反** —— 那会让两人在某个
       工作段上**同时领跑**（并排），报出两端 T = 41.72/44.38，差 2.6 AU。）
      ⇒ ⭐ 正确做法：my 领 a 段、opp 领 (n_work-a) 段（**互补**），
        再对 `a` 的两种取法 {4, 3} 取事前平均（谁多领一段由**掷硬币**决定）。
    """
    n_work = rp.n_seg - 1
    n_lead = int(round(share * n_work))
    if not (0 <= n_lead <= n_work):
        raise ValueError(f"share_the_lead_times: share {share} gives {n_lead} lead segments")
    ts: List[Tuple[float, float]] = []
    for a in sorted({n_lead, n_work - n_lead}):
        my = [LEAD] * a + [FOLLOW] * (n_work - a)
        opp = [FOLLOW] * a + [LEAD] * (n_work - a)
        ts.append(pair_times(my, opp, rp))
    t_me = sum(t[0] for t in ts) / len(ts)
    t_opp = sum(t[1] for t in ts) / len(ts)
    return t_me, t_opp


def solo_time(rp: "RaceParams") -> float:
    """**单机**参照：没有集团、没有跟跑 ⇒ 全部工作段 m = 1。"""
    n_work = rp.n_seg - 1
    t, _ = pair_times([LEAD] * n_work, [LEAD] * n_work, _solo_rp(rp))
    return t


def _solo_rp(rp: "RaceParams") -> "RaceParams":
    """把 `draft_gain` 与 `draft_side_penalty` 都清零的一份参数副本（单机对照用）。"""
    return dataclasses.replace(rp, draft_gain=_SOLO_G, draft_side_penalty=0.0)


# `pair_times` 对 `draft_gain` 做了范围校验，单机对照需要一个合法的占位值；
# ⚠ 它只是让 `work_multiplier` 的两个"相反动作"分支都返回 1.0（因为 side=0 且
#   所有动作都是 LEAD ⇒ 只会走"两人都 LEAD"那一支）⇒ 这个数**不进任何结果**（L14 会断言这一点）。
_SOLO_G = 0.5


# ======================================================================
# 7. 最优停时（A4 L10）：冲刺时刻是一条**不可逆承诺**
# ======================================================================
def kick_dp(n_seg: int, e_bins: int, v0: float, kick_mult: float,
            gamma: float, c0: float, seg_km: float = 1.0
            ) -> Dict[Tuple[int, int], float]:
    """状态 = (剩余段数 m, 剩余能量档 e)。动作 ∈ {常规, kick}。

    ⚠ **承诺语义**：一旦 kick，**余下全部 m 段**都按 kick 速度跑（不可逆）。
      ⇒ 这正是"最优停时"而不是"逐段贪心"的那件事，也是 L15/L16 断言的对象。
    价值 = 完赛时间（越小越好）；不可行 ⇒ +inf。
    """
    if n_seg < 1:
        raise ValueError("kick_dp: n_seg must be >= 1")
    if v0 <= 0 or kick_mult <= 1.0:
        raise ValueError("kick_dp: need v0 > 0 and kick_mult > 1")
    v_k = v0 * kick_mult
    c_n = cost_per_km(v0, gamma, c0)
    c_k = cost_per_km(v_k, gamma, c0)
    V: Dict[Tuple[int, int], float] = {}
    for e in range(e_bins + 1):
        V[(0, e)] = 0.0
    for m in range(1, n_seg + 1):
        for e in range(e_bins + 1):
            best = float("inf")
            # 动作 1：现在开始 kick（覆盖余下 m 段）
            if e >= m * c_k - 1e-12:
                best = min(best, m * seg_km / v_k)
            # 动作 2：本段常规，之后最优
            e2 = e - c_n
            if e2 >= -1e-12:
                sub = V[(m - 1, int(round(max(0.0, e2))))]
                if sub < float("inf"):
                    best = min(best, seg_km / v0 + sub)
            V[(m, e)] = best
    return V


def kick_optimal(m: int, e: int, V: Dict[Tuple[int, int], float], v0: float,
                 kick_mult: float, gamma: float, c0: float,
                 seg_km: float = 1.0) -> bool:
    """在状态 (m, e) 上，`kick 现在就承诺` 是不是**严格**最优？"""
    v_k = v0 * kick_mult
    c_k = cost_per_km(v_k, gamma, c0)
    c_n = cost_per_km(v0, gamma, c0)
    if e < m * c_k - 1e-12:
        return False
    t_kick = m * seg_km / v_k
    e2 = e - c_n
    t_hold = float("inf")
    if e2 >= -1e-12:
        sub = V[(m - 1, int(round(max(0.0, e2))))]
        if sub < float("inf"):
            t_hold = seg_km / v0 + sub
    return t_kick < t_hold - 1e-12


def kick_thresholds(n_seg: int, e_bins: int, v0: float, kick_mult: float,
                    gamma: float, c0: float, seg_km: float = 1.0
                    ) -> Dict[int, Optional[int]]:
    """每个剩余能量档 e ⇒ **最大**的「该 kick 的剩余段数」（None = 任何段数都不该 kick）。

    ⭐ 阈值语义：「还剩 <= m*(e) 段时 kick 才最优」 ⇒ 这是一个**距离阈值策略**。
    """
    V = kick_dp(n_seg, e_bins, v0, kick_mult, gamma, c0, seg_km)
    out: Dict[int, Optional[int]] = {}
    for e in range(e_bins + 1):
        thr: Optional[int] = None
        for m in range(1, n_seg + 1):
            if kick_optimal(m, e, V, v0, kick_mult, gamma, c0, seg_km):
                thr = m
        out[e] = thr
    return out


# ======================================================================
# 8. 成绩预测（Riegel / Daniels / 个体化）—— **只读复用** A3 的方程
# ======================================================================
def riegel_from_half(t_half_min: float, k: float, d_half_km: float = 21.0975,
                     d_full_km: float = 42.195) -> float:
    """把半马成绩外推到全马（A3 的 `riegel_time`，⛔ 本文件不复制它的方程）。"""
    return M.riegel_time(t_half_min, d_half_km, d_full_km, k)


def implied_reference_duration(time_saved_s: float, vel_gain: float) -> float:
    """⭐ 由「速度提升 x% ⇒ 省 t 秒」**反解**出该论文隐含的参照完赛时长。

        T_ref = t_saved / (1 - 1/(1+vel_gain))

    ⚠ 这条存在的理由：两篇 CFD 论文各报了一个"省多少秒"，但**都没说参照时长**。
      反解出来一比 ⇒ 两个"省秒数"是否**可通约**当场可判（见 R6）。
    """
    if not (0.0 < vel_gain < 1.0):
        raise ValueError(f"implied_reference_duration: vel_gain out of range {vel_gain}")
    frac = 1.0 - 1.0 / (1.0 + vel_gain)
    return time_saved_s / frac


def gamma_from_econ_speed(econ_gain: float, vel_gain: float) -> float:
    """⭐ 由「经济性提升 e% ⇒ 速度提升 x%」反解代价指数 γ。

    模型：同一代谢率下 `(1-e)·v'^γ = v^γ`（c0 项在 v 的幂律主导下忽略，见 L5 的两条腿）
      ⇒ `v'/v = (1-e)^(-1/γ)` ⇒ `γ = -ln(1-e) / ln(v'/v)`
    """
    if not (0.0 < econ_gain < 1.0):
        raise ValueError(f"gamma_from_econ_speed: econ_gain out of range {econ_gain}")
    if vel_gain <= 0.0:
        raise ValueError(f"gamma_from_econ_speed: vel_gain must be > 0, got {vel_gain}")
    return -math.log(1.0 - econ_gain) / math.log(1.0 + vel_gain)


def eb_marathon_prediction(log_prior: Sequence[float], log_pop_mean: float,
                           tau2: float, sig2: float) -> float:
    """经验贝叶斯：把本人既往比赛的 log 用时向总体均值收缩（A4 L8 的落地）。

        w = n/(n + sig2/tau2) ;  pred = w·mean(prior) + (1-w)·pop_mean

    ⚠ 与 ext/psychology 的 `shrinkage_factor` **同形但是独立实现**（不同域、不同单位）；
      本文件不 import 它（跨包 import 会让两个域包互相耦合）。
    """
    n = len(log_prior)
    if n == 0:
        return log_pop_mean
    if tau2 <= 0 or sig2 <= 0:
        raise ValueError("eb_marathon_prediction: tau2/sig2 must be > 0")
    w = n / (n + sig2 / tau2)
    return w * (sum(log_prior) / n) + (1.0 - w) * log_pop_mean


def eb_weight_numeric(log_prior: Sequence[float], log_pop_mean: float,
                      tau2: float, sig2: float) -> float:
    """⭐ **独立**反解权重：用两个探针点解出 `w`（⛔ 不复用闭式）。

    与 ext/psychology 的 `shrinkage_weight_numeric` 同一手法：**别用两处各自计算去
      预测它们相等**（准则 32）—— 这里就是让闭式与数值各自算一遍，再当场比。
    """
    a = eb_marathon_prediction([log_pop_mean] * len(log_prior), log_pop_mean, tau2, sig2)
    b = eb_marathon_prediction([log_pop_mean + 1.0] * len(log_prior), log_pop_mean,
                               tau2, sig2)
    return b - a


# ======================================================================
# 9. 算子律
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


def _flat_segments(n_seg: int, total_km: float = 42.195) -> List[float]:
    return [total_km / n_seg] * n_seg


def flat_segments(n_seg: int, total_km: float = 42.195) -> List[float]:
    """**公开别名**：facts_race_tactics 要拿**同一套**分段去算它的对照臂。

    ⚠ 存在的理由（准则 32）：事实文件若自己写一遍 `[42.195/n]*n`，那"两条通路对拍"
      就退化成"两次抄写"—— 而这个常数一旦改了，两次抄写**不会一起改**。
    """
    return _flat_segments(n_seg, total_km)


def check_operator_laws(loads: Optional[Sequence[float]] = None,
                        params: Optional[M.Params] = None,
                        rp: Optional["RaceParams"] = None) -> List[LawResult]:
    """逐条断言算子律。每条都**能红**（见 run_race_tactics.py --selftest）。"""
    p = params or M.Params()
    P0 = rp or RaceParams()
    loads = list(loads) if loads is not None else M.synthetic_history()
    seg = _flat_segments(P0.n_seg)
    res: List[LawResult] = []

    # L1 —— 剂量-响应自身：单调 + 端点 + 有界
    ok = True
    det = []
    for key, dr in DOSE_RESPONSES.items():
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
        det.append(f"{key}:mono={mono},range={rng},lo={lo},hi={hi}")
    res.append(LawResult("L1 dose-response monotone/endpoints/bounded", ok, " | ".join(det)))

    # L2 —— Ω_T 的**恒等条件**：tilt == 0 ⇒ 剖面与基线**逐位相等**
    base_v = optimal_speeds_closed(seg, [1.0] * P0.n_seg, P0.cost_gamma, P0.cost_c0,
                                   P0.race_budget)
    t0 = [v * f for v, f in zip(base_v, tilt_factors(P0.n_seg, 0.0))]
    t1 = [v * f for v, f in zip(base_v, tilt_factors(P0.n_seg, 0.05))]
    res.append(LawResult("L2 Omega_T identity iff tilt == 0 (byte-identical profile)",
                         _allclose(t0, base_v) and not _allclose(t1, base_v, tol=1e-9),
                         f"tilt=0 identical={_allclose(t0, base_v)} ; "
                         f"tilt=0.05 identical={_allclose(t1, base_v, tol=1e-9)}"))

    # L3 —— ⭐ 段同质 ⇒ 匀速最优：**闭式 vs 数值，两条独立通路**
    v_closed = optimal_speeds_closed(seg, [1.0] * P0.n_seg, P0.cost_gamma, P0.cost_c0,
                                     P0.race_budget)
    v_num = optimal_speeds_numeric(seg, [1.0] * P0.n_seg, P0.cost_gamma, P0.cost_c0,
                                   P0.race_budget, n_restart=2, n_iter=120)
    even = all(abs(v - v_closed[0]) <= 1e-12 * max(v_closed[0], 1.0) for v in v_closed)
    agree = max(abs(a - b) for a, b in zip(v_closed, v_num)) <= 1e-4 * v_closed[0]
    res.append(LawResult("L3 homogeneous segments => EVEN split optimal "
                         "(closed form == numeric descent)",
                         even and agree,
                         f"closed spread={max(v_closed) - min(v_closed):.3e} (==0 ⇒ 匀速) ; "
                         f"closed vs numeric max|diff|={max(abs(a - b) for a, b in zip(v_closed, v_num)):.3e}"))

    # L4 —— ⭐ 打破同质性 ⇒ 最优剖面**不再是匀速**，且方向是**前段更慢**
    v_pen = optim_with_early_penalty(seg, P0.cost_gamma, P0.cost_c0, P0.race_budget,
                                     P0.cost_early_penalty)
    n = P0.n_seg
    front_slower = sum(v_pen[:n // 2]) / (n // 2) < sum(v_pen[n - n // 2:]) / (n - n // 2)
    knobs = [0.0, 0.15, 0.35]
    tilts = []
    for kk in knobs:
        vv = optim_with_early_penalty(seg, P0.cost_gamma, P0.cost_c0, P0.race_budget, kk)
        tilts.append(tilt_of_profile(vv))
    monotone_tilt = all(tilts[i] <= tilts[i + 1] + 1e-12 for i in range(len(tilts) - 1))
    not_even = not all(abs(v - v_pen[0]) <= 1e-12 for v in v_pen)
    zero_is_even = all(abs(v - 1.0) <= 1e-9 for v in
                       optim_with_early_penalty(seg, P0.cost_gamma, P0.cost_c0,
                                                P0.race_budget, 0.0))
    res.append(LawResult("L4 early-segment penalty BREAKS evenness; direction = FRONT SLOWER "
                         "(tilt > 0 = negative split); monotone in the penalty",
                         not_even and front_slower and monotone_tilt
                         and tilt_of_profile(v_pen) > 0.0 and zero_is_even,
                         f"tilt of optimal profile = {tilt_of_profile(v_pen):+.6f} (>0 = 负分割) ; "
                         f"mean speed first half vs second = "
                         f"{sum(v_pen[:n // 2]) / (n // 2):.6f} vs "
                         f"{sum(v_pen[n - n // 2:]) / (n - n // 2):.6f} ; "
                         f"tilts over penalty {{0,0.15,0.35}} = "
                         f"{['%.5f' % t for t in tilts]} ; penalty=0 reproduces even="
                         f"{zero_is_even}"))

    # L5 —— ⭐ γ 的**两篇交叉核对**：从一篇的经济性/速度对反解 γ，去预测另一篇
    g_a = gamma_from_econ_speed(P0.econ_gain_a, P0.vel_gain_a)
    g_b = gamma_from_econ_speed(P0.econ_gain_b, P0.vel_gain_b)
    rel = abs(g_a - g_b) / g_a
    res.append(LawResult("L5 cost exponent cross-checked across TWO independent papers",
                         rel <= P0.gamma_cross_tol,
                         f"gamma(J Biomech 2021 econ {P0.econ_gain_a:.3f}/vel {P0.vel_gain_a:.3f})"
                         f"={g_a:.6f} ; gamma(Sports Biomech 2024 econ {P0.econ_gain_b:.3f}/"
                         f"vel {P0.vel_gain_b:.3f})={g_b:.6f} ; |rel|={rel:.5f} "
                         f"(<= {P0.gamma_cross_tol})"))

    # L6 —— ⭐ 跟跑增益**被气动占比上界夹住**（两篇的隐含气动占比都落在发表带内）
    imp_a = P0.econ_gain_a / P0.drag_red_a
    imp_b = P0.econ_gain_b / P0.drag_red_b
    in_band = (P0.aero_frac_lo <= imp_a <= P0.aero_frac_hi
               and P0.aero_frac_lo <= imp_b <= P0.aero_frac_hi)
    res.append(LawResult("L6 implied aero fractions both lie inside the published band",
                         in_band,
                         f"implied(J Biomech)={imp_a:.4f} ; implied(Sports Biomech)={imp_b:.4f} ; "
                         f"published band [{P0.aero_frac_lo}, {P0.aero_frac_hi}] (J Biomech 2021)"))

    # L7 —— ⭐ Ω_D 的剖面**不是单调的**（内部极大），而 Ω_T 的**是**单调的
    df = draft_factors("inline", P0.draft_positions, P0.draft_gain, P0.draft_side_penalty)
    tf = tilt_factors(P0.draft_positions + 1, 0.05)[:P0.draft_positions]
    res.append(LawResult("L7 Omega_D profile has an INTERIOR max; Omega_T's is monotone "
                         "(=> the two are separable by shape alone)",
                         (not is_strictly_monotone(df)) and is_strictly_monotone(tf)
                         and interior_max_index(df) == 1,
                         f"draft factors={['%.3f' % x for x in df]} max at index "
                         f"{interior_max_index(df)} ; tilt factors monotone="
                         f"{is_strictly_monotone(tf)}"))

    # L8 —— ⭐ Ω_G 的不对称住在**代价**上，而在**速度**上被幂映射翻了个方向
    #        （⭐ 这一条是先算出来才写成断言的：初版我把"上坡减速更多"直接当成断言 —— 它是**假**的）
    g_ref = P0.course_grade_pct / 100.0
    m_up = grade_cost_factors([g_ref], P0.grade_coef_a, P0.grade_coef_b)[0]
    m_dn = grade_cost_factors([-g_ref], P0.grade_coef_a, P0.grade_coef_b)[0]
    p_exp = -1.0 / (P0.cost_gamma + 1.0)
    slow = m_up ** p_exp      # 上坡速度因子（<1）
    fast = m_dn ** p_exp      # 下坡速度因子（>1）
    cost_asym = (m_up - 1.0) > (1.0 - m_dn)          # 代价侧：上坡**更贵**
    speed_flip = (1.0 - slow) < (fast - 1.0)          # 速度侧：下坡**更快**（方向反了）
    res.append(LawResult("L8 grade asymmetry lives on the COST side, and the power map FLIPS it "
                         "on the SPEED side (=> the two partly cancel)",
                         cost_asym and speed_flip and slow < 1.0 < fast,
                         f"at grade +/-{P0.course_grade_pct}%: cost multipliers "
                         f"{m_up:.4f}/{m_dn:.4f} => cost asymmetry "
                         f"+{m_up - 1.0:.4f}/-{1.0 - m_dn:.4f} (up costs MORE) ; speed factors "
                         f"{slow:.6f}/{fast:.6f} => slowdown {1.0 - slow:.6f} < speedup "
                         f"{fast - 1.0:.6f} (REVERSED) ; because m -> m^(-1/(gamma+1)) is "
                         f"convex"))

    # L9 —— ⭐ 坡道净惩罚 = **两个可比效应的相抵**（把两个机制**分开量**，⛔ 不混成一个数）
    pen_sym = course_net_penalty(P0, cap=1e9, symmetric=True)
    pen_asym = course_net_penalty(P0, cap=1e9)
    pen_cap = course_net_penalty(P0, cap=P0.grade_vcap)
    res.append(LawResult("L9 grade net penalty DECOMPOSED: (symmetry leg) < 1 < (asymmetry leg), "
                         "and the downhill cap only RAISES it",
                         pen_sym < 1.0 and pen_asym > 1.0 and pen_cap >= pen_asym - 1e-15,
                         f"penalty(symmetric costs, no cap)={pen_sym:.6f} (<1 => hilly FASTER "
                         f"by the power-mean inequality) ; penalty(reference asym, no cap)="
                         f"{pen_asym:.6f} ; penalty(cap={P0.grade_vcap})={pen_cap:.6f} "
                         f"=> 『坡道更慢』的**符号**来自上下坡不对称，而它只赢 "
                         f"{(pen_asym - 1.0) * 100:.3f}%（脆）"))

    # L10 —— Ω_U 的**前缀恒等**：热身赛那一天之前，负荷序列逐位不动
    day = P0.tuneup_day_index(len(loads))
    tr = op_tuneup(loads, day, P0.tuneup_load, p)
    pre_ok = _allclose(tr.load_out[:day], [float(w) for w in loads[:day]])
    one_day = sum(1 for i, w in enumerate(tr.load_out) if abs(w - float(loads[i])) > 1e-12) == 1
    res.append(LawResult("L10 Omega_U prefix identity (only ONE day changes)",
                         pre_ok and one_day,
                         f"day={day} ; prefix identical={pre_ok} ; changed days="
                         f"{sum(1 for i, w in enumerate(tr.load_out) if abs(w - float(loads[i])) > 1e-12)}"))

    # L11 —— ⭐ Ω_U ≢ Ω_A：单日尖峰与等比缩放**必须**给出不同轨迹
    sc = op_scale(loads, 0.9, p)
    differ = not _allclose(tr.ctl, sc.ctl, tol=1e-9)
    tail_decay = tr.atl[day] > tr.atl[min(day + 5, len(tr.atl) - 1)] > 0.0
    res.append(LawResult("L11 Omega_U != Omega_A (spike vs global scaling); ATL decays after "
                         "the spike",
                         differ and tail_decay,
                         f"CTL differ={differ} ; ATL[day]={tr.atl[day]:.4f} > "
                         f"ATL[day+5]={tr.atl[min(day + 5, len(tr.atl) - 1)]:.4f} > 0"))

    # L12 —— ⭐ 反协调：参考场景下**纯策略均衡全是"不对称"格**，(L,L) 与 (F,F) 都不是均衡
    mat = stage_game(P0)
    ne = ne_cells(mat)
    ne_set = set(ne)
    res.append(LawResult(
        "L12 the lead/follow game has NO symmetric pure NE (anti-coordination: the role "
        "asymmetry is not an assumption, it is the equilibrium)",
        ne_set == {(LEAD, FOLLOW), (FOLLOW, LEAD)},
        f"NE={ne} ; (L,L) in NE={(LEAD, LEAD) in ne_set} ; (F,F) in NE={(FOLLOW, FOLLOW) in ne_set} ; "
        f"payoff matrix as TIMES (row=me, col=opp) = "
        f"{[[round(-mat[i][j][0], 6) for j in range(2)] for i in range(2)]}"))

    # L13 —— ⭐ 把博弈的不对称结构拆成**两只承重腿**，每只由一个旋钮扛（⛔ 联合断言会掩盖
    #         "哪一只在承重"；分开断言 ⇒ 拿掉任一只，**各自**都变红）
    mat_side0 = stage_game(dataclasses.replace(P0, draft_side_penalty=0.0))
    mat_g0 = stage_game(dataclasses.replace(P0, draft_gain=0.0))
    ne_side0 = set(ne_cells(mat_side0))
    ne_g0 = set(ne_cells(mat_g0))
    leg_side = (FOLLOW, FOLLOW) not in ne_set and (FOLLOW, FOLLOW) in ne_side0
    # ⭐ 第二条腿是**反向**的：`draft_gain` 对**均衡集合**毫无影响（它只改变赌注大小，见 L14）
    leg_draft_inert = (ne_g0 == ne_set)
    res.append(LawResult(
        "L13 WHICH knob carries the structure: the anti-coordination is carried by "
        "side_penalty (set it to 0 and the symmetric (F,F) enters the NE set), while "
        "draft_gain does NOT change the NE set at all",
        leg_side and leg_draft_inert,
        f"NE(ref)={sorted(ne_set)} ; NE(side_penalty=0)={sorted(ne_side0)} "
        f"(=> (F,F) enters) ; NE(draft_gain=0)={sorted(ne_g0)} "
        f"(=> unchanged: {leg_draft_inert})"))

    # L14 —— ⭐ 事前合作（轮流领跑 = **配速员制度**）严格优于均衡；且增益**需要**跟跑存在
    sh_me, sh_opp = share_the_lead_times(P0, 0.5)
    ex_ne = exante_expectation(mat, pure_nash(mat))
    gains = []
    for g in (0.0, 0.02, 0.044, 0.06):
        rp_g = dataclasses.replace(P0, draft_gain=g)
        m_g = stage_game(rp_g)
        s_me, _s_opp = share_the_lead_times(rp_g, 0.5)
        gains.append((-s_me) - exante_expectation(m_g, pure_nash(m_g)))
    mono = all(gains[i] <= gains[i + 1] + 1e-12 for i in range(len(gains) - 1))
    solo_t = solo_time(P0)
    res.append(LawResult(
        "L14 ex-ante COOPERATION (shared lead) strictly beats the NE, and the whole gain is "
        "attributable to drafting (gain == 0 exactly when draft_gain == 0)",
        abs(sh_me - sh_opp) <= 1e-12 and (-sh_me) > ex_ne + 1e-12
        and abs(gains[0]) <= 1e-15 and mono
        and abs(solo_t - P0.race_distance_km) <= 1e-9,
        f"share-the-lead T (both) = {sh_me:.6f}/{sh_opp:.6f} (symmetric) ; ex-ante NE payoff "
        f"= {ex_ne:.6f} (=> T {(-ex_ne):.6f}) ; GAIN = {(-sh_me) - ex_ne:.6f} AU ; "
        f"gains over draft_gain {{0,0.02,0.044,0.06}} = {['%.6f' % x for x in gains]} ; "
        f"solo T = {solo_t:.6f} (== distance {P0.race_distance_km} => the solo placeholder "
        f"gain {_SOLO_G} leaks nowhere)"))

    # L15 —— ⭐ 最优停时：存在**距离阈值**策略，且阈值随剩余能量**单调不减**
    thr = kick_thresholds(P0.kick_n_seg, P0.kick_e_bins, 1.0, P0.kick_speed_mult,
                          P0.cost_gamma, P0.cost_c0)
    vals = [(e, m) for e, m in sorted(thr.items()) if m is not None]
    mono = all(vals[i][1] <= vals[i + 1][1] for i in range(len(vals) - 1))
    res.append(LawResult("L15 kick rule is a DISTANCE THRESHOLD and the threshold is "
                         "non-decreasing in remaining energy",
                         len(vals) > 0 and mono,
                         f"thresholds (energy -> max remaining segments) = {vals} ; monotone={mono}"))

    # L16 —— ⭐ 固定距离计划**被**状态依赖计划**严格支配**
    V = kick_dp(P0.kick_n_seg, P0.kick_e_bins, 1.0, P0.kick_speed_mult,
                P0.cost_gamma, P0.cost_c0)
    dom = fixed_kick_is_dominated(V, P0.kick_n_seg, P0.kick_e_bins, 1.0,
                                  P0.kick_speed_mult, P0.cost_gamma, P0.cost_c0,
                                  P0.kick_fixed_rule_at)
    res.append(LawResult("L16 a FIXED 'kick when N segments remain' plan is strictly dominated "
                         "by the state-dependent rule",
                         dom > 0,
                         f"states where the fixed plan loses strictly = {dom}"))

    # L17 —— 经验贝叶斯：闭式 vs 数值（**两条独立通路**）
    lp = [math.log(200.0), math.log(198.0)]
    w_closed = (len(lp) / (len(lp) + P0.sig2_race / P0.tau2_race))
    w_num = eb_weight_numeric(lp, math.log(205.0), P0.tau2_race, P0.sig2_race)
    res.append(LawResult("L17 shrinkage closed form == numeric probe (two independent routes)",
                         abs(w_closed - w_num) <= 1e-12,
                         f"closed={w_closed:.9f} ; numeric={w_num:.9f}"))

    # L18 —— 经验贝叶斯的极限与单调性（**两面都断言**，⛔ 只断言一边 = 对放松方向失明）
    #        ⚠ 上限腿用**陈述出来的松界**（w > 0.999 且随 n 单调增），⛔ 不用"1-1e-6"
    #          那种把闭式再抄一遍的写法（准则 32：别让两条通路互相预测）
    f0 = eb_weight_numeric([], math.log(205.0), P0.tau2_race, P0.sig2_race)
    pred0 = eb_marathon_prediction([], math.log(205.0), P0.tau2_race, P0.sig2_race)
    ws = [eb_weight_numeric([math.log(200.0)] * k, math.log(205.0),
                            P0.tau2_race, P0.sig2_race) for k in (1, 2, 5, 20, 1000, 100000)]
    mono = all(ws[i] < ws[i + 1] + 1e-15 for i in range(len(ws) - 1))
    res.append(LawResult("L18 shrinkage limits both sides (n=0 => weight 0 EXACTLY and pred == "
                         "pop mean ; for large n => weight > 0.999, monotone increasing)",
                         abs(f0) <= 1e-15 and abs(pred0 - math.log(205.0)) <= 1e-12
                         and mono and ws[-1] > 0.999 and ws[0] < 0.25,
                         f"w(n=0)={f0:.3e} ; pred(n=0)==pop_mean:"
                         f"{abs(pred0 - math.log(205.0)) <= 1e-12} ; w over n="
                         f"{{1,2,5,20,1000,100000}} = {['%.6f' % x for x in ws]} ; "
                         f"monotone={mono}"))

    # L19 —— Riegel 外推的**方向**：同一参照半马下，Riegel 的马拉松外推比 Daniels
    #         的 VDOT 等效曲线**更快**（= 低估完赛时间，BMC 2016 的那条偏差方向）
    t_half = P0.ref_half_min
    t_riegel = riegel_from_half(t_half, P0.riegel_k)
    vdot = vdot_from_half(t_half)
    t_daniels = M.daniels_time_for_vdot(vdot, 42.195)
    # ⭐ 这一条**推翻了本包初版的一句断言**（准则 02：转述必须复算）：
    #   初版想断言「Riegel 相对 Daniels 低估 >=10 min」（照抄 BMC 2016 的措辞）。
    #   实测下来两者只差 **0.04 min** ⇒ 那句"10 min"**不可能**是 Riegel-vs-Daniels 的差别
    #   （BMC 2016 比的是 Riegel vs **用本人既往比赛**的模型，不是 vs Daniels）。
    #   ⇒ 本律改成一个**双向的、量级很小**的断言，并把这条订正写进 facts 的 LIMIT。
    res.append(LawResult("L19 Riegel-from-half and the Daniels VDOT curve agree to within "
                         "0.5 min at the SAME reference half (so the published '>=10 min' "
                         "under-prediction CANNOT come from a Riegel-vs-Daniels difference)",
                         0.0 < (t_daniels - t_riegel) < 0.5,
                         f"ref half = {t_half} min => VDOT = {vdot:.4f} ; "
                         f"Riegel(k={P0.riegel_k}) = {t_riegel:.4f} min vs "
                         f"Daniels(VDOT) = {t_daniels:.4f} min ; "
                         f"Riegel is FASTER by only {t_daniels - t_riegel:+.4f} min"))
    return res


# ----------------------------------------------------------------------
# 辅助：坡道净惩罚 / 固定冲刺计划被支配的状态数
# ----------------------------------------------------------------------
def course_grade_sequence(n_seg: int, grade_pct: float) -> List[float]:
    """一条**升降对称**的坡道：前半 +grade_pct，后半 -grade_pct，返回**分数**（PRED 形状）。

    ⚠ 这条赛道是**模型构造的**（PRED），⛔ 不是对某场真实比赛测量；它的作用是让
      「坡道 vs 平坦」这条判据有一个**可复现**的横轴。
    """
    if n_seg < 2:
        raise ValueError("course_grade_sequence: need n_seg >= 2")
    half = n_seg // 2
    g = grade_pct / 100.0
    return [g] * half + [-g] * (n_seg - half)


def course_net_penalty(rp: "RaceParams", cap: float = 1e9,
                       symmetric: bool = False) -> float:
    """同升降的坡道 vs 平坦赛道：`T_hilly / T_flat`（>1 ⇒ 坡道更慢）。

    模型：分段的最优速度 `v_i ∝ m_i^(-1/(gamma+1))`（Lagrange，见 L3），
      ⇒ 时间贡献 `∝ d_i · m_i^(1/(gamma+1))`；平坦赛道取 `m = 1`。
    ⚠ `cap` = **下坡最大提速倍数**（PRED；离心/制动约束 ⇒ 下坡不可能无限提速）。
    ⚠ `symmetric=True` ⇒ 用 `|s|` 的**对称**系数（抹掉上下坡不对称、只留凸性）
      —— 这是 L9 用来把两个机制**分开量**的那条腿。
    """
    grades = course_grade_sequence(rp.n_seg, rp.course_grade_pct)
    a, b = (rp.grade_coef_b, rp.grade_coef_b) if symmetric else (
        rp.grade_coef_a, rp.grade_coef_b)
    mults = grade_cost_factors(grades, a, b)
    p_exp = 1.0 / (rp.cost_gamma + 1.0)
    seg_km = _flat_segments(rp.n_seg)
    tot = 0.0
    for d, m in zip(seg_km, mults):
        tf = m ** p_exp                     # 每公里**时间**因子（V0 = 1 的参照）
        # ⚠ 2026-10-16：这里只是把**指数方向**写明白，行为与初版的
        #   `v_rel = min(m ** (-p_exp), cap); tot += d / v_rel` **逐位等价**（当场实测：
        #   cap=1.05 两式都给出 1.008340；cap>=1.0656 两式都给出 1.001381）。
        #   ⭐ 那两式之所以等价：`min` 作用在**速度**因子上时，`cap` 咬住的是
        #     速度因子 > 1 的那一侧 = **下坡**（与 docstring 逐字声明的"下坡最大提速倍数"
        #     一致）；换成时间因子后，同一件事就写成 1/tf <= cap。
        #   ⛔ 别把这条读成"修了一个 bug" —— 我一度在注释里写成"初版裁的是上坡"，
        #     那句话是**假的**（我没算就写了），复算后当场撤掉。
        if tf < 1.0 and (1.0 / tf) > cap:
            tf = 1.0 / cap
        tot += d * tf
    flat_t = sum(seg_km)
    return tot / flat_t


def fixed_kick_is_dominated(V: Dict[Tuple[int, int], float], n_seg: int, e_bins: int,
                            v0: float, kick_mult: float, gamma: float, c0: float,
                            fixed_at: int, seg_km: float = 1.0) -> int:
    """固定规则「**还剩 `fixed_at` 段时** kick」的用时 vs 状态依赖规则 ⇒ 严格变差的状态数。

    ⚠ 固定规则**没得选**：它到了 `fixed_at` 就 kick，能量不够就退化成"跑不完"（inf）。
      状态依赖规则可以提前 kick（能量少时）或更晚 kick（能量多时）⇒ 若它一个状态都不赢，
      那条规则就是**恒真**的、不可证伪（准则 06）⇒ 本函数让 L16 有可红的输入。
    """
    v_k = v0 * kick_mult
    c_k = cost_per_km(v_k, gamma, c0)
    c_n = cost_per_km(v0, gamma, c0)
    worse = 0
    for m in range(1, n_seg + 1):
        for e in range(e_bins + 1):
            # 固定规则：先按 v0 跑 (m - fixed_at) 段，然后在剩下 fixed_at 段上 kick
            t_fixed = (m - fixed_at) * seg_km / v0 + fixed_at * seg_km / v_k
            e_after = e - (m - fixed_at) * c_n - fixed_at * c_k
            if e_after < -1e-12:
                t_fixed = float("inf")
            if t_fixed > V[(m, e)] + 1e-12:
                worse += 1
    return worse


def vdot_from_half(t_half_min: float, d_half_km: float = 21.0975) -> float:
    """反解：半马跑 `t_half_min` 分钟对应的 Daniels VDOT（对 `daniels_time_for_vdot` 二分）。

    ⚠ 这条存在的理由（准则 32）：要让 Riegel 与 Daniels 在**同一个参照成绩**上比，
      ⛔ 不能各自拍一个参照值（那样比的是两个参照，不是两个模型）。
    """
    if t_half_min <= 0:
        raise ValueError("vdot_from_half: t_half_min must be > 0")
    lo, hi = 20.0, 90.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if M.daniels_time_for_vdot(mid, d_half_km) > t_half_min:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ======================================================================
# 10. 参数
# ======================================================================
@dataclass
class RaceParams:
    """A3 的 `Params` **+** 比赛/战术面自己的可调量。

    ⛔ 设计约束（准则 10）：**每一个"本模型没有文献值"的常数都必须住在这里**，
       否则它既不能被喂靶、也就不能被证伪 —— 一条不可喂靶的常数 = 一条不可证伪的断言。
    `base` 之外的所有字段都必须在 `BAD_INPUTS` 里至少出现一次（run_race_tactics 断言）。
    ⚠ 口径（与 ext/recovery / ext/psychology 的 `P*Params` 逐字同构）：
      **默认值 = 参考场景的剂量**，⛔ 不是"无干预"。凡是要被断言方向的旋钮，
      默认值都必须落在**效应不为零**的那一侧。
    """
    base: M.Params = field(default_factory=M.Params)

    # ---- 分段与预算 ----
    n_seg: int = 8                    # 比赛分段数（⛔ 只管**模型**分段，不是计时点）
    # ⭐ 参考预算 = **参考配速匀速跑完全程**的能量（42.195 km x (c0 + 1)）⇒
    #   参考场景下闭式解恰好给出 v_i == 1.0（逐段）。⛔ 别拍一个"看起来合理"的数：
    #   预算偏了，L2/L3 的"匀速"就变成"某个不是 1 的匀速"，事后再也说不清是哪一层错了。
    race_budget: float = 50.634
    cost_c0: float = 0.20             # 代价里的常数项（AU/km）
    # ⭐ γ 的参考值 = 由**两篇独立 CFD 论文**的经济性/速度对反解出来的那个值（见 L5）。
    #   ⚠ 它**不是**文献直接给的数 —— 它是本模型做的一次**交叉核对**的产物。
    cost_gamma: float = 1.5701
    # ⭐ 段同质性被打破的程度（早段额外贵）。**参考值 = 0** ⇒ 参考场景下匀速最优；
    #   非零 ⇒ 最优剖面移动（见 L4）。⚠ 参考值为 0 时 L4 会**变红** —— 那是**故意的**：
    #   L4 断言的是「`cost_early_penalty` 非零时最优剖面会移动」，故它需要非零的输入。
    cost_early_penalty: float = 0.25

    # ---- 跟跑（两篇 CFD 论文的**发表值作为模型输入**，⛔ 不是期望；期望住 facts 的 PUB_*）----
    draft_gain: float = 0.044         # 单列第 2 位的经济性增益（Sports Biomech 2024 逐字）
    draft_positions: int = 5          # 编队的位次数（= 该文 "a group of 5 runners"）
    # 侧向并排的**加重**量（J Biomech 2021 逐字：'runners on the sides' 会**加重**阻力）。
    # ⚠ 幅度是 PRED（无一手数值）；参考值非零 ⇒ 它是 L13 那条博弈结构的**承重腿**。
    draft_side_penalty: float = 0.05
    econ_gain_a: float = 0.035        # J Biomech 2021 逐字（最好编队）
    vel_gain_a: float = 0.023         # J Biomech 2021 逐字
    drag_red_a: float = 0.756         # J Biomech 2021 逐字（最好编队）
    econ_gain_b: float = 0.044        # Sports Biomech 2024 逐字
    vel_gain_b: float = 0.029         # Sports Biomech 2024 逐字
    drag_red_b: float = 0.633         # Sports Biomech 2024 逐字（单列第 2 位）
    aero_frac_lo: float = 0.026       # J Biomech 2021 逐字（15 km/h 端）
    aero_frac_hi: float = 0.085       # J Biomech 2021 逐字（36 km/h 端）
    gamma_cross_tol: float = 0.02     # 两篇反解 γ 的相对差容差
    time_save_a_s: float = 154.0      # J Biomech 2021 逐字（约 2.6 min）
    time_save_b_s: float = 208.0      # Sports Biomech 2024 逐字（3 min 28 s）

    # ---- 赛道 ----
    # ⭐ 坡度代价 = 二次式 m(s) = 1 + a·s + b·s^2（PRED；按 3% 坡度校准到 1.1737/0.8494）
    grade_coef_a: float = 5.405       # 一次项 ⇒ **上下坡不对称**（升，上坡贵）
    grade_coef_b: float = 12.83       # 二次项 ⇒ **凸性**（±s 都变贵）
    grade_vcap: float = 1.05          # 下坡最大提速倍数（PRED；离心/制动约束）
    course_grade_pct: float = 3.0     # 构造赛道的坡度幅度（%）

    # ---- 补给 ----
    cho_target_g_per_h: float = 25.9  # EJSS 2025 逐字：马拉松跑者的**计划**摄入
    cho_actual_g_per_h: float = 21.7  # EJSS 2025 逐字：马拉松跑者的**实测**摄入
    cho_absorb_cap_g_per_h: float = 90.0   # J Nutr 2026 逐字（ACSM 2016 口径）
    cho_absorb_alt_cap_g_per_h: float = 120.0  # J Nutr 2026 逐字（"could increase ... to 120"）

    # ---- 热身赛 ----
    n_tuneup: int = 1
    tuneup_load: float = 150.0        # 热身赛折算的日负荷增量（AU）
    tuneup_days_before: int = 21      # 热身赛距比赛的**天数**（⭐ 最关键的那一个）

    # ---- 比赛日 ----
    warmup_min: float = 15.0
    raceday_meal_h: float = 3.0

    # ---- 博弈 ----
    # ⭐ `draft_side_penalty` 的**参考值必须非零** —— 它是本博弈不对称结构的**唯一来源**：
    #   它把「两人并排（都领跑 / 都跟跑）」变成一个**更差**的结果。
    #   ⚠ 若默认 0，(F,F) 就变成"两人白拿尾流"的荒谬但良定义的格子 ⇒ 那条博弈事实恒真、不可喂红。
    race_distance_km: float = 42.195

    # ---- 最优停时 ----
    kick_n_seg: int = 10
    kick_e_bins: int = 20
    kick_speed_mult: float = 1.06     # 冲刺时的相对提速（PRED）
    kick_fixed_rule_at: int = 3       # 被对照的**固定**规则（还剩 3 段时 kick）

    # ---- 成绩预测 ----
    ref_half_min: float = 88.0        # 参照半马成绩（PRED 的参照个体）
    riegel_k: float = 1.06             # A3 的 CANON（Riegel 1981）
    riegel_marathon_bias_min: float = 10.0  # BMC 2016 逐字（"at least 10 min too fast"）
    tau2_race: float = 0.0009         # 个体间 log 方差（PRED）
    sig2_race: float = 0.0036         # 个体内 log 方差（PRED）

    # ---- 元（喂靶用）----
    drs_override: Dict[str, Dict] = field(default_factory=dict)

    def drs(self) -> Dict[str, DoseResponse]:
        return dose_responses(**self.drs_override)

    def tuneup_day_index(self, n_days: int) -> int:
        """热身赛在**每日负荷序列**里的下标：比赛日 = 末位，往前 `tuneup_days_before` 天。"""
        idx = n_days - 1 - int(self.tuneup_days_before)
        if idx < 0:
            raise ValueError(
                f"tuneup_day_index: n_days={n_days} 不足以容纳 {self.tuneup_days_before} 天前")
        return idx
