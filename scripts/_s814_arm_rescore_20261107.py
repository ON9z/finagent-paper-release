# -*- coding: utf-8 -*-
"""S-814 · 用**当前** `evals/run.py:SCORERS` 把每个 compute-face 臂的 `raw` 重判一遍。

为什么必须重判（准则 02 / 32）：
    artifact 里的 `ok` 是**当年那次运行**用**当年那份判分器**写死的布尔值。
    判分器改过 ⇒ 盘上 `ok` 与「今天重判」不是同一个函数。
    ⛔ 不许拿两个不同判分器产出的 ok 直接相减/排序。

做法（逐字复用，⛔ 不重写判据）：
    `from run import SYSTEM, build_prompt, SCORERS`（与 `_s301`/`_s805` 同源）
    对每条 rec：取 `raw` → `last_json()` → `SCORERS[type](resp, criteria)` → 新 `ok`

自证（`--selftest`）：
    ① 金标原样喂进同一个判分器 ⇒ 必须全 True（已知好样本）
    ② 金标 + 0.02（超出 0.005 容差）⇒ 必须全 False（已知坏样本，证明它会红）
    ③ 同一个 artifact 重判两遍 ⇒ 逐条完全一致（确定性）
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path("C:/Users/<USER>/finagent")
sys.path.insert(0, str(REPO / "evals"))

from run import SCORERS  # noqa: E402

FACE = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"
TMP = REPO / "logs/tmp/_mc4"


def _load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ⚠⚠ **必须 import 当年产出这些 `ok` 的那个 `last_json`，⛔ 不许自己写一个**（准则 32）。
#   实伤（2026-11-07）：我第一版自己写了个「从末尾反向扫 `{`」的版本，
#   `s212_p1_n200` 的 9 条长 raw 被判成「无 JSON」⇒ 63 被量成 54。
#   ⇒ 判据与被判对象必须同源：`_s299.last_json` 才是 `_s301`/`_s805` 用的那一个。
s299 = _load("s299", REPO / "logs/tmp/_mc4/_s299_s4_compute_elicitation_20261104.py")
last_json = s299.last_json


def ok_semantics(recs) -> str:
    """artifact 自己声明的 `ok` 语义 —— ⛔ 不同语义的 artifact 不许放在一张表里排名。"""
    keys = set()
    for r in recs[:50]:
        keys |= set(r)
    if "ok_raw" in keys:
        return "dual(ok=工具门 · ok_raw=字面字段)"
    if "calc" in keys and "computed" in keys:
        return "tool(ok=工具结果)"
    # ⚠ `raw[:200]` 截断件：`ok` 是当年用**全长文本**判的 ⇒ 今天重判必然把「截断」读成「没答案」
    #   （2026-11-07 实伤：`s212_p1_n200` 180/601 条 raw 恰好 200 字符，重判 63→54 全是假下翻）
    if sum(1 for r in recs if len(r.get("raw") or "") == 200) > 0.1 * len(recs):
        return "⚠ raw截断(200) —— ⛔ 不可重判"
    return "literal(ok=raw 字段全对)"


def load_tasks():
    out = {}
    with FACE.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            t = json.loads(line)
            out[t["id"]] = t
    return out


def rescore(path: pathlib.Path, tasks) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    rows, seen, miss = [], 0, 0
    for r in d["recs"]:
        t = tasks.get(r["id"])
        if t is None:
            miss += 1
            continue
        resp = last_json(r.get("raw") or "")
        if resp is None:
            ok, why = False, "无 JSON"
        else:
            ok, why = SCORERS[t["type"]](resp, t["criteria"])
        rows.append({"id": r["id"], "ok_old": bool(r.get("ok")), "ok_new": bool(ok),
                     "why": why, "type": t["type"]})
        seen += 1
    n_old = sum(1 for x in rows if x["ok_old"])
    n_new = sum(1 for x in rows if x["ok_new"])
    flip_up = sum(1 for x in rows if x["ok_new"] and not x["ok_old"])
    flip_dn = sum(1 for x in rows if x["ok_old"] and not x["ok_new"])
    return {"file": path.name, "meta": d.get("meta", {}), "rows": rows,
            "n": seen, "miss": miss, "n_old": n_old, "n_new": n_new,
            "up": flip_up, "dn": flip_dn}


def fam(i: str) -> str:
    return "_".join(i.rsplit("_", 2)[-2:])


def selftest(tasks) -> int:
    ids = sorted(tasks)
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = got == want
        print("  %-46s got=%-16r want=%-16r %s" % (name, got, want, "OK" if ok else "⛔"))
        if not ok:
            bad += 1

    # ⚠ `_score_extract` 读的是 `resp["fields"]`（**不是** `resp["answer"]`）——
    #   我第一版按 `{"answer": g}` 喂，601 道全 False，把「我喂错了形状」读成了「判分器坏了」。
    good = sum(1 for i in ids
               if SCORERS[tasks[i]["type"]]({"fields": tasks[i]["criteria"]["fields"]},
                                            tasks[i]["criteria"])[0])
    chk("① 金标原样 ⇒ 全 True", good, len(ids))

    badv = 0
    for i in ids:
        g = tasks[i]["criteria"]["fields"]["answer"]
        try:
            pert = str(float(g) + 0.02)
        except Exception:
            continue
        if SCORERS[tasks[i]["type"]]({"fields": {"answer": pert}}, tasks[i]["criteria"])[0]:
            badv += 1
    chk("② 金标+0.02 ⇒ 全 False（证明容差真的在生效）", badv, 0)

    # ③ 「放松」方向必须也红：多一个字段（default-deny）
    extra = sum(1 for i in ids
                if SCORERS[tasks[i]["type"]](
                    {"fields": dict(tasks[i]["criteria"]["fields"], extra_key="x")},
                    tasks[i]["criteria"])[0])
    chk("③ 金标+多余字段 ⇒ 全 False（default-deny 生效）", extra, 0)

    f = TMP / "s301_base_mc4_compute_v1.json"
    a = rescore(f, tasks)
    b = rescore(f, tasks)
    chk("④ 同一文件重判两遍逐条一致", (a["n_old"], a["n_new"], a["up"], a["dn"]),
        (b["n_old"], b["n_new"], b["up"], b["dn"]))
    print("  （BASE 重判：旧 %d / 新 %d / 上翻 %d / 下翻 %d，共 %d 条）"
          % (a["n_old"], a["n_new"], a["up"], a["dn"], a["n"]))
    print("✓ 全部通过" if bad == 0 else "⛔ %d 条不符 ⇒ 不可跑" % bad)
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--go", action="store_true", help="重判全部 compute-face 臂")
    ap.add_argument("--only", default="", help="只重判名字含该子串的文件")
    args = ap.parse_args()

    tasks = load_tasks()
    print("冻结面 %s：%d 道" % (FACE.name, len(tasks)))

    if args.selftest:
        return selftest(tasks)
    if not args.go:
        ap.print_help()
        return 1

    files = sorted(TMP.glob("*mc4_compute_v1*.json"))
    if args.only:
        files = [f for f in files if args.only in f.name]
    out = []
    print("\n%-46s %8s %8s %6s %6s" % ("artifact", "ok_old", "ok_new", "↑", "↓"))
    print("-" * 80)
    for f in files:
        r = rescore(f, tasks)
        out.append(r)
        sem = ok_semantics(json.loads(f.read_text(encoding="utf-8"))["recs"])
        print("%-44s %6d %6d %3d %3d  %-26s%s" % (f.name, r["n_old"], r["n_new"], r["up"], r["dn"],
                                                    sem, "" if sem.startswith("literal") else "  ⛔ 不与 literal 同表排名"))

    print("\n按族（新判据）：")
    for r in out:
        c = collections.Counter(fam(x["id"]) for x in r["rows"] if x["ok_new"])
        print("  %-44s %s" % (r["file"], " ".join("%s=%d" % (k, c[k]) for k in
                                                  ("avg_close", "med_close", "max_dd",
                                                   "max_drop", "up_streak"))))
    dst = TMP / "s814_rescore_20261107.json"
    dst.write_text(json.dumps([{k: v for k, v in r.items() if k != "rows"} |
                               {"rows": r["rows"]} for r in out], ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\n落盘 %s" % dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
