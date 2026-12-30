# -*- coding: utf-8 -*-
"""S817 —— 四份红队报告里**事实级**指控的独立复算（只读盘上产物，零 GPU、零 API）。

来源（2026-11-07 03:1x–03:5x，四份独立红队）：
  rt-mech / rt-stats / rt-s813 / rt816

## 为什么这个脚本必须存在（准则 02）
两个红队对**同一件事**给出了**互相矛盾**的数：
  - rt-mech：`s212_p1_n200...json` 首键 `steps` **123/601**、`fields` 478/601
  - rt-stats：首键 `steps` **601/601**
⇒ 至少一个错。⛔ 我不接受任何一份的转述，逐条自己算。

## 复算什么（每一条都能让对应结论变红或变绿）
  A. `DISSECT-COMPUTE-FACE` §3 的 **B 行**（首键 / n_out / 首键×ok 2×2）
  B. 判分容差到底是 **0.005**（我反复写过的）还是 `_norm` 的 **1e-6**
  C. `_s815` 的行覆盖率是否被**「重复值压缩成一句」**撑起来（rt816 的攻击）
  D. §4.11「BASE 的 41 = 永远答 3 的 41」—— 计数相等还是**集合相等**
  E. §4.12「max_dd 链用『全局最高→其后最低』捷径」—— 链里到底写了什么

⛔ 本件**不改**任何冻结件、⛔ 不写裁决（裁决在文档里另做）。
"""
from __future__ import annotations

import importlib.util
import json
import math
import pathlib
import re
import statistics
import sys

REPO = pathlib.Path("C:/Users/<USER>/finagent")
MC4 = REPO / "logs/tmp/_mc4"
TRACES = MC4 / "_s318_teacher_traces.jsonl"
CORPUS_T = MC4 / "mc4_corpus_v9dose_teacher200_20261106"
FAMILY_ORDER = ("avg_close", "med_close", "max_dd", "max_drop", "up_streak")

B_FILE = MC4 / "s212_p1_n200_mc4_compute_v1.json"     # arms_v10process_n200_20261104, ok=63
A_FILE = MC4 / "s212_dose_n200_mc4_compute_v1.json"   # v9dose_n200, ok=59
BASE_FILE = MC4 / "s301_base_mc4_compute_v1.json"     # adapter null, ok=43


def fam(tid: str) -> str:
    """与评测面同一条切片规则（⛔ 不另写一个）。"""
    return "_".join(tid.rsplit("_", 2)[-2:])


def load_recs(p: pathlib.Path):
    d = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(d, dict):
        for k in ("recs", "records", "results"):
            if isinstance(d.get(k), list):
                return d[k], d.get("meta", {})
        return [], d
    return d, {}


def first_key(raw: str):
    """取输出里**第一个**顶层键名。⚠ 前缀保留 ⇒ 截断不影响这个量。"""
    if not isinstance(raw, str):
        return None
    s = raw.lstrip()
    m = re.match(r'\{\s*"([A-Za-z_][A-Za-z0-9_]*)"\s*:', s)
    return m.group(1) if m else None


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))
    return xs[i]


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


# ─────────────────────────────────────────────────────────── A
def check_A() -> None:
    print("\n" + "=" * 80)
    print("A · §3 的 B 行：首键 / n_out / 首键×ok")
    print("=" * 80)
    for tag, p in (("BASE", BASE_FILE), ("A(dose_n200)", A_FILE), ("B(v10process_n200)", B_FILE)):
        if not p.exists():
            print("%-20s ⛔ 件不存在：%s" % (tag, p.name))
            continue
        recs, meta = load_recs(p)
        if not recs:
            print("%-20s ⛔ 读不出 recs" % tag)
            continue
        ok_n = sum(1 for r in recs if r.get("ok") is True or r.get("ok") == 1)
        fk = {}
        cell = {}
        n_out = []
        tr = 0
        for r in recs:
            raw = r.get("raw") or ""
            k = first_key(raw)
            fk[k] = fk.get(k, 0) + 1
            o = bool(r.get("ok") is True or r.get("ok") == 1)
            cell[(k, o)] = cell.get((k, o), 0) + 1
            if isinstance(r.get("n_out"), (int, float)):
                n_out.append(int(r["n_out"]))
            if isinstance(raw, str) and len(raw) >= 200:
                tr += 1
        print("\n--- %s  (%s)  n=%d  ok=%d  adapter=%s" %
              (tag, p.name, len(recs), ok_n, str(meta.get("adapter"))[:46]))
        print("    首键分布：%s" % json.dumps(fk, ensure_ascii=False, sort_keys=True))
        if n_out:
            print("    n_out：p50=%d  p90=%d  max=%d  min=%d   （raw 恰 200 字符的条数=%d）"
                  % (pct(n_out, .50), pct(n_out, .90), max(n_out), min(n_out), tr))
        for k in sorted(fk, key=lambda z: -fk[z]):
            ks = sum(1 for r in recs if first_key(r.get("raw") or "") == k)
            ko = sum(1 for r in recs if first_key(r.get("raw") or "") == k
                     and (r.get("ok") is True or r.get("ok") == 1))
            print("      首键 %-10s %4d 条 → 对 %3d 条 (%.1f%%)"
                  % (str(k), ks, ko, 100.0 * ko / ks if ks else 0.0))


