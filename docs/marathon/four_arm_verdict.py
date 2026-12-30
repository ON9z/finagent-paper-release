# -*- coding: utf-8 -*-
"""四臂判决器（M1′ 课程/顺序臂）—— **只读产物 · ⛔ 不训练 · ⛔ 不占 GPU**。

═══ 它自己声明的规矩（准则 19：改它/断言它之前先读这段）═══

1. **口径来源**：`A5-llm-instantiation.md §4.1–§4.4`（预注册）。本件**只实现**，
   ⛔ **不改** `c` 向量、臂集 `{0,16,31,48}`、`δ=0.15`。
   `c` 向量**不在这里算** —— 从 `a5_llm_instantiation.py` 的 `[CONTRAST]` 行**原样读回**
   （判据公式只能从产出它的那个函数读）。

2. **主出口是【两条独立检验的合取】，⛔ 不是一条**（`§4.4` 表「主（唯一出口）」三行）：
   ① **trend**：`T = Σ_L c_L·score(L)` 的**精确置换** p < α —— 置换单位 = **臂标签**（4! = 24 种，
      地板 `1/24 = 0.0417 < α=0.05`，与 `a5 P_TREND_FLOOR` 逐字同值）；
   ② **8 簇簇校正**：簇级 `d_k = Σ_L c_L·acc(L,簇 k)` 的**符号翻转精确置换** p < α
      （2^8 = 256，地板 `1/256 = 0.0039 < α`，与 `a5 P_CLUSTER_FLOOR` 逐字同值）；
   ③ **6/6 seed 同向**（⚠ `§4.4` 明写「**仅稳健性门**」⇒ ⛔ 不称显著、⛔ 不乘第四个 p）。
   **`score(L)` 的定义（A5 原文未写死，本件补出唯一读法）**：该臂在 `sub_axis=magnet_collq`
   子集上的**题级成功率**（先按 seed 取平均，再按题池化）。簇 = `slots.sw`（申万一级）。

3. **⚠ 两处「原文没写死/自相矛盾」，本件按【唯一自洽读法】实现，并已单列为待裁**：
   - **`score` 无定义** ⇒ 见上（被 ② 的置换单位**倒推锁定**：翻转单位是簇 ⇒ 成对差必须在簇上）；
   - **LOSE 的「任一相邻臂反序」是从【单调】设计继承的措辞**（`P2.5 §4` / 冻结预注册 §3 的
     四臂 `{0,10,21,31}` 是严格递增），而 M1′ 的**主镜预测形状已改成【单峰】**（`§4.2`：峰在 A2）。
     ⚠ **按字面「任一相邻下降」读 ⇒ 预测的 31→48 段本身就被判成 LOSE ⇒ 判据自相矛盾**
     （WIN 与 LOSE 同时成立）。⇒ 本件按**对预测形状的严格反序**实现：
     违规 = `m1 < m0` 或 `m2 < m1` 或 `m3 > m2`（期望 `↑↑↓`；**平局不算反序**，落 UNRESOLVED）。
     ⚠ 这是**本件补的读法**。
   - **⭐ 2026-10-17 用户裁决（第二次，四臂起跑前）**：反序支 = **严格反序 ∧ 6/6 个 seed 同向**。
     逐字：「A5 §4.4 的 LOSE 反序支改为「严格反序 且 6 个 seed 同向（6/6，地板 1/64=0.0156<α_eff=0.025）」，
     并在四臂训练起跑前写入预注册；⛔ 不得跑完后追加。Δ 支不变。」
     ⇒ ① **取代** 12:21 那版的双门（`|余量| > 0.033` ∧ `≥5/6`）：**幅度门⛔ 不再参与判决**，
        `REV_FLOOR` 仅作为**记录值**（实测噪声基线，打印用）；
     ② 跨 seed 门从 `≥5/6` 收紧到 **`=6/6`**（`n=6` 下精确单侧地板 `1/2^6 = 0.0156 < α_eff = 0.025`
        ⇒ 它是**检验**，⛔ 不是「稳健性过滤」；⚠ 5/6 的 `p=0.219` 不显著，那正是它必须收紧的理由）；
     ③ **严格**反序 = 与预测形状 `↑↑↓` 相反；**平局不算反序**（落 UNRESOLVED）。
     ⚠ 诚实边界（写进预注册 §8）：`1/64` 是**6 个 seed 独立**下的地板；同一把 48 题尺给所有 seed 共用
     ⇒ 题级共同成分让 6 个 seed **正相关** ⇒ **真实 FPR ≥ 1/64**（方向已知，量未测）。
     ⚠ **主出口与 Δ 支一个都没动**（δ=0.15、1/24、1/2^8 地板原样）。

4. **⚠ 装置门 `G8`（N=240 / ≥16 簇）⛔ 不是主出口的运行前置**：
   `G8` 的**理由文本**是「主判据的**效应阈值 δ** 结构性分辨不了」，而 `R5′` 已把
   `Δ(A3−A0) ≥ +0.15` **降为「次（记录，⛔ 不作出口）」** ⇒ δ 只约束 **次出口 / OT 出口 / LOSE 的 Δ 支**。
   主出口的两条检验各有**自己的精确地板**（1/24、1/2^8），**与 N 无关**（`§4.4` 的可达性论证逐字如此）。
   ⇒ 本件**按分支报可判性**：主出口在 **48 题 / 8 簇**上可判；δ 那三支在 `MDE(n) > δ` 时打
   **「判不了」**（⛔ 不是「不显著」）。⛔ 若把 `G8` 当全局硬门，就等于**让一条不可判的次出口，
   去否决一条可判的主出口** —— 那正是「本应能判却被别的维度挡住」的形状。
   ⭐ **2026-10-17 起**：δ 三支改用**第二把尺** `hard_ruler_v3`（240 题 / 16 簇，`MDE=0.1477 ≤ δ`），
   主尺与主出口**一字不动** —— 见规矩 8。

5. **三值**：`rc=0` WIN · `rc=1` LOSE / UNRESOLVED（判据不成立）· `rc=2` 判不了（数据/装置不足）。
   ⚠ **WIN ∧ LOSE 同时成立 ⇒ rc=2 + 逐字报「判据自相矛盾」**（⛔ 不许静默取一个）。

6. ⛔ **无开关、无参数**改变口径（只有 `--selftest` 与只读路径参数）。

7. ⭐ **主判口径 = `strict`（正式名）—— 硬编码，⛔ 无开关，⛔ 不是事后挑**（2026-10-17 补）。
   **为什么必须有这一条**（准则 19：条目的规矩要先读，⛔ 不能沿用一条已被证伪的默认）：
   - `hard_ruler_v1` 的 `magnet_collq` 题带 `args_any=[{口语名},{正式名}]` ⇒ 同一批产物有**两个口径**。
     但产出它的那个工具是**精确匹配** `stocks.industry_sw_l1`（`knowledge_graph.py:84-89`）：
     实测 **12/12 个口语名命中 0 行**。⇒ 口语名不是「另一种合法答案」，是**取不到数据**的答案。
   - 冻结预注册 §0 自己就是按 **strict** 定义这条能力的（老师 35.4% · 失败形态 B 逐字
     「工具对但写了口语名」）；§2 判据 B 还逐字要求「**同口径**」比较。
   - ⚠ **实伤（已记 `docs/anchor/handoff/001571.md`，⛔ 不是我本轮的新发现）**：v1 判决器用
     **lenient** 判 A ⇒ `Δ_lenient=−0.250 ⇒ LOSE`；而**同一批 5 seed 的 strict = +0.354，5/5 seed 同向**
     （`logs/tmp/_mc4/VERDICT_magnet.json` 的 `table.magnet_collq.delta` 两个口径**都已落盘**，
     判决只读了 lenient）。⇒ **口径决定符号**。本件**不许重犯**。
   - v2 线的既定解法 = 另造 `contract_collq` 作**主判**、`lenient_collq` 只报（`hard_ruler_v2`）⇒ 同向。
   ⭐ 因此本件：**主判 = strict**；**lenient 只作敏感性读数（只报不改判）**；
   两者判决**相反**时打印 `[CALIBER] ⛔ 口径敏感`（⛔ 不静默取一个）。
   ⚠ **strict 从哪来**：`detailed.R_nf4[].why` 里写着**命中的那个 combo**
   （`… 命中 args_any 之一: {'industry': '白酒'}）`）⇒ 与尺子的 `slots.sw` 比即得，
   ⛔ 不需要重跑生成（`mc4_probe_eval.py` 的 `details` 只存 `{id,type,ok,why}`，原始输出**未落盘**）。
   解析不出 ⇒ 该题 `strict=None`，**rc=2**（⛔ 不猜）。

8. ⭐ **δ 三支的仪器是【第二把尺】`hard_ruler_v3`（240 题 / 16 簇）—— 2026-10-17 用户裁决 item 14**：
   `MDE(48)=0.3302 > δ=0.15` 而 `MDE(240)=0.1477 ≤ δ` ⇒ **主尺（48/8）上 δ 支结构上不可判**。
   但**主出口的尺不换**（`RULER` 一字不改，`REV_FLOOR` 是在 48 题上实测冻结的，预注册 §5 明写换尺须重测）。
   ⇒ 本件：**主出口 / 反序支 / 6 簇… 全部照旧读 `ruler1`**；
   **δ 三支（次出口 `Δ(A3−A0)` / OT 等价 / LOSE−Δ）只读 `ruler3`**，且只读 **L∈{0,48}** 两个臂
   （δ 支只用到 `score(48)−score(0)`；L=16/31 不产生任何 δ 读数 ⇒ 不起它们的评测，省 ≈9 GPU h）。
   - 文件名：`logs/tmp/_mc4/_ruler_runs/s{seed}_ruler3_arms_L{0,48}.json`（评测器同一命名规则，`--tag ruler3`）。
   - **缺件 ⇒ δ 三支判不了**（打印 `[SECOND] ⛔ 判不了（缺 ruler3 …）`）；
     **主出口不受影响**（⛔ 不许让一条不可判的次出口否决主出口 —— 见规矩 4）。
   - `ruler3` 上的 `strict=None` **只**让 δ 三支判不了，**⛔ 不外溢成主出口 rc=2**（主出口的 `None` 仍按规矩 7 处理）。
   - ⚠ **口径敏感也管 δ 支**：若 strict 与 lenient 在「Δ ≤ −δ 是否成立」上判得相反 ⇒ `rc=2`（⛔ 不静默取一个）。

9. ⭐⭐ **量程门：决定功效的量是「有量程的簇数 k」，⛔ 不是「usable 簇数」**（用户 2026-10-17 逐字点名改）：
   1. **结构事实（可复算）**：`d_k = Σ_j c_j·mean_seed(acc_k[L_j])`，`c=[−0.86,+0.199,+0.36,+0.301]`。
      某簇若**对照臂 `L=0` 每 seed 都满分** ⇒ `acc_k[0]=1` ⇒ `d_k ≤ −0.86 + (0.199+0.36+0.301) = 0`
      ⇒ **该簇在符号翻转里永远不出正号**，只能贡献一个**自由翻转维**。
      设「有量程」簇数 `k`（对照臂在该簇上**不是**全对），正号簇 `q ≤ k`
      ⇒ `p_cluster ≥ 2^(−q) ≥ 2^(−k)` ⇒ **最小可达 p = 2^(−k)**，**与簇总数 m 无关**。
   2. 因此旧门查的 `usable`（有数据的簇数）是**代理量**：它恒 ≥ k，最坏情况报 `1/2^8 = 0.0039` 通过，
      而真实量程可能只有 `k=1`（`p_min = 0.5`）。⇒ 门改查 `2^(−k) < α`。
   3. ⛔ **不是早退**：量程不足只让 **WIN 结构上不可达**，**LOSE 支（反序 / Δ≤−δ）仍然可判**。
      早退会把一条**可判的 LOSE** 吞成「判不了」（= 一次「半个修复」，准则 17）。
      ⇒ 本件：`k` 与 `p_min` 永远算、永远打印；`rc=2` **只在**「量程不足 ∧ WIN 不成立 ∧ LOSE 不成立」时给出，
      措辞是 **「量程不足」**，⛔ 不是「不显著 / 无效应」（= 离散检验的 *minimum attainable p*，Tarone 1990）。
   4. `can_judge` 仍守**数据/口径**两件事（缺件、`strict=None`、usable 太少、地板 ≥ α）；量程不进 `can_judge`。
   5. ⚠ **改动时点**：本次改动发生在**任何四臂判决产物存在之前**（`_ruler_runs/` 下当时只有 `s20261015` 的
      L0 两件），⇒ ⛔ 不是「看到结果后挑口径」。⛔ `c`、臂集、δ、两条检验的置换与地板**一字未动**。
   6. **文献锚**（2026-10-17 经由 DeepSeek Search 独立复核，⛔ 不是凭记忆断言）：
      · Tarone (1990) 的 *untestable hypotheses*：离散检验的**最小可达 p** 只由边际量决定、与观测计数无关
        ⇒ 若 `p* > 阈值`，该假设**永远不会显著**，也**不可能造成假阳性**（对拍到 8 簇上即：`p_min` 只由
        「对照臂在几个簇上失败」定，⛔ 不由处理臂做得多好定）。
      · *Minimal p-values are a property of discrete tests*（HAL hal-03433563）逐字：
        "this minimal attainable p-value p* is entirely determined by the margins … and is **independent
        from the actual observed cell counts**"；且「强不平衡的边际量**无论表怎么填**都不可能给出小 p」。
      ⇒ 本门的措辞因此用 **minimum attainable p**，⛔ 不说「效应不存在」。

═══ 产物约定（⛔ 不存在就 rc=2，⛔ 不猜）═══
`logs/tmp/_mc4/_ruler_runs/s{seed}_ruler1_arms_L{L}.json`
  —— 与 `_eval_magnet_arm.py` 的既有命名同形，读 `detailed.R_nf4` 里的 `{id, ok, why}`
  （`why` 是**唯一**记录「命中了哪个 args_any」的地方 —— 原始输出未落盘）。
  ⚠ seed 数 = **6**（`a5 G7` 解出的 `n`：`1/2^6 = 0.0156 ≤ α_eff = 0.025`）；⛔ 不是 5。

用法：`python -X utf8 docs/marathon/four_arm_verdict.py [--selftest]`
"""
from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import math
import pathlib
import re
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MC4 = ROOT / "logs" / "tmp" / "_mc4"
RULER = MC4 / "hard_ruler_v1"          # 主出口 / 反序支的尺（48 题 / 8 簇）—— ⛔ 不换
RULER_DELTA = MC4 / "hard_ruler_v3"    # ⭐ 只给 δ 三支的尺（240 题 / 16 簇）—— 规矩 8
RUNS = MC4 / "_ruler_runs"
SUB_AXIS = "magnet_collq"
PRIMARY_CALIBER = "strict"     # ⭐ 规矩 7：硬编码，⛔ 无开关（`lenient` 只作敏感性读数）
ARMS = [0, 16, 31, 48]
DELTA_ARMS = [0, 48]   # δ 支只用 score(48)−score(0) ⇒ 另外两臂不起评测（规矩 8）
SEEDS = [20261015, 20261016, 20261017, 20261018, 20261019, 20261020]   # ⚠ 6 个（G7 的 n）
ALPHA = 0.05          # §4.4：trend「达 α」· 8 簇「p<0.05」
DELTA = 0.15          # §4.4 次出口 / OT / LOSE 的 δ（⛔ 主出口不用它）

