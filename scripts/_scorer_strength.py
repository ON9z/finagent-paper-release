# -*- coding: utf-8 -*-
"""**判据强度**普查：这把尺的 100%，有多少是「内容对」换来的，有多少是「形状对」就够？

为什么要有这一件
----------------
`teacher-headroom-census-20261023.md` 量出老师在三把 exam 尺上几乎全对。
但「老师全对」有两种完全不同的来源：
  ① 老师真的知道答案（⇒ 尺子有效，没有可超越空间）；
  ② 判据只看形状/键名/字段存在性（⇒ **老师全对本身不是证据**，学生也全对）。
本件就是去分开这两者，⛔ 不改任何判据，只做**突变测试**。

两种突变（两个方向都要动 —— 准则 05）
------------------------------------
- **blank（清空内容）**：把每个叶子换成同类型的空值（`""`/`0`/`False`/`[]`/`{}`），**键全保留**。
  ⇒ 仍然判对 = 这条判据**没读内容**。
- **peer（换成同学的正确答案）**：从**同一个 sub_axis** 里取另一条**判对过的**回答，替换内容。
  ⇒ 仍然判对 = 这条判据**接受不止一个答案**（松）。
⚠ 两种都是「放松方向」的探测，而放松方向正是判据最危险的失效形态。

⛔ 一个必须排除的假阳性：`no_tool` 题的正确回答**本来就是「不给工具」**，
   清空后 `tool=None` ⇒ 它**应当**判对。把它算成「判据松」是错的。
   ⇒ 本件把 `no_tool` 题**单列**，并且它们**不进**「松」的计数。

用法::

    python -X utf8 scripts/_scorer_strength.py --selftest
    python -X utf8 scripts/_scorer_strength.py evals/frozen/mc4_exam_v3 evals/frozen/mc4_exam_v4
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evals.run import SCORERS, parse_json_reply  # noqa: E402


def blank_leaves(x):
    """同类型空值；键全保留。⚠ bool 是 int 的子类，必须先判 bool。"""
    if isinstance(x, dict):
        return {k: blank_leaves(v) for k, v in x.items()}
    if isinstance(x, list):
        return []
    if isinstance(x, bool):
        return False
    if isinstance(x, (int, float)):
        return 0
    if isinstance(x, str):
        return ""
    if x is None:
        return None
    return ""


def load(dirp: pathlib.Path):
    tasks = {}
    for line in (dirp / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            t = json.loads(line)
            tasks[str(t.get("id"))] = t
    tch = json.loads((dirp / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))
    recs = tch["recs"] if isinstance(tch, dict) else tch
    return tasks, recs


def audit(dirp: pathlib.Path) -> dict:
    tasks, recs = load(dirp)
    per = collections.defaultdict(lambda: collections.Counter())
    peers_ok = collections.defaultdict(list)   # sub_axis → [(rec, resp)]
    parsed = []
    for r in recs:
        t = tasks.get(str(r.get("id"))) or {}
        typ = t.get("type") or r.get("type")
        crit = t.get("criteria") or {}
        raw = r.get("raw")
        resp = parse_json_reply(raw) if isinstance(raw, str) else raw
        if resp is None and isinstance(raw, dict):
            resp = raw
        parsed.append((r, t, typ, crit, resp))
        if r.get("ok") and isinstance(resp, dict):
            peers_ok[t.get("sub_axis") or "?"].append(resp)

    for r, t, typ, crit, resp in parsed:
        ax = t.get("sub_axis") or "?"
        c = per[ax]
        c["n"] += 1
        if not r.get("ok"):
            c["teacher_fail"] += 1
            continue                      # 突变只在「老师判对」的题上才有意义
        if not isinstance(resp, dict):
            c["unparsed"] += 1
            continue
        fn = SCORERS.get(typ)
        if fn is None:
            c["no_scorer"] += 1
            continue
        is_no_tool = bool(crit.get("no_tool"))
        b_ok, _ = fn(blank_leaves(resp), crit)
        if is_no_tool:
            # ⚠ 单列：这类题「不调工具」就是正确答案，清空与否无关 ⇒ 它的 blank_pass
            #    只会等于 no_tool 自身，**恒真**，⛔ 不许混进分子（准则 29：分子分母同域）。
            c["no_tool"] += 1
            c["no_tool_blank_pass"] += int(b_ok)
            continue
        c["blank_pass"] += int(b_ok)
        # peer：同 sub_axis 的**另一条**判对回答
        pool = [p for p in peers_ok[ax] if p is not resp]
        if pool:
            p_ok, _ = fn(pool[0], crit)
            c["peer_pass"] += int(p_ok)
            c["peer_n"] += 1
    return dict(per)


def show(name: str, per: dict) -> None:
    print("\n=== %s ===" % name)
    print("  %-14s %5s %6s %8s %9s %8s %s" % ("sub_axis", "n", "师错", "清空仍对", "换答案仍对", "no_tool", "读法"))
    for ax in sorted(per, key=lambda k: -per[k]["n"]):
        c = per[ax]
        scored = c["n"] - c["teacher_fail"] - c["no_tool"] - c["unparsed"] - c["no_scorer"]
        bp = c["blank_pass"]
        pp = c["peer_pass"]
        note = ""
        if scored > 0:
            note = "清空%d/%d" % (bp, scored)
        print("  %-14s %5d %6d %8d %9d %8d %s"
              % (ax, c["n"], c["teacher_fail"], bp, pp, c["no_tool"], note))


def selftest() -> int:
    bad = 0

    def chk(name, cond, extra=""):
        nonlocal bad
        print(("  ✓ " if cond else "  ✗ ") + name + ("  " + extra if extra else ""))
        if not cond:
            bad += 1

    chk("① 清空保留键", blank_leaves({"a": "x", "b": 3, "c": True}) == {"a": "", "b": 0, "c": False})
    chk("② bool 不被当成 int", blank_leaves(True) is False and blank_leaves(1) == 0)
    chk("③ 嵌套清空", blank_leaves({"a": {"b": ["x"]}}) == {"a": {"b": []}})

    # ④ 必须能红：喂一条**内容全错但形状对**的回答，tool_call 判据要判红
    fn = SCORERS["tool_call"]
    crit = {"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}}
    ok, why = fn({"tool": "get_industry_stocks", "args": {"industry": "电子"}}, crit)
    chk("④ 工具对、参数错 ⇒ 红", ok is False, why)
    ok2, _ = fn({"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}}, crit)
    chk("⑤ 同一条回答不被清空后仍过", ok2 is True and fn(blank_leaves(
        {"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}}), crit)[0] is False)

    # ⑥ no_tool 题：清空后 tool=None ⇒ 应当判对（这是**正确行为**，⛔ 不是判据松）
    # ⚠ 我第一版写的是「清空后 tool=None ⇒ 判对」——**实测是错的**：`blank_leaves` 把字符串
    #    变成 `""`，而 `""` 不是 None ⇒ 判红。真正会「白拿一分」的是**本来就没给工具**的
    #    `{"tool": null}`。⇒ 两种情形分开断言，否则这条自测自己就是假阳性源。
    nt = {"no_tool": True}
    chk("⑥a no_tool 题、回答里没有工具 ⇒ 判对（**正确行为**，统计时必须单列）",
        SCORERS["tool_call"]({"args": {}}, nt)[0] is True)
    chk("⑥b 清空只会把 tool 变成空串 ⇒ 仍判红（不会白拿分）",
        SCORERS["tool_call"](blank_leaves({"tool": "get_industry_stocks", "args": {}}), nt)[0] is False)

    # ⑦ format 判据只验键与类型 ⇒ 清空必过（**已知的松**，本件要能把它抓出来）
    fc = {"schema": {"a": "string", "b": "number"}}
    chk("⑦ format 判据清空后仍过（这正是不该被读成「能力」的那一类）",
        SCORERS["format"](blank_leaves({"a": "答案", "b": 42}), fc)[0] is True)

    # ⑧ extract 严格：清空后必须红
    ec = {"fields": {"x": "1"}}
    chk("⑧ extract 清空后红", SCORERS["extract"](blank_leaves({"x": "1"}), ec)[0] is False)

    print("\n自测 8 项 · 失败 %d" % bad)
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="*")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.dirs:
        ap.error("给一个或多个尺目录（含 tasks.jsonl 与 deepseek-flash_teacher.json）")
    allout = {}
    for d in a.dirs:
        p = pathlib.Path(d)
        if not p.is_absolute():
            p = ROOT / p
        per = audit(p)
        show(p.name, per)
        allout[p.name] = {k: dict(v) for k, v in per.items()}
    if a.out:
        o = pathlib.Path(a.out)
        if not o.is_absolute():
            o = ROOT / o
        o.parent.mkdir(parents=True, exist_ok=True)
        o.write_text(json.dumps(allout, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n落盘:", o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
