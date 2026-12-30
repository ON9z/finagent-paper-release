# -*- coding: utf-8 -*-
"""S843 —— A 的运动是**扩散**还是**定向**？（零 GPU；P843-A 的量具）

## 预注册
`docs/research/marathon-20261103/P843-RECV-SIDE-FACTORIAL-PREREG-20261107.md` §1（含 §1.6 修订理由）
⛔ 判据在见到**任何区间数据之前**冻结。改写理由见 §1.6：等长窗口下两模型**数学上退化**，
   由 `P843 §1.6` 的数字表证明，⛔ 不是看了数据才改。

## 主判据（无自由参数）—— 增量夹角，但**必须带间隙**
把 A 看成 R^N 里的一个大向量（196 块，N ≈ 1.14e6）。取三次快照 a<m<b：

    u₁ = A(m) − A(a)      u₂ = A(b) − A(m)
    cosθ = ⟨u₁,u₂⟩ / (‖u₁‖‖u₂‖)

    **扩散**: cosθ = base(n, gap)   ← ⚠ **不是 0**，见下
    **定向**: cosθ = 1
    **混合**（漂移能量占比 ρ）: cosθ = base + ρ·(1 − base)

## ⚠⚠ 2026-11-07 22:3x 关键订正：扩散基线**不是 0**，是 0.313（原设计）
初版写「扩散 ⇒ cosθ = 0，零分布 sd = 1/√N」。**那条零分布是抽样零分布，前提是
「两个窗口的增量互相独立」—— 而 Adam 的 m 是 β1=0.9 的 EMA ⇒ 步方向本身是 AR(1)，
相邻两步相关 ≈0.9 ⇒ 相邻窗口**天生相关**。这是**偏**（bias），1/√N 再小也压不掉。

`_s845_angle_null_momentum_20261107.py` 实测（合成 AR(1)，20000 维 ×200 次，与解析式吻合到 0.001）：

| 设计（**四锚** a/m \| w/b） | 窗口 n | 间隙 gap | **纯扩散的 cos** | 抽样 sd |
|---|---:|---:|---:|---:|
| **原设计 160/180（相邻）** | 20 | 0 | **0.313** | 0.001 |
| 160/180 \| 220/240 | 20 | 40 | **0.0046** | 0.001 |
| 160/180 \| 240/260 | 20 | 60 | **0.0006** | 0.001 |
| 40 步相邻 | 40 | 0 | 0.150 | 0.001 |

⇒ 原设计会把**纯扩散读成「31% 漂移」**（312× 假阳性）。**⇒ 主判据改用 gap ≥ 3τ = 40 步的窗口对。**
解析式：`Cov = ρ^gap · Σ_{j=1}^{2n−1} min(j, 2n−j) ρ^j`，`Var = n + 2Σ(n−k)ρ^k`。

⚠⚠ **上表是「四锚」：两个窗口都长 n，中间 gap 步谁都不取。** 2026-11-07 23:1x 实伤：初版
`select_triples` 只给三个锚 `(a,m,b)`，把 `b−m` 整段当成第二个窗口 ⇒ 两窗长度 20 vs 60 不等，
且第二窗**紧贴**第一窗。自证 ⑧ 在同一份 AR(1) 纯扩散样本上实测：正确窗口 cos=0.0019（判扩散），
旧写法 cos=**0.1658**（判「混合 16% 漂移」）—— **86× 假阳性**，且没有任何报错。

⭐ 判别力（改后）：cos=1 距扩散基线 0.0046 有 **绝对跨度 0.995**，量级上无可争辩。

⚠⚠ **2026-11-07 22:4x 首次订正；⚠ 23:2x 再订正 —— 原写「真 sd 比 2.4e-4 大 75–170 倍 ⇒ 真实增量住在低维子空间」，**
**后半句是错的**（`_s851` 200 条**纯白**合成轨迹实测，见预注册 §6.11(i)）：
`cos` 的抽样 sd 由**有效维数**决定，不是参数总数 N。`pr_pooled` 逐块算 PR 再相加 ⇒ `N_eff = Σ_b PR_b`。

⛔ **但 `N_eff = Σ_b PR_b` 有一层秩天花板**：每块是 `(r, d_in)` ⇒ 单块最多 r=16 个奇异值
⇒ `PR_b ≤ 16` ⇒ `N_eff ≤ 196×16 = 3136` ⇒ **`sd_pr ≥ 1/√3136 = 0.01786`，与数据无关**。

| 分母 | 值 | 什么时候才是对的 |
|---|---:|---|
| `sd_iid = 1/√N` | 2.35e-4 | 增量在**向量化**意义上各向同性（白） |
| `sd_pr = 1/√(Σ_b PR_b)` | ≥ 0.0179（**地板**） | 增量集中在**跨块共同**的低维方向 |

⇒ ⛔ **「大 75–170 倍」是 `sd_pr` 的默认输出，⛔ 不是「低维」的证据**：实测 `z1` 用 max 尺子时
经验 sd = **0.116**，同一份 `T1` 换 `sd_iid` 就是 **1.045** ⇒ 白增量下 `sd_iid` 才对，
`sd_pr` 大 **9×**（`d_in=64`；按 `√(16·d_in/PR_b)` 外推真实块宽可达 ~60×）。

⚠ **后果（已写进预注册 §6.11(i)）**：A0 的 `|z1|>2` 在零假设上 **0/200 触发**、`3-` **结构性不可达**。
⛔ 但 `sd` 取 `max` 对 **A3** 是**安全方向**（更难判「有定向」）⇒ 判据不动。
A3 的可分辨下限是 **`f* = 8·sd/(1−base)` = 14.4%**（`thr=8`；`1/√N` 分母下本应 0.19%）
—— ⛔ 不是 2–3·sd、也不是「≥10%」（初版这里两个数都写错了）。
⚠ `PR_u` **尚未量真值**（需两份快照；`step_180` 落地后第一件事就是量它，按 d_in 分两类报分布）。
⚠ `boot_sd`（块间重抽）抓**块间**异质，抓不到**块内**相关；**块相关时它偏小** ⇒ 它单独判不了「有没有共同方向」。
⚠ 剩余风险：base 依赖「ρ=β1 且梯度的时间结构是白的」这个模型；若真梯度另有时间相关，base 会偏。
⇒ 判据留**绝对地板 0.01** —— 但 ⚠ 它在本例**非约束**（`8·sd ≥ 0.143`，是它的 14–26 倍）。

## 副判据（要有 lr 序列）—— 嵌套窗口的位移标度
同一锚点、不同长度：定向预测 ‖Δ‖² ∝ (Σlr)²，扩散预测 ∝ Σlr²。
⚠ **实测两者只差 3.0×**（见 §1.6 表）⇒ 只作**一致性复核**，⛔ 不单独下结论。

## 自证（⛔ 少一条就不许读真实数据）
  ① 纯扩散合成轨迹 ⇒ cosθ ≈ 0
  ② 纯定向合成轨迹 ⇒ cosθ ≈ 1
  ③ 混合 ρ=0.5      ⇒ cosθ ≈ 0.5
  ④ 尺子坏掉时它必须变红：喂「同一份快照三次」⇒ 增量恒为 0 ⇒ 必须报「不可判」而不是 cos=0

    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s843_trajectory_diffusion_20261107.py --selftest
    $P -X utf8 scripts/_s843_trajectory_diffusion_20261107.py \
        --traj logs/tmp/_mc4/_traj_C --log logs/tmp/_mc4/_s763_pair_train.log
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import pathlib
import re
import sys

import torch

REPO = pathlib.Path(__file__).resolve().parents[1]
MODS = ["self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
        "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj"]
E_AINIT2_PER_BLOCK = 16.0 / 3.0       # peft kaiming_uniform(a=√5)：每元 var=1/(3 d_in) ⇒ 整块 16/3


def _load840():
    p = REPO / "scripts/_s840_adapter_pairwise_20261107.py"
    spec = importlib.util.spec_from_file_location("_s840", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ───────────────────────── 核心估计量 ─────────────────────────
def cos_between(u1: dict, u2: dict, keys=None):
    """把若干块的增量拼成一个大向量，返回 (cos, N, 能量)。⛔ 不按模块平均后平均夹角。"""
    keys = keys or sorted(set(u1) & set(u2))
    dot = n1 = n2 = ncoord = 0.0
    for k in keys:
        a, b = u1[k], u2[k]
        dot += float((a * b).sum())
        n1 += float((a * a).sum())
        n2 += float((b * b).sum())
        ncoord += a.numel()
    if n1 <= 0 or n2 <= 0:
        return None, ncoord, (n1, n2)
    return dot / math.sqrt(n1 * n2), ncoord, (n1, n2)


def per_module_cos(u1: dict, u2: dict):
    out = {}
    for k in sorted(set(u1) & set(u2)):
        c, n, e = cos_between({k: u1[k]}, {k: u2[k]})
        if c is not None:
            out[k] = (c, n, e)
    return out


def block_terms(u1: dict, u2: dict):
    """每块只留 3 个标量 `(⟨a,b⟩, ‖a‖², ‖b‖²)` —— 池化 cos 的**充分统计量**。
    ⇒ 之后的重抽/分层都能在这 196×3 上做，⛔ 不必再碰 1.8e7 维。"""
    out = []
    for k in sorted(set(u1) & set(u2)):
        a, b = u1[k], u2[k]
        d = float((a * b).sum())
        n1 = float((a * a).sum())
        n2 = float((b * b).sum())
        if n1 > 0 and n2 > 0:
            out.append((d, n1, n2))
    return out


def pr_pooled(u):
    """增量的**参与比**（逐块算再相加）⇒ 池化 cos 的有效维数 `N_eff = Σ_b (Σσ²)²/Σσ⁴`。

    ⚠ 用**增量** `u = A(t) − A(o)` 的谱，⛔ 不是 `A` 本身的谱（`PR_A≈5` 是静态矩阵的事，
    与 cos 的零分布**不是一回事**）。
    ⚠ 每块是 `(r, d_in)` ⇒ 最多 r=16 个奇异值 ⇒ 单块 PR_b ≤ 16，`N_eff ≤ 196×16 = 3136`。

    为什么需要它：`1/√N`（N=18,120,704）是**满秩各向同性**的假想值。真实增量住在低维子空间里，
    抽样 sd 的量级是 `1/√N_eff` —— 实测可差 75–170 倍（见文件头 ⚠⚠ 那条）。
    ⛔ 拿 `1/√N` 报 z 值会把「1.5 sd」说成「200 sd」。
    """
    tot = 0.0
    for _, v in u.items():
        a = v if v.dim() == 2 else v.reshape(v.shape[0], -1)
        sv = torch.linalg.svdvals(a.double())
        s2 = float((sv * sv).sum())
        s4 = float(((sv * sv) ** 2).sum())
        if s4 > 0:
            tot += s2 * s2 / s4
    return tot


def boot_sd(terms, reps=400, seed=17):
    """**按整块有放回重抽**得到的 cos 经验 sd。

    ## 为什么必须有它（红队 §6 的真身）
    主判据一直用 `sd = 1/√N`（N=1.8e7）。这条只有在「196 块的更新方向在 1.8e7 维里近乎各向同性」
    时才成立。若真实更新集中在少数几个方向上（例如每块只有 ~5 个有效行方向），
    有效维数就远小于 N，`1/√N` 会**低报 sd 几百倍**，8σ 阈值随之变成一句空话。
    ⛔ 我不去猜有效维数 —— 直接**量**：把 196 块当重抽单位。

    ⚠ 它**只**捕获「块与块之间」的异质/相关，⛔ **不**捕获「块内」相关（块内已由 §1.9(d)
    的有效秩 PR≈5 单独量过）。两类相关性相加的完整界仍缺一块，写在报告里。

    回归性自证（自证 ⑨）：iid 数据上它必须回到 1/√N 的 0.3–3 倍；让一块独占 99.99% 能量时，
    它必须**膨胀 ≥3 倍** —— 否则这个估计量对「集中」失明。
    """
    n = len(terms)
    if n < 8:
        return None
    g = torch.Generator().manual_seed(seed)
    T = torch.tensor(terms, dtype=torch.float64)
    idx = torch.randint(0, n, (reps, n), generator=g)
    s = T[idx].sum(1)
    cos = s[:, 0] / (s[:, 1] * s[:, 2]).sqrt()
    return float(cos.std(unbiased=True))


def sd_floor(u1, u2, N):
    """**一处**定义 `cos` 的抽样 sd 下界 —— 三个通路**全部**走这里。

    ## 为什么要有这个函数（2026-11-07 22:3x 的自我纠错）
    我先前把 `sd_pr`（参与比上界）只加进了**四锚探索**那一处，而**主判据那一处没加**
    （核对准则 23：「这条判据该用在哪几处？我用了几个？」—— 我当时用了 1/3）。
    三处各写一份 `sd = max(...)`，就必然再漂一次 ⇒ **收成一个函数**。

    三路取 `max`，**单向收紧**：只会更难判「有定向」，⛔ 不会放松任何既有判据。
      · `sd_iid = 1/√N` —— 满秩各向同性的**下界**（N=1.8e7 时约 2.4e-4，通常小到没用）
      · `sd_boot` —— **块间**有放回重抽（抓块与块的异质）
      · `sd_pr = 1/√N_eff` —— **块内**低维（抓块内相关）。⚠ 取两窗 PR 的**较小者**
        ⇒ `N_eff` 较小 ⇒ `sd` 较大 ⇒ 保守的一侧。

    ⚠ 三者都抓不全：`sd_boot` 看不见块内，`sd_pr` 看不见块间。取 `max` 是**已知最紧的下界**，
    ⛔ 不是「完整的界」（完整界仍缺一块，写在报告里）。

    ⛔ `if sd_emp` 这种真值判断会把「恰好等于 0.0 的 sd」当成缺失 —— 一律用 `is not None`。
    """
    if N is None or N <= 0 or not u1 or not u2:
        return {"sd": None, "sd_iid": None, "sd_boot": None, "sd_pr": None, "neff": 0.0}
    sd_iid = 1.0 / math.sqrt(N)
    sd_boot = boot_sd(block_terms(u1, u2))
    neff = min(pr_pooled(u1), pr_pooled(u2))
    sd_pr = 1.0 / math.sqrt(neff) if neff > 0 else None
    cand = [x for x in (sd_iid, sd_boot, sd_pr) if x is not None]
    return {"sd": max(cand) if cand else None, "sd_iid": sd_iid,
            "sd_boot": sd_boot, "sd_pr": sd_pr, "neff": neff}


def var_walk(n, rho=0.9):
    """AR(1) 增量下**累积位移**在 n 步处的方差（单位增量方差）。
    `W_n = Σ_{s=1..n} u_s`，`u_s = ρu_{s−1} + ε` ⇒ `Var(W_n) = n + 2Σ_{j=1}^{n−1}(n−j)ρ^j`。
    ⚠ 与 `momentum_baseline` 里的 `var` 是**同一个式子**（那里只是把它当分母）——
    抄成两份会漂，所以单列成一个函数。"""
    return n + 2.0 * sum((n - k) * rho ** k for k in range(1, n))


def cov_walk(t, u, rho=0.9):
    """两个**时刻**的累积位移之间的协方差：`Σ_{i=1..t} Σ_{j=1..u} ρ^{|i−j|}`。

    ## ⚠⚠ 这里有一个我**推错又被测出来**的地方（2026-11-07 · 自证 ⑩ 当场抓住）
    我先写成 `Cov(W_t,W_u) = Var(W_t)`，理由是「增量平稳」。**这是错的**：
    那条只在增量**白**的时候成立。ρ>0 时 `u−t` 段里每个新增量与前面**全部** t 个增量正相关，
    ⇒ `Cov > Var_t`。实测：t=20,u=80 时我要的 null 是 0.407，真值是 **0.5516**，
    模拟出来的 cos 是 **0.535** —— 公式错，且方向恰好是**把真信号读成「比随机游走更连贯」**（假阳性）。

    ⛔ 反例说明为什么不能靠推导了事：`momentum_baseline()` 里那个 `var` 也用同一个式子，
    但那里它是**窗口内**的方差，用法不同。**同一个式子在不同组合下含义不同** ⇒ 必须逐处重算。
    """
    if u < t:
        t, u = u, t
    s = 0.0
    for i in range(1, t + 1):
        s += (1.0 - rho ** i) / (1 - rho) + rho * (1.0 - rho ** (u - i)) / (1 - rho)
    return s


def walk_null(t, u, rho=0.9):
    """纯随机游走（AR(1) 增量）下 `cos(W_t, W_u)` 的期望值。
    ⛔ **仅在步长恒定时可用** —— 真实训练的步长是 `lr_s × 单位方向`，lr 在 cosine 衰减，
    末尾窗口的步长只有开头的 1/20 ⇒ 必须用 `cov_walk_lr`（下面那个）。"""
    if u < t:
        t, u = u, t
    return cov_walk(t, u, rho) / math.sqrt(var_walk(t, rho) * var_walk(u, rho))


def cov_walk_lr(lrs, o, t, u, rho=0.9):
    """**步长随 lr 变**时的累积位移协方差：`Σ_{i=o+1..t} Σ_{j=o+1..u} lr_i·lr_j·ρ^{|i−j|}`。

    ## 为什么不能再用 `cov_walk`（2026-11-07 实测抓到的**第二个**同类错误）
    `cov_walk` 假设每步增量方差相同。真实训练里 `Δθ_s = lr_s · u_s`，lr 在 cosine 衰减。
    ⛔ 后果不是「差一点」：本仓的 lr 日程下 `null` 从 0.797 掉到 0.552（差 0.245）——
    于是**纯扩散的样本会被判成「有定向成分」**。B 侧通路第一版正是这样，
    在**逐位可控的纯扩散合成轨迹**上把 9 个 (t,u) 对里的 9 个全判成「更连贯」。
    ⇒ 抓出它的不是推导，是让合成样本走完**整条生产通路**（自证只喂内存数据，永远到不了这里）。

    ## 缺失
    任一需要的步缺 lr ⇒ 返回 None（⛔ 不许跳过缺失步把和算小 —— 那会把 null 压低、把样本推向「更连贯」）。
    """
    if not lrs:
        return None
    if u < t:
        t, u = u, t
    for k in range(o + 1, u + 1):
        if k not in lrs:
            return None
    s = 0.0
    for i in range(o + 1, t + 1):
        li = lrs[i]
        for j in range(o + 1, u + 1):
            s += li * lrs[j] * rho ** abs(i - j)
    return s


def walk_null_lr(lrs, o, t, u, rho=0.9):
    """`cos(W_t, W_u)` 在「步长 ∝ lr、步方向 AR(1)」下的期望值。缺 lr ⇒ None。"""
    if u < t:
        t, u = u, t
    vt = cov_walk_lr(lrs, o, t, t, rho)
    vu = cov_walk_lr(lrs, o, u, u, rho)
    cv = cov_walk_lr(lrs, o, t, u, rho)
    if vt is None or vu is None or cv is None or vt <= 0 or vu <= 0:
        return None
    return cv / math.sqrt(vt * vu)


def b_local_cos(traj, steps, s840, lrs, rho=0.9):
    """**B 侧累积位移的局部夹角** —— 借自 *Model Organisms for Emergent Misalignment*
    （OpenReview `ThW5hvKgWx`，ICLR 2026）：他们的 Figure 25 用「local cosine similarity of the
    B vector across the training path」发现 **第 180 步附近出现一次旋转**（相位跃迁）。

    ## 为什么它是一条**独立**通路（不是主判据的重复）
    主判据比的是**两个窗口的增量**，本条比的是**两个时刻的累积位移**，
    零假设 `cos(W_t,W_u) = Cov(t,u)/√(Var_t·Var_u)`，Cov 用 `cov_walk_lr`（步长 ∝ lr）。
    两条通路对「噪声是什么形状」做的是同类假设，但对**统计量**完全不同
    ⇒ 仍是第二条读数，但⛔ 不是「不依赖任何模型」。

    ## ⚠⚠ 这条 null 我改过两次，两次都是同一个根因（2026-11-07 一手）
    ① `√(Var_t/Var_u)`（假设 `Cov=Var_t`）—— 只在增量**白**时成立；ρ>0 时有正交叉项。
       实测：20→80 错式给 0.407、真值 0.552、模拟 0.535。
    ② `cov_walk`（AR(1)、**步长恒定**）—— 又漏掉 lr 衰减。真实训练末尾 lr 只有开头 1/20。
       实测：本仓日程下 null 应为 0.797，`cov_walk` 给 0.552；后果是**纯扩散合成轨迹上
       9 个 (t,u) 对全部被判成「比随机游走更连贯」**（假阳性 9/9）。
    ⇒ 两次都是「默认增量同分布」，一次漏在时间维度（自相关），一次漏在幅度维度（lr 衰减）。
    ⭐ 抓出 ② 的不是自证（自证只喂内存数据），是**让合成样本走完整条生产通路**。

    ## ⛔ 本条最容易读错的地方：**cos 高不代表定向**
    随机游走下这条 cos 本来就有 0.4–0.9（原点取最早那份后，t/u 都很小）。所以：
    ⛔ **必须减掉 null 再判**。`cos=0.80` 在 null=0.87 处恰恰是「比随机游走还散」。
    这正是原论文要加「magnitude threshold」的原因（原文：后期 norm 增长变慢时 cos 会被噪声主导）。

    ## 原点取 **最早那份 checkpoint**（⛔ 不假设 B₀=0）
    这样对「这条臂是不是从头训的」不做假设 —— 若它 resume 过，B₀≠0 也照样成立。
    """
    o = steps[0]
    out = []
    def loadB(s):
        _, P = s840.load(traj / ("step_%d" % s))
        d = {k: v["B"].double() for k, v in P.items() if v.get("B") is not None}
        del P
        return d
    Bo = loadB(o)
    for u in steps[1:]:
        Bu = loadB(u)
        du = {k: Bu[k] - Bo[k] for k in Bo}
        nu = {k: float((du[k] * du[k]).sum()) for k in du}
        del Bu
        for t in steps[1:]:
            if t >= u:
                continue
            Bt = loadB(t)
            dt = {k: Bt[k] - Bo[k] for k in Bo}
            del Bt
            c, N, _ = cos_between(dt, du)
            if c is None:
                out.append({"origin": o, "t": t, "u": u, "cos": None, "null": None,
                            "sd": None, "z": None, "verdict": "A3 不可判（增量为零/缺失）"})
                del dt; continue
            # ⚠ 三路 sd 一律走 `sd_floor` —— ⛔ 不在这里另写一份 max()（准则 23）
            _s = sd_floor(dt, du, N)
            sd_i, sd_b, sd_pr, neff, sd = (_s["sd_iid"], _s["sd_boot"],
                                           _s["sd_pr"], _s["neff"], _s["sd"])
            # 判据用 **lr 加权** null；恒定步长的 null 只列出作对照
            null = walk_null_lr(lrs, o, t, u, rho)
            null_unit = walk_null(t - o, u - o, rho)
            if null is None:
                out.append({"origin": o, "t": t, "u": u, "cos": c, "null": None,
                            "null_unit": null_unit, "sd": sd, "z": None,
                            "verdict": "A3 不可判（日志缺 lr ⇒ null 算不出，⛔ 不是「无信号」）",
                            "sd_iid": sd_i, "sd_boot": sd_b, "sd_pr": sd_pr, "neff": neff,
                            "norm2_t": sum(float((dt[k] * dt[k]).sum()) for k in dt),
                            "norm2_u": sum(nu.values())})
                del dt
                continue
            z = (c - null) / sd
            d0 = abs(c - null)
            if d0 < 8.0 * sd or d0 < 0.01:
                v = "随机游走成立（与 null 差 %.1f sd，<1%% 地板外无信号）" % (d0 / sd)
            elif z > 0:
                v = "**比随机游走更连贯**（+%.1f sd）⇒ 有定向/旋转成分" % z
            else:
                v = "**比随机游走更散**（%.1f sd）⇒ 方向本身在转" % z
            n_t = sum(float((dt[k] * dt[k]).sum()) for k in dt)
            out.append({"origin": o, "t": t, "u": u, "cos": c, "null": null,
                        "null_unit": null_unit, "sd": sd,
                        "z": z, "verdict": v, "sd_iid": sd_i, "sd_boot": sd_b, "sd_pr": sd_pr, "neff": neff,
                        "norm2_t": n_t, "norm2_u": sum(nu.values())})
            del dt
    del Bo
    return out


def momentum_baseline(n, gap, rho=0.9):
    """纯扩散（步方向为 AR(1)，ρ=β1）下两个窗口的**期望 cos**。
    ⚠ 不是 0。推导 + 实测见 `_s845`。n=窗口步数，gap=窗口之间空过的步数。"""
    var = n + 2.0 * sum((n - k) * rho ** k for k in range(1, n))
    cov = rho ** gap * sum(min(j, 2 * n - j) * rho ** j for j in range(1, 2 * n - 1))
    return cov / var


def per_block_scan(u1: dict, u2: dict, base: float, thr=6.0):
    """**逐块**（196 个）的 cos 分布 —— 次级分层视图。

    ## 为什么必须有这一列（准则 [25]：一个池化数会藏住结构）
    池化 cos 只给一个数。同一个 cos=0.05 有两种完全不同的世界：
      (i) 196 块**每块**都 cos≈0.05（弥散的小漂移）；
      (ii) 10 块 cos≈1、186 块 cos≈0（**少数块强定向**，其余纯扩散）。
    ⇒ 池化值把 (ii) 压成 (i)。这一列把它们分开。
    ⛔ **它不能推翻主判据**：池化判「扩散」而这里发现 ≥1 块 >6σ ⇒ 报「矛盾，须查」，
       ⛔ 不是改判成「定向」。理由：196 次检验即使做了 Bonferroni，单块证据也远比池化弱
       （单块 sd 是池化的 √(196×) 倍）。

    纯扩散下 sd = 1/√n_block（n_block = 16×3584 或 16×18944），z = (cos − base)·√n_block。
    196 块在 6σ 外的**期望个数 ≈ 1.9e-7** ⇒ 只要出现 1 个就值得查。
    """
    out = []
    for k in sorted(set(u1) & set(u2)):
        c, n, _e = cos_between({k: u1[k]}, {k: u2[k]})
        if c is None:
            continue
        out.append((k, c, n, (c - base) * math.sqrt(n)))
    return out


def select_triples(steps, min_gap=40):
    """挑出 **(两个等长窗口 + 中间空过 ≥min_gap 步)** 的四元组 `(a, m, w, b, n, gap)`。

        u₁ = A(m) − A(a)        n = m − a 步
        u₂ = A(b) − A(w)        n = b − w 步  ← **必须同样长**
        中间空过 gap = w − m 步（⛔ 这 gap 步既不进 u₁ 也不进 u₂）

    ## ⚠⚠ 2026-11-07 23:1x 实伤：初版**没有 w**，把间隙并进了第二个窗口
    初版写 `u₂ = A(b) − A(m)`，参数 `gap = b − m − n`。于是 (160, 180, 240) 被当成
    「u₁ 20 步、u₂ **60** 步、gap 40」——**两窗不等长**，而 `momentum_baseline(n, gap)`
    的前提是**两窗同长 n**（见 `_s845`：窗口是 [0,20) 与 [60,80)，不是 [0,20) 与 [20,80)）。
    ⇒ 那样算出来的 `base` 与真实零分布无关，且第二个窗口**紧贴**第一个窗口 ⇒ 动量偏回升到 ≈0.18。
    ⛔ 正解是 **4 个锚点**：间隙是一段**谁都不取**的步。

    ⛔ 间隙不足就不出四元组 —— 由调用方报 A5 不可判，⛔ 不用相邻窗口兜底。"""
    S = set(steps)
    out = []
    for i, a in enumerate(steps):
        for m in steps[i + 1:]:
            n = m - a
            for w in steps:
                if (w - m) < min_gap:
                    continue
                b = w + n
                if b in S:
                    out.append((a, m, w, b, n, w - m))
    return sorted(set(out))


def verdict_from_cos(cos, N, base=0.0, thr=8.0, floor=0.01, sd=None):
    """判据：**抽样** sd = 1/√N，但扩散基线 = base（⛔ 不是 0）。
    ⛔ 必须同时满足「离 base 超过 thr 个 sd **且** 超过绝对地板 floor」才算「不是扩散」
    —— 因为 base 本身带模型不确定性。其余 = 混合/不可判（⛔ 不许二选一硬分）

    `sd=` 可覆盖 1/√N：由调用方传入**实测**的经验 sd（`boot_sd` 的块重抽）。
    ⚠ 取 `max(1/√N, boot)` —— 1/√N 是**各向同性下的下界**，实测值只能比它大；
    用 max 保证这次改动**单向收紧**（只会更难判「定向」），⛔ 不会放松既有判据。"""
    if cos is None:
        return "A3 不可判（增量为零/缺失）"
    sd = sd if sd is not None else 1.0 / math.sqrt(N)
    d0 = abs(cos - base)
    z0 = d0 / sd                       # 距「扩散」
    z1 = abs(1.0 - cos) / sd           # 距「定向」
    if z0 < thr or d0 < floor:
        return "A1 扩散成立（cos=%.5f，基线 %.4f，差 %.5f）" % (cos, base, d0)
    if z1 < thr:
        return "A2 定向成立（cos=%.5f，离 1 仅 %.1f sd）" % (cos, z1)
    rho = (cos - base) / (1.0 - base) if base < 1 else float("nan")
    return ("A4 混合（cos=%.5f，基线 %.4f，差 %.1f sd）⇒ 漂移能量占比 ≈ %.3f"
            % (cos, base, z0, rho))


# ───────────────────────── lr 序列（副判据用）─────────────────────────
def parse_lr(log_path: pathlib.Path, total=264):
    rows = []
    for ln in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.search(r"opt_step (\d+)/(\d+) .*?lr=(\S+)", ln)
        if m:
            rows.append((int(m.group(1)), float(m.group(3))))
    if not rows:
        return {}
    segs, cur = [], [rows[0]]
    for r in rows[1:]:
        if r[0] <= cur[-1][0]:
            segs.append(cur); cur = [r]
        else:
            cur.append(r)
    segs.append(cur)
    return {s: lr for (s, lr) in segs[-1]}


def lr_mass(lrs, lo, hi, rho=0.9, tail=80):
    """窗口 `(lo, hi]` 的 lr 质量：`Σlr`、`Σlr²`、**动量加权质量** `Σ_j W_j²`，外加缺失步数。

    ## 为什么要有第三个数（2026-11-07 实测，⛔ 不是推导）
    位移是 `u_win = Σ_{s∈win} lr_s · u_s`，而 `u_s = Σ_{j≤s} ρ^{s−j} g_j`（Adam 一阶动量）
    ⇒ `u_win = Σ_j W_j g_j`，`W_j = Σ_{s=max(j,lo+1)}^{hi} lr_s ρ^{s−j}`。
    `g` 各步独立、尺度恒定时 `Var(u_win) ∝ Σ_j W_j²`。

    ⚠⚠ 我最初按 prereg 写的 `√Σlr²`（白增量）在**高 lr 窗**近似成立，在**低 lr 窗系统性偏低** ——
    因为 j 可以小到 `lo` 之前，`ρ^{lo+1−j}` 那一截在 lr 很小的窗口里占比很大。
    实测（iid 梯度 + AR(1) 动量模拟，D=4096，n=120 次）：

        pair                实测       √Σlr²      Σ_j W_j²(j≤lo，窗内)   Σ_j W_j²(j 从 1)
        180-200 / 240-260   22.050    19.244     25.523                 **22.057**  ← 0.03% 内
        160-180 / 220-240    6.801     6.589      7.179                 **6.801**   ← 精确
        160-180 / 240-260   34.088    29.646     39.783                 **34.088**  ← 精确

    ⇒ 用 `Σ_j W_j²`（j 从 1）。⚠ 与 `√Σlr²` 相差 **+34%**（主对比对 180-200 / 240-260 是 +14.7%），
    都超出 ±20% 带 ⇒ **不改基准的判据会对主对比对恒定报「失配」**（准则 06：恒红的判据＝尺子错）。

    ## 鲁棒性（已实测）
    比值对 ρ 不敏感：ρ=0.80/0.90/0.95 时主对比对是 21.09 / 22.06 / 22.75（±4%，远窄于 ±20% 带）
    ⇒ 这条核验不靠「ρ 恰好等于 0.9」。

    ## 缺失
    `tail` 步以前的分母 `ρ^{>80} < 2e-4`，截断无害；但**窗口内**缺步必须报，⛔ 不许当 0 补
    （同族：[[work-style-absent-at-one-path-is-not-absent]]）。
    """
    if not lrs:
        return None
    s = q = 0.0
    miss = 0
    for k in range(lo + 1, hi + 1):
        v = lrs.get(k)
        if v is None:
            miss += 1
            continue
        s += v
        q += v * v
    j0 = max(1, lo + 1 - tail)
    m = 0.0
    for j in range(j0, hi + 1):
        W = 0.0
        for k in range(max(j, lo + 1), hi + 1):
            v = lrs.get(k)
            if v is None:
                continue
            W += v * rho ** (k - j)
        m += W * W
    return {"sum_lr": s, "sumsq_lr": q, "sumsq_mom": m, "miss": miss,
            "miss_tail": sum(1 for k in range(j0, lo + 1) if k not in lrs)}


# ───────────────────────── 合成自证 ─────────────────────────
def synth_traj(kind, steps, nblocks=196, seed=3, drift_frac=0.5, scale=1e-4):
    """kind: diff | dir | mix | frozen。返回 {step: {块名: 张量}}，每块形状 (16,64)（自证用小尺寸即可）"""
    g = torch.Generator().manual_seed(seed)
    r, d = 16, 64
    A = {}
    for i in range(nblocks):
        A[i] = torch.randn(r, d, generator=g, dtype=torch.float64) / math.sqrt(3 * d)
    drift = {i: torch.randn(r, d, generator=g, dtype=torch.float64) for i in range(nblocks)}
    # ⚠ 2026-11-07 实伤（自证当场抓住）：第一版把 drift 归一成**单位范数**，
    #   而每步噪声的范数 ≈ scale·√(r·d)。在 r·d=1024 维里，单位漂移只占噪声能量的 1/1024
    #   ⇒ 真值 0.5 的混合被判成 cos=0.0018（差 0.498）。**错的不是估计量，是合成器**。
    #   正解：让 ‖drift‖ 与噪声同尺度 ⇒ ‖drift‖ = scale·√(r·d)·√(ρ/(1−ρ))，此时 cosθ = ρ 精确成立。
    #   ⇒ 让 ‖drift‖ = scale·√(r·d)（与一步噪声同能量），再在 mix 分支里按 ρ 配比。
    _nn = scale * math.sqrt(r * d)
    for i in drift:
        drift[i] *= _nn / drift[i].norm()
    out = {steps[0]: {k: v.clone() for k, v in A.items()}}
    for s in steps[1:]:
        for i in range(nblocks):
            if kind == "frozen":
                pass
            elif kind == "dir":
                A[i] = A[i] + drift[i]
            elif kind == "diff":
                A[i] = A[i] + scale * torch.randn(r, d, generator=g, dtype=torch.float64)
            else:  # mix
                A[i] = (A[i]
                        + math.sqrt(drift_frac) * drift[i]
                        + math.sqrt(1 - drift_frac) * scale
                        * torch.randn(r, d, generator=g, dtype=torch.float64))
        out[s] = {k: v.clone() for k, v in A.items()}
    return out


def synth_ar1(steps, rho=0.9, nblocks=196, seed=11, scale=1e-4):
    """步方向为 **AR(1)** 的纯扩散轨迹（ρ=0.9 冒充 Adam 的 m）。
    ⭐ 这是**已知坏样本**：原判据（基线=0）必然把它误判成「混合」，新判据必须判「扩散」。"""
    g = torch.Generator().manual_seed(seed)
    r, d = 16, 64
    A = {i: torch.randn(r, d, generator=g, dtype=torch.float64) / math.sqrt(3 * d)
         for i in range(nblocks)}
    prev = {i: torch.zeros(r, d, dtype=torch.float64) for i in range(nblocks)}
    a = scale * math.sqrt(1.0 - rho * rho)
    # ⚠ 2026-11-07 22:4x 实伤 ×2（两版都在这里翻车，全部由自证当场抓住）：
    #   ① **无 warm-up** ⇒ AR(1) 从 0 冷启动，前 10 步在瞬态里 ⇒ cos=0.3298 vs 解析 0.3129（7.6 sd）。
    #   ② 加了 warm-up 但**漏了 scale**（用单位噪声烧 50 步，主循环再乘 1e-4）⇒ `prev` 被冻在
    #      warm-up 的量级上单调衰减 ⇒ ‖u₁‖ 比 ‖u₂‖ 大 8.2× **且完全同向** ⇒ cos=1.0000（假阳）。
    #   ⇒ warm-up 必须用**同一个 a**。真训练到 step≥160 时 Adam 的 m 早已稳态。
    for _ in range(50):
        for i in range(nblocks):
            prev[i] = rho * prev[i] + a * torch.randn(r, d, generator=g, dtype=torch.float64)
    out = {steps[0]: {k: v.clone() for k, v in A.items()}}
    a = scale * math.sqrt(1.0 - rho * rho)
    want = set(steps[1:])
    for s in range(steps[0] + 1, steps[-1] + 1):
        for i in range(nblocks):
            prev[i] = rho * prev[i] + a * torch.randn(r, d, generator=g, dtype=torch.float64)
            A[i] = A[i] + prev[i]
        if s in want:
            out[s] = {k: v.clone() for k, v in A.items()}
    return out


def selftest() -> int:
    bad = 0
    steps = [0, 20, 40]
    cases = [("diff", "A1"), ("dir", "A2"), ("mix", "A4"), ("frozen", "A3")]
    for kind, want in cases:
        T = synth_traj(kind, steps)
        u1 = {k: T[20][k] - T[0][k] for k in T[0]}
        u2 = {k: T[40][k] - T[20][k] for k in T[0]}
        c, N, e = cos_between(u1, u2)
        v = verdict_from_cos(c, N)
        ok = v.startswith(want)
        bad += 0 if ok else 1
        print("  %-7s ⇒ %-72s %s" % (kind, v, "OK" if ok else "⛔FAIL"))
        if kind == "mix":
            print("           ⭐ 定量复原：漂移能量占比真值 0.500，判出 cos=%.4f（差 %.4f）"
                  % (c, abs(c - 0.5)) if c is not None else "           cos=None")
            if c is None or abs(c - 0.5) > 0.02:
                bad += 1
                print("           ⛔ 混合情形的定量复原偏差 >0.02")
    # 独立口径复核：逐块 cos 的中位数也必须同向（⛔ 防「一个大块把池化值拖走」）
    T = synth_traj("mix", steps, seed=9)
    u1 = {k: T[20][k] - T[0][k] for k in T[0]}
    u2 = {k: T[40][k] - T[20][k] for k in T[0]}
    pm = per_module_cos(u1, u2)
    med = sorted(x[0] for x in pm.values())[len(pm) // 2]
    ok = abs(med - 0.5) < 0.02
    bad += 0 if ok else 1
    print("  逐块 cos 中位数（另一条口径）= %.4f（want ≈0.5）%s" % (med, "OK" if ok else "⛔FAIL"))

    # ⑤ 已知坏样本（准则 10）：AR(1) ρ=0.9 的**纯扩散**轨迹。
    #    原判据（基线=0）**必须**误判成「混合」；新判据（基线=0.313）**必须**判回「扩散」。
    T = synth_ar1(steps)
    u1 = {k: T[20][k] - T[0][k] for k in T[0]}
    u2 = {k: T[40][k] - T[20][k] for k in T[0]}
    c, N, _ = cos_between(u1, u2)
    b = momentum_baseline(20, 0)
    v_old = verdict_from_cos(c, N, base=0.0)
    v_new = verdict_from_cos(c, N, base=b)
    ok_new = v_new.startswith("A1")
    ok_old = v_old.startswith("A4")          # 原判据**必须**红 —— 否则这条订正不成立
    bad += (0 if ok_new else 1) + (0 if ok_old else 1)
    print("  AR(1)ρ=0.9 ⇒ 原判据(基线0) %-46s %s" % (v_old, "OK(按预期误判)" if ok_old else "⛔FAIL"))
    print("              ⇒ 新判据(基线%.3f) %-43s %s" % (b, v_new, "OK" if ok_new else "⛔FAIL"))
    # ⑥ 窗口选择器：⛔ 它选错窗口，前面所有判据都白搭 ⇒ 必须当场喂靶
    cases = [
        ([160, 180, 200], []),                                          # 只 3 份 ⇒ 无间隙 ⇒ 必须空
        # 6 份 ⇒ 正好 3 组。⚠ 2026-11-07 23:1x 订正：返回的是**四**锚 (a,m,w,b,n,gap)，
        #   初版只返回 (a,m,b,n,gap)（缺 w ⇒ 间隙被并进第二窗）。见 select_triples 的实伤注。
        ([160, 180, 200, 220, 240, 260],
         [(160, 180, 220, 240, 20, 40), (160, 180, 240, 260, 20, 60), (180, 200, 240, 260, 20, 40)]),
        # ⚠ 2026-11-07 22:4x 实伤：我原先把这条期望写成 [(160,180,240,...)]，而 **240 不在列表里**
        #   ⇒ 期望本身是错的。自证当场抓住的是**我**，不是选择器。
        ([160, 180, 200, 220], []),                                     # 只有 4 份 ⇒ 最大 gap=20 ⇒ 必须空
    ]
    for st, want in cases:
        got = select_triples(st)
        ok = got == want
        bad += 0 if ok else 1
        print("  选择器 %-28s ⇒ %-58s %s" % (st, got, "OK" if ok else "⛔FAIL want=%s" % (want,)))

    # ⑦ 逐块分层视图必须**双向**（准则 05：单向断言对放松方向失明）
    #    定向样本上 196/196 块必须被点名；纯扩散样本上必须 0 块被点名；冻结样本必须报「不可判」。
    for kind, want_hi in (("dir", 196), ("diff", 0)):
        T = synth_traj(kind, steps, seed=21)
        u1 = {k: T[20][k] - T[0][k] for k in T[0]}
        u2 = {k: T[40][k] - T[20][k] for k in T[0]}
        sc = per_block_scan(u1, u2, 0.0)
        hi = sum(1 for x in sc if x[3] > 6.0)
        ok = hi == want_hi
        bad += 0 if ok else 1
        print("  逐块扫描 %-5s ⇒ 被点名 %3d/%3d（want %3d）%s"
              % (kind, hi, len(sc), want_hi, "OK" if ok else "⛔FAIL"))
    T = synth_ar1(steps)
    u1 = {k: T[20][k] - T[0][k] for k in T[0]}
    u2 = {k: T[40][k] - T[20][k] for k in T[0]}
    sc = per_block_scan(u1, u2, momentum_baseline(20, 0))
    hi = sum(1 for x in sc if x[3] > 6.0)
    ok = hi == 0
    bad += 0 if ok else 1
    print("  逐块扫描 AR(1) 纯扩散 ⇒ 被点名 %d/%d（want 0）%s"
          % (hi, len(sc), "OK" if ok else "⛔FAIL"))
    T = synth_traj("frozen", steps, seed=22)
    u1 = {k: T[20][k] - T[0][k] for k in T[0]}
    u2 = {k: T[40][k] - T[20][k] for k in T[0]}
    sc = per_block_scan(u1, u2, 0.0)
    ok = len(sc) == 0
    bad += 0 if ok else 1
    print("  逐块扫描 frozen  ⇒ 返回 %d 条（want 0 = 必须「不可判」而不是「0 块超标」）%s"
          % (len(sc), "OK" if ok else "⛔FAIL"))
    # ⑧ 四锚守卫必须**载重**（准则 10）：拿 AR(1) 纯扩散当**已知坏样本**，
    #    证明「把间隙并进第二窗」的旧写法会当场把纯扩散读成混合（⇒ 这条守卫不是装饰）。
    T = synth_ar1([0, 20, 60, 80])
    u1 = {k: T[20][k] - T[0][k] for k in T[0]}
    u2_ok = {k: T[80][k] - T[60][k] for k in T[0]}     # 20 步，gap=40 ⇒ 正确
    u2_bad = {k: T[80][k] - T[20][k] for k in T[0]}    # 60 步，紧贴 ⇒ 旧写法的形状
    c_ok, N_ok, _ = cos_between(u1, u2_ok)
    c_bad, N_bad, _ = cos_between(u1, u2_bad)
    b40 = momentum_baseline(20, 40)
    v_ok = verdict_from_cos(c_ok, N_ok, base=b40)
    v_bad = verdict_from_cos(c_bad, N_bad, base=b40)   # 故意用**对的**基线去判**错的**窗口
    ok1 = v_ok.startswith("A1")
    ok2 = not v_bad.startswith("A1")
    ok3 = (c_bad - c_ok) > 0.05                        # 缺陷必须**大**，不是无害的近似
    bad += (0 if ok1 else 1) + (0 if ok2 else 1) + (0 if ok3 else 1)
    print("  四锚守卫 ⇒ 对窗口 cos=%.4f %-14s %s" % (c_ok, v_ok.split("（")[0], "OK" if ok1 else "⛔FAIL"))
    print("             ⇒ 旧写法 cos=%.4f %-14s %s" % (c_bad, v_bad.split("（")[0], "OK(按预期误判)" if ok2 else "⛔FAIL"))
    print("             ⇒ 两者差 %.4f（要求 >0.05）%s" % (c_bad - c_ok, "OK" if ok3 else "⛔FAIL 守卫可能不载重"))

    # ⑨ 块重抽 sd 必须**双向**（准则 05/10）：
    #    (i) 各向同性数据上它必须回到 1/√N 附近（否则它本身是个偏的量具）；
    #    (ii) 让一块独吞 99.99% 的能量时，它必须**膨胀 ≥5×** —— 这正是 1/√N 会低报的
    #         那种情形（有效维数塌到一块）。⛔ 若 (ii) 不涨，这个估计量就是装饰。
    T = synth_traj("diff", steps, seed=31)
    u1 = {k: T[20][k] - T[0][k] for k in T[0]}
    u2 = {k: T[40][k] - T[20][k] for k in T[0]}
    tm = block_terms(u1, u2)
    ci, Ni, _ = cos_between(u1, u2)
    s_iid_iid = 1.0 / math.sqrt(Ni)
    s_iid_boot = boot_sd(tm)
    r1 = s_iid_boot / s_iid_iid
    ok1 = 0.3 <= r1 <= 3.0
    # 集中化：只留 1 块有量级，其余缩到 1e-3（能量占比 1e-6）
    u1c = {k: (v.clone() if i == 0 else v * 1e-3) for i, (k, v) in enumerate(sorted(u1.items()))}
    u2c = {k: (v.clone() if i == 0 else v * 1e-3) for i, (k, v) in enumerate(sorted(u2.items()))}
    cc, Nc, _ = cos_between(u1c, u2c)
    s_c_iid = 1.0 / math.sqrt(Nc)
    s_c_boot = boot_sd(block_terms(u1c, u2c))
    r2 = s_c_boot / s_c_iid
    ok2 = r2 >= 5.0
    bad += (0 if ok1 else 1) + (0 if ok2 else 1)
    print("  块重抽 sd ⇒ iid：boot %.3e / (1/√N) %.3e = %.2f×（要求 0.3–3）%s"
          % (s_iid_boot, s_iid_iid, r1, "OK" if ok1 else "⛔FAIL"))
    print("             ⇒ 1 块独占：boot %.3e / (1/√N) %.3e = %.1f×（要求 ≥5）%s"
          % (s_c_boot, s_c_iid, r2, "OK" if ok2 else "⛔FAIL 估计量对集中失明"))
    print("             ⚠ 两种情形池化 cos 分别 %.4f / %.4f" % (ci, cc))
    # ⑨b 冻结（零增量）必须返回 None ⇒ 调用方报「不可判」，⛔ 不是 0
    s_z = boot_sd([])
    bad += 0 if s_z is None else 1
    print("  块重抽 sd ⇒ 空输入 ⇒ %s（want None）%s" % (s_z, "OK" if s_z is None else "⛔FAIL"))

    # ⑩ B 侧累积位移的 null `cov_walk/√(Var_t·Var_u)` 必须**在模拟里成立**，⛔ 且定向样本必须越界。
    #    ⚠ 这一条是我第一版写错（用 `√(Var_t/Var_u)`）后被它**当场抓住**的地方 —— 保留为常驻自证。
    #    ⚠ 双向：随机游走档必须落在 null ±0.06 内（⛔ 不能只是「离得远就算信号」），
    #           定向档必须**高于** null（⛔ 不能只是「落在带内」）。
    #    这一步不碰盘：直接模拟 AR(1) 增量 → 累积位移 → 两个时刻的 cos。
    def sim_walk(n, rho=0.9, drift=0.0, dim=2048, seed=5):
        g = torch.Generator().manual_seed(seed)
        W = torch.zeros(dim, dtype=torch.float64)
        prev = torch.zeros(dim, dtype=torch.float64)
        a = math.sqrt(1.0 - rho * rho)
        for _ in range(50):
            prev = rho * prev + a * torch.randn(dim, dtype=torch.float64, generator=g)
        snaps_ = {}
        for s in range(1, n + 1):
            prev = rho * prev + a * torch.randn(dim, dtype=torch.float64, generator=g)
            W = W + prev + drift * torch.randn(1, dtype=torch.float64, generator=g).abs()
            snaps_[s] = W.clone()
        return snaps_
    T = sim_walk(120)
    cs = []
    for (t, u) in [(20, 80), (40, 100), (60, 120)]:
        c = float((T[t] * T[u]).sum() / (T[t].norm() * T[u].norm()))
        null = walk_null(t, u)
        cs.append((t, u, c, null, c - null))
    ok_walk = all(abs(c - n) < 0.06 for _t, _u, c, n, _d in cs)
    bad += 0 if ok_walk else 1
    print("  累积位移 null（模拟 AR(1) 随机游走）%s"
          % " | ".join("%d→%d cos %.3f vs null %.3f" % (t, u, c, n) for t, u, c, n, _ in cs))
    print("     %s" % ("OK：三点全部落在 null ±0.06 内" if ok_walk else "⛔FAIL：null 公式与模拟不符"))
    # ⚠⚠ 扰动**量级**必须先算，⛔ 不许随手填一个小数 —— 我第一版用 drift=3e-4，
    #    那一档跑出 cos 与随机游走**逐位相同**，于是打印「这条通路对定向失明」。
    #    ⛔ 那是**假盲**：扰动被噪声埋掉了，不是通道看不见。
    #    量级：漂移方向是「全 1」（标量广播到 2048 维），累积到 t 步的范数 ≈ √dim·drift·0.8t；
    #    噪声范数 = √(dim·var_walk(t)) ⇒ **比值与 dim 无关 = 0.8·drift·t/√var_walk(t)**。
    #    t=20 时 √var_walk≈19.0 ⇒ drift=1 只有 0.84 倍噪声。取 2.0 ⇒ 1.7 倍，定向才压得住。
    DRIFT = 2.0
    Td = sim_walk(120, drift=DRIFT)
    dr_ratio = 0.8 * DRIFT * 20 / math.sqrt(var_walk(20))
    print("      （定向档 drift=%.1f ⇒ t=20 时漂移范数 / 噪声范数 ≈ %.2f；"
          "⛔ 这个比值必须 ≳1，否则「盲」是假盲）" % (DRIFT, dr_ratio))
    cd = []
    for (t, u) in [(20, 80), (40, 100)]:
        c = float((Td[t] * Td[u]).sum() / (Td[t].norm() * Td[u].norm()))
        cd.append((t, u, c, walk_null(t, u)))
    ok_dir = all(c - n > 0.05 for _t, _u, c, n in cd)
    bad += 0 if ok_dir else 1
    print("  定向样本（同一模拟 + 常数漂移）⇒ %s %s"
          % (" | ".join("%d→%d cos %.3f vs null %.3f" % x for x in cd),
             "OK（确实高于 null）" if ok_dir else "⛔FAIL ⇒ 这条通路对定向失明"))

    # ⑪ **lr 加权 null**（`walk_null_lr`）：真实训练的步长 ∝ lr，⛔ 不是常数。
    #    双向：纯扩散档必须落在 null ±0.03（D=4096 ⇒ 1/√D=0.016，取 2 倍余量）；
    #          定向档必须**高于** null。
    #    ⚠ 这一条是我把合成轨迹喂进**生产通路**之后才发现的：`walk_null`（恒定步长）
    #      在 lr 衰减下把纯扩散判成「有定向」，9/9 假阳性。⛔ 自证 ⑩ 抓不到它，因为它不经过 lr。
    D5 = 4096
    g5 = torch.Generator().manual_seed(23)
    lrs5 = {k: 1e-4 * (1.0 - 0.8 * (k / 260.0) ** 2) for k in range(1, 261)}   # 单调衰减的假日程
    o5 = 160

    v5 = torch.randn(D5, dtype=torch.float64, generator=g5)      # 固定方向（‖v‖≈√D=64）

    def sim_lr_walk(lo, hi, drift=0.0, rho=0.9, dim=D5, gen=None):
        u = torch.zeros(dim, dtype=torch.float64)
        W = {}
        acc = torch.zeros(dim, dtype=torch.float64)
        for s in range(1, hi + 1):
            u = rho * u + torch.randn(dim, dtype=torch.float64, generator=gen)
            if s > lo:
                acc = acc + lrs5[s] * (u + drift * v5)
                W[s] = acc.clone()
        return W

    # ⚠ 量级（同 ⑩ 的教训，先算再填）：
    #   噪声范数 ≈ √(Σlr²·D)，漂移范数 ≈ (Σlr)·drift·√D     ⇒ 比值 = drift·Σlr/√(Σlr²·D)
    #   t=180 处 Σlr≈1.0e-3、√Σlr²≈1.3e-4、√D=64 ⇒ 比值 ≈ drift·0.12。
    #   ⇒ drift=4 给 ≈0.5 倍…精确些：4·1.0e-3/(1.3e-4·64)=0.48。取 12 ⇒ ≈1.4 倍，够压住。
    DRIFT5 = 12.0

    def run_lr_walk(drift, trials=6):
        accs = {}
        for _ in range(trials):
            W = sim_lr_walk(o5, 260, drift=drift, gen=g5)
            for (t, u_) in [(180, 240), (200, 240), (220, 240)]:
                c = float((W[t] * W[u_]).sum() / (W[t].norm() * W[u_].norm()))
                accs.setdefault((t, u_), []).append(c)
        return {k: sum(v) / len(v) for k, v in accs.items()}

    obs5 = run_lr_walk(0.0)
    rows5 = []
    for (t, u_), c in obs5.items():
        nl = walk_null_lr(lrs5, o5, t, u_)
        nu = walk_null(t - o5, u_ - o5)          # 旧口径，⛔ 只作对照
        rows5.append((t, u_, c, nl, nu))
    ok_lr = all(abs(c - nl) < 0.03 for _t, _u, c, nl, _n in rows5)
    bad += 0 if ok_lr else 1
    print("  lr 加权 null（模拟：步长 ∝ lr + AR(1) 动量）%s"
          % " | ".join("%d→%d cos %.3f vs %.3f（旧 %.3f）" % r for r in rows5))
    print("     %s" % ("OK：三点全部落在 lr 加权 null ±0.03 内" if ok_lr
                       else "⛔FAIL：lr 加权 null 与模拟不符"))
    # 反向：lr 加权 null **必须**与旧口径有明显差距，否则这条修正是空操作
    gap5 = max(abs(nl - nu) for _t, _u, _c, nl, nu in rows5)
    bad += 0 if gap5 > 0.05 else 1
    print("     两口径最大差 %.3f %s" % (gap5, "OK（>0.05 ⇒ 修正非空操作）"
                                        if gap5 > 0.05 else "⛔FAIL ⇒ 修正可能没接线"))
    obs5d = run_lr_walk(drift=DRIFT5)
    rows5d = []
    for (t, u_), c in obs5d.items():
        rows5d.append((t, u_, c, walk_null_lr(lrs5, o5, t, u_)))
    ok_lrd = all(c - nl > 0.02 for _t, _u, c, nl in rows5d)
    bad += 0 if ok_lrd else 1
    print("  lr 加权 null · 定向档 ⇒ %s %s"
          % (" | ".join("%d→%d cos %.3f vs %.3f" % r for r in rows5d),
             "OK（高于 null）" if ok_lrd else "⛔FAIL ⇒ 对定向失明"))

    # ── ⑫ 参与比 `pr_pooled` 双向夹逼（2026-11-07 22:5x · 补「接线≠生效」）──
    #   ⚠ 没有这一条，`pr_pooled` 会是一条**从未被任何样本喂过**的新代码。
    #   构造谱**已知**的块：秩 1 ⇒ 每块 PR=1；4 个**等奇异值** ⇒ 每块 PR=4。
    #   ⛔ 两个方向都测：既要它能算出小 PR，也要它不把小块报成大 PR。
    g12 = torch.Generator().manual_seed(4242)
    def mk_rank_blocks(nb, rank, din=64, r=16):
        out = {}
        for i in range(nb):
            # ⚠ 必须用**等奇异值**构造（正交列 × 正交列ᵀ）：随机 `u@v` 的奇异值不等 ⇒ PR≠rank
            q1, _ = torch.linalg.qr(torch.randn(r, rank, generator=g12))
            q2, _ = torch.linalg.qr(torch.randn(din, rank, generator=g12))
            out["b%d" % i] = (q1 * 1.0) @ q2.T    # 全部 σ=1 ⇒ PR = rank 精确
        return out
    for rank, want in ((1, 1.0), (4, 4.0), (8, 8.0)):
        nb = 5
        ne = pr_pooled(mk_rank_blocks(nb, rank))
        got = ne / nb
        ok12 = abs(got - want) < 0.02
        bad += 0 if ok12 else 1
        print("  参与比 PR（%d 块 · 等奇异值秩 %d）⇒ N_eff=%.2f ⇒ 每块 %.3f（want %.0f）%s"
              % (nb, rank, ne, got, want, "OK" if ok12 else "⛔FAIL"))
    # 反向：秩 1 的块必须**远小于**满秩 16 ⇒ 否则 sd_pr 永远退化成 1/√(196·16)
    ne1 = pr_pooled(mk_rank_blocks(5, 1))
    ne16 = pr_pooled(mk_rank_blocks(5, 16))
    ok12b = ne16 > 5 * ne1
    bad += 0 if ok12b else 1
    print("  参与比 反向夹逼 秩1 N_eff=%.1f vs 秩16 N_eff=%.1f（要求后者 >5×）%s"
          % (ne1, ne16, "OK" if ok12b else "⛔FAIL ⇒ 恒真，夹不住"))

    # ── ⑬ `sd_floor` 必须是 sd 的**唯一**来源，且三路真的都在起作用（2026-11-07 22:3x）──
    #   ⚠ 没有这一条，sd_pr 只加在 1/3 处（准则 23）这种错会一直没人发现：
    #     主判据照样出数、照样看起来正常，只是它**永远用不到**第三路。
    u13 = mk_rank_blocks(20, 2, din=64, r=16)          # 复用 ⑫ 的等奇异值构造
    N13 = 20 * 16 * 64
    r13 = sd_floor(u13, u13, N13)
    ok13a = r13["sd"] is not None and r13["sd"] > 10.0 * r13["sd_iid"]
    bad += 0 if ok13a else 1
    print("  sd_floor 秩2 块 ⇒ 1/√N=%.2e · boot=%s · PR=%.2e ⇒ **用 %.2e**（要求 >10×1/√N）%s"
          % (r13["sd_iid"], ("%.2e" % r13["sd_boot"]) if r13["sd_boot"] is not None else "None",
             r13["sd_pr"] if r13["sd_pr"] is not None else float("nan"), r13["sd"],
             "OK" if ok13a else "⛔FAIL ⇒ 第三路没接上"))
    # 反向：秩1 的 sd_pr 必须是秩16 的 4 倍（N_eff ∝ 秩）—— 这条抓「把 N_eff 写成秩」
    r1 = sd_floor(mk_rank_blocks(20, 1), mk_rank_blocks(20, 1), N13)["sd_pr"]
    r16 = sd_floor(mk_rank_blocks(20, 16), mk_rank_blocks(20, 16), N13)["sd_pr"]
    ok13b = abs(r1 / r16 - 4.0) < 0.1
    bad += 0 if ok13b else 1
    print("  sd_floor 秩1 的 sd_pr / 秩16 的 = %.3f（want 4.000 ±0.1）%s"
          % (r1 / r16, "OK" if ok13b else "⛔FAIL ⇒ N_eff 口径错"))
    # 空输入 / N=0 ⇒ **None**，⛔ 不是 0.0（0.0 会让 z=inf ⇒ 假「有定向」）
    e13 = sd_floor({}, {}, N13)
    n13 = sd_floor(u13, u13, 0)
    ok13c = e13["sd"] is None and n13["sd"] is None
    bad += 0 if ok13c else 1
    print("  sd_floor 空输入 ⇒ %r · N=0 ⇒ %r（want 两个 None）%s"
          % (e13["sd"], n13["sd"], "OK" if ok13c else "⛔FAIL ⇒ 0.0 会让 z 变成 inf"))
    # ⚠ sd 不得小于任何一路（单向收紧的**方向**必须对）
    ok13d = r13["sd"] >= max(x for x in (r13["sd_iid"], r13["sd_boot"], r13["sd_pr"])
                             if x is not None) - 1e-15
    bad += 0 if ok13d else 1
    print("  sd_floor 取 max 而非首路/均值%s" % ("OK" if ok13d else "⛔FAIL"))

    print("⛔ 自证失败 %d 条" % bad if bad else
          "✓ 自证通过：四类各自判对 · 混合定量复原 0.02 内 · AR(1) 已知坏样本上原判据变红新判据判回扩散"
          " · 窗口选择器 3/3 · 逐块扫描双向（定向 196/196 点名、扩散 0/196、冻结报不可判）")
    return 0 if bad == 0 else 1


# ───────────────────────── 主流程 ─────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--traj", default="logs/tmp/_mc4/_traj_C")
    ap.add_argument("--log", default="logs/tmp/_mc4/_s763_pair_train.log")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=None, help="默认 logs/tmp/_mc4/_s843_<轨迹目录名>.json")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    s840 = _load840()
    traj = pathlib.Path(a.traj)
    steps = sorted(int(p.name.split("_")[1]) for p in traj.glob("step_*") if p.is_dir())
    print("轨迹 checkpoint =", steps)
    if len(steps) < 3:
        print("⛔ 少于 3 份 ⇒ **不可判**（A3）。主判据需要 a<m<b 三次快照。⛔ 不写成任何结论。")
        return 2

    snaps = {}
    fps = {}
    s_prev = None
    for s in steps:
        # ⚠ 2026-11-07 22:5x 清理：初版这里把每份 checkpoint **连读两遍**（第二遍只为造一个
        #   `snaps[s+0.5]=None` 的占位），纯浪费 161 MB × N 的 IO 与峰值内存。已改成读一遍。
        d = traj / ("step_%d" % s)
        # ⭐ 2026-11-07 23:4x 增补（prereg §5.2 R8）：**读入侧**也断言存档没错位。
        #   归档侧（`_s846`）已经原子化 + sha 幂等，但读入时若不核，一份被手工塞进来的
        #   目录（或从别的臂拷来的）会静默进判据。⇒ 核两样：
        #   ① 目录名里的 step == STATE.json 的 opt_step；
        #   ② 所有快照的 (corpus_sha256, seed, config) 逐位相同 —— 否则它们根本不是同一条臂。
        st = json.loads((d / "STATE.json").read_text(encoding="utf-8"))
        if int(st["opt_step"]) != s:
            print("⛔ step_%d 的 STATE.json 说 opt_step=%d ⇒ **存档错位，判据不可判**。"
                  % (s, int(st["opt_step"])))
            return 4
        kk = st["key"]
        fps[s] = (tuple(sorted(kk["corpus_sha256"].items())), kk["seed"],
                  json.dumps(kk["config"], sort_keys=True))
        _, P = s840.load(d)
        # ⚠⚠ 2026-11-07 23:5x 实伤（由 negtest 抓出，⛔ 不是读代码看出来的）：
        #   原写法是 `{k: P[k]["A"] for k in P if "A" in P}` —— 那个 `"A" in P` 是对**外层 dict**
        #   做成员测试，而 P 的键是 `(层号, 模块名)` **元组** ⇒ **恒为 False** ⇒ snaps 恒空。
        #   后果**不是报错**：`select_triples` 用的是 `steps` 不是 snaps，所以有数据时照样会选出四元组，
        #   然后每一块都取不到 ⇒ cos=None ⇒ 判决打印 **「A3 不可判（增量为零/缺失）」**。
        #   ⛔ 而 A3 正是「臂真的冻结了」时该打的字串 ⇒ **故障与真实结论逐字相同，不可区分**。
        snaps[s] = {k: v["A"] for k, v in P.items() if v.get("A") is not None}
        del P
        print("  已载入 step_%d（%d 块，%.1f MB；opt_step 已核；语料 %s…）"
              % (s, len(snaps[s]), sum(v.numel() * 8 for v in snaps[s].values()) / 1e6,
                 kk["corpus_sha256"]["tasks.jsonl"][:8]))
        # ⭐ 外部不变量（准则：入口条件不成立时它也必须红）—— ⛔ 不许靠「0 块」这个数被人看见
        if not snaps[s]:
            print("⛔ step_%d 载入 **0 块** ⇒ 判据不可判（这是**故障**，⛔ 不是「臂冻结了」）。" % s)
            return 6
        if s_prev is not None:
            if set(snaps[s]) != set(snaps[s_prev]):
                print("⛔ step_%d 与 step_%d 的块集合不同 ⇒ 不是同一套 adapter。" % (s, s_prev))
                return 6
            for k in snaps[s]:
                if snaps[s][k].shape != snaps[s_prev][k].shape:
                    print("⛔ 块 %s 形状在 step_%d 与 step_%d 不同：%s vs %s"
                          % (k, s_prev, s, tuple(snaps[s_prev][k].shape), tuple(snaps[s][k].shape)))
                    return 6
        s_prev = s
    # ② 同一条臂的指纹必须逐位相同（⛔ 否则「同预算对照」这个前提就断了）
    if len(set(fps.values())) != 1:
        print("⛔ 各快照的 (语料 sha, seed, config) 不一致 ⇒ **它们不是同一条臂**：")
        for s, v in sorted(fps.items()):
            print("    step_%-4d seed=%s cfg=%s" % (s, v[1], v[2]))
        return 5
    print("  ✓ 同臂指纹一致（%d 份快照 · seed=%s）" % (len(fps), next(iter(fps.values()))[1]))

    # ⚠ 只取 **gap ≥ MIN_GAP** 的三元组（窗口长度相同）。⛔ 不拿相邻窗口兜底 —— 它有 0.313 的动量偏。
    MIN_GAP = 40                      # = 4τ = 4/(1−β1)
    triples = select_triples(steps, MIN_GAP)
    if not triples:
        print("\n⛔ 没有 gap ≥ %d 步的三元组 ⇒ 主判据 **不可判（A5）**。"
              "\n   ⛔ 不用相邻窗口兜底（它的扩散基线是 0.313，会把纯扩散读成 31%% 漂移）。" % MIN_GAP)
        return 3

    print("\n=== 主判据：**带间隙**增量夹角（A 侧）· 扩散基线≠0 ===")
    print("%-20s %5s %5s %8s %10s %10s %s"
          % ("区间对", "n", "gap", "扩散基线", "cosθ", "偏离sd", "判定"))
    res = []
    for a_s, m_s, w_s, b_s, n1, gap in triples:
        u1 = {k: snaps[m_s][k].double() - snaps[a_s][k].double() for k in snaps[a_s]}
        u2 = {k: snaps[b_s][k].double() - snaps[w_s][k].double() for k in snaps[w_s]}
        c, N, e = cos_between(u1, u2)
        base = momentum_baseline(n1, gap)
        # ⚠ sd 三路一律走 `sd_floor`（2026-11-07 22:3x：这一处原先**漏了 sd_pr**，
        #   同一条判据在四锚探索里加了、在主判据这里没加 ⇒ 准则 23）
        _s = sd_floor(u1, u2, N) if c is not None else {
            "sd": None, "sd_iid": None, "sd_boot": None, "sd_pr": None, "neff": 0.0}
        sd, sd_iid, sd_emp, sd_pr, neff = (_s["sd"], _s["sd_iid"], _s["sd_boot"],
                                           _s["sd_pr"], _s["neff"])
        v = verdict_from_cos(c, N, base=base, sd=sd)
        # R6 要的两窗模长（复用已经活着的 u1/u2，⛔ 不重算一遍）
        n1sq = sum(float((t * t).sum()) for t in u1.values())
        n2sq = sum(float((t * t).sum()) for t in u2.values())
        res.append({"pair": "%d/%d | %d/%d" % (a_s, m_s, w_s, b_s), "n": n1, "gap": gap,
                    "base": base, "cos": c, "N": N, "sd_iid": sd_iid, "sd_boot": sd_emp,
                    "sd_pr": sd_pr, "neff": neff,
                    "sd_used": sd, "verdict": v, "norm2_win1": n1sq, "norm2_win2": n2sq,
                    "steps_win1": [a_s, m_s], "steps_win2": [w_s, b_s]})
        # ⚠ 三路 sd **全部**打出来：只打 1/√N 与 boot 会让读者看不见真正生效的那一路
        #   （sd_pr 可能是三者最大 ⇒ 判定实际由它决定，而它不出现在输出里）
        print("%-20s %5d %5d %8.4f %10s %10.1f %s\n"
              "      [sd 1/√N %.2e / boot %s / PR %.2e (N_eff %.0f) ⇒ **用 %.2e**]"
              % (res[-1]["pair"], n1, gap, base,
                 "%.5f" % c if c is not None else "-",
                 abs(c - base) / sd if (c is not None and sd) else 0.0, v,
                 sd_iid if sd_iid is not None else float("nan"),
                 ("%.2e" % sd_emp) if sd_emp is not None else "不可判",
                 sd_pr if sd_pr is not None else float("nan"), neff,
                 sd if sd is not None else float("nan")))

    # ⭐ prereg §5.2 R7：池化值可能只是 28 个 d_in=18944 的 down_proj 的 cos。
    #    ⚠ 这一列**不改主判据**，它只回答「去掉大块后还在不在」。
    print("\n=== R7：去掉 down_proj（28 个大块，d_in=18944）后的 168 块池化 ===")
    for a_s, m_s, w_s, b_s, n1, gap in triples:
        u1 = {k: snaps[m_s][k].double() - snaps[a_s][k].double() for k in snaps[a_s]}
        u2 = {k: snaps[b_s][k].double() - snaps[w_s][k].double() for k in snaps[w_s]}
        ks = [k for k in sorted(set(u1) & set(u2)) if "down_proj" not in k[1]]
        c, N, _ = cos_between(u1, u2, keys=ks)
        base = momentum_baseline(n1, gap)
        _s = sd_floor({k: u1[k] for k in ks}, {k: u2[k] for k in ks}, N) if c is not None else {
            "sd": None, "sd_iid": None, "sd_boot": None, "sd_pr": None, "neff": 0.0}
        sd, sdi, sde = _s["sd"], _s["sd_iid"], _s["sd_boot"]
        v = verdict_from_cos(c, N, base=base, sd=sd)
        print("  %-20s 块 %3d  cos %s  同向基线差 %s  %s"
              % ("%d/%d | %d/%d" % (a_s, m_s, w_s, b_s), len(ks),
                 "%.5f" % c if c is not None else "  -    ",
                 "%.5f" % abs(c - base) if c is not None else "-", v))

    print("\n=== 逐模块（池化值可能被单块主导 ⇒ 必须看这一列）===")
    bymod = {}
    for a_s, m_s, w_s, b_s, _n, gap in triples:
        u1 = {k: snaps[m_s][k].double() - snaps[a_s][k].double() for k in snaps[a_s]}
        u2 = {k: snaps[b_s][k].double() - snaps[w_s][k].double() for k in snaps[w_s]}
        for k, (c, N, e) in per_module_cos(u1, u2).items():
            bymod.setdefault(k[1], []).append(c - momentum_baseline(_n, gap))
    for m in MODS:
        v = bymod.get(m) or []
        if v:
            vs = sorted(v)
            print("  %-18s (cos−基线) 中位 %+.5f  （各区间 %s）"
                  % (m, vs[len(vs) // 2], " / ".join("%+.4f" % x for x in v)))
    if not bymod:
        # ⚠ 同族于上面那条实伤：**空的表什么都不打**，读者会把「这一节没内容」读成「没有异常」。
        print("  ⛔ 0 个模块给出 cos（增量为零/缺失）⇒ 这一节**不可判**，⛔ 不读成「逐模块无异常」")

    print("\n=== 次级分层视图：**逐块** cos（⛔ 不能推翻主判据，只能报警「有结构」）===")
    blk_res = []
    for a_s, m_s, w_s, b_s, _n, gap in triples:
        u1 = {k: snaps[m_s][k].double() - snaps[a_s][k].double() for k in snaps[a_s]}
        u2 = {k: snaps[b_s][k].double() - snaps[w_s][k].double() for k in snaps[w_s]}
        base = momentum_baseline(_n, gap)
        sc = per_block_scan(u1, u2, base)
        pair = "%d/%d | %d/%d" % (a_s, m_s, w_s, b_s)
        if not sc:
            # ⚠ 2026-11-07 23:5x 实伤：初版在这里直接 `med = zs[len(zs)//2]` ⇒ 空列表 **IndexError 崩溃**。
            #   而「增量为零」是**合法**输入（真冻结的臂）⇒ 崩溃会被读成「工具坏了」而不是「这一列不可判」。
            blk_res.append({"pair": pair, "n_blocks": 0, "above6": 0, "below6": 0,
                            "median_z": None, "top": []})
            print("  %-14s 块数   0 ⇒ ⛔ **此列不可判**（增量为零/缺失）；"
                  "⛔ 不读成「0 块超标 = 干净」" % pair)
            continue
        zs = sorted(x[3] for x in sc)
        n_hi = sum(1 for z in zs if z > 6.0)
        n_lo = sum(1 for z in zs if z < -6.0)
        med = zs[len(zs) // 2]
        top = sorted(sc, key=lambda x: -x[3])[:3]
        blk_res.append({"pair": pair,
                        "n_blocks": len(sc), "above6": n_hi, "below6": n_lo,
                        "median_z": med,
                        "top": [["m%02d.%s" % (k[0], k[1]), round(c, 5), round(z, 2)]
                                for k, c, _n, z in top]})
        print("  %-14s 块数 %3d · z 中位 %+6.2f · >6σ %d 块 · <-6σ %d 块 （纯扩散期望 ≈0）"
              % (pair, len(sc), med, n_hi, n_lo))
        print("                绝对值最大的三块：%s"
              % " | ".join("%s cos=%.4f z=%+.1f" % (nm, c, z) for nm, c, z in blk_res[-1]["top"]))
    if not all(b["n_blocks"] for b in blk_res):
        print("  ⛔ 至少一个区间块数为 0 ⇒ 这一列**不可判**（准则 06：没跑 ≠ 通过）。")
    elif any(b["above6"] > 0 for b in blk_res):
        print("  ⚠ **有块超过 6σ** ⇒ 与池化判读并列报出，标「矛盾，须查」。"
              "⛔ 不改主判据（单块 sd 是池化的 √196 倍，检验力弱得多）。")
    else:
        print("  ✓ 无块超过 6σ ⇒ 池化值没有掩盖「少数块强定向」这种结构。")

    # ⭐ prereg §5.2 R6：**两窗的 lr 质量不同 ⇒ 「增量平稳」这个前提要单独核一遍**。
    #   主判据的基线 `momentum_baseline` 假设两窗的步方向同分布。lr 在 cosine 衰减，
    #   后一窗的 lr 更小 ⇒ 若 `‖u‖` 跟着 lr 掉得不比预测快，就说明「梯度在变大」，
    #   而不一定「方向在转」。⛔ 这一列不改主判据，它只在**失配**时把结论降级。
    print("\n=== R6：两窗 lr 质量 vs 位移模长（⛔ 诊断，不改主判据；失配 ⇒ 主判据降级）===")
    print("   ⚠ 预测口径 = **动量加权** `Σ_j(Σ_s lr_s ρ^{s−j})²`（2026-11-07 实测校准，见 `lr_mass` 文档）")
    print("   ⚠ `√Σlr²`（白增量）一列只列出对照，⛔ 不作判据")
    lrs = parse_lr(pathlib.Path(a.log))
    if not lrs:
        print("  ⚠ 日志里没解析到 lr ⇒ R6 **未跑**（⛔ 不算通过）")
    for r in res:
        (a_s, m_s), (w_s, b_s) = r["steps_win1"], r["steps_win2"]
        M1 = lr_mass(lrs, a_s, m_s)
        M2 = lr_mass(lrs, w_s, b_s)
        r["r6"] = dict(M1 or {}, **{"win2_" + k: v for k, v in (M2 or {}).items()})
        if M1 is None or M2 is None:
            print("  %-20s ⛔ 不可判（lr 缺失）" % r["pair"])
            r["r6"]["verdict"] = "不可判（lr 缺失）"
            continue
        if M1["miss"] or M2["miss"]:
            print("  %-20s ⛔ 不可判：**窗口内**日志缺步 win1=%d / win2=%d ⇒ "
                  "lr 质量会少算，⛔ 不许当「一致」" % (r["pair"], M1["miss"], M2["miss"]))
            r["r6"]["verdict"] = "不可判（窗口内缺 %d/%d 步）" % (M1["miss"], M2["miss"])
            continue
        if M2["sumsq_mom"] <= 0 or r["norm2_win2"] <= 0:
            print("  %-20s ⛔ 不可判（win2 增量为零）" % r["pair"])
            r["r6"]["verdict"] = "不可判（win2 增量为零）"
            continue
        pred = math.sqrt(M1["sumsq_mom"] / M2["sumsq_mom"])
        pred_iid = math.sqrt(M1["sumsq_lr"] / M2["sumsq_lr"]) if M2["sumsq_lr"] > 0 else None
        obs = math.sqrt(r["norm2_win1"] / r["norm2_win2"])
        dev = obs / pred - 1.0
        ok = abs(dev) <= 0.20
        r["r6"].update({"pred_ratio_mom": pred, "pred_ratio_iid": pred_iid,
                        "obs_ratio": obs, "dev": dev, "consistent": ok})
        r["r6"]["verdict"] = ("一致（偏差 %+.1f%% ≤ ±20%%）" % (dev * 100)) if ok else \
            ("⛔ 失配（偏差 %+.1f%% > ±20%%）⇒ 两窗梯度尺度不同 ⇒ 主判据的平稳前提不成立，结论降级"
             % (dev * 100))
        print("  %-20s Σlr %.3e / %.3e（比 %.2f×）· 动量质量 %.3e / %.3e"
              % (r["pair"], M1["sum_lr"], M2["sum_lr"],
                 M1["sum_lr"] / M2["sum_lr"] if M2["sum_lr"] else float("nan"),
                 M1["sumsq_mom"], M2["sumsq_mom"]))
        print("  %-20s ‖u₁‖/‖u₂‖ 实测 %.3f · 动量预测 %.3f（白增量预测 %s）· 偏差 %+.1f%%  %s"
              % ("", obs, pred, "%.3f" % pred_iid if pred_iid else "-", dev * 100,
                 "OK" if ok else "⛔ 失配"))
        if pred_iid and abs(obs / pred_iid - 1.0) > 0.20 >= abs(dev):
            print("  %-20s ⚠⚠ 注意：白增量口径会判「失配」而动量口径判「一致」—— 这正是"
                  " 2026-11-07 那次校准要修的东西（⛔ 不是事后挑口径，见 prereg §5.2 R6 修订记录）"
                  % "")

    print("\n=== 副判据：嵌套窗口位移标度（⛔ 只作一致性复核）===")
    if lrs:
        s0 = steps[0]
        base = None
        print("  %-10s %10s %10s %12s %12s" % ("到", "n", "‖ΔA‖²/块", "定向预测", "扩散预测"))
        for b in steps[1:]:
            u = {k: snaps[b][k].double() - snaps[s0][k].double() for k in snaps[s0]}
            m2 = sum(float((u[k] ** 2).sum()) for k in u) / (E_AINIT2_PER_BLOCK * len(u))
            S1 = sum(lrs.get(t, 0.0) for t in range(s0 + 1, b + 1))
            S2 = sum(lrs.get(t, 0.0) ** 2 for t in range(s0 + 1, b + 1))
            if base is None:
                base = (m2, S1, S2)
            print("  %-10d %10d %10.3e %12.3f %12.3f"
                  % (b, b - s0, m2, (S1 / base[1]) ** 2 if base[1] else float('nan'),
                     S2 / base[2] if base[2] else float('nan')))
        print("  ⚠ 两列只差约 3.0×（§1.6 表）⇒ 拟合残差不会悬殊；⛔ 不许凭这列下结论。")
    else:
        print("  ⚠ 没解析到 lr ⇒ 副判据**未跑**（⛔ 不算通过）")

    # ⭐ 独立通路：B 侧累积位移的局部夹角（Model Organisms, ICLR 2026）
    #   ⚠⚠ 2026-11-07 实测抓到的**潜伏崩溃**：这一段原本排在「副判据」**之前**，并且自带 `del snaps`
    #     ⇒ 副判据那句 `snaps[b]` 会在 A 快照已被删掉之后执行 ⇒ NameError。
    #     ⛔ 它一直没炸，只因为 `b_local_cos` 需要 ≥3 份 checkpoint 而当时只有 1 份
    #     ⇒ **这一段是一行从没被执行过的代码**（同族：[[work-style-absent-at-one-path-is-not-absent]]）。
    #     ⇒ 现在把 B 侧整段挪到**最后**、`del snaps` 也挪到它前面：峰值内存仍是「A 全部 + B 两窗」。
    del snaps
    print("\n=== 独立通路：B 侧累积位移的局部夹角（借自 Model Organisms, ICLR 2026）===")
    print("   ⛔ 读法：这条 cos **高不代表定向** —— 随机游走本来就有 0.4–0.9。必须减 null。")
    bc = b_local_cos(traj, steps, s840, lrs)
    print("   ⚠ null 用 **lr 加权**协方差（步长 ∝ lr）；括号里是「恒定步长」旧 null，⛔ 只作对照")
    for r in bc:
        if r["cos"] is None:
            print("  %3d→%3d  ⛔ %s" % (r["t"], r["u"], r["verdict"]))
            continue
        if r["null"] is None:
            print("  %3d→%3d  cos %.5f · ⛔ %s（恒定步长 null 会是 %.4f）"
                  % (r["t"], r["u"], r["cos"], r["verdict"], r["null_unit"]))
            continue
        print("  %3d→%3d  cos %.5f · null %.5f（旧口径 %.4f）· 差 %+.5f（%+.1f sd）· "
              "‖Δ‖² %.3e→%.3e  %s"
              % (r["t"], r["u"], r["cos"], r["null"], r["null_unit"],
                 r["cos"] - r["null"], r["z"], r["norm2_t"], r["norm2_u"], r["verdict"]))
    if not bc:
        print("  ⛔ 0 个可判的 (t,u) 对 ⇒ 这一列**不可判**（⛔ 不是「没有旋转」）")

    # ⚠ 2026-11-07 23:5x：初版输出写死在 `_s843_trajectory_diffusion.json` ⇒
    #   跑一次 negtest 就把**真轨迹**的结果覆盖掉（准则 31：输出物不得写进自己的输入/提交范围）。
    #   ⇒ 文件名带上轨迹目录名；`--out` 可显式覆盖。
    out = pathlib.Path(a.out) if a.out else \
        (REPO / ("logs/tmp/_mc4/_s843_%s.json" % traj.name))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"traj": str(traj), "steps": steps, "cos": res,
                               "by_module": bymod, "per_block": blk_res,
                               "b_local_cos": bc},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘: %s" % out)
    print("⚠ 判读纪律：任一行「不可判」都必须原样报；⛔ 不许用多数票抹平。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
