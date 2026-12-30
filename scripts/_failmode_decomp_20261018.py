# -*- coding: utf-8 -*-
"""**失败模式分解** —— 两个评测产物逐题对比时，除了 Δ，还要看「错法」有没有换过。

动机（GOAL ① 「本应该是对的，却导致失败」· 2026-10-18 实测）：
    `s20261015_ruler1_arms_L0` 218/224 vs `_L16` 216/224 ⇒ **Δ = −2**。
    只看 Δ 会读成「L16 更差」。逐题看 `why` 才发现：
        · 工具错 **5 → 3**（真的变好 2 格）
        · `tool` 非字符串 **0 → 4**（**新出现**的失败模式）
        · 标签不在允许集 **1 → 1**
    ⇒ **−2 = (−2 修好) + (+4 新错法)**，两件事相互抵消。
    ⚠ 在 ±2~5 题这个量级上，**聚合 Δ 会被「错法互换」主导** ⇒ 只报 Δ 等于没报。

用法：
    python -X utf8 scripts/_failmode_decomp_20261018.py \
        --a logs/tmp/_mc4/_ruler_runs/s20261015_ruler1_arms_L0.json \
        --b logs/tmp/_mc4/_ruler_runs/s20261015_ruler1_arms_L16.json
    python -X utf8 scripts/_failmode_decomp_20261018.py --selftest

⛔ 只读盘；⛔ 不改任何产物；⛔ 不占 GPU。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import Counter

REPO = pathlib.Path(__file__).resolve().parents[1]


def mode(why: str) -> str:
    """把自由文本 `why` 归到**错法类**（判据 = 该文本的**领起词**，⛔ 不靠全文包含）。

    ⚠ 类名故意与 `evals/run.py::SCORERS` 的分支一一对应（判据从生产者读）：
      `response 里没有字符串 tool` ⇒ tool 非字符串（JSON 对象里没有/为 null）
      `工具错:`                   ⇒ 选了别的工具
      `参数不匹配` / `缺必填参数` ⇒ 工具对、参数错
      `标签不在允许集内`          ⇒ classify 的标签口径
      `不是 JSON 对象`            ⇒ 回复压根不是 JSON 对象（引擎在调用 scorer **之前**就判掉）
      `工具与参数都对` / `标签对` ⇒ 对
    """
    w = (why or "").strip()
    if w.startswith("response 里没有字符串 tool"):
        return "A_tool非字符串"
    if w.startswith("工具错"):
        return "B_工具错"
    if w.startswith("参数不匹配") or w.startswith("缺必填参数") or "参数" in w[:8]:
        return "C_参数错"
    if w.startswith("标签不在允许集内"):
        return "D_标签口径"
    if w.startswith("不是 JSON 对象"):
        return "E_非JSON"
    if w.startswith("工具与参数都对") or w.startswith("标签对") or w.startswith("未调用工具（符合"):
        return "OK"
    return "Z_其他"


def load(path: pathlib.Path) -> dict[str, dict]:
    d = json.loads(path.read_text(encoding="utf-8"))
    rows = (d.get("detailed") or {}).get("R_nf4") or d.get("rows") or []
    if not rows:
        raise SystemExit(f"⛔ {path} 里没有 R_nf4/rows")
    return {r["id"]: r for r in rows}


def decompose(a: dict[str, dict], b: dict[str, dict]) -> dict:
    ids = sorted(set(a) & set(b))
    if not ids:
        raise SystemExit("⛔ 交集为空")
    ma = {i: ("OK" if a[i]["ok"] else mode(a[i].get("why", ""))) for i in ids}
    mb = {i: ("OK" if b[i]["ok"] else mode(b[i].get("why", ""))) for i in ids}
    trans = Counter((ma[i], mb[i]) for i in ids)
    ok_a = sum(1 for i in ids if ma[i] == "OK")
    ok_b = sum(1 for i in ids if mb[i] == "OK")
    return {"n": len(ids), "ok_a": ok_a, "ok_b": ok_b, "delta": ok_b - ok_a,
            "modes_a": Counter(ma.values()), "modes_b": Counter(mb.values()),
            "trans": trans, "ids": ids, "ma": ma, "mb": mb}


def report(title: str, r: dict) -> None:
    print(f"\n=== {title} ===")
    print(f"  n={r['n']}   A ok={r['ok_a']}   B ok={r['ok_b']}   Δ={r['delta']:+d}")
    keys = sorted(set(r["modes_a"]) | set(r["modes_b"]))
    print(f"  {'错法类':<14}{'A':>5}{'B':>6}{'Δ':>5}")
    for k in keys:
        x, y = r["modes_a"].get(k, 0), r["modes_b"].get(k, 0)
        print(f"  {k:<14}{x:>5}{y:>6}{y-x:>+5}")
    print("  --- 迁移（A→B），只列变化的：")
    for (x, y), c in sorted(r["trans"].items(), key=lambda t: -t[1]):
        if x != y:
            print(f"    {x:<14} → {y:<14} {c:3d}")
    # ⭐ 判据：Δ 是否被「错法互换」解释掉
    fixed = sum(c for (x, y), c in r["trans"].items() if x != "OK" and y == "OK")
    broke = sum(c for (x, y), c in r["trans"].items() if x == "OK" and y != "OK")
    print(f"  ⭐ 修好 {fixed} 格 / 弄坏 {broke} 格 ⇒ 净 {fixed-broke:+d}"
          f"（{'与 Δ 一致' if fixed - broke == r['delta'] else '⚠ 不一致 → 分解有 bug'}）")


def selftest() -> int:
    """准则 10：拿**已知形状**喂一遍，证明三种情形都能被分开（⛔ 不是恒绿）。"""
    ok = "工具与参数都对"
    def mk(d): return {k: {"id": k, "ok": v[0], "why": v[1]} for k, v in d.items()}
    cases = []
    # ① 纯变好：2 格从「工具错」变对 ⇒ Δ=+2，无互换
    cases.append(("纯变好", mk({"x1": (False, "工具错: 期望 ['a'] 之一 实得 'b'"), "x2": (False, "工具错: x")}),
                  mk({"x1": (True, ok), "x2": (True, ok)}), +2))
    # ② 纯变差：1 格从对变「tool 非字符串」⇒ Δ=−1
    cases.append(("纯变差", mk({"y1": (True, ok)}),
                  mk({"y1": (False, "response 里没有字符串 tool（实为 NoneType）")}), -1))
    # ③ 错法互换：修好 1 格 + 弄坏 1 格 ⇒ Δ=0，但**迁移矩阵必须看得出两件事**
    cases.append(("错法互换·Δ=0", mk({"z1": (False, "工具错: x"), "z2": (True, ok)}),
                  mk({"z1": (True, ok), "z2": (False, "response 里没有字符串 tool（实为 NoneType）")}), 0))
    # ④ 非 JSON 与 tool 非字符串必须分成两类（⛔ 不许并成一堆）
    a = mk({"w1": (False, "不是 JSON 对象: 'hello'"), "w2": (False, "response 里没有字符串 tool（实为 NoneType）")})
    b = mk({"w1": (False, "不是 JSON 对象: 'hello'"), "w2": (False, "response 里没有字符串 tool（实为 NoneType）")})
    cases.append(("两类不混", a, b, 0))
    bad = 0
    for name, a, b, want in cases:
        r = decompose(a, b)
        print(f"[selftest] {name}: Δ={r['delta']:+d} (期望 {want:+d})", end="")
        if r["delta"] != want:
            print("  ⛔ FAIL"); bad += 1
        else:
            print("  OK")
    r = decompose(a, b)
    got = {r["ma"]["w1"], r["mb"]["w2"]}
    print(f"[selftest] 分类互斥: {sorted(got)}", end="")
    if got != {"E_非JSON", "A_tool非字符串"}:
        print("  ⛔ FAIL"); bad += 1
    else:
        print("  OK")
    if bad:
        print(f"⛔ SELFTEST FAIL ({bad})")
        return 1
    print("SELFTEST PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a")
    ap.add_argument("--b")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.a and a.b):
        ap.error("需要 --a 与 --b（或 --selftest）")
    pa, pb = pathlib.Path(a.a), pathlib.Path(a.b)
    A, B = load(pa), load(pb)
    r = decompose(A, B)
    report(f"{pa.name}  →  {pb.name}", r)
    if a.out:
        keep = {k: v for k, v in r.items() if k not in ("ids", "ma", "mb")}
        keep["trans"] = [{"a": x, "b": y, "n": c} for (x, y), c in r["trans"].items()]
        keep["modes_a"] = dict(r["modes_a"]); keep["modes_b"] = dict(r["modes_b"])
        pathlib.Path(a.out).write_text(json.dumps(keep, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[out] {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
