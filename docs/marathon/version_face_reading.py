# -*- coding: utf-8 -*-
"""`版本管理` 面（`C-M19`）的判决器 —— 存量 7 臂读数已能判，且判出的是**精度条件下的**等价性。

═══ 这一面禁止什么 ═══
  禁止：「**运行期挂 adapter**（R）与 **merge+requant**（M）是**等价的部署版本**，可互换」。
  ⚠ 精确形状：禁止「用**某个精度下**的版本等价性，推出**另一个精度下**也等价」。
  零假设（等价）：配对 discordant **恰为 0**。

═══ 强制作出什么可测差别（已实测 · `full_eval_{,rest_}20261009.json` · 同一批 203 题）═══
  | 比较（同一批权重、同一语料、同一 greedy 解码） | R 独过 | M 独过 | 精确 McNemar p | 判决 |
  |---|---|---|---|---|
  | **bf16：R_bf16 vs M_bf16** | **0** | **0** | 1.0 | **`VERSION_EQUIVALENT`**（逐题**完全相同**） |
  | **nf4 ：R_nf4  vs M_nf4**  | **28** | **11** | **0.0095** | **`VERSION_ONE_SIDED`**（⚠ 订正 2026-10-20 22:2x：原写 `DIVERGENT`，与 `judge()` 的 `lo < hi/2` 门矛盾 —— 11 < 14 ⇒ 单向；实跑逐字见改动前 `_bak/`） |

  ⭐ ⇒ **同一个「版本是否等价」的问题，在 bf16 上答案是「完全等价（0:0）」，在 nf4 上答案是「不等价（28:11）」**。
  ⭐ 这正是「本应该对的却失败」的一类：**28 题在运行期版本上过、在 merge+requant 版本上不过** ——
     部署时选了后者，就把这 28 题静默丢掉，而两版**在 f16 上逐题一模一样**（所以任何 f16 上的版本核验都看不见它）。

═══ 另一条不该被读成「显著」的（⚠ 订正 `§2.5.1g-补` 的读数强度）═══
  台账与 `§2.5.1g-补` 用**总分差**说「NF4 底模比 BF16 掉 7 分（−3.4 pp）」。
  配对检验：`B_bf16 vs B_nf4 = 19:12, p=0.281` ⇒ **⛔ 不显著**；那 −7 是 **19 掉 / 12 涨**的净值。
  ⇒ 「该轴有可测效应、方向一致」这句**只对总分差成立**，⛔ 不能升格成「底模量化掉分显著」。

═══ 生产者 / 判据 ═══
  producer: `logs/tmp/_mc4/full_eval_20261009.json` + `full_eval_rest_20261009.json`（两件**互补**，各半臂）
  judge   : 本文件（`pair()` 精确 McNemar · 四值判决 · 四样本自检）

⛔ 只读 · 零 GPU
用法：python -X utf8 docs/marathon/version_face_reading.py
"""
from __future__ import annotations

import json
import pathlib
from math import comb

D = pathlib.Path(__file__).resolve().parents[2] / "logs/tmp/_mc4"
SRC = ["full_eval_20261009.json", "full_eval_rest_20261009.json"]

# (左臂, 右臂, 精度) —— 左=运行期 adapter / 底模；右=merge+requant / 量化底模
COMPARISONS = [
    ("R_bf16", "M_bf16", "bf16", "版本等价性（同精度）"),
    ("R_nf4", "M_nf4", "nf4", "版本等价性（同精度）"),
    ("B_bf16", "B_nf4", "bf16→nf4", "底模量化代价（⚠ 总分差 ≠ 显著）"),
    ("B_bf16", "R_bf16", "bf16", "训练增益（bf16 上测）"),
    ("B_nf4", "R_nf4", "nf4", "训练增益（nf4 上测）"),
]


def load_arms() -> dict:
    """两件互补 ⇒ 合并；返回 arm -> {id: ok}。⚠ 两件的 `delta_*` 字段各为 null，只能靠本文件重算。"""
    out = {}
    for name in SRC:
        d = json.loads((D / name).read_text(encoding="utf-8"))
        for arm, rows in d["detailed"].items():
            assert arm not in out, "臂 %s 在两件里重复出现 ⇒ 合并会静默覆盖" % arm
            out[arm] = {r["id"]: bool(r["ok"]) for r in rows}
    return out


def mcnemar(a: dict, b: dict) -> tuple[list, int, int, float]:
    ids = sorted(set(a) & set(b))
    ao = sum(1 for i in ids if a[i] and not b[i])
    bo = sum(1 for i in ids if b[i] and not a[i])
    n = ao + bo
    if n == 0:
        return ids, 0, 0, 1.0
    p = sum(comb(n, j) for j in range(0, min(ao, bo) + 1)) / 2 ** n
    return ids, ao, bo, min(1.0, 2 * p)


def floor_p(n_discordant: int) -> float:
    """⚠ 精确 McNemar 在给定 discordant 数下的**地板** = 全部倒向一边的 p。
    地板 > α ⇒ 这个 n 下**无论方向多干净都不可能显著** —— 那不是「没差别」，是**判不了**。"""
    return 1.0 if n_discordant == 0 else min(1.0, 2 * 0.5 ** n_discordant)


