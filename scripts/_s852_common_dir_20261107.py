# -*- coding: utf-8 -*-
"""§6.11(i-3) 第 5 条的**唯一通路**：真实增量里有没有【跨块共同低维方向】。

## 为什么要单独量（而不是从 `sd_pr` 推）

`_s851` 证明 `sd_pr` 的 76× 是**秩天花板**（`PR_b ≤ r=16`）⇒ 它**与数据无关**，
所以它**不能**回答「各块的增量是否指向同一个方向」。`boot_sd` 同理：它只量
`cos` 这个**标量统计量**的离散度，对「方向共同性」是瞎的。
⇒ 必须直接量「每块增量的主方向之间有多像」。

## 统计量（先写清「零信号下它等于多少」）

每块取增量 `ΔA_b = A_b(t2) − A_b(t1)` 的**首右奇异向量** `v_b ∈ R^{d}`（单位向量）。

⭐⭐ **主统计量 = 两两夹角余弦【平方】的均值** `T = mean_{i<j} cos²(v_i, v_j)`。

⚠ 为什么是**平方**（这是本文件跑了两轮正控才抓到的）：SVD 的**符号是任意的**，
`v_b` 与 `−v_b` 不可区分 ⇒ 若直接对 `cos` 取均值，真实共享的那一部分会被
随机的 ±1 抵消成 0（实测：注入 ρ=0.20 时 `mean cos = −0.005`，而 `λ1` 却**正确地**
显示出了 ρ=0.20 的结构）。⇒ 有符号统计量在这里**结构性失明**，必须用平方。

- **白增量** ⇒ `E[cos²] = 1/d`（解析值，⛔ 不是 0，也⛔ 不是 1/√d）。
  ⭐ 这给了一条**不依赖我自己实现的恒等式自证**：合成白向量的 `T` 必须 ≈ `1/d`。
- **共同分量** `v_b ≈ s_b(√ρ·u + √(1−ρ)·e_b)` ⇒ `E[cos²] ≈ ρ² + 1/d`
  ⇒ **`ρ̂ = √(max(0, T − 1/d))` 可直接读作「每块主方向沿共同轴的振幅份额」**
  （ρ̂=0.20 ⇒ 每块约 4% 方差在共同轴上）。

旁证 `λ1((1/n)Σ v vᵀ)` 仍打印，但 ⛔ **不作判据**：它不是一个绝对刻度，
同一个 ρ 下它随块数 n 变（自证 3 当场量），⇒ 真实数据（n=168/28）与合成件（n=6）之间**不可移植**。

## 判据（跑之前写死）

| 结论 | 条件 |
|---|---|
| 有共同方向（实质） | `T > q99_null` **且** `ρ̂ ≥ 0.05`（每块 ≥5% 振幅 ⇒ ≥0.25% 方差） |
| 有共同方向（可忽略量级） | `T > q99_null` **且** `ρ̂ < 0.05` |
| 没有 | `T ≤ q99_null` |
| 不可判 | 块数 < 20 · 半数以上块增量全零 · 零分布标定不一致（经验 sd vs 解析 1/√(2d)） |

⚠ 「没有」只覆盖**首奇异方向**这一个面 ⇒ 同一份代码对 k=1..3 都跑。

用法：

    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s852_common_dir_20261107.py --selftest
    $P -X utf8 scripts/_s852_common_dir_20261107.py --pair 160 180

返回码：0 = 判完（结论在打印里）· 2 = 自证失败 · 6 = 输入不可判 · 8 = 两份快照不是同一次训练
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO = pathlib.Path(__file__).resolve().parents[1]
TRAJ = REPO / "logs/tmp/_mc4/_traj_C"
# 真实 Qwen2.5-7B + LoRA(r=16) 的 A 面坐标数：168 块 d_in=3584 + 28 块 d_in=18944
REAL_N = 168 * 16 * 3584 + 28 * 16 * 18944          # = 18,120,704
N_NULL = 200
SEED_NULL = 20261108
RHO_FLOOR = 0.05
MIN_BLOCKS = 20          # 文件头第 38 行声明的「块数 < 20 ⇒ 不可判」—— 原先只在 docstring 里，代码里没有


def load_A(step_dir: pathlib.Path) -> dict[str, np.ndarray]:
    from safetensors import safe_open
    out = {}
    p = step_dir / "adapter_model.safetensors"
    with safe_open(str(p), "pt") as f:
        for k in f.keys():
            if k.endswith("lora_A.weight"):
                out[k] = f.get_tensor(k).to("cpu").float().numpy()
    return out


def top_dirs(D: list[np.ndarray], ks=(1, 2, 3)) -> dict[int, np.ndarray]:
    """每块的 ΔA（r×d）取第 k 个右奇异向量（k 从 1 起）。返回 {k: V (n×d)}。"""
    out = {}
    for k in ks:
        rows = []
        for m in D:
            _, _, Vh = np.linalg.svd(m.astype(np.float64), full_matrices=False)
            v = Vh[k - 1]
            n = np.linalg.norm(v)
            rows.append(v / n if n > 0 else np.zeros_like(v))
        out[k] = np.stack(rows)
    return out


def cos2_mean(V: np.ndarray) -> float:
    """两两 cos² 的均值（⛔ 不含对角）。白增量的期望 = 1/d。**符号不变**。"""
    n = V.shape[0]
    if n < 2:
        return float("nan")
    C = V @ V.T
    iu = np.triu_indices(n, k=1)
    return float(np.mean(C[iu] ** 2))


def rho_hat(V: np.ndarray) -> float:
    d = V.shape[1]
    return math.sqrt(max(0.0, cos2_mean(V) - 1.0 / d))


def lam1_rel(V: np.ndarray) -> float:
    """λ1((1/n) V Vᵀ) —— **旁证**。⚠ 随 n 漂，⛔ 不作判据。"""
    n = V.shape[0]
    G = V @ V.T
    return float(np.linalg.eigvalsh((G + G.T) / 2.0)[-1] / n)


def _unit_rows(n: int, d: int, rng) -> np.ndarray:
    V = rng.standard_normal((n, d))
    return V / np.linalg.norm(V, axis=1, keepdims=True)


def null_dist(n: int, d: int, reps: int = N_NULL, seed: int = SEED_NULL) -> dict:
    rng = np.random.default_rng(seed)
    T = np.empty(reps)
    L = np.empty(reps)
    for r in range(reps):
        V = _unit_rows(n, d, rng)
        T[r] = cos2_mean(V)
        L[r] = lam1_rel(V)
    return {"T": T, "lam": L}


def verdict_class(V: np.ndarray) -> dict:
    n, d = V.shape
    if n < MIN_BLOCKS:
        # ⚠ 2026-11-08 00:2x：文件头第 38 行早就声明了这条，而代码里**没有**（= 恒真的空判据）。
        #   实测证据：`_traj_SYNTH_*` 只有 6 块，改动前打印「未检出」—— 一个 n=6 的类被当成结论。
        print("\n  类 d_in=%d · n=%d ⇒ **不可判**（块数 < %d；n 这么小时「未检出」只是没功效）"
              % (d, n, MIN_BLOCKS))
        return {"d": d, "n": n, "T": float("nan"), "q99T": float("nan"), "sdT": float("nan"),
                "sd_ana": float("nan"), "rho": float("nan"), "z": float("nan"),
                "lam": float("nan"), "q50l": float("nan"),
                "concl": "不可判（块数 < %d）" % MIN_BLOCKS}
    T = cos2_mean(V)
    rh = rho_hat(V)
    lam = lam1_rel(V)
    nu = null_dist(n, d)
    q99T = float(np.quantile(nu["T"], 0.99))
    sdT = float(np.std(nu["T"], ddof=1))
    meanT = float(np.mean(nu["T"]))
    # 解析 sd：cos² 的方差 ≈ 2/d² ⇒ 均值 sd ≈ √(2/d²·1/npairs) = √2/(d√npairs)
    npairs = n * (n - 1) // 2
    sd_ana = math.sqrt(2.0) / (d * math.sqrt(npairs))
    ratio = sdT / sd_ana
    q50l = float(np.quantile(nu["lam"], 0.50))
    z = (T - meanT) / (sdT + 1e-30)
    print("\n  类 d_in=%d · n=%d · 对数=%d" % (d, n, npairs))
    print("    白臂 T 的解析期望 1/d = %.6f · 合成实测均值 = %.6f（差 %+.2e）" %
          (1.0 / d, meanT, meanT - 1.0 / d))
    print("    零分布 T: q99=%.6f sd=%.6f · 解析 sd=%.6f ⇒ 经验/解析=%.2f× %s" %
          (q99T, sdT, sd_ana, ratio, "" if 0.7 <= ratio <= 1.3 else "⚠ **标定不一致 ⇒ 出数不可读**"))
    print("    实测 T = %.6f (z=%+.2f) ⇒ ρ̂ = %.4f（每块约 %.2f%% 方差在共同轴上）" %
          (T, z, rh, 100 * rh * rh))
    print("    旁证 λ1_rel = %.6f（白 q50 = %.6f，差 %+.4f，⚠ 该差随 n 漂）" %
          (lam, q50l, lam - q50l))
    ok_cal = 0.7 <= ratio <= 1.3
    if not ok_cal:
        concl = "不可判（零分布标定不一致）"
    elif T > q99T and rh >= RHO_FLOOR:
        concl = "有共同方向（实质）"
    elif T > q99T:
        # ⚠ 2026-11-08 00:0x 修（在看任何真实数据之前）：真实规模 n=168/d=3584 下
        #    `sd_ana = 3.33e-6` 而 `RHO_FLOOR=0.05` 对应 z≈750 ⇒ 「T > q99」这一支**几乎恒真**，
        #    ρ̂ 只要 ≥ 2.8e-3（方差份额 8e-6 = 0.0008%）就落进来。
        #    ⇒ 这一支⛔ 不许叫「有共同方向」，它必须显式写成「可检出但量级可忽略」，
        #      且汇总里⛔ 不许让它触发「白增量前提被破坏」。
        concl = "可检出但量级可忽略（ρ̂<%.2f）" % RHO_FLOOR
    else:
        concl = "没有共同方向"
    print("    ⇒ %s" % concl)
    return {"d": d, "n": n, "T": T, "q99T": q99T, "sdT": sdT, "sd_ana": sd_ana,
            "rho": rh, "z": z, "lam": lam, "q50l": q50l, "concl": concl}


# ---------------------------------------------------------------- selftest

def _random_blocks(n: int, d: int, r: int, rng) -> list[np.ndarray]:
    return [rng.standard_normal((r, d)) / math.sqrt(d) for _ in range(n)]


def _injected(nn: int, d: int, r: int, rho: float, rng) -> list[np.ndarray]:
    """秩 1 构造：ΔA_b = w_b ⊗ v_b，v_b = √ρ·u + √(1−ρ)·e_b ⇒ 首个右奇异向量恰为 v_b。

    ⚠ 为什么⛔ 不用「信号 + 各向同性噪声」调幅度：那是个**尖峰模型**，首个右奇异向量
      只在信号 ≳ 噪声**首**奇异值时才转向 ⇒ ρ 对幅度**不连续**（实测 a=0.08 仍得 ρ̂≈0）。
    """
    u = rng.standard_normal(d)
    u /= np.linalg.norm(u)
    out = []
    for _ in range(nn):
        e = rng.standard_normal(d)
        e -= (e @ u) * u
        e /= np.linalg.norm(e)
        v = math.sqrt(rho) * u + math.sqrt(1 - rho) * e
        out.append(np.outer(rng.standard_normal(r), v))
    return out


def selftest() -> int:
    bad = []

    def check(name, cond, msg):
        print("  %-52s %s" % (name, "PASS" if cond else "FAIL  " + msg))
        if not cond:
            bad.append(name)

    n, d, r = 40, 1024, 16
    rng = np.random.default_rng(7)
    V = top_dirs(_random_blocks(n, d, r, rng), ks=(1,))[1]
    T, lam = cos2_mean(V), lam1_rel(V)
    nu = null_dist(n, d)
    q99T = float(np.quantile(nu["T"], 0.99))
    sdT = float(np.std(nu["T"], ddof=1))

    print("=== 自证 1：白增量的 T 必须落在零分布内（否则「有共同方向」恒真）===")
    check("白臂 T ≤ q99", T <= q99T,
          "实测 %.6f 越过白臂 q99 %.6f ⇒ 判据在零信号上就为真" % (T, q99T))

    print("\n=== 自证 2：恒等式 E[cos²]=1/d 必须被合成白向量复现（不依赖我的判据实现）===")
    check("白臂均值 ≈ 1/d（3 个标准误内）",
          abs(float(np.mean(nu["T"])) - 1.0 / d) <= 3 * sdT / math.sqrt(len(nu["T"])),
          "均值 %.6f vs 1/d %.6f ⇒ 统计量的零假设值不是 1/d，整个标定错了"
          % (float(np.mean(nu["T"])), 1.0 / d))
    check("解析 sd 与经验 sd 同量级（0.7–1.3×）",
          0.7 <= sdT / (math.sqrt(2.0) / (d * math.sqrt(n * (n - 1) // 2))) <= 1.3,
          "经验 %.2e vs 解析 %.2e" % (sdT, math.sqrt(2.0) / (d * math.sqrt(n * (n - 1) // 2))))

    print("\n=== 自证 3：ρ̂ 对 n 可移植，`λ1 − 地板` 不可移植（同一注入、三个 n）===")
    RHO_T = 0.2
    ex = {}
    for nn in (6, 10, 40):
        Vn = top_dirs(_injected(nn, d, r, RHO_T, np.random.default_rng(31 + nn)), ks=(1,))[1]
        nun = null_dist(nn, d)
        ex[nn] = (rho_hat(Vn), lam1_rel(Vn) - float(np.quantile(nun["lam"], 0.50)))
        print("    n=%-3d ρ̂=%+.4f · λ1−地板=%+.4f" % (nn, ex[nn][0], ex[nn][1]))
    rr = [ex[k][0] for k in ex]
    lr = [ex[k][1] for k in ex]
    check("ρ̂ 在三个 n 上都 ≈ 0.20（±0.05）", all(abs(x - RHO_T) <= 0.05 for x in rr),
          "ρ̂ = %s ⇒ 估计量随 n 漂，⛔ 不能拿去读真实数据" % ["%.3f" % x for x in rr])
    check("λ1−地板 的跨 n 极差 ≥ 0.02（⇒ 它不是 ρ，⛔ 不可移植）",
          max(lr) - min(lr) >= 0.02,
          "极差只有 %.4f ⇒ 这条旁证的不可移植性没被证实" % (max(lr) - min(lr)))

    print("\n=== 自证 4：注入已知共享方向 ρ=0.20，必须被判出来 ===")
    V2 = top_dirs(_injected(40, d, r, RHO_T, np.random.default_rng(41)), ks=(1,))[1]
    T2, rh2 = cos2_mean(V2), rho_hat(V2)
    check("注入臂 T > q99", T2 > q99T, "T=%+.6f vs q99=%+.6f" % (T2, q99T))
    check("注入臂 ρ̂ ≥ 0.05（实质门限）", rh2 >= RHO_FLOOR, "ρ̂=%.4f" % rh2)

    print("\n=== 自证 5：两支必须分开 —— 白与注入的结论相反 ===")
    w_white = T > q99T and rho_hat(V) >= RHO_FLOOR
    w_inj = T2 > q99T and rh2 >= RHO_FLOOR
    check("白=False 且 注入=True", (not w_white) and w_inj,
          "白=%s 注入=%s ⇒ 判据不能区分两支" % (w_white, w_inj))

    if bad:
        print("\n自证未过 %d 条：%s" % (len(bad), " | ".join(bad)))
        return 2
    print("\n自证 5/5 通过（含 1 条必须变红的坏样本、1 条两支必须分开、1 条不依赖本实现的恒等式）")
    return 0


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", nargs=2, type=int, metavar=("T1", "T2"))
    ap.add_argument("--traj", default=str(TRAJ),
                    help="轨迹目录（默认 C 臂；合成件用它做通路预演）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--ks", type=int, default=3, help="跑前几个奇异序（默认 1..3）")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.pair:
        print("需要 --pair 或 --selftest")
        return 6

    t1, t2 = a.pair
    T0 = pathlib.Path(a.traj)
    d1, d2 = T0 / ("step_%d" % t1), T0 / ("step_%d" % t2)
    for dd in (d1, d2):
        if not (dd / "adapter_model.safetensors").exists():
            print("⛔ 缺 %s ⇒ **不可判**（⛔ 不是「没有共同方向」）" % dd)
            return 6
    s2 = json.loads((d2 / "STATE.json").read_text(encoding="utf-8"))
    if int(s2.get("opt_step", -1)) != t2:
        print("⛔ step_%d/STATE.json 写的是 opt_step=%s ⇒ 目录名与内容不符，不可判"
              % (t2, s2.get("opt_step")))
        return 6

    # ---- 同臂指纹（2026-11-08 加；fail-closed）
    # 上面只校验了 d2 的 opt_step，**完全不比对两份快照的训练身份** ⇒ 若 d1/d2 来自不同臂
    # （不同语料 / seed / config / base_snapshot），本脚本照样给出一个「干净」的结论，
    # 而那个结论与一次合法的跨块测量**逐字同形**。
    # 同族：[[work-style-failure-emits-the-same-verdict-as-a-real-result]]
    # 指纹取 STATE.json 的 `key` 块（逐 step 字段 gstep/opt_step/epoch/elapsed_s/
    # optimizer_saved/saved_at ⛔ 不进指纹 —— 它们按构造每次不同）。
    _MISSING, _ERR = object(), object()

    def _key_of(dd):
        p = dd / "STATE.json"
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("key", _MISSING)
        except FileNotFoundError:
            print("⛔ 缺 %s ⇒ 读不出同臂指纹" % p)
            return _ERR
        except Exception as e:  # noqa: BLE001
            print("⛔ %s 读不动：%r" % (p, e))
            return _ERR

    k1, k2 = _key_of(d1), _key_of(d2)
    if k1 is _ERR or k2 is _ERR:
        print("   ⇒ **不可判**（⛔ 不是「没有共同方向」）")
        return 6
    if (k1 is _MISSING) != (k2 is _MISSING):
        print("⛔ 一份 STATE.json 有 key、另一份没有 ⇒ 两份快照的来源不一致，**不可判**"
              "（⛔ 不是「没有共同方向」）")
        return 8
    if k1 is _MISSING:
        print("⚠ 两份 STATE.json 都没有 key（合成件属此支）⇒ 同臂身份**不可核**；"
              "下游 N≠REAL_N 告警仍生效")
    else:
        def _fp(k):
            return hashlib.sha256(
                json.dumps(k, sort_keys=True, ensure_ascii=False, default=str)
                .encode("utf-8")).hexdigest()

        h1, h2 = _fp(k1), _fp(k2)
        if h1 != h2:
            print("⛔ 两份快照的**训练身份**不同 ⇒ **不可判**（⛔ 不是「没有共同方向」）")
            print("   step_%d key_sha=%s" % (t1, h1[:16]))
            print("   step_%d key_sha=%s" % (t2, h2[:16]))
            for kk in sorted(set(k1) | set(k2)):
                if k1.get(kk) != k2.get(kk):
                    print("   差在 %-14s: %s  vs  %s"
                          % (kk,
                             json.dumps(k1.get(kk), sort_keys=True, ensure_ascii=False)[:70],
                             json.dumps(k2.get(kk), sort_keys=True, ensure_ascii=False)[:70]))
            return 8
        print("✓ 同臂指纹一致 key_sha=%s（seed=%s · base=%s · corpus=%s…）"
              % (h1[:16], k1.get("seed"),
                 str(k1.get("base_snapshot"))[:10],
                 str((k1.get("corpus_sha256") or {}).get("train_prompts.jsonl"))[:10]))

    A1, A2 = load_A(d1), load_A(d2)
    if set(A1) != set(A2):
        print("⛔ 两个快照的 key 集不同（%d vs %d）⇒ 不可判" % (len(A1), len(A2)))
        return 6
    ncoord = sum(m.size for m in A1.values())
    print("=== 共同方向测量：step_%d → step_%d · 块数 %d · 坐标数 %d ===" % (t1, t2, len(A1), ncoord))
    if ncoord != REAL_N:
        print("⚠⚠ **这不是真实 7B adapter**：N = %d ≠ %d ⇒ 下面的数**只证明通路会跑**，"
              "⛔ 不是任何事情的测量。" % (ncoord, REAL_N))

    keys = sorted(A1)
    inc = [A2[k].astype(np.float64) - A1[k].astype(np.float64) for k in keys]
    nz = [int((np.abs(m) > 0).sum()) for m in inc]
    print("  增量全零的块 = %d / %d · 非零坐标中位 = %d" % (sum(1 for x in nz if x == 0), len(nz),
                                                         int(np.median(nz))))
    if sum(1 for x in nz if x == 0) > len(nz) // 2:
        print("⛔ 过半块一个坐标都没动 ⇒ 不可判（两个快照可能是同一份）")
        return 6

    by_d: dict[int, list[np.ndarray]] = {}
    for m in inc:
        by_d.setdefault(m.shape[1], []).append(m)

    res = []
    for kk in range(1, a.ks + 1):
        print("\n########## 第 %d 奇异序 ##########" % kk)
        for dd, mats in sorted(by_d.items()):
            V = top_dirs(mats, ks=(kk,))[kk]
            r = verdict_class(V)
            r["k"] = kk
            res.append(r)
            G = V @ V.T
            _, U = np.linalg.eigh((G + G.T) / 2)
            w = V.T @ U[:, -1]
            nw = np.linalg.norm(w)
            if nw > 0:
                w = w / nw
                pr = float(1.0 / np.sum(w ** 4))
                top = np.argsort(-np.abs(w))[:5]
                print("    该方向的有效坐标数 PR = %.1f / %d · 前 5 坐标 = %s"
                      % (pr, dd, ", ".join("%d:%+.3f" % (i, w[i]) for i in top)))
                r["pr"] = pr

    print("\n=== 汇总（判据在文件头；「没有」只覆盖首 %d 个奇异方向）===" % a.ks)
    for r in res:
        print("  k=%d d=%-5d T=%.6f (z=%+6.2f)  ρ̂=%.4f（方差份额 %.2e）  λ1−地板=%+.4f  ⇒ %s"
              % (r["k"], r["d"], r["T"], r["z"], r["rho"], r["rho"] ** 2,
                 r["lam"] - r["q50l"], r["concl"]))
    # ⚠ 2026-11-08 00:0x 修（⚠ 在看到任何真实数据之前）：原先 `any_yes` 用 startswith("有共同方向")，
    #    于是「统计显著但 ρ̂=0.003」也会把总结论翻成「白增量前提被破坏」。真实规模下那一支几乎恒真 ⇒ 必须拆开。
    any_sub = any(r["concl"].startswith("有共同方向（实质）") for r in res)
    any_det = any(r["concl"].startswith("可检出但量级可忽略") for r in res)
    any_und = any(r["concl"].startswith("不可判") for r in res)
    if any_sub:
        print("\n⇒ 总判：**存在实质的**跨块共同低维方向（ρ̂ ≥ %.2f）"
              "（白增量前提被破坏 ⇒ A0/A3 的 sd 需重估）" % RHO_FLOOR)
    elif any_und:
        print("\n⇒ 总判：**不可判**（有类不可判 —— 原因见上表逐行；⛔ 不写成「没有」）")
    elif any_det:
        print("\n⇒ 总判：**统计上可检出、但量级可忽略**（ρ̂ < %.2f）"
              "⇒ ⛔ **不构成**对 A0/A3「白增量」假设的破坏；方差份额见上表。" % RHO_FLOOR)
    else:
        print("\n⇒ 总判：在前 %d 个奇异方向上**未检出**共同低维方向" % a.ks)
    if any_und and (any_sub or any_det):
        print("   ⚠ 同时有类不可判 ⇒ 上面这句只对**过了标定**的那些类成立。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