# ─────────────────────────────────────────────────────────── B
def _load_mod(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def check_B() -> None:
    print("\n" + "=" * 80)
    print("B · 判分容差：0.005 还是 1e-6？（`_norm` 把它格式化成 6 位小数）")
    print("=" * 80)
    sys.path.insert(0, str(REPO / "evals"))
    from run import SCORERS  # noqa: E402

    tasks = [json.loads(l) for l in
             (REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
    t = tasks[0]
    gold = dict(t["criteria"]["fields"])
    k = "answer"
    g = float(gold[k])
    print("题：%s  金标 %s=%s" % (t["id"], k, gold[k]))
    for d in (0.0, 5e-7, 1e-6, 2e-6, 1e-5, 1e-4, 1e-3, 0.005, 0.02):
        got = dict(gold)
        got[k] = repr(g + d) if d else gold[k]
        ok, why = SCORERS[t["type"]]({"fields": got}, t["criteria"])
        print("    δ=%-8s → ok=%-5s  why=%s" % (d, ok, (why or "")[:70]))
    # 全 601 道：δ=1e-6 / δ=0.005 各过多少
    for d in (5e-7, 1e-6, 0.005):
        n = 0
        for tt in tasks:
            gg = dict(tt["criteria"]["fields"])
            if "answer" not in gg:
                continue
            try:
                base = float(gg["answer"])
            except (TypeError, ValueError):
                continue
            gg["answer"] = repr(base + d)
            ok, _ = SCORERS[tt["type"]]({"fields": gg}, tt["criteria"])
            n += 1 if ok else 0
        print("    全 601 道 δ=%-8s 判 True：%d/601" % (d, n))


# ─────────────────────────────────────────────────────────── C
def closes_from_prompt(prompt: str):
    """按表头名找【收盘】列（⛔ 不按位置）—— 与 `_s815` 同一口径。"""
    lines = [l.strip() for l in prompt.splitlines() if l.strip().startswith("|")]
    if not lines:
        return []
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    try:
        ci = head.index("收盘")
    except ValueError:
        return []
    out = []
    for l in lines[2:]:
        cells = [c.strip() for c in l.strip("|").split("|")]
        if len(cells) > ci:
            out.append(cells[ci])
    return out


NUM = re.compile(r"-?\d+(?:\.\d+)?")


def ordered_cover(cl, text):
    """收盘价序列作为【有序子序列】出现在文本的数字流里，能匹配多少个。"""
    if not cl:
        return 0, 0
    toks = []
    for m in NUM.finditer(text or ""):
        try:
            toks.append(float(m.group(0)))
        except ValueError:
            pass
    vals = []
    for c in cl:
        try:
            vals.append(float(c))
        except ValueError:
            vals.append(None)
    j = 0
    hit = 0
    for v in vals:
        if v is None:
            continue
        while j < len(toks):
            if abs(toks[j] - v) <= 1e-9:
                hit += 1
                j += 1
                break
            j += 1
    return hit, len(vals)


def check_C() -> None:
    print("\n" + "=" * 80)
    print("C · `_s815` 的行覆盖率：逐字多重集 vs **有序子序列**")
    print("=" * 80)
    if not TRACES.exists():
        print("⛔ 缺 %s" % TRACES.name)
        return
    rows = [json.loads(l) for l in TRACES.read_text(encoding="utf-8").splitlines() if l.strip()]
    prompts = {json.loads(l)["id"]: json.loads(l)["prompt"]
               for l in (CORPUS_T / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines()
               if l.strip()}
    by = {}
    for r in rows:
        p = prompts.get(r["id"])
        if not p:
            continue
        cl = closes_from_prompt(p)
        if not cl:
            continue
        s = r.get("reasoning") or ""
        lit = sum(1 for v in cl if v in s)
        oh, on = ordered_cover(cl, s)
        by.setdefault(fam(r["id"]), []).append(
            (lit / len(cl), oh / on if on else 0.0, len(cl), r["id"]))
    print("%-12s %4s %12s %12s %12s" % ("族", "n", "逐字覆盖中位", "有序覆盖中位", "有序<50%条"))
    print("-" * 80)
    for f in FAMILY_ORDER:
        a = by.get(f, [])
        if not a:
            continue
        lo = [x[1] for x in a]
        print("%-12s %4d %11.1f%% %11.1f%% %12d"
              % (f, len(a), 100 * statistics.median(x[0] for x in a),
                 100 * statistics.median(lo), sum(1 for v in lo if v < 0.5)))
    allr = [x for v in by.values() for x in v]
    if allr:
        print("-" * 80)
        print("全 200 行：逐字中位 %.1f%% · 有序中位 %.1f%%"
              % (100 * statistics.median(x[0] for x in allr),
                 100 * statistics.median(x[1] for x in allr)))
        worst = sorted(allr, key=lambda z: z[1])[:6]
        print("\n有序覆盖最低的 6 条（❓是不是「一句压多行」）：")
        for lit, oh, n, tid in worst:
            print("    %-28s 表 %2d 行 · 逐字 %5.1f%% · 有序 %5.1f%%"
                  % (tid, n, 100 * lit, 100 * oh))
    # 打印被点名的那一条，原样看
    tgt = [r for r in rows if "002731" in r["id"] and "max_dd" in r["id"]]
    for r in tgt:
        print("\n--- 原样：%s 的 reasoning（前 600 字）---" % r["id"])
        print((r.get("reasoning") or "")[:600])


# ─────────────────────────────────────────────────────────── D
def check_D() -> None:
    print("\n" + "=" * 80)
    print("D · §4.11：BASE 的 41 分 = 「永远答 3」的 41 分？（计数 vs 集合）")
    print("=" * 80)
    if not BASE_FILE.exists():
        print("⛔ 缺 %s" % BASE_FILE.name)
        return
    recs, _ = load_recs(BASE_FILE)
    tasks = [json.loads(l) for l in
             (REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
    gold = {t["id"]: str(t["criteria"]["fields"].get("answer")) for t in tasks}
    us = [r for r in recs if "up_streak" in r.get("id", "")]
    print("up_streak 条数：%d" % len(us))

    def pred(r):
        raw = r.get("raw") or ""
        m = re.search(r'"answer"\s*:\s*"?(-?\d+(?:\.\d+)?)', raw)
        return m.group(1) if m else None

    ok_all = [r for r in us if r.get("ok") is True or r.get("ok") == 1]
    print("BASE up_streak 对：%d" % len(ok_all))
    # 「永远答 3」= 在每道上都答 3
    g3 = [r for r in us if gold.get(r["id"]) == "3"]
    print("金标=3 的题：%d 道；其中 BASE 答对：%d" % (len(g3), sum(1 for r in g3 if r.get("ok") is True or r.get("ok") == 1)))
    ok_ids = {r["id"] for r in ok_all}
    const3_ids = {r["id"] for r in g3}
    print("⇒ 集合相等？ %s   （|对|=%d, |金标=3|=%d, 交=%d）"
          % (ok_ids == const3_ids, len(ok_ids), len(const3_ids), len(ok_ids & const3_ids)))
    print("   「对」里金标≠3 的：%d 道 %s"
          % (len(ok_ids - const3_ids), sorted(ok_ids - const3_ids)[:4]))
    print("   金标=3 却被答错的：%d 道 %s"
          % (len(const3_ids - ok_ids), sorted(const3_ids - ok_ids)[:4]))
    # 2×2 McNemar：BASE vs 常数3
    b = c = 0
    for r in us:
        base_ok = bool(r.get("ok") is True or r.get("ok") == 1)
        c3_ok = (gold.get(r["id"]) == "3")
        if base_ok and not c3_ok:
            b += 1
        elif c3_ok and not base_ok:
            c += 1
    print("   配对 2×2：BASE独对=%d · 常数3独对=%d · McNemar 精确 p=%.4f" % (b, c, mcnemar_exact(b, c)))
    gd = {}
    for r in us:
        gd[gold.get(r["id"])] = gd.get(gold.get(r["id"]), 0) + 1
    print("   金标分布：%s" % json.dumps(gd, ensure_ascii=False, sort_keys=True))


# ─────────────────────────────────────────────────────────── E
def check_E() -> None:
    print("\n" + "=" * 80)
    print("E · §4.12：max_dd 的链到底用了「全局最高→其后最低」还是「每个峰」")
    print("=" * 80)
    if not TRACES.exists():
        print("⛔ 缺 traces")
        return
    rows = [json.loads(l) for l in TRACES.read_text(encoding="utf-8").splitlines() if l.strip()]
    dd = [r for r in rows if fam(r["id"]) == "max_dd"]
    print("max_dd 链：%d 条" % len(dd))
    pats = {
        "global high": r"(?i)global\s+(max|high|peak)",
        "highest close": r"(?i)highest\s+close",
        "each peak": r"(?i)each\s+peak",
        "running peak": r"(?i)running\s+peak",
        "subsequent low": r"(?i)subsequent\s+(low|lowest)",
        "from.*to.*%": r"\d",
    }
    for name, pat in pats.items():
        if name == "from.*to.*%":
            continue
        n = sum(1 for r in dd if re.search(pat, r.get("reasoning") or ""))
        print("    %-16s 命中 %d / %d" % (name, n, len(dd)))
    tgt = [r for r in dd if "300113" in r["id"]]
    for r in tgt:
        print("\n--- 原样：%s 老师链（前 900 字）---" % r["id"])
        print((r.get("reasoning") or "")[:900])


def main() -> int:
    for fn in (check_A, check_B, check_C, check_D, check_E):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            print("\n⛔ %s 崩了：%r" % (fn.__name__, e))
    print("\n" + "=" * 80)
    print("⚠ 本件只给数；裁决在 `DISSECT-COMPUTE-FACE-20261107.md` 的订正节里另做。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
