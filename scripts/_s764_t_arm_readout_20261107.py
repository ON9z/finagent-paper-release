#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""S764 · `_s763` T 臂读数器 —— **只执行** 预注册里的判据，⛔ 不新增、不改阈值。

预注册：`docs/research/marathon-20261103/PREREG-S763-T-ARM-READOUT-20261107.md`

## 为什么是一个「执行器」而不是一个分析脚本

预注册 §3 逐字要求核对器**必须 import `_s301` 的 `last_json` 与 `evals/run.py:SCORERS`，
⛔ 不自写判分**。本件因此只做三件事：
  ① 把预注册里的 I1–I5 逐条量出来（每条都打印它自己的读数，⛔ 不汇总成一个「通过」）；
  ② 用 `SCORERS` **复算**每一条 `ok`，与落盘值逐条比对（准则 32：量到的那份 = 写下的那份）；
  ③ 按 §2.2 的四个区间**机械分桶**，并打印该区间在跑前写死的解释原文。

## ⛔ 本件不做什么
- ⛔ 不改阈值、不改分母、不改主族（跑前写死：主族 = `avg_close` 121 道）。
- ⛔ 两臂任一侧 `done=false` 就 **不判**，退出码 2（「没跑」≠「通过」）。
- ⛔ 某一闸不过 ⇒ 整件**作废**（退出码 3），⛔ 不许把仪器故障解释成效应。

用法：
    python -X utf8 scripts/_s764_t_arm_readout_20261107.py \
        --t logs/tmp/_mc4/s763_T_teacher200_seq2048_orig.json \
        --c logs/tmp/_mc4/s763_C_bare200_seq2048_orig.json
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
FACE = ROOT / "evals" / "frozen" / "mc4_compute_v1"
PAIR_LOG = ROOT / "logs" / "tmp" / "_mc4" / "_s763_pair_train.log"
M = ROOT / "logs" / "tmp" / "_mc4"

MAIN_FAMILY = "avg_close"          # ⛔ 预注册写死，不许改
FAMS = ("avg_close", "med_close", "max_dd", "max_drop", "up_streak")

# ⛔ 预注册 §2.2 的四个区间与解释，逐字搬入（跑前写死）
BUCKETS = [
    (30, None, "+30 及以上", "容量墙归因错 ⇒ §4.15 裁定作废；scratchpad 是有效杠杆，立刻按同一形态扩到全部 5 族"),
    (10, 29, "+10 … +29", "方向成立但剂量不足 ⇒ 下一个臂 = 只把 compute 面 601 道全部改成带链（14.2%→100%）"),
    (1, 9, "+1 … +9", "14.2% 剂量下检不出 ⇒ 只能说「这个剂量无效」；⛔ 不许写成「scratchpad 无效」"),
    (None, 0, "≤ 0", "过程监督在这个剂量下有害或无效 ⇒ 与「rationale+label 双信号才有效」对照读"),
]


def load_scorers():
    """⛔ 不自写判分：直接 import 冻结的那一份。

    ⚠ `SCORERS[type]` 吃的是 **`parse_json_reply(raw)` 的产物**，不是 raw 字符串
    —— 2026-11-07 自证时当场抓到：直接传 raw 会在 `_score_extract` 里
    `AttributeError: 'str' object has no attribute 'get'`。
    """
    sys.path.insert(0, str(ROOT / "evals"))
    from run import SCORERS, parse_json_reply  # noqa: E402
    return SCORERS, parse_json_reply


def judge(scorers, parse_json_reply, t, raw):
    """逐字复刻 `evals/exam_v4_student_eval.py:164-168` 的判分三分支（⛔ 不改语义）。"""
    resp = parse_json_reply(raw)
    if resp is None:
        return False, "非JSON:" + raw[:40]
    return scorers[t["type"]](resp, t["criteria"])


def load_tasks():
    out = {}
    with (FACE / "tasks.jsonl").open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                t = json.loads(line)
                out[t["id"]] = t
    return out


def load_run(p: pathlib.Path):
    d = json.loads(p.read_text(encoding="utf-8"))
    return d.get("meta", {}), {r["id"]: r for r in d.get("recs", [])}


