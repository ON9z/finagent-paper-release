"""
model_assess.py -- 评估与测试（D12）+ 课型补全（D2）的可运行形式化

归属：docs/marathon/ext/assessment/**（B9）。⛔ 本目录**不写** docs/marathon/sim/**。
依赖：**只标准库**。本文件⛔ 不 import A3 的 sim/model.py —— 评估面改的是
      「参数是怎么被**测出来**的」，⛔ 不是「参数进模型之后怎么演化」；两者没有共享的方程，
      硬接会把 A3 的方程复制一份 —— 那正是 A3 自己禁止的。

── 这份东西为什么存在（GOAL §0 判据）────────────────────────────────────
用户清单逐字给了 D12 的一串名字：「VO2max 测试 · LT1/LT2(OBLA) · 临界速度 CS ·
跑步经济性 RE · vVO2max · MMSS · 计时赛 · 场地测试 · FULT」。⚠ A2 现状是
「观测 26 + 状态含 VO2max」—— 也就是说 **A2 里有这些名字，但它们是【观测量名】**。
「VO2max 是多少」这句在 A2 里回答不了，因为**缺的那一半是【测试协议】**。

⭐ 本文件的核心断言（整个包的地基）：
    **评估协议是【输入】，⛔ 不是又一个观测量名。**
    一条观测量 `LT2 [mmol/L]` 只说了「有这个量」；要算出它的**数**，必须再给四样：
      ① 递增级时长 `stage_dur`   ② 级增量 `stage_inc`
      ③ 判据 `crit_LT2`（OBLA 4.0 / Dmax / D2Lmax / log-log）
      ④ 采血部位与时点 `bl_site` / `bl_timing`
    这四样是**测试者能事前决定的**（kind=CTRL）⇒ 它们是**输入**。
    ⇒ 本包把「测试协议」写成 `Protocol` 注册表（§1），每条协议带：
      **操作步骤临界点 · 容差 · 重复性(CV) · 一手出处**。
      ⛔ 没有这四样的「协议」不是一个协议，是一个愿望。

── 六个算子 ────────────────────────────────────────────────────────
    Omega_V  op_vo2max         : (协议, 峰值摄氧量, 验证相摄氧量) -> 判定的 VO2max | UNCONFIRMED
    Omega_L  op_lt             : (协议, 乳酸曲线)          -> {LT1_spd, LT2_spd, OBLA 与 Dmax 两候选}
    Omega_R  op_re             : (协议, 稳态摄氧量, 速度, 坡度策略) -> RE
    Omega_C  op_cs             : (协议, 试验集)            -> {CS, D'} | INVALID
    Omega_F  op_fult           : (VO2max, 可持续摄氧量)     -> 分数利用
    Omega_M  op_marathon_time  : (VO2max, FULT, 跑步成本)   -> 秒（Joyner 1991 三因子）

── 三条硬规矩（写在代码里，⛔ 不是写在文档里）──────────────────────────
1. **单调性**：每个算子对每个输入的单调方向写死在 §5 的断言里。
2. **边界恒等**：不可物理实现的输入（FULT>1、坡度 0% 的爬升代价、<2 个不同距离求 CS）
   ⇒ 算子**必须返回 INVALID/UNCONFIRMED**，⛔ 不许返回一个看起来正常的数。
3. **协议不得是自由参数**：改 crit_LT2 / stage_dur / incline_policy / 拟合模型
   ⇒ 输出**必须**变（§5 逐条断言）。

── ⭐ 关于「算子律逐条能被喂坏样本打红」（准则 10 / 18）────────────────
`LW_BAD_INPUTS` 里每一条律都配了一个**具名坏样本**。⚠ 坏样本的实现方式是
**换成一个真实存在（但被本包拒绝）的建模选择**，⛔ 不是在 harness 里把 `ok` 改成 False ——
后者只证明「我会写 False」，不证明「这条断言会假」。
每条坏样本都配 `why_rejected`（为什么本包拒绝它），落成**字段**。
⚠ 一个坏样本可能同时打红**多条**律 ⇒ `check_law_feed` 会把「这次红的都有谁」全打出来
（准则：喂靶先红的那条不一定是你要证的那条）。

── 出处纪律（⚠ 本包的最高风险）─────────────────────────────────────────
`wigolo` 整个网络层当前不通（搜索池坍缩）。本包的一手出处**全部**经
**Europe PMC REST `resultType=core`** 取回**逐字摘要**，⛔ 不是模型记忆。每条出处落成
`PUB_*` 常数（**期望**），⛔ 不许进 `AssessmentParams`（否则喂靶会去扰动期望 ⇒ 假红）。
查不到的逐条标「未核」。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

# 马拉松标准距离（World Athletics 官方计量）
MARATHON_M = 42195.0

# ⚠ 三条**物理/定义常数**（⛔ 不是对某条文献的期望，故允许住在模型层）：
#   KCAL_TO_KJ_DEF : 热化学卡的定义值（1 cal = 4.184 J，**定义**，不是测量）
#   O2_EQ_LO/HI    : O2 的能量当量区间 kJ/L（RER ≈ 0.87 附近）—— ⚠ **未核**，见 README
# ⭐ 它们存在的理由（准则 06）：单位换算的断言若把「带」也取自同一个参数对象，
#   那么缩放该参数会**同时**缩放中心与带宽 ⇒ 断言恒真（查不出单位错）。故带宽固定。
KCAL_TO_KJ_DEF = 4.184
O2_EQ_LO = 19.6
O2_EQ_HI = 21.1

# ⚠ 验证相的**最低**强度（占峰值功率/速度的比例）。⚠ 本模型常数 · **未核**
#   （本包未取得给出该下限的一手逐字；`vo2max_verify` 协议记的 0.85 是**取回值不是下限**）。
VERIFY_INT_MIN = 0.60


# ======================================================================
# 0. 名字普查（准则 24）—— 进任何域之前先**列出它的名字**
# ======================================================================
# 判据：grep 只在你猜对了词时有效。故本表是**先列的清单**，⛔ 不是搜出来的。
# kind: CTRL=测试者/教练能事前决定 · OBS=仪器/量表测出来 · DERIV=算子算出来
# proxy_of: 非空 ⇒ 它是【代理量】，必须给 err_mode（它往哪个方向骗你）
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


VOCAB_REQUIRED_GROUPS = ("协议", "判据", "原始量", "派生", "课型", "剂量")


ASSESS_VOCAB: Tuple[V, ...] = (
    # ---------------- 协议（D12 的**输入**面）----------------
    V("PROT_mode", "测试模式", "1", "CTRL", "协议",
      "类别：跑台 / 400 m 场地 / 功率车 / 户外平路。⚠ 模式改变的是**能耗口径**（跑台 vs 场地），⛔ 不只是方便程度"),
    V("stage_dur", "递增级时长", "min", "CTRL", "协议",
      "每级持续分钟数（血样在级末取）。⚠ 它**改变判据本身的最优选择** —— 见 §5 律 L4 与 facts A7"),
    V("stage_inc", "级增量", "km·h^-1|W", "CTRL", "协议",
      "相邻两级的速度/功率增量；⚠ 跑台与功率车不可用同一口径"),
    V("n_stages", "级数", "1", "CTRL", "协议", "递增至力竭或至 [La] 越过判据点的级数"),
    V("T_tt", "计时赛时长或距离", "min|m", "CTRL", "协议",
      "自选配速全力输出段；⚠ 田野替代的**时长不是自由的** —— 4 min 与 60 min 测的不是同一个量"),
    V("verify_on", "是否做验证相", "0/1", "CTRL", "协议",
      "递增测试后另起一个**次最大强度**力竭段（Costa 2024 的 verification phase）作为 VO2max 的确认"),
    V("verify_int", "验证相强度", "1", "CTRL", "协议",
      "验证相占峰值功率/速度的比例（⚠ 本包默认 0.85，出处见 §1 `vo2max_verify`）"),
    V("fam_trials", "熟悉化次数", "1", "CTRL", "协议",
      "正式测试前的完整复跑次数；⚠ 低于 1 次 ⇒ 只测到了「学习效应」"),
    V("trial_dists", "CS 试验距离集", "m", "CTRL", "协议",
      ">=2 个**互不相同**的距离（Barbosa 2025 用 1200/2400/3600 m）；⚠ 重复距离 ⇒ CS 不可识别（律 C2）"),
    V("bl_site", "采血部位", "1", "CTRL", "协议",
      "类别：指尖 / 耳垂 / 静脉。⚠ 三个部位的绝对值不同 ⇒ 判据的 mmol/L 切点跟着变"),
    V("bl_timing", "采血时点", "s", "CTRL", "协议",
      "级末到采血的延迟；⚠ 延迟越长，读到的值越低（清除）"),
    V("v_ss", "RE 稳态速度", "m·min^-1", "CTRL", "协议",
      "跑步经济性测点的速度；⚠ **RE 是速度的函数** ⇒ 不带速度的 RE 不是一个数（律 R1）"),
    V("incline_policy", "跑台坡度策略", "1", "CTRL", "协议",
      "类别：0% / 1%（1996 起的经典修正）/ 个体化。⚠ Bottura 2026 逐字：固定 1% **不普遍适用**"),
    V("wu_struct", "测试前热身结构", "1", "CTRL", "协议",
      "热身时长 + 强度 + 跨步；⚠ 热身**改的是**测出来的 RE（Barnes 2015）⇒ 它是协议的一部分"),
    V("n_bl_samples", "采血点数", "1", "CTRL", "协议",
      "乳酸曲线的点数；⚠ Dmax 类判据的**方差随点数下降**，4 点与 12 点的 Dmax 不是同一个量"),

    # ---------------- 判据（D12 的**输入**面，第二组）----------------
    V("crit_LT1", "LT1 判据", "1", "CTRL", "判据",
      "类别：基线+0.4 / 基线+1.0 mmol·L^-1 / 固定 2.0 mmol·L^-1；⚠ 三者给出**不同速度**"),
    V("crit_LT2", "LT2 判据", "1", "CTRL", "判据",
      "类别：OBLA 4.0 mmol·L^-1 / Dmax / D2Lmax / log-log。⚠ **判据本身是控制量**（律 L3）"),
    V("cs_fit", "CS 拟合模型", "1", "CTRL", "判据",
      "类别：线性 d-t / 线性 v-1/t / 2 参数双曲 / 3 参数双曲；"
      "⚠ Lanzarini 2025 给了四个 D' ⇒ 四者**不是同一个量**（律 C1 的喂靶点）"),
    V("verify_drop_max", "验证相允许跌幅", "1", "CTRL", "判据",
      "验证相摄氧量相对峰值允许的最大跌幅；超过 ⇒ VO2max **不予确认**（⛔ 不是「取两者最大值」）"),
    V("secondary_ok", "二级判据可否替代验证相", "0/1", "CTRL", "判据",
      "0/1。⚠ Costa 2024 逐字：二级判据（RER / RPE / HR）**系统性低估**真实 VO2max ⇒ 本包默认 0"),
    V("re_unit", "RE 口径", "1", "CTRL", "判据",
      "类别：mL·kg^-1·km^-1 / kcal·kg^-1·km^-1 / mL·kg^-1·min^-1。⚠ 口径不写清 ⇒ 跨研究比较无效"),

    # ---------------- 原始量（只能测）----------------
    V("VO2_peak", "峰值摄氧量", "mL·kg^-1·min^-1", "OBS", "原始量",
      "逐口气体分析，取 30 s 最高滑动均值（A2 协议）",
      proxy_of="VO2max_rel",
      err_mode="**单向偏低**为主：未达真力竭 / 未过验证相 ⇒ VO2peak < VO2max；⚠ 但「采样窗过窄」也会单向偏高"),
    V("VO2_verify", "验证相摄氧量", "mL·kg^-1·min^-1", "OBS", "原始量",
      "次最大恒定负荷力竭段的峰值摄氧量（Costa 2024）",
      proxy_of="VO2max_rel",
      err_mode="**双向**：定得太轻 ⇒ 到不了 VO2max（偏低）；定得太重 ⇒ 已不是验证段（偏高）"),
    V("La", "血乳酸浓度", "mmol·L^-1", "OBS", "原始量",
      "指尖/耳垂毛细血管血，乳酸仪（A2 `La` 同协议）",
      proxy_of="MLSS",
      err_mode="⚠ **采血部位与时点**会改值；⚠ 更坏的：把「某一点的值」当成「阈值的值」。"
               "MLSS 处的 [La] **不是定值**（Heck & Wackerhage 2024：该测试当初就是为了检验「是否真在 4 mmol/L」）。⚠ 本行曾写「Beneke 2024 实测 3.8–6.0」当跑步人群的带宽 —— **那是误读**：Beneke 2024 载体是**自行车** 且 6.0/3.8 是**同一批人两种踏频**下的 MLSS（PMID 38521054）"),
    V("La_base", "基线乳酸", "mmol·L^-1", "OBS", "原始量",
      "热身结束后、递增开始前的静息/低强度值；⚠ 「基线+0.4」判据的分母就是它",
      proxy_of="MLSS", err_mode="热身强度会抬高基线 ⇒ 阈值速度被**单向抬高**"),
    V("V_peak", "峰值速度", "m·min^-1", "OBS", "原始量",
      "递增测试中达到 VO2peak 的最小速度（vVO2max 的跑台定义，Billat 1996）",
      proxy_of="vVO2max", err_mode="被级增量与级时长**共同**决定 ⇒ 跨协议不可比"),
    V("t_exh", "力竭时间", "s", "OBS", "原始量",
      "恒定负荷到力竭的时间；⚠ 它的 CV 远大于摄氧量的 CV",
      proxy_of="CS", err_mode="**单向**受动机影响（主观停 vs 生理停无法区分）"),
    V("TT_perf", "计时赛成绩", "s|m", "OBS", "原始量",
      "自选配速段的距离或时间（4 min 跑 / 10 km / 半马）",
      proxy_of="p_perf", err_mode="**双向**：熟悉化不足 ⇒ 前几次偏慢；「今天状态好」⇒ 偏快。⛔ 不是能力量"),
    V("RER", "呼吸交换比", "1", "OBS", "原始量",
      "VCO2/VO2 的逐口比；⚠ 它**不是**力竭的判据（Costa 2024）",
      proxy_of="VO2max_rel", err_mode="二级判据 ⇒ **系统性低估**真实 VO2max（Costa 2024 逐字）"),
    V("RPE", "主观用力", "1", "OBS", "原始量",
      "Borg CR10（A2 `RPE` 同协议）", proxy_of="",
      err_mode="与客观负荷相关但**不可跨个体**比较；接近力竭时**压缩**（分辨率塌陷）"),
    V("HR", "心率", "%HRmax", "OBS", "原始量",
      "逐拍心率；⚠ HRmax 只能测不能算", proxy_of="VO2max_rel",
      err_mode="**单向**：HR 到顶 ≠ 摄氧量到顶（心血管漂移）；⚠ %HRmax 不是 %VO2max"),
    V("ECr", "跑步能耗成本", "kcal·kg^-1·km^-1", "OBS", "原始量",
      "稳态跑的间接测热法（Myrkos 2020 的 ECr，在 10 km·h^-1 测）",
      proxy_of="RE",
      err_mode="⚠ **单位口径**是最大陷阱：kcal/kg/km 与 mL/kg/km 差一个 4.184 与能量当量（律 R4）"),
    V("V_trial", "试验平均速度", "m·min^-1", "OBS", "原始量",
      "CS 试验集里每一次的距离/时间之商",
      proxy_of="CS", err_mode="**单向**：全力程度不足 ⇒ 每次都由偏低 ⇒ CS 偏低（而 D' 会被吸收掉一部分）"),

    # ---------------- 派生（算子算出来的）----------------
    V("VO2max_rel", "最大摄氧量(相对)", "mL·kg^-1·min^-1", "DERIV", "派生",
      "Omega_V：递增测试峰值 + **验证相确认** ⇒ 判定的 VO2max（⛔ 未确认时返回 UNCONFIRMED）"),
    V("VO2max_abs", "最大摄氧量(绝对)", "L·min^-1", "DERIV", "派生",
      "Omega_V 的绝对口径 = VO2max_rel × 体重 / 1000；⚠ A2 已有同名符号，本包沿用不另发明"),
    V("LT1_spd", "第一阈值速度", "m·min^-1", "DERIV", "派生",
      "Omega_L：由 `crit_LT1` 在乳酸曲线上插值得到；⚠ 必须**带着判据名**一起返回"),
    V("LT2_spd", "第二阈值速度", "m·min^-1", "DERIV", "派生",
      "Omega_L：由 `crit_LT2` 得到；⚠ 本包**同时**返回 OBLA 与 Dmax 两个候选（律 L3）"),
    V("La_at_LT2", "第二阈值处的乳酸", "mmol·L^-1", "DERIV", "派生",
      "Omega_L：LT2 速度对应的曲线值。⚠ OBLA 口径下它**恒为 4.0**（这是判据的**假设**，⛔ 不是测量）"),
    V("MLSS", "最大乳酸稳态", "mmol·L^-1", "DERIV", "派生",
      "30 min 恒定负荷，最后 20 min 乳酸上升 < 1 mmol/L 的最高负荷（A2 同协议）"),
    V("MMSS", "最大代谢稳态", "mmol·L^-1", "DERIV", "派生",
      "⭐ **STOP-3 对拍补录**：A2 的 D12 **外部名表**写的是 `MMSS`，而 A2 本体"
      "（`A2-ontology-units.md:60`）的槽位名是 `MLSS` ⇒ 两个名字**在 VOCAB 里必须都在**。"
      "⚠ 二者**不是同义词**：MMSS 是「不再继续累积代谢副产物的最高强度」这个**上位**概念 —— "
      "Joyner 1991 三因子里的那个「lactate threshold」(85% VO2max) 现在被称作 MMSS，"
      "⛔ **不是** LT1（真 LT 约在 60% VO2max）；MLSS 只是它在**乳酸通道**上的一个操作化定义。"
      "⇒ 本包沿用 A2 的 `MLSS` 槽位，把 `MMSS` 记为它的上位名（⛔ 不另造算子）", ""),
    V("RE", "跑步经济性", "mL·kg^-1·km^-1", "DERIV", "派生",
      "Omega_R：稳态摄氧量 ÷ 速度；⚠ **必须带速度与坡度策略**才有意义"),
    V("vVO2max", "最大摄氧量速度", "m·min^-1", "DERIV", "派生",
      "Omega_V/Omega_R：= VO2max ÷ RE（A2 方程 E14）。Billat 1996：它把 VO2max 与经济性**合成一个因子**"),
    V("CS", "临界速度", "m·min^-1", "DERIV", "派生",
      "Omega_C：距离-时间双曲关系的渐近速度；⚠ Billat 1996 逐字：1975 年的 `critical speed` "
      "**不应与 critical power 混淆**（后者接近乳酸阈功率）"),
    V("D_prime", "D' 上临界速度距离容量", "m", "DERIV", "派生",
      "Omega_C 的截距（线性 d-t 口径）。⚠ 四模型给四个不同的 D'（Lanzarini 2025）"),
    V("FULT", "VO2max 分数利用", "1", "DERIV", "派生",
      "Omega_F：可持续摄氧量 ÷ VO2max；⚠ 本包**不**把 MMSS 锚点当成 FULT 的定义（律 F3）"),
    V("DURA", "耐久性(durability)", "1", "DERIV", "派生",
      "长课前后同一指标的相对衰减率（Jones 2024 的「第四维」）—— 本包只作**对照名**，⛔ 不建算子"),
    V("TT_pred", "计时赛折算成绩", "s", "DERIV", "派生",
      "Omega_M 的田野版：由 (VO2max, FULT, 成本) 或由 TT 成绩折算的等价马拉松时间"),
    V("COD", "场地测试折算量", "1", "DERIV", "派生",
      "Omega_C/Omega_F 在 400 m 场地上由距离-时间试验集折算出参数（⛔ 不引入跑台口径）"),

    # ---------------- 课型补全（D2，A2 §3.3 的 23 取值之外新增 4 个）----------------
    V("XTR", "交叉训练", "1", "CTRL", "课型",
      "类别：骑行 / 水中跑 / 椭圆机 / 越野滑雪。⚠ A2 的 `SES_type` 23 取值里**没有**这一类；"
      "⚠ 它替换的是**机械负荷**⛔ 不是有氧刺激 —— 见 §3 剂量表 `xtr_transfer`"),
    V("DHR", "下坡跑", "1", "CTRL", "课型",
      "⭐ **独立于 A2 的 `TRAIL`（越野/下坡跑）与 `HILL`（跑坡）** —— 见 §2.1 的分拆理由。"
      "定义：坡度 <= -3% 的持续跑，主刺激 = **离心**（⛔ 不是缺氧）"),
    V("TM_INC", "跑坡机", "1", "CTRL", "课型",
      "⭐ **独立于 A2 的 `HILL`（户外跑坡）**：器械化 ⇒ 坡度与速度**同时可控**（户外跑坡里二者耦合）。"
      "⚠ 同时是**RE 的测量协议**（1% 修正之争，Bottura 2026）⇒ 课型面与协议面在此重叠"),
    V("WUCD", "热身/缓和结构化", "1", "CTRL", "课型",
      "⭐ A2 §3.3 的 23 取值里，热身与缓和**根本不在 `SES_type` 里**（它们不是「一节课」）。"
      "本包把它们**升格为一节课的两个可处方时段** —— 见 §2.2 的理由"),

    # ---------------- 课型剂量（D2 的**剂量**控制量）----------------
    V("t_xtr", "交叉训练时长", "min/session", "CTRL", "剂量", "单次交叉训练净时长"),
    V("I_xtr", "交叉训练强度", "%LT|%HRmax", "CTRL", "剂量",
      "⚠ 骑行/水跑的 %HRmax 与跑**不等价**（同一 %HRmax 下机械负荷差很多）"),
    V("mod_xtr", "交叉训练模式", "1", "CTRL", "剂量", "类别：骑行 / 水中跑 / 椭圆机 / 越野滑雪"),
    V("t_dhr", "下坡跑时长", "min", "CTRL", "剂量", "单次下坡段的净时长（⛔ 不含上坡回程）"),
    V("grade_dhr", "下坡坡度", "%", "CTRL", "剂量",
      "⭐ 本课型的**主剂量轴**（负值）；⚠ Lima **2018**（Hum Mov Sci 60:1-9, PMID 29751254）的锚点协议 = -15% × 30 min（⚠ 70% VO2peak **未核**：摘要里没有；且受试者是 30 名**未训练男性**）"),
    V("I_dhr", "下坡跑强度", "%VO2peak", "CTRL", "剂量",
      "⚠ 下坡时**同速度的摄氧量更低** ⇒ 用配速处方的下坡课会系统性偏轻"),
    V("grade_tm", "跑坡机坡度", "%", "CTRL", "剂量", "跑台设置的连续坡度（0–20% 有实测代价，Osgnach 2025）"),
    V("v_tm", "跑坡机速度", "m·min^-1", "CTRL", "剂量",
      "⭐ 器械化 ⇒ 坡度与速度**解耦**（户外跑坡不可解耦）"),
    V("t_wu", "热身时长", "min", "CTRL", "剂量", "低强度准备段的净时长"),
    V("I_wu", "热身强度", "%HRmax", "CTRL", "剂量", "热身段峰值强度"),
    V("t_cd", "缓和时长", "min", "CTRL", "剂量", "主课结束后低强度段的净时长"),
    V("I_cd", "缓和强度", "%LT", "CTRL", "剂量",
      "⭐ 缓和的**剂量轴**（Menzies 2010 逐字：60–100% LT 的清除**快于** 0–40%）"),
)

ALL_VOCAB: Tuple[V, ...] = ASSESS_VOCAB


def vocab_by_group() -> Dict[str, List[V]]:
    out: Dict[str, List[V]] = {}
    for v in ALL_VOCAB:
        out.setdefault(v.group, []).append(v)
    return out


def vocab_syms() -> List[str]:
    return [v.sym for v in ALL_VOCAB]


def proxies() -> List[V]:
    """代理量清单 —— ⚠ 由**字段**决定（proxy_of 非空），⛔ 不是由我在文档里说一句。"""
    return [v for v in ALL_VOCAB if v.proxy_of]


def unannotated_obs() -> List[V]:
    """OBS 里没有 err_mode 的 —— 该清单必须为空（否则「代理量方向」只是口头承诺）。"""
    return [v for v in ALL_VOCAB if v.kind == "OBS" and not v.err_mode]


# ======================================================================
# 1. 协议注册表 —— ⭐ 本包的地基：协议是**输入**
# ----------------------------------------------------------------------
# 每条协议必须带**四样**（缺任一样 ⇒ 它不是一个协议）：
#   steps : 操作步骤临界点（判据挂在哪一步、边界在哪）
#   tol   : 容差（这个协议**自己**声明它能分辨多小）
#   cv    : 重复性（重测系数）
#   source: 一手出处（⛔ 不许写「教科书说」「常识」）
# ⚠ tier：LIT=一手文献值 · PRED=本模型的可测预测 · UNCITED=未核
# ======================================================================
@dataclass(frozen=True)
class Protocol:
    key: str
    cn: str
    steps: Tuple[str, ...]
    tol: str
    cv: str
    tier: str
    source: str


PROTOCOLS: Tuple[Protocol, ...] = (
    Protocol(
        "vo2max_ramp", "递增负荷至力竭测 VO2peak",
        (
            "① 热身（见 wu_struct）→ ② 起始强度取预估 vVO2max 的 50–60% → "
            "③ 每级 1–3 min（本包默认 1 min 跑台台阶）→ ④ 至自愿力竭",
            "★ 判据临界点：取 30 s 最高滑动均值 ⇒ **采样窗**本身是一个自由参数（A2 已钉 30 s）",
            "★ 边界：**没有** RER / RPE / HR 的单一阈值可以判「到了 VO2max」（Costa 2024）",
            "★ 未过验证相 ⇒ Omega_V 返回 UNCONFIRMED（⛔ 不是返回 VO2peak）",
        ),
        "力竭判据本身无唯一阈值 ⇒ 容差只能由**验证相**给（见 vo2max_verify）",
        "CV ≈ 1.8–2.2%（三种协议，McGawley 2017 逐字：1.9 ± 1.0 / 2.2 ± 1.1 / 1.8 ± 0.8%）",
        "LIT",
        "McGawley 2017 Front Physiol 8:270 doi:10.3389/fphys.2017.00270 (PMID 28515696)；"
        "A2 `VO2max_rel` 协议行"),
    Protocol(
        "vo2max_verify", "验证相（verification phase）",
        (
            "① 递增测试结束后恢复（本包默认 5–10 min）→ ② 以 **85% 峰值功率/速度**恒定负荷跑到力竭 → "
            "③ 取该段的峰值摄氧量",
            "★ 确认判据：验证相摄氧量 >= (1 − verify_drop_max)×递增相峰值（本包 verify_drop_max = 0.03）",
            "★ 边界：验证相**强度太低** ⇒ 到不了真 VO2max，会**假不确认**；太高 ⇒ 已不是验证相",
        ),
        "本包默认允许跌幅 3%（这是一个**本模型常数**，⛔ 未核 —— 见 README「未核」节）",
        "与递增相 CV 同量级（同上 2.2 ± 1.1%）",
        "LIT",
        "Costa 2024 PLOS ONE 19:e0299563 doi:10.1371/journal.pone.0299563 (PMID 38547136)；"
        "Michalik 2024 J Clin Med 13:5758 doi:10.3390/jcm13195758 (PMID 39407817) 取 85% 峰值功率"),
    Protocol(
        "lt_obla", "固定乳酸阈 OBLA 4.0 mmol/L",
        (
            "① 递增测试（级时长见 stage_dur）→ ② **每级末**采血 → ③ 在跨越 4.0 mmol/L 的相邻两点间**线性插值**",
            "★ 临界点 = 4.0 mmol·L^-1（Sjödin & Jacobs 1981 的口径）",
            "★ 边界：曲线**不跨越 4.0** ⇒ 不可插值（Omega_L 返回 INVALID，⛔ 不外推）",
        ),
        "重测偏差（4 min 级）：该轨迹上最优判据是 2.0 FBLA（偏差 −0.06 km/h，LoA −1.78…1.66）",
        "见 §1 `lt_dmax` 行的逐字值（Gavin 2014）",
        "LIT",
        "Sjödin & Jacobs 1981 Int J Sports Med 2:23-26 doi:10.1055/s-2008-1034579 (PMID 7333732)"),
    Protocol(
        "lt_dmax", "Dmax 法（最大垂直距离）",
        (
            "① 递增测试 → ② 把 (速度, [La]) 曲线**首末两点连成弦** → "
            "③ 取到该弦**垂直距离最大**的那个点 → ④ 其速度即阈值速度",
            "★ 边界：曲线**近直线** ⇒ 垂直距离处处≈0 ⇒ Dmax **不可识别**"
            "（本包返回 INVALID，⛔ 不许默默返回第一个点）",
            "★ 采血点数越少 ⇒ Dmax 方差越大（n_bl_samples 是协议输入）",
        ),
        "重测偏差 0.14 km/h（4 min 级，Gavin 2014）；D2Lmax 的 LoA −1.93…2.90",
        "同 `lt_obla` 行（同一批受试）",
        "LIT",
        "Cheng 1992 Int J Sports Med 13:518-522 doi:10.1055/s-2007-1021309 (PMID 1459746)"),
    Protocol(
        "mlss_30min", "最大乳酸稳态 MLSS（参考口径）",
        (
            "① 由递增测试估一个负荷 → ② 做 2–5 次 **30 min 恒定负荷** → "
            "③ 判据：最后 20 min 乳酸上升 < 1 mmol·L^-1（取满足此条件的**最高**负荷）",
            "★ 边界：MLSS 处的 [La] **不是定值** —— 本包**拿不出跑步人群的带宽** ⇒ 记未核"
            "（⚠ 曾误引 Beneke 2024 的 3.8–6.0：那是**自行车两种踏频**下的 MLSS，见 facts_assess.PUB_BENEKE）",
            "★ 本包**不实现**此协议（要 2–5 次会诊，⛔ 不是一次测试能给的）⇒ 只作 Omega_L 的对照",
        ),
        "LT2 的模型化定位与 MLSS 的一致度只到**中-好**（ICC >= 0.698，Keller 2025）",
        "30 min 恒定负荷的乳酸平台判据 < 1 mmol/L（协议内禀）",
        "LIT",
        "Keller 2025 Int J Sports Med 46:750-758 doi:10.1055/a-2550-4988 (PMID 40032263)；"
        "Beneke 2024 IJSPP 19:558-564 doi:10.1123/ijspp.2023-0427 (PMID 38521054)；A2 `MLSS` 行"),
    Protocol(
        "cs_field", "场地临界速度 CS（多距离试验）",
        (
            "① 400 m 场地 → ② >=2 个**互不相同**的距离（Barbosa 2025 用 1200/2400/3600 m）→ "
            "③ 每次全力 → ④ 对 (时间, 距离) 线性回归 ⇒ 斜率 = CS，截距 = D'",
            "★ 边界：距离**重复**或不足 2 个 ⇒ CS 不可识别（律 C2）",
            "★ 测量口径：**T10 次最大跑台**测得的 CS 与场地测试的 CS **不等价**（15.1→14.3→13.9 km/h）",
        ),
        "场地与跑台两个口径的 CS 相关 r = 0.83（Barbosa 2025，**R² = 68% 逐字**；结论逐字「do not replace the conventional procedure for CS assessment」）⇒ ⛔ 不可互换",
        "两次 T10 重测差 0.8 km/h（15.1±1.9 → 14.3±1.5），即 ≈ 5.3%",
        "LIT",
        "Barbosa 2025 J Bodyw Mov Ther 42:331-336 doi:10.1016/j.jbmt.2024.12.027 (PMID 40325687)；"
        "Lanzarini 2025 Int J Sports Med 46:661-669 doi:10.1055/a-2595-3199 (PMID 40280181) 四模型"),
    Protocol(
        "re_steadystate", "跑步经济性 RE（稳态测点）",
        (
            "① 热身（含跨步，见 wu_struct）→ ② 在**指定速度**跑 3–5 min 至稳态 → "
            "③ 取最后 1–2 min 的气体分析 → ④ 除以速度得单位距离成本",
            "★ 临界点：**速度必须与 RE 一起报告**（RE 是速度的函数，律 R1）",
            "★ 跑台口径：0% / 1% / 个体化三选一（Bottura 2026 逐字：固定 1% 不普遍适用）",
            "★ 边界：vo2_ss <= 0 或 speed <= 0 ⇒ INVALID（律 R2）",
        ),
        "**日内** CV ≈ 1%，**日间** CV ≈ 2%（Alda-Blanco 2026 逐字：ICCs .917/.945 与 .819/.849）",
        "⚠ 同一会话内 ICC 0.917–0.945；跨日降到 0.819–0.849 ⇒ 日间变异**吃掉了**小效应",
        "LIT",
        "Alda-Blanco 2026 IJSPP 21:792-799 doi:10.1123/ijspp.2025-0649 (PMID 41764993)；"
        "Zanini 2025 Scand J Med Sci Sports 35:e70080 doi:10.1111/sms.70080 (PMID 40421635)"
        "（耐久性口径 ICC 0.96–0.99，TE 0.7–1.4%）；Bottura 2026 APNM 51:1-7 doi:10.1139/apnm-2026-0109"),
    Protocol(
        "tt_4min", "4 min 自选配速计时赛",
        (
            "① 熟悉化 >=1 次 → ② 自选配速全力跑 4 min → ③ 取覆盖距离",
            "★ 临界点：自选配速 ⇒ **不需要**预先定起始负荷（这是它相对递增测试的唯一优势）",
            "★ 边界：TT 的**时长**不是自由的 —— 4 min 与 60 min 测的不是同一个量",
        ),
        "VO2max 的 CV 与递增测试相当（1.8 ± 0.8% vs 1.9 ± 1.0%，McGawley 2017）",
        "⚠ TT 的**成绩** CV 大于摄氧量的 CV（同一研究：摄氧量三种协议近似，成绩差异大）",
        "LIT",
        "McGawley 2017 Front Physiol 8:270 doi:10.3389/fphys.2017.00270 (PMID 28515696)"),
    Protocol(
        "tt_10k_field", "10 km + 1000 m 场地测试",
        (
            "① 用马拉松目标配速跑 10 km（Billat 2001 的协议）→ ② 紧接恢复 → "
            "③ 一次 1000 m 全力（测平路峰值速度）",
            "★ 临界点：1000 m **在 10 km 之后**跑 ⇒ 测的是疲劳状态下的峰值（⛔ 不是新鲜态 VO2max）",
            "★ 边界：它测的是「残余能力」，⛔ 不能当 VO2max 用",
        ),
        "该协议下 VO2peak 与马拉松成绩相关 r = −0.73（解释 59% 方差，Billat 2001）",
        "⚠ 未找到该协议的重测 CV 一手值 ⇒ **未核**",
        "LIT",
        "Billat 2001 Med Sci Sports Exerc 33:2089-2097 doi:10.1097/00005768-200112000-00018 (PMID 11740304)"),
)

PROTOCOL_BY_KEY: Dict[str, Protocol] = {p.key: p for p in PROTOCOLS}


# ======================================================================
# 2. 模型输入（⚠ 只有【模型常数与判决参数】在这里；**期望值**在 facts_assess.py）
# ----------------------------------------------------------------------
# 纪律：喂靶**只许**扰动本类字段。
# ⛔ 一条期望（例如 Joyner 的 1:57:58）不许进这里 —— 否则喂靶会去扰动期望 = 假红。
# ======================================================================
@dataclass(frozen=True)
class AssessmentParams:
    # ---- Omega_M 三因子（Joyner 1991 的三个输入）----
    #   出处：J Appl Physiol (1985) 70(2):683-687 doi:10.1152/jappl.1991.70.2.683
    #   ⚠ **PMID 是 2022559，⛔ 不是 2022557**（2022557 = 同刊同期 pp.665-675 的另一篇文章
    #     「Criteria for analysis of arterial and venous occlusion」）—— 2026-10-16 逐条查回。
    vo2max_ref_ml_kg_min: float = 84.0     # Joyner 1991 逐字给出的假想受试者
    fult_ref: float = 0.85                 # Joyner 1991 逐字：lactate threshold of 85% of VO2max
    cost_ref_ml_kg_km: float = 200.0       # 「exceptional running economy」的具体化（见 README 未核节）
    # ⚠ 「所有人用同一个成本」—— 真实存在、本包拒绝的做法。Keller 2025 逐字把
    #   「different cost of locomotion determination methods 对模型精度的影响」当成他的**研究问题之一**
    #   ⇒ 成本**是**一等输入，⛔ 不是一个可以钉死的群体常数。
    cost_mode: str = "individual"          # individual | nominal
    cost_nominal: float = 200.0
    # ⚠ 成本的口径：每公里(mL·kg⁻¹·km⁻¹) 还是每分钟(mL·kg⁻¹·min⁻¹)。
    #   ⭐ 这是本域**最真实的单位事故**（A2 自己就同时存在 mL·kg⁻¹·m⁻¹ 与 /min 两种写法）。
    cost_unit_mode: str = "per_km"         # per_km | per_min
    # ---- 距离与物理上界 ----
    marathon_m: float = MARATHON_M
    # ⚠ 男子马拉松世界纪录 = **1:59:30 = 7170 s**（Sabastian Sawe, London 2026-04-26）。
    #   ⭐ 订正（2026-10-16 实测）：本包初版写的是 Kiptum 的 2:00:35 = 7235 s —— 那已**不是**世界纪录。
    #   逐字出处：Eur J Appl Physiol 2026 doi:10.1007/s00421-026-06285-8（PMID 42228160）
    #   「Sabastian Sawe's 1:59:30 performance was marked by a 59:01 second half」。
    #   它是**物理上界**（模型输入），⛔ 不是本包为某条 fact 设的期望值。
    marathon_wr_s: float = 7170.0

    # ---- Omega_V ----
    verify_drop_max: float = 0.03          # 本模型常数（⛔ 未核，见 README）
    verify_required: float = 1.0           # 1 = 无验证相 ⇒ UNCONFIRMED（Costa 2024 逐字：二级判据系统性低估）
    secondary_ok: float = 0.0              # 0 = 二级判据不可替代验证相
    rer_confirm_min: float = 1.10          # 仅当 secondary_ok > 0 才用得上
    rpe_confirm_min: float = 18.0          # 仅当 secondary_ok > 0 才用得上
    # ⚠ 「未达判据就向上修正」—— 真实存在、本包拒绝的做法（见 LW_BAD_INPUTS）
    vo2_reach_correction_frac: float = 0.0

    # ---- Omega_L ----
    lt_base_rise_lo: float = 0.4           # A2 `LT1` 协议行：+0.4~0.5 mmol/L 于基线
    lt_base_rise_hi: float = 1.0           # Gavin 2014 的「1 mmol/L rise from baseline」判据
    obla_level: float = 4.0                # Sjödin & Jacobs 1981
    stage_dur_ref_min: float = 4.0         # Gavin 2014 的两个级时长之一
    # ⚠ 级时长敏感性：**未标定**。本包只断言**方向**（单调不增），见律 L4。
    stage_dur_sensitivity: float = 0.004   # 每多 1 min 级时长，v@4mmol/L 相对下降 0.4%
    # ⭐ Dmax 的**相对**退化阈值（最大垂距 / 弦长）。低于它 ⇒ Dmax 不可识别 ⇒ INVALID。
    #   ⚠ 判决参数（⛔ 不是文献值）：它划的是「这条曲线还叫不叫曲线」。
    lt_dmax_degeneracy_frac: float = 0.001
    # 参考乳酸曲线的形状（本模型常数）
    lt_curve_base: float = 0.9
    lt_curve_amp: float = 0.35
    lt_curve_v0: float = 250.0
    lt_curve_tau: float = 45.0
    lt_curve_curvature: float = 1.0
    lt_curve_v_lo: float = 200.0
    lt_curve_v_hi: float = 400.0
    lt_curve_dv: float = 20.0

    # ---- Omega_R ----
    kj_per_l_o2: float = 20.9              # 能量当量（RER ≈ 0.87）；区间 19.6–21.1 见律 R4
    kj_per_kcal: float = 4.184             # 热化学卡定义（精确值）
    incline_delta_frac: float = 0.02       # 1% 修正的**本模型常数**（⛔ 未核，见 README）
    # ⚠ 报告口径：RE 有两种真实存在的报法（每公里耗氧 / 每毫升氧跑多远）。
    #   本包采用前者（与 A2 `RE` 的 mL·kg⁻¹·m⁻¹ 同向）；后者是**被拒绝的**报法。
    re_ratio_mode: str = "vo2_over_speed"  # vo2_over_speed | speed_over_vo2

    # ---- Omega_C ----
    cs_min_trials: int = 2                 # <2 个**不同**距离 ⇒ 不可识别（律 C2）
    cs_fit_model: str = "linear_dt"        # "linear_dt" | "linear_1_over_t"（两者都尺度等变）
    # ⚠ 「只采用时长 >= T_min 的试验」—— 真实的做法（太短的试验由无氧容量主导、落在模型域外）。
    #   ⭐ 但只要 T_min 取**绝对秒数**，它就把一个绝对时间尺度塞进了流水线 ⇒ 尺度等变性失效。
    #   正确做法是把域限制写成**相对**量（或声明在缩放后重算）。本包默认不过滤（0 = 全部采用）。
    cs_min_trial_s: float = 0.0
    cs_protocol_spread_min: float = 0.05   # 判决参数：协议间 CS 相对极差 >= 5% 才叫「协议依赖」

    # ---- Omega_F ----
    fult_ceiling: float = 1.0              # FULT 上界（物理：> 1 不可能持续 2 h）
    # ⚠ 「2 h 保持不住，故对可持续比例乘一个衰减因子」—— 真实存在、本包拒绝的做法
    #   （它是输出通路里一条**未声明的第二口径**，见律 M3）
    m_fade_frac: float = 0.0
    fult_denominator_mode: str = "individual"   # "individual" | "nominal"
    fult_nominal_vo2max: float = 80.0      # 仅当 denominator_mode = "nominal" 才用得上

    # ---- 协议可操作参数（⭐ 这些是**协议输入**，必须与出处逐字一致，见 facts A11/A15/A16）----
    re_protocol_speed_kmh: float = 13.0    # Alda-Blanco 2026 逐字：treadmill ... at 13 km/h
    re_trial_min: float = 5.0              # Alda-Blanco 2026 逐字：two 5-minute trials
    re_sessions: float = 4.0               # Alda-Blanco 2026 逐字：4 treadmill sessions
    re_session_gap_d: float = 7.0          # Alda-Blanco 2026 逐字：separated by 7 days
    mlss_rise_max: float = 1.0             # Heck & Wackerhage 2024 逐字：does not increase more than 1 mmol/L
    mlss_bout_min: float = 30.0            # Heck & Wackerhage 2024 逐字：bouts of ≈ 30 min
    tt_rest_min: float = 6.0               # Billat 2001 逐字：After a rest of 6 min
    # Heck 1985 的两点（⚠ 题录级：本轮 EPMC 未取回该文逐字，见 README 未核节）
    mlss_stage_lo_min: float = 3.0
    mlss_stage_hi_min: float = 5.0
    mlss_equiv_la_lo: float = 3.50         # 3-min 级 ⇒ MLSS 当量 [La] = 3.50 mmol/L
    mlss_equiv_la_hi: float = 4.05         # 5-min 级 ⇒ MLSS 当量 [La] = 4.05 mmol/L

    # ---- 判决阈值（⭐ 本模型的判决参数，⛔ 不是文献值）----
    obla_bias_limit: float = 0.20          # |OBLA 判据 − MLSS 当量| 超过它 ⇒ 「显著高估」

    # ---- D2 剂量 ----
    downhill_ref_grade_pct: float = 15.0   # Lima 2018（PMID 29751254）的 −15%
    downhill_ref_dur_min: float = 30.0     # Lima 2018 的 30 min（摘要逐字：ran downhill on a treadmill (-15%) for 30 min）
    downhill_ref_int: float = 0.70         # ⚠ 70% VO2peak **未核** —— 摘要里没有；受试者 = 30 名**未训练男性**
    cooldown_fast_band_lo: float = 0.60    # Menzies 2010：60–100% LT 是快带
    cooldown_slow_band_hi: float = 0.40    # Menzies 2010：0–40% LT 是慢带

    # ---- ⭐ 边界策略（律 R2/C2/C3/F1/M1/M2/M3 的喂靶点）----
    # "strict" = 非法输入 ⇒ INVALID（本包立场）
    # "clamp"  = 非法输入 ⇒ 夹到最近合法值，⛔ 仍然返回一个数（真实存在、本包拒绝的写法）
    invalid_policy: str = "strict"
    clamp_eps: float = 1e-6
    clamp_cost_min: float = 120.0          # clamp 口径下跑步成本的下限

    # ---- 剂量-响应的现场覆盖 ----
    drs_override: Dict[str, Dict[str, object]] = field(default_factory=dict)


# ======================================================================
# 3. 剂量-响应（D2 的四个新课型）—— 分段线性，⛔ 不用 sigmoid
# ----------------------------------------------------------------------
# ⚠ 为什么用分段线性：sigmoid **没有真正的阈值**。而「最小有效剂量」这个说法的
#   可执行版本**就是**阈值恒等式（律 D2 断言 d<=d_min 时输出与基线**逐位相等**）。
# ======================================================================
@dataclass(frozen=True)
class DoseResponse:
    key: str
    channel: str
    dose_unit: str
    d_min: float
    d_sat: float
    e_max: float
    thr_prov: str
    thr_src: str
    sat_prov: str
    sat_src: str
    polarity: str = "+"


DOSE_RESPONSES: Dict[str, DoseResponse] = {
    "dhr_ecc": DoseResponse(
        key="dhr_ecc", channel="离心损伤（EIMD 代理）", dose_unit="AU = |坡度%| × 时长min × 强度分数",
        d_min=30.0, d_sat=600.0, e_max=0.15,
        thr_prov="PRED",
        thr_src="本模型：坡度 <3% 或极短 ⇒ 不产生可测 EIMD。⚠ **未核** —— 无一手阈值文献",
        sat_prov="PRED",
        sat_src="本模型：600 AU 以上不再加效应（⚠ 未核，只作饱和恒等式的载体）",
        polarity="+"),
    "xtr_transfer": DoseResponse(
        key="xtr_transfer", channel="跑步成绩迁移（|Hedges g| 上界）",
        dose_unit="min/week 交叉训练量",
        d_min=0.0, d_sat=300.0, e_max=0.34,
        thr_prov="LIT",
        thr_src="Menges 2026 逐字：跑步成绩 g = 0.02，95%CI (−0.62, 0.66)，p = 0.88 ⇒ 无意义差别",
        sat_prov="LIT",
        sat_src="Menges 2026 逐字：有效性证据是「>=4 周干预」的 RCT（n = 7）⇒ 剂量轴**未被扫过**，"
                "本模型的 d_sat=300 min/week 是**占位**（⛔ 未核）",
        polarity="+"),
    "tminc_cost": DoseResponse(
        key="tminc_cost", channel="RE 的坡度代价（归一化）", dose_unit="% 坡度",
        d_min=0.0, d_sat=20.0, e_max=1.0,
        thr_prov="LIT",
        thr_src="本模型：0% 坡度上爬升代价恒为 0（阈值恒等式，律 D4）。"
                "Osgnach 2025 的实测坡度点 = 10% 与 20%",
        sat_prov="LIT",
        sat_src="Osgnach 2025 实测上限 20% ⇒ 本模型把 20% 记为饱和点（⚠ 20% 以上是外推，⛔ 未核）",
        polarity="+"),
    "wucd_clear": DoseResponse(
        key="wucd_clear", channel="血乳酸清除速率（归一化）", dose_unit="缓和强度 / LT",
        d_min=0.40, d_sat=0.60, e_max=1.0,
        thr_prov="LIT",
        thr_src="Menzies 2010 逐字：清除在 60–100% LT **快于** 0–40% LT（P < 0.05）",
        sat_prov="LIT",
        sat_src="Menzies 2010 的实测上端 = 100% LT ⇒ 本模型把 0.60 记为饱和起点，"
                "⚠ 区间 [0.40, 0.60] 是**未标定的插值段**（原文只给了两个**带**，⛔ 没给拐点）",
        polarity="+"),
}


def dose_response(key: str, p: Optional[AssessmentParams] = None) -> DoseResponse:
    """取一条剂量-响应；现场覆盖（drs_override）优先。"""
    base = DOSE_RESPONSES[key]
    if p is None or not p.drs_override or key not in p.drs_override:
        return base
    ov = p.drs_override[key] or {}
    d = {f: getattr(base, f) for f in base.__dataclass_fields__}
    for k, v in ov.items():
        if k not in d:
            raise KeyError(f"drs_override[{key!r}] 的键 {k!r} 不是 DoseResponse 的字段")
        d[k] = v
    out = DoseResponse(**d)
    # ⚠ 只要求 d_min < d_sat。**允许 d_min < 0**：剂量轴可以是带符号的物理量
    #   （例如坡度），而「负值也产生代价」正是律 D4 要抓的那个错。
    if not (out.d_min < out.d_sat):
        raise ValueError(f"DoseResponse {key!r} 违反自己的不变量: 需要 d_min < d_sat，"
                         f"实得 d_min={out.d_min} d_sat={out.d_sat}")
    if out.e_max < 0.0:
        raise ValueError(f"DoseResponse {key!r} 违反自己的不变量: e_max < 0")
    return out


def dose_effect(key: str, d: float, p: Optional[AssessmentParams] = None) -> float:
    """分段线性剂量-响应 e(d)。三条恒等式（律 D1/D2/D3 的**唯一**实现）：

        e(d) = 0                                        d <= d_min
             = e_max·(d − d_min)/(d_sat − d_min)         d_min < d < d_sat
             = e_max                                     d >= d_sat
    """
    dr = dose_response(key, p)
    if d <= dr.d_min:
        return 0.0
    if d >= dr.d_sat:
        return dr.e_max
    return dr.e_max * (d - dr.d_min) / (dr.d_sat - dr.d_min)


def downhill_dose(grade_pct: float, dur_min: float, int_frac: float) -> float:
    """DHR 剂量（AU）= |坡度%| × 时长min × 强度分数。⭐ 锚点：Lima **2018** 的 (−15%, 30 min, 0.70)。

    ⚠ 强度的那个 0.70 **未核**（摘要只给了坡度与时长）；「未训练男性」也不是本包的目标人群。
    """
    return abs(grade_pct) * dur_min * int_frac


def xtr_dose(t_min: float, n_week: float, i_frac: float) -> float:
    """XTR 剂量（min/week）= 单次时长 × 周次数 × 强度分数（⚠ 强度口径未统一 ⇒ 只作**相对**量）。"""
    return t_min * n_week * i_frac


def treadmill_incline_dose(grade_pct: float) -> float:
    """TM_INC 剂量 = 坡度%（⭐ 器械化 ⇒ 速度与坡度**解耦**，故速度不在这条剂量轴上）。"""
    return grade_pct


def cooldown_dose(int_frac_of_lt: float) -> float:
    """WUCD 的缓和剂量 = 强度 ÷ LT（Menzies 2010 的剂量轴）。"""
    return int_frac_of_lt


# ======================================================================
# 4. 六个算子
# ======================================================================
@dataclass
class OpTrace:
    op: str
    inputs: Dict[str, object]
    outputs: Dict[str, object]
    status: str            # OK / INVALID / UNCONFIRMED
    note: str = ""


INVALID = "INVALID"
UNCONFIRMED = "UNCONFIRMED"
OK = "OK"


def _f(x) -> str:
    if x is None:
        return "None"
    if isinstance(x, float):
        return f"{x:.6g}"
    return str(x)


def _clamping(p: AssessmentParams) -> bool:
    return p.invalid_policy == "clamp"


# ---- Omega_V : VO2max 判定 ----------------------------------------------
def op_vo2max(protocol_key: str, vo2_peak: float, vo2_verify: Optional[float] = None,
              p: Optional[AssessmentParams] = None, rer: Optional[float] = None,
              rpe: Optional[float] = None, verify_int: Optional[float] = None) -> OpTrace:
    """Omega_V : (协议, 峰值摄氧量, 验证相摄氧量) -> 判定的 VO2max | UNCONFIRMED

    律 V1 单调  ：确认后 VO2max 随 vo2_peak 单调不减。
    律 V2 上界  ：返回值**不许超过**两次测试里测到过的最大值（⛔ 不外推）。
    律 V3 确认  ：无验证相 ⇒ UNCONFIRMED（⛔ 不是返回 VO2peak）。
    律 V4 二级判据不足：只有 RER/RPE ⇒ 本包**仍** UNCONFIRMED（Costa 2024 逐字：二级判据系统性低估）。
    律 V5 跌幅  ：验证相跌幅超过 verify_drop_max ⇒ UNCONFIRMED。

    ⚠ `verify_int`（验证相强度，占峰值功率/速度的比例）是**算子参数**，⛔ 不是一个模型常数：
      它由协议决定（本包 `vo2max_verify` 协议记录 0.85），且**太轻的验证相到不了 VO2max**。
    """
    p = p or AssessmentParams()
    if protocol_key not in PROTOCOL_BY_KEY:
        raise KeyError(f"op_vo2max: 未知协议 {protocol_key!r}")
    ins = {"protocol": protocol_key, "vo2_peak": vo2_peak, "vo2_verify": vo2_verify,
           "rer": rer, "rpe": rpe, "verify_int": verify_int}
    if verify_int is not None and verify_int < VERIFY_INT_MIN:
        return OpTrace("Omega_V", ins, {"vo2max": None}, UNCONFIRMED,
                       f"验证相强度 {_f(verify_int)} < {VERIFY_INT_MIN} —— "
                       "太轻的验证相到不了 VO2max（它测的是一个次最大稳态）")
    if vo2_peak is None or vo2_peak <= 0:
        if _clamping(p):
            vo2_peak = p.clamp_eps
        else:
            return OpTrace("Omega_V", ins, {"vo2max": None}, INVALID, "vo2_peak <= 0")
    seco_used = (rer is not None or rpe is not None)
    seco_met = bool((rer is not None and rer >= p.rer_confirm_min)
                    or (rpe is not None and rpe >= p.rpe_confirm_min))
    if vo2_verify is None:
        if p.verify_required <= 0.0:
            return OpTrace("Omega_V", ins, {"vo2max": vo2_peak}, OK,
                           "verify_required=0：无验证相也直接采用峰值（⚠ 本包默认拒绝）")
        if seco_used and p.secondary_ok > 0.0 and seco_met:
            return OpTrace("Omega_V", ins, {"vo2max": vo2_peak}, OK,
                           "secondary_ok=1 且二级判据达标：用峰值替代（⚠ 本包默认拒绝）")
        note = "无验证相"
        if seco_used and p.secondary_ok <= 0.0:
            note += "；只有二级判据（RER/RPE），Costa 2024 ⇒ 二级判据系统性低估 ⇒ 不确认"
        return OpTrace("Omega_V", ins, {"vo2max": None}, UNCONFIRMED, note)
    if vo2_verify < (1.0 - p.verify_drop_max) * vo2_peak:
        if p.vo2_reach_correction_frac > 0.0:
            return OpTrace("Omega_V", ins,
                           {"vo2max": vo2_peak * (1.0 + p.vo2_reach_correction_frac),
                            "corrected": True}, OK,
                           f"reach_correction={_f(p.vo2_reach_correction_frac)}：向上修正（⚠ 本包拒绝）")
        return OpTrace("Omega_V", ins, {"vo2max": None}, UNCONFIRMED,
                       f"验证相 {_f(vo2_verify)} < (1-{_f(p.verify_drop_max)})×{_f(vo2_peak)}")
    vo2max = min(vo2_peak, vo2_verify)      # 律 V2：⛔ 不许向上外推
    return OpTrace("Omega_V", ins, {"vo2max": vo2max, "vo2_verify": vo2_verify}, OK,
                   "验证相通过 ⇒ 取 min(峰值, 验证相)")


# ---- Omega_L : 阈值速度 -------------------------------------------------
def reference_lactate_curve(p: Optional[AssessmentParams] = None
                            ) -> List[Tuple[float, float]]:
    """本包参考乳酸曲线（本模型常数，⛔ 不是某个受试者的数据）。

    La(v) = base + amp × exp(curvature × (v − v0)/tau)，v ∈ [v_lo, v_hi] 步长 dv。
    ⚠ `curvature` 是**形状参数**：curvature → 0 时曲线近直线 ⇒ Dmax **不可识别**
      （这正是律 L3 的喂靶点）。
    """
    p = p or AssessmentParams()
    out: List[Tuple[float, float]] = []
    v = p.lt_curve_v_lo
    while v <= p.lt_curve_v_hi + 1e-9:
        x = (v - p.lt_curve_v0) / p.lt_curve_tau
        c = p.lt_curve_curvature
        if c > 0:
            la = p.lt_curve_base + p.lt_curve_amp * math.exp(c * x)
        else:
            la = p.lt_curve_base + p.lt_curve_amp * (1.0 + x)
        out.append((v, la))
        v += p.lt_curve_dv
    return out


def _interp_speed_at_la(curve: Sequence[Tuple[float, float]], target: float) -> Optional[float]:
    """在曲线上插值出 [La] == target 的速度。跨越失败 ⇒ None（⛔ 不外推）。"""
    for (v0, l0), (v1, l1) in zip(curve, curve[1:]):
        if l1 != l0 and (l0 - target) * (l1 - target) <= 0.0:
            return v0 + (v1 - v0) * (target - l0) / (l1 - l0)
    return None


def _la_at_speed(curve: Sequence[Tuple[float, float]], v: float) -> Optional[float]:
    for (v0, l0), (v1, l1) in zip(curve, curve[1:]):
        if v0 <= v <= v1 and v1 != v0:
            return l0 + (l1 - l0) * (v - v0) / (v1 - v0)
    return None


def _dmax_speed(curve: Sequence[Tuple[float, float]], p: AssessmentParams
                ) -> Tuple[Optional[float], float]:
    """Dmax：到首末两点连成的弦的**垂直距离最大**的点（Cheng 1992）。

    返回 (速度, 相对垂距)。⚠ **曲线近直线 ⇒ Dmax 不可识别** ⇒ 返回 (None, 相对垂距)。
    判据是**相对**的（最大垂距 / 弦长），因为两个坐标轴单位不同（m/min 与 mmol/L），
    绝对垂距没有意义。
    """
    if len(curve) < 3:
        return None, 0.0
    (v0, l0), (v1, l1) = curve[0], curve[-1]
    dv, dl = v1 - v0, l1 - l0
    norm = math.hypot(dv, dl)
    if norm == 0.0:
        return None, 0.0
    best_v, best_d = None, -1.0
    for v, la in curve:
        d = abs(dl * (v - v0) - dv * (la - l0)) / norm
        if d > best_d:
            best_d, best_v = d, v
    rel = best_d / norm
    if rel < p.lt_dmax_degeneracy_frac:
        return None, rel          # ⛔ 不许默默返回第一个点
    return best_v, rel


def op_lt(protocol_key: str, curve: Optional[Sequence[Tuple[float, float]]] = None,
          p: Optional[AssessmentParams] = None, crit_lt1: str = "base+0.4",
          crit_lt2: str = "obla_4.0") -> OpTrace:
    """Omega_L : (协议, 乳酸曲线) -> {LT1_spd, LT2_spd, La@LT2, OBLA 与 Dmax 两候选}

    律 L1 序关系：LT1_spd < LT2_spd **严格**（破坏 ⇒ INVALID，⛔ 不许静默交换）。
    律 L2 单调  ：判据越严（目标 [La] 越高）⇒ 插值速度不减。
    律 L3 判据不是自由参数：同一曲线上 OBLA-4.0 与 Dmax 必须给出**不同**速度；
              曲线退化 ⇒ Dmax **不可识别** ⇒ INVALID（⛔ 不许默默取第一个点）。
    """
    p = p or AssessmentParams()
    if protocol_key not in PROTOCOL_BY_KEY:
        raise KeyError(f"op_lt: 未知协议 {protocol_key!r}")
    curve = list(curve) if curve is not None else reference_lactate_curve(p)
    ins = {"protocol": protocol_key, "crit_lt1": crit_lt1, "crit_lt2": crit_lt2,
           "n_points": len(curve)}
    if len(curve) < 2:
        return OpTrace("Omega_L", ins, {}, INVALID, "曲线点数 < 2")
    base_la = curve[0][1]

    if crit_lt1 not in ("base+0.4", "base+1.0", "fixed_2.0"):
        return OpTrace("Omega_L", ins, {}, INVALID, f"未知 crit_LT1={crit_lt1!r}")
    tgt1 = {"base+0.4": base_la + p.lt_base_rise_lo,
            "base+1.0": base_la + p.lt_base_rise_hi,
            "fixed_2.0": 2.0}[crit_lt1]
    v_lt1 = _interp_speed_at_la(curve, tgt1)
    v_obla = _interp_speed_at_la(curve, p.obla_level)
    v_dmax, dmax_rel = _dmax_speed(curve, p)

    if v_lt1 is None or v_obla is None or v_dmax is None:
        return OpTrace("Omega_L", ins,
                       {"LT1_spd": v_lt1, "LT2_spd": None, "v_obla": v_obla,
                        "v_dmax": v_dmax, "dmax_rel_dist": dmax_rel},
                       INVALID,
                       "不可识别：曲线未跨越判据点，或 Dmax 的垂距/弦长 "
                       f"{_f(dmax_rel)} < {_f(p.lt_dmax_degeneracy_frac)}")
    if crit_lt2 == "obla_4.0":
        v_lt2, la_lt2 = v_obla, p.obla_level
    elif crit_lt2 == "dmax":
        v_lt2, la_lt2 = v_dmax, _la_at_speed(curve, v_dmax)
    else:
        return OpTrace("Omega_L", ins, {}, INVALID, f"未知 crit_LT2={crit_lt2!r}")

    gap = abs(v_obla - v_dmax)
    if v_lt2 <= v_lt1:
        return OpTrace("Omega_L", ins, {"LT1_spd": v_lt1, "LT2_spd": v_lt2}, INVALID,
                       f"LT2 ({_f(v_lt2)}) <= LT1 ({_f(v_lt1)}) ⇒ 序关系被破坏")
    return OpTrace("Omega_L", ins,
                   {"LT1_spd": v_lt1, "LT2_spd": v_lt2, "La_at_LT2": la_lt2,
                    "v_obla": v_obla, "v_dmax": v_dmax, "criterion_gap": gap,
                    "dmax_rel_dist": dmax_rel},
                   OK, f"判据 {crit_lt2}；OBLA/Dmax 间距 {_f(gap)} m/min")


def op_lt_stage_dur(p: Optional[AssessmentParams] = None, stage_dur_min: float = 4.0,
                    curve: Optional[Sequence[Tuple[float, float]]] = None) -> Optional[float]:
    """律 L4：给定级时长，返回 v@4 mmol/L（相对参考级时长的**方向性**修正）。

    ⚠ 只断言**方向**（严格单调不增）。幅度 `stage_dur_sensitivity` **未标定** ——
    见 README「未核」节。⛔ 不许把这条曲线当成一个可用的换算表。
    """
    p = p or AssessmentParams()
    curve = list(curve) if curve is not None else reference_lactate_curve(p)
    v = _interp_speed_at_la(curve, p.obla_level)
    if v is None:
        return None
    return v * (1.0 - p.stage_dur_sensitivity * (stage_dur_min - p.stage_dur_ref_min))


# ---- Omega_R : 跑步经济性 -----------------------------------------------
def op_re(protocol_key: str, vo2_ss: float, speed_m_min: float,
          incline_pct: float = 0.0, policy: str = "zero",
          p: Optional[AssessmentParams] = None) -> OpTrace:
    """Omega_R : (协议, 稳态摄氧量, 速度, 坡度策略) -> RE [mL·kg^-1·km^-1]

    律 R1 单调    ：固定速度下 RE 随 vo2_ss 严格增；固定 vo2_ss 下 RE 随速度严格减。
    律 R2 边界    ：vo2_ss <= 0 或 speed <= 0 ⇒ INVALID（⛔ 不返回一个数）。
    律 R3 策略可见：结果**必须**带 policy，且换策略必须改数（Bottura 2026：1% 非普适）。
    律 R4 单位恒等：mL/kg/km ↔ kcal/kg/km 的换算必须落在能量当量给出的**带**内。
    """
    p = p or AssessmentParams()
    if protocol_key not in PROTOCOL_BY_KEY:
        raise KeyError(f"op_re: 未知协议 {protocol_key!r}")
    ins = {"protocol": protocol_key, "vo2_ss": vo2_ss, "speed_m_min": speed_m_min,
           "incline_pct": incline_pct, "policy": policy}
    if vo2_ss is None or vo2_ss <= 0.0 or speed_m_min is None or speed_m_min <= 0.0:
        if _clamping(p):
            vo2_ss = max(vo2_ss or 0.0, p.clamp_eps)
            speed_m_min = max(speed_m_min or 0.0, p.clamp_eps)
        else:
            return OpTrace("Omega_R", ins, {"RE": None}, INVALID, "vo2_ss<=0 或 speed<=0")
    re_raw = vo2_ss / speed_m_min * 1000.0            # mL/kg/km
    if p.re_ratio_mode == "speed_over_vo2":
        # ⚠ 另一种真实存在的报法（「每毫升氧跑多远」）。本包**拒绝**：
        #   它使「成本」随摄氧量**下降** ⇒ 与 RE 的物理含义反向。
        re_raw = speed_m_min / vo2_ss * 1000.0
    elif p.re_ratio_mode != "vo2_over_speed":
        return OpTrace("Omega_R", ins, {"RE": None}, INVALID,
                       f"未知 re_ratio_mode={p.re_ratio_mode!r}")
    if policy == "zero":
        re_out = re_raw
        note = "0% 口径（未做坡度修正）"
    elif policy == "one_pct":
        re_out = re_raw * (1.0 + p.incline_delta_frac)
        note = "1% 口径修正（⚠ delta 是**本模型常数**，⛔ 未核）"
    elif policy == "individualized":
        re_out = re_raw * (1.0 + p.incline_delta_frac * (incline_pct / 1.0))
        note = "个体化口径：修正量随实际坡度线性"
    else:
        return OpTrace("Omega_R", ins, {"RE": None}, INVALID, f"未知 policy={policy!r}")
    return OpTrace("Omega_R", ins, {"RE": re_out, "RE_raw": re_raw, "policy": policy,
                                    "speed_m_min": speed_m_min,
                                    "incline_pct": incline_pct}, OK, note)


def re_kcal_to_ml(kcal_per_kg_km: float, p: Optional[AssessmentParams] = None
                  ) -> Tuple[float, float, float]:
    """单位换算恒等式（律 R4）：kcal/kg/km -> mL/kg/km。

        VO2[mL·kg^-1·km^-1] = kcal × kj_per_kcal / kj_per_l_o2 × 1000

    返回 (中心值, 上限, 下限)。区间由**能量当量**的实测范围 19.6–21.1 kJ/L O2 给出 ——
    ⚠ 该范围是**未核**的（见 README），它只用来给这条恒等式一个**带宽**。
    """
    p = p or AssessmentParams()
    def at(kj_l: float) -> float:
        return kcal_per_kg_km * p.kj_per_kcal / kj_l * 1000.0
    # ⚠ 能量当量**越小** ⇒ 每升氧给的能越少 ⇒ 达到同一 kcal 需要**更多**氧 ⇒ 值更大。
    #   （第一版把上下界写反了 ⇒ 基线自检当场红。这正是这套负控要拦的那类错。）
    return at(p.kj_per_l_o2), at(O2_EQ_LO), at(O2_EQ_HI)


# ---- Omega_C : 临界速度 -------------------------------------------------
def _fit_cs(ts: Sequence[float], ds: Sequence[float], model: str
            ) -> Tuple[Optional[float], Optional[float]]:
    """返回 (CS [m/s], D' [m])。

    model:
      linear_dt       : d = CS·t + D'          —— 尺度**等变**（时间 ×f ⇒ CS ÷f）
      linear_1_over_t : v = CS + D'/t          —— ⚠ 实测也是尺度**等变**的（见律 C1 的实测记录）：
                        时间 ×f ⇒ v ÷f、1/t ÷f ⇒ CS ÷f。⭐ 我原先以为「换口径就不等变」是**错的** ——
                        `hyperbolic_3p` 同样精确等变（三者相对误差 ~1e-16）。故本包**删掉**了那条伪喂靶。
                        ⇒ 真正的喂靶必须引入一个**绝对尺度**（见律 C1：cs_min_trial_s）。
    """
    n = len(ts)
    if model == "linear_dt":
        mt = sum(ts) / n
        md = sum(ds) / n
        sxt = sum((t - mt) * (d - md) for t, d in zip(ts, ds))
        stt = sum((t - mt) ** 2 for t in ts)
        if stt == 0.0:
            return None, None
        slope = sxt / stt
        return slope, md - slope * mt
    if model == "linear_1_over_t":
        # v = CS + D' / t  ⇒ 对 (1/t, v) 线性回归
        xs = [1.0 / t for t in ts]
        ys = [d / t for d, t in zip(ds, ts)]
        mx = sum(xs) / n
        my = sum(ys) / n
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx == 0.0:
            return None, None
        dprime = sxy / sxx
        return my - dprime * mx, dprime
    raise KeyError(f"未知 cs_fit_model={model!r}")


def op_cs(protocol_key: str, trials: Sequence[Tuple[float, float]],
          p: Optional[AssessmentParams] = None) -> OpTrace:
    """Omega_C : (协议, [(距离 m, 时间 s)]) -> {CS m/min, D'} | INVALID

    律 C1 尺度等变：**线性 d-t** 口径下，全部时间 ×f ⇒ CS 严格 ÷f（**精确**性质）。
               ⚠ 换成 v-1/t 口径**不再成立**（律 C1 的喂靶）：这两个口径不是同一个量的缩放。
    律 C2 边界  ：不同距离 < cs_min_trials ⇒ INVALID（⛔ 不返回一个数）。
    律 C3 序关系：0 < CS < min(各次试验速度)；退化设计必须 INVALID。
    """
    p = p or AssessmentParams()
    if protocol_key not in PROTOCOL_BY_KEY:
        raise KeyError(f"op_cs: 未知协议 {protocol_key!r}")
    ins = {"protocol": protocol_key, "n_trials": len(trials),
           "dists": [d for d, _ in trials], "cs_fit_model": p.cs_fit_model}
    clamp = _clamping(p)
    n_distinct = len({round(d, 6) for d, _ in trials})
    if len(trials) < 2 or n_distinct < p.cs_min_trials:
        if not clamp:
            return OpTrace("Omega_C", ins, {"CS": None, "D_prime": None}, INVALID,
                           f"试验数 {len(trials)}（不同距离 {n_distinct}）不足 "
                           f"{p.cs_min_trials} ⇒ CS 不可识别")
    ts = [t for _, t in trials]
    ds = [d for d, _ in trials]
    if p.cs_min_trial_s > 0.0:                      # ⚠ 绝对时间阈 ⇒ 等变性的喂靶点（律 C1）
        keep = [(d, t) for d, t in zip(ds, ts) if t >= p.cs_min_trial_s]
        if len(keep) < p.cs_min_trials:
            if not clamp:
                return OpTrace("Omega_C", ins, {"CS": None, "D_prime": None}, INVALID,
                               f"时长 >= {_f(p.cs_min_trial_s)} s 的试验只剩 {len(keep)} 次 "
                               f"< {p.cs_min_trials} ⇒ CS 不可识别")
        ds = [d for d, _ in keep]
        ts = [t for _, t in keep]
    if any(t <= 0 for t in ts):
        if not clamp:
            return OpTrace("Omega_C", ins, {"CS": None, "D_prime": None}, INVALID, "存在 t <= 0")
        ts = [max(t, p.clamp_eps) for t in ts]
    slope, inter = _fit_cs(ts, ds, p.cs_fit_model)
    if slope is None:
        if not clamp:
            return OpTrace("Omega_C", ins, {"CS": None, "D_prime": None}, INVALID,
                           "设计退化，拟合不可解")
        slope, inter = p.clamp_eps, sum(ds) / len(ds)
    cs_m_min = slope * 60.0
    v_min = min(d / t for d, t in zip(ds, ts)) * 60.0
    if not (0.0 < cs_m_min < v_min):
        if not clamp:
            return OpTrace("Omega_C", ins, {"CS": cs_m_min, "D_prime": inter}, INVALID,
                           f"CS {_f(cs_m_min)} 不在 (0, min(试验速度)={_f(v_min)}) 内（律 C3）")
    return OpTrace("Omega_C", ins, {"CS": cs_m_min, "D_prime": inter,
                                    "slope_m_s": slope, "v_min_trial": v_min}, OK,
                   f"{len(trials)} 次试验；口径 {p.cs_fit_model}")


# ---- Omega_F : 分数利用 -------------------------------------------------
def op_fult(vo2max: float, sustainable_vo2: float,
            p: Optional[AssessmentParams] = None) -> OpTrace:
    """Omega_F : (VO2max, 可持续摄氧量) -> FULT

    律 F1 边界上界：FULT <= fult_ceiling(=1)。超过 ⇒ INVALID（⛔ 不许 clamp 成一个数）。
    律 F2 单调    ：固定可持续摄氧量时，FULT 随 VO2max 严格减。
    律 F3 锚点纪律：本算子**不**内置「MMSS ≈ 90–94%」这个带 —— 那是**对照值**（facts 里比），
                 ⛔ 不是本算子的定义（否则就是循环论证）。
    """
    p = p or AssessmentParams()
    ins = {"vo2max": vo2max, "sustainable_vo2": sustainable_vo2,
           "denominator_mode": p.fult_denominator_mode}
    if vo2max is None or vo2max <= 0 or sustainable_vo2 is None or sustainable_vo2 <= 0:
        return OpTrace("Omega_F", ins, {"FULT": None}, INVALID, "输入 <= 0")
    denom = vo2max if p.fult_denominator_mode == "individual" else p.fult_nominal_vo2max
    f = sustainable_vo2 / denom
    if f > p.fult_ceiling:
        if _clamping(p):
            return OpTrace("Omega_F", ins, {"FULT": p.fult_ceiling, "clamped": True}, OK,
                           "clamp 口径：夹到 fult_ceiling（⚠ 本包默认拒绝）")
        return OpTrace("Omega_F", ins, {"FULT": None, "FULT_attempted": f}, INVALID,
                       f"FULT {_f(f)} > {_f(p.fult_ceiling)} ⇒ 物理不可实现")
    return OpTrace("Omega_F", ins, {"FULT": f}, OK, "")


# ---- Omega_M : 三因子马拉松时间（Joyner 1991）--------------------------
def op_marathon_time(vo2max: float, fult: float, cost_ml_kg_km: float,
                     p: Optional[AssessmentParams] = None) -> OpTrace:
    """Omega_M : (VO2max, FULT, 成本) -> 秒（Joyner 1991 的三因子模型）

    实现（一行，无自由参数）：
        v[m/min] = VO2max[mL/kg/min] × FULT ÷ (cost[mL/kg/km] / 1000)
        t[s]     = marathon_m ÷ v × 60

    律 M1 单调：t 随 VO2max 严格减、随 FULT 严格减、随 cost 严格增。
    律 M2 边界：三个输入任一 <= 0 ⇒ INVALID。
    律 M3 恒等：v 与 VO2max×FULT÷cost_used×1000 逐位相等（⛔ 不许另有一套口径）。
    """
    p = p or AssessmentParams()
    ins = {"vo2max": vo2max, "fult": fult, "cost_ml_kg_km": cost_ml_kg_km,
           "m_fade_frac": p.m_fade_frac}
    if None in (vo2max, fult, cost_ml_kg_km) or min(vo2max, fult, cost_ml_kg_km) <= 0.0:
        if not _clamping(p):
            return OpTrace("Omega_M", ins, {"t_s": None, "v_m_min": None}, INVALID,
                           "存在 <= 0 的输入")
        # ⚠ clamp 口径的**完整**语义：把**每个**非法输入都夹到最近合法值，并**返回一个数**。
        #   （只在成本上夹、却让 vo2max 依旧触发 v<=0 复判，是「半个 clamp」——
        #    它看起来在做替换，实际仍在拒绝 ⇒ 律 M2 会因此变成一条打不红的断言。）
        vo2max = max(float(vo2max or 0.0), p.clamp_eps)
        fult = max(float(fult or 0.0), p.clamp_eps)
        cost_ml_kg_km = max(float(cost_ml_kg_km or 0.0), p.clamp_eps)
    if p.cost_mode == "nominal":
        cost_used = p.cost_nominal           # ⚠ 被拒绝的口径：所有人同一个成本
    elif p.cost_mode == "individual":
        cost_used = max(cost_ml_kg_km, p.clamp_cost_min)
    else:
        return OpTrace("Omega_M", ins, {"t_s": None, "v_m_min": None}, INVALID,
                       f"未知 cost_mode={p.cost_mode!r}")
    if p.cost_unit_mode == "per_km":
        v = vo2max * fult / (cost_used / 1000.0)
    elif p.cost_unit_mode == "per_min":
        v = vo2max * fult / cost_used       # ⚠ 把「单位距离成本」当成「单位时间成本」
    else:
        return OpTrace("Omega_M", ins, {"t_s": None, "v_m_min": None}, INVALID,
                       f"未知 cost_unit_mode={p.cost_unit_mode!r}")
    if v <= 0.0:
        return OpTrace("Omega_M", ins, {"t_s": None, "v_m_min": None}, INVALID, "v <= 0")
    t = p.marathon_m / v * 60.0
    # ⚠ 疲劳衰减**只作用于后半程**（这是它的本义：后半跑不动）。故总时间 = 前半 + 后半，
    #   后半 = 前半 / (1 − fade) ⇒ t_total = 2·t_half/(1−fade) 的写法会把 fade 混进均速，
    #   那不是「后半更慢」而是「全程更慢」—— 二者对「分段」的预测方向相反。
    half_t, half_gap = _half_split(t, p.m_fade_frac)
    return OpTrace("Omega_M", ins, {"t_s": t, "v_m_min": v, "cost_used": cost_used,
                                    "vo2max_used": vo2max, "fult_used": fult,
                                    "fade_used": p.m_fade_frac,
                                    "half_gap_s": half_gap, "half_s": half_t}, OK, "")


def _half_split(t_total: float, fade: float) -> Tuple[float, float]:
    """把总时间按「后半慢 fade 比例」分半：前半 = t/2·(1−fade/2)·... 用精确解。

    t1 + t2 = t, t2 = t1/(1−fade)  ⇒  t1 = t(1−fade)/(2−fade), t2 = t/(2−fade)
    返回 (前半 t1, Δ = t2 − t1)。Δ > 0 ⇒ **正分段**（后半更慢）。
    """
    t1 = t_total * (1.0 - fade) / (2.0 - fade)
    t2 = t_total / (2.0 - fade)
    return t1, t2 - t1


def hms(t_s: Optional[float]) -> str:
    if t_s is None:
        return "None"
    t = int(round(t_s))
    return f"{t // 3600}:{(t % 3600) // 60:02d}:{t % 60:02d}"


# ======================================================================
# 5b. 参数分类 —— ⭐ 覆盖闸的**尺子**（准则 06/10：闸必须先证明自己会红）
# ----------------------------------------------------------------------
# ⚠ 为什么需要分类，而不是「喂遍所有常数」：
#   一个**自由选择**（choice）取错值 ⇒ 结果错，**必须**可证伪；
#   一个**定义/物理常数**（const）不是「可以取错」的东西 —— 它只可能被**实现错**，
#   而那由算子律来抓（例如 R4 抓 kcal→kJ 的实现错）。
#   把两者混在一张「未覆盖旋钮」表里，会让「覆盖闸」看起来严、实际把**定义错**放过去。
# ⭐ 覆盖闸因此断言：① PARAM_CLASS 必须覆盖**每一个**参数（否则 rc=2，⛔ 不许漏报）；
#   ② 每一个 `choice` 参数都必须被 ≥1 个具名坏输入动过（否则 rc=2）；
#   ③ `const`/`protocol` 里未被动的**逐条打印出来**（rc 不因此变红，但可见）。
PARAM_CLASS: Dict[str, str] = {
    # ---- choice：本包/测试者的**自由选择**，取错就错 ----
    "vo2max_ref_ml_kg_min": "choice", "fult_ref": "choice", "cost_ref_ml_kg_km": "choice",
    "cost_mode": "choice", "cost_nominal": "choice", "cost_unit_mode": "choice",
    "verify_drop_max": "choice", "verify_required": "choice",
    "secondary_ok": "choice", "rer_confirm_min": "choice", "rpe_confirm_min": "choice",
    "vo2_reach_correction_frac": "choice",
    "lt_base_rise_lo": "choice", "lt_base_rise_hi": "choice", "obla_level": "choice",
    "stage_dur_ref_min": "choice", "stage_dur_sensitivity": "choice",
    "lt_dmax_degeneracy_frac": "choice",
    "kj_per_l_o2": "choice", "incline_delta_frac": "choice", "re_ratio_mode": "choice",
    "cs_min_trials": "choice", "cs_fit_model": "choice", "cs_min_trial_s": "choice",
    "cs_protocol_spread_min": "choice",
    "fult_ceiling": "choice", "fult_denominator_mode": "choice", "fult_nominal_vo2max": "choice",
    "m_fade_frac": "choice",
    "re_protocol_speed_kmh": "choice", "re_trial_min": "choice",
    "mlss_rise_max": "choice", "mlss_bout_min": "choice", "tt_rest_min": "choice",
    "obla_bias_limit": "choice",
    "downhill_ref_grade_pct": "choice", "downhill_ref_dur_min": "choice",
    "downhill_ref_int": "choice",
    "cooldown_fast_band_lo": "choice", "cooldown_slow_band_hi": "choice",
    "invalid_policy": "choice", "clamp_eps": "choice", "clamp_cost_min": "choice",
    # ---- const：定义 / 物理常数（⚠ 它们只可能被**实现错**，由算子律抓）----
    "marathon_m": "const", "marathon_wr_s": "const",
    "kj_per_kcal": "const",
    # ---- protocol：协议几何（曲线采样点等）----
    "lt_curve_base": "protocol", "lt_curve_amp": "protocol", "lt_curve_v0": "protocol",
    "lt_curve_tau": "protocol", "lt_curve_curvature": "protocol",
    "lt_curve_v_lo": "protocol", "lt_curve_v_hi": "protocol", "lt_curve_dv": "protocol",
    "re_sessions": "protocol", "re_session_gap_d": "protocol",
    "mlss_stage_lo_min": "protocol", "mlss_stage_hi_min": "protocol",
    "mlss_equiv_la_lo": "protocol", "mlss_equiv_la_hi": "protocol",
    "drs_override": "protocol",
}


def param_class_audit() -> Tuple[List[str], List[str]]:
    """返回 (未被 PARAM_CLASS 覆盖的参数, 分类表里有但不存在的键)。

    ⚠ 两侧都要查：只查一侧时，「我漏了一个参数」与「我多写了一个不存在的键」
    会互相掩盖（前者让闸变宽，后者让它看起来严）。
    """
    actual = set(AssessmentParams.__dataclass_fields__)
    declared = set(PARAM_CLASS)
    return sorted(actual - declared), sorted(declared - actual)


# ======================================================================
# 5. 算子律 —— 27 条断言，逐条配一个**具名坏样本**
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


def _close(a: float, b: float, tol: float = 1e-9) -> bool:
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def _ref_trials() -> List[Tuple[float, float]]:
    """参考试验集（本包自建，⛔ 不是某个受试者的数据）：
    1200 m / 2400 m / 3600 m，速度递减 ⇒ 设计 CS ≈ 232 m·min^-1（≈ 13.9 km·h^-1）。"""
    return [(1200.0, 240.0), (2400.0, 540.0), (3600.0, 860.0)]


def _degraded_trials() -> List[Tuple[float, float]]:
    """退化设计：**两个相同距离** ⇒ CS 不可识别（律 C2 的喂靶输入）。"""
    return [(1200.0, 240.0), (1200.0, 240.0)]


def _degenerate_lt_params() -> AssessmentParams:
    """近直线乳酸曲线（律 L3 的喂靶输入）。"""
    return AssessmentParams(lt_curve_curvature=0.02, lt_curve_base=3.0, lt_curve_amp=1.0)


def check_operator_laws(p: Optional[AssessmentParams] = None) -> List[LawResult]:
    """跑**全部**算子律。每条律的「喂坏样本会红」由 `check_law_feed` 单独证明。"""
    p = p or AssessmentParams()
    L: List[LawResult] = []

    # ---- Omega_V ----
    a = op_vo2max("vo2max_ramp", 70.0, 68.0, p)
    b = op_vo2max("vo2max_ramp", 75.0, 73.0, p)
    L.append(LawResult(
        "V1 单调：确认后 VO2max 随峰值摄氧量单调不减",
        a.status == OK and b.status == OK and b.outputs["vo2max"] >= a.outputs["vo2max"],
        f"peak 70->{_f(a.outputs['vo2max'])} ; peak 75->{_f(b.outputs['vo2max'])}"))
    c = op_vo2max("vo2max_ramp", 70.0, 68.0, p)
    L.append(LawResult(
        "V2 上界：VO2max 不许超过两次测试里测到过的最大值",
        c.status == OK and c.outputs["vo2max"] <= 70.0 + 1e-12,
        f"min(70,68)={_f(c.outputs['vo2max'])} <= 70"))
    d = op_vo2max("vo2max_ramp", 70.0, None, p)
    L.append(LawResult(
        "V3 确认边界：无验证相 ⇒ UNCONFIRMED（⛔ 不返回 VO2peak）",
        d.status == UNCONFIRMED and d.outputs["vo2max"] is None,
        f"status={d.status} vo2max={d.outputs['vo2max']}"))
    e = op_vo2max("vo2max_ramp", 70.0, None, p, rer=1.15, rpe=19.0)
    L.append(LawResult(
        "V4 二级判据不足：只有 RER/RPE ⇒ 本包仍 UNCONFIRMED（Costa 2024 逐字）",
        e.status == UNCONFIRMED and e.outputs["vo2max"] is None,
        f"status={e.status} note={e.note}"))
    g = op_vo2max("vo2max_ramp", 70.0, 66.0, p)   # 跌幅 5.7% > 3%
    L.append(LawResult(
        "V5 验证相跌幅超限 ⇒ UNCONFIRMED（⛔ 不是取两者最大值）",
        g.status == UNCONFIRMED,
        f"verify=66 相对 70 跌 {_f(100*(1-66/70))}% > {_f(100*p.verify_drop_max)}%"))

    # ---- Omega_L ----
    lt = op_lt("lt_obla", None, p)
    L.append(LawResult(
        "L1 序关系：LT1_spd < LT2_spd 严格",
        lt.status == OK and lt.outputs["LT1_spd"] < lt.outputs["LT2_spd"],
        f"LT1={_f(lt.outputs.get('LT1_spd'))} < LT2={_f(lt.outputs.get('LT2_spd'))}"))
    lo = op_lt("lt_obla", None, p, crit_lt1="base+1.0")
    L.append(LawResult(
        "L2 单调：判据越严（目标 [La] 越高）⇒ 插值速度不减",
        lo.status == OK and lt.status == OK
        and lo.outputs["LT1_spd"] >= lt.outputs["LT1_spd"],
        f"crit=base+0.4 -> {_f(lt.outputs.get('LT1_spd'))} ; "
        f"base+1.0 -> {_f(lo.outputs.get('LT1_spd'))}"))
    L.append(LawResult(
        "L3 判据不是自由参数：同一曲线上 OBLA 与 Dmax 必须给出不同速度；"
        "曲线退化 ⇒ Dmax 不可识别 ⇒ INVALID",
        lt.status == OK and lt.outputs["criterion_gap"] > 0.0
        and op_lt("lt_obla", None, _degenerate_lt_params()).status == INVALID,
        f"v_obla={_f(lt.outputs.get('v_obla'))} v_dmax={_f(lt.outputs.get('v_dmax'))} "
        f"gap={_f(lt.outputs.get('criterion_gap'))} m/min ; "
        f"近直线曲线 -> {op_lt('lt_obla', None, _degenerate_lt_params()).status}"))
    v4 = op_lt_stage_dur(p, 4.0)
    v8 = op_lt_stage_dur(p, 8.0)
    v12 = op_lt_stage_dur(p, 12.0)
    L.append(LawResult(
        "L4 级时长敏感：v@4mmol/L 随 stage_dur **严格**单调不增（⛔ 只断言方向，幅度未标定）",
        v4 is not None and v8 is not None and v12 is not None and v4 > v8 > v12,
        f"4min={_f(v4)} > 8min={_f(v8)} > 12min={_f(v12)}"))

    # ---- Omega_R ----
    r1 = op_re("re_steadystate", 45.0, 250.0, 0.0, "zero", p)
    r2 = op_re("re_steadystate", 50.0, 250.0, 0.0, "zero", p)
    r3 = op_re("re_steadystate", 45.0, 300.0, 0.0, "zero", p)
    L.append(LawResult(
        "R1 单调：RE 随 vo2_ss 严格增、随速度严格减",
        r1.status == OK and r2.status == OK and r3.status == OK
        and r2.outputs["RE"] > r1.outputs["RE"] and r3.outputs["RE"] < r1.outputs["RE"],
        f"RE(45,250)={_f(r1.outputs['RE'])} < RE(50,250)={_f(r2.outputs['RE'])} ; "
        f"RE(45,300)={_f(r3.outputs['RE'])} < RE(45,250)"))
    bad_r = op_re("re_steadystate", 0.0, 250.0, 0.0, "zero", p)
    L.append(LawResult(
        "R2 边界：vo2_ss <= 0 ⇒ INVALID（⛔ 不许夹成一个数）",
        bad_r.status == INVALID and bad_r.outputs["RE"] is None,
        f"status={bad_r.status} RE={bad_r.outputs['RE']}"))
    pz = op_re("re_steadystate", 45.0, 250.0, 1.0, "zero", p)
    po = op_re("re_steadystate", 45.0, 250.0, 1.0, "one_pct", p)
    L.append(LawResult(
        "R3 策略可见：换 incline_policy 必须改数",
        pz.status == OK and po.status == OK and po.outputs["RE"] > pz.outputs["RE"],
        f"zero={_f(pz.outputs['RE'])} < one_pct={_f(po.outputs['RE'])}"))
    # ⚠ 第一版这条律拿 `p` **同时**算中心与带宽 ⇒ 缩放 kj_per_kcal 会等比缩放两者 ⇒ 断言**恒真**。
    #   现在：卡的定义值钉在模块常数上，带宽钉在固定的 O2 当量区间上，只有**中心**来自 p。
    def _conv(kj_l: float) -> float:
        return 1.137 * p.kj_per_kcal / kj_l * 1000.0
    cen_r4, hi_r4, lo_r4 = _conv(p.kj_per_l_o2), _conv(O2_EQ_LO), _conv(O2_EQ_HI)
    L.append(LawResult(
        "R4 单位恒等：kcal->kJ 必须用热化学卡定义值(4.184)，且换算结果必须落在"
        "**固定**能量当量区间 [19.6, 21.1] kJ/L O2 给出的带内",
        _close(p.kj_per_kcal, KCAL_TO_KJ_DEF, 1e-12) and lo_r4 < cen_r4 < hi_r4,
        f"kj_per_kcal={_f(p.kj_per_kcal)} (定义值 {KCAL_TO_KJ_DEF}) ; "
        f"1.137 kcal/kg/km -> {_f(cen_r4)} mL/kg/km in ({_f(lo_r4)}, {_f(hi_r4)})"))

    # ---- Omega_C ----
    tr = _ref_trials()
    cs = op_cs("cs_field", tr, p)
    f_scale = 0.8
    cs_f = op_cs("cs_field", [(d, t * f_scale) for d, t in tr], p)
    L.append(LawResult(
        "C1 尺度等变：linear_dt 口径下时间 ×f ⇒ CS 严格 ÷f（两参数线性模型的**精确**性质）",
        cs.status == OK and cs_f.status == OK
        and _close(cs_f.outputs["CS"], cs.outputs["CS"] / f_scale, 1e-9),
        f"CS={_f(cs.outputs.get('CS'))} ; t×{f_scale} -> {_f(cs_f.outputs.get('CS'))} "
        f"(期望 {_f(cs.outputs.get('CS')/f_scale)})"))
    deg = op_cs("cs_field", _degraded_trials(), p)
    L.append(LawResult(
        "C2 边界：互不相同的距离 < 2 ⇒ INVALID（⛔ 不返回一个数）",
        deg.status == INVALID and deg.outputs["CS"] is None,
        f"status={deg.status} CS={deg.outputs['CS']}"))
    L.append(LawResult(
        "C3 序关系：参考设计上 0 < CS < min(试验速度)，且退化设计必须 INVALID",
        cs.status == OK and 0.0 < cs.outputs["CS"] < cs.outputs["v_min_trial"]
        and deg.status == INVALID,
        f"0 < {_f(cs.outputs.get('CS'))} < {_f(cs.outputs.get('v_min_trial'))} ; "
        f"退化设计 status={deg.status}"))
    pub_cs = (15.1, 14.3, 13.9)
    spread = (max(pub_cs) - min(pub_cs)) / (sum(pub_cs) / len(pub_cs))
    L.append(LawResult(
        "C4 协议依赖：实测三口径 CS 的相对极差 >= cs_protocol_spread_min",
        spread >= p.cs_protocol_spread_min,
        f"实测 15.1/14.3/13.9 km/h -> 极差 {_f(100*spread)}% >= {_f(100*p.cs_protocol_spread_min)}%"))

    # ---- Omega_F ----
    f1 = op_fult(80.0, 72.0, p)
    f2 = op_fult(85.0, 72.0, p)
    L.append(LawResult(
        "F1 边界上界：FULT > fult_ceiling ⇒ INVALID（⛔ 不许 clamp）",
        op_fult(70.0, 73.5, p).status == INVALID
        and op_fult(70.0, 73.5, p).outputs["FULT"] is None,
        f"FULT_attempted={_f(op_fult(70.0, 73.5, p).outputs.get('FULT_attempted'))} -> INVALID"))
    L.append(LawResult(
        "F2 单调：固定可持续摄氧量时 FULT 随 VO2max 严格减",
        f1.status == OK and f2.status == OK and f2.outputs["FULT"] < f1.outputs["FULT"],
        f"FULT(80)={_f(f1.outputs.get('FULT'))} > FULT(85)={_f(f2.outputs.get('FULT'))}"))
    # ⚠ 第一版这条律只断言 `f1.status == OK` ⇒ 在 fult_ceiling 从 1.0 改成 0.94 时**照样绿**
    #   ⇒ 它根本没有在检验「定义里有没有那个带」（一条恒真的判据，准则 06）。
    #   现在把它落成**可证伪**的形状：① FULT 逐位等于可持续摄氧量 ÷ 分母；② 存在 OK 的
    #   低于 0.90 的取值（带上端不是**下界**）；③ 存在 OK 的高于 0.94 的取值（带上端不是**上界**）。
    f_lo_ok = op_fult(80.0, 68.0, p)       # 0.85  < 0.90
    f_hi_ok = op_fult(80.0, 79.0, p)       # 0.9875 > 0.94
    L.append(LawResult(
        "F3 锚点纪律：算子**不**把 MMSS 的 90–94% 带写进定义"
        "（低出带、高出带的取值都必须仍然 OK；该带只在 facts 里作对照）",
        f1.status == OK and _close(f1.outputs["FULT"], 72.0 / 80.0, 1e-12)
        and f_lo_ok.status == OK and f_lo_ok.outputs["FULT"] < 0.90
        and f_hi_ok.status == OK and f_hi_ok.outputs["FULT"] > 0.94,
        f"FULT(80,72)={_f(f1.outputs.get('FULT'))} == 72/80 ; "
        f"FULT(80,68)={_f(f_lo_ok.outputs.get('FULT'))} ({f_lo_ok.status}) ; "
        f"FULT(80,79)={_f(f_hi_ok.outputs.get('FULT'))} ({f_hi_ok.status})"))

    # ---- Omega_M ----
    m = op_marathon_time(p.vo2max_ref_ml_kg_min, p.fult_ref, p.cost_ref_ml_kg_km, p)
    m_slow = op_marathon_time(p.vo2max_ref_ml_kg_min, p.fult_ref, p.cost_ref_ml_kg_km * 1.2, p)
    m_fast = op_marathon_time(p.vo2max_ref_ml_kg_min * 1.1, p.fult_ref, p.cost_ref_ml_kg_km, p)
    m_lowf = op_marathon_time(p.vo2max_ref_ml_kg_min, p.fult_ref * 0.9, p.cost_ref_ml_kg_km, p)
    L.append(LawResult(
        "M1 单调：t 随 VO2max 严格减、随 FULT 严格减、随 cost 严格增",
        m.status == OK and m_slow.outputs["t_s"] > m.outputs["t_s"]
        and m_fast.outputs["t_s"] < m.outputs["t_s"]
        and m_lowf.outputs["t_s"] > m.outputs["t_s"],
        f"cost×1.2 -> {hms(m_slow.outputs['t_s'])} > {hms(m.outputs['t_s'])} ; "
        f"VO2max×1.1 -> {hms(m_fast.outputs['t_s'])} ; "
        f"FULT×0.9 -> {hms(m_lowf.outputs['t_s'])}"))
    L.append(LawResult(
        "M2 边界：任一输入 <= 0 ⇒ INVALID",
        op_marathon_time(0.0, 0.85, 200.0, p).status == INVALID,
        "VO2max=0 -> INVALID"))
    # ⚠ M3 断言的**是**「输出通路里没有第二条未声明的口径」：手算只用三个输入，
    #   任何额外的隐藏因子（如疲劳衰减）都会让等式不成立。
    cost_used = m.outputs.get("cost_used", p.cost_ref_ml_kg_km)
    v_calc = (p.vo2max_ref_ml_kg_min * p.fult_ref
              / (cost_used / 1000.0))
    L.append(LawResult(
        "M3 单一口径恒等：v 逐位等于 VO2max×FULT÷cost_used×1000"
        "（⛔ 输出通路里不许有第二条未声明的因子）",
        m.status == OK and _close(m.outputs["v_m_min"], v_calc, 1e-12),
        f"v={_f(m.outputs.get('v_m_min'))} ; 手算 {_f(v_calc)}"))

    # ---- D2 剂量 ----
    d_lo = dose_effect("dhr_ecc", 10.0, p)
    d_mid = dose_effect("dhr_ecc", 315.0, p)
    d_hi = dose_effect("dhr_ecc", 900.0, p)
    L.append(LawResult(
        "D1 单调不减：剂量-响应在 [d_min, d_sat] 上单调不减，且 0 <= e <= e_max",
        d_lo <= d_mid <= d_hi and 0.0 <= d_lo and d_hi == dose_response("dhr_ecc", p).e_max,
        f"e(10)={_f(d_lo)} <= e(315)={_f(d_mid)} <= e(900)={_f(d_hi)}"))
    L.append(LawResult(
        "D2 阈值恒等：d <= d_min ⇒ 输出**逐位**等于 0",
        dose_effect("dhr_ecc", 30.0, p) == 0.0 and dose_effect("dhr_ecc", 29.9, p) == 0.0,
        f"e(30.0)={dose_effect('dhr_ecc',30.0,p)} e(29.9)={dose_effect('dhr_ecc',29.9,p)}"))
    L.append(LawResult(
        "D3 饱和恒等：d >= d_sat ⇒ 输出与 d == d_sat **逐位**相等",
        dose_effect("dhr_ecc", 600.0, p) == dose_effect("dhr_ecc", 1e9, p),
        f"e(600)={dose_effect('dhr_ecc',600.0,p)} e(1e9)={dose_effect('dhr_ecc',1e9,p)}"))
    L.append(LawResult(
        "D4 零坡度恒等：跑坡机在 0% 坡度上的代价项**逐位**为 0（阈值恒等）",
        dose_effect("tminc_cost", 0.0, p) == 0.0 and dose_effect("tminc_cost", -1.0, p) == 0.0,
        f"e(0%)={dose_effect('tminc_cost',0.0,p)} e(-1%)={dose_effect('tminc_cost',-1.0,p)}"))
    L.append(LawResult(
        "D5 缓和两带分离：Menzies 的慢带端点 <= 快带起点，且响应严格增",
        p.cooldown_slow_band_hi <= p.cooldown_fast_band_lo
        and dose_effect("wucd_clear", 0.20, p) < dose_effect("wucd_clear", 0.80, p),
        f"慢带端点 {_f(p.cooldown_slow_band_hi)} <= 快带起点 {_f(p.cooldown_fast_band_lo)} ; "
        f"e(0.20)={_f(dose_effect('wucd_clear',0.20,p))} "
        f"< e(0.80)={_f(dose_effect('wucd_clear',0.80,p))}"))
    return L


# ----------------------------------------------------------------------
# ⭐ 喂靶：每条律的**具名坏样本**
# ⚠ 纪律：坏样本一律是**换成一个真实存在（但被本包拒绝）的建模选择**，
#   ⛔ 不是在 harness 里把 ok 改成 False —— 那只证明「我会写 False」。
# ⚠ 一个坏样本可能打红**多条**律 ⇒ check_law_feed 把「这次红的都有谁」全打出来。
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class LawBadInput:
    law: str
    override: Dict[str, object]
    why_rejected: str


LW_BAD_INPUTS: Tuple[LawBadInput, ...] = (
    LawBadInput("V1", {"verify_drop_max": -1.0},
                "允许跌幅取成负数 ⇒ 验证相**永远**通不过 ⇒ 两条测试全部 UNCONFIRMED，"
                "单调性无从谈起。⚠ 暴露的是「确认门槛本身是前提」这一事实。"),
    LawBadInput("V2", {"verify_drop_max": -1.0, "vo2_reach_correction_frac": 0.10},
                "「验证相跌幅门槛失效 + 没到判据就按比例向上修正」—— 真实存在的做法"
                "（未达 HRmax 时外推）；本包拒绝：它把**判不了**写成了一个数，"
                "且必然越过「测量过的最大值」。"
                "⚠ 单改修正因子**打不红 V2** —— 修正只在验证相**未通过**时才触发，"
                "故喂靶必须同时让门槛失效（这是实测出来的，不是推出来的）。"),
    LawBadInput("V3", {"verify_required": 0.0},
                "「不做验证相也可以，直接采用峰值」—— 多数实验室的默认做法；"
                "Costa 2024 的整个论点就是它**系统性低估**。"),
    LawBadInput("V4", {"secondary_ok": 1.0},
                "「RER>=1.10 或 RPE>=18 就算到了 VO2max」—— 二级判据替代验证相。"),
    LawBadInput("V4", {"secondary_ok": 1.0, "rer_confirm_min": 1.05, "rpe_confirm_min": 17.0},
                "把二级判据的**门槛调低**（RER 1.05 / RPE 17）以便「总是能确认」——"
                "真实做法（为凑出可用的 VO2max 值而放宽判据），本包拒绝。"),
    LawBadInput("M2", {"invalid_policy": "clamp", "clamp_eps": 1.0},
                "clamp 的**下限本身**取成 1.0（而不是 1e-6）—— 同一族：用一个**人为的最小合法值**"
                "把不可识别量填成一个数。⚠ 这条同时打红 M2/M3（同一族的两个断言）。"),
    LawBadInput("V5", {"verify_drop_max": 0.90},
                "把允许跌幅放到 90% ⇒ 验证相形同虚设，跌幅 5.7% 也「通过」。"),
    LawBadInput("L1", {"lt_curve_base": 9.9},
                "整条曲线都在 OBLA 之上 ⇒ 4.0 mmol/L 不可插值 ⇒ 序关系无从检验。"),
    LawBadInput("L2", {"lt_base_rise_hi": 0.1},
                "把「1 mmol/L 上升」判据的阈值设到 0.1 ⇒ 它比「基线+0.4」**更松**，"
                "于是「越严越快」这条律当场反转。"),
    LawBadInput("L3", {"lt_curve_curvature": 0.02, "lt_curve_base": 3.0, "lt_curve_amp": 1.0},
                "近直线曲线 ⇒ 到弦的垂距处处≈0 ⇒ Dmax **不可识别**。"
                "⚠ 一个会「默默返回第一个点」的实现会给出一个看起来正常的数 —— 律 L3 拦的就是它。"),
    LawBadInput("L4", {"stage_dur_sensitivity": 0.0},
                "级时长敏感性置 0 ⇒ 「严格单调不增」退化成「恒等」⇒ 断言变假。"),
    LawBadInput("L4", {"stage_dur_sensitivity": -0.004},
                "敏感性取反 ⇒ 级时长越长阈值速度越高 —— 与文献方向相反。"),
    LawBadInput("R1", {"re_ratio_mode": "speed_over_vo2"},
                "把 RE 报成「每毫升氧跑多远」的**倒数口径**。⚠ 第一版我拿 kj_per_l_o2 当 R1 的"
                "坏样本 —— 而 op_re 根本不读那个参数 ⇒ **打不红**（实测发现）。"
                "现在用真的能翻转单调方向的报法。"),
    LawBadInput("R2", {"invalid_policy": "clamp"},
                "非法输入**夹成一个数**而不是 INVALID —— 真实存在、本包拒绝的写法"
                "（与「让 NaN 静默变成 0」同族）。"),
    LawBadInput("R3", {"incline_delta_frac": 0.0},
                "坡度修正置 0 ⇒ 0% 与 1% 两个口径给出同一个数 ⇒ 「换策略必须改数」变假。"),
    LawBadInput("R4", {"kj_per_kcal": 1.0},
                "把 kcal 当 kJ 用（单位错）⇒ 换算结果落到带外。⚠ 这是最真实的单位事故。"
                "⚠ 它也解释了为什么带宽**不许**取自 p：带宽随同比例缩放 ⇒ 断言恒真。"),
    LawBadInput("R4", {"kj_per_l_o2": 1e9},
                "能量当量改口 ⇒ 中心值掉出**固定**的带。"),
    LawBadInput("C1", {"cs_min_trial_s": 500.0},
                "「只采用时长 >= 500 s 的试验」—— 真实的做法（太短的试验由无氧容量主导、"
                "落在模型域外）。⚠ 但它是一个**绝对**时间尺度：参考设计里筛掉 1 次，"
                "时间 ×0.8 后筛掉 2 次 ⇒ 筛后子集不同 ⇒ 等变性失效（这正是律 C1 拦的东西）。"
                "⭐ 我原先用的喂靶（换成 v-1/t 口径）**实测打不红** —— 那两个口径精确等变"
                "（相对误差 ~1e-16）。一个只加**同类**变换的喂靶证明不了任何事。"),
    LawBadInput("C2", {"invalid_policy": "clamp"},
                "退化设计（两个相同距离）在 clamp 口径下会返回一个数（CS ≈ clamp_eps）"
                "⇒ 「不可识别必须 INVALID」变假。"),
    LawBadInput("C3", {"invalid_policy": "clamp"},
                "同上：退化设计不再 INVALID ⇒ 序关系断言（含退化分支）变假。"),
    LawBadInput("C4", {"cs_protocol_spread_min": 0.20},
                "把「协议依赖」的判决阈值提到 20% ⇒ 实测的 8.3% 极差不再算协议依赖。"),
    LawBadInput("F1", {"fult_ceiling": 1.5},
                "把 FULT 的上界放到 1.5 ⇒ 105% 的可持续摄氧量被接受 ⇒ 边界律变假。"),
    LawBadInput("F2", {"fult_denominator_mode": "nominal"},
                "分母改成**固定名义 VO2max** ⇒ FULT 不再随个体 VO2max 变化 ⇒ 单调律变假。"
                "⚠ 无文献支持此口径，是本包为喂靶自造的反事实。"),
    LawBadInput("F3", {"fult_ceiling": 0.94},
                "把 FULT 的**定义上界**设成精英实测带的上端 94% —— 一个很自然的错"
                "（「谁也不可能超过 94%，那就封顶」）。⚠ 它把一条**对照观察**塞进了**定义**："
                "于是我方需要 0.9875 的那一格直接变 INVALID。"),
    LawBadInput("M1", {"invalid_policy": "clamp", "clamp_cost_min": 500.0},
                "成本下限夹到 500 ⇒ 200 与 240 都变 500 ⇒ **严格**单调性变假（退化成不严格）。"),
    LawBadInput("M2", {"invalid_policy": "clamp"},
                "VO2max=0 在 clamp 口径下变 clamp_eps ⇒ 返回一个巨大的 t，而不是 INVALID。"
                "⚠ 本条**只在 clamp 语义完整**时才红：第一版 clamp 只夹成本、不夹 VO2max ⇒ "
                "v<=0 复判又把 INVALID 还回去了 ⇒ 断言打不红（实测发现，已修）。"),
    LawBadInput("M3", {"cost_unit_mode": "per_min"},
                "把「单位距离成本」(mL·kg⁻¹·km⁻¹) 当成「单位时间成本」(mL·kg⁻¹·min⁻¹) —— "
                "本域最真实的单位事故（A2 自己就同时存在 m⁻¹ 与 /min 两种写法）。"
                "⚠ 第一版我拿 `m_fade_frac` 当 M3 的喂靶，而**实测打不红** —— "
                "因为疲劳衰减只作用于**分段**、不进入速度公式（v 与 fade 无关）。"
                "喂靶必须打在**那条恒等式实际经过的量**上。"),
    LawBadInput("D1", {"drs_override": {"dhr_ecc": {"d_sat": 2000.0}}},
                "饱和点推到 2000 ⇒ 900 AU 仍在线段上 ⇒ e(900) != e_max ⇒ 断言变假。"),
    LawBadInput("D2", {"drs_override": {"dhr_ecc": {"d_min": 0.0}}},
                "阈值置 0 ⇒ d=30 不再是「无效应」⇒ 阈值恒等式变假。"),
    LawBadInput("D3", {"drs_override": {"dhr_ecc": {"d_sat": 2000.0}}},
                "饱和点推到 2000 ⇒ e(600) != e(1e9) ⇒ 饱和恒等式变假。"),
    LawBadInput("D4", {"drs_override": {"tminc_cost": {"d_min": -5.0}}},
                "把阈值设成 −5% ⇒ **负坡度**也算代价 ⇒ 「0% 处代价逐位为 0」变假。"
                "⚠ 物理上下坡代价更低，负阈值是一个真实的建模错误。"),
    LawBadInput("D5", {"cooldown_slow_band_hi": 0.70},
                "慢带端点抬到 0.70 ⇒ 与快带起点 0.60 重叠 ⇒ 「两带分离」变假。"),
)


def check_law_feed(p: Optional[AssessmentParams] = None
                   ) -> List[Tuple[str, str, bool, List[str]]]:
    """逐条喂靶。返回 [(law_id, override_repr, 被喂的那条是否变红, 同时变红的其它律)]。

    ⚠ 同时报告「其它红了的律」（准则：喂靶先红的那条不一定是你要证的那条）。
    """
    p = p or AssessmentParams()
    base = {law_id(r.law): r.ok for r in check_operator_laws(p)}
    out: List[Tuple[str, str, bool, List[str]]] = []
    for bi in LW_BAD_INPUTS:
        try:
            bad = apply_param_override(p, bi.override)
            now = {law_id(r.law): r.ok for r in check_operator_laws(bad)}
        except Exception as exc:          # noqa: BLE001
            # 构造层直接抛 ⇒ 该条律**没被走到断言** ⇒ ⛔ 不算喂红（准则 10）
            out.append((bi.law, repr(bi.override), False, [f"<构造层异常：{exc!r}>"]))
            continue
        target_red = (base.get(bi.law, True) and not now.get(bi.law, True))
        others = sorted(k for k, v in now.items() if not v and k != bi.law)
        out.append((bi.law, repr(bi.override), target_red, others))
    return out


def law_id(law_text: str) -> str:
    return law_text.split(" ")[0]


def apply_param_override(p: AssessmentParams, over: Dict[str, object]) -> AssessmentParams:
    """把坏样本作用到 AssessmentParams 上。⚠ 未知键 ⇒ KeyError（静默丢弃 = 假绿）。"""
    d = {f: getattr(p, f) for f in p.__dataclass_fields__}
    for k, v in over.items():
        if k not in d:
            raise KeyError(f"坏样本键 {k!r} 不是 AssessmentParams 的字段（⛔ 静默丢弃会造出假绿）")
        if k == "drs_override":
            merged = dict(d[k] or {})
            for sub, kv in (v or {}).items():
                merged[sub] = {**(merged.get(sub) or {}), **kv}
            d[k] = merged
        else:
            d[k] = v
    return AssessmentParams(**d)
