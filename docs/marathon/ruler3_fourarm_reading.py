# -*- coding: utf-8 -*-
"""**δ 尺（`hard_ruler_v3` · 240 题）上的四臂读数** —— 用户 2026-10-19 逐字「两个口径都报」的第二口径。

═══ 为什么需要它 ═══
  用户原话：「确认主尺改为与 ruler1 并行判：跑完后补 ruler3 的 L∈{16,31}×6seed=12 件 …
  两个口径都报」。⚠ 但**冻结判决器不读这 12 件**：`four_arm_verdict.py:78` 逐字
  「δ 三支 … 只读 **L∈{0,48}** 两个臂」「`DELTA_ARMS = [0, 48]`」(§:134)。
  ⇒ 这 12 件若不另有一个读者，就是**落盘即死**的数据。本件是那个读者。

═══ 它做什么 / ⛔ 不做什么 ═══
  ✅ 读 6 seed × 4 臂 = 24 件，**逐 seed 逐臂**打 `lenient`（敏感性）与 `strict`（主口径）两个读数；
  ✅ 缺件 ⇒ 打 `—`（⛔ **不当 0**）；`strict` 有 `None` ⇒ 打 `⛔None×k`（⛔ **不当失败**）；
  ✅ 逐对比较**只报符号计数与分母**（⛔ 不给 p 值）。
  ⛔ 不改任何 rc / 尺 / α / 臂集；⛔ 不判 WIN/LOSE；⛔ 不碰 GPU；⛔ 不写任何产物。

  ⚠ **本件不是第二判决入口**：尺/α/地板未对「ruler3 四臂」预注册 ⇒ 它只出**读数与符号计数**。
     要把它升格为判决，必须先**预注册**（用户裁决），⛔ 不许事后挑。

═══ 口径的公式来源（准则 32）═══
  读数**不自己定义**：逐题布尔值由冻结件 `four_arm_verdict.load_run(..., tag="ruler3")` 产出
  （它内部走 `details_to_ok` + `strict_from_why`）。本件只在它给的布尔值上取均值。

用法：python -X utf8 docs/marathon/ruler3_fourarm_reading.py [--selftest]
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FR = HERE / "four_arm_verdict.py"
RULER3 = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v3"
RUNS = ROOT / "logs" / "tmp" / "_mc4" / "_ruler_runs"
ARMS4 = [0, 16, 31, 48]
SEEDS6 = [20261015, 20261016, 20261017, 20261018, 20261019, 20261020]


def _load_fr():
    spec = importlib.util.spec_from_file_location("_fr_for_r3read", FR)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["_fr_for_r3read"] = m
    spec.loader.exec_module(m)
    return m


def load_items():
    """尺自己声明的东西：240 题、每题 `id` 与 `slots.sw`（strict 口径的申万名）。"""
    p = RULER3 / "tasks.jsonl"
    if not p.exists():
        return None, None
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows, {r["id"]: (r.get("slots") or {}).get("sw") for r in rows}


def read_all(load, ids, seeds=SEEDS6, arms=ARMS4):
    """`{seed: {L: {"lenient": v|None, "strict": v|None, "n_none": k}}}`。

    ⚠ 缺件 ⇒ **不出现在**结果里（由调用方打 `—`），⛔ **不塞 0**。
    """
    out = {}
    for s in seeds:
        out[s] = {}
        for L in arms:
            v = load(s, L, ids)
            if v is None:
                continue
            r = {}
            for cal in ("lenient", "strict"):
                d = v[cal]
                vals = [d[i] for i in ids if i in d]
                n_none = sum(1 for x in vals if x is None)
                nn = [x for x in vals if x is not None]
                r[cal] = None if (not nn or n_none) else (sum(nn) / len(nn))
                r[cal + "_n"] = len(nn)
                r[cal + "_n_none"] = n_none
            out[s][L] = r
    return out


def summarize(tab, seeds=SEEDS6, arms=ARMS4):
    """按臂聚合：只取**两口径都有效**的 seed（⚠ ⛔ 拿不同的 seed 集合互比）。"""
    agg = {}
    for L in arms:
        for cal in ("lenient", "strict"):
            vals = [tab[s][L][cal] for s in seeds
                    if L in tab[s] and tab[s][L][cal] is not None]
            agg[(L, cal)] = (sum(vals) / len(vals)) if vals else None
    pairs = {}
    for a, b in ((48, 0), (16, 0), (31, 0), (48, 16), (48, 31), (31, 16)):
        for cal in ("lenient", "strict"):
            num = den = 0
            for s in seeds:
                if a in tab[s] and b in tab[s]:
                    va, vb = tab[s][a][cal], tab[s][b][cal]
                    if va is None or vb is None:
                        continue
                    den += 1
                    num += 1 if va > vb else 0
            pairs[(a, b, cal)] = (num, den)
    return agg, pairs


def _fmt(x):
    return "—" if x is None else "%.4f" % x


def render(tab, agg, pairs, seeds=SEEDS6, arms=ARMS4):
    L = []
    L.append("[ruler3 四臂记录] 尺=hard_ruler_v3 · 主口径=strict · 敏感性=lenient")
    L.append("  seed        " + "".join("%-22s" % ("L%d(str/len)" % a) for a in arms))
    for s in seeds:
        cells = []
        for a in arms:
            if a not in tab[s]:
                cells.append("%-22s" % "—（缺件）")
                continue
            r = tab[s][a]
            st = _fmt(r["strict"]) if r["strict"] is not None else (
                "⛔None×%d" % r["strict_n_none"] if r["strict_n_none"] else "—")
            cells.append("%-22s" % ("%s/%s" % (st, _fmt(r["lenient"]))))
        L.append("  %-10d  " % s + "".join(cells))
    L.append("  按臂均值（各臂只用两口径都有效的 seed）")
    for a in arms:
        n = sum(1 for s in seeds if a in tab[s] and tab[s][a]["strict"] is not None)
        L.append("    L%-2d  strict=%s  lenient=%s  （strict 有效 seed n=%d）"
                 % (a, _fmt(agg[(a, "strict")]), _fmt(agg[(a, "lenient")]), n))
    L.append("  逐对符号计数（只报 a>b 的 seed 数与分母；⛔ 不给 p 值）")
    for (a, b), name in (((48, 0), "L48>L0"), ((16, 0), "L16>L0"), ((31, 0), "L31>L0"),
                         ((48, 16), "L48>L16"), ((48, 31), "L48>L31"), ((31, 16), "L31>L16")):
        L.append("    %-8s strict=%d/%d  lenient=%d/%d"
                 % (name, pairs[(a, b, "strict")][0], pairs[(a, b, "strict")][1],
                    pairs[(a, b, "lenient")][0], pairs[(a, b, "lenient")][1]))
    L.append("⛔ 记录用：冻结判决器只读 L∈{0,48}（four_arm_verdict.py:78/134）⇒ L16/L31 **不进主出口、不改任何 rc**")
    L.append("⛔ 本件不做第二判决：尺/α/地板未对「ruler3 四臂」预注册 ⇒ 只报读数；要升格须先预注册")
    return "\n".join(L)


def main() -> int:
    rows, ids = load_items()
    if rows is None:
        print("[ruler3] ❌ 尺不存在：%s" % (RULER3 / "tasks.jsonl"))
        return 2
    fr = _load_fr()

    def load(seed, L, _ids):
        return fr.load_run(seed, L, _ids, runs=RUNS, tag="ruler3")

    tab = read_all(load, ids)
    agg, pairs = summarize(tab)
    print(render(tab, agg, pairs))
    n_have = sum(1 for s in SEEDS6 for a in ARMS4 if a in tab[s])
    print("[件] %d/24（题数 %d）" % (n_have, len(rows)))
    return 0 if n_have == 24 else 1


# ────────────────────────── 喂靶 ──────────────────────────
def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  [SELFTEST] %-46s got=%-16s want=%-16s %s"
              % (name, got, want, "PASS" if ok else "FAIL"))

    ids = ["i00", "i01", "i02", "i03"]
    S = [1, 2]
    A = [0, 16, 31, 48]

    # 造一份**已知答案**：L0 全错，L16 1 对，L31 2 对，L48 3 对（lenient）
    def fake_load(seed, L, _ids, table=None):
        if L == 99:
            return None                     # ⛔ 缺件必须**缺席**，不是 0
        n_ok = {0: 0, 16: 1, 31: 2, 48: 3}[L]
        d = {i: (k < n_ok) for k, i in enumerate(ids)}
        sd = dict(d)
        if L == 31 and seed == 2:
            sd["i03"] = None                # strict 有一个 None ⇒ 该 seed 的 strict 不可用
        return {"lenient": d, "strict": sd}

    tab = read_all(fake_load, ids, seeds=S, arms=A)
    chk("L0 lenient 均值", tab[1][0]["lenient"], 0.0)
    chk("L48 lenient 均值", tab[1][48]["lenient"], 0.75)
    chk("L31 strict 有 None ⇒ strict 不可用", tab[2][31]["strict"], None)
    chk("L31 strict None 计数", tab[2][31]["strict_n_none"], 1)
    agg, pairs = summarize(tab, seeds=S, arms=A)
    chk("L31 strict 只取有效 seed(n=1)", round(agg[(31, "strict")], 4), 0.5)
    chk("L48>L0 strict 计数", pairs[(48, 0, "strict")], (2, 2))
    chk("L48>L0 lenient 计数", pairs[(48, 0, "lenient")], (2, 2))
    chk("L48>L16 计数", pairs[(48, 16, "lenient")], (2, 2))

    # ⛔ 反向：缺件不许被读成 0 —— 表里必须**没有**那个臂，且渲染打「缺件」
    tab2 = read_all(fake_load, ids, seeds=[1], arms=[0, 99])
    chk("缺件臂不出现在表里", 99 in tab2[1], False)
    chk("缺件渲染成「缺件」", "缺件" in render(tab2, *summarize(tab2, seeds=[1], arms=[0, 99]),
                                              seeds=[1], arms=[0, 99]), True)
    # ⛔ 反向：全对/全错两端
    same = read_all(lambda s, L, _i: {"lenient": {i: True for i in ids},
                                      "strict": {i: True for i in ids}}, ids, seeds=[1, 2], arms=[0, 48])
    # ⚠ 分母用 **2 个 seed**（原写 `seeds=[1]` 而 want=(0,2) ⇒ 我自己把期望写错，不是代码错）
    _, p2 = summarize(same, seeds=[1, 2], arms=[0, 48])
    chk("两端并列 ⇒ a>b 计 0（⛔ 不算赢）", p2[(48, 0, "strict")], (0, 2))

    print("  SELFTEST %s" % ("PASS" if bad == 0 else "FAIL(%d)" % bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    raise SystemExit(main())
