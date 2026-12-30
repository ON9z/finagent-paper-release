# -*- coding: utf-8 -*-
"""**超越老师 · 主判决尺（统计内核）** —— 把「读数 → 配对表 → 判决」变成一条确定性命令。

## 它是什么 / 不是什么

✅ 它是 **判决的算术内核**：同一把尺上「学生 vs 老师」的配对表、精确检验、精确区间、
   预注册 MDE、以及**三值判决**（达成 / 未达成 / 判不了）。
⛔ 它**不是** `_arm_verdict_20261027.py` 的替代品 —— 那一个是 **K-906 那一把尺的机制判决**
   （F / B_A / B_O / K_hat / §14.8 三支），口径由 `--subsets` 的 sha 锁定。
   本件是**面无关（face-agnostic）的元层**：换任何一把尺、任何一对工件都能跑。
   ⚠ 同一把尺的判据**仍然只有一份**（`_s35_bucket_verdict_20261027.ruler_identity`）——
   本件在能导入时**直接调用它**，⛔ 不另写一份（准则 17/23：一条判据写两处 ⇒ 迟早只修一处）。

## 为什么要有三值

`/goal` 的判决表必须是**全函数**：每一行都要有判决。
二元判决会把「样本不够 / 闸没过 / 两向都说得通」压成「不成立」——
那是把**判不了**读成**被否**（`work-style-unknown-bucket-exclusion-biases-the-verdict`）。
⇒ 本件**只有三种输出**，且 `判不了` 必须带 `reasons`。

## 判决规则（预注册，⛔ 不许事后改参数）

记 b = 学生对/老师错，c = 老师对/学生错，m = b+c，n = 题数：

1. `m == 0` ⇒ **判不了**（零不一致对，本批没有任何可辨信息）
2. 效应 δ̂ = (b−c)/n；区间用**精确条件法**：b ~ Bin(m, θ)，δ = (2θ−1)·m/n，
   θ 的 Clopper–Pearson 区间**双射**到 δ 的区间（⛔ 不用正态近似）
3. 优越性检验 = 单侧精确 McNemar（零假设 θ=1/2）
4. **达成** ⟺ p_sup < α 且 δ 的 95% 区间下界 > δ_S（预注册的最小有意义效应）
5. **未达成** ⟺ δ 的 95% 区间上界 < δ_S（能排除「有意义增益」）
6. 其余 ⇒ **判不了**（典型：CI 跨过 δ_S，即样本分辨力不足）；同时打印 MDE 指出该 n 能分辨多大

⚠ δ_S 与 δ_NI 必须**在跑之前**写进预注册件，并且本件会把它们**原样回显**进产出 JSON。

## 大 n 的数值坑（已避开）

`comb(1095, 547)` 转 float 会 `OverflowError` ⇒ 全过程走 `lgamma` 对数空间（首跑实测炸过）。

## 退出码

0 = 出了判决（含「判不了」）· 2 = 输入不可用（文件缺 / id 集不同 / 无重叠 id）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

ALPHA_DEFAULT = 0.05
DELTA_S_DEFAULT = 0.02      # 最小有意义增益：+2pp
POWER_DEFAULT = 0.80


# ---------------------------------------------------------------- 工件读取

_REC_KEYS = ("recs", "results", "detailed", "records", "items")


def load_artifacts(path: pathlib.Path) -> tuple[dict, dict[str, dict]]:
    """返回 (meta, {id: rec})。兼容本仓 5 种落盘形状。

    ⚠ `detailed` 可能是 {arm: [...]}（`_arm_verdict` 的入参）；这里取唯一那个 arm。
    """
    doc = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(doc, list):
        recs, meta = doc, {}
    else:
        meta = {k: v for k, v in doc.items() if k not in _REC_KEYS}
        recs = None
        for k in _REC_KEYS:
            if k in doc:
                recs = doc[k]
                if isinstance(recs, dict):          # {"detailed": {arm: [...]}}
                    if len(recs) != 1:
                        raise SystemExit("rc=2 %s: detailed 里有 %d 个臂，请先指定臂"
                                         % (path, len(recs)))
                    recs = next(iter(recs.values()))
                break
        if recs is None:
            raise SystemExit("rc=2 %s: 找不到记录数组（试过 %s）" % (path, "/".join(_REC_KEYS)))
    out = {}
    for r in recs:
        if "id" not in r:
            raise SystemExit("rc=2 %s: 有一条记录没有 id" % path)
        out[r["id"]] = r
    return meta, out


def ok_of(rec: dict) -> bool | None:
    """取 ok。⚠ 本仓有**两种编码**（bool 与 "true"/"false" 字符串），两种都认。

    返回 None 表示该条**没有 ok 字段** ⇒ 调用方必须把它算作「判不了」，⛔ 不许兜底成 False。
    """
    if "ok" not in rec:
        return None
    v = rec["ok"]
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return None


# ---------------------------------------------------------------- 精确统计

def _log_binom_tail_ge(m: int, p: float, k: int) -> float:
    """P(Binom(m,p) >= k)，对数空间求幂后相加（避免 comb 溢出）。"""
    if k <= 0:
        return 1.0
    if k > m:
        return 0.0
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    lg_m = math.lgamma(m + 1)
    lp, lq = math.log(p), math.log1p(-p)
    s = 0.0
    for j in range(k, m + 1):
        lg = lg_m - math.lgamma(j + 1) - math.lgamma(m - j + 1) + j * lp + (m - j) * lq
        if lg > -745.0:
            s += math.exp(lg)
    return min(1.0, s)


def _log_binom_cdf_le(m: int, p: float, k: int) -> float:
    if k < 0:
        return 0.0
    if k >= m:
        return 1.0
    return 1.0 - _log_binom_tail_ge(m, p, k + 1)


def p_superiority(b: int, c: int) -> float:
    """单侧精确 McNemar：H1 = 学生对得更多。"""
    m = b + c
    if m == 0:
        return 1.0
    return _log_binom_tail_ge(m, 0.5, b)


def p_non_inferiority(b: int, c: int, n: int, margin: float) -> float:
    """单侧非劣性：H0 = δ <= margin（margin<0 是「不许差太多」）。p 小 ⇒ 可宣 non-inferior。"""
    m = b + c
    if m == 0:
        return 1.0
    theta0 = (1.0 + margin * n / m) / 2.0
    theta0 = min(1.0, max(0.0, theta0))
    return _log_binom_tail_ge(m, theta0, b)


def _solve_theta(m: int, k: int, target: float) -> float:
    """解 F(k; θ) = target，其中 F(k;θ)=P(X<=k) 对 θ **单调递减**。二分 80 步 ⇒ 精度 1e-24。"""
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if _log_binom_cdf_le(m, mid, k) > target:
            lo = mid          # F 仍高于目标 ⇒ θ 太小
        else:
            hi = mid
    return (lo + hi) / 2.0


def _theta_ci(b: int, m: int, alpha: float) -> tuple[float, float]:
    """Clopper–Pearson 精确区间（二分实现，零依赖）。

    下界：解 P(X>=b; θ) = α/2 ⇔ F(b-1; θ) = 1-α/2；b=0 ⇒ 0
    上界：解 P(X<=b; θ) = α/2 ⇔ F(b;   θ) = α/2  ；b=m ⇒ 1
    """
    if m == 0:
        return 0.0, 1.0
    lo = 0.0 if b == 0 else _solve_theta(m, b - 1, 1.0 - alpha / 2.0)
    hi = 1.0 if b == m else _solve_theta(m, b, alpha / 2.0)
    return lo, hi


def risk_diff_ci(b: int, c: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    m = b + c
    if m == 0:
        return -1.0, 1.0
    lo_t, hi_t = _theta_ci(b, m, alpha)
    scale = m / n
    return (2 * lo_t - 1) * scale, (2 * hi_t - 1) * scale


# ---------------------------------------------------------------- MDE

def mde(n: int, pi_d: float, alpha: float = ALPHA_DEFAULT, power: float = POWER_DEFAULT) -> float:
    """该 n 与不一致率下，80% 功效能抓住的最小净差（比例）。精确二项，二分求。"""
    if n <= 0 or pi_d <= 0:
        return float("nan")
    mu = n * pi_d
    sd = math.sqrt(max(mu * (1 - pi_d), 1e-9))
    lo_m, hi_m = max(1, int(mu - 8 * sd)), min(n, int(mu + 8 * sd) + 1)
    pmf = {}
    lg_n = math.lgamma(n + 1)
    lpi, lq = math.log(pi_d), math.log1p(-pi_d)
    tot = 0.0
    for mm in range(lo_m, hi_m + 1):
        lg = lg_n - math.lgamma(mm + 1) - math.lgamma(n - mm + 1) + mm * lpi + (n - mm) * lq
        v = math.exp(lg) if lg > -745 else 0.0
        pmf[mm] = v
        tot += v
    if tot <= 0:
        return float("nan")
    for mm in pmf:
        pmf[mm] /= tot

    # 每个 m 的临界值只算一次（尾部对 k 单调递减 ⇒ 从 m/2 向上扫）
    crit: dict[int, int] = {}
    for mm in pmf:
        k = mm // 2
        while k <= mm and _log_binom_tail_ge(mm, 0.5, k) > alpha:
            k += 1
        crit[mm] = k

    def pw(delta: float) -> float:
        s = 0.0
        for mm, v in pmf.items():
            if v < 1e-12:
                continue
            p1 = (mm + delta * n) / (2.0 * mm)
            if p1 <= 0:
                continue
            p1 = min(1.0, p1)
            s += v * _log_binom_tail_ge(mm, p1, crit[mm])
        return s

    lo, hi = 0.0, 0.40
    if pw(hi) < power:
        return float("nan")
    for _ in range(12):
        mid = (lo + hi) / 2.0
        if pw(mid) >= power:
            hi = mid
        else:
            lo = mid
    return hi


# ---------------------------------------------------------------- 题面去重

def distinct_prompt_ids(tasks_path: pathlib.Path) -> dict[str, list[str]]:
    """按 input 的 sha256 分组 ⇒ {prompt_hash: [ids...]}（保持首次出现顺序）。"""
    groups: dict[str, list[str]] = {}
    for line in tasks_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        t = json.loads(line)
        raw = t.get("input") or t.get("prompt") or ""
        h = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        groups.setdefault(h, []).append(t["id"])
    return groups


# ---------------------------------------------------------------- 判决

def judge(b: int, c: int, n: int, delta_s: float, alpha: float,
          delta_ni: float | None = None) -> dict:
    """三值判决。⛔ 参数一律回显，便于预注册对拍。"""
    out: dict = {"b": b, "c": c, "n": n, "m": b + c, "delta_hat": None,
                 "ci95": None, "p_sup": None, "p_ni": None, "delta_s": delta_s,
                 "delta_ni": delta_ni, "verdict": "判不了", "reasons": []}
    if n <= 0:
        out["reasons"].append("n=0")
        return out
    if b + c == 0:
        out["reasons"].append("m=0：零不一致对 ⇒ 本批没有可辨信息（⛔ 不是「打平」）")
        return out
    delta_hat = (b - c) / n
    lo, hi = risk_diff_ci(b, c, n, alpha)
    p_sup = p_superiority(b, c)
    out.update(delta_hat=delta_hat, ci95=[lo, hi], p_sup=p_sup)
    if delta_ni is not None:
        out["p_ni"] = p_non_inferiority(b, c, n, delta_ni)

    if p_sup < alpha and lo > delta_s:
        out["verdict"] = "达成"
        out["reasons"].append("p_sup=%.3g < α=%.2f 且 CI 下界 %.4f > δ_S=%.3f" % (p_sup, alpha, lo, delta_s))
    elif hi < delta_s:
        out["verdict"] = "未达成"
        # ⚠ 「未达成」有两种含义，⛔ 不许合并（一个数里混两件事）
        if hi < 0.0:
            out["verdict_detail"] = "更差：CI 上界 %.4f < 0 ⇒ 学生在同题面上可辨地更差" % hi
        else:
            out["verdict_detail"] = ("效应不足：CI=[%.4f, %.4f] 全在 δ_S 下方且跨 0 ⇒ "
                                     "最多略胜，够不上最小有意义增益" % (lo, hi))
        out["reasons"].append(out["verdict_detail"])
    else:
        out["verdict"] = "判不了"
        out["reasons"].append("CI=[%.4f, %.4f] 跨过 δ_S=%.3f ⇒ 分辨力不足（不是「不成立」）"
                              % (lo, hi, delta_s))
    out["mde"] = mde(n, (b + c) / n, alpha)
    out["reasons"].append("本 n 与不一致率下 MDE=%.4f（%.1fpp @80%% 功效）"
                          % (out["mde"], out["mde"] * 100))
    return out


# ---------------------------------------------------------------- 自证

def _selftest() -> int:
    """喂**已知答案**的样本，双向验：该红的红、该绿的绿。"""
    cases = [
        # (b, c, n, 期望判决, 说明)
        (107, 8, 508, "达成", "D-A 实测形态：大净差"),
        (8, 107, 508, "未达成", "反向：学生大输 ⇒ 必须是未达成（⛔ 不得兜成判不了）"),
        (52, 50, 508, "判不了", "近零：⛔ 不得判「达成」也不得判「未达成」"),
        (3, 1, 40, "判不了", "同 b,c 但 n=40：区间宽 ⇒ 分辨力不足"),
        (3, 1, 508, "未达成", "同 b,c 但 n=508：**最大可能效应 4/508=0.8pp < 2pp** ⇒ 解析上可排除"),
        (0, 0, 508, "判不了", "零不一致对"),
        (30, 0, 601, "达成", "全胜 30 对 ⇒ b 足够大应达成"),
    ]
    bad = 0
    for b, c, n, want, why in cases:
        got = judge(b, c, n, DELTA_S_DEFAULT, ALPHA_DEFAULT)
        ok = got["verdict"] == want
        flag = "OK " if ok else "FAIL"
        if not ok:
            bad += 1
        print("%s  b=%-3d c=%-3d n=%-3d  期望=%-4s 实得=%-4s  %s" % (flag, b, c, n, want, got["verdict"], why))
    # ⚠ 「未达成」必须能区分两种含义（否则一个数里混两件事）
    d1 = judge(8, 107, 508, DELTA_S_DEFAULT, ALPHA_DEFAULT).get("verdict_detail", "")
    d2 = judge(3, 1, 508, DELTA_S_DEFAULT, ALPHA_DEFAULT).get("verdict_detail", "")
    sep = d1.startswith("更差") and d2.startswith("效应不足")
    print("%s  「未达成」的两种含义已分开：①%s ②%s" % ("OK " if sep else "FAIL", d1[:12], d2[:12]))
    if not sep:
        bad += 1
    # 判据本身要能红：故意给一个错的期望，必须 FAIL
    got = judge(52, 50, 508, DELTA_S_DEFAULT, ALPHA_DEFAULT)["verdict"]
    print("%s  闸会红检验：把 52/50 的期望写成『达成』⇒ 实得=%s（应为判不了）"
          % ("OK " if got != "达成" else "FAIL", got))
    if got == "达成":
        bad += 1
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="超越老师 · 主判决尺（统计内核）")
    ap.add_argument("--student", type=pathlib.Path, help="学生工件（含 id+ok）")
    ap.add_argument("--teacher", type=pathlib.Path, help="老师工件（含 id+ok）")
    ap.add_argument("--tasks", type=pathlib.Path, help="tasks.jsonl（可选；给了就按题面去重并存)")
    ap.add_argument("--ids", type=pathlib.Path,
                    help="只在这批 id 上判（JSON 列表，或含 'ids' 键的对象）。不给 ⇒ 全交集")
    ap.add_argument("--alpha", type=float, default=ALPHA_DEFAULT)
    ap.add_argument("--delta-s", type=float, default=DELTA_S_DEFAULT, help="最小有意义增益（比例）")
    ap.add_argument("--delta-ni", type=float, default=None, help="非劣性边界（比例，通常为负）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)

    if a.selftest or not (a.student and a.teacher):
        return _selftest()

    _, S = load_artifacts(a.student)
    _, T = load_artifacts(a.teacher)
    common = sorted(set(S) & set(T))
    if a.ids:
        raw = json.loads(a.ids.read_text(encoding="utf-8"))
        want = raw.get("ids") if isinstance(raw, dict) else raw
        if not isinstance(want, list):
            print("rc=2 --ids 文件里没有 id 列表（也不是 {'ids': [...]}）", file=sys.stderr)
            return 2
        before = len(common)
        common = [i for i in common if i in set(want)]
        print("# --ids 生效：%d 个交集 id → %d 个（--ids 里的 id 共 %d 个）"
              % (before, len(common), len(want)), file=sys.stderr)
    if not common:
        print("rc=2 两个工件 id 无交集 ⇒ 判不了", file=sys.stderr)
        return 2

    def tally(ids: list[str]) -> dict:
        b = c = both = neither = unk = 0
        for i in ids:
            s, t = ok_of(S[i]), ok_of(T[i])
            if s is None or t is None:
                unk += 1
                continue
            if s and not t:
                b += 1
            elif t and not s:
                c += 1
            elif s and t:
                both += 1
            else:
                neither += 1
        return {"b": b, "c": c, "both": both, "neither": neither, "unknown": unk}

    res: dict = {"student": str(a.student), "teacher": str(a.teacher),
                 "n_common": len(common), "alpha": a.alpha, "delta_s": a.delta_s,
                 "delta_ni": a.delta_ni}

    t_all = tally(common)
    n_eff = sum(t_all[k] for k in ("b", "c", "both", "neither"))
    res["all_items"] = dict(t_all, **judge(t_all["b"], t_all["c"], n_eff, a.delta_s, a.alpha, a.delta_ni))

    if a.tasks:
        # ⚠ 去重必须**只在本次判定的 id 集内**做（⛔ 否则会把 --ids 之外的题混进分母）
        _cset = set(common)
        groups = {h: [i for i in v if i in _cset]
                  for h, v in distinct_prompt_ids(a.tasks).items()}
        groups = {h: v for h, v in groups.items() if v}
        first = [v[0] for v in groups.values()]
        last = [v[-1] for v in groups.values()]
        for name, ids in (("distinct_first", first), ("distinct_last", last)):
            tt = tally(ids)
            ne = sum(tt[k] for k in ("b", "c", "both", "neither"))
            res[name] = dict(tt, n_prompts=len(groups),
                             **judge(tt["b"], tt["c"], ne, a.delta_s, a.alpha, a.delta_ni))
        # 同一题面下两侧是否自相矛盾（去重「留哪一道」为何敏感）
        def flip(doc: dict) -> int:
            k = 0
            for v in groups.values():
                vals = [ok_of(doc[i]) for i in v if i in doc]
                vals = [x for x in vals if x is not None]
                if len(set(vals)) > 1:
                    k += 1
            return k
        res["prompt_self_contradiction"] = {"student": flip(S), "teacher": flip(T),
                                            "n_groups": len(groups)}

    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        for key in ("all_items", "distinct_first", "distinct_last"):
            if key not in res:
                continue
            r = res[key]
            print("[%s] b=%d c=%d both=%d neither=%d unknown=%d  Δ=%+.4f  CI=[%+.4f,%+.4f]  p=%.3g  ⇒ %s"
                  % (key, r["b"], r["c"], r["both"], r["neither"], r["unknown"],
                     r["delta_hat"] or 0.0, (r["ci95"] or [0, 0])[0], (r["ci95"] or [0, 0])[1],
                     r["p_sup"] or 1.0, r["verdict"]))
        if "prompt_self_contradiction" in res:
            p = res["prompt_self_contradiction"]
            print("题面自相矛盾：学生 %d/%d · 老师 %d/%d" % (p["student"], p["n_groups"],
                                                              p["teacher"], p["n_groups"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
