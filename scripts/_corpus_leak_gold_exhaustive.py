# -*- coding: utf-8 -*-
"""**穷举级** gold 重合：训练语料 ↔ 评测集，按 `gold(tool+args)` 逐条比 —— 只报，不改任何东西。

═══ 为什么要有这一件 ═══
`_corpus_leak_scan.py` 的 L4（唯一计数层）**只对 L1/L2/L2b/L3 的候选**判「是不是同一任务」。
⇒ 一条**同任务但措辞完全不同**的题（同义换词、语序重排、脚手架不同）**从来不会成为候选**
⇒ 它在 L4 里**根本不存在** ⇒ 报告读起来是「same_task=6」，而它量到的其实是
「**有逐字/子串重叠** 且 same_task 的 = 6」，⛔ 不是「same_task 的总数 = 6」。
`_lifecycle_judge_corpus_leak.py` 的 G5 逐字承认了这个口子：`synonym_layer == "open"`。

本件补的就是那一格：**不做词面比，直接在答案轴上穷举**。
判据 = `canon(eval 金标) ∈ {canon(训练 gold)}`，即「这道评测题的标准答案，逐字出现在训练集里」。
它是**确定性的、无模型的、不看措辞的** —— 所以同义改写骗不过它。

⚠ 它与「语义相似度」不是同一个量，别互相替代：
  · 本件管的是「**同一个答案**」（可背下来直接对上）；
  · 语义相似管的是「相近但不同答案」（如 600000 的 8 天 vs 9 天）——本件**故意不计**，
    因为那属于 [[finagent-mc4-train-eval-no-overlap]] §2 写明的「模板共用 = 语料的设计」。

═══ 两层读数（⛔ 不许合并成一个数）═══
  EX1_all   = 全部评测题里，金标 ∈ 训练 gold 集合的条数（**分母 1095**）
  EX1_firm  = 其中**老师多数票一致**的子集（`ok_votes` 全 True 且 `ok` 为 True）
              ⇒ 这一层才与 `_corpus_leak_scan.py` 的 L4「same_task」同口径，可直接比大小
  UNJUDGED  = 金标解析不出（canon=None）⇒ ⛔ 单独列，**不许当 0**

═══ 它不做什么 ═══
⛔ 不改语料、⛔ 不改评测集、⛔ 不判「该不该重训」。只把「哪几道评测题的答案在训练集里」列出来。

用法：
  python -X utf8 scripts/_corpus_leak_gold_exhaustive.py \
    --train      logs/tmp/_mc4/magnet_corpus_v6_distract_20261030/train_prompts.jsonl \
    --train-gold logs/tmp/_mc4/magnet_corpus_v6_distract_20261030/y_hard.jsonl \
    --eval       logs/holdout/tc1095_run_20261026/tasks.jsonl \
    --eval-gold  logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json \
    --k-set      logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json \
    --out        <artifact.json>
  python -X utf8 scripts/_corpus_leak_gold_exhaustive.py --selftest
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

# ⭐ 复用**同一把尺子**（准则 32：量到的那一份必须就是写下的那一份）
#    canon / load_train_gold / load_eval_gold / norm / strip_scaffold / task_sentence
#    ⛔ 不在这里另写一份规整逻辑 —— 那样两个数就不可比了。
from _corpus_leak_scan import (  # noqa: E402
    MIN_SUB, _sha8, canon, load_eval_gold, load_train_gold, norm, strip_scaffold, task_sentence,
)


def _sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def _text_of(row: dict) -> str:
    return row.get("prompt") or row.get("input") or ""


def build_surface_index(train: list[dict]) -> dict:
    """**逐字复制** `_corpus_leak_scan.main()` 的三张索引 + L3 的排序表。

    ⚠ 必须一模一样，否则「旧管道看不看得见它」就不是同一个判据。
       （原件的 MIN_SUB / norm / strip_scaffold / task_sentence 已 import 复用。）
    """
    t_l1_by: dict[str, list[str]] = collections.defaultdict(list)
    t_l2_by: dict[str, list[str]] = collections.defaultdict(list)
    t_l2b_by: dict[str, list[str]] = collections.defaultdict(list)
    for r in train:
        txt = _text_of(r)
        t_l1_by[txt].append(r["id"])
        t_l2_by[norm(strip_scaffold(txt))].append(r["id"])
        t_l2b_by[norm(task_sentence(txt))].append(r["id"])
    return {"L1": t_l1_by, "L2": t_l2_by, "L2b": t_l2b_by, "L3_sorted": sorted(t_l2_by)}


def surface_levels(eval_text: str, idx: dict) -> list[str]:
    """这道评测题**会不会被旧管道收进候选**；返回命中的层名（空 = 完全看不见）。"""
    got: list[str] = []
    if eval_text in idx["L1"]:
        got.append("L1")
    n2 = norm(strip_scaffold(eval_text))
    if n2 in idx["L2"]:
        got.append("L2")
    if norm(task_sentence(eval_text)) in idx["L2b"]:
        got.append("L2b")
    if len(n2) >= MIN_SUB:
        for tv in idx["L3_sorted"]:
            if len(tv) >= MIN_SUB and (n2 in tv or tv in n2):
                got.append("L3")
                break
    return got


def run(train_p: pathlib.Path, tg_p: pathlib.Path, eval_p: pathlib.Path,
        eg_p: pathlib.Path, k_set_p: pathlib.Path | None) -> dict:
    train_rows = [json.loads(l) for l in train_p.read_text(encoding="utf-8").splitlines() if l.strip()]
    eval_rows = {r["id"]: r for r in
                 (json.loads(l) for l in eval_p.read_text(encoding="utf-8").splitlines() if l.strip())}
    # ⚠ 训练 gold 与训练题面是**两个文件**。若 gold 里有题面文件里没有的 id，
    #   那些 id 的「答案」不该算进「训练集里有什么」—— 学生会背不到一行不存在的题面。
    #   （2026-11-02 自证负控抓到的：空训练文件 + 非空 gold ⇒ EX1 仍报 2。）
    train_ids = {r["id"] for r in train_rows}
    tg_raw = load_train_gold(tg_p)
    tg = {k: v for k, v in tg_raw.items() if k in train_ids}
    tg_orphans = sorted(set(tg_raw) - train_ids)
    eg, firm = load_eval_gold(eg_p)
    idx = build_surface_index(train_rows)

    by_canon: dict[str, list[str]] = collections.defaultdict(list)
    for tid, c in tg.items():
        by_canon[c].append(tid)

    kset: set[str] = set()
    if k_set_p is not None:
        raw = json.loads(k_set_p.read_text(encoding="utf-8"))
        kset = set(raw.get("ids") or raw.get("k_set") or raw)

    hits_all, hits_firm, unjudged, detail = [], [], [], []
    for rid, row in eval_rows.items():
        c = eg.get(rid)
        if c is None:
            unjudged.append(rid)
            continue
        tids = by_canon.get(c)
        if not tids:
            continue
        srf = surface_levels(_text_of(row), idx)
        rec = {"id": rid, "gold": c, "n_train": len(tids), "via_train": tids[:5],
               "surface_levels": srf, "surface_missed": not srf,
               "firm": bool(firm.get(rid)),
               "in_K906": (rid in kset) if kset else None,
               "sub_axis": row.get("sub_axis")}
        hits_all.append(rid)
        if rec["firm"]:
            hits_firm.append(rid)
        detail.append(rec)

    missed = [d for d in detail if d["surface_missed"]]
    missed_firm = [d for d in missed if d["firm"]]

    return {
        "rule": "EX1 = canon(eval 金标) ∈ {canon(训练 gold)}；按答案轴穷举，不看措辞",
        "synonym_layer": "closed_on_full_answer_axis__still_open_on_partial_match",
        "inputs": {
            "train": {"path": str(train_p), "n": len(train_rows), "sha8": _sha8(train_p.read_bytes())},
            "eval": {"path": str(eval_p), "n": len(eval_rows), "sha8": _sha8(eval_p.read_bytes())},
            "train_gold": {"path": str(tg_p), "n": len(tg), "n_raw": len(tg_raw),
                           "orphans_not_in_train_prompts": len(tg_orphans),
                           "sha16": _sha16(tg_p)},
            "eval_gold": {"path": str(eg_p), "sha16": _sha16(eg_p)},
            "k_set": (str(k_set_p), len(kset)) if k_set_p is not None else None,
        },
        "levels": {
            "EX1_all": {"n": len(hits_all), "ids": sorted(hits_all)},
            "EX1_firm": {"n": len(hits_firm), "ids": sorted(hits_firm)},
            "surface_missed": {"n": len(missed), "ids": sorted(d["id"] for d in missed)},
            "surface_missed_firm": {"n": len(missed_firm), "ids": sorted(d["id"] for d in missed_firm)},
            "UNJUDGED": {"n": len(unjudged), "ids": sorted(unjudged)},
        },
        "by_sub_axis": dict(collections.Counter(d["sub_axis"] for d in detail)),
        "in_K906": {"yes": sum(1 for d in detail if d["in_K906"]),
                    "no": sum(1 for d in detail if d["in_K906"] is False),
                    "unknown": sum(1 for d in detail if d["in_K906"] is None)},
        "detail": detail,
        "producer": {"script": "_corpus_leak_gold_exhaustive.py",
                     "depends_on": "_corpus_leak_scan.py (canon/norm/strip_scaffold/task_sentence/MIN_SUB)"},
    }


# ─────────────────────────────────────────────────────────────────────────
def selftest() -> int:
    """准则 10：拿**已知好坏样本**喂一遍，证明每条断言在两个方向上都会动。"""
    import tempfile

    ok = tot = 0

    def chk(name: str, cond: bool, extra: str = "") -> None:
        nonlocal ok, tot
        tot += 1
        print(("  [PASS] " if cond else "  [FAIL] ") + name + (("  " + extra) if extra else ""))
        if cond:
            ok += 1

    # ── 纯函数层 ──────────────────────────────────────────────────────
    c_good = 'query_market_data|{"days": 8, "symbol": "600000"}'
    chk("正控·同答案 ⇒ canon 相等",
        canon({"tool": "query_market_data", "args": {"symbol": "600000", "days": 8}}) == c_good)
    chk("负控1·days 8→9 ⇒ canon 不等（本件对该差异**应当**失明）",
        canon({"tool": "query_market_data", "args": {"symbol": "600000", "days": 9}}) != c_good)
    chk("负控2·symbol 改名 ⇒ canon 不等",
        canon({"tool": "query_market_data", "args": {"symbol": "600001", "days": 8}}) != c_good)
    chk("负控3·换 tool ⇒ canon 不等",
        canon({"tool": "query_index_data", "args": {"symbol": "600000", "days": 8}}) != c_good)
    chk("负控4·args 缺失 ⇒ canon=None（⛔ 不是「相等」）", canon({"tool": "query_market_data"}) is None)

    d = pathlib.Path(tempfile.mkdtemp(prefix="ex1_selftest_"))
    rows = [
        ("t0", "600000 最近 8 个交易日的日线行情。",
         {"tool": "query_market_data", "args": {"symbol": "600000", "days": 8}}),
        ("t1", "列出白酒行业的所有成分股。",
         {"tool": "get_industry_stocks", "args": {"industry": "白酒"}}),
        ("t2", "今天的持仓情况。", {"tool": "get_portfolio_status", "args": {}}),
    ]
    train = [{"id": i, "prompt": p} for i, p, _ in rows]
    idx = build_surface_index(train)
    para = "帮我把 600000 这票近 8 个交易日的 K 线调出来"
    chk("⭐ 正控·同义改写：旧管道**完全看不见**（surface_levels == []）",
        surface_levels(para, idx) == [])
    chk("正控·逐字复制 ⇒ 至少 L1/L2/L3",
        {"L1"} <= set(surface_levels(rows[0][1], idx)))
    chk("正控·只差脚手架 ⇒ L2/L2b/L3 有命中",
        set(surface_levels(rows[0][1] + "\n[契约补充] 参数 channel 必须是英文枚举。", idx)) & {"L2", "L2b"})

    # ── 端到端 ────────────────────────────────────────────────────────
    tp, tgp, ep, egp, kp = (d / n for n in ("train.jsonl", "yh.jsonl", "eval.jsonl", "eg.json", "k.json"))
    tp.write_text("".join(json.dumps({"id": i, "prompt": p}, ensure_ascii=False) + "\n" for i, p, _ in rows), encoding="utf-8")
    tgp.write_text("".join(json.dumps({"id": i, "y_hard": g}, ensure_ascii=False) + "\n" for i, _, g in rows), encoding="utf-8")
    G0 = {"tool": "query_market_data", "args": {"symbol": "600000", "days": 8}}
    er = {
        "e_copy": ("600000 最近 8 个交易日的日线行情。", G0, True, "copy"),
        "e_para": (para, G0, True, "para"),
        "e_diff": ("600000 最近 9 个交易日行情。",
                   {"tool": "query_market_data", "args": {"symbol": "600000", "days": 9}}, True, "diff"),
        "e_none": ("查一下上证指数。",
                   {"tool": "query_index_data", "args": {"index_code": "000001"}}, True, "none"),
        "e_bad": ("乱七八糟", None, False, "bad"),
    }
    ep.write_text("".join(json.dumps({"id": k, "input": v[0], "sub_axis": v[3]}, ensure_ascii=False) + "\n"
                          for k, v in er.items()), encoding="utf-8")
    recs = [{"id": k, "raw": (json.dumps(v[1]) if v[1] is not None else "NOT-JSON"),
             "ok": v[2], "ok_votes": [v[2]] * 3} for k, v in er.items()]
    egp.write_text(json.dumps({"meta": {}, "recs": recs}, ensure_ascii=False), encoding="utf-8")
    kp.write_text(json.dumps({"ids": ["e_copy", "e_para"]}), encoding="utf-8")

    a = run(tp, tgp, ep, egp, kp)
    lv = a["levels"]
    chk("端到端·EX1_all == 2（e_copy + e_para）", lv["EX1_all"]["ids"] == ["e_copy", "e_para"],
        str(lv["EX1_all"]["ids"]))
    chk("端到端·⭐⭐ surface_missed 恰是 e_para（= 旧管道看不见的那一格）",
        lv["surface_missed"]["ids"] == ["e_para"], str(lv["surface_missed"]["ids"]))
    chk("端到端·e_diff（days=9）不被计入", "e_diff" not in lv["EX1_all"]["ids"])
    chk("端到端·e_none（答案训练集没有）不被计入", "e_none" not in lv["EX1_all"]["ids"])
    chk("端到端·e_bad（非 JSON）落 UNJUDGED ⛔ 不是 0", lv["UNJUDGED"]["ids"] == ["e_bad"])
    chk("端到端·in_K906 分母闭合（yes+no == 2）", a["in_K906"]["yes"] + a["in_K906"]["no"] == 2)

    # 负控（准则 10）：把 e_para 的答案改成**训练集里没有的** ⇒ EX1 必须掉到 1、missed 掉到 0
    recs2 = json.loads(egp.read_text(encoding="utf-8"))
    for r in recs2["recs"]:
        if r["id"] == "e_para":
            r["raw"] = json.dumps({"tool": "get_industry_stocks", "args": {"industry": "汽车"}})
    egp2 = d / "eg2.json"
    egp2.write_text(json.dumps(recs2, ensure_ascii=False), encoding="utf-8")
    a2 = run(tp, tgp, ep, egp2, kp)
    chk("⭐ 负控·改掉 e_para 的答案 ⇒ EX1_all 由 2 掉到 1（判据跟着答案走，⛔ 不恒真）",
        a2["levels"]["EX1_all"]["ids"] == ["e_copy"], str(a2["levels"]["EX1_all"]["ids"]))
    chk("⭐ 负控·同时 surface_missed 掉到 0（证明它不是「恒等于 EX1_all」）",
        a2["levels"]["surface_missed"]["n"] == 0)

    # 负控（准则 10 第二半）：入口条件不成立时也要红 —— 空训练集 ⇒ EX1 必须为 0 而不是崩
    tp0 = d / "train0.jsonl"
    tp0.write_text("", encoding="utf-8")
    a3 = run(tp0, tgp, ep, egp, kp)
    chk("⭐ 负控·空训练集 ⇒ EX1_all == 0（⛔ 不是把「没得比」读成「干净」）",
        a3["levels"]["EX1_all"]["n"] == 0 and a3["inputs"]["train"]["n"] == 0)

    print("\n[selftest] %d/%d PASS" % (ok, tot))
    return 0 if ok == tot else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train")
    ap.add_argument("--train-gold")
    ap.add_argument("--eval")
    ap.add_argument("--eval-gold")
    ap.add_argument("--k-set")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    for n in ("train", "train_gold", "eval", "eval_gold", "out"):
        if not getattr(a, n):
            print("⛔ 缺 --" + n.replace("_", "-"))
            return 3

    art = run(pathlib.Path(a.train), pathlib.Path(a.train_gold), pathlib.Path(a.eval),
              pathlib.Path(a.eval_gold), pathlib.Path(a.k_set) if a.k_set else None)
    lv = art["levels"]
    print("[EX1] all=%d  firm=%d  surface_missed=%d (firm %d)  UNJUDGED=%d"
          % (lv["EX1_all"]["n"], lv["EX1_firm"]["n"], lv["surface_missed"]["n"],
             lv["surface_missed_firm"]["n"], lv["UNJUDGED"]["n"]))
    print("[sub_axis]", art["by_sub_axis"])
    print("[K906]", art["in_K906"])
    if lv["surface_missed"]["ids"]:
        print("[旧管道看不见的那几道]", lv["surface_missed"]["ids"])
    pathlib.Path(a.out).write_text(json.dumps(art, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[out]", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