# ⭐ 反序支的 **flat 空转噪声基线** —— 2026-10-17 第二次裁决后 **⛔ 不参与判决，只作记录/打印**。
#   实测来源（⛔ 不是拍的）：`hard_ruler_v1` 的 magnet_collq 48 题上，**同一个模型**的
#   5 个 seed 产物（`_ruler_runs/s2026101{5..9}_ruler_distill_v2_magnet_arm_7b.json`，
#   strict 口径）逐 seed 成功率 = 0.4167/0.4167/0.4792/0.4167/0.4167
#   ⇒ **SD_seed = 0.0280**（n=5）。
#   两臂均值之差（各 n=6 seed）在「四臂同分布」下的 SD = sqrt(2)·0.02795/sqrt(6) = 0.01614
#   （⚠ 代入的是 SD 的【未取整值 0.02795】；拿打印的 0.0280 硬算会得 0.01617 —— 差在中间舍入，⛔ 别抄那一个）
#   ⇒ **2σ = 0.033**。
#   ⚠ 该 SD 按「seed 独立」折算；题级共同成分会让真实噪声更大 ⇒ 它只是**下界参考**。
#   ⚠ 预注册冻结件 = `docs/mc4-fourarm-reversal-prereg-20261017.md`（含复算命令 + §8 第二次裁决）。
REV_FLOOR = 0.033                        # ⛔ 不参与判决（记录/打印）
REV_SEED_AGREE = 6    # 跨 seed 同向的下界 = **全部**（n=6 ⇒ 6/6，地板 1/64=0.0156 < α_eff=0.025）
C_FROZEN = [-0.860, 0.199, 0.360, 0.301]     # = A5 §4.2 逐字记录的 `[CONTRAST]` 实测值

_A5C = None


def _a5():
    """生产者模块（`Z_SUM_AEFF` / `PI_MAX` / `P_TREND_FLOOR` / `P_CLUSTER_FLOOR` 全从它取）。"""
    global _A5C
    if _A5C is None:
        spec = importlib.util.spec_from_file_location("_a5_for_four_arm_verdict",
                                                      HERE / "a5_llm_instantiation.py")
        m = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        sys.modules["_a5_for_four_arm_verdict"] = m
        spec.loader.exec_module(m)
        _A5C = m
    return _A5C


# ══════════════ 读数 ══════════════
def load_ruler(path=RULER):
    p = path / "tasks.jsonl"
    if not p.exists():
        return None, "缺尺 %s" % p
    rows = [json.loads(x) for x in p.read_bytes().decode("utf-8").splitlines() if x.strip()]
    items = [r for r in rows if r.get("sub_axis") == SUB_AXIS]
    info = {"n": len(items), "clusters": len({(r.get("slots") or {}).get("sw") for r in items})}
    return items, info


