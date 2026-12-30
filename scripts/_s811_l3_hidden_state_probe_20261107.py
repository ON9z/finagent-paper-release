# -*- coding: utf-8 -*-
"""S811 —— 解剖台第三层（L3）：**正确的聚合值，在生成之前是否已在隐状态里？**

## 为什么要有这一件
`s809` 量的是**目标函数**（∂L/∂θ 的质量），`s810` 量的是**行为**（输出是输入的什么函数）。
中间那层 —— **表示** —— 一次都没量过。用户点名要「模型底层 / 接收 / 反馈 / 运输」到动态机理，
缺这一层就⛔ 不能宣称解剖透彻（见 `docs/research/marathon-20261103/DISSECT-COMPUTE-FACE-20261107.md` §10）。

## 判据形状（⭐ 2×2，两个方向都会变红）
                探针 ρ ≈ 0          探针 ρ ≫ 0
  模型输出 ≈ 0   格 D 哪里都没有      格 A 表示里有、读不出  ← 唯一可改造
  模型输出 ≫ 0   格 C 探针法失效      格 B 算得出也读得出

## 三条硬约束（预注册，⛔ 跑之前不许改）
1. ⛔ 不引入新任务：就用冻结面 `mc4_compute_v1` 那 601 道，零泄漏。
2. ⛔ **逐族各训一个探针，不混族** —— 混族时探针可以靠「认族」拿到高 ρ（族本身解释答案量级）
   ⇒ 那是一条**恒真**的判据。
3. ⛔ **必须带置换零分布**（同一批特征、打乱金标 200 次）：3584 维 × ~120 样本的线性探针极易过拟合，
   没有零分布就分不清「读出」与「背下」。

## 已知的口径让步（⚠ 写在这里，⛔ 不藏）
特征标准化用的是**该族全体样本**的均值/方差（⛔ 不是每折各算）。
这**没有**泄漏金标，只泄漏了特征的尺度 ⇒ 对 ρ 的影响是二阶的。
换成每折各算会让置换零分布贵 200×，而本件的目的是**先看有没有信号**。

    python -X utf8 scripts/_s811_l3_hidden_state_probe_20261107.py --selftest
    python -X utf8 scripts/_s811_l3_hidden_state_probe_20261107.py --plan
    python -X utf8 scripts/_s811_l3_hidden_state_probe_20261107.py --dump           # 只抽特征
    python -X utf8 scripts/_s811_l3_hidden_state_probe_20261107.py --adapter <路径> --kind R_nf4
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "evals"))

FACE = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"
OUTDIR = REPO / "logs/tmp/_mc4/_l3_probe"

ALPHAS = (1e-4, 1e-3, 1e-2, 1e-1, 1.0, 10.0, 100.0)
N_FOLD = 5
N_PERM = 200
SEED = 20261107


# ───────────────────────────────────────── 纯数学（⭐ 可在无 GPU/无模型下自测）
def _rank(a: np.ndarray) -> np.ndarray:
    """平均秩（处理并列）。⛔ 不用 argsort 两次那种会把并列拆开的写法。"""
    order = np.argsort(a, kind="mergesort")
    r = np.empty(len(a), dtype=float)
    r[order] = np.arange(len(a), dtype=float)
    # 并列取平均秩
    s = a[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        if j > i:
            r[order[i:j + 1]] = (i + j) / 2.0
        i = j + 1
    return r


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    rx, ry = _rank(np.asarray(x, float)), _rank(np.asarray(y, float))
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    den = np.sqrt((rx * rx).sum() * (ry * ry).sum())
    return float((rx * ry).sum() / den) if den > 0 else 0.0


def folds(n: int, k: int, seed: int) -> list[np.ndarray]:
    """确定性的 k 折（⛔ 不用 sklearn，避免版本口径漂）。"""
    rng = np.random.RandomState(seed)
    idx = rng.permutation(n)
    return [idx[i::k] for i in range(k)]


def oof_spearman(X: np.ndarray, y: np.ndarray, tr_te, alpha: float) -> np.ndarray:
    """留一折外的**预测向量**（长 n，未覆盖处为 nan），供逐折算 ρ。

    ⭐ 用**对偶式**（n < d）：
        pred = K_te_tr (K_tr_tr + a I)^{-1} y_tr ，K 为*标准化后*的线性核。
    """
    n = len(y)
    pred = np.full(n, np.nan)
    G = X @ X.T                                    # n×n，⛔ 不构造 d×d
    for te in tr_te:
        tr = np.setdiff1d(np.arange(n), te)
        A = G[np.ix_(tr, tr)] + alpha * np.eye(len(tr))
        w = np.linalg.solve(A, y[tr] - y[tr].mean())
        pred[te] = G[np.ix_(te, tr)] @ w + y[tr].mean()
    return pred


def cv_rho(X: np.ndarray, y: np.ndarray, tr_te, inner_cache=None) -> float:
    """逐折算 Spearman 再平均（⭐ 逐折可避免折间的整体偏移污染秩相关）。

    alpha **只在训练折内部**用 4 折选（⛔ 不在测试折上选，否则 ρ 自带乐观偏）。
    ⭐ 对偶式：G = X X^T 只算一次；每个 alpha 只解一个 |tr|×|tr| 的小方程。
    """
    n = len(y)
    G = X @ X.T
    per = []
    for te in tr_te:
        tr = np.setdiff1d(np.arange(n), te)
        Gtr = G[np.ix_(tr, tr)]
        ytr = y[tr]
        inner = folds(len(tr), 4, SEED + 1)
        best = (-9.0, ALPHAS[0])
        for a in ALPHAS:
            Ai = a * np.eye(len(tr))
            sc = []
            for ite in inner:
                itr = np.setdiff1d(np.arange(len(tr)), ite)
                w = np.linalg.solve(Gtr[np.ix_(itr, itr)] + Ai[np.ix_(itr, itr)],
                                    ytr[itr] - ytr[itr].mean())
                pv = Gtr[np.ix_(ite, itr)] @ w + ytr[itr].mean()
                sc.append(spearman(pv, ytr[ite]))
            s = float(np.mean(sc))
            if s > best[0]:
                best = (s, a)
        a = best[1]
        w = np.linalg.solve(Gtr + a * np.eye(len(tr)), ytr - ytr.mean())
        pv = G[np.ix_(te, tr)] @ w + ytr.mean()
        per.append(spearman(pv, y[te]))
    return float(np.mean(per))


def analyse_family(X: np.ndarray, y: np.ndarray, n_perm: int = N_PERM) -> dict:
    """X: n×d（已标准化）；y: n。返回 ρ / 置换零分布 / 逐折。"""
    n = len(y)
    tr_te = folds(n, N_FOLD, SEED)
    rho = cv_rho(X, y, tr_te)
    rng = np.random.RandomState(SEED + 7)
    null = np.empty(n_perm)
    for i in range(n_perm):
        yp = rng.permutation(y)
        null[i] = cv_rho(X, yp, tr_te)
    return {"n": n, "rho": rho, "null_mean": float(null.mean()),
            "null_sd": float(null.std(ddof=1)),
            "null_p95": float(np.percentile(null, 95)),
            "z": float((rho - null.mean()) / max(1e-9, null.std(ddof=1)))}


# ───────────────────────────────────────── 自测（已知好样本 + 已知坏样本）
def selftest() -> int:
    bad = 0

    def chk(name, cond, extra=""):
        nonlocal bad
        bad += 0 if cond else 1
        print("  %-52s %s %s" % (name, "OK" if cond else "⛔FAIL", extra))

    rng = np.random.RandomState(0)
    n, d = 120, 60
    # ⭐ 已知好样本：y 是 X 的**线性**函数 ⇒ 探针必须 ρ≈1，且远超零分布
    Xb = rng.randn(n, d)
    w = rng.randn(d)
    yb = Xb @ w
    r1 = analyse_family(Xb, yb, n_perm=30)
    print("   好样本：rho=%.3f null=%.3f±%.3f z=%.1f" %
          (r1["rho"], r1["null_mean"], r1["null_sd"], r1["z"]))
    chk("已知好样本 ⇒ ρ ≥ 0.9", r1["rho"] >= 0.9, "rho=%.3f" % r1["rho"])
    chk("已知好样本 ⇒ z ≥ 5", r1["z"] >= 5, "z=%.1f" % r1["z"])
    # ⛔ 已知坏样本：y 与 X 独立 ⇒ 必须落回零分布（这是判据能「红」的证明）
    yr = rng.randn(n)
    r2 = analyse_family(Xb, yr, n_perm=30)
    print("   坏样本：rho=%.3f null=%.3f±%.3f z=%.1f" %
          (r2["rho"], r2["null_mean"], r2["null_sd"], r2["z"]))
    chk("已知坏样本 ⇒ |z| < 3", abs(r2["z"]) < 3, "z=%.1f" % r2["z"])
    chk("已知坏样本 ⇒ ρ < 0.5", r2["rho"] < 0.5, "rho=%.3f" % r2["rho"])
    # spearman 的两个已知值
    chk("spearman 完全单调 = 1", abs(spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1.0) < 1e-12)
    chk("spearman 完全反序 = -1", abs(spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1.0) < 1e-12)
    # 并列按平均秩：x=[1,1,2,2]→秩[.5,.5,2.5,2.5]；y=[1,2,3,4]→[0,1,2,3]
    # 手算 rho = 4.0 / (2·√5) = 0.894427…（⛔ 不是 0 —— 我第一次把它写成 0，是判据错）
    chk("spearman 并列按平均秩（手算值）",
        abs(spearman([1, 1, 2, 2], [1, 2, 3, 4]) - 4.0 / (2.0 * 5 ** 0.5)) < 1e-9)
    chk("spearman 并列 + 不相关 = 0", abs(spearman([1, 1, 2, 2], [1, 2, 1, 2])) < 1e-12)
    print()
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


# ───────────────────────────────────────── 模型侧
def load_tasks():
    ts = [json.loads(l) for l in FACE.read_text(encoding="utf-8").splitlines() if l.strip()]
    for t in ts:
        t["_fam"] = "_".join(t["id"].rsplit("_", 2)[-2:])
    return ts


def dump_features(kind: str, adapter: str | None, tag: str) -> pathlib.Path:
    """抽「题面最后一个 token」在**每一层**的残差流隐状态（只前向，⛔ 不生成）。"""
    import torch
    from transformers import AutoTokenizer, BitsAndBytesConfig
    import mc4_probe_eval as PE            # ⭐ 复用冻结评测器的建臂函数（准则 32）
    from run import SYSTEM, build_prompt   # ⭐ 复用冻结评测器的题面构造函数

    snap = SNAP_7B()
    PE.SNAP = snap
    tok = AutoTokenizer.from_pretrained(snap, local_files_only=True)
    model = PE.build_arm(kind, adapter or "", torch, BitsAndBytesConfig)

    ts = load_tasks()
    feats, ys, fams, ids = [], [], [], []
    for i, t in enumerate(ts):
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": build_prompt(t)}]
        text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        ids_t = tok(text, add_special_tokens=False, return_tensors="pt").input_ids.to(model.device)
        with torch.no_grad():
            out = model(input_ids=ids_t, use_cache=False, output_hidden_states=True)
        hs = out.hidden_states                      # tuple[L+1] of [1,T,d]
        last = torch.stack([h[0, -1, :].float().cpu() for h in hs]).numpy()   # [L+1, d]
        feats.append(last)
        ys.append(float(t["criteria"]["fields"]["answer"]))
        fams.append(t["_fam"])
        ids.append(t["id"])
        if (i + 1) % 50 == 0:
            print("  ... %d/%d" % (i + 1, len(ts)), flush=True)

    H = np.stack(feats)                             # [n, L+1, d]
    OUTDIR.mkdir(parents=True, exist_ok=True)
    p = OUTDIR / ("feat_%s.npz" % tag)
    np.savez_compressed(p, H=H, y=np.array(ys), fam=np.array(fams), id=np.array(ids))
    print("落盘:", p, "| H shape =", H.shape)
    return p


def SNAP_7B() -> str:
    import mc4_qlora_train as T
    return T.resolve_snap("7b")


def baseline_and_scale(task: dict):
    """⭐ 预注册 §10.2 修订：探针目标 = **残差**，⛔ 不是金标原值。

    理由（§4.4 实测）：股价从 1.4 到 400 元 ⇒ 任何「读表里一个数」的基线都能与金标 ρ≈1。
    不扣掉这一层，一个只会读价格的探针也会报「表示里有」。
    """
    import _s810_what_function_is_it_computing_20261107 as S810
    fam = "_".join(task["id"].rsplit("_", 2)[-2:])
    ms = S810.ROW.findall(task["input"])
    if len(ms) != 20:
        return 0.0, 1.0
    c = [float(x[2]) for x in ms]
    mu = sum(c) / len(c)
    sd = (sum((v - mu) ** 2 for v in c) / len(c)) ** 0.5
    if fam == "up_streak":
        return 2.0, 1.0                      # 该族众数是 2（35.2%），且量纲是「天」⛔ 不用价格尺度
    return c[-1], max(sd, 1e-6)              # 末收盘是一个 token 就能读到的量


def run_on_feature_file(p: pathlib.Path, n_perm: int) -> int:
    z = np.load(p, allow_pickle=False)
    H, y, fam, ids = z["H"], z["y"], z["fam"], z["id"]
    ts = {t["id"]: t for t in load_tasks()}
    bs = [baseline_and_scale(ts[i]) for i in ids]
    h0 = np.array([b[0] for b in bs])
    sc = np.array([b[1] for b in bs])
    print("特征件 =", p, "| H =", H.shape, "| 族 =", sorted(set(fam.tolist())))
    n_lay = H.shape[1]
    rows = []
    for f in sorted(set(fam.tolist())):
        m = fam == f
        y_raw = y[m]
        y_res = (y[m] - h0[m]) / sc[m]
        print("\n══ 族 %s（n=%d）══" % (f, m.sum()))
        best = None
        for L in range(n_lay):
            X = H[m, L, :]
            X = (X - X.mean(0)) / (X.std(0) + 1e-6)
            r_raw = analyse_family(X, y_raw, n_perm=n_perm)
            r = analyse_family(X, y_res, n_perm=n_perm)
            r["layer"] = L
            r["rho_raw_confounded"] = r_raw["rho"]
            r["z_raw_confounded"] = r_raw["z"]
            rows.append({"fam": f, **{k: r[k] for k in
                        ("layer", "n", "rho", "null_mean", "null_sd", "z",
                         "rho_raw_confounded", "z_raw_confounded")}})
            if best is None or r["z"] > best["z"]:
                best = r
        print("   最佳层 = %d | **rho(残差)**=%.3f | 零分布 %.3f±%.3f | z=%.1f"
              % (best["layer"], best["rho"], best["null_mean"], best["null_sd"], best["z"]))
        print("   （对照）rho(原值·被股价水平污染)=%.3f z=%.1f"
              % (best["rho_raw_confounded"], best["z_raw_confounded"]))
        for L in (n_lay - 2, n_lay - 3, n_lay - 4):
            rr = [r for r in rows if r["fam"] == f and r["layer"] == L][0]
            print("   第 %2d 层（倒数第 %d）rho(残差)=%.3f z=%.1f"
                  % (L, n_lay - L, rr["rho"], rr["z"]))
    out = p.with_name(p.stem + "_verdict.json")
    out.write_text(json.dumps({"feature_file": str(p), "n_perm": n_perm,
                               "target": "residual = (y − baseline)/scale",
                               "baseline": "末收盘（up_streak 用众数 2）",
                               "confounded_by_price_level_flag": "rho_raw_confounded",
                               "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n判决件:", out)
    print("""
