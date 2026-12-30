# -*- coding: utf-8 -*-
"""开卷面汇总：学生（闭/开/错）vs 老师（自有数据 / 同证据 / 深度），按类分解。

判分口径与 _mc4_openbook_eval 同一把尺子（此处复刻，⛔ 不改口径）：
ok = 0.5%；strict = 题面「保留N位」的精确四舍五入；字符串金标 = 子串。
"""
from __future__ import annotations

import collections
import json
import pathlib
import re

TMP = pathlib.Path("logs/tmp/_mc4")


def match(ans: str, gold, question: str = "") -> tuple[bool, bool]:
    if ans is None or gold is None:
        return False, False
    if isinstance(gold, str):
        hit = str(gold) in ans
        return hit, hit
    try:
        gold = float(gold)
    except Exception:
        return False, False
    tol = max(0.005, 0.005 * abs(gold))
    m = re.search(r"保留(\d)位", question or "")
    ok = ok_s = False
    for x in re.findall(r"-?\d+(?:\.\d+)?", ans or ""):
        if re.fullmatch(r"\d{6}", x):
            continue
        v = float(x)
        if abs(v - gold) <= tol:
            ok = True
        if m and round(v, int(m.group(1))) == round(gold, int(m.group(1))):
            ok_s = True
    return ok, (ok_s if m else ok)


def abs_ok(ans: str, gold) -> bool:
    """「两者之差」题的符号歧义：数值对、符号反 ⇒ 记 sign_flip（⛔ 不算真错）。"""
    if ans is None or gold is None or isinstance(gold, str):
        return False
    try:
        g = abs(float(gold))
    except Exception:
        return False
    tol = max(0.005, 0.005 * g)
    for x in re.findall(r"-?\d+(?:\.\d+)?", ans or ""):
        if re.fullmatch(r"\d{6}", x):
            continue
        if abs(abs(float(x)) - g) <= tol:
            return True
    return False


def load(path):
    p = TMP / path
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def rate(rows, pred):
    n = len(rows)
    return round(sum(1 for r in rows if pred(r)) / n, 3) if n else None


def main() -> None:
    ev = load("_openbook_eval.jsonl")
    th = load("_openbook_teacher.jsonl")
    print("== 学生（base，开卷面）==")
    for kind in ("lookup", "multi-hop", "calc"):
        sub = [r for r in ev if r["kind"] == kind]
        if not sub:
            continue
        print(kind, "n", len(sub),
              "closed", rate(sub, lambda r: r["arms"]["closed"]["ok"]),
              "open", rate(sub, lambda r: r["arms"]["open"]["ok"]),
              "corrupt", rate(sub, lambda r: r["arms"]["corrupt"]["ok"]),
              "memorized", rate(sub, lambda r: r["arms"]["open"]["ok"] and r["arms"]["corrupt"]["ok"]))
    print("open_only", rate(ev, lambda r: r["arms"]["open"]["ok"] and not r["arms"]["closed"]["ok"]))
    # 同题不同臂的一致性（开卷对 + 错也对）
    print("all", "n", len(ev),
          "closed", rate(ev, lambda r: r["arms"]["closed"]["ok"]),
          "open", rate(ev, lambda r: r["arms"]["open"]["ok"]),
          "corrupt", rate(ev, lambda r: r["arms"]["corrupt"]["ok"]))
    # ⚠ 题面缺陷登记：calc「两者之差」未写死顺序（ROE−净利率）⇒ 符号反的答案单列
    diff_rows = [r for r in ev if r["kind"] == "calc" and "两者之差" in (r.get("question") or "")]
    if diff_rows:
        flips = [r for r in diff_rows if not r["arms"]["open"]["ok"]
                 and abs_ok(r["arms"]["open"]["gen"], r["gold"])]
        print("diff-order 歧义题（学生开卷）", "n", len(diff_rows), "sign_flip", len(flips))

    print("\n== 老师（i问财）==")
    tasks = {t["id"]: t for t in load("_openbook_tasks.jsonl")}
    by_mode = collections.defaultdict(list)
    for r in th:
        # 用存档答案重算 strict（文件内 strict 在口径修订前后不一致）
        t = tasks.get(r["id"], {})
        ok, ok_s = match(r.get("answer", ""), r["gold"], t.get("question", r.get("question", "")))
        r["ok"], r["strict"] = ok, ok_s
        by_mode[r["mode"]].append(r)
    for mode, rows in by_mode.items():
        print(mode, "n", len(rows), "ok", rate(rows, lambda r: r["ok"]),
              "strict", rate(rows, lambda r: r["strict"]),
              "by_kind", {k: rate([r for r in rows if r["kind"] == k], lambda r: r["ok"])
                          for k in ("lookup", "multi-hop", "calc")})
    # 老师侧 sign_flip（同一题面缺陷）
    tdiff = [r for r in th if r.get("kind") == "calc" and "两者之差" in (r.get("question") or "")]
    if tdiff:
        print("diff-order 歧义题（老师）", "n", len(tdiff),
              "sign_flip", sum(1 for r in tdiff if not r["ok"] and abs_ok(r.get("answer", ""), r["gold"])))
    # ROE 口径题单列（DB roe_avg vs 老师加权口径）
    roe = [r for r in th if r.get("kind") == "lookup" and "ROE" in (r.get("question") or "")]
    if roe:
        print("ROE-lookup（口径敏感，单列）", "n", len(roe),
              "ok", rate(roe, lambda r: r["ok"]))
        for r in roe:
            print("   ", r["id"], "gold", r["gold"], "|", r["answer"][:70].replace("\n", " "))


if __name__ == "__main__":
    raise SystemExit(main())