# ⚠ 盘上 why 的**唯一**格式（2026-10-17 在 227 个产物里实测，= `evals/run.py` 的成功分支逐字）：
#     `工具与参数都对（命中 args_any 之一: {'industry': '白酒'}）`
#   ⭐ 但**解析器不在这里重写** —— strict 口径的生产者是
#   `docs/audit-20261014/mc4-magnet-verdict.py` 的 `emitted_industry()`（v1 判决用的就是它）
#   ⇒ **原样 import**，与本仓 `four_arm_corpus._a5()` 同一手法（判据公式只能从产出它的那个函数读）。
_V1V = None


def _v1_verdict():
    """v1 判决器模块（`emitted_industry` = strict 口径的**唯一**定义）。

    ⚠ 只 import，⛔ 不调用它的 `main`；它有 `if __name__ == "__main__"` 卫兵 ⇒ 无副作用。
    """
    global _V1V
    if _V1V is None:
        p = ROOT / "docs" / "audit-20261014" / "mc4-magnet-verdict.py"
        if not p.exists():
            raise RuntimeError("strict 口径的生产者不见了：%s" % p)
        spec = importlib.util.spec_from_file_location("_v1_for_four_arm_verdict", p)
        m = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        sys.modules["_v1_for_four_arm_verdict"] = m
        spec.loader.exec_module(m)
        _V1V = m
    return _V1V


def strict_from_why(why, sw):
    """⭐ strict 口径：命中的 industry 是否 == 尺子 `slots.sw`（正式申万名）。
    解析不出 ⇒ `None`（⛔ 不猜；`ok=False` 的题不会走到这里 —— strict ⊆ lenient）。"""
    v, st = _v1_verdict().emitted_industry(True, str(why or ""))
    return None if st == "ERROR" else (v == sw)


def details_to_ok(det, items_by_id):
    """`detailed.R_nf4` ⇒ `{"lenient": {id: bool}, "strict": {id: bool|None}}`。

    ⚠ `strict ⊆ lenient`：lenient 失败 ⇒ strict 必失败；lenient 通过而 why 里解析不出 combo ⇒ None。
    """
    len_ok, str_ok = {}, {}
    for r in det:
        i = r["id"]
        len_ok[i] = bool(r["ok"])
        if not len_ok[i]:
            str_ok[i] = False
        else:
            sw = items_by_id.get(i)
            str_ok[i] = None if sw is None else strict_from_why(r.get("why"), sw)
    return {"lenient": len_ok, "strict": str_ok}


def load_run(seed, L, items_by_id, runs=RUNS, tag="ruler1"):
    p = runs / ("s%d_%s_arms_L%d.json" % (seed, tag, L))
    if not p.exists() or p.stat().st_size == 0:
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    det = ((d.get("detailed") or {}).get("R_nf4")) or []
    return details_to_ok(det, items_by_id)


def load_delta_instrument(seeds=SEEDS, runs=RUNS):
    """读 `hard_ruler_v3` 上的 **L∈{0,48} × 6 seed = 12 件**（σ 支的唯一仪器）。

    返回 (delta, note)：
      · `delta = None`                      —— 尺不存在 ⇒ δ 三支退化成「读数不可得」（主出口不受影响）
      · `delta = {"missing": [...], "n":…}` —— 尺在、件缺 ⇒ δ 三支判不了（⛔ 不拿主尺的 48 题冒充）
      · `delta = {"ok": {s:{L:{lenient,strict}}}, "n":…, "ids":set()}` —— 齐了
    """
    items, info = load_ruler(RULER_DELTA)
    if items is None:
        return None, info
    ids = {r["id"] for r in items}
    items_by_id = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}
    ok, missing = {}, []
    for s in seeds:
        ok[s] = {}
        for L in DELTA_ARMS:
            v = load_run(s, L, items_by_id, runs=runs, tag="ruler3")
            if v is None:
                missing.append("s%d_L%d" % (s, L))
            else:
                ok[s][L] = v
    if missing:
        return {"missing": missing, "n": info["n"]}, "缺 %d 件" % len(missing)
    return {"ok": ok, "n": info["n"], "ids": ids}, "n=%d 簇=%d" % (info["n"], info["clusters"])


def layer(ok_raw, cal):
    """`{s:{L:{lenient,strict}}}` ⇒ `{s:{L:{id:bool}}}`（只取一个口径）。"""
    return {s: {L: ok_raw[s][L][cal] for L in ok_raw[s]} for s in ok_raw}


def rc_of(r):
    if not r.get("can_judge"):
        return 2
    if r.get("win"):
        return 0
    # ⭐ 规矩 9：量程不足 ⇒ **判不了**（rc=2），⛔ 不是「不显著」（rc=1）。
    #   ⚠ 只在 **LOSE 也没成立** 时：LOSE 仍是一条可判的分支（反序 / Δ≤−δ）。
    if r.get("headroom_short") and not r.get("lose"):
        return 2
    return 1


def verdict_word(r):
    if not r.get("can_judge"):
        return "判不了"
    if r.get("win"):
        return "WIN"
    if r.get("lose"):
        return "LOSE"
    return "判不了(量程不足)" if r.get("headroom_short") else "UNRESOLVED"


def dual(ok_raw, item_cluster, c, seeds_expected, ruler_info, delta_raw=None):
    """主判 = `PRIMARY_CALIBER`；`lenient` **只报**。返回 (r_primary, r_lenient, flip)。

    ⭐ `flip` = 两个口径的 **rc 分支不同** ⇒ 结论依赖口径 ⇒ 上层 **rc=2**，⛔ 不静默取一个。
    ⭐ 规矩 8：`delta_raw`（ruler3 的原始两口径读数）**同样按口径分层**再送进 `judge`；
      若两口径在 **Δ≤−δ 这一支**上判得相反 ⇒ 也算 `flip`（⛔ 不静默取一个）。
    """
    def _d(cal):
        if delta_raw is None:
            return None
        if delta_raw.get("missing"):
            return delta_raw
        return {"ok": {s: {L: delta_raw["ok"][s][L][cal] for L in delta_raw["ok"][s]}
                       for s in delta_raw["ok"]},
                "n": delta_raw["n"], "ids": delta_raw["ids"]}

    rp = judge(layer(ok_raw, PRIMARY_CALIBER), item_cluster, c, seeds_expected, ruler_info,
               delta=_d(PRIMARY_CALIBER))
    rl = judge(layer(ok_raw, "lenient"), item_cluster, c, seeds_expected, ruler_info,
               delta=_d("lenient"))
    flip = (rc_of(rp) != rc_of(rl))
    if delta_raw is not None and not delta_raw.get("missing"):
        if bool(rp.get("delta_lose")) != bool(rl.get("delta_lose")):
            flip = True                  # ⚠ Δ 支判反 ⇒ 结论依赖口径
    return rp, rl, flip


# ══════════════ c 向量：从**产出它的那个脚本**读，⛔ 不在这里重算 ══════════════
def contrast_from_producer():
    """跑 `a5_llm_instantiation.py`（0.5 s · 只读 · CPU）并解析它自己的 `[CONTRAST]` 行。

    ⭐ 这不是「多跑一遍」，是**口径漂移闸**：若主镜预测形状或 `trend_contrast` 变了，
    解析值与 `C_FROZEN` 会不一致 ⇒ 本件 **rc=2**，⛔ 不许拿新 c 继续判。
    """
    import re
    import subprocess
    try:
        p = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "a5_llm_instantiation.py")],
                           capture_output=True, text=True, encoding="utf-8", timeout=180)
    except Exception as e:                                   # noqa: BLE001
        return None, "生产者跑不起来：%s" % e
    if p.returncode != 0:
        return None, "生产者 rc=%d" % p.returncode
    for line in (p.stdout or "").splitlines():
        if line.startswith("[CONTRAST] 主镜"):
            m = re.findall(r"A\d:([+-]\d\.\d+)", line)
            if len(m) == len(ARMS):
                return [float(x) for x in m], None
    return None, "生产者没打出可解析的 [CONTRAST] 主镜行"


# ══════════════ 两条主检验（各自精确置换）══════════════
def trend_p(score, c):
    """① trend：把 **4 个臂的 score** 重新分配给 4 个臂标签（4! = 24 种）⇒ 单侧 p。

    ⚠ 置换对象是 `score`、⛔ 不是 `c`（二者等价，但按「打分可交换」写更贴近零假设）。
    """
    obs = sum(cj * s for cj, s in zip(c, score))
    vals = list(score)
    hits = 0
    n = 0
    for perm in itertools.permutations(range(len(vals))):
        n += 1
        if sum(c[j] * vals[perm[j]] for j in range(len(vals))) >= obs - 1e-12:
            hits += 1
    return hits / n, n