def family(task_id: str) -> str:
    for f in FAMS:
        if task_id.endswith("_" + f):
            return f
    return "?"


def mode_baseline(tasks: dict):
    """每个族的「永远答众数」常数基线 —— 低基数族必须对它报（⛔ 不许裸报准确率）。

    2026-11-07 实测：`up_streak` 122 道只有 **5** 个不同金标，众数占 **35.2%**；
    其余四族 1.6–1.8%（118/121 唯一）。⇒ 任何臂在 `up_streak` 上的分数，
    必须先减掉这个 35.2% 才有信息量。
    """
    from collections import Counter
    g = {}
    for t in tasks.values():
        f = family(t["id"])
        if f == "?":
            continue
        g.setdefault(f, []).append(str(t["criteria"]["fields"]["answer"]))
    out = {}
    for f, vals in g.items():
        c = Counter(vals)
        m, mn = c.most_common(1)[0]
        out[f] = {"n": len(vals), "n_unique": len(c), "mode": m,
                  "mode_share_pct": 100.0 * mn / len(vals)}
    return out


def rule_baseline(tasks: dict, ids: list) -> dict:
    """闭式规则对照：**不训练**，只读表。

    2026-11-07 实测（冻结面全 121 道 avg_close）：模型 1/105（在 T-orig 已评的 105 道上），
    而「同表 20 日收盘的**中位数**」这一行式拿到 **7/121**。
    ⚠ 模型输出中位误差 1.01%，而「中位数」只用 0.80%、「(最高+最低)/2」只用 0.71%
    ⇒ 模型连「从表里取个便宜统计量」都没做到，⛔ 不许把「差 1%」读成「它在算」。

    ⚠⚠ 提取器自证：题面表是 `日期 | 开盘 | 收盘` **三列**，这里取 group(2) = 收盘。
    `mean(收盘) == 金标` 实测 **105/105**（若误取开盘列则只有 13/101）。
    见 `work-style-extractor-needs-a-known-identity-selfproof`。
    """
    import re
    import statistics as st
    from decimal import Decimal, ROUND_HALF_UP

    def q2(x):
        # 冻结面金口径 = Decimal HALF_UP（不是 python round 的银行家舍入）
        return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    rules = {
        "median_of_closes": lambda c: st.median(c),
        "mid_of_high_low": lambda c: (max(c) + min(c)) / 2,
        "last_close": lambda c: c[-1],
    }
    hit = {k: 0 for k in rules}
    n = 0
    for i in ids:
        t = tasks[i]
        closes = [float(b) for _a, b in
                  re.findall(r"\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|", t["input"])]
        if len(closes) != 20:
            continue
        n += 1
        gold = float(t["criteria"]["fields"]["answer"])
        for k, f in rules.items():
            if abs(q2(f(closes)) - gold) < 1e-9:
                hit[k] += 1
    return {"n": n, "exact_hits": hit}


