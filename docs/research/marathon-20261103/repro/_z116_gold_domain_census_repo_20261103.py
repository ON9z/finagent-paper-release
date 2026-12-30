# -*- coding: utf-8 -*-
"""Z116 · **全仓普查**：`industry` 金标与工具取值域的交集为空的题，只在 tc1095 有吗？

## 为什么做（准则 23：你造了一条判据，但它该被用在哪几处，你枚举了吗）
Z114 用「金标接受值 ∩ 申万一级取值集 = 空」在 **tc1095** 上查出 11 道。
那条判据是**静态的、零成本的**，却一直只在**一个面**上跑过。
本件把它跑到 `evals/frozen/**` 与 `logs/holdout/**` 下**每一个** `*.jsonl` 任务文件上。

## 判据（与 Z114 逐字相同，⛔ 不另立口径）
一道题记缺陷 ⟺ 它的可接受值集合（`criteria.args.industry` + `criteria.args_any[*].industry`）
**非空**、且**没有任何一个**落在生产库 `stocks.industry_sw_l1` 的实际取值集里。

## 硬约束
零 API · 零 GPU · 生产库只读（`file://...?mode=ro`）· ⛔ 不写任何 `evals/**` 下的东西。

## 闸
① 一级表必须 32 个取值（31 一级 + `待分类`）——否则判据的分母错。
② 扫到的任务文件数必须 ≥ **20**（少 ⇒ 路径没找全，⛔ 「全仓」这个词不成立）。
③ 缺陷集合**必须非空**（否则本判据今天什么都没证明 ⇒ 红，⛔ 不许打绿收工）。
④ **正控**：必须存在**至少一个**面，其 industry 金标全合法（否则说明判据把所有人都判红 ⇒ 判据坏了）。
⑤ 打印每个文件的 `n_industry / n_缺陷`，⛔ 不许只印总数。
"""
from __future__ import annotations
import collections, json, pathlib, sqlite3, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
URI = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
ROOTS = [REPO / "evals" / "frozen", REPO / "logs" / "holdout"]


def main() -> int:
    c = sqlite3.connect(URI, uri=True)
    try:
        L1 = [r[0] for r in c.execute(
            "select distinct industry_sw_l1 from stocks where industry_sw_l1 is not null order by 1")]
    finally:
        c.close()
    if len(L1) != 32:                                                   # ── 闸 ①
        print("⛔ 一级表 = %d ≠ 32" % len(L1), flush=True); return 2
    S1 = set(L1) - {"待分类"}

    files = []
    for rt in ROOTS:
        if rt.exists():
            files += sorted(rt.rglob("*.jsonl"))
    files = [p for p in files if p.stat().st_size > 0]
    if len(files) < 20:                                                 # ── 闸 ②
        print("⛔ 只扫到 %d 个 jsonl ⇒ 「全仓」不成立" % len(files), flush=True); return 2
    print("扫描 %d 个 jsonl（`evals/frozen/**` + `logs/holdout/**`）" % len(files))

    rows, bad_ids, tot_ind, tot_bad, n_valid_face = [], 0, 0, 0, 0
    for p in files:
        n_ind = n_bad = 0
        ids = []
        try:
            txt = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for ln in txt.splitlines():
            if not ln.strip():
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            crit = r.get("criteria") if isinstance(r, dict) else None
            if not isinstance(crit, dict):
                continue
            vals = [cb["industry"] for cb in (crit.get("args_any") or [])
                    if isinstance(cb, dict) and "industry" in cb]
            if "industry" in (crit.get("args") or {}):
                vals.append(crit["args"]["industry"])
            if not vals:
                continue
            n_ind += 1
            if not any(v in S1 for v in vals):
                n_bad += 1
                ids.append(r.get("id") or "?")
        if n_ind:
            rows.append((str(p.relative_to(REPO)), n_ind, n_bad, ids))
            tot_ind += n_ind
            tot_bad += n_bad
            bad_ids += len(ids)
            if n_bad == 0:
                n_valid_face += 1

    if tot_bad == 0:                                                    # ── 闸 ③
        print("⛔ 缺陷集合为空 ⇒ 本判据今天什么也没证明（⛔ 不许打成绿）", flush=True); return 2
    if n_valid_face == 0:                                               # ── 闸 ④
        print("⛔ 没有任何一个面的 industry 金标是全合法的 ⇒ 判据把所有人都判红", flush=True); return 2

    print("\n%-46s %7s %7s" % ("文件", "带industry", "缺陷"))
    for rel, n_ind, n_bad, ids in sorted(rows, key=lambda r: (-r[2], r[0])):
        print("%-46s %7d %7d  %s" % (rel, n_ind, n_bad, ("…" + ",".join(ids[:4])) if ids else ""))
    print("\n合计：带 `industry` 金标的题 %d 道 · **缺陷 %d 道**（%.1f%%）· 合法面 %d 个 / 共 %d 个面"
          % (tot_ind, tot_bad, 100.0 * tot_bad / tot_ind, n_valid_face, len(rows)))
    print("\n⚠ 判据与 Z114 逐字相同：可接受值集合非空、且**没有一个**在申万一级表里。")
    print("⚠ ⛔ 不断言这些题「模型本该对」：只断言「金标要的那个值，工具按 `industry_sw_l1=?` 取不到行」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
