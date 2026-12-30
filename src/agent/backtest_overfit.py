"""过拟合防线补充：CPCV 单策略过拟合概率(PBO 变体) + FDR/BH 多重校正。

V3 Module 1 落地（docs/v3-math-physics-intervention.md）。DSR 去膨胀已在 factor_backtester
Gate 7 落地，这里补两块缺口：

1. `pbo_single` — 单策略 CPCV 过拟合概率。标准 PBO(Bailey & López de Prado 2014) 需要**策略族**
   在共享 CPCV 路径上排 IS/OOS 名次；FinAgent 是**单因子校验**，没有可共享路径的策略族，故诚实
   落地为「单策略 CPCV 变体」：对因子自身逐日超额序列做组合式分块交叉验证，报
   `PBO = Pr(OOS≤0 或 该路径 IS/OOS 符号翻转)`。这是 Gate 3(单次 70/30 —— ⚠ validate = 后 30%; 另 tune 段占 [50%,70%), 见 factor_backtester.SPLIT_TRAIN/SPLIT_TUNE) 与 Gate 4(4 连续块) 的
   组合式强化，不是原版 PBO，不冒充。

2. `bh_adjust` — Benjamini-Hochberg 校正。报告里现有全局 Bonferroni(0.05/T) 过保守；BH 控 FDR
   (假发现率) 更契合「一批提 N 条假设、多数是噪声」的搜索场景。是 DSR 累计 T 的**批内**补充。

两者均为**软信号**（observe-first）：只产报告字段 + 告警，不进 factor_backtester 硬闸门，
待观察 N 个因子的分布后再决定是否升硬闸（见 [[negative-claim-gate]]）。
"""
from __future__ import annotations

import sys
from itertools import combinations

import numpy as np


def cpcv_paths(n: int, n_blocks: int = 6, n_test_blocks: int = 2, embargo: int = 0):
    """生成 CPCV 训练/测试索引切分（组合式分块交叉验证）。

    把 [0, n) 切成 n_blocks 个连续块，枚举 C(n_blocks, n_test_blocks) 种测试块组合；每条路径的
    测试块前后各 purge `embargo` 个观测（重叠窗口前向收益自相关 → 训练/测试间隔开防泄漏）。

    Yields (train_idx: np.ndarray, test_idx: np.ndarray)，按块序号升序（测试块组合字典序）。
    """
    if n_blocks < 2 or n_test_blocks < 1 or n_test_blocks >= n_blocks:
        raise ValueError("需 n_blocks>=2 且 1<=n_test_blocks<n_blocks")
    edges = np.linspace(0, n, n_blocks + 1).astype(int)
    for combo in combinations(range(n_blocks), n_test_blocks):
        purge = set()
        test = []
        for b in combo:
            lo, hi = int(edges[b]), int(edges[b + 1])
            test.extend(range(lo, hi))
            for e in range(max(0, lo - embargo), min(n, hi + embargo)):
                purge.add(e)
        train = np.array([i for i in range(n) if i not in purge], dtype=int)
        yield train, np.array(test, dtype=int)


def pbo_single(excess, n_blocks: int = 6, n_test_blocks: int = 2, embargo: int | None = None,
               min_n: int = 60, min_n_eff: int | None = None) -> dict | None:
    """单策略 CPCV 过拟合概率（PBO 变体）。

    参数
      excess    : 逐日超额序列(优先用 net 超额 excess_net，即「扣费后真能交易」的序列)
      n_blocks / n_test_blocks : 分块数与测试块数（默认 6/2 → C(6,2)=15 条路径）
      embargo   : 测试块两侧 purge 天数（默认 ~1% 样本，重叠窗口自相关防泄漏）
      min_n     : 序列长度下限，不足返回 None（样本不足噪声，不参与判决）
      min_n_eff : 有效样本下限（若传入则 n_eff 不足也返回 None，与 DSR n_eff 联动）

    返回
      dict(pbo, n_paths, oos_mean_excess, oos_pos_frac,
           prob_oos_neg, prob_oos_nonpos) 或 None。
      pbo ∈ [0,1]：越接近 1 越像过拟合（多数重切路径里超额在样本外翻号或≤0）。
      ⭐ `prob_oos_neg` = `Prob[OOS<0]`（严格小于 0 的路径占比）—— **A53① 指定的显式量**
        （`docs/audit-staleness-20260925/KS-OUT-1.md` DEC-12 选项 A）。
        ⚠ 它**不等于** `1 - oos_pos_frac`：后者是 `Prob[OOS<=0]`，两者只在
        「有路径的 OOS 均值恰为 0」时分叉 —— 而那一分叉正是 `pbo` 第一条子句的边界。
        ⇒ 故一并给出 `prob_oos_nonpos`（= `1 - oos_pos_frac`，`pbo` 的第一条子句），
        ⛔ 不靠「1 减」在消费端现推（两个名字各自可核）。
      ⚠ `pbo` 仍是**并集**（`OOS<=0` **或** 符号翻转），⛔ 不是上面任一占比的别名。
      注: 不报 IS/OOS 名次相关性 —— CPCV 训练/测试是互补块，IS均值与OOS均值天然负相关，
          该数字是机械伪相关、非过拟合信号，故剔除（诚实原则）。
    """
    v = np.asarray(excess, dtype=float)
    v = v[~np.isnan(v)]
    n = len(v)
    if n < min_n:
        return None
    if min_n_eff is not None:
        # 与 factor_backtester._n_eff 同源口径(保守: 只在调用方显式传入时启用)
        if n < 2:
            return None
        sd = v.std(ddof=1)
        if sd <= 0:
            return None
        # 近似有效样本 = n * (1 - 均值自相关)；不引重依赖，这里用一阶自相关下限
        ac1 = np.corrcoef(v[:-1], v[1:])[0, 1] if n > 2 else 0.0
        if np.isnan(ac1):
            ac1 = 0.0
        n_eff_est = n * max(0.0, (1.0 - abs(ac1)) / (1.0 + abs(ac1)))
        if n_eff_est < min_n_eff:
            return None
    if embargo is None:
        embargo = max(1, int(n * 0.01))
    paths = list(cpcv_paths(n, n_blocks, n_test_blocks, embargo))
    fails = 0
    n_oos_neg = 0
    n_oos_nonpos = 0
    oos_means = []
    for tr, te in paths:
        if len(tr) < 10 or len(te) < 10:
            continue
        is_mean = float(v[tr].mean())
        oos_mean = float(v[te].mean())
        oos_means.append(oos_mean)
        if oos_mean < 0:
            n_oos_neg += 1
        if oos_mean <= 0:
            n_oos_nonpos += 1
        if oos_mean <= 0 or (np.sign(oos_mean) != np.sign(is_mean)):
            fails += 1
    if not oos_means:
        return None
    n_paths = len(oos_means)
    return {
        "pbo": round(fails / n_paths, 3),
        "n_paths": n_paths,
        "oos_mean_excess": round(float(np.mean(oos_means)), 6),
        "oos_pos_frac": round(float(np.mean([m > 0 for m in oos_means])), 3),
        # ⭐ A53①：`Prob[OOS<0]` 落成**具名**量（严格 <0）· 并给出 pbo 第一条子句的
        #   同界量（<=0）。两者同一遍循环、同一份 `oos_means` ⇒ ⛔ 无第二把尺子。
        "prob_oos_neg": round(n_oos_neg / n_paths, 3),
        "prob_oos_nonpos": round(n_oos_nonpos / n_paths, 3),
    }


