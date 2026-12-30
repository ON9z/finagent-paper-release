# -*- coding: utf-8 -*-
"""探针题**可解性**自检（准则 10：喂已知好 + 已知坏，两边都要对）。

对每题构造两份回复：
  好 = 按 criteria 直接拼出来的**金标回复** ⇒ scorer 必须 ok=True
  坏 = 在金标上做一个**语义变更**          ⇒ scorer 必须 ok=False
任一条方向不对 ⇒ 这道题测的不是能力，是我的题面/判据不一致。

⛔ 只读 `evals/run.py` 的 SCORERS，⛔ 不改任何文件。
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import run as R  # noqa: E402

P = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    HERE.parent / "logs" / "tmp" / "_mc4" / "probe_v4" / "tasks.jsonl"


def gold_resp(r):
    t, c = r["type"], r["criteria"]
    if t == "tool_call":
        if c.get("no_tool"):
            return {"tool": None}
        return {"tool": c["tool"], "args": dict(c.get("args") or {})}
    if t == "extract":
        return {"fields": dict(c["fields"])}
    if t == "classify":
        return {"label": c["expect"]}
    raise SystemExit("未知 type " + t)


def bad_resp(r):
    t, c = r["type"], r["criteria"]
    if t == "tool_call":
        d = gold_resp(r)
        if c.get("no_tool"):
            return {"tool": "query_market_data", "args": {"symbol": "000001"}}
        d["args"] = dict(d.get("args") or {})
        # 改一个参数值（没有参数就删工具名）
        if d["args"]:
            k = sorted(d["args"])[0]
            v = d["args"][k]
            d["args"][k] = (v + 1) if isinstance(v, int) else (str(v) + "X")
        else:
            alt = [t for t in ("get_industry_distribution", "get_portfolio_status",
                               "get_latest_policies") if t != c["tool"]]
            d["tool"] = alt[0]
            d["args"] = {}
        return d
    if t == "extract":
        d = gold_resp(r)
        k = sorted(d["fields"])[0]
        d["fields"][k] = str(d["fields"][k]) + "9"
        return d
    if t == "classify":
        lab = [x for x in c["labels"] if x != c["expect"]]
        return {"label": lab[0]}
    raise SystemExit("未知 type " + t)


def forbid_resp(r):
    """⭐ 第三条腿：`forbid_args` 声明了「不许出现的参数」时，
    给它**全部正确参数 + 一个被禁止的参数** ⇒ 必须判红。
    动机（2026-10-19，本题库自身的缺陷）：`_score_tool_call` **只校验期望参数在不在**，
    多传一个参数它**看不见** ⇒ 「多加一个 market=cn」那道题若不带 `forbid_args`，
    模型照做也判绿 ⇒ **题面问的东西判据压根不看**。这条腿就是为了让那种题**不可能**再出现。"""
    c = r["criteria"]
    fb = c.get("forbid_args") or []
    if r["type"] != "tool_call" or not fb:
        return None
    d = gold_resp(r)
    d["args"] = dict(d.get("args") or {})
    for k in fb:
        d["args"][k] = "cn"
    return d


def selfproof_forbid() -> bool:
    """证明第三条腿**非平凡**（准则 10 / `work-style-noop-must-prove-nontrivial`）：
    同一个坏回复，**不带** `forbid_args` 时必须判绿（= 洞真实存在），
    **带**了必须判红（= 洞被堵上）。两边任一不成立 ⇒ 这条腿在空转。"""
    sc = R.SCORERS["tool_call"]
    resp = {"tool": "query_market_data", "args": {"symbol": "600519", "days": 5, "market": "cn"}}
    a = sc(resp, {"tool": "query_market_data", "args": {"symbol": "600519", "days": 5}})[0]
    b = sc(resp, {"tool": "query_market_data", "args": {"symbol": "600519", "days": 5},
                  "forbid_args": ["market"]})[0]
    print("自证 forbid 机制：不带 forbid_args ⇒ %s（必须是 True/绿，= 洞真在） · "
          "带 forbid_args ⇒ %s（必须是 False/红，= 洞已堵）" % (a, b))
    return (a is True) and (b is False)


def main() -> int:
    if not selfproof_forbid():
        print("⛔ FAIL：forbid_args 这条腿在空转（见上），后面的数字不可信")
        return 2
    rows = [json.loads(x) for x in P.read_text(encoding="utf-8").splitlines() if x.strip()]
    bad_good, bad_bad = [], []
    bad_forbid = []
    n_forbid = 0
    for r in rows:
        sc = R.SCORERS[r["type"]]
        ok, why = sc(gold_resp(r), r["criteria"])
        if not ok:
            bad_good.append((r["id"], why))
        ok2, why2 = sc(bad_resp(r), r["criteria"])
        if ok2:
            bad_bad.append((r["id"], why2))
        fr = forbid_resp(r)
        if fr is not None:
            n_forbid += 1
            ok3, why3 = sc(fr, r["criteria"])
            if ok3:
                bad_forbid.append((r["id"], why3))
    print("n = %d" % len(rows))
    print("带 forbid_args 的题：%d（其中判据看不见禁止参数的有 %d 条）"
          % (n_forbid, len(bad_forbid)))
    for x in bad_forbid[:10]:
        print("   ✗", x)
    print("金标回复被判错（题不可解）：%d" % len(bad_good))
    for x in bad_good[:10]:
        print("   ✗", x)
    print("已知坏回复被判对（判据失明）：%d" % len(bad_bad))
    for x in bad_bad[:10]:
        print("   ✗", x)
    if bad_good or bad_bad or bad_forbid:
        print("⛔ FAIL")
        return 1
    print("✅ 三向全绿：%d 条金标可解 + %d 条坏样本被抓 + %d 条禁止参数被拦"
          % (len(rows), len(rows), n_forbid))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