def signflip_p(dk):
    """② 8 簇符号翻转精确置换（单侧：≥ observed 的比例）。"""
    ks = list(dk)
    obs = sum(dk[k] for k in ks)
    hits = 0
    for signs in itertools.product((1, -1), repeat=len(ks)):
        if sum(sg * dk[k] for sg, k in zip(signs, ks)) >= obs - 1e-12:
            hits += 1
    return hits / (2 ** len(ks)), 2 ** len(ks)


def mde(n):
    """配对 McNemar 的 MDE —— 公式**从 a5 取**（⛔ 不在这里重写）。"""
    a5 = _a5()
    return a5.Z_SUM_AEFF * math.sqrt(a5.PI_MAX / n)


# ══════════════ 判决 ══════════════
def judge(ok_by_seed_arm, item_cluster, c, seeds_expected, ruler_info, alpha=ALPHA,
          delta=None):
    """`delta` = **δ 三支的仪器**（规矩 8）：`None` ⇒ 用主尺（旧行为 / 自证合成尺用）；
    否则是 `load_delta_instrument()` 的返回值（`{"ok":…}` 或 `{"missing":…}`）。"""
    out = {"can_judge": True, "why": [], "notes": []}

    # ── 口径门：主判口径下有**解析不出**的题 ⇒ 判不了（⛔ 不猜、⛔ 不退回 lenient）──
    undec = [(s, L, i) for s in ok_by_seed_arm for L in ok_by_seed_arm[s]
             for i, v in ok_by_seed_arm[s][L].items() if v is None and i in item_cluster]
    if undec:
        out["can_judge"] = False
        out["why"].append("strict 口径解析不出 %d 笔（seed,臂,题；前 3: %s）⇒ ⛔ 不猜"
                          % (len(undec), undec[:3]))
        return out

    # ── 数据门（G7：n=6 个 seed × 4 臂，一件不缺）──────────────────────────
    have = sorted(ok_by_seed_arm)
    for L in ARMS:
        miss = [s for s in seeds_expected
                if s not in ok_by_seed_arm or L not in ok_by_seed_arm[s]]
        if miss:
            out["can_judge"] = False
            out["why"].append("L=%s 缺 seed %s" % (L, miss))
    if len(have) < len(seeds_expected):
        out["can_judge"] = False
        out["why"].append("seed 数 %d < %d（G7：1/2^%d ≤ α_eff）"
                          % (len(have), len(seeds_expected), len(seeds_expected)))
    if not out["can_judge"]:
        return out

    # ── 装置门：主出口两条检验**自己的**地板（⛔ 与 δ 无关）──────────────
    a5 = _a5()
    if not (a5.P_TREND_FLOOR < alpha):
        out["can_judge"] = False
        out["why"].append("trend 地板 1/4!=%.4f ≥ α=%.2f" % (a5.P_TREND_FLOOR, alpha))
    if not (a5.P_CLUSTER_FLOOR < alpha):
        out["can_judge"] = False
        out["why"].append("簇地板 1/2^8=%.4f ≥ α=%.2f" % (a5.P_CLUSTER_FLOOR, alpha))

    # ── 主出口 ② 的**实际**可用簇数：不足 5 簇则 1/2^C ≥ 0.05 ⇒ 判不了 ──────
    cluster_of = defaultdict(list)
    for i in item_cluster:
        cluster_of[item_cluster[i]].append(i)
    usable = sorted(k for k, ids in cluster_of.items()
                    if all(i in ok_by_seed_arm[s][L]
                           for s in seeds_expected for L in ARMS for i in ids))
    if 2.0 ** (-len(usable)) >= alpha:
        out["can_judge"] = False
        out["why"].append("可用簇 %d ⇒ 符号翻转地板 1/2^%d=%.4f ≥ α=%.2f（装置不足）"
                          % (len(usable), len(usable), 2.0 ** (-len(usable)), alpha))

    # ── 装置门②：**有量程的簇数 k**（规矩 9）──────────────────────────────
    #   「有量程」= 对照臂（`ARMS[0]`，δ 支的基准臂）在该簇上**不是每 seed 都满分**。
    #   饱和簇 `acc_0 ≡ 1 ⇒ d_k ≤ 0` ⇒ 永远不出正号 ⇒ 它在翻转里是**自由维**。
    #   ⇒ 最小可达 `p_cluster = 2^-k`（与簇总数无关）⇒ `2^-k ≥ α` ⇔ WIN 结构上不可达。
    A0 = ARMS[0]
    head = [k for k in usable
            if not all(all(ok_by_seed_arm[s][A0][i] is True for i in cluster_of[k])
                       for s in seeds_expected)]
    k_head = len(head)
    p_min_cl = 2.0 ** (-k_head) if k_head else 1.0
    out["k_headroom"] = k_head
    out["p_min_cluster"] = p_min_cl
    out["headroom_short"] = bool(p_min_cl >= alpha)
    out["headroom_clusters"] = head
    if out["headroom_short"]:
        out["notes"].append(
            "**量程不足**：对照臂只在 **k=%d/%d** 个簇上有失败 ⇒ 最小可达 p=2^-%d=%.4g ≥ α=%.2f"
            " ⇒ 即使处理臂**每题全对**也判不出 WIN（⛔ 不是「效应不存在」；LOSE 支仍可判）"
            % (k_head, len(usable), k_head, p_min_cl, alpha))
    if not out["can_judge"]:
        return out

    # ── score(L)：题级成功率（seed 平均 → 题池化）────────────────────────
    score = {}
    for L in ARMS:
        vals = [ok_by_seed_arm[s][L][i] for s in seeds_expected
                for i in item_cluster if i in ok_by_seed_arm[s][L]]
        score[L] = sum(vals) / len(vals)

    # ── 主出口 ① trend（臂标签精确置换）───────────────────────────────
    T = sum(c[j] * score[L] for j, L in enumerate(ARMS))
    p_trend, n_trend = trend_p([score[L] for L in ARMS], c)

    # ── 主出口 ② 簇级符号翻转 ───────────────────────────────────────
    acc = defaultdict(lambda: defaultdict(dict))          # acc[k][seed][L]
    for s in seeds_expected:
        for L in ARMS:
            num, den = defaultdict(int), defaultdict(int)
            for i, v in ok_by_seed_arm[s][L].items():
                k = item_cluster.get(i)
                if k is None:
                    continue
                num[k] += int(v)
                den[k] += 1
            for k in den:
                acc[k][s][L] = num[k] / den[k]
    dk = {}
    for k in usable:
        dk[k] = sum(c[j] * (sum(acc[k][s][L] for s in seeds_expected) / len(seeds_expected))
                    for j, L in enumerate(ARMS))
    p_cl, n_cl = signflip_p(dk)

    # ── 主出口 ③ 6/6 seed 同向（仅稳健性门）────────────────────────────
    per_seed_T = {}
    for s in seeds_expected:
        sc_s = {}
        for L in ARMS:
            vals = [ok_by_seed_arm[s][L][i] for i in item_cluster if i in ok_by_seed_arm[s][L]]
            sc_s[L] = sum(vals) / len(vals)
        per_seed_T[s] = sum(c[j] * sc_s[L] for j, L in enumerate(ARMS))
    same_dir = all(v > 0 for v in per_seed_T.values())

    # ── LOSE 支：δ 支（需 MDE ≤ δ） + 对预测形状的反序（δ-free）─────────
    # ⭐ 规矩 8：δ 三支的仪器是 `hard_ruler_v3`（240/16）。`delta is None` ⇒ 退回主尺（自证用）。
    d_label, d_why = "主尺(primary)", []
    if delta is None:
        d_ok, d_n = ok_by_seed_arm, ruler_info["n"]
        d_ids = set(item_cluster)
    else:
        d_label = "ruler3"
        if delta.get("missing"):
            d_ok, d_n = None, delta.get("n")
            d_why.append("缺 ruler3 产物 %d 件（前 4: %s）" % (len(delta["missing"]), delta["missing"][:4]))
        else:
            d_ok, d_n = delta["ok"], delta["n"]
            d_ids = delta["ids"]
            miss_d = ["s%d_L%d" % (s, L) for s in seeds_expected for L in DELTA_ARMS
                      if s not in d_ok or L not in d_ok[s]]
            if miss_d:
                d_ok = None
                d_why.append("ruler3 缺 seed×臂 %d 件（前 4: %s）" % (len(miss_d), miss_d[:4]))
    if d_ok is not None:
        d_none = [(s, L, i) for s in d_ok for L in d_ok[s]
                  for i, v in d_ok[s][L].items() if v is None]
        if d_none:
            d_ok = None
            d_why.append("ruler3 上 strict 解析不出 %d 笔（前 3: %s）" % (len(d_none), d_none[:3]))
    score_d = {}
    if d_ok is not None:
        for L in DELTA_ARMS:
            vals = [d_ok[s][L][i] for s in seeds_expected for i in d_ids
                    if s in d_ok and L in d_ok[s] and i in d_ok[s][L]]
            score_d[L] = (sum(vals) / len(vals)) if vals else None
        if any(v is None for v in score_d.values()) or len(score_d) != len(DELTA_ARMS):
            d_ok = None
            d_why.append("ruler3 上 L∈%s 的 score 取不到" % (DELTA_ARMS,))
    mde_n = mde(d_n) if d_n else float("inf")
    delta_decidable = (d_ok is not None) and (mde_n <= DELTA)
    delta_A3_A0 = (score_d[48] - score_d[0]) if d_ok is not None else None
    shape = [score[L] for L in ARMS]
    # ⚠ **严格**比较：`反序` = 与预测的严格序（↑↑↓）相反，**平局不算反序**
    #   （平局应落 UNRESOLVED；若把平局判成反序，flat 会被误标成 LOSE）。
    # ⭐⭐ 2026-10-17 用户裁决（第二次，四臂起跑前）：反序支 = **严格反序 ∧ 6/6 seed 同向**。
    #   ① 聚合余量的方向必须与预测形状**严格相反**（平局不算）；
    #   ② 该余量必须在**全部 `REV_SEED_AGREE`（=6）个 seed** 上同向。
    #   ⛔ 缺一 ⇒ 不计入 `rev`（落 UNRESOLVED，⛔ 不判 LOSE）。
    #   ⚠ 幅度门已按裁决**撤出判决**（`REV_FLOOR` 保留为记录值 / 打印用）。
    #   ⚠ 诚实边界：1/64 是「6 seed 独立」下的地板；48 题尺由 6 个 seed 共用 ⇒ 题级共同成分
    #     使 seed 正相关 ⇒ **真实 FPR ≥ 1/64**。该边界写在预注册 §8（⛔ 不隐藏）。
    rev = []
    rev_margin = {"A1−A0": shape[1] - shape[0], "A2−A1": shape[2] - shape[1],
                  "A3−A2": shape[3] - shape[2]}

    # 逐 seed 的题级成功率（与 `score` 同一读法，⛔ 不另造尺）
    score_s = {}
    for s in seeds_expected:
        for L in ARMS:
            v = [ok_by_seed_arm[s][L][i] for i in item_cluster if i in ok_by_seed_arm[s][L]]
            score_s[(s, L)] = (sum(v) / len(v)) if v else None

    # 每条边：(名字, 左臂下标, 右臂下标, 期望方向) —— 期望 `A1>A0`、`A2>A1`、`A3<A2`
    EDGES = [("A1<A0", 0, 1, +1), ("A2<A1", 1, 2, +1), ("A3>A2", 2, 3, -1)]
    rev_detail = {}
    for name, ia, ib, expect_sign in EDGES:
        m = shape[ib] - shape[ia]
        direction_ok = (m * expect_sign < 0)          # 聚合余量与期望**严格相反**（平局 ⇒ False）
        n_same = 0
        for s in seeds_expected:
            a, b = score_s.get((s, ARMS[ia])), score_s.get((s, ARMS[ib]))
            if a is None or b is None:
                continue
            if (b - a) * expect_sign < 0:             # 该 seed 也同向反序（平局不算）
                n_same += 1
        seed_ok = (n_same >= REV_SEED_AGREE)          # ⭐ =6/6：全部 seed 同向
        rev_detail[name] = {"margin": m, "direction_ok": direction_ok,
                            "above_noise": abs(m) > REV_FLOOR,   # ⚠ 仅记录，⛔ 不参与判决
                            "n_same": n_same, "n_seeds": len(seeds_expected),
                            "seed_ok": seed_ok}
        if direction_ok and seed_ok:
            rev.append(name)

    out.update({
        "T": T, "score": score, "p_trend": p_trend, "n_trend": n_trend,
        "p_cluster": p_cl, "n_cluster": n_cl, "neff": len(usable), "d_k": dk,
        "per_seed_T": per_seed_T, "same_dir": same_dir,
        "delta_A3_A0": delta_A3_A0, "delta_decidable": delta_decidable, "mde": mde_n,
        "delta_label": d_label, "delta_n": d_n, "delta_why": d_why,
        "rev": rev, "rev_margin": rev_margin, "rev_detail": rev_detail,
    })
    out["win"] = (p_trend < alpha) and (p_cl < alpha) and same_dir
    # ⭐ 规矩 9 的自洽闸：若 WIN 成立而量程门说「2^-k ≥ α」，则 k 或 signflip 有一个算错了。
    #   ⛔ 静默取一个 —— 这是本件唯一能自证「量程门没有恒真」的地方。
    if out["win"] and out.get("headroom_short"):
        out["can_judge"] = False
        out["why"].append("⛔ 内部矛盾：量程门 k=%d ⇒ 2^-k=%.4g ≥ α=%.2f，而 signflip 给出 p_cluster=%.4g < α"
                          " ⇒ 必有其一算错" % (out["k_headroom"], out["p_min_cluster"], alpha, p_cl))
        return out
    # ⚠ Δ 支只在 **δ 可判** 时才参与 LOSE（⛔ δ 不可判 ≠ 「Δ 不显著」）
    out["delta_lose"] = bool(delta_decidable and delta_A3_A0 <= -DELTA)
    out["lose"] = (bool(rev)) or out["delta_lose"]
    out["secondary_ok"] = (delta_A3_A0 >= DELTA) if delta_decidable else None
    if out["win"] and out["lose"]:
        out["can_judge"] = False
        out["why"].append("⛔ 判据自相矛盾：WIN 与 LOSE 同时成立（T=%+.4f · rev=%s · Δ=%s）"
                          % (T, rev, ("%+.4f" % delta_A3_A0) if delta_A3_A0 is not None else "判不了"))
    return out