def bh_adjust(pvalues, alpha: float = 0.05) -> list[bool]:
    """Benjamini-Hochberg FDR 校正：返回与 pvalues 等长的显著布尔。

    **step-up**：按 p 升序，阈值 alpha*i/n；找**最大的** i 使 p_(i) ≤ alpha*i/n，
    然后拒绝 rank ≤ i 的全部假设（即「从后往前扫保留最大通过集」）。

    ⚠ #108（09-20 修）：原实现在第一次未通过处 `break` —— 那是 **step-down**，不是 BH。
    关键在于阈值 alpha*i/n 随 rank **递增**，故某个 p 不通过**不能**断言后面的也不通过。
    反例（实测）：n=2, p=[0.03, 0.04] → 阈值 [0.025, 0.05]；正确 BH 的最大 i=2（0.04≤0.05）
    ⇒ 拒绝 2 个；`break` 版在 rank1 停下 ⇒ 拒绝 **0** 个。
    方向是**保守**（漏拒，不产生假阳性），但让报告自称的 FDR 水平与实际不符，且统计功效被
    无谓损耗。修复后 `break` 去掉、持续扫全表取最大 rank。影响面实测：生产注册表当前
    **0 行带 p**（17 行中唯一带 p 的是 composite，已剔除）⇒ 对现行判决 0 翻转，属**潜伏**缺陷。

    输入可含 None（视为不显著）。n=0 返回空列表。
    """
    n = len(pvalues)
    if n == 0:
        return []
    idx = sorted(range(n), key=lambda i: (pvalues[i] is None, pvalues[i]))
    significant = [False] * n
    max_rank = 0
    for rank, i in enumerate(idx, start=1):
        p = pvalues[i]
        if p is None:
            continue
        # 不 break：阈值 alpha*rank/n 随 rank 递增，后面的 p 仍可能通过（step-up 的本质）。
        if p <= alpha * rank / n:
            max_rank = rank
    for rank, i in enumerate(idx, start=1):
        if rank <= max_rank and pvalues[i] is not None:
            significant[i] = True
    return significant


def _self_test() -> None:
    """合成数据自检：真信号 vs 纯噪声，PBO 应能把两者分开。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # Windows stdout 默认 GBK，中文打印会乱码
    except Exception:
        pass
    rng = np.random.default_rng(0)
    n = 2400
    # 真信号: 恒定正漂移 + 噪声（每条 CPCV 路径 OOS 都应为正）
    real = 0.0004 + 0.004 * rng.standard_normal(n)
    # 纯噪声: 零漂移（OOS 约一半路径≤0 → PBO 高）
    noise = 0.004 * rng.standard_normal(n)
    # 过拟合: 前半段正漂移、后半段负漂移（单次 70/30 切分可能漏判 —— ⚠ validate 只有后 30%; CPCV 应报高 PBO）
    overfit = np.concatenate([0.001 + 0.004 * rng.standard_normal(n // 2),
                              -0.001 + 0.004 * rng.standard_normal(n - n // 2)])
    for name, s in [("real", real), ("noise", noise), ("overfit", overfit)]:
        r = pbo_single(s)
        print(f"{name:8s} -> {r}")
    # BH 校正: 一批 20 个 p 值, 3 个显著
    ps = [0.001, 0.003, 0.005] + [0.5] * 17
    rng.shuffle(ps)
    print("BH 校正(3/20 真显著):", sum(bh_adjust(ps)), "个通过")


if __name__ == "__main__":
    _self_test()