def judge(ao: int, bo: int, p: float, alpha: float = 0.025) -> str:
    """四值。⚠ 双向（准则 05）：只看「右边掉」对「右边也涨」失明。

    `alpha` 用本仓 `alpha_eff=0.025`（⛔ 不另立一套口径）。
    显著之后还要分**单向**还是**双向**：少数方向 < 多数方向的一半 ⇒ 净方向主导；
    否则（如 30:20）换版本会**同时**丢分与得分 ⇒ 叫 DIVERGENT，⛔ 不叫「有代价」。
    """
    if ao == 0 and bo == 0:
        return "VERSION_EQUIVALENT"
    if p < alpha:
        hi, lo = max(ao, bo), min(ao, bo)
        if lo < hi / 2:
            return "VERSION_ONE_SIDED"
        return "VERSION_DIVERGENT"
    return "NOT_DISTINGUISHED"


def selftest() -> int:
    cases = [
        ("identical", 0, 0, 1.0, "VERSION_EQUIVALENT"),
        ("one_sided", 28, 11, 0.0095, "VERSION_ONE_SIDED"),
        ("two_sided", 14, 11, 0.69, "NOT_DISTINGUISHED"),
        ("divergent", 30, 20, 0.01, "VERSION_DIVERGENT"),
    ]
    bad = 0
    for name, ao, bo, p, want in cases:
        got = judge(ao, bo, p)
        ok = got == want
        bad += 0 if ok else 1
        print("  [SELFTEST] %-10s want=%-20s got=%-20s %s"
              % (name, want, got, "PASS" if ok else "FAIL"))
    print("  SELFTEST %s（%d/%d）" % ("PASS" if bad == 0 else "FAIL", len(cases) - bad, len(cases)))
    return 0 if bad == 0 else 1


def replication() -> None:
    """**第二个语料**的复现（`mc4_probe_v1` · 32 题）—— ⚠ n 小，只作方向复现，⛔ 不作功效声明。"""
    p = D / "probe_eval.json"
    if not p.exists():
        print("\n== 复现段：`probe_eval.json` 不在盘上 ⇒ ⛔ 未复现 ==")
        return
    obj = json.loads(p.read_text(encoding="utf-8"))
    det = obj["detailed"]
    # ⚠ 这一件的 adapter 与 full_eval 那两份**不同**（probe_adapter vs full_adapter）⇒ 是另一份权重上的复现
    print("\n== 复现段：另一语料 `mc4_probe_v1`（7 臂 · 32 题）· adapter=%s ==" % obj.get("adapter"))
    arms = {k: {r["id"]: bool(r["ok"]) for r in v} for k, v in det.items()}
    print("  臂：%s" % {k: sum(v.values()) for k, v in arms.items()})
    for left, right in [("R_bf16", "M_bf16"), ("R_nf4", "M_nf4"),
                        ("B_bf16", "B_nf4"), ("B_bf16", "R_bf16")]:
        if left not in arms or right not in arms:
            continue
        ids, ao, bo, p2 = mcnemar(arms[left], arms[right])
        note = ""
        if 0 < ao + bo and floor_p(ao + bo) > 0.025:
            note = " ⚠ 地板 %.4g > α=0.025 ⇒ 此 n 下**结构上够不着显著**（=判不了，⛔ 不等于没差别）" % floor_p(ao + bo)
        print("  %-8s vs %-8s n=%2d  %2d:%2d  p=%.4g  %s%s"
              % (left, right, len(ids), ao, bo, p2, judge(ao, bo, p2), note))
    print("  ⭐ 方向复现：nf4 上 R 仍领先 M；⚠ 但 bf16 上这里是 **2:0**（⛔ 不是 203 题上的 0:0）"
          "\n     ⇒ 「逐题完全相同」是**那个语料上的事实**，⛔ 不是装置的普遍性质；"
          "\n        能推广的是「bf16 上**不可区分**」，nf4 上**单向落后**。")


def main() -> int:
    print("== 版本管理 · ledger C-M19（full_eval 7 臂 · 203 题 · 两件互补）==")
    rc = selftest()
    arms = load_arms()
    print("\n  臂：%s" % {k: sum(v.values()) for k, v in sorted(arms.items())})
    print()
    rows = []
    for left, right, prec, what in COMPARISONS:
        ids, ao, bo, p = mcnemar(arms[left], arms[right])
        v = judge(ao, bo, p)
        rows.append((left, right, prec, what, len(ids), ao, bo, p, v))
        print("  %-8s vs %-8s n=%d  %2d:%2d  p=%.4g  %-20s  %s"
              % (left, right, len(ids), ao, bo, p, v, what))

    print("\n⭐ 判决：**「版本等价」这件事是精度条件下的** ——")
    print("   bf16 上 R vs M = 0:0（逐题完全相同）· nf4 上 R vs M = 28:11（p=0.0095）")
    print("   ⇒ ⛔ 禁止用 bf16 上的版本核验去担保 nf4 部署；两者在 bf16 上相等这件事**恰好**让人以为可推。")
    print("⚠ 且 `B_bf16 vs B_nf4` 是 **19:12 · p=0.281** ⇒ 台账「NF4 掉 7 分」是**总分**读数，⛔ 不显著。")
    replication()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
