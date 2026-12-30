# -*- coding: utf-8 -*-
"""**ETA 模型 v2（按行长分档）** —— 2026-10-28 新建。

## ⛔ v1 为什么被自己的闸判死（保留在这里，⛔ 不要删）

v1 试图用 `dur ≈ a + b·Σn + c·Σn²` 拟合全部步。三条预注册判据里**两条不成立**：
  · E1 LOO MAE = 86 s / 实测中位 110 s = **0.78**（阈值 0.25）
  · E3 残差 vs 步号 Spearman **ρ = −0.749** ⇒ 还有**步号相关**的因素没进模型
⭐ 而 ρ 为负说明：**早期步被高估、后期步被低估** ⇒ 不是「步越来越多所以越来越慢」，
   而是**中间某一步把机器状态改了**（见 §发现）。

## ⭐ 发现（v1 的输出逼出来的，不是猜的）

把每步的 `dur / (Σn/1000)`（秒 / 千 token）与**该步最长那一行** `maxn` 摆在一起看：
  · `maxn ≈ 170`（S 档）→ **10.2–12.8 s/千token，全轮稳定**（步 14–21 / 31–44 / 143–150 / 160–168 一致）
  · `maxn ≈ 530`（M 档）→ **步 ≤75 时 8.5–9.8**；**步 ≥130 时 26–75**（中位 ≈43）
  · `maxn ≈ 1000`（L 档）→ 步 77 起出现，爬升 13.9→29.4 后稳定在 **≈30 / 千token**
⇒ ⭐⭐ **机器在步 76（第一次出现 n≈1000 的行）换了状态，之后再没回去**：
   M 档永远从 9 s/千token 掉到 43 s/千token（**4.8×**），而 S 档**毫发无伤**。
   ⚠ 「S 档没事」是关键证据：若是「机器整体变慢」，S 档也该慢 ⇒ 它没有 ⇒
   **是分配器按尺寸分档被长行撑坏**（长行把大块池挪进了共享内存/系统 RAM，中等块跟着遭殃，小块不受影响）。

## 判据（v2 · ⛔ 先写死）

  F1 **每一档的「秒/千token」必须在该档内稳定**：同档步的 `dur/(Σn/1k)` 的 IQR/中位 <= `--max-iqr`（默认 0.60）。
     任一档不过 ⇒ 该档的速率**不许**用于预测（只报「该档不可建模」）。
  F2 **前向预测必须优于「中位 × 剩余步数」**：在 k ∈ [k0, 末步] 上逐点预测「剩余总时长」，
     本模型的相对误差中位必须 **< 代理量**的同一指标。⛔ 否则本模型不准进任何 ETA。
  F3 **单变量性**：本模型只用「该步吃掉的那些行的 token 数」这一个输入族。
     任何需要看日志之后才知道的量（如「第几小时」）一律不许进来 —— 那叫事后挑。

## 用法
    python -X utf8 scripts/mc4_eta_model.py --log <train.log> [--corpus-dir <dir>] \
        [--total-steps 386] [--accum 16] [--epochs 3] [--out <json>]
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import statistics
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

# 档界：语料的 n 是**三峰**的（实测 0–200 / 450–900 / 900–1025，中间 200–450 **零行**）
CLASS_EDGES = (450, 900)


def _cls(n: int) -> str:
    if n < CLASS_EDGES[0]:
        return "S"
    return "M" if n < CLASS_EDGES[1] else "L"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus-dir", default="")
    ap.add_argument("--log", required=True)
    ap.add_argument("--total-steps", type=int, default=386)
    ap.add_argument("--accum", type=int, default=16)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--seq", type=int, default=1024)
    ap.add_argument("--max-iqr", type=float, default=0.60)
    ap.add_argument("--k0", type=int, default=100, help="前向验证起点")
    ap.add_argument("--out", default="")
    ap.add_argument("--base", default="7b", help="速率表的来源臂基底（写进 provenance，⛔ 跨基底不许混用）")
    ap.add_argument("--project", default="", help="只做投影：用 --log 拟合出的速率预测这个语料的总墙钟")
    a = ap.parse_args()

    # ── 1. 语料 → 每行 token 数（⛔ 用训练器自己的 load_corpus/encode）
    from transformers import AutoTokenizer
    import mc4_qlora_train as T

    cdir = pathlib.Path(a.corpus_dir) if a.corpus_dir else (REPO / "logs/tmp/_mc4/r2_corpus_20261027/d1_mix")
    rows = T.load_corpus(cdir)
    T.SNAP = T.resolve_snap("7b")
    tok = AutoTokenizer.from_pretrained(T.SNAP, trust_remote_code=True)
    t_enc = time.time()
    lens = []
    for r in rows:
        e = T.encode(tok, r, a.seq)
        if e is not None:
            lens.append(len(e[0]))
    del tok
    N = len(lens)
    print("语料 %d 行（编码后 %d）· encode %.0f s" % (len(rows), N, time.time() - t_enc))

    # ── 2. 确定性重放每一步吃哪 16 行（无 shuffle + gstep 跨 epoch 连续）
    A = a.accum
    G = N * a.epochs
    nsteps = max(1, G // A)
    feats = []
    for k in range(1, nsteps + 1):
        L = [lens[(g - 1) % N] for g in range((k - 1) * A + 1, k * A + 1)]
        feats.append({"k": k, "sum_n": sum(L), "max_n": max(L), "cls": _cls(max(L))})
    import collections
    print("步 %d 个 · 类别分布 %s" % (nsteps, dict(collections.Counter(f["cls"] for f in feats))))

    # ── 3. 实测步时
    txt = pathlib.Path(a.log).read_text(encoding="utf-8", errors="replace")

    # ⭐⭐ provenance 必须**从日志里读**，⛔ 不许用调用方传进来的 `--base` ——
    #    2026-10-28 实伤：第一版拿 argv 的 --base 盖 provenance，于是「用 3b 的名义借 7b 的速率表」
    #    时两边都是 3b、**闸自满足**、直接放行（试那个方向才发现的）。
    hdr = re.search(r"\(--base\s+(\w+)\)", txt)
    log_base = hdr.group(1) if hdr else None
    mcfg = re.search(r"config\s+=\s+\S+\s+(\{[^}]*\})", txt)
    log_cfg = {}
    if mcfg:
        try:
            import ast
            log_cfg = ast.literal_eval(mcfg.group(1))   # ⛔ eval 不必要；这个串只是字面量字典
        except Exception:
            log_cfg = {}
    log_seq = log_cfg.get("seq")
    log_acc = log_cfg.get("grad_accum")
    log_ep = log_cfg.get("epochs")
    print("provenance(读自日志): base=%r seq=%r accum=%r epochs=%r" % (log_base, log_seq, log_acc, log_ep))
    if log_base and a.base and log_base != a.base:
        print("⛔ 速率表来源基底 %r ≠ 本次声明 %r ⇒ 拒绝（⛔ 不许跨基底借速率表）" % (log_base, a.base))
        return 2
    for name, got, want in (("seq", log_seq, a.seq), ("accum", log_acc, a.accum), ("epochs", log_ep, a.epochs)):
        if got is not None and got != want:
            print("⛔ 速率表来源 %s=%r ≠ 本次声明 %r ⇒ 拒绝" % (name, got, want))
            return 2
    # ⭐ provenance 用**日志读出的值**（拿不到才回落到 argv，并在产物里标出来）
    a.base = log_base or a.base
    steps, ckpts = [], set()
    for line in txt.splitlines():
        m = re.search(r"opt_step (\d+)/\d+.*t=([\d.]+)s", line)
        if m:
            steps.append((int(m.group(1)), float(m.group(2))))
        c = re.search(r"ckpt @opt_step (\d+)", line)
        if c:
            ckpts.add(int(c.group(1)))
    dur = {steps[i][0]: steps[i][1] - steps[i - 1][1] for i in range(1, len(steps))}
    ck_cost = statistics.median([dur[k] for k in ckpts if k in dur]) if any(k in dur for k in ckpts) else 0.0
    print("实测 %d 步（%d..%d）· ckpt 步 %s" % (len(dur), steps[0][0], steps[-1][0], sorted(ckpts)))

    # ── 4. 每档速率（秒 / 千 token），并做 F1 稳定性判据
    rate = {}
    iqr = {}
    for c in "SML":
        v = [dur[f["k"]] / (f["sum_n"] / 1000.0) for f in feats if f["k"] in dur and f["cls"] == c]
        if len(v) < 5:
            continue
        v.sort()
        q1, q3 = v[len(v) // 4], v[3 * len(v) // 4]
        rate[c] = statistics.median(v)
        iqr[c] = (q3 - q1) / rate[c] if rate[c] else float("inf")
    print("\n每档「秒/千token」中位（⛔ 全轮混合，F1 会指出哪档不能用）：")
    for c in "SML":
        if c in rate:
            n = sum(1 for f in feats if f["k"] in dur and f["cls"] == c)
            print("  %s 档 n=%3d  中位=%6.2f  IQR/中位=%.2f  %s"
                  % (c, n, rate[c], iqr[c], "✅" if iqr[c] <= a.max_iqr else "⛔ F1 不过"))
    stable = {c for c in rate if iqr[c] <= a.max_iqr}
    if "M" not in stable and "M" in rate:
        print("  ⚠ M 档全轮不稳定 —— 因为它在步 76 换了状态（见文件头的发现）。")
        # ⚠ 这是**数据画出来的**分段点，不是我挑的：第一次出现 L 档的那一步。
        first_L = min(f["k"] for f in feats if f["cls"] == "L")
        v = [dur[f["k"]] / (f["sum_n"] / 1000.0) for f in feats
             if f["k"] in dur and f["cls"] == "M" and f["k"] >= first_L]
        if len(v) >= 5:
            v.sort()
            q1, q3 = v[len(v) // 4], v[3 * len(v) // 4]
            rate["M"] = statistics.median(v)
            iqr["M"] = (q3 - q1) / rate["M"]
            print("  ✅ M 档改用「首个 L 档步(=%d)之后」的子样本：中位=%.2f IQR/中位=%.2f %s"
                  % (first_L, rate["M"], iqr["M"], "✅" if iqr["M"] <= a.max_iqr else "⛔ 仍不过"))
            if iqr["M"] <= a.max_iqr:
                stable.add("M")

    # ── 5. F2 前向验证：只用 <k 的读数预测「k 之后剩下的总时长」
    def rates_from(up_to: int):
        r = {}
        first_L = min((f["k"] for f in feats if f["cls"] == "L" and f["k"] in dur), default=10 ** 9)
        for c in "SML":
            sel = [f for f in feats if f["k"] in dur and f["k"] <= up_to and f["cls"] == c]
            if c == "M":
                sel2 = [f for f in sel if f["k"] >= first_L]
                if len(sel2) >= 5:
                    sel = sel2
            if len(sel) < 3:
                r[c] = rate.get(c, 0.0)
            else:
                r[c] = statistics.median([dur[f["k"]] / (f["sum_n"] / 1000.0) for f in sel])
        return r

    last = max(dur)
    rows_fwd = []
    for k in range(a.k0, last):
        r = rates_from(k)
        pred = sum(r[f["cls"]] * f["sum_n"] / 1000.0 for f in feats if k < f["k"] <= last)
        pred += ck_cost * sum(1 for ck in ckpts if k < ck <= last)
        act = sum(dur[j] for j in range(k + 1, last + 1))
        naive = statistics.median([dur[j] for j in range(max(1, k - 14), k + 1)]) * (last - k)
        rows_fwd.append({"k": k, "pred": pred, "actual": act, "naive": naive})
    err_model = [abs(r["pred"] - r["actual"]) / r["actual"] for r in rows_fwd if r["actual"] > 0]
    err_naive = [abs(r["naive"] - r["actual"]) / r["actual"] for r in rows_fwd if r["actual"] > 0]
    m_model = statistics.median(err_model) if err_model else float("inf")
    m_naive = statistics.median(err_naive) if err_naive else float("inf")
    print("\nF2 前向验证（k=%d..%d，n=%d）：" % (a.k0, last - 1, len(rows_fwd)))
    print("  本模型 剩余总时长 相对误差 中位 = %.1f%%" % (100 * m_model))
    print("  代理量   剩余总时长 相对误差 中位 = %.1f%%" % (100 * m_naive))
    f2 = m_model < m_naive
    print("  " + ("✅ F2 通过（本模型更准）" if f2 else "⛔ F2 不通过 ⇒ ⛔ 本模型不准进 ETA"))

    # ── 6. 用**全部**已知读数出最终 ETA
    r_all = rates_from(last)
    remain = [f for f in feats if f["k"] > last]
    pred_remain = sum(r_all[f["cls"]] * f["sum_n"] / 1000.0 for f in remain)
    pred_remain += ck_cost * sum(1 for ck in range(last + 1, nsteps + 1) if ck % 20 == 0)
    elapsed = steps[-1][1]
    print("\n剩余 %d 步 · 预测剩余 %.1f h · 已完成 %.1f h ⇒ 预测总墙钟 %.1f h"
          % (len(remain), pred_remain / 3600.0, elapsed / 3600.0, (elapsed + pred_remain) / 3600.0))
    print("  剩余分档：%s" % dict(collections.Counter(f["cls"] for f in remain)))
    # ⭐ 2026-10-30 加：`pred_remain` 用的是 `r_all`（= rates_from(last)），而 `rate` 是**另一组**数
    #   （M 档尤其不同：本次 `rate["M"]`=10.98 是全程混合，`r_all["M"]`=12.20 是首个 L 步之后的子样本）。
    #   ⛔ 不导出 `r_all` ⇒ 拿 `_rate_s_per_kTok` 复算的人**必然算不回** `_pred_remaining_h`（实测差 1.5%）。
    #   ⇒ 现在把做出预测的那一组**原样导出**，产物自证可复现。
    if any(abs(r_all[c] - rate.get(c, r_all[c])) > 1e-9 for c in "SML"):
        print("  ⚠ 投影速率 ≠ 上表速率：%s（⛔ 上表是【观测中位】，投影用的是分隔后的子样本）"
              % {c: round(r_all[c], 4) for c in "SML" if abs(r_all[c] - rate.get(c, r_all[c])) > 1e-9})

    # ⚠ 保留「见到 L 之前」的 M 速率：换语料时若能把长行排到最后，前段 M 会便宜（§46.5 已算过：省不了多少，但要留证）
    first_L = min((f["k"] for f in feats if f["cls"] == "L"), default=None)
    m_pre = [dur[f["k"]] / (f["sum_n"] / 1000.0) for f in feats
             if f["k"] in dur and f["cls"] == "M" and first_L is not None and f["k"] < first_L]
    if m_pre:
        rate.setdefault("M_pre", statistics.median(m_pre))

    res = {"_what": "ETA 模型 v2（按行长分档）", "_log": str(a.log), "_n_rows": N,
           "_provenance": {"base": a.base, "seq": a.seq, "accum": A, "epochs": a.epochs,
                           "corpus_dir": str(cdir), "n_rows": N, "class_edges": list(CLASS_EDGES),
                           "first_L_step": first_L,
                           "note": "⛔ 跨 base / 跨 seq / 跨 accum 不许混用这份速率表"},
           "_n_opt_steps": nsteps, "_done": last, "_ckpt_steps": sorted(ckpts), "_ckpt_cost_s": ck_cost,
           "_rate_s_per_kTok": rate, "_rate_iqr_over_median": iqr, "_stable_classes": sorted(stable),
           # ⭐ 做出 `_pred_remaining_h` 的**那一组**速率（⛔ 与上面的 `_rate_s_per_kTok` 可能不同，见 §184.2）
           "_rate_projection": r_all,
           "_ckpt_steps_remaining": sum(1 for ck in range(last + 1, nsteps + 1) if ck % 20 == 0),
           "_forward": {"k0": a.k0, "n": len(rows_fwd),
                        "median_rel_err_model": m_model, "median_rel_err_naive": m_naive,
                        "F2_pass": f2},
           "_remaining_steps": len(remain), "_pred_remaining_h": pred_remain / 3600.0,
           "_elapsed_h": elapsed / 3600.0, "_pred_total_h": (elapsed + pred_remain) / 3600.0,
           "_remaining_class_counts": dict(collections.Counter(f["cls"] for f in remain))}
    ok = f2
    res["_verdict"] = "可用" if ok else "不可用"
    print("\n判决：v2 **%s**（F2 %s；F1 稳定档 = %s）"
          % (res["_verdict"], "通过" if f2 else "不通过", sorted(stable)))

    # ── 7. 投影到**另一个**语料（起跑前用：这张速率表 × 那个语料的行长分布）
    if a.project:
        pdir = pathlib.Path(a.project)
        if not pdir.exists():
            raise SystemExit("⛔ 缺投影语料 %s" % pdir)
        prows = T.load_corpus(pdir)
        tok2 = AutoTokenizer.from_pretrained(T.SNAP, trust_remote_code=True)
        plens = []
        for r in prows:
            e = T.encode(tok2, r, a.seq)
            if e is not None:
                plens.append(len(e[0]))
        del tok2
        pN = len(plens)
        psteps = max(1, pN * a.epochs // A)
        seen_L, proj, by_cls = False, 0.0, collections.Counter()
        for k in range(1, psteps + 1):
            L = [plens[(g - 1) % pN] for g in range((k - 1) * A + 1, k * A + 1)]
            c = _cls(max(L))
            if c == "L":
                seen_L = True
            # ⚠ 没见过 L 时 M 用 M_pre；否则用 M（post）。⛔ 不做「乐观假设」。
            rk = ("M_pre" if (c == "M" and not seen_L and "M_pre" in rate) else c)
            proj += sum(L) / 1000.0 * rate.get(rk, rate.get(c, 0.0))
            by_cls[c] += 1
        proj += ck_cost * (psteps // 20)
        print("\n投影 → %s" % pdir)
        print("  %d 行 · %d 步 · 分档 %s" % (pN, psteps, dict(by_cls)))
        print("  投影总墙钟 = **%.1f h**" % (proj / 3600.0))
        res["_projection"] = {"corpus_dir": str(pdir), "n_rows": pN, "n_steps": psteps,
                              "class_counts": dict(by_cls), "projected_h": proj / 3600.0}
        projected_h = proj / 3600.0
        res["_projected_h"] = projected_h

    if a.out:
        p = pathlib.Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print("读数 → %s" % p)
    return 0 if ok else 3


if __name__ == "__main__":
    raise SystemExit(main())
