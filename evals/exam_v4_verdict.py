# -*- coding: utf-8 -*-
"""MC-4 考试 v4 判决器 —— **只实现** `docs/mc4-exam-v4-design-20261019.md` §5.2。

主判决（预注册，⛔ 看过学生数据之后不许改）
  1. 每个构念面 c 先算 `Δ_c = mean_{i∈c}(ok_student(i) − ok_teacher(i))`，
     c 的样本 = A 卷 24 + B 卷 24 = **48 题**（两卷是**同一个构念**的两次测量，⛔ 不是 16 个单位）。
  2. 对**准入**的构念做**单样本双侧 t 检验**（df = n_valid − 1，α=0.05）。
     WIN  ⇐ mean(Δ_c) > 0 且 p < 0.05
     LOSS ⇐ mean(Δ_c) < 0 且 p < 0.05
     TIE  ⇐ 其余
     VOID ⇐ 准入构念 < 6 / 8（尺子没造好，⛔ 不是「学生不行」）
  3. 准入 = **老师在该构念上不是全对**（k < n）。⚠ 这里必须用精确判据，
     ⛔ 不能写 `wilson_upper(...) < 1.0`：`wilson_upper(48,48)=0.9999999999999998`
     ⇒ 满分老师会被判成「不饱和」= **闸在最该拦的那一档恒真**（见 `exam_v4_gate.py` 的同名自检）。

只报不判
  · 8 个 Δ_c 的 **cluster bootstrap** 95% 百分位区间（重采样单位 = 构念面，10,000 次）；
  · v3 口径的 **session 级符号检验**（k/m/p）；
  · 两侧的**截断率**（`finish_reason=length`）—— 冻结预算 3000 下截断是**真失败**，
    但它与本判决要测的能力无关，必须单独列出来（见设计 §2-⑥：截断曾被当成能力差）。

⚠ 排除饱和构念会把 mean(Δ) **往上推**（那些构念 Δ_c ≤ 0 是结构上注定的）⇒ 本脚本
  把这条偏差方向**打在输出里**，不让 WIN 看起来比它实际更强。

⛔ 本脚本不改任何输入文件；`--selftest` 喂已知好/坏样本，证明它**会红也会绿**。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
EXAM = REPO / "evals" / "frozen" / "mc4_exam_v4"

N_PER_CONSTRUCT = 48
MIN_ADMISSIBLE = 6
ALPHA = 0.05
BOOT_N = 10000
BOOT_SEED = 20261019


# ───────────────────────────────────────────── 读入
def load_jsonl(p) -> list:
    out = []
    for ln, raw in enumerate(pathlib.Path(p).read_bytes().splitlines(), 1):
        if not raw.strip():
            continue
        try:
            out.append(json.loads(raw.decode("utf-8")))
        except Exception as e:
            raise SystemExit("⛔ %s:%d %s" % (p, ln, e))
    return out


def pick_recs(obj, arm=None):
    """接受三种形状：{recs:[...]} / {detailed:{arm:[...]}} / 裸 list。"""
    if isinstance(obj, list):
        return obj
    if "recs" in obj:
        return obj["recs"]
    if "detailed" in obj:
        d = obj["detailed"]
        if arm is None:
            if len(d) != 1:
                raise SystemExit("⛔ detailed 有 %d 条臂，必须 --arm 指定：%s" % (len(d), sorted(d)))
            arm = next(iter(d))
        if arm not in d:
            raise SystemExit("⛔ arm=%s 不在 %s" % (arm, sorted(d)))
        return d[arm]
    raise SystemExit("⛔ 认不出 records 形状：%s" % sorted(obj)[:8])


def index(recs, who) -> dict:
    out = {}
    for r in recs:
        rid = r.get("id")
        if rid is None:
            raise SystemExit("⛔ %s 有一条没有 id" % who)
        if rid in out:
            raise SystemExit("⛔ %s 的 id 重复：%s" % (who, rid))
        if "ok" not in r:
            raise SystemExit("⛔ %s 的 %s 没有 ok 字段" % (who, rid))
        out[rid] = bool(r["ok"])
    return out


def trunc_rate(recs) -> tuple:
    """(截断票占比, 截断的条目数)。⚠ 只认 `finish`/`finish_votes` 里**明确**写着的 length。"""
    tot = hit = 0
    for r in recs:
        fv = r.get("finish_votes")
        if isinstance(fv, list) and fv:
            tot += len(fv)
            hit += sum(1 for x in fv if x == "length")
        elif "finish" in r:
            tot += 1
            hit += 1 if r.get("finish") == "length" else 0
    return (hit / tot if tot else float("nan"), hit)


def vote_anomalies(recs) -> dict:
    """票级异常：**API 报错票**与**截断票**。

    ⚠ 为什么必须单独报：「报错」和「答错」在判决里都记成 `ok=False`。
    若某个构念的报错票集中（限流 / 超时 / 5xx），它会被读成**能力差**，
    而准入判据（老师不是全对）恰好**更容易**让这种坏构念进主判决 —— 两个错叠在一起。
    ⚠ 两种件形状都要吃：老师件有 `finish_votes`（每票一条），学生件只有 `finish`（一票）。
    """
    ev = lv = tv = 0
    for r in recs:
        fv = r.get("finish_votes")
        if isinstance(fv, list) and fv:
            tv += len(fv)
            ev += sum(1 for x in fv if x == "error")
            lv += sum(1 for x in fv if x == "length")
        elif "finish" in r:
            tv += 1
            ev += 1 if r.get("finish") == "error" else 0
            lv += 1 if r.get("finish") == "length" else 0
    return {"error_votes": ev, "length_votes": lv, "total_votes": tv,
            "error_rate": (ev / tv) if tv else float("nan"),
            "length_rate": (lv / tv) if tv else float("nan")}


def vote_parity(recs) -> dict:
    """多票多数 vs 单票：**老师多票相对学生单次 greedy 的净优势**（只报）。

    ⚠ 为什么必须量（2026-10-19 实测）：`§5.4` 原先写「对确定性解码，多数票与单次等价」——
       **这句话被实测推翻**：v4 老师 384 题里 **51 题（13.3%）三种票型不一致**
       ⇒ `temperature=0` 在这个 API 上**不是**确定性的。
       多数票给老师 **+8 题（0.9036 → 0.9245，+2.1pp）**，而学生只有一次 greedy。
    ⇒ 判决取**两侧口径里对 WIN 更不利**的那一个（双向夹逼，准则 [05]）：
      多数票口径（老师占优）下 WIN 才算 WIN；单票口径只作敏感性。
    """
    n = mix = v0_ok = maj_ok = 0
    for r in recs:
        fv = r.get("ok_votes")
        if isinstance(fv, list) and fv:
            n += 1
            mix += 1 if len(set(fv)) > 1 else 0
            v0_ok += 1 if fv[0] else 0
            maj_ok += 1 if (sum(fv) * 2 > len(fv)) else 0
    return {"n": n, "mixed": mix, "mixed_rate": (mix / n) if n else float("nan"),
            "single_vote_acc": (v0_ok / n) if n else float("nan"),
            "majority_acc": (maj_ok / n) if n else float("nan"),
            "majority_gain": (maj_ok - v0_ok) if n else 0}


# ───────────────────────────────────────────── 统计
def _betacf(a, b, x):
    """正则不完全 Beta 的连分式（Lentz）。返回 CF 值。"""
    MAXIT, EPS, FPMIN = 300, 3e-16, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < EPS:
            break
    return h


def _betai(a, b, x) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                  + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_two_sided_p(t: float, df: int) -> float:
    """P(|T_df| ≥ |t|) —— P = I_{df/(df+t²)}(df/2, 1/2)。"""
    if df <= 0:
        raise ValueError("df 必须 > 0")
    if math.isinf(t):
        return 0.0
    return _betai(df / 2.0, 0.5, df / (df + t * t))


def one_sample_t(xs) -> dict:
    n = len(xs)
    if n < 2:
        return {"n": n, "mean": (xs[0] if xs else float("nan")),
                "sd": float("nan"), "se": float("nan"),
                "t": float("nan"), "df": n - 1, "p": float("nan")}
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / (n - 1)
    sd = math.sqrt(var)
    se = sd / math.sqrt(n)
    if se == 0.0:
        t = float("inf") if mean > 0 else (-float("inf") if mean < 0 else 0.0)
    else:
        t = mean / se
    return {"n": n, "mean": mean, "sd": sd, "se": se, "t": t, "df": n - 1,
            "p": t_two_sided_p(t, n - 1)}


def binom_two_sided(k, m) -> float:
    n = k + m
    if n == 0:
        return 1.0
    hi = max(k, m)
    tail = sum(math.comb(n, i) for i in range(hi, n + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def cluster_bootstrap(xs, n_boot=BOOT_N, seed=BOOT_SEED) -> dict:
    """重采样单位 = **构念面**（⛔ 不是题、⛔ 不是 A/B 卷）。百分位区间。"""
    rnd = random.Random(seed)
    n = len(xs)
    if n == 0:
        return {"lo": float("nan"), "hi": float("nan"), "n_boot": 0}
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += xs[rnd.randrange(n)]
        means.append(s / n)
    means.sort()
    lo = means[int(0.025 * (n_boot - 1))]
    hi = means[int(0.975 * (n_boot - 1))]
    return {"lo": lo, "hi": hi, "n_boot": n_boot, "seed": seed}


# ───────────────────────────────────────────── 判决
def per_construct(rows, teacher, student) -> dict:
    out = {}
    for r in rows:
        c = r["sub_axis"]
        a = out.setdefault(c, {"n": 0, "t": 0, "s": 0, "d": [],
                               "only_t": 0, "only_s": 0})
        to, so = teacher[r["id"]], student[r["id"]]
        a["n"] += 1
        a["t"] += 1 if to else 0
        a["s"] += 1 if so else 0
        a["d"].append((1 if so else 0) - (1 if to else 0))
        a["only_t"] += 1 if (to and not so) else 0
        a["only_s"] += 1 if (so and not to) else 0
    for c, a in out.items():
        a["tacc"] = a["t"] / a["n"]
        a["sacc"] = a["s"] / a["n"]
        a["delta"] = sum(a["d"]) / a["n"]
        a["admissible"] = a["t"] < a["n"]     # ⭐ 精确判据：老师**全对**才饱和
    return out


def strata(rows, teacher, student, key) -> dict:
    """按某一列分层报准确率。**只报不判** —— 它的唯一用途是发现
    「合并口径赢了、而每一层都是平/负」这种**集中性**（增益只在某个角落）。"""
    out = {}
    for r in rows:
        a = out.setdefault(r.get(key, ""), {"n": 0, "t": 0, "s": 0})
        a["n"] += 1
        a["t"] += 1 if teacher[r["id"]] else 0
        a["s"] += 1 if student[r["id"]] else 0
    for a in out.values():
        a["tacc"] = a["t"] / a["n"]
        a["sacc"] = a["s"] / a["n"]
        a["delta"] = a["sacc"] - a["tacc"]
    return out


def decided(table) -> dict:
    valid = sorted(c for c, a in table.items() if a["admissible"])
    deltas = [table[c]["delta"] for c in valid]
    if len(valid) < MIN_ADMISSIBLE:
        return {"verdict": "VOID", "n_valid": len(valid), "valid": valid,
                "test": None, "boot": cluster_bootstrap(deltas)}
    tt = one_sample_t(deltas)
    if tt["mean"] > 0 and tt["p"] < ALPHA:
        v = "WIN"
    elif tt["mean"] < 0 and tt["p"] < ALPHA:
        v = "LOSS"
    else:
        v = "TIE"
    return {"verdict": v, "n_valid": len(valid), "valid": valid, "test": tt,
            "boot": cluster_bootstrap(deltas)}


def sign_test_reported(table) -> dict:
    """v3 口径，**只报不判**：构念面之间的符号检验（含饱和面）。"""
    k = m = t = 0
    for c, a in table.items():
        if a["sacc"] > a["tacc"]:
            k += 1
        elif a["sacc"] < a["tacc"]:
            m += 1
        else:
            t += 1
    return {"k": k, "m": m, "ties": t, "p": binom_two_sided(k, m)}


# ───────────────────────────────────────────── 自检（喂已知好/坏）
def selftest() -> int:
    bad = []
    # ① t 分布对拍 scipy（若装了）
    try:
        from scipy import stats as _st
        for t, df in ((2.365, 7), (0.5, 7), (1.96, 34), (4.0, 3)):
            mine = t_two_sided_p(t, df)
            theirs = 2 * _st.t.sf(abs(t), df)
            ok = abs(mine - theirs) < 1e-10
            print("  t 对拍 df=%2d t=%5.3f  mine=%.12f scipy=%.12f  %s"
                  % (df, t, mine, theirs, "OK" if ok else "MISMATCH"))
            if not ok:
                bad.append("t 分布与 scipy 不符 (df=%d t=%g)" % (df, t))
    except Exception as e:
        print("  ⚠ 未装 scipy，t 分布只做内部一致性检查：%s" % e)
        if not (0 < t_two_sided_p(2.365, 7) < 0.05 < t_two_sided_p(0.5, 7)):
            bad.append("t 分布内部一致性不过")
    # ② 判决器四向：必须**会绿也会红**
    def mk(delta_by_c, teacher_all_right=()):
        tab = {}
        for c, d in delta_by_c.items():
            n = 48
            tab[c] = {"n": n, "t": n // 2, "s": n // 2, "tacc": 0.5,
                      "sacc": 0.5 + d, "delta": d,
                      "admissible": c not in teacher_all_right,
                      "only_t": 0, "only_s": 0}
        return tab

    Cs = ["C%d" % i for i in range(8)]
    win = decided(mk({c: 0.25 for c in Cs}))
    nul = decided(mk({c: (0.04 if i % 2 else -0.04) for i, c in enumerate(Cs)}))
    loss = decided(mk({c: -0.25 for c in Cs}))
    def saturate(tab, which):
        out = dict(tab)
        for c in which:
            out[c] = {"n": 48, "t": 48, "s": 48, "tacc": 1.0, "sacc": 1.0,
                      "delta": 0.0, "admissible": False, "only_t": 0, "only_s": 0}
        return out
    # ⚠ 边界必须**双向**：全饱和 ⇒ VOID（准入 0）；恰好 6 个准入 ⇒ ⛔ 不许 VOID。
    #   第一版这里只写了「6 个准入但仍期望 VOID」——那是我把测试写错了，不是判决器错。
    sat_all = decided(saturate(mk({c: 0.25 for c in Cs}), Cs))
    sat_two = decided(saturate(mk({c: 0.25 for c in Cs}), Cs[:2]))
    cases = [("known_win", win["verdict"], "WIN"),
             ("known_null", nul["verdict"], "TIE"),
             ("known_loss", loss["verdict"], "LOSS"),
             ("all_saturated_void", sat_all["verdict"], "VOID"),
             ("six_of_eight_not_void", sat_two["verdict"], "WIN")]
    for name, got, want in cases:
        print("  %-20s %s（要 %s）%s" % (name, got, want, "OK" if got == want else "FAIL"))
        if got != want:
            bad.append("%s: 得到 %s，应为 %s" % (name, got, want))
    # ③ 反证：若把「饱和」判据写成浮点 Wilson 上界，满分老师会被放进来
    def wilson_upper(k, n, z=1.96):
        p = k / n
        d = 1 + z * z / n
        c = p + z * z / (2 * n)
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
        return (c + h) / d
    naive_ok = wilson_upper(48, 48) < 1.0
    print("  浮点边界：wilson_upper(48,48)=%.17f ⇒ 朴素判据说『不饱和』=%s（真值：饱和）"
          % (wilson_upper(48, 48), naive_ok))
    if naive_ok is not True:
        bad.append("浮点边界自证没成立（这条自检本身失效了）")
    print("自检 %s" % ("✅ 全绿" if not bad else "⛔ " + " | ".join(bad)))
    return 0 if not bad else 1


# ───────────────────────────────────────────── main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(EXAM))
    ap.add_argument("--teacher", default=None)
    ap.add_argument("--student", default=None)
    ap.add_argument("--arm", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if not args.student:
        raise SystemExit("⛔ 需要 --student（或 --selftest）")

    d = pathlib.Path(args.dir)
    tp = d / "tasks.jsonl"
    rows = load_jsonl(tp)
    sha = hashlib.sha256(tp.read_bytes()).hexdigest()
    tpath = pathlib.Path(args.teacher) if args.teacher else (d / "deepseek-flash_teacher.json")
    traw = json.loads(tpath.read_text(encoding="utf-8"))
    t_recs = pick_recs(traw)
    teacher = index(t_recs, "teacher")
    s_recs = pick_recs(json.loads(pathlib.Path(args.student).read_text(encoding="utf-8")),
                       args.arm)
    student = index(s_recs, "student")

    miss_t = [r["id"] for r in rows if r["id"] not in teacher]
    miss_s = [r["id"] for r in rows if r["id"] not in student]
    if miss_t or miss_s:
        raise SystemExit("⛔ 缺记录 teacher=%d student=%d（⛔ 不许当成错题静默计 0）"
                         % (len(miss_t), len(miss_s)))
    by_id = {r["id"]: r for r in rows}
    per = {}
    for r in rows:
        per.setdefault(r["sub_axis"], 0)
        per[r["sub_axis"]] += 1
    wrong_n = {c: n for c, n in per.items() if n != N_PER_CONSTRUCT}
    if wrong_n:
        raise SystemExit("⛔ 构念题量不是 %d：%s" % (N_PER_CONSTRUCT, wrong_n))

    table = per_construct(rows, teacher, student)
    res = decided(table)
    tr_t, hits_t = trunc_rate(t_recs)
    tr_s, hits_s = trunc_rate(s_recs)

    print("exam    = %s" % tp)
    print("sha256  = %s" % sha)
    print("teacher = %s   截断率 %.3f（%d 票）" % (tpath, tr_t, hits_t))
    print("student = %s%s   截断率 %.3f（%d 票）"
          % (args.student, (" [arm=%s]" % args.arm) if args.arm else "", tr_s, hits_s))
    an_t, an_s = vote_anomalies(t_recs), vote_anomalies(s_recs)
    print("票级异常：老师 报错 %d/%d=%.3f 截断 %d/%d=%.3f ｜ 学生 报错 %d/%d=%.3f 截断 %d/%d=%.3f"
          % (an_t["error_votes"], an_t["total_votes"], an_t["error_rate"],
             an_t["length_votes"], an_t["total_votes"], an_t["length_rate"],
             an_s["error_votes"], an_s["total_votes"], an_s["error_rate"],
             an_s["length_votes"], an_s["total_votes"], an_s["length_rate"]))
    for who, an in (("老师", an_t), ("学生", an_s)):
        if an["total_votes"] and an["error_rate"] >= 0.02:
            print("  ⚠ %s 的报错票 %.1f%% ≥ 2%% ⇒ 有构念可能把「没答上」读成了「答错」，"
                  "先看逐题 raw 再下判决" % (who, 100 * an["error_rate"]))
    vp = vote_parity(t_recs)
    if vp["n"]:
        print("投票对等：老师 %d 题中 **%d 题（%.1f%%）票型不一致**（⇒ temp=0 并非确定性）"
              % (vp["n"], vp["mixed"], 100 * vp["mixed_rate"]))
        print("  老师 单票 %.4f → 多数票 %.4f（多数票多赚 %+d 题）"
              "⇒ 学生若只有 1 次 greedy，两边**不等价**"
              % (vp["single_vote_acc"], vp["majority_acc"], vp["majority_gain"]))
        if vp["mixed_rate"] >= 0.02:
            print("  ⚠ 判决取**对 WIN 更不利**的口径（多数票口径）；单票口径只作敏感性读数")

    print("\n%-14s %4s %8s %8s %9s %8s %8s %6s"
          % ("construct", "n", "teacher", "student", "Δ", "only_t", "only_s", "准入"))
    for c in sorted(table):
        a = table[c]
        print("%-14s %4d %8.3f %8.3f %+9.3f %8d %8d %6s"
              % (c, a["n"], a["tacc"], a["sacc"], a["delta"], a["only_t"], a["only_s"],
                 "✓" if a["admissible"] else "✗饱和"))

    tt = res["test"]
    print("\n准入构念 = %d / %d  %s" % (res["n_valid"], len(table), res["valid"]))
    if tt:
        print("主判决 t 检验：mean(Δ)=%+.4f  sd=%.4f  se=%.4f  t=%+.3f  df=%d  p=%.4g"
              % (tt["mean"], tt["sd"], tt["se"], tt["t"], tt["df"], tt["p"]))
    b = res["boot"]
    print("cluster bootstrap 95%%CI（只报不判，单位=构念，%d 次）：[%.4f, %.4f]"
          % (b.get("n_boot", 0), b["lo"], b["hi"]))
    sg = sign_test_reported(table)
    print("v3 口径符号检验（只报不判）：k=%d m=%d ties=%d p=%.4g"
          % (sg["k"], sg["m"], sg["ties"], sg["p"]))
    print("\n分层（只报不判 —— 用来发现「合并赢了、每层都平」的集中性）")
    strat = {}
    for key, title in (("pair", "卷"), ("difficulty", "难度"), ("type", "题型")):
        strat[key] = strata(rows, teacher, student, key)
        for k in sorted(strat[key]):
            a = strat[key][k]
            print("  %-5s %-6s n=%3d  T=%.3f  S=%.3f  Δ=%+.3f"
                  % (title, k, a["n"], a["tacc"], a["sacc"], a["delta"]))

    excluded = sorted(c for c, a in table.items() if not a["admissible"])
    if excluded:
        print("⚠ 偏差方向：被排除的饱和构念 %s 的 Δ_c 结构上 ≤ 0 ⇒ 排除会把 mean(Δ) 往上推，"
              "WIN 的强度要按此打折。" % excluded)

    print("\n══ 判决：%s ══" % res["verdict"])
    if res["verdict"] == "VOID":
        print("（准入构念 < %d ⇒ 尺子没造好，⛔ 不是「学生不行」）" % MIN_ADMISSIBLE)

    if args.out:
        rep = {
            "verdict": res["verdict"], "n_valid": res["n_valid"], "valid": res["valid"],
            "excluded_saturated": excluded,
            "main_test": tt, "cluster_bootstrap": b,
            "sign_test_reported": sg, "alpha": ALPHA,
            "bias_note": ("排除饱和构念会把 mean(Δ) 往上推（其 Δ_c 结构上 ≤ 0）"
                          if excluded else "无排除"),
            "truncation": {"teacher": tr_t, "student": tr_s,
                           "teacher_votes": hits_t, "student_votes": hits_s},
            "vote_anomalies": {"teacher": an_t, "student": an_s},
            "vote_parity_teacher": vp,
            "per_construct": {c: {k: v for k, v in a.items() if k != "d"}
                              for c, a in sorted(table.items())},
            "strata_reported": strat,
            "teacher_file": str(tpath), "student_file": args.student, "arm": args.arm,
            "exam_sha256": sha,
            "units": "推断单位 = sub_axis（%d 个）；A/B 卷是同一构念的两卷，⛔ 不独立"
                     % len(table),
        }
        pathlib.Path(args.out).write_text(
            json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("落盘 %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