def load_ok_missing(ok_by_seed_arm, s, L):
    return s not in ok_by_seed_arm or L not in ok_by_seed_arm[s]


# ══════════════ 自证 ══════════════
def _h01(*parts):
    """确定性 [0,1)：⛔ 不用内建 hash()（str 的哈希每进程随机 ⇒ 自证不可复跑）。"""
    import hashlib
    b = repr(parts).encode("utf-8")
    return int(hashlib.sha256(b).hexdigest()[:8], 16) / 0xFFFFFFFF


def synthetic_ruler(n_clusters=16, per=15):
    """合成尺（⭐ 只喂靶）：与真尺**同一形状**（id / slots.sw / sub_axis）。"""
    items = [{"id": "syn_%02d_%03d" % (k, i), "sub_axis": SUB_AXIS,
              "slots": {"sw": "簇%02d" % k}} for k in range(n_clusters) for i in range(per)]
    return items, {"n": len(items), "clusters": n_clusters}


def _synth(ruler_items, c, kind, seeds=SEEDS):
    """造合成产物：kind ∈ {peak, flat, lose, monotone}。⭐ 只用于喂靶，⛔ 不进任何判决。"""
    item_cluster = {r["id"]: (r.get("slots") or {}).get("sw") for r in ruler_items}
    out = {}
    for s in seeds:
        out[s] = {}
        for j, L in enumerate(ARMS):
            ok = {}
            for r in ruler_items:
                # ⭐ 难度按【题】而不是按簇：否则整簇饱和（全对/全错）⇒ d_k 恒 0 ⇒ 检验退化
                base = 0.10 + 0.78 * _h01(r["id"])
                if kind == "peak":
                    lift = 0.20 * c[j]
                elif kind == "flat":
                    lift = 0.0
                elif kind == "monotone":      # 单调递增（对单峰预测是反序）—— 必须由**反序支**判 LOSE
                    lift = 0.06 * j
                elif kind == "weakmono":      # ⭐ 幅度极小但 **6/6 seed 一致** ⇒ 必须 **算反序**（新裁决）
                    lift = 0.012 * j
                elif kind == "seedflip":      # ⭐ 5/6 seed 同向（差一个）⇒ 必须 **⛔ 不算反序**（6/6 门）
                    si = SEEDS.index(s) if s in SEEDS else 0
                    lift = (0.10 if si < 5 else -0.02) * j
                else:                          # lose：⭐ 形状合法（↑↑↓）但 L=48 明显更差 ⇒ 只由 **Δ 支**判 LOSE
                    lift = [0.0, 0.06, 0.12, -0.55][j]
                ok[r["id"]] = (base + lift + 0.06 * (_h01(r["id"], s, L) - 0.5)) >= 0.5
            out[s][L] = ok
    return out, item_cluster