⚠ 读法（预注册 §10.3，⭐ 用 **rho(残差)** 那两列）：
  探针 ρ ≥ 0.5 且 z ≥ 5  ⇒ 「表示里有」
  探针 z ≤ 2              ⇒ 「表示里没有」
  再与 --emit-json 的模型侧拼 2×2。⛔ 单看探针不构成结论。
  ⚠ `rho_raw_confounded` 是**反例**：§4.4 已实测它可以 = 1.000 而正确率 = 0/121。""")
    return 0


def emit_rho(path: pathlib.Path) -> int:
    """模型侧 ρ：⭐ 同时报「原值」与「残差」两列（残差才可与 L3 探针同口径比较）。"""
    ts = {t["id"]: t for t in load_tasks()}
    d = json.loads(path.read_text(encoding="utf-8"))
    import re
    byfam: dict[str, list] = {}
    for r in d["recs"]:
        t = ts.get(r["id"])
        if t is None:
            continue
        m = re.search(r'"answer"\s*:\s*"?(-?[\d.]+)', r.get("raw") or "")
        if not m:
            continue
        h0, sc = baseline_and_scale(t)
        g = float(t["criteria"]["fields"]["answer"])
        byfam.setdefault(t["_fam"], []).append((float(m.group(1)), g, (g - h0) / sc))
    print("══ 模型侧（%s）══" % path.name)
    print("   %-10s %4s  %-16s %-16s" % ("族", "n", "rho(原值·污染)", "rho(残差·可比)"))
    for f, v in sorted(byfam.items()):
        a = np.array([x[0] for x in v])
        b = np.array([x[1] for x in v])
        c = np.array([x[2] for x in v])
        print("   %-10s %4d  %+16.3f %+16.3f"
              % (f, len(v), spearman(a, b), spearman(a, c)))
    print("""
⚠ `rho(原值)` 是**坏代理**：§4.4 实测 BASE 在 avg_close 上 = +1.000 而正确率 0/121 ——
   它量的是「股票之间谁贵」。**2×2 判据只用 rho(残差)。**""")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--kind", default="R_nf4")
    ap.add_argument("--adapter", default="")
    ap.add_argument("--tag", default="base")
    ap.add_argument("--features", default="")
    ap.add_argument("--n-perm", type=int, default=N_PERM)
    ap.add_argument("--emit-json", default="")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.plan:
        print("预注册见 docs/research/marathon-20261103/DISSECT-COMPUTE-FACE-20261107.md §10")
        print("  α 网格 =", ALPHAS, "| 折数 =", N_FOLD, "| 置换 =", N_PERM)
        print("  触发条件：_s763 训练进程退出 且 nvidia-smi 显存 < 2000 MiB")
        return 0
    if a.dump:
        dump_features(a.kind, a.adapter or None, a.tag)
        return 0
    if a.emit_json:
        return emit_rho(pathlib.Path(a.emit_json))
    if a.features:
        return run_on_feature_file(pathlib.Path(a.features), a.n_perm)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
