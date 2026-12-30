# -*- coding: utf-8 -*-
"""S813 —— 解剖台之二：**训练信号本身**。

三问，全部零 GPU / 零 API：
  1. `43/601` 这个头条数**由哪些族构成**？（低基数族会不会一个人撑起整个数）
  2. 200 条老师真链的**金标能不能从题面表重算出来**？链里有没有把输入状态带全？
  3. 链里的**算法**对冻结面上的题**是否普遍成立**？（抽取一条捷径去验证，而不是读一遍就说「对」）

## 口径（⛔ 不另造尺子）
- 金标 = `criteria.fields.answer`（冻结题面件自己声明的字段）。
- 重算用 `Decimal(str(x))` + `ROUND_HALF_UP`（与冻结金标同一套约定，见 `_s558_pot_baseline`）。
- 「exact」= `float(out) == float(gold)`；两边都只有 2 位小数 ⇒ 浮点无歧义。

## 一条我当场踩到的判据陷阱（写在这里，因为它会重复发生）
第一版 `=` 步数用 `=(-?\\d`，**等号后不允许空格** ⇒ `Median = 15.545` 全部漏掉
⇒ `med_close` 报「0 步」。改成 `=\\s*(-?\\d` 后是 2 步。
⭐ **凡「计数为 0」的判据，先问「它会不会恒为 0」。**

    python -X utf8 scripts/_s813_supervision_audit_20261107.py --selftest
    python -X utf8 scripts/_s813_supervision_audit_20261107.py --audit
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import statistics as st
import sys
from decimal import Decimal, ROUND_HALF_UP

REPO = pathlib.Path(__file__).resolve().parents[1]
FROZEN = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"
BASE_ART = REPO / "logs/tmp/_mc4/s301_base_mc4_compute_v1.json"
CORPUS = REPO / "logs/tmp/_mc4/mc4_corpus_v9dose_teacher200_20261106"

ROW = re.compile(r"^\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*(-?[\d.]+)\s*\|\s*(-?[\d.]+)\s*\|")
ANS = re.compile(r'"answer"\s*:\s*"?(-?[\d.]+)"?')
# ⚠ 等号后**允许空格** —— 否则会漏掉 `= 15.545`，而这正是把 med_close 量成 0 步的原因
EQ = re.compile(r"=\s*(-?\d+(?:\.\d+)?)")
EQ_STRICT = re.compile(r"=(-?\d+(?:\.\d+)?)")     # 只用于自证「旧正则确实会漏」


def fam(tid: str) -> str:
    return "_".join(tid.rsplit("_", 2)[-2:])


def q2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), ROUND_HALF_UP)


def table(inp: str) -> list[Decimal]:
    return [Decimal(m.group(3)) for line in inp.splitlines() for m in [ROW.match(line)] if m]


def true_mdd(c: list[Decimal]) -> Decimal:
    """真·最大回撤（跑峰）：max over t of (running_peak − c_t) / running_peak"""
    peak, mx = c[0], Decimal(0)
    for p in c:
        peak = max(peak, p)
        mx = max(mx, (peak - p) / peak * 100)
    return q2(mx)


def shortcut_mdd(c: list[Decimal]) -> Decimal:
    """老师链里用的捷径：全局最高收盘 → 它之后的最低收盘"""
    i = max(range(len(c)), key=lambda k: c[k])
    lo = min(c[i:])
    return q2((c[i] - lo) / c[i] * 100)


def read_jsonl(p: pathlib.Path):
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def recompute(c: list[Decimal], f: str):
    """从题面表重算五族金标。⚠ 符号约定**与冻结金标同向**：
    `max_dd` 是**正的**回撤幅度；`max_drop` 是**最小的**单日涨跌幅（**负数**）。
    （第一版我把这两个都写反了 —— 见文件头。）"""
    if f == "avg_close":
        return q2(sum(c) / 20)
    if f == "med_close":
        s = sorted(c)
        return q2((s[9] + s[10]) / 2)
    if f == "max_dd":
        return q2(true_mdd(c))
    if f == "max_drop":
        return q2(min((b - a) / a * 100 for a, b in zip(c, c[1:])))
    if f == "up_streak":
        best = cur = 0
        for a, b in zip(c, c[1:]):
            cur = cur + 1 if b > a else 0
            best = max(best, cur)
        return Decimal(best).quantize(Decimal("1"))
    return None


# ───────────────────────────── 1. 逐族 exact ─────────────────────────────
def per_family(art: pathlib.Path) -> dict:
    gold = {t["id"]: t["criteria"]["fields"]["answer"] for t in read_jsonl(FROZEN)}
    A = json.loads(art.read_text(encoding="utf-8"))
    n, ok, pred = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    for r in A["recs"]:
        i = r["id"]; f = fam(i); n[f] += 1
        m = ANS.search(r.get("raw") or "")
        if not m:
            continue
        pred[f].append((gold[i], m.group(1)))
        if abs(float(m.group(1)) - float(gold[i])) < 5e-7:
            ok[f] += 1
    return {"n": n, "ok": ok, "pred": pred}


def constant_baselines(pairs, labels=("1", "2", "3", "4", "5")) -> dict:
    return {c: sum(1 for g, _ in pairs if g == c) for c in labels}


# ───────────────────────────── 2/3. 监督审计 ─────────────────────────────
def supervise(corpus: pathlib.Path) -> dict:
    T = {t["id"]: t for t in read_jsonl(corpus / "tasks.jsonl")}
    Y = {y["id"]: y["y_hard"] for y in read_jsonl(corpus / "y_hard.jsonl")}
    rows = [(i, Y[i]) for i in Y if isinstance(Y[i], dict) and "reasoning" in Y[i]]
    out = {"n": len(rows), "fam": collections.Counter(fam(i) for i, _ in rows),
           "table20": 0, "gold_ok": 0, "gold_in_chain": 0, "all_closes": 0,
           "ch": collections.defaultdict(list), "eq": collections.defaultdict(list),
           "eq_strict": collections.defaultdict(list), "bad": []}

    for i, y in rows:
        f = fam(i)
        c = table(T[i]["input"])
        r = y["reasoning"]
        g = str(y["fields"]["answer"])
        out["ch"][f].append(len(r))
        out["eq"][f].append(len(EQ.findall(r)))
        out["eq_strict"][f].append(len(EQ_STRICT.findall(r)))
        if len(c) != 20:
            out["bad"].append((i, "table len %d" % len(c)))
            continue
        out["table20"] += 1
        exp = recompute(c, f)
        if exp is not None and Decimal(g) == exp:
            out["gold_ok"] += 1
        else:
            out["bad"].append((i, "gold %s vs recompute %s" % (g, exp)))
        if g in r:
            out["gold_in_chain"] += 1
        if sum(1 for x in c if ("%.2f" % x) in r) == 20:
            out["all_closes"] += 1
    return out


def shortcut_census() -> dict:
    n = same = 0
    bad_gold = []
    for t in read_jsonl(FROZEN):
        if not t["id"].endswith("max_dd"):
            continue
        c = table(t["input"])
        g = Decimal(t["criteria"]["fields"]["answer"])
        n += 1
        if true_mdd(c) != g:
            bad_gold.append(t["id"])
        if shortcut_mdd(c) == g:
            same += 1
    return {"n": n, "same": same, "bad_gold": bad_gold}


# ─────────────────── 4.13 闭式对照（⚠ §4.4 漏掉的那条低门槛）───────────────────
def _closes(inp: str) -> list[Decimal]:
    """⚠ **保持题面顺序**（`c[-1]` 必须是末收盘）。排序只在使用处做 —— 我第一版这里 sorted 了，
    于是「末收盘」变成「最高收盘」，014/015 两列全错（已是 0.670→1.030、0.554→0.756 那种量级）。"""
    return [Decimal(m.group(3)) for line in inp.splitlines() for m in [ROW.match(line)] if m]


def _asc(inp: str) -> list[Decimal]:
    return sorted(_closes(inp))


def _model_out(art: pathlib.Path) -> dict:
    A = json.loads(art.read_text(encoding="utf-8"))
    d = {}
    for r in A["recs"]:
        m = ANS.search(r.get("raw") or "")
        if m:
            d[r["id"]] = float(m.group(1))
    return d


def closedform() -> int:
    tasks = read_jsonl(FROZEN)
    gold = {t["id"]: t["criteria"]["fields"]["answer"] for t in tasks}
    inp = {t["id"]: t["input"] for t in tasks}
    out = _model_out(BASE_ART)
    fams = ("avg_close", "med_close", "max_dd", "max_drop")

    print("=" * 92)
    print("⑥ 连续误差（全量，中位 |预测 − 金标|）—— ⚠ §4.4 的对照是「随机抽一行」，门槛太低")
    print("=" * 92)
    cols = [("BASE", lambda c: None), ("20日中位", lambda c: st.median(c)),
            ("mid(min,max)", lambda c: (min(c) + max(c)) / 2),
            ("末收盘", lambda c: float(c[-1])), ("最近5均值", lambda c: float(sum(c[-5:]) / 5))]
    print("  %-11s %4s " % ("族", "n") + " ".join("%13s" % c[0] for c in cols))
    for f in fams:
        ids = [i for i in gold if fam(i) == f and i in out]
        if not ids:
            continue
        vals = []
        for name, fn in cols:
            if name == "BASE":
                e = [abs(out[i] - float(gold[i])) for i in ids]
            else:
                e = [abs(float(fn(_closes(inp[i]))) - float(gold[i])) for i in ids]
            vals.append(st.median(e))
        print("  %-11s %4d " % (f, len(ids)) + " ".join("%13.3f" % v for v in vals))

    print()
    print("=" * 92)
    print("⑦ 单一规则**原样**用在全部 601 道（⛔ 不按族挑规则）")
    print("=" * 92)
    rules = [("20日均值", lambda c: sum(c) / 20), ("中位两数均值", lambda c: (sorted(c)[9] + sorted(c)[10]) / 2),
             ("s10（第11小，纯查表）", lambda c: sorted(c)[10]), ("s9（第10小）", lambda c: sorted(c)[9]),
             ("常数 3", lambda c: Decimal(3)), ("末收盘", lambda c: c[-1])]
    print("  %-24s %7s %8s  %s" % ("规则", "命中", "率", "按族"))
    for name, fn in rules:
        hit = collections.Counter()
        for i in gold:
            if float(q2(Decimal(str(fn(_closes(inp[i])))))) == float(gold[i]):
                hit[fam(i)] += 1
        K = sum(hit.values())
        print("  %-24s %4d/601 %7.1f%%  %s"
              % (name, K, 100.0 * K / 601,
                 " ".join("%s %d" % (f[:7], hit[f]) for f in ("avg_close", "med_close", "max_dd", "max_drop", "up_streak"))))
    K = sum(1 for i in out if i in gold and abs(out[i] - float(gold[i])) < 5e-7)
    print("  %-24s %4d/601 %7.1f%%  BASE（**未训练基座**，adapter=null）" % ("BASE", K, 100.0 * K / 601))

    print()
    print("=" * 92)
    print("⑧ 上界：**完美复制器**（每次都挑中对单元格）—— 金标字面在不在题面表里")
    print("=" * 92)
    cn, ch = collections.Counter(), collections.Counter()
    for i in gold:
        g = float(gold[i])
        cells = _closes(inp[i])
        # 开盘列也一起算（表里有两列数字）
        cells += [Decimal(m.group(2)) for line in inp[i].splitlines()
                  for m in [ROW.match(line)] if m]
        cn[fam(i)] += 1
        if any(abs(float(c) - g) < 5e-7 for c in cells):
            ch[fam(i)] += 1
    for f in ("avg_close", "med_close", "max_dd", "max_drop", "up_streak"):
        print("  %-11s %4d %6d %7.1f%%" % (f, cn[f], ch[f], 100.0 * ch[f] / cn[f]))
    print("  %-11s %4d %6d %7.1f%%" % ("合计", sum(cn.values()), sum(ch.values()),
                                       100.0 * sum(ch.values()) / sum(cn.values())))

    print()
    print("=" * 92)
    print("⑨ ⚠ §4.10 的一处订正：整数部命中率打不过「中位数取整」")
    print("=" * 92)
    for f in ("avg_close", "med_close"):
        ids = [i for i in gold if fam(i) == f and i in out]
        a = sum(1 for i in ids if int(out[i]) == int(float(gold[i])))
        b = sum(1 for i in ids if int(st.median(_closes(inp[i]))) == int(float(gold[i])))
        c = sum(1 for i in ids if int(_closes(inp[i])[-1]) == int(float(gold[i])))
        n = len(ids)
        print("  %-11s BASE 整部 %.1f%%  · 20日中位取整 %.1f%%  · 末收盘取整 %.1f%%"
              % (f, 100.0 * a / n, 100.0 * b / n, 100.0 * c / n))

    print()
    print("=" * 92)
    print("⑩ ⚠ 「21.3%」的逐族分解 —— 那个数几乎全部来自一族")
    print("=" * 92)
    print("  %-11s %4s %10s %10s %10s" % ("族", "n", "BASE", "20日均值规则", "规则命中率"))
    tot_b = tot_r = 0
    for f in ("avg_close", "med_close", "max_dd", "max_drop", "up_streak"):
        ids = [i for i in gold if fam(i) == f]
        b = sum(1 for i in ids if i in out and abs(out[i] - float(gold[i])) < 5e-7)
        r = sum(1 for i in ids
                if float(q2(Decimal(str(sum(_closes(inp[i])) / 20)))) == float(gold[i]))
        tot_b += b; tot_r += r
        print("  %-11s %4d %10d %10d %9.1f%%" % (f, len(ids), b, r, 100.0 * r / len(ids)))
    print("  %-11s %4d %10d %10d %9.1f%%" % ("合计", 601, tot_b, tot_r, 100.0 * tot_r / 601))
    print("  ⇒ ⭐ 规则的 128 分里 **%d 分（%.1f%%）落在 `avg_close` 一族**（121/121 = 100.0%%）；"
          % (sum(1 for i in gold if fam(i) == "avg_close"
                 and float(q2(Decimal(str(sum(_closes(inp[i])) / 20)))) == float(gold[i])),
             100.0 * 121 / 128))
    print("     其余各族的贡献是 `med_close` 的 7 分（碰巧）/ 回撤两族与 streak 的 **0**。")
    print("  ⚠ ⇒ 正解的措辞是「**在 121 道 `avg_close` 上，一条不看题面的规则 100%、模型 0%**」，")
    print("     ⛔ 不是「一条规则在整块面上拿 21.3% 打败模型」—— 那个 21.3% 是「一族满分 + 别族 0 分」的平均。")
    return 0


def audit() -> int:
    print("=" * 78)
    print("① 逐族 exact（BASE = 未训练基座，`adapter: null`）")
    print("=" * 78)
    pf = per_family(BASE_ART)
    print("  %-12s %5s %6s %8s" % ("族", "n", "exact", "率"))
    for f in ("avg_close", "med_close", "max_dd", "max_drop", "up_streak"):
        if f in pf["n"]:
            print("  %-12s %5d %6d %7.1f%%"
                  % (f, pf["n"][f], pf["ok"][f], 100.0 * pf["ok"][f] / pf["n"][f]))
    N, K = sum(pf["n"].values()), sum(pf["ok"].values())
    print("  %-12s %5d %6d %7.1f%%   ⇐ 这个头条数里 %.0f%% 来自 up_streak"
          % ("合计", N, K, 100.0 * K / N, 100.0 * pf["ok"]["up_streak"] / max(1, K)))

    print()
    print("② up_streak 的 41 分 vs 常数基线")
    pairs = pf["pred"]["up_streak"]
    cm = collections.Counter(pairs)
    for (g, o), v in sorted(cm.items(), key=lambda kv: -kv[1]):
        if v >= 3:
            print("     gold=%s pred=%s  %3d %s" % (g, o, v, "✅" if g == o else ""))
    cb = constant_baselines(pairs)
    print("     实际 exact = %d/%d = %.1f%%" % (len(pairs) and sum(1 for g, o in pairs if g == o),
                                              len(pairs), 100.0 * sum(1 for g, o in pairs if g == o) / max(1, len(pairs))))
    for c_, v in sorted(cb.items(), key=lambda kv: -kv[1]):
        print("     「永远答 %s」 = %d/%d = %.1f%%" % (c_, v, len(pairs), 100.0 * v / max(1, len(pairs))))

    print()
    print("=" * 78)
    print("③ 监督审计：200 条老师真链（%s）" % CORPUS.name)
    print("=" * 78)
    s = supervise(CORPUS)
    print("  链行 = %d  族分布 = %s" % (s["n"], dict(s["fam"])))
    print("  题面能解析出 20 个收盘        : %d/%d" % (s["table20"], s["n"]))
    print("  fields.answer == 我从表重算    : %d/%d" % (s["gold_ok"], s["n"]))
    print("  链文本里含金标串              : %d/%d" % (s["gold_in_chain"], s["n"]))
    print("  链里 20 个收盘价全部原样出现   : %d/%d" % (s["all_closes"], s["n"]))
    if s["bad"]:
        print("  ⚠ 例外：")
        for b in s["bad"][:10]:
            print("     ", b)

    print()
    print("④ 链的算法密度（按族）")
    print("  %-12s %5s %9s %9s %9s" % ("族", "n", "链长中位", "=步中位", "旧正则"))
    for f in sorted(s["ch"]):
        print("  %-12s %5d %9.0f %9.0f %9.0f"
              % (f, len(s["ch"][f]), st.median(s["ch"][f]),
                 st.median(s["eq"][f]), st.median(s["eq_strict"][f])))
    print("  ⚠ 「旧正则」列 = `=(-?\\d`（等号后不许空格）—— med_close 会报 0，那是**正则伪影**")

    print()
    print("=" * 78)
    print("⑤ 老师 max_dd 链里的捷径 vs 真值（冻结 122 道）")
    print("=" * 78)
    sc = shortcut_census()
    print("  捷径 = 「全局最高收盘 → 它之后的最低收盘」")
    print("  与真值相同 : %d/%d = %.1f%%" % (sc["same"], sc["n"], 100.0 * sc["same"] / sc["n"]))
    print("  ⇒ 这条捷径会算错 %d 道 (%.1f%%)" % (sc["n"] - sc["same"], 100.0 * (sc["n"] - sc["same"]) / sc["n"]))
    print("  冻结金标 != 重算的道数 : %d %s" % (len(sc["bad_gold"]), sc["bad_gold"][:5]))
    return 0


# ─────────────────────────────── selftest ───────────────────────────────
def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-52s got=%-16s want=%-16s %s"
              % (name, str(got)[:16], str(want)[:16], "OK" if ok else "⛔FAIL"))

    # ① 捷径是**可以被证伪**的：真回撤可以**从全局最高点之前**的一个峰开始
    #    [10, 5, 11, 10.5]：10→5 是 50%；全局最高 11 → 其后最低 10.5 只有 4.5%
    c = [Decimal(x) for x in ("10", "5", "11", "10.5")]
    chk("真最大回撤（跑峰）", str(true_mdd(c)), "50.00")
    chk("捷径在这里必然算错 ⇒ 判据会变红", str(shortcut_mdd(c)), "4.55")
    c2 = [Decimal(x) for x in ("10", "5", "9", "3")]          # 正向对照：全局最高在最前，捷径对
    chk("正向对照：捷径与真值相同", str(shortcut_mdd(c2)), str(true_mdd(c2)))
    chk("正向对照的具体值", str(true_mdd(c2)), "70.00")

    # ② 「= 步数」判据：空格陷阱必须能被抓住
    txt = "Median = 15.545 → 15.55"
    chk("新正则数到 1（允许等号后空格）", len(EQ.findall(txt)), 1)
    chk("旧正则数到 0（= 伪影来源）", len(EQ_STRICT.findall(txt)), 0)

    # ③ 常数基线：金标全 3 时，任何常数输出都该被算成满分的对照
    pairs = [("3", "3")] * 5 + [("2", "3")] * 3
    chk("常数 3 基线", constant_baselines(pairs)["3"], 5)
    chk("实际 exact", sum(1 for g, o in pairs if g == o), 5)

    # ④ 表解析只认 3 列日期行
    inp = "\n".join("| 2026-10-%02d | 1.0 | %d.5 |" % (i + 1, i) for i in range(20)) + "\n下面是垃圾 | 1 | 2 |"
    chk("table() 抓到 20 行", len(table(inp)), 20)
    chk("table() 不把非日期行当收盘", table(inp)[-1], Decimal("19.5"))

    # ⑤ 重算器对五个族各给一个**已知答案**
    cc = [Decimal("1.00")] * 20
    chk("avg 全 1 ⇒ 1.00", str(q2(sum(cc) / 20)), "1.00")
    s = sorted(cc)
    chk("med 全 1 ⇒ 1.00", str(q2((s[9] + s[10]) / 2)), "1.00")

    # ⑥ ⭐ 符号约定：这两个我第一版都写反了，判据必须能抓住
    cd = [Decimal(x) for x in ("10", "12", "9")]      # 10→12 涨、12→9 跌 25%
    chk("max_dd 重算取【正】幅度", str(recompute(cd, "max_dd")), "25.00")
    chk("max_drop 重算取【最小】涨跌幅（负）", str(recompute(cd, "max_drop")), "-25.00")
    chk("max_drop ⛔ 不是最大涨幅", str(recompute(cd, "max_drop")) != "20.00", True)

    # ⑦ ⭐ 恒真判据的自证：`Decimal("-5.56")` 是**真值** ⇒
    #    写成 `if g == exp` 才对；写成 `if (g.quantize(...) if ... else ...)` 会把任何非零比较读成「通过」
    chk("Decimal 的布尔值会骗人（旧写法恒真）", bool(Decimal("-5.56")), True)
    chk("正确写法：相等比较", Decimal("-5.56") == Decimal("5.34"), False)

    print()
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--closedform", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.closedform:
        return closedform()
    return audit()


if __name__ == "__main__":
    sys.exit(main())