def selftest() -> int:
    c = C_FROZEN
    print("[SELFTEST] c（A5 §4.2 冻结）= %s" % c)
    fails = []
    try:                                    # ⚠ strict 口径的生产者不可用 ⇒ 后面几格全在赌
        _v1_verdict()
    except Exception as e:                  # noqa: BLE001
        print("  ❌ 口径·生产者不可导入：%s" % e)
        return 1

    # ⚠ `rc_of` 用**模块级**那一份（⛔ 不再在这里抄一遍 —— 两个 rc 定义会漂）

    def report(name, expect_rc, r, extra=""):
        rc = rc_of(r)
        okk = (rc == expect_rc)
        stat = ("  T=%+.4f p_trend=%.4f p_cl=%.4f" % (r["T"], r["p_trend"], r["p_cluster"])
                if "T" in r else "")
        print("  %s %-16s 期望 rc=%d 实得 rc=%d%s%s"
              % ("✅" if okk else "❌", name, expect_rc, rc, stat,
                 ("  ← " + " | ".join(r["why"][:2])) if not r["can_judge"] else extra))
        if not okk:
            fails.append(name)

    # ── ① 真尺 48 题 / 8 簇 + 合成【峰】⇒ **必须可判**（rc=0）
    #     ⭐ 这一格是「G8 不再是全局硬门」的**正面证据**：主出口地板 1/24 与 1/256 都 < α
    items, info = load_ruler()
    if items is None:
        print("[SELFTEST] ❌ 尺缺失：%s" % info)
        return 1
    ok48, ic48 = _synth(items, c, "peak")
    r48 = judge(ok48, ic48, c, SEEDS, info)
    report("真尺48题·峰", 0, r48,
           "  ← n=%d · 簇=%d · Δ支可判=%s" % (info["n"], info["clusters"], r48.get("delta_decidable")))

    # ── ② 设计尺（240 题 / 16 簇）上的四向喂靶
    #     ⚠ 每一格都要**红在指定的那一条支上**（⛔ 不是「总 rc 对了就算」）：
    #        · 单调 ⇒ 必须由【反序支】判 LOSE（`A3≥A2`），⛔ 不是靠 trend 不显著顺带 rc=1
    #        · LOSE ⇒ 必须由【Δ 支】判 LOSE（δ 可判），且**反序支必须为空**
    s_items, s_info = synthetic_ruler()
    for name, kind, expect in (("设计尺·峰", "peak", 0),
                               ("设计尺·平", "flat", 1),
                               ("设计尺·LOSE", "lose", 1),
                               ("设计尺·单调", "monotone", 1),
                               ("设计尺·弱反序", "weakmono", 1),
                               ("设计尺·seed分裂", "seedflip", 1)):
        ok, ic = _synth(s_items, c, kind)
        r = judge(ok, ic, c, SEEDS, s_info)
        report(name, expect, r, "  ← rev=%s Δ=%+.3f" % (r.get("rev"), r.get("delta_A3_A0", 0.0)))
        if kind == "monotone":
            branch_ok = ("A3>A2" in (r.get("rev") or []))
            print("     %s 单调支位：LOSE 必须由反序支起（rev=%s）" % ("✅" if branch_ok else "❌", r.get("rev")))
            if not branch_ok:
                fails.append("单调·支位")
        if kind == "lose":
            branch_ok = (bool(r.get("delta_decidable")) and not r.get("rev")
                         and r.get("delta_A3_A0") <= -DELTA)
            print("     %s LOSE支位：Δ 支（δ 可判）+ 反序支为空（Δ=%+.3f · rev=%s · δ可判=%s）"
                  % ("✅" if branch_ok else "❌", r.get("delta_A3_A0", 0.0),
                     r.get("rev"), r.get("delta_decidable")))
            if not branch_ok:
                fails.append("LOSE·支位")
        if kind == "flat":
            # ⭐ 噪声自证（已知该绿）：纯噪声下**不许有 6/6 同向的反序**。
            #    ⚠ 这条同时是 §8 诚实边界的探针：若它红了，说明「1/64 地板」在本合成件上不成立。
            mx = max(abs(v) for v in r.get("rev_margin", {"x": 0.0}).values())
            okk = not r.get("rev")
            print("     %s 6/6 门·纯噪声（该绿）：max|余量|=%.4f（噪声基线 %.3f 仅记录）⇒ rev=%s"
                  % ("✅" if okk else "❌", mx, REV_FLOOR, r.get("rev")))
            if not okk:
                fails.append("噪声余量")
        if kind == "weakmono":
            # ⭐ 新裁决的**正面**喂靶：幅度很小（≈0.012）但 6/6 seed 一致反序 ⇒ **必须**判 LOSE。
            #    （旧版幅度门会把它挡掉；幅度门已撤 ⇒ 这一格就是「撤门」的可测差别。）
            d = r.get("rev_detail", {}).get("A3>A2", {})
            okk = ("A3>A2" in (r.get("rev") or [])) and d.get("above_noise") is False
            print("     %s 微小但一致（该红）：余量=%+.4f < 噪声基线%.3f 而 6/6 同向 ⇒ rev=%s"
                  % ("✅" if okk else "❌", d.get("margin", 0.0), REV_FLOOR, r.get("rev")))
            if not okk:
                fails.append("微小但一致·6/6门")
        if kind == "seedflip":
            # ⭐ 跨 seed 门自证（已知该**不**红）：5/6 seed 同向 —— 正好卡在新门的边界外 ⇒ 不许判 LOSE
            #    （5/6 的精确 p=0.219，⛔ 不显著；这正是 6/6 必须收紧的理由）
            d = r.get("rev_detail", {}).get("A3>A2", {})
            okk = (not r.get("rev")) and (d.get("n_same") == 5) and (d.get("direction_ok") is True)
            print("     %s 跨seed门（该绿）：方向严格反=%s 但同向 %s/%s < %d ⇒ rev=%s"
                  % ("✅" if okk else "❌", d.get("direction_ok"), d.get("n_same"), d.get("n_seeds"),
                     REV_SEED_AGREE, r.get("rev")))
            if not okk:
                fails.append("seed分裂·跨seed门")

    # ── ③ 数据门：缺 seed ⇒ rc=2（G7）
    ok, ic = _synth(s_items, c, "peak", seeds=SEEDS[:5])
    report("缺seed(5)", 2, judge(ok, ic, c, SEEDS, s_info))

    # ── ④ 装置门（**主出口自己的地板**，⛔ 不是 G8）：4 簇 ⇒ 1/2^4=0.0625 ≥ α ⇒ rc=2
    tiny_items, tiny_info = synthetic_ruler(n_clusters=4, per=60)
    ok, ic = _synth(tiny_items, c, "peak")
    report("4簇装置不足", 2, judge(ok, ic, c, SEEDS, tiny_info))

    # ── ④-b ⭐ 量程门（规矩 9）：**有数据但对照臂饱和** ⇒ 必须 rc=2「量程不足」，⛔ 不是 rc=1「不显著」
    #     ⚠ 这一格是**双向夹逼**（准则 05）：k=4（地板 0.0625 ≥ α）必须红；k=5（0.03125 < α）必须**不**红。
    def _synth_head(n_cl, bad_cl, per=6):
        """前 `bad_cl` 个簇「有量程」（对照臂错一半），其余簇四臂全对（饱和）。"""
        its = [{"id": "h%02d_%02d" % (kk, ii), "sub_axis": SUB_AXIS,
                "slots": {"sw": "H%02d" % kk}} for kk in range(n_cl) for ii in range(per)]
        icl = {r["id"]: r["slots"]["sw"] for r in its}
        o = {}
        for s in SEEDS:
            o[s] = {}
            for L in ARMS:
                o[s][L] = {r["id"]: (kk >= bad_cl or L != ARMS[0] or ii % 2 == 0)
                           for r in its
                           for kk, ii in [(int(r["id"][1:3]), int(r["id"].split("_")[1]))]}
        return o, icl, {"n": len(its), "clusters": n_cl}

    for bad_cl, expect_rc in ((1, 2), (4, 2), (5, 1), (8, 1)):
        o, icl, inf = _synth_head(8, bad_cl)
        rr = judge(o, icl, c, SEEDS, inf)
        report("量程k=%d/8" % bad_cl, expect_rc, rr)
        pm = rr.get("p_min_cluster")
        band = (pm is not None and abs(pm - 2.0 ** (-bad_cl)) < 1e-12
                and rr.get("k_headroom") == bad_cl
                and bool(rr.get("headroom_short")) == (bad_cl < 5))
        print("     %s k=%s · p_min=%.5f（2^-k=%.5f）· headroom_short=%s"
              % ("✅" if band else "❌", rr.get("k_headroom"), pm or -1.0,
                 2.0 ** (-bad_cl), rr.get("headroom_short")))
        if not band:
            fails.append("量程门·k=%d 对拍" % bad_cl)
        if bad_cl == 1:
            note = " | ".join(rr.get("notes") or [])
            okk = ("量程不足" in note) and ("2^-1" in note)
            print("     %s 措辞：必须写「量程不足」且带 2^-k（%s）" % ("✅" if okk else "❌", note[:120]))
            if not okk:
                fails.append("量程门·措辞")

    # ── ⑤ 口径：strict 提取（⭐ 喂靶用**盘上实测到的那个 why 格式**，⛔ 不用我想象的格式）
    det = [{"id": "x1", "ok": True,  "why": "工具与参数都对（命中 args_any 之一: {'industry': '食品饮料'}）"},
           {"id": "x2", "ok": True,  "why": "工具与参数都对（命中 args_any 之一: {'industry': '白酒'}）"},
           {"id": "x3", "ok": False, "why": "工具对但参数不符"},
           {"id": "x4", "ok": True,  "why": "工具与参数都对"}]
    sw = {"x1": "食品饮料", "x2": "食品饮料", "x3": "食品饮料", "x4": "食品饮料"}
    got = details_to_ok(det, sw)
    want = {"lenient": {"x1": True, "x2": True, "x3": False, "x4": True},
            "strict":  {"x1": True, "x2": False, "x3": False, "x4": None}}
    okv = (got == want)
    print("  %s %-16s lenient=%s strict=%s"
          % ("✅" if okv else "❌", "口径·提取", got["lenient"], got["strict"]))
    if not okv:
        fails.append("口径·提取")

    # ── ⑥ 口径敏感必须**被看见**（⭐ 双向：已知坏=翻转要报，已知好=同判不许报）
    okl, icl = _synth(s_items, c, "peak")
    # 已知坏：lenient 是单峰（WIN），strict 因口语名全被丢弃 ⇒ 各臂同分 ⇒ 非 WIN
    strict_flat = {s: {L: dict(okl[s][ARMS[0]]) for L in ARMS} for s in SEEDS}
    raw_flip = {s: {L: {"lenient": okl[s][L], "strict": strict_flat[s][L]} for L in ARMS}
                for s in SEEDS}
    rp, rl, flip = dual(raw_flip, icl, c, SEEDS, s_info)
    okf = (flip is True and rc_of(rp) == 1 and rc_of(rl) == 0)
    print("  %s %-16s strict→rc=%d(%s) · lenient→rc=%d(%s) · flip=%s（期望 1/0/True）"
          % ("✅" if okf else "❌", "口径·翻转", rc_of(rp), verdict_word(rp),
             rc_of(rl), verdict_word(rl), flip))
    if not okf:
        fails.append("口径·翻转")
    # 已知好：两口径同一批 ok ⇒ 必须**不报**翻转（⛔ 只喂坏的一半 = 守卫变成恒报）
    raw_same = {s: {L: {"lenient": okl[s][L], "strict": okl[s][L]} for L in ARMS}
                for s in SEEDS}
    rp2, rl2, flip2 = dual(raw_same, icl, c, SEEDS, s_info)
    okn = (flip2 is False and rc_of(rp2) == 0 and rc_of(rl2) == 0)
    print("  %s %-16s strict→rc=%d · lenient→rc=%d · flip=%s（期望 0/0/False）"
          % ("✅" if okn else "❌", "口径·同判", rc_of(rp2), rc_of(rl2), flip2))
    if not okn:
        fails.append("口径·同判")
    # 已知坏：主判口径下有一题解析不出 ⇒ **rc=2**（⛔ 不许静默退回 lenient 把它判成 WIN）
    raw_none = {s: {L: dict(raw_same[s][L]) for L in ARMS} for s in SEEDS}
    raw_none[SEEDS[0]][ARMS[0]]["strict"] = dict(raw_same[SEEDS[0]][ARMS[0]]["strict"])
    raw_none[SEEDS[0]][ARMS[0]]["strict"][s_items[0]["id"]] = None
    rpn, rln, flipn = dual(raw_none, icl, c, SEEDS, s_info)
    okq = (rc_of(rpn) == 2 and rc_of(rln) == 0)
    print("  %s %-16s strict→rc=%d（%s）· lenient→rc=%d（期望 2 / 0）"
          % ("✅" if okq else "❌", "口径·解析不出", rc_of(rpn), verdict_word(rpn), rc_of(rln)))
    if not okq:
        fails.append("口径·解析不出")

    # ── ⑦ δ 支的可判性**是 n 的函数**（双向：48 ⇒ False，240 ⇒ True）
    okd = (mde(48) > DELTA) and (mde(240) <= DELTA)
    print("  %s %-16s MDE(48)=%.4f>δ · MDE(240)=%.4f≤δ"
          % ("✅" if okd else "❌", "δ支可判性", mde(48), mde(240)))
    if not okd:
        fails.append("δ支可判性")

    # ── ⑧ δ 三支的**仪器**（规矩 8）：240/16 的第二把尺 —— 四格双向喂靶
    #     ⭐ 隔离性：下面每一格的红/绿都只能由 `delta=` 这个参数造成；
    #        若实现退回「从主尺读 Δ」，第一格**不会**得到 Δ=−1（主尺 48 题 MDE 0.33 > δ ⇒ 判不了）。
    d_items, d_info = synthetic_ruler()                      # 240 题 / 16 簇
    d_peak, _ = _synth(d_items, c, "peak")
    d_lose, _ = _synth(d_items, c, "lose")
    d_ids = {r["id"] for r in d_items}
    sub = {s: {L: d_lose[s][L] for L in DELTA_ARMS} for s in SEEDS}
    ok_flat, ic_flat = _synth(items, c, "flat")              # 主尺 48：非 WIN（否则会撞「WIN∧LOSE 自相矛盾」）
    r = judge(ok_flat, ic_flat, c, SEEDS, info,
              delta={"ok": sub, "n": d_info["n"], "ids": d_ids})
    okd1 = (r["delta_lose"] is True and r["delta_A3_A0"] <= -DELTA
            and not r["rev"] and r["delta_label"] == "ruler3" and r["delta_n"] == 240)
    print("  %s %-16s Δ=%+.3f · 判 Δ支=%s · rev=%s · 仪器=%s n=%d（期望 Δ≤−δ / 判 Δ支 / rev 空 / ruler3 / 240）"
          % ("✅" if okd1 else "❌", "δ支·读第二把尺", r["delta_A3_A0"] or 0.0,
             r["delta_lose"], r["rev"], r["delta_label"], r["delta_n"]))
    if not okd1:
        fails.append("δ支·第二把尺")

    # 已知该绿：第二把尺也是峰 ⇒ δ 支达标、不误判 LOSE（⛔ 只喂坏的一半 = 守卫恒报）
    d_peak_sub = {s: {L: d_peak[s][L] for L in DELTA_ARMS} for s in SEEDS}
    ok_peak, ic_peak = _synth(items, c, "peak")
    r = judge(ok_peak, ic_peak, c, SEEDS, info,
              delta={"ok": d_peak_sub, "n": d_info["n"], "ids": d_ids})
    okd2 = (r["can_judge"] and r["win"] and not r["lose"] and r["delta_decidable"]
            and r["secondary_ok"] is True)
    print("  %s %-16s rc=%d(%s) · Δ=%+.3f · 次出口=%s（期望 0/WIN · Δ≥+δ · True）"
          % ("✅" if okd2 else "❌", "δ支·同峰", rc_of(r), verdict_word(r),
             r["delta_A3_A0"] or 0.0, r["secondary_ok"]))
    if not okd2:
        fails.append("δ支·同峰")

    # 已知坏·缺件：第二把尺缺 3 件 ⇒ δ 支判不了，**主出口照旧 WIN**（⛔ 不许外溢）
    r = judge(ok_peak, ic_peak, c, SEEDS, info,
              delta={"missing": ["s1_L0", "s1_L48", "s2_L0"], "n": 240})
    okd3 = (r["can_judge"] and r["win"] and not r["lose"]
            and r["delta_decidable"] is False and r["delta_A3_A0"] is None
            and bool(r["delta_why"]))
    print("  %s %-16s rc=%d(%s) · δ可判=%s · Δ=%s（期望 0/WIN · False · None）"
          % ("✅" if okd3 else "❌", "δ支·缺件不外溢", rc_of(r), verdict_word(r),
             r["delta_decidable"], r["delta_A3_A0"]))
    if not okd3:
        fails.append("δ支·缺件不外溢")

    # 已知坏·口径敏感：δ 支上 strict 判 LOSE 而 lenient 不判 ⇒ **flip 必须被看见**
    all_f = {i: False for i in d_ids}
    dflip = {s: {0: {"strict": d_peak[s][0], "lenient": d_peak[s][0]},
                 48: {"strict": dict(all_f), "lenient": d_peak[s][48]}} for s in SEEDS}
    raw_peak = {s: {L: {"strict": ok_peak[s][L], "lenient": ok_peak[s][L]} for L in ARMS}
                for s in SEEDS}
    rp, rl, flipd = dual(raw_peak, ic_peak, c, SEEDS, info,
                         delta_raw={"ok": dflip, "n": d_info["n"], "ids": d_ids})
    okd4 = (flipd is True and rp.get("delta_lose") is True and rl.get("delta_lose") is False)
    print("  %s %-16s strict Δ支=%s · lenient Δ支=%s · flip=%s（期望 True / False / True）"
          % ("✅" if okd4 else "❌", "δ支·口径敏感", rp.get("delta_lose"),
             rl.get("delta_lose"), flipd))
    if not okd4:
        fails.append("δ支·口径敏感")

    # ── ⑥ 口径门：生产者的 [CONTRAST] 必须与冻结值一致
    got, err = contrast_from_producer()
    same = (got is not None and
            all(abs(a - b) < 5e-4 for a, b in zip(got, C_FROZEN)))
    print("  %s %-16s 生产者=%s 冻结=%s%s"
          % ("✅" if same else "❌", "contrast", got, C_FROZEN, ("  ← " + err) if err else ""))
    if not same:
        fails.append("contrast")

    print()
    if fails:
        print("SELFTEST FAIL：%s" % fails)
        return 1
    print("SELFTEST PASS —— 4 条该绿的绿（真尺48题/设计尺峰·平·LOSE·单调 各自正确）"
          "+ 2 条判不了（缺 seed / 4 簇装置不足）+ δ 支可判性双向 + contrast 口径门"
          " + 口径 4 格（提取 / 翻转必报 / 同判不许报 / 解析不出⇒rc=2）"
          " + δ 仪器 4 格（读第二把尺 / 同峰 / 缺件不外溢 / 口径敏感）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    try:                                    # strict 口径的生产者（⛔ 不可用就不许判）
        _v1_verdict()
    except Exception as e:                  # noqa: BLE001
        print("[CALIBER] ❌ strict 口径生产者不可导入：%s ⇒ rc=2" % e)
        return 2
    items, info = load_ruler()
    if items is None:
        print("[RULER] ❌ %s ⇒ rc=2（判不了）" % info)
        return 2
    print("[RULER] sub_axis=%s 题数=%d 簇数=%d（G8 设计=%d/%d —— ⚠ 只约束 δ 三支）"
          % (SUB_AXIS, info["n"], info["clusters"], 240, 16))
    item_cluster = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}

    items_by_id = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}
    runs = {}
    missing = []
    for s in SEEDS:
        runs[s] = {}
        for L in ARMS:
            v = load_run(s, L, items_by_id)
            if v is None:
                missing.append("s%d_L%d" % (s, L))
            else:
                runs[s][L] = v
    if missing:
        print("[DATA] ❌ 缺 %d 件（前 6: %s）⇒ rc=2（判不了）" % (len(missing), missing[:6]))
        print("       约定：%s" % (RUNS / "s{seed}_ruler1_arms_L{L}.json"))
        return 2

    got, err = contrast_from_producer()
    if got is None:
        print("[CONTRAST] ❌ 口径取不到：%s ⇒ rc=2（⛔ 不拿记忆里的数继续判）" % err)
        return 2
    if not all(abs(x - y) < 5e-4 for x, y in zip(got, C_FROZEN)):
        print("[CONTRAST] ❌ 口径漂移：生产者=%s · 冻结=%s ⇒ rc=2（⛔ 判不了）" % (got, C_FROZEN))
        return 2
    c = got
    print("[CONTRAST] c（生产者 [CONTRAST] 行）=%s  Σc=%.1e  ‖c‖=%.6f"
          % (c, sum(c), sum(x * x for x in c) ** 0.5))

    # ── 口径读数（⭐ 规矩 7：strict 主判 · lenient 只报）────────────────────
    n_len = sum(1 for s in SEEDS for L in ARMS for i in item_cluster
                if runs[s][L]["lenient"].get(i))
    n_drop = sum(1 for s in SEEDS for L in ARMS for i in item_cluster
                 if runs[s][L]["lenient"].get(i) and runs[s][L]["strict"].get(i) is False)
    n_none = sum(1 for s in SEEDS for L in ARMS for i in item_cluster
                 if runs[s][L]["strict"].get(i) is None)
    print("[CALIBER] 主判=%s · lenient 通过 %d 笔（seed×臂×题）· 其中 strict 判否 %d 笔"
          "（= 命中了口语名）· strict 解析不出 %d 笔"
          % (PRIMARY_CALIBER, n_len, n_drop, n_none))

    # ── δ 三支的第二把尺（规矩 8）─────────────────────────────────────
    delta_raw, delta_note = load_delta_instrument()
    if delta_raw is None:
        print("[RULER-δ] ❌ %s ⇒ δ 三支判不了（⛔ 不拿主尺 48 题冒充；**主出口不受影响**）" % delta_note)
        delta_raw = {"missing": ["hard_ruler_v3 不存在：%s" % delta_note], "n": 0}
    elif delta_raw.get("missing"):
        print("[RULER-δ] ⚠ %s（%s）⇒ δ 三支判不了（主出口不受影响）"
              % (delta_note, delta_raw["missing"][:4]))
    else:
        print("[RULER-δ] hard_ruler_v3 %s · 只读 L∈%s（δ 支 = score(48)−score(0)）"
              % (delta_note, DELTA_ARMS))

    r, r_len, flip = dual(runs, item_cluster, c, SEEDS, info, delta_raw=delta_raw)
    print("[CALIBER] lenient 敏感性读数（⛔ 不改判）：score=%s  T=%+.4f  p_trend=%.4f  ⇒ %s"
          % ({L: round(v, 4) for L, v in r_len.get("score", {}).items()},
             r_len.get("T", float("nan")), r_len.get("p_trend", float("nan")),
             verdict_word(r_len)))
    if not r["can_judge"]:
        print("[JUDGE] ⛔ 判不了（⛔ 不是「无效应」）：")
        for w in r["why"]:
            print("   ·", w)
        if flip:
            print("[CALIBER] ⛔ 口径敏感：strict ⇒ 判不了 · lenient ⇒ %s（⛔ 不静默取一个）"
                  % verdict_word(r_len))
        return 2
    if flip:
        print("[CALIBER] ⛔ 口径敏感：strict ⇒ %s · lenient ⇒ %s（⛔ 不静默取一个 ⇒ rc=2）"
              % (verdict_word(r), verdict_word(r_len)))
    print("[MAIN①] trend T=%+.4f  p=%.4f（%d 种臂置换，地板 %.4f）"
          % (r["T"], r["p_trend"], r["n_trend"], 1.0 / r["n_trend"]))
    print("[MAIN②] 簇 d_k 符号翻转 p=%.4f（%d 簇 · %d 个符号组合，地板 %.4f）· "
          "**量程 k=%d/%d ⇒ 最小可达 2^-k=%.4g**（%s）"
          % (r["p_cluster"], r["neff"], r["n_cluster"], 1.0 / r["n_cluster"],
             r.get("k_headroom", -1), r["neff"], r.get("p_min_cluster", float("nan")),
             "⚠ **量程不足**：WIN 结构上不可达" if r.get("headroom_short") else "量程可用"))
    print("[MAIN③] 逐 seed T（仅稳健性门，⛔ 不称显著）=%s  同向=%s"
          % ({s: round(v, 3) for s, v in r["per_seed_T"].items()}, r["same_dir"]))
    print("[score] %s" % {L: round(v, 4) for L, v in r["score"].items()})
    if r["delta_decidable"]:
        print("[SECOND] Δ(A3−A0)=%+.4f（仪器=%s n=%d δ=%.2f · 只报不改判）· 次出口达标=%s"
              % (r["delta_A3_A0"], r["delta_label"], r["delta_n"], DELTA, r["secondary_ok"]))
    elif r["delta_A3_A0"] is None:
        print("[SECOND] Δ(A3−A0)=**判不了**：%s ⇒ δ 三支全判不了（⛔ 不是「不显著」；主出口不受影响）"
              % "；".join(r["delta_why"] or ["仪器不可用"]))
    else:
        print("[SECOND] Δ(A3−A0)=%+.4f ⇒ **判不了**（仪器=%s n=%d · MDE=%.3f > δ=%.2f · ⛔ 不是「不显著」）"
              % (r["delta_A3_A0"], r["delta_label"], r["delta_n"] or 0, r["mde"], DELTA))
    if r["rev"]:
        print("[LOSE支] 对预测形状（↑↑↓）的严格反序：%s（⭐ 严格反序 ∧ 跨 seed 同向 %d/%d）"
              % (r["rev"], REV_SEED_AGREE, len(SEEDS)))
    print("[LOSE支·逐边] %s（⚠ 噪声基线 %.3f 仅记录 · ⛔ 不参与判决）"
          % ({k: {"margin": round(v["margin"], 4), "方向严格反": v["direction_ok"],
                  "n_same": "%d/%d" % (v["n_same"], v["n_seeds"])}
              for k, v in r["rev_detail"].items()}, REV_FLOOR))
    if flip:
        # ⭐ 结论依赖口径 ⇒ ⛔ 不宣布（v1 实伤的形状：`Δ_lenient=−0.25 ⇒ LOSE` 而 `Δ_strict=+0.354`）
        print("RESULT: 口径敏感 ⇒ rc=2（strict=%s · lenient=%s · ⛔ 不静默取一个）"
              % (verdict_word(r), verdict_word(r_len)))
        return 2
    if r["win"]:
        print("RESULT: WIN（rc=0）")
        return 0
    if r["lose"] and not r["rev"]:
        print("RESULT: LOSE（rc=1 · 由 Δ≤−δ 支）")
    elif r["lose"]:
        print("RESULT: LOSE（rc=1 · 由反序支：%s）" % r["rev"])
    elif r.get("headroom_short"):
        # ⭐ 规矩 9：量程不足 ⇒ **判不了**（rc=2），⛔ 不许写成「不显著 / 无效应」
        print("RESULT: 判不了（rc=2 · **量程不足**）：对照臂只在 k=%d/%d 个簇上有失败 ⇒ "
              "最小可达 p=2^-%d=%.4g ≥ α=%.2f ⇒ 即使处理臂每题全对也判不出 WIN；"
              "LOSE 支（反序 / Δ≤−δ）也未成立 ⇒ ⛔ 本结论**不是**「不显著」，也**不是**「无效应」"
              % (r["k_headroom"], r["neff"], r["k_headroom"],
                 r["p_min_cluster"], ALPHA))
        return 2
    else:
        print("RESULT: UNRESOLVED（rc=1）")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
