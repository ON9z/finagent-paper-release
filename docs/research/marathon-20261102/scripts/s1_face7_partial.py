# -*- coding: utf-8 -*-
r"""F1 — 面 #7（评测/课程）的四臂判决：**「判不了」不是一个原子状态**。

问题（可证伪）：既有的 `four_arm_verdict.py` 在缺 13/24 件时 `rc=2`。它把整个判决
标成「判不了」。但主出口 WIN 是**合取** `p_trend<α ∧ p_cluster<α ∧ same_dir`，
而 `same_dir = 每个 seed 的 T>0`。若**已有**的完整 seed 里 T 已经 ≤0，
则 WIN 在任何补件下都**不可能**成立 —— 缺件只影响 trend/cluster 两条尾，
影响不了这一项。

本件只做三件事，⛔ 不训练、⛔ 不评测、⛔ 不写盘：
1) 用 `four_arm_verdict.py` **自己的 loader**（⛔ 不重写 strict 口径）数盘上 24 格；
2) 在「四臂齐全」的 seed 上重算 per-seed T，并断言 `all(T>0)` 的真假；
3) 负控：喂一份**同形状的合成 WIN**，证明「本判据不是恒假」。

⚠ 本件的读数**不是**预注册判决：分母只有 2/6 个 seed，且这两个是**最早跑的两个**，
⛔ 不是随机样本。它与 `judge()` 的关系：`judge()` 需要 6/6 seeds + 每簇可用；
本件只回答「那条合取项是否已经被现有格子决定」。

rc: 0 全部断言通过 · 2 缺前置 · 4 断言不符
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
TARGET = REPO / "docs/marathon/four_arm_verdict.py"
BAD: list[str] = []


def die(code: int, msg: str):
    print(f"[FATAL] {msg}", flush=True)
    sys.exit(code)


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<46} 期望 {exp!r:>12} · 复算 {got!r:>12}")
    if not ok:
        BAD.append(label)


def main() -> int:
    if not TARGET.exists():
        die(2, f"缺前置 {TARGET}")
    spec = importlib.util.spec_from_file_location("fav", TARGET)
    m = importlib.util.module_from_spec(spec)
    sys.modules["fav"] = m
    spec.loader.exec_module(m)

    items, info = m.load_ruler()
    if items is None:
        die(2, f"缺尺：{info}")
    ib = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}
    print(f"ruler: n={info['n']} clusters={info['clusters']}  (sub_axis={m.SUB_AXIS})")

    # ── 1. 24 格清点（⛔ 不猜：缺就是缺）──────────────────────────────
    present: dict[int, list[int]] = {}
    for s in m.SEEDS:
        arms = []
        for L in m.ARMS:
            if m.load_run(s, L, ib) is not None:
                arms.append(L)
        present[s] = arms
    n_present = sum(len(v) for v in present.values())
    n_total = len(m.SEEDS) * len(m.ARMS)
    complete = [s for s in m.SEEDS if len(present[s]) == len(m.ARMS)]
    print("\n[1] 24 格")
    for s in m.SEEDS:
        flag = "完整" if len(present[s]) == len(m.ARMS) else "缺 %d" % (len(m.ARMS) - len(present[s]))
        print(f"  s{s}: L={present[s]}  {flag}")
    want("present + missing == 24", n_present + (n_total - n_present), n_total)
    want("present == 11（2026-11-02 盘上）", n_present, 11)
    want("complete seeds == [20261015, 20261016]", complete, [20261015, 20261016])

    # ── 2. 在完整 seed 上重算 per-seed T（用模块自己的 score 读法）──────
    c, c_src = m.contrast_from_producer()
    # ⚠ `contrast_from_producer()` 的返回形状是 (c, err)：**成功时 err 是 None**。
    #   首版把 None 印成「来源 = None」，读起来像失败 —— 是本件的显示缺陷，已订正。
    if c is None:
        die(2, f"生产者跑不出来：{c_src}（口径漂移闸 ⇒ ⛔ 不拿旧 c 继续判）")
    print(f"\n[2] c 来自生产者 a5_llm_instantiation.py（[CONTRAST] 主镜行）· c = {c}")
    want("生产者 c == C_FROZEN", c, list(m.C_FROZEN))
    want("c 的长度 == 4", len(c), 4)

    per_T: dict[int, float] = {}
    score_by_seed: dict[int, dict[int, float]] = {}
    # ⭐ 2026-11-02 加：**逐题合并**（分子=命中题数、分母=题数）的池化读数。
    #   ⚠ 为什么必须**印出来**：C182 的整句里写着 0.9583/0.7188/0.8542/0.8542，
    #   而首版本件只印 4 位小数的 per-seed 均值 —— 对着**四舍五入后的**均值再平均
    #   得 0.9584/0.7188/0.8541/0.8541（两格差 1e-4）⇒ 那两个数**不是**从打印值能复算的。
    #   `ID-NAMESPACE.md` 规则 5：数字要么被印出来、要么在 status 里交代来源。
    cnt_by_seed: dict[int, list[tuple[int, int]]] = {}
    for s in complete:
        ok = {L: m.load_run(s, L, ib) for L in m.ARMS}
        sc = {}
        for L in m.ARMS:
            vals = [ok[L]["strict"][i] for i in ib if i in ok[L]["strict"]]
            if any(v is None for v in vals):
                die(2, f"s{s} L{L} strict 有解析不出的题 ⇒ ⛔ 不猜")
            sc[L] = sum(vals) / len(vals)
            cnt_by_seed.setdefault(L, []).append((int(sum(vals)), len(vals)))
        score_by_seed[s] = sc
        per_T[s] = sum(c[j] * sc[L] for j, L in enumerate(m.ARMS))
        print(f"  s{s}: score={ {L: round(sc[L],4) for L in m.ARMS} }  T={per_T[s]:+.4f}")

    pooled = {L: round(sum(a for a, _ in cnt_by_seed[L]) / sum(b for _, b in cnt_by_seed[L]), 4)
              for L in m.ARMS}
    print(f"  pooled（逐题合并 = 命中题数/题数，分母 "
          f"{sum(b for _, b in cnt_by_seed[m.ARMS[0]])}）: {pooled}")

    same_dir_available = all(v > 0 for v in per_T.values())
    print(f"  same_dir（仅这 {len(per_T)} 个完整 seed）= {same_dir_available}")
    want("现有完整 seed 的 T 全部 ≤ 0", same_dir_available, False)
    print("  ⇒ WIN = (p_trend<α) ∧ (p_cl<α) ∧ same_dir：最后一项已为 False，")
    print("     且它不依赖任何缺件 ⇒ **WIN 在任何补件下都不成立**（合取单调性）。")
    print("     ⚠ 这不等于 LOSE：LOSE 走 `rev`（要 6/6 边同向）或 Δ 支（ruler3），仍可被补件改变。")

    # ── 3. 负控：同形状的合成 WIN 必须能判成 win=True ─────────────────
    print("\n[3] 负控（证明这两条判据都不是恒假的锁）")
    syn_items, syn_info = m.synthetic_ruler(n_clusters=16, per=3)   # 48 题，与真尺同形状
    # 3a: 同样的 2 个 seed 上，合成 peak ⇒ same_dir 必须是 True
    synth2, syn_ic = m._synth(syn_items, c, "peak", seeds=complete)
    r2 = m.judge(synth2, syn_ic, c, complete, syn_info)
    print(f"  3a 合成 peak（seeds={complete}）: can_judge={r2.get('can_judge')} "
          f"win={r2.get('win')} p_trend={r2.get('p_trend')} same_dir={r2.get('same_dir')}")
    want("3a 合成 same_dir", r2.get("same_dir"), True)
    print("       ⚠ 2 个 seed 时 trend 地板 = 2/24 = 0.0833 > α ⇒ win 仍是 False：")
    print("         这不是 same_dir 挡的，是**样本门**挡的 —— 正好说明补件能改变 trend 支。")
    # 3b: 6 个 seed 上，合成 peak ⇒ 整个合取（win）必须是 True
    synth6, _ = m._synth(syn_items, c, "peak", seeds=m.SEEDS)
    r6 = m.judge(synth6, syn_ic, c, m.SEEDS, syn_info)
    print(f"  3b 合成 peak（6 seeds）: can_judge={r6.get('can_judge')} win={r6.get('win')} "
          f"p_trend={r6.get('p_trend')} p_cluster={r6.get('p_cluster')} same_dir={r6.get('same_dir')}")
    want("3b 合成 WIN 的 can_judge", r6.get("can_judge"), True)
    want("3b 合成 WIN 的 win", r6.get("win"), True)
    for r in (r2, r6):
        if r.get("why"):
            print("  why:", r["why"])

    print("\n" + ("PASS" if not BAD else "FAIL: " + ", ".join(BAD)))
    return 0 if not BAD else 4


if __name__ == "__main__":
    sys.exit(main())
