# -*- coding: utf-8 -*-
"""C 臂的 **ε 监控闸**（§6.12/§6.13 的确定性执行件）。零 GPU，只读日志＋语料长度。

为什么要有这个脚本：判据写在预注册里而**没有任何东西去执行它**，等于不存在
（[[work-style-selftest-proves-it-can-fire-not-that-it-covers]] 同族）。
这里把两条闸都接上，并且**用已知答案的合成序列自证它们会红**。

## 两条闸（阈值来自 §6.13 的 moving-block bootstrap，误触 0/20000）

| 闸 | 统计量 | 阈值 | 防的是 |
|---|---|---:|---|
| 快 | 任意**连续 3 步**的 `ε/ε_平台` 均值 | **1.50×** | 114 那类一次性 ×21 事件 |
| 慢 | 任意**滚动 10 步**的 `ε/ε_平台` 均值 | **1.10×** | 缓上移（1.10–1.50 只有它看得见） |

⛔ 盲带：持续 <1.10× 的漂移两条都不报（代价 = ETA 最多晚 +10% ≈ +1.5 h，已在下文打印）。

## 用法

    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s850_eps_monitor_20261107.py            # 正式判
    $P -X utf8 scripts/_s850_eps_monitor_20261107.py --selftest # 自证（三支都必须按预期返回码）

返回码：0 = 绿（两条都没触发）· 4 = **快闸**触发 · 3 = 慢闸触发 · 2 = 自证失败 · 6 = 输入不可判
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import statistics as S
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
FAST, SLOW, W3, W10 = 1.50, 1.10, 3, 10
# 平台窗口的起点。⚠ 2026-11-07 23:5x 订正理由（原写「过渡乱段 / CV 62.9% / 斜率 −12.44」）：
#   那两条**都是 token 驱动的**，不是爬坡 —— 段内 r(step, ε)=+0.021（无趋势），r(tok, 步时)=+0.945。
#   真正的原因是这一段的行**极短**（行均长中位 166 vs 平台 505）：
#   ε=0.06988 比平台 0.07503 低 **−6.9%**，且 16 步里有 5 步落在 0.044–0.053（**双峰**）。
#   ⇒ 仍是「不能并进来」，但理由是**行结构不同**，⛔ 不是「过渡态」。窗口本身不变。
PLATEAU_LO = 130


def rel_series(dur, tok, lo=PLATEAU_LO):
    xs = [x for x in sorted(dur) if lo <= x <= max(dur)]
    tot_d = sum(dur[x] for x in xs)
    tot_k = sum(tok[x] for x in xs)
    if tot_k <= 0 or not xs:
        return None, None, xs
    pl = tot_d / tot_k
    return [dur[x] / tok[x] / pl for x in xs], pl, xs


def max_run(v, k):
    if len(v) < k:
        return None
    return max(S.mean(v[i:i + k]) for i in range(len(v) - k + 1))


def verdict(rel):
    """⇒ (code, fast_val, slow_val)。⛔ 两条都算，⛔ 不短路 —— 慢闸在快闸响后仍要报。"""
    f, s = max_run(rel, W3), max_run(rel, W10)
    code = 0
    if s is not None and s > SLOW:
        code = 3
    if f is not None and f > FAST:
        code = 4
    return code, f, s


def selftest() -> int:
    bad = []
    print("=== 自证：三支合成序列的返回码必须与预期一致（⛔ 不许只测绿灯那一支）===")
    flat = [1.0 + 0.04 * ((i * 7) % 5 - 2) / 2 for i in range(41)]      # 有噪声、无台阶
    one_shot = list(flat)
    for i in range(20, 23):
        one_shot[i] = 2.0                                                # ×2 持续 3 步 ⇒ 快闸
    ramp = list(flat)
    for i in range(15, 30):
        ramp[i] = 1.20                                                   # ×1.2 持续 15 步 ⇒ 慢闸
    for name, v, want in (("绿（平坦＋噪声）", flat, 0),
                          ("快闸（连续 3 步 ×2.0）", one_shot, 4),
                          ("慢闸（连续 15 步 ×1.2）", ramp, 3)):
        code, f, s = verdict(v)
        print("  %-22s ⇒ code=%d  连续3步=%.3f  滚动10步=%.3f  （期望 %d）" % (name, code, f, s, want))
        if code != want:
            bad.append("%s：返回 %d，期望 %d" % (name, code, want))
    # ⚠ 双向夹逼：把 ×1.2 那一支的幅度降到 1.05，慢闸必须**不再**触发（否则闸只在「有变化」时报）
    low = [1.05 if 15 <= i < 30 else x for i, x in enumerate(flat)]
    code, f, s = verdict(low)
    print("  %-22s ⇒ code=%d  连续3步=%.3f  滚动10步=%.3f  （期望 0）" % ("盲带（×1.05）", code, f, s))
    if code != 0:
        bad.append("×1.05 的盲带用例触发了（%d）⇒ 闸对幅度不敏感")
    if bad:
        print("\n⛔ 自证未过：")
        for x in bad:
            print("   -", x)
        return 2
    print("\n✅ 自证 4/4 通过（其中两支是**必须变红**的坏样本）")
    return 0


def corpus_fp(corpus: pathlib.Path):
    """语料指纹 = 目录下所有 `*.jsonl` 的 sha256。⭐ 只比路径/条数会**静默吃到过期缓存**。"""
    import hashlib
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(corpus.glob("*.jsonl"))}


def load_corpus_len(corpus: pathlib.Path, cache: pathlib.Path):
    """逐行 token 长度。⭐ 缓存到 json（**只缓存长度，不缓存结论**），换语料自动失效。
    ⚠ 失效判据是**内容 sha256**，⛔ 不是「路径相同 + 条数相同」（后者对「同长度改了内容」是瞎的）。"""
    fp = corpus_fp(corpus)
    if cache.exists():
        d = json.loads(cache.read_text(encoding="utf-8"))
        if d.get("corpus") == str(corpus) and d.get("fp") == fp and d.get("n_tasks") == d.get("n_len"):
            print("  （token 长度缓存命中，语料指纹 %s…）" % next(iter(fp.values()))[:8])
            return d["L"]
    spec = importlib.util.spec_from_file_location("_m4mon", REPO / "scripts/mc4_qlora_train.py")
    M4 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M4)
    from transformers import AutoTokenizer
    rows = M4.load_corpus(corpus)
    tok = AutoTokenizer.from_pretrained(M4.resolve_snap("7b"))
    L = [len(M4.encode(tok, r, 2048)[0]) for r in rows]
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"corpus": str(corpus), "fp": fp,
                                 "n_tasks": len(rows), "n_len": len(L), "L": L}), encoding="utf-8")
    print("  （重算了 token 长度并写缓存；语料指纹 %s…）" % next(iter(fp.values()))[:8])
    return L


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=str(REPO / "logs/tmp/_mc4/_s763_pair_train.log"))
    ap.add_argument("--corpus", default=str(REPO / "logs/tmp/_mc4/mc4_corpus_v9dose_n200_20261103"))
    ap.add_argument("--cache", default=str(REPO / "logs/tmp/_mc4/_s850_token_len_cache.json"))
    ap.add_argument("--total", type=int, default=264)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    log = pathlib.Path(a.log).read_text(encoding="utf-8", errors="replace")
    i = log.rfind("=== 训练 C")
    if i < 0:
        print("⛔ 日志里找不到 `=== 训练 C` 头 ⇒ **不可判**（⛔ 不是「没有臂」）")
        return 6
    st = sorted((int(x), int(y)) for x, y in re.findall(r"opt_step (\d+)/%d .*?t=(\d+)s" % a.total, log[i:]))
    if len(st) < 5:
        print("⛔ 只解析到 %d 步 ⇒ 不可判" % len(st))
        return 6
    dur = {st[k][0]: st[k][1] - st[k - 1][1] for k in range(1, len(st))}
    LAST = st[-1][0]
    L = load_corpus_len(pathlib.Path(a.corpus), pathlib.Path(a.cache))
    N, GA = len(L), 16

    def ntok(s):
        return sum(L[g % N] for g in range((s - 1) * GA, s * GA))

    tokv = {s: ntok(s) for s in range(2, LAST + 1)}
    rel, PL, xs = rel_series(dur, tokv)
    if rel is None:
        print("⛔ 平台窗口为空（末步 %d < %d）⇒ 不可判" % (LAST, PLATEAU_LO))
        return 6
    code, f, s = verdict(rel)
    # ⚠ 先算剩余预算，⛔ 不能在被打印之后再定义（否则那句「盲带 +x h」会 NameError，
    #   而 **NameError 与「闸没触发」在只看 rc 的调用方眼里长得一样** —— 这是本仓反复踩的那一类）
    need = sum(L[g % N] for g in range(0, a.total * GA)) - sum(L[g % N] for g in range(0, LAST * GA))
    REMAIN_H = need * PL / 3600
    print("=== C 臂 ε 监控 · 末步 %d/%d · 平台窗口 %d–%d（n=%d）===" % (LAST, a.total, xs[0], xs[-1], len(xs)))
    print("  平台 ε = %.5f s/token · CV = %.2f%%" % (PL, 100 * S.pstdev(rel) / S.mean(rel)))
    print("  快闸：连续 %d 步均值 %.4f（阈值 %.2f×）⇒ %s" % (W3, f, FAST, "**触发**" if f > FAST else "未触发"))
    print("  慢闸：滚动 %d 步均值 %.4f（阈值 %.2f×）⇒ %s" % (W10, s, SLOW, "**触发**" if s > SLOW else "未触发"))
    print("  盲带：<%.2f× 的持续漂移不报 ⇒ ETA 最多晚 +%.1f h" % (SLOW, REMAIN_H * (SLOW - 1)))
    print("  末 5 步 rel = %s" % ", ".join("%.3f" % x for x in rel[-5:]))
    print("  剩余 %d token ⇒ 预计还需 %.1f h（按平台 ε；⛔ 前提是 ε 恒定）" % (need, REMAIN_H))
    if code == 4:
        print("\n⛔ **快闸触发** ⇒ 按 §6.13：立即停 A 线并记录（⛔ 不是「再看几步」）")
    elif code == 3:
        print("\n⚠ **慢闸触发** ⇒ 按 §6.13：记录并核「外部占用是否上升」；A 线可继续（成本上移但未失效）")
    else:
        print("\n✅ 两条都没触发")
    return code


if __name__ == "__main__":
    sys.exit(main())