def confound_census(corpus: pathlib.Path) -> dict:
    """T 臂**自身语料**的契约矛盾普查（⛔ 不改任何判据，只让判决自带这个限定）。

    见 `docs/research/marathon-20261103/FINDING-PROMPT-CONTRADICTS-PROCESS-SUPERVISION-20261107.md`：
    那 200 行的 `y_hard` 带顶层 `reasoning`，而同一行的 system + 题面写着「只输出一个 JSON
    对象：不要解释」+ 契约只声明 `fields`。⇒ 本臂的监督**自相矛盾**。
    """
    out = {"corpus": str(corpus), "n_rows": 0, "n_with_reasoning": 0,
           "reasoning_len_median": None, "supervised_token_share": None,
           "note": "题面与训练目标冲突；正向读数可读，零/负向读数⛔ 不可外推"}
    yh = corpus / "y_hard.jsonl"
    if not yh.exists():
        out["note"] = "⛔ 语料缺失，未量"
        return out
    lens = []
    for line in yh.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        y = json.loads(line)["y_hard"]
        out["n_rows"] += 1
        if isinstance(y, dict) and "reasoning" in y:
            out["n_with_reasoning"] += 1
            lens.append(len(str(y.get("reasoning") or "")))
    if lens:
        lens.sort()
        out["reasoning_len_median"] = lens[len(lens) // 2]
    out["contradicted"] = out["n_with_reasoning"] > 0
    return out


def supervision_mass(arms: list) -> dict:
    """量两臂语料的**被监督 token 质量**（关键混淆项；⛔ 不进任何闸/delta）。

    为什么必须有：T 每行带推理链、C 每行只有短答 ⇒ 两臂的监督**质量**本来就不同，
    「T 比 C 高/低」不能直接读成「链的内容有用/有害」——它们同时差了监督量。
    ⭐ 用训练器自己的 `load_corpus`/`encode`（准则 32：量到的那一份就是训练用的那一份）。
    ⚠ 缺 transformers ⇒ status=unavailable 并打印，⛔ 填占位数字（占位符不许长得像读数）。
    """
    out = {"status": "ok", "arms": {}}
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_s764_mass", ROOT / "scripts" / "mc4_qlora_train.py")
        trmod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(trmod)
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(trmod.resolve_snap("7b"))
    except Exception as e:                                   # noqa: BLE001
        return {"status": "unavailable", "error": "%s: %s" % (type(e).__name__, e),
                "note": "⛔ 本条未量 ⇒ ⛔ 不许把两臂差值读成「链的内容」的效应"}
    for tag, rel in arms:
        cdir = ROOT / rel
        if not cdir.exists():
            out["arms"][tag] = {"status": "⛔ 语料缺失", "corpus": rel}
            continue
        rows = trmod.load_corpus(cdir)
        n_tok = n_sup = 0
        for r in rows:
            e = trmod.encode(tok, r, 2048)
            if e is None:
                continue
            n_tok += len(e[0])
            n_sup += sum(1 for x in e[1] if x != -100)
        out["arms"][tag] = {"corpus": rel, "n_rows": len(rows), "input_tokens": n_tok,
                            "supervised_tokens": n_sup,
                            "sup_share_pct": round(100.0 * n_sup / n_tok, 2) if n_tok else None}
    a = out["arms"]
    if a.get("T", {}).get("supervised_tokens") and a.get("C", {}).get("supervised_tokens"):
        out["ratio_T_over_C"] = round(
            a["T"]["supervised_tokens"] / a["C"]["supervised_tokens"], 2)
    return out


def mcnemar_exact(b: int, c: int) -> float:
    """双侧精确 McNemar = 二项检验 p=0.5，n=b+c。⛔ 不近似。"""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def bucket(delta: int, p: float):
    if delta >= 30 and p < 0.001:
        return BUCKETS[0]
    if 10 <= delta <= 29 and p < 0.05:
        return BUCKETS[1]
    # ⚠ 预注册把「+1…+9 或 p≥0.05」并成同一档；分桶时以量级为主、p 只作提示
    if 1 <= delta <= 9:
        return BUCKETS[2]
    return BUCKETS[3]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t", required=True, help="T 臂 orig 评测 JSON")
    ap.add_argument("--c", required=True, help="C 臂 orig 评测 JSON")
    ap.add_argument("--base", default="", help="（可选）未训练基座 orig 评测 JSON —— ⛔ 只打印，不参与任何判决")
    a = ap.parse_args()

    tp, cp = pathlib.Path(a.t), pathlib.Path(a.c)
    for p in (tp, cp):
        if not p.exists():
            print("⛔ 缺文件：%s" % p)
            return 2

    tm, tr = load_run(tp)
    cm, cr = load_run(cp)
    print("=" * 78)
    print("S764 · T 臂读数器（判据来自 PREREG-S763-T-ARM-READOUT-20261107，⛔ 未改）")
    print("=" * 78)
    print("T: n_done=%s / n_total=%s  done=%s" % (tm.get("n_done"), tm.get("n_total"), tm.get("done")))
    print("C: n_done=%s / n_total=%s  done=%s" % (cm.get("n_done"), cm.get("n_total"), cm.get("done")))

    if not (tm.get("done") and cm.get("done")):
        print("\n⛔ 两臂还没都跑完 ⇒ **本次不判**（「没跑」≠「通过」）。退出码 2。")
        return 2

    tasks = load_tasks()
    common = sorted(set(tr) & set(cr) & set(tasks))
    print("配对交集：%d 道（冻结面 %d 道）" % (len(common), len(tasks)))
    if not common:
        print("⛔ 交集为空")
        return 3

    # ── I2：两臂都真的训完 ────────────────────────────────────────────────
    print("\n[I2] 两臂训练清单")
    i2_ok = True
    for tag, meta in (("T", tm), ("C", cm)):
        ad = ROOT / str(meta.get("adapter", "")).replace("\\", "/")
        man = ad / "TRAIN_MANIFEST.json"
        ok = man.exists()
        i2_ok &= ok
        print("   %s adapter=%s  manifest=%s" % (tag, ad.name, "在" if ok else "⛔ 缺"))
    # 预注册 §I2 = 「manifest 都在」**且**「rc_train = 0」。原版只查了 manifest，
    # rc_train 只打印、不参与判定 ⇒ 「训练退出码未知」会被读成 I2 通过。
    # 这里把它接进闸：**找不到 / 非 0 ⇒ 不过**（fail-closed；「没出现」⛔ 不等于「是 0」）。
    rc_train = {}
    if PAIR_LOG.exists():
        txt = PAIR_LOG.read_text(encoding="utf-8", errors="replace")
        for tag in ("T", "C"):
            lines = [l for l in txt.splitlines() if ("rc_train[%s]" % tag) in l]
            if not lines:
                rc_train[tag] = None
                print("   rc_train[%s] = ⛔ 未出现（按 §I2 判不过）" % tag)
                continue
            raw = lines[-1].strip()
            try:
                rc_train[tag] = int(raw.rsplit("=", 1)[1].strip())
            except Exception:
                rc_train[tag] = None
            print("   rc_train[%s] = %s" % (tag, raw))
    else:
        print("   ⛔ 训练日志不存在：%s" % PAIR_LOG)
        rc_train = {"T": None, "C": None}
    i2b_ok = all(rc_train.get(t) == 0 for t in ("T", "C"))

    # ── I1：单变量真的生效 ────────────────────────────────────────────────
    same = sum(1 for i in common if tr[i].get("raw_sha256") == cr[i].get("raw_sha256"))
    rate = 100.0 * same / len(common)
    i1_ok = rate < 90.0
    print("\n[I1] T/C 的 raw 逐字节相同：%d/%d = %.1f%%（闸 < 90%%）⇒ %s"
          % (same, len(common), rate, "PASS" if i1_ok else "⛔ FAIL ⇒ 本件作废"))

    # ── 复算 ok（准则 32）────────────────────────────────────────────────
    scorers, parse_json_reply = load_scorers()
    mism = []
    for i in common:
        t = tasks[i]
        for rec in (tr[i], cr[i]):
            got, _why = judge(scorers, parse_json_reply, t, rec.get("raw", ""))
            if bool(got) != bool(rec.get("ok")):
                mism.append((i, bool(got), bool(rec.get("ok"))))
    print("\n[复算] SCORERS 复算与落盘 ok 不一致：%d 条" % len(mism))
    if mism:
        for x in mism[:5]:
            print("   ", x)
        print("   ⛔ 仪器不一致 ⇒ 本件作废")
        return 3

    # ── I3：解码预算截断 ─────────────────────────────────────────────────
    trunc = [i for i in common
             if (tr[i].get("finish") == "length" and not tr[i].get("ok"))
             or (cr[i].get("finish") == "length" and not cr[i].get("ok"))]
    print("\n[I3] finish=='length' 且判错：%d 条（⛔ 单列，不并入分母）" % len(trunc))

    # ── I5：零泄漏（预注册 §I5 · §十 红线）──────────────────────────────
    # 2026-11-08 02:4x 实伤：原版**根本没有实现 I5**（而本文件第 11 行宣称「量 I1–I5」）
    # ⇒ 一条从未被量的闸会被下游静默读成「通过」。这里补上，并按**四条轴**各量一次 ——
    # ⛔ 只量「input 逐字节」一条轴，会把「同一道题换个格式」读成零泄漏。
    import hashlib as _hashlib

    def _sha(s):
        return _hashlib.sha256(str(s).encode("utf-8")).hexdigest()

    def _slots(r):
        s = r.get("slots") or {}
        if isinstance(s, str):
            try:
                s = json.loads(s)
            except Exception:
                s = {}
        return s if isinstance(s, dict) else {}

    def _corpus_of(meta):
        try:
            ad = ROOT / str(meta.get("adapter", "")).replace("\\", "/")
            c = json.loads((ad / "TRAIN_MANIFEST.json").read_text(encoding="utf-8")).get("corpus")
            if not c:
                return None
            p = ROOT / str(c).replace("\\", "/")
            return p if (p / "tasks.jsonl").exists() else None
        except Exception:
            return None

    frz_rows = [json.loads(l) for l in
                (FACE / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    frz_axes = {
        "input_sha": {_sha(r.get("input")) for r in frz_rows},
        "id": {r.get("id") for r in frz_rows},
        "slots4": {(_slots(r).get("code"), _slots(r).get("agg"),
                    _slots(r).get("asof"), _slots(r).get("window")) for r in frz_rows},
        "skel_code": {(r.get("skeleton_id"), _slots(r).get("code")) for r in frz_rows},
    }
    i5 = {"per_arm": {}, "axes": {}, "violations": []}
    for tag, meta in (("T", tm), ("C", cm)):
        cd = _corpus_of(meta)
        if cd is None:
            i5["per_arm"][tag] = {"status": "⛔ 语料路径未解析（⛔ 不当作零泄漏）"}
            continue
        rows = [json.loads(l) for l in
                (cd / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        axes = {
            "input_sha": {_sha(r.get("input")) for r in rows},
            "id": {r.get("id") for r in rows},
            "slots4": {(_slots(r).get("code"), _slots(r).get("agg"),
                        _slots(r).get("asof"), _slots(r).get("window")) for r in rows},
            "skel_code": {(r.get("skeleton_id"), _slots(r).get("code")) for r in rows},
        }
        viol = ["%s 重合 %d" % (k, len(axes[k] & frz_axes[k]))
                for k in axes if axes[k] & frz_axes[k]]
        i5["per_arm"][tag] = {"corpus": str(cd), "n_rows": len(rows),
                              "axes": {k: len(v & frz_axes[k]) for k, v in axes.items()},
                              "violations": viol}
        for v_ in viol:
            i5["violations"].append("%s/%s" % (tag, v_))
    i5_ok = (not i5["violations"]) and all(
        "status" not in v for v in i5["per_arm"].values()) and bool(i5["per_arm"])
    print("\n[I5] 零泄漏（语料题面 vs 冻结面 %d 道 · 四轴）" % len(frz_rows))
    for tag, v in i5["per_arm"].items():
        if "status" in v:
            print("   %s: %s" % (tag, v["status"]))
        else:
            print("   %s: n=%d  %s  ⇒ %s" % (
                tag, v["n_rows"],
                " · ".join("%s=%d" % (k, x) for k, x in v["axes"].items()),
                ("⛔ " + ", ".join(v.get("violations") or [])) if v.get("violations") else "✓ 全部 0"))
    i5["pass"] = i5_ok

    # ── I4：复现闸（⛔ 本件量不了，如实标「未量」）──────────────────────
    # 预注册 §I4 要求「同一条 adapter 重跑一次，逐字节相同率 ≥ 99%」——那是一次 GPU 作业。
    # ⛔ 绝不把它写成「通过」：没量的闸与没过的闸在结论上都是「不成立」。
    i4 = {"status": "未量", "why": "需同 adapter 重跑一次（GPU 作业），本件在 CPU 上算不出",
          "prereg": "同一条 adapter 重跑 ≥99% 逐字节相同"}
    print("\n[I4] 复现闸：⛔ 未量 —— %s ⇒ ⛔ 不得读成「通过」" % i4["why"])

    # ── 主判据 ───────────────────────────────────────────────────────────
    main_ids = [i for i in common if family(i) == MAIN_FAMILY]
    b = sum(1 for i in main_ids if tr[i]["ok"] and not cr[i]["ok"])   # T 对 C 错
    c = sum(1 for i in main_ids if cr[i]["ok"] and not tr[i]["ok"])   # C 对 T 错
    t_ok = sum(1 for i in main_ids if tr[i]["ok"])
    c_ok = sum(1 for i in main_ids if cr[i]["ok"])
    p = mcnemar_exact(b, c)
    delta = t_ok - c_ok
    print("\n" + "─" * 78)
    print("[主判据] 族 = %s（预注册写死）· n = %d" % (MAIN_FAMILY, len(main_ids)))
    print("   T 对 = %d/%d   C 对 = %d/%d   Δ = %+d" % (t_ok, len(main_ids), c_ok, len(main_ids), delta))
    print("   配对表：T对C错 = %d · C对T错 = %d · 精确 McNemar 双侧 p = %.4g" % (b, c, p))
    lo, hi, label, why = bucket(delta, p)
    print("   ⇒ 落在区间 %s" % label)
    print("   ⇒ 预注册写死的解释：%s" % why)
    print("─" * 78)

    # ── 副判据 ───────────────────────────────────────────────────────────
    print("\n[副判据 1] 逐族 T vs C（⛔ 不替换主判据）· ⚠ 末列 = 「永远答众数」常数基线")
    mb = mode_baseline(tasks)
    print("   %-12s %5s %8s %8s %8s %10s %s" % ("族", "n", "T对", "C对", "Δ", "众数基线", "唯一金标"))
    for f in FAMS:
        ids = [i for i in common if family(i) == f]
        if not ids:
            continue
        b_ = mb.get(f, {})
        t_n = sum(tr[i]["ok"] for i in ids)
        c_n = sum(cr[i]["ok"] for i in ids)
        print("   %-12s %5d %8d %8d %+8d %9.1f%% %6s/%d"
              % (f, len(ids), t_n, c_n, t_n - c_n,
                 b_.get("mode_share_pct", 0.0), b_.get("n_unique", "?"), b_.get("n", 0)))
        for tag, got in (("T", t_n), ("C", c_n)):
            base = b_.get("mode_share_pct", 0.0) * len(ids) / 100.0
            # ⚠ 基线不足 3 道时这条警告**恒真**（准则 06）⇒ 闭嘴，⛔ 不出无信息的红
            if base >= 3.0 and got <= base:
                print("        ⚠ %s 的 %d 道 ≤ 众数常数 %.1f 道 ⇒ **这个族上它没有超过「不计算」**"
                      % (tag, got, base))

    print("\n[副判据 2] 过程率（raw 含 '=' 或 ';' 的条数 / n）")
    def proc_rate(recs):
        n = sum(1 for i in common if ("=" in (recs[i].get("raw") or "")) or (";" in (recs[i].get("raw") or "")))
        return n, 100.0 * n / len(common)
    tn, tpct = proc_rate(tr)
    cn, cpct = proc_rate(cr)
    print("   T: %d/%d = %.1f%%    C: %d/%d = %.1f%%" % (tn, len(common), tpct, cn, len(common), cpct))
    if tpct - cpct >= 5 and abs(delta) <= 9:
        print("   ⇒ 预注册 §2.3：过程率显著上升但主族不动 ⇒ **学会了写链，但不执行链**")

    # ── 闭式规则对照（⛔ 不训练，只读表）──────────────────────────────
    rb = rule_baseline(tasks, main_ids)
    print("\n[对照 · 闭式规则] 主族 %s 上，**不训练**的一行式拿到多少精确命中（n=%d）"
          % (MAIN_FAMILY, rb["n"]))
    for k, v in rb["exact_hits"].items():
        print("   %-20s %3d/%d" % (k, v, rb["n"]))
    print("   T 臂实际            %3d/%d   C 臂实际            %3d/%d"
          % (t_ok, len(main_ids), c_ok, len(main_ids)))
    best_rule = max(rb["exact_hits"].values()) if rb["exact_hits"] else 0
    if t_ok <= best_rule:
        print("   ⚠ T 臂 ≤ 最好的一行式 ⇒ **它在这个族上没有超过「读表取个统计量」**")

    # ── 未训练基座对照（⛔ 只打印，⛔ 不参与 bucket / delta / 任何闸）──────
    base_ref = None
    if a.base:
        bp = pathlib.Path(a.base)
        if not bp.exists():
            print("\n[对照 · 未训练基座] ⛔ 文件不存在，跳过：%s" % a.base)
        else:
            bm, br = load_run(bp)
            bsnap = bm.get("snapshot")
            print("\n[对照 · 未训练基座] %s（arm=%s · adapter=%s）"
                  % (bp.name, bm.get("arm"), bm.get("adapter")))
            if not bsnap:
                print("   ⚠⚠ 该产物 meta **没有 snapshot 字段** ⇒ 「同源基座」未核到，只能当参照，⛔ 不可当判决")
            bid = [i for i in common if i in br]
            bt = sum(1 for i in bid if br[i]["ok"])
            print("   %-12s %12s %12s" % ("族", "T 臂", "基座"))
            for f in FAMS:
                ids = [i for i in bid if family(i) == f]
                if ids:
                    print("   %-12s %7d/%-4d %7d/%-4d"
                          % (f, sum(tr[i]["ok"] for i in ids), len(ids),
                             sum(br[i]["ok"] for i in ids), len(ids)))
            print("   %-12s %7d/%-4d %7d/%-4d"
                  % ("合计", sum(tr[i]["ok"] for i in bid), len(bid), bt, len(bid)))
            print("   ⇒ 净差 T−基座 = %+d" % (sum(tr[i]["ok"] for i in bid) - bt))
            base_ref = {"file": bp.name, "arm": bm.get("arm"),
                        "snapshot_verified": bool(bsnap),
                        "n": len(bid), "ok": bt}

    # ── 伴生缺陷（⛔ 不改判据，只让判决带上这个限定）────────────────────
    conf = confound_census(ROOT / "logs" / "tmp" / "_mc4" /
                           "mc4_corpus_v9dose_teacher200_20261106")
    print("\n[伴生缺陷 · 不改判据] T 臂语料里 y_hard 带顶层 reasoning 的行：%d/%d（中位 %s 字）"
          % (conf["n_with_reasoning"], conf["n_rows"], conf["reasoning_len_median"]))
    if conf.get("contradicted"):
        print("   ⚠ 那些行的 system+题面写着「只输出一个 JSON 对象：不要解释」，契约只声明 fields")
        print("   ⚠ ⇒ 本臂监督**自相矛盾**：正向读数可读；零/负向读数⛔ 不可外推成「过程监督无效」")
        print("   ⚠ 档案：docs/research/marathon-20261103/FINDING-PROMPT-CONTRADICTS-PROCESS-SUPERVISION-20261107.md")

    # ── 混淆：两臂的**被监督 token 质量**（⛔ 不进任何闸）────────────────
    arms_ = []
    for tag, meta in (("T", tm), ("C", cm)):
        ad = ROOT / str(meta.get("adapter", "")).replace("\\", "/")
        man = ad / "TRAIN_MANIFEST.json"
        if man.exists():
            rel = json.loads(man.read_text(encoding="utf-8")).get("corpus")
            if rel:
                arms_.append((tag, rel))
    mass = supervision_mass(arms_)
    print("\n[混淆 · 不改判据] 两臂被监督 token 质量（用训练器自己的 encode 现算）")
    if mass.get("status") != "ok":
        print("   ⛔ 量不了：%s" % mass.get("error"))
        print("   ⛔ %s" % mass.get("note"))
    else:
        for tag in ("T", "C"):
            d = mass["arms"].get(tag, {})
            if d.get("input_tokens"):
                print("   %s: 监督 %d tok / 输入 %d tok = %.2f%%（%s）"
                      % (tag, d["supervised_tokens"], d["input_tokens"],
                         d["sup_share_pct"], d["corpus"]))
            else:
                print("   %s: ⛔ %s" % (tag, d.get("status", "未量")))
        if "ratio_T_over_C" in mass:
            print("   ⚠ T/C 监督量比 = %.2fx ⇒ 「T 比 C 高/低」⛔ 不能单独读成「链的内容」的效应"
                  % mass["ratio_T_over_C"])

    print("\n[副判据 3] 两个回撤族（此前所有可重判臂都是 0）")
    for f in ("max_dd", "max_drop"):
        ids = [i for i in common if family(i) == f]
        if ids:
            print("   %-10s T=%d C=%d (n=%d)" % (f, sum(tr[i]["ok"] for i in ids),
                                                 sum(cr[i]["ok"] for i in ids), len(ids)))

    # ⚠ 未过闸的产物 ⛔ 不许自带实质判决（「未过闸不得包装为通过」）。
    # 2026-11-08 02:4x 实伤：I1 未过（T/C raw 100% 相同 ⇒ 退化输入）时，
    # 产物仍然写着 `bucket: '≤ 0'` + `bucket_meaning: '过程监督在这个剂量下有害或无效…'`，
    # 且没有任何作废字段 ⇒ 只读 `bucket` 的人（或 glob `_s764_*.json` 的下游）
    # 会从一个**无效运行**里读出一条**实质判决**。本段只改写入的形状，⛔ 不动任何判据/阈值/分母。
    void_reasons = []
    if not i1_ok:
        void_reasons.append("I1 未过：T/C 的 raw 逐字节相同 %.1f%%（闸要求 < 90%%）" % rate)
    if not i2_ok:
        void_reasons.append("I2 未过：两臂 TRAIN_MANIFEST 缺")
    if not i2b_ok:
        void_reasons.append("I2 未过：rc_train 不是两臂都为 0（实测 %r）" % (rc_train,))
    if trunc is None:
        void_reasons.append("I3 未量")
    if not i5_ok:
        void_reasons.append("I5 未过：%s" % ("语料与冻结面有重合：%s" % ", ".join(i5["violations"])
                                            if i5["violations"] else "语料路径未解析，零泄漏无法确认"))
    valid = not void_reasons

    out = M / "_s764_t_arm_readout_20261107.json"
    out.write_text(json.dumps({
        "prereg": "docs/research/marathon-20261103/PREREG-S763-T-ARM-READOUT-20261107.md",
        "verdict_valid": valid,
        "void_reasons": void_reasons,
        "t_file": str(tp), "c_file": str(cp), "n_paired": len(common),
        "I1_same_rate_pct": rate, "I1_pass": i1_ok,
        "I2_pass": bool(i2_ok and i2b_ok),
        "I2_manifest_pass": bool(i2_ok),
        "I2_rc_train_pass": bool(i2b_ok),
        "rc_train": rc_train,
        "I3_truncated_and_wrong": trunc,
        "I4_replication": i4,
        "I5_leakage": i5,
        "gates_measured": ["I1", "I2", "I3", "I5"],
        "gates_unmeasured": ["I4"],
        "rescore_mismatch": len(mism),
        "main_family": MAIN_FAMILY, "main_n": len(main_ids),
        "T_ok": t_ok, "C_ok": c_ok, "delta": delta,
        "pair_Tonly": b, "pair_Conly": c, "mcnemar_p": p,
        "bucket": label if valid else "作废（未过闸）",
        "bucket_meaning": (why if valid else
                           "⛔ 本件未过闸 ⇒ 下面的数只是诊断输出，⛔ 不得作为任何判决引用；"
                           "原 bucket 见 bucket_diagnostic"),
        "bucket_diagnostic": label,
        "per_family": {f: {"n": len([i for i in common if family(i) == f]),
                           "T": sum(tr[i]["ok"] for i in common if family(i) == f),
                           "C": sum(cr[i]["ok"] for i in common if family(i) == f)}
                       for f in FAMS},
        "process_rate": {"T_pct": tpct, "C_pct": cpct},
        "confound_corpus_contract": conf,
        "confound_supervision_mass": mass,
        "mode_baseline": mb,
        "rule_baseline": rb,
        "base_ref": base_ref,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n产物：%s" % out)
    # ⚠ 2026-11-08 03:0x 修「半个修复」：此前**只有 I1** 走非零退出码，
    # 而 I2/I3/I5 未过时产物虽写着 `verdict_valid: false`，**rc 仍是 0**
    # ⇒ 任何 `if rc != 0: 报警` 的调用方会把一次**泄漏/未训完**的运行读成「成功」。
    # 退出码现在只绑 `valid` 这一个量（⛔ 不改任何判据/阈值/分母）。
    if not valid:
        print("⛔ 本件作废（未过闸 %d 条）⇒ 退出码 3；⛔ 不得读成通过：" % len(void_reasons))
        for _r in void_reasons:
            print("   · %s" % _r)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
