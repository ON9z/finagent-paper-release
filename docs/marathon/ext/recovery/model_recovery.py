"""
model_recovery.py -- 恢复 / 营养 / 保养 类干预 = 作用在 A3 状态向量上的【算子】

归属：docs/marathon/ext/recovery/**（A8）。⛔ 本目录**不写** docs/marathon/sim/**。
依赖：**只 import、只读复用** A3 的 `docs/marathon/sim/model.py`（`import model as M`）。
     本文件里每一个算子最终都落到 M 的某个函数上；**本文件不复制 A3 的方程**。

── 为什么需要算子（而不是形容词）────────────────────────────────────────
用户逐字：「后期…跑前跑后分别热身、缓和、拉伸、按摩、保养、饮食、运动健康等等」。
「睡眠好」「按摩有效」这类话**算不出数**（GOAL §0 判据）⇒ 本文件把每条干预写成
**对 A3 状态量 `ATL`(疲劳) / `D`(累积损伤) / `G`(糖原) 的一个算子**，形如

    x_t = F(x_{t-1}, w_t; θ(d))        θ = 被【剂量 d】改变的那个参数

三种算子族（每一族只改 θ 的一个位置，故三族给出**可区分的预测**）：

  Ω_T  (时间常数) : tau2 -> tau2·phi(d)        症状：改变【响应速度】
  Ω_R  (恢复通量) : x_t -= R(d)                症状：改变【每天的汇】
  Ω_G  (增益)     : w_t  -> kappa(d)·w_t       症状：改变【刺激转成适应的比例】
  Ω_C  (上限)     : cap -> cap·psi(d)          症状：改变【组织耐受的上限】

⚠ 三族的**可区分性**不是修辞，是三条会红的断言（见 `check_operator_laws`）：
   同一个剂量下，Ω_T 与 Ω_R 给出**不同的 ATL 轨迹**；Ω_R 可以把 ATL 压到 0 以下（故必须截断），
   而 Ω_T 不能（它只改衰减率，稳态仍是 w）。⇒ 观测到「干预把疲劳压到负值」即排除 Ω_T。

── 剂量-响应：阈值 + 饱和（本文件的第二个核心）─────────────────────────
每条剂量-响应写成**分段线性**（不是 sigmoid —— sigmoid 没有真正的阈值）：

    e(d) = 0                                       d <= d_min      ← 阈值
         = e_max·(d - d_min)/(d_sat - d_min)       d_min < d < d_sat
         = e_max                                   d >= d_sat      ← 饱和

`d_min` / `d_sat` 的**出处**逐条记在 `DOSE_RESPONSES` 里，且**必须**区分两类：
    ("LIT", 一手文献值)  vs  ("PRED", 本模型作出的**可测预测**，⛔ 不许伪装成文献值)

── 三条硬规矩（写在代码里，不是写在文档里）──────────────────────────
1. `e(d)` 必须**单调不减**、`0 <= e <= e_max`、`e(d<=d_min)==0`、`e(d>=d_sat)==e_max`。
2. **阈值恒等**：`d <= d_min` 时算子输出的轨迹必须与**基线逐元素相等**（不是"差不多"）。
3. **饱和恒等**：`d >= d_sat` 时轨迹必须与 `d == d_sat` **逐元素相等**。

⇒ 规矩 2/3 就是「最小有效剂量」这个说法的**可执行版本**：删掉阈值，规矩 2 立刻红。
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


RECOVERY_VOCAB: Tuple[V, ...] = (
    # ---------------- 睡眠 ----------------
    V("t_sleep", "睡眠时长(处方)", "h/night", "CTRL", "睡眠",
      "教练/运动员设定的就寝-起床窗口 → 折算可得睡眠机会时长"),
    V("S_req", "睡眠需要量(参考)", "h/night", "DERIV", "睡眠",
      "取 8 h 为参考零线（Milewski 2014 的切点）—— ⚠ 它是**口径**不是测量"),
    V("d_slp", "睡眠亏欠", "h/night", "DERIV", "睡眠",
      "d_slp = max(0, S_req - t_sleep)；由处方与实测之差定义"),
    V("Sleep_h", "睡眠时长(实测)", "h", "OBS", "睡眠",
      "可穿戴体动/心率 或 自报 睡眠总时长", proxy_of="t_sleep",
      err_mode="自报系统性偏离（受情绪/前夜影响）；可穿戴分期准确度有争议 ⇒ **双向**"),
    V("SE_sleep", "睡眠效率", "1", "OBS", "睡眠",
      "可穿戴 卧床时长 vs 实际睡眠时长之比", proxy_of="RECOVERY",
      err_mode="卧床≠睡眠；对失眠者系统性低估效率"),
    V("Sleep_q", "睡眠质量(主观)", "1", "OBS", "睡眠",
      "1-5 / 1-10 自评量表", proxy_of="RECOVERY",
      err_mode="与客观睡眠参数相关弱；人群间标定不同"),
    V("t_nap", "午睡时长", "min", "CTRL", "睡眠",
      "饭后小睡计时（起点=躺下，终点=起床）"),
    V("t_nap_gap", "午睡距主睡眠间隔", "h", "CTRL", "睡眠",
      "午睡结束到主睡眠开始的时间"),
    V("n_rest", "完全休息日", "day/week", "CTRL", "睡眠",
      "周内 0 训练日计数"),
    # ---------------- 按摩 ----------------
    V("t_massage", "按摩时长", "min", "CTRL", "按摩", "单次手法按摩的净时长（不含准备）"),
    V("MAS_type", "按摩种类", "1", "CTRL", "按摩",
      "类别：瑞典式/深层组织/筋膜枪(percussive)/泡沫轴(自我筋膜放松)/淋巴引流/运动按摩"),
    V("p_massage", "按摩压强", "N·cm^-2|1-10", "CTRL", "按摩",
      "测力计 或 治疗师自评力度（⛔ 两口径不可混）"),
    V("t_massage_delay", "按摩距训练结束", "h", "CTRL", "按摩", "课结束到按摩开始的时间"),
    V("DOMS", "延迟性肌肉酸痛(主观)", "1-10", "OBS", "按摩",
      "触诊/自评酸痛量表（0-10）", proxy_of="D_mus",
      err_mode="**主观**：与 CK 等客观标记相关弱 ⇒ 把「感觉好了」读成「损伤修好了」"),
    # ---------------- 拉伸 ----------------
    V("t_stretch", "单次拉伸时长", "s/muscle", "CTRL", "拉伸", "每肌群单次保持秒数×组数"),
    V("STR_mode", "拉伸模式", "1", "CTRL", "拉伸", "类别：静态/动态/PNF/弹震/本体感觉神经肌肉促进"),
    V("T_str_time", "拉伸时机", "1", "CTRL", "拉伸", "类别：跑前/跑后/独立时段"),
    V("ROM", "关节活动度", "deg", "OBS", "拉伸", "量角器/惯性传感器 关节最大角",
      proxy_of="DAM_tendon", err_mode="ROM 变大≠损伤变小（可能只是耐受提高）⇒ **单向骗你**"),
    V("Stiff_passive", "被动刚度(实测)", "N·m^-1", "OBS", "拉伸",
      "超声剪切波弹性成像 / Myoton", proxy_of="DAM_tendon",
      err_mode="测量完整率崩塌（训练后仅 66%）⇒ **缺失不产生任何告警**"),
    # ---------------- 热身 ----------------
    V("t_warmup", "热身时长", "min", "CTRL", "热身", "低强度准备段的净时长"),
    V("I_warmup", "热身强度", "%HRmax|1-10", "CTRL", "热身", "热身段峰值强度（心率储备比 或 RPE）"),
    V("t_gap_wu", "热身到主课的间隔", "min", "CTRL", "热身", "热身结束到主课开始的空闲时间"),
    V("T_body", "体核温度", "degC", "OBS", "热身", "直肠/食道/胃胶囊温",
      proxy_of="WARM", err_mode="体核温度**滞后**于肌肉温度；胶囊胃排空使其与真实位点错配"),
    V("T_muscle", "肌温", "degC", "OBS", "热身", "磁共振波谱/针式热电偶（有创，极少测）",
      proxy_of="WARM", err_mode="有创 ⇒ 实际几乎不测；用体核温度代替是**未经标定的代理**"),
    # ---------------- 缓和 ----------------
    V("t_cooldown", "缓和时长", "min", "CTRL", "缓和", "主课结束后低强度段的净时长"),
    V("I_cooldown", "缓和强度", "%HRmax", "CTRL", "缓和", "缓和段心率区间（通常 < 70% HRmax）"),
    V("La_clear", "血乳酸清除速率", "mmol·L^-1·min^-1", "OBS", "缓和",
      "课后系列指尖采血拟合衰减曲线", proxy_of="ATL",
      err_mode="血乳酸=**糖酵解通量**的代理，⛔ 不是疲劳的代理 ⇒ 清得快≠恢复好（前作 §6.3）"),
    # ---------------- 冷疗 ----------------
    V("T_water", "浸泡水温", "degC", "CTRL", "冷疗", "水浴温度计（实时）"),
    V("t_immerse", "浸泡时长", "min", "CTRL", "冷疗", "入水到出水计时"),
    V("d_immerse", "浸没深度", "1", "CTRL", "冷疗", "类别：至膝/至髋/至胸/至颈"),
    V("t_cold_delay", "冷疗距训练结束", "min", "CTRL", "冷疗", "课结束到入水的时间"),
    V("T_cryo", "冷舱温度", "degC", "CTRL", "冷疗", "全身冷疗舱温度（-110 ~ -160）"),
    V("T_skin", "皮肤温", "degC", "OBS", "冷疗", "红外热像/皮肤热电偶",
      proxy_of="COLD", err_mode="皮肤温**不反映**肌温（0.5 cm 深处差数度）⇒ 把降温读成深层恢复"),
    # ---------------- 加压 ----------------
    V("p_comp", "加压压力", "mmHg", "CTRL", "加压", "梯度压缩服标称压力 / 气囊压力表"),
    V("t_comp", "加压时长", "h", "CTRL", "加压", "穿着压缩装备的总时长"),
    V("COMP_site", "加压部位", "1", "CTRL", "加压", "类别：小腿/大腿/全身/下肢外套"),
    V("IPC_cycle", "间歇气压参数", "1", "CTRL", "加压", "(充气压力, 充气/保压/放气时长) 三元组"),
    # ---------------- 营养 ----------------
    V("CHO_day", "日碳水摄入", "g·kg^-1·d^-1", "CTRL", "营养", "称重饮食记录 24h 回顾"),
    V("CHO_race", "赛中碳水速率", "g·h^-1", "CTRL", "营养", "能量胶+饮料实测摄入 g/h"),
    V("CHO_mix", "碳水类型", "1", "CTRL", "营养",
      "类别：单葡萄糖/麦芽糊精/葡萄糖+果糖(多可运输)/果胶-海藻酸钠"),
    V("CHO_timing", "碳水摄入时机", "h", "CTRL", "营养", "首次摄入距发枪时间 / 摄入间隔"),
    V("PRO_day", "日蛋白摄入", "g·kg^-1·d^-1", "CTRL", "营养", "称重饮食记录"),
    V("PRO_timing", "蛋白摄入窗口", "h", "CTRL", "营养", "课结束到首次蛋白摄入的时间"),
    V("LEU", "亮氨酸剂量", "g/meal", "CTRL", "营养", "单餐亮氨酸量（由食物成分表折算）"),
    V("CAF", "咖啡因剂量", "mg·kg^-1", "CTRL", "营养", "赛前/赛中摄入量（⚠ 它是 HR 观测量的混杂源）"),
    V("G_refill", "糖原再合成速率", "mmol·kg^-1·h^-1", "OBS", "营养",
      "肌肉活检（金标准，有创）+ 磁共振 ^13C", proxy_of="G_mus",
      err_mode="活检位置/时点改变值；**单次**活检无法给速率 ⇒ 需多时点序列"),
    V("Gly_mus", "肌糖原", "g  (或 mmol·kg^-1 dw)", "STATE", "营养", "活检/^13C-MRS"),
    # ---------------- 水合 ----------------
    V("FLUID_rate", "补液速率", "mL·h^-1", "CTRL", "水合", "赛中计划/实测液体摄入（⚠ 受胃排空上限约束）"),
    V("Sweat_rate", "出汗率", "L·h^-1", "OBS", "水合", "训练前后称重法（校正摄入/排尿）",
      proxy_of="TBW", err_mode="个体内变异可达 2 倍 ⇒ 单次测量不足以定处方"),
    V("BM_loss_pct", "体重丢失百分比", "%", "OBS", "水合", "训练前后裸重差 / 赛前体重",
      proxy_of="TBW", err_mode="把**总质量**变化当**水**变化：糖原/脂肪/食物也变质量 ⇒ 双向"),
    V("Na_rate", "补钠速率", "mg·h^-1", "CTRL", "水合", "电解质片/饮料钠摄入"),
    V("USG", "尿比重", "1", "OBS", "水合", "折射计（晨尿首段）",
      proxy_of="TBW", err_mode="单次尿比重对**脱水**敏感度低（饮水后即回假正常）⇒ 见 [[work-style-lookup-miss-masquerades-as-false]] 的同族"),
    V("TBW", "总体水", "L", "STATE", "水合", "稀释法（重水/氚水）—— 研究用，非日常"),
    # ---------------- 减量 / 减量周 ----------------
    V("T_taper", "减量时长", "day", "CTRL", "减量", "减量期第一天到比赛日"),
    V("f_taper_vol", "减量期量削减比例", "1", "CTRL", "减量", "1 - 减量期量/基线量"),
    V("f_taper_int", "减量期强度保留比例", "1", "CTRL", "减量", "减量期强度/基线强度（应 ≈ 1）"),
    V("f_taper_freq", "减量期频率保留比例", "1", "CTRL", "减量", "减量期课次/基线课次"),
    V("taper_mode", "减量模式", "1", "CTRL", "减量", "类别：线性/指数(快衰减)/阶梯/逐步"),
    V("T_actrec", "主动恢复时长", "min", "CTRL", "减量", "Z1 恢复跑/交叉训练时长"),
    # ---------------- 其他保养 ----------------
    V("t_sauna", "桑拿时长", "min", "CTRL", "保养", "干热/湿热舱时长（配 T_sauna degC）"),
    V("T_sauna", "桑拿温度", "degC", "CTRL", "保养", "舱内温度"),
    V("t_contrast", "冷热交替时长", "min", "CTRL", "保养", "冷-热循环的每段时长与循环数"),
    V("sleep_hygiene", "睡眠卫生得分", "1", "CTRL", "保养", "标准化问卷（卧室光/屏/咖啡因/就寝规律）"),
)

VOCAB_REQUIRED_GROUPS = ("睡眠", "按摩", "拉伸", "热身", "缓和", "冷疗", "加压",
                         "营养", "水合", "减量", "保养")


# ======================================================================
# 1. 剂量-响应：阈值 + 饱和
# ======================================================================
@dataclass(frozen=True)
class DoseResponse:
    """分段线性剂量-响应。⛔ 不用 sigmoid —— sigmoid 没有真正的阈值，故无法回答
    「低于它无效应」这个问题（准则 06：判据必须有能为假的输入）。"""
    key: str
    channel: str          # ATL | D | CTL_gain | G | PERF  —— 它作用在哪个量上
    dose_unit: str
    d_min: float          # 阈值：d <= d_min ⇒ 效应**恰好**为 0
    d_sat: float          # 饱和：d >= d_sat ⇒ 效应**恰好**为 e_max
    e_max: float
    thr_prov: str         # LIT | PRED
    thr_src: str
    sat_prov: str
    sat_src: str
    polarity: int = +1    # +1: 剂量越大越"恢复"  -1: 剂量越大越"有害"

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
    # ---- 睡眠：两个**通道**、两个**不同阈值**（本文件最要紧的一条）----
    # 表现通道阈值 = 6 h：Craven 2022 把 control 定义为 "> 6 h in any 24 h period"，
    #   intervention 定义为 "<= 6 h sleep in any 24 h period" ⇒ 文献的切点在 6 h。
    "sleep_perf": DoseResponse(
        key="sleep_perf", channel="ATL", dose_unit="h/night (亏欠)",
        d_min=2.0, d_sat=4.0, e_max=0.45,
        thr_prov="LIT",
        thr_src="Craven 2022 Sports Med doi:10.1007/s40279-022-01706-y —— "
                "control = '> 6 h in any 24 h'，intervention = '<= 6 h' ⇒ 切点 6 h "
                "(= 8 - 2 h 亏欠)",
        sat_prov="LIT",
        sat_src="Van Dongen 2003 SLEEP 26(2):117-126 —— 剂量臂为 4/6/8 h TIB；"
                "4 h 臂是文献里最大的慢性限制臂 ⇒ 取 4 h 亏欠作饱和",
        polarity=-1),
    # 损伤通道阈值 = 8 h：Milewski 2014 的**切点**就是 8 h，不是 6 h。
    "sleep_inj": DoseResponse(
        key="sleep_inj", channel="D", dose_unit="h/night (亏欠)",
        d_min=0.0, d_sat=3.0, e_max=0.70,
        thr_prov="LIT",
        thr_src="Milewski 2014 J Pediatr Orthop doi:10.1097/bpo.0000000000000151 —— "
                "'slept on average < 8 hours per night' 为切点（⛔ 不是 6 h）",
        sat_prov="PRED",
        sat_src="模型预测：亏欠 3 h/night 时损伤通道饱和（⛔ 无文献值，待检验）",
        polarity=-1),
    # ---- 冷水浸泡 ----
    "cwi_atl": DoseResponse(
        key="cwi_atl", channel="ATL", dose_unit="min (10-15 degC)",
        d_min=5.0, d_sat=15.0, e_max=0.35,
        thr_prov="PRED",
        thr_src="模型预测：< 5 min 浸泡对疲劳通量**无效应**（⛔ 未找到阈值的文献值）",
        sat_prov="LIT",
        sat_src="Roberts 2015 J Physiol doi:10.1113/JP270570 用的是 **10 min**；"
                "恢复类指南常给 10-15 min ⇒ 取 15 min 作饱和（⚠ 区间来自综述口径，非单一 RCT）",
        polarity=+1),
    "cwi_gain": DoseResponse(
        key="cwi_gain", channel="CTL_gain", dose_unit="min (10-15 degC)",
        d_min=5.0, d_sat=15.0, e_max=0.25,
        thr_prov="PRED", thr_src="模型预测：同 cwi_atl（同一个浸泡剂量，两条相反的通道）",
        sat_prov="PRED", sat_src="模型预测：饱和比例 25%（⛔ 无文献值，待检验）",
        polarity=-1),
    # ---- 水合 ----
    "hyd_perf": DoseResponse(
        key="hyd_perf", channel="PERF", dose_unit="% 体重丢失",
        d_min=2.0, d_sat=5.0, e_max=0.10,
        thr_prov="LIT",
        thr_src="ACSM Position Stand 2007 MSSE doi:10.1249/mss.0b013e31802ca597 —— "
                "'prevent excessive (>2% body weight loss from water deficit) dehydration "
                "... to avert compromised performance' ⇒ 阈值 2%",
        sat_prov="PRED",
        sat_src="模型预测：5% 体重丢失处饱和（⛔ 无文献值，待检验）",
        polarity=-1),
    # ---- 赛中碳水 ----
    "cho_exo": DoseResponse(
        key="cho_exo", channel="G", dose_unit="g·h^-1",
        d_min=0.0, d_sat=90.0, e_max=1.0,
        thr_prov="LIT",
        thr_src="J Appl Physiol 2024 doi:10.1152/japplphysiol.00521.2023 —— "
                "现行推荐 band 逐字为 '30-90 g·hr-1 dependent on CHO mixture and tolerability'；"
                "该文结论 '< 90 g·h-1 are insufficient for 65% of modeled runners' "
                "⇒ 把 90 g·h^-1 取作**推荐上界**（⚠ 见 README：这是推荐上界，"
                "⛔ 不是生理饱和点）",
        sat_prov="LIT",
        sat_src="同上（90 g·h^-1 = 推荐上界）；⚠ 生理饱和点（外源氧化上限）"
                "本轮**未取得**一手续值 ⇒ 标未核，⛔ 不写成'饱和'",
        polarity=+1),
    # ---- 减量时长（它的剂量-响应对 A3 的 tau1/tau2 是**涌现**的，见 taper_optimal_duration）----
    "taper_len": DoseResponse(
        key="taper_len", channel="PERF", dose_unit="day",
        d_min=0.0, d_sat=1.0, e_max=1.0,
        thr_prov="PRED",
        thr_src="⚠ 该条不用分段线性：更优的**参数自由**函数形见 taper_optimal_duration()",
        sat_prov="PRED", sat_src="同上",
        polarity=+1),
}


def dose_response(key: str) -> DoseResponse:
    return DOSE_RESPONSES[key]


@dataclass
class RecParams:
    """A3 的 `Params` **+** 恢复面自己的可调量。

    ⛔ 设计约束（准则 10）：**每一个"本模型没有文献值"的常数都必须住在这里**，
       否则它既不能被喂靶、也就不能被证伪 —— 一条不可喂靶的常数 = 一条不可证伪的断言。
    `base` 之外的所有字段都必须在 `FACT_BAD_INPUTS` 里至少出现一次（run_recovery 断言）。
    """
    base: M.Params = field(default_factory=M.Params)
    # ---- 睡眠 ----
    sleep_ref_h: float = 8.0        # 参考零线（Milewski 2014 的切点口径）
    sleep_ext_gain: float = 0.0     # ⭐ 0.0 = 单侧核（延伸无效应）；被 Mah 2011 证伪 ⇒ R8
    sleep_ext_tau: float = 2.0      # 延伸臂的饱和尺度（h）—— PRED，无文献值
    # ---- 冷疗 ----
    cwi_R_max_au: float = 4.0       # Ω_R 在饱和剂量下的恢复通量（AU/day）—— PRED
    # ---- 减量 ----
    taper_block_weeks: int = 18
    taper_f_vol: float = 0.45
    tau2_coggan: float = 7.0     # ⭐ 对照分支的 tau2（Coggan PMC 的 TSB 约定）—— R4 要**读**它，
                                 #   ⛔ 不许在 R4 里把它写死（写死 ⇒ 喂靶打不中 ⇒ 假绿）
    # ---- 碳水 ----
    cho_dur_min: float = 120.0      # 目标赛时（sub-2h 马拉松 ≈ 120 min）
    ox_male_g_per_min: float = 5.1    # 喂进模型的**男**外源氧化率（J Appl Physiol 2024 逐字）
    ox_female_g_per_min: float = 4.4  # 同上，女
    # ---- 元（喂靶用）----
    drs_override: Dict[str, Dict] = field(default_factory=dict)  # 逐条覆盖 DOSE_RESPONSES
    volume_curvature: float = 0.0   # ⭐ 0.0 = 纯线性 ⇒ 量的最优落在**角点**（见 R14）
    label_read_as_per_min: bool = False  # ⭐ 单位审计的入口条件探针（见 R9）

    def drs(self) -> Dict[str, DoseResponse]:
        return dose_responses(**self.drs_override)


def dose_responses(**over: Dict) -> Dict[str, DoseResponse]:
    """注册表的一份副本，可**逐条**覆盖字段（⛔ 只给喂靶用，⛔ 不改生产默认）。

    例：`dose_responses(hyd_perf={"d_min": 0.0})` ⇒ 抹掉水合阈值 ⇒ R12 应变红。
    """
    out: Dict[str, DoseResponse] = {}
    for k, dr in DOSE_RESPONSES.items():
        o = over.get(k)
        out[k] = dataclasses.replace(dr, **o) if o else dr
    return out


# ======================================================================
# 2. 算子族  Ω_T · Ω_R · Ω_G · Ω_C
# ======================================================================
@dataclass
class OpTrace:
    """算子作用后的轨迹 + 诊断。"""
    label: str
    days: List[int] = field(default_factory=list)
    load: List[float] = field(default_factory=list)
    ctl: List[float] = field(default_factory=list)
    atl: List[float] = field(default_factory=list)
    tsb: List[float] = field(default_factory=list)
    damage: List[float] = field(default_factory=list)
    dose: float = 0.0
    effect: float = 0.0
    theta: Dict[str, float] = field(default_factory=dict)


def _trl_from_states(label: str, states: Sequence[M.DayState], dose: float,
                     effect: float, theta: Dict[str, float]) -> OpTrace:
    return OpTrace(label=label,
                   days=[s.day for s in states],
                   load=[s.load for s in states],
                   ctl=[s.ctl for s in states],
                   atl=[s.atl for s in states],
                   tsb=[s.tsb for s in states],
                   dose=dose, effect=effect, theta=theta)


# ---- Ω_T : 时间常数算子（改 tau2；落到 M.impulse_response 上）------------
def op_tau_atl(loads: Sequence[float], dose: float, dr: DoseResponse = None,
               params: Optional[M.Params] = None,
               tau2_key: str = "tau2") -> OpTrace:
    """Ω_T: ATL_t = ATL_{t-1} + (w_t - ATL_{t-1})/tau2_eff,  tau2_eff = tau2·(1 - e(d)).

    e(d) = dr.e(dose) ∈ [0, e_max)；要求 e_max < 1 保证 tau2_eff > 0。
    ⛔ 恒等断言：dose <= d_min ⇒ tau2_eff == tau2 **逐位**（见 check_operator_laws）。
    """
    dr = dr or DOSE_RESPONSES["sleep_perf"]
    p = params or M.Params()
    tau2 = getattr(p, tau2_key)
    e = dr.e(dose)
    if not 0.0 <= e < 1.0:
        raise ValueError(f"op_tau_atl: e={e} out of [0,1)")
    tau2_eff = tau2 * (1.0 - e)
    states = M.impulse_response(loads, tau1=p.tau1, tau2=tau2_eff)   # ← A3, read-only
    return _trl_from_states(f"Ω_T({dr.key}={dose}{dr.dose_unit})", states, dose, e,
                            {"tau2": tau2, "tau2_eff": tau2_eff})


# ---- Ω_R : 恢复通量算子（加一个非负的汇；需自建积分器）-------------------
def _impulse_response_R(loads: Sequence[float], tau1: float, tau2: float,
                        R: float, atl_floor: float = 0.0) -> List[M.DayState]:
    """Ω_R 的积分器。R = 每天恒定加入的恢复通量（AU/day）。

    ⛔ 恒等：R == 0 时**逐位**等于 M.impulse_response(loads, tau1, tau2)
            （由 check_operator_laws 的 L4b 断言，⛔ 不靠本注释）。
    """
    out: List[M.DayState] = []
    ctl = atl = 0.0
    for i, w in enumerate(loads, start=1):
        prev_ctl, prev_atl = ctl, atl
        ctl = prev_ctl + (w - prev_ctl) / tau1
        atl = prev_atl + (w - prev_atl) / tau2 - R
        atl = max(atl, atl_floor)                 # ← Ω_R 独有的截断（Ω_T 不需要）
        out.append(M.DayState(day=i, load=float(w), ctl=ctl, atl=atl,
                              tsb=prev_ctl - prev_atl))
    return out


def op_R_atl(loads: Sequence[float], dose: float, dr: DoseResponse = None,
             params: Optional[M.Params] = None, R_max: float = 4.0,
             atl_floor: float = 0.0) -> OpTrace:
    dr = dr or DOSE_RESPONSES["cwi_atl"]
    p = params or M.Params()
    e = dr.e(dose)
    R = e * R_max
    states = _impulse_response_R(loads, p.tau1, p.tau2, R, atl_floor)
    return _trl_from_states(f"Ω_R({dr.key}={dose}{dr.dose_unit})", states, dose, e,
                            {"R_au_per_day": R, "R_max": R_max})


# ---- Ω_G : 增益算子（改刺激→适应的比例 kappa；落到 M.impulse_response）----
def op_gain_ctl(loads: Sequence[float], dose: float, dr: DoseResponse = None,
                params: Optional[M.Params] = None) -> OpTrace:
    """Ω_G: CTL_t = CTL_{t-1} + (kappa(d)·w_t - CTL_{t-1})/tau1.

    kappa ∈ (0,1] —— 冷疗/抗炎类干预会**钝化**适应信号（Roberts 2015）。
    ⛔ 恒等：dose <= d_min ⇒ kappa == 1 ⇒ 逐位等于基线。
    """
    dr = dr or DOSE_RESPONSES["cwi_gain"]
    p = params or M.Params()
    e = dr.e(dose)
    kappa = 1.0 - e
    if not 0.0 < kappa <= 1.0:
        raise ValueError(f"op_gain_ctl: kappa={kappa} out of (0,1]")
    states = M.impulse_response([kappa * w for w in loads],
                                tau1=p.tau1, tau2=p.tau2)            # ← A3, read-only
    return _trl_from_states(f"Ω_G({dr.key}={dose}{dr.dose_unit})", states, dose, e,
                            {"kappa": kappa})


# ---- Ω_C : 上限算子（改损伤的耐受上限 cap / 修复率 r）---------------------
def op_ceiling_damage(loads: Sequence[float], dose: float, dr: DoseResponse = None,
                      params: Optional[M.Params] = None,
                      kind: str = "repair") -> List[M.DamageState]:
    """Ω_C: D_t = D_{t-1} + k·max(0, w - cap·psi)^p - (r + Δr(d))·D_{t-1}.

    kind="repair"   : r_eff = r·(1 + e)      —— 睡眠/按摩提高每日修复率
    kind="tolerance": cap_eff = cap·(1 + e)  —— 力量训练抬高耐受上限
    ⛔ 落到 M.damage_series 上（A3, read-only）。
    """
    dr = dr or DOSE_RESPONSES["sleep_inj"]
    p = params or M.Params()
    e = dr.e(dose)
    if kind == "repair":
        return M.damage_series(loads, k=p.dmg_k, cap=p.dmg_capacity,
                               p=p.dmg_exponent, recovery=p.dmg_recovery * (1.0 + e))
    if kind == "tolerance":
        return M.damage_series(loads, k=p.dmg_k, cap=p.dmg_capacity * (1.0 + e),
                               p=p.dmg_exponent, recovery=p.dmg_recovery)
    raise ValueError(f"op_ceiling_damage: unknown kind={kind!r}")


# ---- Ω_Gly : 糖原上限 / 回补（落到 M 的糖原函数上）------------------------
def op_glycogen_ceiling(dose: float, dr: DoseResponse = None,
                        params: Optional[M.Params] = None) -> float:
    """Ω_Gly(上限): G_max = G_base · factor(d)。dose 以 **倍数** 给（1.0 = 不超补）。"""
    p = params or M.Params()
    return M.supercompensated_store(p.glycogen_store_g, dose)     # ← A3, read-only


def op_glycogen_refill(g0: float, cho_g_per_h: float, t_h: float,
                       g_max: float, absorb_frac: float = 1.0) -> float:
    """Ω_Gly(回补): 赛事中可用糖原 = max(0, G0 - (ox - intake)·t)（落到 A3 的 glucose_available_g）。

    ⚠ absorb_frac 是**披露的假设**（肠道吸收/外源氧化上限），默认 1.0 = 摄入 1:1 顶替内源。
    """
    p = M.Params()
    ox = p.cho_ox_rate_g_per_min * 60.0                      # g/h
    avail = M.glucose_available_g(g0, t_h * 60.0, ox, cho_g_per_h * absorb_frac)
    return min(g_max, max(0.0, avail))


# ======================================================================
# 3. 涌现量（**没有把这些数写进任何参数**）
# ======================================================================
def taper_optimal_duration_continuous(tau1: float, tau2: float,
                                      ctl_frac: float = 1.0,
                                      f_vol: float = 0.0) -> float:
    """⭐ 减量**最优时长**的**连续时间**解析解（教科书形，⛔ 不是拟合出来的）。

    设：大负荷块之后以 w_t = f·w_b 减量 T 天，比赛在减量**末**。记 w_b = 块负荷：
        CTL_start = c·w_b   （c=1 ⇔ 块跑到 CTL 稳态；c<1 ⇔ 块太短，CTL 未建满）
        ATL_start = a·w_b   （实数上 a→1）
        CTL(T) = f·w_b + (c-f)·w_b·e^{-T/tau1}       [连续化 A3 的冲量-响应]
        ATL(T) = f·w_b + (a-f)·w_b·e^{-T/tau2}
        perf(T) = CTL(T) - ATL(T)
    令 d/dT = 0 ⇒  (c-f)/tau1·e^{-T/tau1} = (a-f)/tau2·e^{-T/tau2}

        T* = ln[ (c-f)·tau2 / ((a-f)·tau1) ] / (1/tau1 - 1/tau2)

    ⚠⚠ **本式不是 A3 的精确解** —— A3 的递推是**离散**的
        x_n = x_{n-1}(1 - 1/tau) + w/tau ⇒ 衰减因子 (1-1/tau)^n ≠ e^{-n/tau}。
    ⇒ 本式与 A3 的数值最优**系统性地差 ~0.6 d**（见 L8b 实测）。要精确必须用
      `taper_optimal_duration_exact`。⛔ 不许拿本式冒充"A3 的解析解"。
    """
    if not (0 < tau2 < tau1):
        raise ValueError("need 0 < tau2 < tau1")
    return math.log(((ctl_frac - f_vol) * tau2) / ((1.0 - f_vol) * tau1)) \
        / (1.0 / tau1 - 1.0 / tau2)


def taper_optimal_duration_exact(tau1: float, tau2: float,
                                 block_days: Optional[int] = None,
                                 f_vol: float = 0.0,
                                 ctl_frac: float = 1.0,
                                 atl_frac: float = 1.0) -> float:
    """⭐ **对 A3 的离散递推精确成立**的减量最优时长。

    离散解：令 alpha_i = 1 - 1/tau_i（A3 每日几何衰减因子）。
        CTL_T = f·w + (c·w - f·w)·alpha1^T ,  ATL_T = f·w + (a·w - f·w)·alpha2^T
        ⇒ T* = ln[ (a-f)·ln(alpha2) / ((c-f)·ln(alpha1)) ] / ln(alpha1/alpha2)

    其中 c=1-alpha1^N, a=1-alpha2^N（N = block_days；不传则取 1，即理想化稳态）。
    ⚠ 注意 ln(alpha1), ln(alpha2) 都 < 0 ⇒ 分子分母同号 ⇒ T* > 0。
    ⭐ **可证伪性质**：c=a=1 时 (1-f) 被**完全约掉** ⇒ T* 与削减比例 f **无关**；
       c<1 时 f 不被约掉 ⇒ T* 随 f **移动**（18 周块实测 21.39→22.44 d，f 0.2→0.6）。
    """
    if not (0 < tau2 < tau1):
        raise ValueError("need 0 < tau2 < tau1")
    a1, a2 = 1.0 - 1.0 / tau1, 1.0 - 1.0 / tau2
    if block_days is not None:
        ctl_frac = 1.0 - a1 ** block_days
        atl_frac = 1.0 - a2 ** block_days
    if not (f_vol < ctl_frac and f_vol < atl_frac):
        raise ValueError(f"f_vol={f_vol} must be < ctl_frac={ctl_frac}, atl_frac={atl_frac}")
    return math.log(((atl_frac - f_vol) * math.log(a2))
                    / ((ctl_frac - f_vol) * math.log(a1))) / math.log(a1 / a2)


def taper_optimal_duration(tau1: float, tau2: float) -> float:
    """理想化（块跑满 CTL 稳态、不做量削减）的离散精确特例。

    ⚠ 与教科书的连续形 `ln(tau1/tau2)/(1/tau2-1/tau1)` **不同** —— 后者是连续化近似。
    """
    return taper_optimal_duration_exact(tau1, tau2, block_days=None, f_vol=0.0)


def ctl_buildup_frac(block_weeks: int, tau1: float) -> float:
    """块跑完时 CTL 相对块负荷的**实际**比例 c = 1 - (1 - 1/tau1)^(7·weeks)。

    ⚠ **离散**形（不是 1 - exp(...)）—— 它必须与 A3 的递推同形，否则就是上面那个 0.6 d 偏差。
    """
    return 1.0 - (1.0 - 1.0 / tau1) ** (block_weeks * 7.0)


def taper_race_day_state(block_load: float, block_weeks: int, f_vol: float,
                         T_days: int, params: Optional[M.Params] = None) -> M.DayState:
    """比赛日（减量末）的状态 —— 用 A3 的 block_then_taper **前向积分**，⛔ 不解析求值。"""
    p = params or M.Params()
    taper = [block_load * f_vol] * T_days
    return M.block_then_taper(block_weeks, block_load, taper,
                              tau1=p.tau1, tau2=p.tau2)[-1]      # ← A3, read-only


def taper_race_day_tsb(block_load: float, block_weeks: int, f_vol: float,
                       T_days: int, params: Optional[M.Params] = None) -> float:
    return taper_race_day_state(block_load, block_weeks, f_vol, T_days, params).tsb


def taper_volume_optimum(block_load: float, block_weeks: int, T_days: int,
                         params: Optional[M.Params] = None,
                         fs: Optional[Sequence[float]] = None,
                         k_fit: float = 1.0, k_fat: float = 1.0,
                         curvature: float = 0.0
                         ) -> Tuple[float, bool, Dict[float, float]]:
    """在**量削减比例** f 上求最优，返回 (f*, is_interior, 曲线)。

    perf(T) = k_fit·CTL(T) - k_fat·ATL(T)      （k_fit=k_fat=1 ⇒ perf = TSB，经典口径）
    ⭐ 结论（本函数的**主要产出**，⛔ 不是副产品）：
    代入 CTL = w_b[f+(c-f)A]、ATL = w_b[f+(1-f)B]（A=e^{-T/tau1}, B=e^{-T/tau2}）：
        perf/w_b = (k_fit-k_fat)·f + k_fit(c-f)A - k_fat(1-f)B
    ⇒ 对 f **线性**⇒ ∂perf/∂f 与 f 无关 ⇒ 最优必在**边界**，**不可能**内生于区间。
      k_fit=k_fat=1 时 ∂perf/∂f = w_b(B-A) < 0（因 tau2<tau1 ⇒ B<A）
      ⇒ 最优在 **f=0**（把量砍到底）。
    ⇒ 本模型**结构上给不出**文献里的内点最优（41-60%）—— 这是模型的**限制**，
      ⛔ 不是"发现了最优减量"（准则 08）。删掉这条限制需要给模型加**非线性**
      （如 §L 里 A4 的 L1 已证的：线性动力学 + 凸代价 ⇒ 只能 bang-bang）。
    """
    p = params or M.Params()
    fs = list(fs) if fs is not None else [i / 100.0 for i in range(0, 101, 1)]
    curve: Dict[float, float] = {}
    for f in fs:
        st = taper_race_day_state(block_load, block_weeks, f, T_days, p)
        # curvature > 0 加入一个 f 上的**凹**项（两端为 0、中间最大）——
        # ⛔ 它**不是**模型的一部分，只是用来回答"这条断言在什么输入下会为假？"（准则 06）。
        curve[f] = k_fit * st.ctl - k_fat * st.atl \
            + curvature * block_load * f * (1.0 - f)
    f_star = max(curve, key=lambda k: curve[k])
    is_interior = not any(abs(f_star - x) < 1e-9 for x in (0.0, 1.0))
    return f_star, is_interior, curve


def sleep_channel_effects(t_sleep: float, rp: Optional["RecParams"] = None,
                          drs: Optional[Dict[str, DoseResponse]] = None) -> Dict[str, float]:
    """⭐ 同一个控制量 `t_sleep` 在**两个通道**上的效应 —— 阈值**不同**（6 h vs 8 h）。

    ⇒ 可测预测：把 t_sleep 从 6.0 h 提到 8.0 h，
        · 表现通道效应 = **0**（6 h 已达表现通道的阈值）
        · 损伤通道效应 > 0（8 h 才是它的阈值）
      ⛔ 两个阈值**各自**有一手出处，但"两通道阈值不同"这一**组合**结论
      ⛔ 没有任何一篇文献直接给过 —— 它是本模型的推断（PRED）。

    ⚠⚠ **本核是单侧的**：`t_sleep > sleep_ref_h` 时默认效应恒为 0
      （`rp.sleep_ext_gain = 0.0`）。这条单侧性**被 Mah 2011 证伪**（睡眠延长到
      平均 +110.9 min 后冲刺变快）⇒ 见 facts_recovery.py 的 R8（按 LIMIT 记账）。
      要打开另一侧就调 `sleep_ext_gain`（⛔ 它**没有**文献值，是本模型的空档）。
    """
    rp = rp or RecParams()
    drs = drs or dose_responses()
    d = max(0.0, rp.sleep_ref_h - t_sleep)             # 亏欠
    ext = max(0.0, t_sleep - rp.sleep_ref_h)           # 延伸
    ext_e = rp.sleep_ext_gain * (ext / (ext + rp.sleep_ext_tau)) if ext > 0 else 0.0
    # ⚠ 轴 = **害**（正 = 有害，负 = 有益）。默认 sleep_ext_gain=0 ⇒ 延伸项恰为 0（单侧核）。
    # ⚠⚠ 2026-10-16 实伤：这里原先写的是 `max(0.0, e(d) - ext_e)` —— 那个 clamp 把
    #     延伸臂**静默归零**（d=0 时 e=0，减去正数再夹到 0 还是 0），于是
    #     `sleep_ext_gain=0.30` 这条喂靶**打不中**断言（R8 假绿）。
    #     ⇒ 判据：任何 `max(0, a - b)` 形状的修正项，都要问「a 已经是 0 时它还做得了事吗？」
    return {"deficit_h": d,
            "extension_h": ext,
            "perf_harm": drs["sleep_perf"].e(d),
            "inj_harm": drs["sleep_inj"].e(d),
            "extension_benefit": ext_e,
            "perf_channel_e": drs["sleep_perf"].e(d) - ext_e,
            "inj_channel_e": drs["sleep_inj"].e(d) - ext_e}


def cho_depletion_minutes(store_g: float, ox_rate_per_min: float) -> float:
    """糖原耗竭时间（落到 A3 的 glycogen_time_to_depletion）。**纯涌现**：无自由参数。"""
    return M.glycogen_time_to_depletion(store_g, ox_rate_per_min)


def cho_intake_needed_g_per_h(store_g: float, ox_g_per_min: float,
                              duration_min: float, absorb_frac: float = 1.0) -> float:
    """撑过 duration_min 所需的外源碳水速率（g/h）—— 摄入 1:1 顶替内源的披露假设下。"""
    if duration_min <= 0:
        raise ValueError("cho_intake_needed: duration must be > 0")
    deficit = max(0.0, ox_g_per_min * duration_min - store_g)
    return deficit / (duration_min / 60.0) / absorb_frac


# ======================================================================
# 4. 算子律（把「明确的单调性约束」变成会红的断言）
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
                        params: Optional[M.Params] = None) -> List[LawResult]:
    """逐条断言算子律。每条都**能红**（见 run_recovery.py --selftest）。"""
    p = params or M.Params()
    loads = list(loads) if loads is not None else M.synthetic_history()
    base = op_tau_atl(loads, 0.0, params=p)          # e=0 ⇒ 恒等基线
    res: List[LawResult] = []

    # L1 —— 剂量-响应自身：单调 + 端点 + 有界
    ok = True
    det = []
    for key, dr in DOSE_RESPONSES.items():
        if key == "taper_len":
            continue                                  # 该条不走分段线性（见其 thr_src）
        # ⚠ 横轴必须**先排序**再判单调 —— 否则测的是"表里顺序"，不是"单调性"
        #   （2026-10-16 实伤：未排序时 6/6 条全报 mono=False，是夹具的错）
        ds = sorted({dr.d_min - 1.0, dr.d_min, 0.0, dr.d_min + 1e-9,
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
    res.append(LawResult("L1 dose-response monotone/endpoints/bounded",
                         ok, " | ".join(det)))

    # L2 —— Ω_T 的阈值恒等
    chk = all(DOSE_RESPONSES[k].d_min > 0 for k in ("sleep_perf", "cwi_atl"))
    t_sleep_thr = op_tau_atl(loads, 2.0, DOSE_RESPONSES["sleep_perf"], p)   # == d_min
    same = _allclose(t_sleep_thr.atl, base.atl) and _allclose(t_sleep_thr.ctl, base.ctl)
    res.append(LawResult("L2 Ω_T threshold identity (dose<=d_min ⇒ byte-identical)",
                         same and chk,
                         f"ATL identical={same}; e(d_min)={DOSE_RESPONSES['sleep_perf'].e(2.0)}; "
                         f"tau2_eff={t_sleep_thr.theta['tau2_eff']} tau2={p.tau2}"))

    # L3 —— Ω_T 的饱和恒等
    a = op_tau_atl(loads, 4.0, DOSE_RESPONSES["sleep_perf"], p)    # == d_sat
    b = op_tau_atl(loads, 40.0, DOSE_RESPONSES["sleep_perf"], p)   # >> d_sat
    res.append(LawResult("L3 Ω_T saturation identity (dose>=d_sat ⇒ same as d_sat)",
                         _allclose(a.atl, b.atl),
                         f"tau2_eff(d_sat)={a.theta['tau2_eff']} tau2_eff(40h)={b.theta['tau2_eff']}"))

    # L4a —— Ω_R 的阈值恒等 + R=0 时与 A3 逐位相同
    z = _impulse_response_R(loads, p.tau1, p.tau2, 0.0)
    ref = M.impulse_response(loads, tau1=p.tau1, tau2=p.tau2)
    res.append(LawResult("L4a Ω_R(R=0) ≡ A3 impulse_response (element-wise)",
                         _allclose([s.atl for s in z], [s.atl for s in ref])
                         and _allclose([s.ctl for s in z], [s.ctl for s in ref])
                         and _allclose([s.tsb for s in z], [s.tsb for s in ref]),
                         f"n={len(z)} ATL/CTL/TSB all identical"))

    # L4b —— Ω_R 单调性：dose 更大 ⇒ ATL 逐点**不增**
    lo = op_R_atl(loads, 5.0, DOSE_RESPONSES["cwi_atl"], p)     # == d_min ⇒ R=0
    hi = op_R_atl(loads, 15.0, DOSE_RESPONSES["cwi_atl"], p)
    mono = all(h <= l + 1e-15 for l, h in zip(lo.atl, hi.atl))
    strict_some = any(h < l - 1e-12 for l, h in zip(lo.atl, hi.atl))
    res.append(LawResult("L4b Ω_R monotone in dose (ATL pointwise non-increasing)",
                         mono and strict_some and _allclose(lo.atl, base.atl),
                         f"mono={mono} strictly_lower_somewhere={strict_some} "
                         f"R@{15}min={hi.theta['R_au_per_day']:.3f} AU/day"))

    # L5 —— Ω_G 单调性：增益钝化 ⇒ 长期 CTL 逐点**不增**
    g1 = op_gain_ctl(loads, 5.0, DOSE_RESPONSES["cwi_gain"], p)   # == d_min ⇒ kappa=1
    g2 = op_gain_ctl(loads, 15.0, DOSE_RESPONSES["cwi_gain"], p)
    mono_c = all(h <= l + 1e-12 for l, h in zip(g1.ctl, g2.ctl))
    res.append(LawResult("L5 Ω_G monotone (blunted gain ⇒ CTL pointwise non-increasing)",
                         mono_c and _allclose(g1.ctl, base.ctl),
                         f"kappa@15min={g2.theta['kappa']:.3f} mono={mono_c} "
                         f"CTL_end {g1.ctl[-1]:.2f} -> {g2.ctl[-1]:.2f}"))

    # L6 —— Ω_C 单调性：修复率抬高 ⇒ 损伤逐点**不增**
    d1 = op_ceiling_damage(loads, 0.0, DOSE_RESPONSES["sleep_inj"], p)
    d2 = op_ceiling_damage(loads, 3.0, DOSE_RESPONSES["sleep_inj"], p)
    mono_d = all(h.damage <= l.damage + 1e-12 for l, h in zip(d1, d2))
    res.append(LawResult("L6 Ω_C monotone (higher repair ⇒ damage non-increasing)",
                         mono_d,
                         f"D_end {d1[-1].damage:.4f} -> {d2[-1].damage:.4f} mono={mono_d}"))

    # L7 —— ⭐ 三族的**可区分性**：同一剂量下 Ω_T 与 Ω_R 给出不同 ATL 轨迹
    t_arm = op_tau_atl(loads, 4.0, DOSE_RESPONSES["sleep_perf"], p)
    r_arm = op_R_atl(loads, 15.0, DOSE_RESPONSES["cwi_atl"], p)
    differ = not _allclose(t_arm.atl, r_arm.atl, tol=1e-9)
    neg_floor = min(r_arm.atl) >= 0.0
    res.append(LawResult("L7 Ω_T ≢ Ω_R (different trajectories at equal dose)",
                         differ,
                         f"trajectories differ={differ}; ⚠ 本行的下界只是**顺带**报出来"
                         f"（min ATL={min(r_arm.atl):.4f} > 0 ⇒ 该剂量下钳位**根本没咬住**，"
                         f"⛔ 这半句是**恒真**的）—— 钳位本身由 L7b 专门喂靶。"))

    # ⭐ L7b —— 下界**真的会咬住**吗？（⛔ 修正上面那半句的恒真：不换一个**会触发**的输入，
    #   「floor respected」在任何实现下都成立 —— 把 `max(atl, floor)` 删掉它也照样绿。）
    #   两个方向同时断言：① 大 R 下 ATL 被钳到**恰好 0**；② 同 R 下**去掉钳位**必须给出负值。
    big_r = 50.0
    with_floor = _impulse_response_R(loads, p.tau1, p.tau2, big_r, 0.0)
    no_floor = _impulse_response_R(loads, p.tau1, p.tau2, big_r, -1e18)
    min_floor = min(s.atl for s in with_floor)
    min_raw = min(s.atl for s in no_floor)
    binds = abs(min_floor) < 1e-12 and min_raw < -1e-9
    res.append(LawResult("L7b ATL floor REALLY BINDS (clamped to exactly 0; unclamped goes <0)",
                         binds,
                         f"R={big_r} AU/day ⇒ min ATL with floor={min_floor:.6f} "
                         f"(==0 恰好) ; without floor={min_raw:.4f} (<0 ⇒ 钳位在干活，"
                         f"⛔ 不是装饰)"))

    # ---- L8 —— ⭐ 减量最优时长：解析解 vs A3 的前向积分（**两条独立通路**）----
    # ⚠ 目标函数在最优附近极**平坦**（±3 d 内的起伏仅 ~1%）⇒ 整数天网格**分辨不出** T*。
    #   故判据不是"网格 argmax == 解析解"（那会因四舍五入而假红/假绿），
    #   而是更强的一条：**perf(round(T*)) 必须恰好等于网格最大值**（比值 1.0）。
    grid = list(range(1, 80))

    def _perf(blk: int, f: float, T: int) -> float:
        s = taper_race_day_state(100.0, blk, f, T, p)
        return s.ctl - s.atl

    def _gridmax(blk: int, f: float) -> Tuple[int, float]:
        v = [_perf(blk, f, T) for T in grid]
        i = max(range(len(v)), key=lambda k: v[k])
        return grid[i], v[i]

    # L8a: 有限块（18 周 = 3·tau1 ⇒ c≈0.95）—— 离散精确解必须**打到峰**
    blk_f = 18
    c_fin = ctl_buildup_frac(blk_f, p.tau1)
    T_exact = taper_optimal_duration_exact(p.tau1, p.tau2, block_days=blk_f * 7, f_vol=0.45)
    Tg, vmax = _gridmax(blk_f, 0.45)
    ratio = _perf(blk_f, 0.45, int(round(T_exact))) / vmax
    res.append(LawResult("L8a taper T* exact(discrete) hits the numeric grid maximum",
                         ratio >= 1.0 - 1e-12,
                         f"c={c_fin:.4f} ; exact T*={T_exact:.3f} d ; grid_argmax={Tg} d ; "
                         f"perf(round T*)/max={ratio:.9f} (==1 ⇒ 打到峰)"))

    # L8b: ⭐ 连续化形 vs 离散精确形 —— 系统性差 ~0.6 d ⇒ 不许拿连续形冒充 A3 的解析解
    T_cont_fin = taper_optimal_duration_continuous(p.tau1, p.tau2, c_fin, 0.45)
    r_cont = _perf(blk_f, 0.45, int(round(T_cont_fin))) / vmax
    gap = abs(T_cont_fin - T_exact)
    res.append(LawResult("L8b continuous form is biased ~0.6 d vs A3's discrete recursion",
                         gap > 0.3 and r_cont < ratio - 1e-9,
                         f"continuous T*={T_cont_fin:.3f} d vs discrete exact={T_exact:.3f} d "
                         f"⇒ gap={gap:.3f} d (>0.3) ; perf ratio cont={r_cont:.9f} "
                         f"< exact={ratio:.9f}"))

    # L8c: ⭐ 可证伪性质 —— 理想化 (c=a=1) 下 T* 与 f **无关**；有限块下 T* 随 f **移动**
    fs = [0.2, 0.3, 0.45, 0.6]
    ideal_t = [taper_optimal_duration_exact(p.tau1, p.tau2, f_vol=f) for f in fs]
    fin_t = [taper_optimal_duration_exact(p.tau1, p.tau2, block_days=blk_f * 7, f_vol=f)
             for f in fs]
    ideal_spread = max(ideal_t) - min(ideal_t)
    fin_spread = max(fin_t) - min(fin_t)
    res.append(LawResult("L8c T*(f) invariant at c=a=1 (⚠ 代数恒等式); MOVES when block finite",
                         ideal_spread <= 1e-12 and fin_spread > 0.5,
                         f"idealized spread over f in {fs} = {ideal_spread:.2e} d ; "
                         f"finite-block spread = {fin_spread:.3f} d "
                         f"({[round(x, 2) for x in fin_t]})  "
                         f"⚠ **前半句不可证伪**：c=a=1 时 (1−f) 在 log 内**代数相消** ⇒ "
                         f"spread==0 是公式的恒等式，⛔ **不是**一条经验发现，"
                         f"它只证明「实现写的是它宣称的那个公式」。"
                         f"本律的**可证伪**部分是后半句（有限块 spread>0.5）。"))

    # L9b —— ⭐ 量的最优：线性模型 ⇒ **无内点最优**（f* 必须落在边界）
    f_star, interior, curve = taper_volume_optimum(100.0, blk_f, int(round(T_exact)),
                                                   p, fs=[i / 100.0 for i in range(0, 101, 5)])
    res.append(LawResult("L9b volume optimum is a CORNER (model cannot give 41-60% interior)",
                         (not interior) and f_star == 0.0 and curve[1.0] < curve[0.0],
                         f"f*={f_star:.2f} interior={interior} ; "
                         f"perf(f=0)={curve[0.0]:.2f} > perf(f=1)={curve[1.0]:.2f} ; "
                         f"perf 对 f 单调降 (∂/∂f ∝ B-A < 0)"))

    # L9 —— 剂量-响应**必须能红**：删掉阈值会破坏 L1（此处只报当前值，喂靶在 selftest）
    dr = DOSE_RESPONSES["hyd_perf"]
    res.append(LawResult("L9 hydration threshold present (ACSM 2 % body-mass loss)",
                         abs(dr.e(1.99)) <= 1e-15 and dr.e(2.01) > 0.0,
                         f"e(1.99%)={dr.e(1.99):.6f} e(2.01%)={dr.e(2.01):.6f} "
                         f"d_min={dr.d_min}%"))
    return res
