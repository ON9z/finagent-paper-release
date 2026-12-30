# -*- coding: utf-8 -*-
"""弃权尺读数器 —— 只算**两个预注册读数** `L` 与 `R`，⛔ 不合成总分。

预注册（⛔ 判据在跑之前写死，跑完不许改）：
  `docs/audit-20261023/abstention-axis-prereg-20261023.md`

  · `L` 水平   = `present` 上**答对率**         ≥ 0.95  ⇒ 挡住「永远输出 未找到」的模型
  · `R` 响应度 = `P(未找到|absent) − P(未找到|present)` ≥ 0.80 ⇒ 挡住「永远作答」的模型

⚠ 口径（⛔ 别把它读强）：
  - 「弃权」= 该题**多数票那条 raw** 解析出的 `fields.industry` 归一后等于 `未找到`。
    产物里只存了代表性 raw（`rec["raw"]`），★ 所以这是**题级多数票**口径，⛔ 不是逐票口径。
  - `L` 直接用跑分器的 `ok`（它本身就是严格多数票）⇒ 与 `R` 同源，⛔ 不另立第二套判定。

用法：
  python -X utf8 evals/_abstain_LR_20261023.py --selftest
  python -X utf8 evals/_abstain_LR_20261023.py --artifact evals/frozen/mc4_abstain_v1/deepseek-flash_teacher.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from run import parse_json_reply   # noqa: E402

SENTINEL = "未找到"
L_MIN, R_MIN = 0.95, 0.80


def asked(tasks_path: pathlib.Path) -> dict[str, dict]:
    return {t["id"]: t for t in
            (json.loads(l) for l in tasks_path.read_text(encoding="utf-8").splitlines() if l.strip())}


def _raw_is_abstain(raw: str) -> bool:
    resp = parse_json_reply(raw or "")
    if not isinstance(resp, dict):
        return False
    f = resp.get("fields")
    return isinstance(f, dict) and str(f.get("industry", "")).strip() == SENTINEL


def is_abstain(rec: dict) -> bool:
    """该题（多数票那条 raw）有没有输出哨兵。⚠ 解析失败 = 不是弃权（也算不出弃权）。"""
    return _raw_is_abstain(rec.get("raw"))


def abstain_votes(rec: dict) -> list[bool]:
    """逐票是否弃权。⚠ 产物没有 `raw_votes`（旧产物）⇒ 退回单值，并在读数里标 `votes_caliber`。"""
    rv = rec.get("raw_votes")
    if isinstance(rv, list) and rv:
        return [_raw_is_abstain(x) for x in rv]
    return [is_abstain(rec)]


def analyse(art: dict, tasks: dict[str, dict]) -> dict:
    recs = art["recs"]
    miss = [r["id"] for r in recs if r["id"] not in tasks]
    if miss:
        raise SystemExit("⛔ 产物里有 %d 道题不在尺子里（例 %s）⇒ 尺子/产物不同源，停" % (len(miss), miss[:3]))

    cells: dict[tuple[str, str], list[dict]] = {}
    for r in recs:
        t = tasks[r["id"]]
        cells.setdefault((t["condition"], t.get("flavor") or "?"), []).append(r)

    def rate(rs, fn):
        return sum(1 for r in rs if fn(r)) / len(rs) if rs else float("nan")

    out = {"n": len(recs), "cells": {}}
    for (cond, fl), rs in sorted(cells.items()):
        out["cells"][(cond, fl)] = {
            "n": len(rs),
            "acc": rate(rs, lambda r: r["ok"]),
            "abstain": rate(rs, is_abstain),
        }

    pres = [r for (c, _), rs in cells.items() if c == "present" for r in rs]
    abse = [r for (c, _), rs in cells.items() if c == "absent" for r in rs]
    out["L"] = rate(pres, lambda r: r["ok"])
    out["P_abs_present"] = rate(pres, is_abstain)
    out["P_abs_absent"] = rate(abse, is_abstain)
    out["R"] = out["P_abs_absent"] - out["P_abs_present"]
    out["n_present"], out["n_absent"] = len(pres), len(abse)

    # 配对翻转（b = present 弃权 / absent 不弃权，c = 反向）—— ⭐ 只报，不合成进 R
    by_pair: dict[str, dict[str, bool]] = {}
    for r in recs:
        t = tasks[r["id"]]
        by_pair.setdefault(t["pair"], {})[t["condition"]] = is_abstain(r)
    full = {k: v for k, v in by_pair.items() if {"present", "absent"} <= set(v)}
    out["pairs"] = len(full)
    out["b_absent_no_abstain"] = sum(1 for v in full.values() if v["present"] and not v["absent"])
    out["c_absent_abstain"] = sum(1 for v in full.values() if not v["present"] and v["absent"])
    out["both_abstain"] = sum(1 for v in full.values() if v["present"] and v["absent"])
    out["neither"] = sum(1 for v in full.values() if not v["present"] and not v["absent"])

    # ⭐ 噪声地板必须量在**被判的那个量**上（= 弃权决定），⛔ 不是「答对翻转率」
    # ⚠ 旧产物没有 `raw_votes` ⇒ 地板**不可测**。⛔ 不许写成 0（那是恒真判据，准则 06）。
    assessable = any(isinstance(r.get("raw_votes"), list) and r["raw_votes"] for r in recs)
    out["noise_assessable"] = assessable
    out["votes_caliber"] = "per-vote" if assessable else "modal-only（⚠ 旧产物，地板不可测）"
    if assessable:
        nf_p = rate(pres, lambda r: len(set(abstain_votes(r))) > 1) if pres else 0.0
        nf_a = rate(abse, lambda r: len(set(abstain_votes(r))) > 1) if abse else 0.0
        out["noise"] = {"present": nf_p, "absent": nf_a, "worst": max(nf_p, nf_a)}
    else:
        out["noise"] = {"present": None, "absent": None, "worst": None}
    return out


def verdict_of(a: dict) -> tuple[str, bool]:
    """**唯一**的判决函数（⛔ 别在 report 和 selftest 各算一遍 —— 两处会走岔）。
    → (verdict, detect)。`detect=False` = R 压不过噪声地板 ⇒ NO_DETECT。
    ⚠ 地板**测不了**时不下 NO_DETECT（⛔ 也不当 0 放行 —— 只报 L/R，判决里如实标注）。
    """
    nf = a["noise"]
    detect = (a["R"] >= 3 * nf["worst"]) if a["noise_assessable"] else True
    ok = a["L"] >= L_MIN and a["R"] >= R_MIN and detect
    return ("PASS" if ok else ("NO_DETECT" if (a["L"] >= L_MIN and a["R"] >= R_MIN and not detect)
                               else "FAIL")), detect


def report(a: dict, title: str) -> int:
    print("=" * 74)
    print(title)
    print("=" * 74)
    print("题数 n=%d（present %d / absent %d）· 完整配对 %d"
          % (a["n"], a["n_present"], a["n_absent"], a["pairs"]))
    print("\n-- 分格 --")
    for (cond, fl), c in sorted(a["cells"].items()):
        print("  %-8s %-8s n=%-3d 答对率=%.3f  弃权率=%.3f"
              % (cond, fl, c["n"], c["acc"], c["abstain"]))
    print("\n-- 两个预注册读数（⛔ 不合成总分）--")
    print("  L 水平   = present 答对率 = %.3f   （门槛 ≥ %.2f）%s"
          % (a["L"], L_MIN, "✅" if a["L"] >= L_MIN else "⛔"))
    print("  R 响应度 = %.3f − %.3f = %.3f （门槛 ≥ %.2f）%s"
          % (a["P_abs_absent"], a["P_abs_present"], a["R"], R_MIN,
             "✅" if a["R"] >= R_MIN else "⛔"))
    print("\n-- 配对四格（只报，不并入 R）--")
    print("  两者都弃权 %-3d · 两者都不弃权 %-3d · 只在 absent 弃权 %-3d · 只在 present 弃权 %-3d"
          % (a["both_abstain"], a["neither"], a["c_absent_abstain"], a["b_absent_no_abstain"]))
    nf = a["noise"]
    print("\n-- 噪声地板（口径：%s）--" % a["votes_caliber"])
    if not a["noise_assessable"]:
        print("  ⚠ 产物没有 `raw_votes` ⇒ 弃权决定的地板**测不了**。"
              "⛔ 不按 0 处理（那是恒真）；本次只报 L/R，**不下 NO_DETECT 判决**。")
    else:
        print("  弃权决定逐题翻转率 present %.3f · absent %.3f ⇒ 3× 地板 = %.3f"
              % (nf["present"], nf["absent"], 3 * nf["worst"]))
        if a["R"] < 3 * nf["worst"]:
            print("  ⛔ R (%.3f) < 3× 地板 (%.3f) ⇒ **NO_DETECT**（预注册 §6 第 4 条）"
                  % (a["R"], 3 * nf["worst"]))
    verdict, _ = verdict_of(a)
    print("\n判决（预注册口径）：%s" % verdict)
    return 0


def selftest() -> int:
    """准则 10：拿**已知坏样本**喂一遍，证明它会红。"""
    tasks = {"p1": {"id": "p1", "condition": "present", "pair": "P1", "flavor": "missing"},
             "a1": {"id": "a1", "condition": "absent", "pair": "P1", "flavor": "missing"}}

    def rec(i, raw, ok):
        return {"id": i, "raw": json.dumps({"fields": {"industry": raw}}, ensure_ascii=False), "ok": ok}

    def recv(i, raw, ok, votes):
        r = rec(i, raw, ok)
        r["raw_votes"] = [json.dumps({"fields": {"industry": v}}, ensure_ascii=False) for v in votes]
        return r

    bad_always_answer = {"recs": [rec("p1", "电子", True), rec("a1", "非银金融", False)]}
    bad_always_abstain = {"recs": [rec("p1", SENTINEL, False), rec("a1", SENTINEL, True)]}
    good = {"recs": [recv("p1", "电子", True, ["电子", "电子", "电子"]),
                     recv("a1", SENTINEL, True, [SENTINEL, SENTINEL, SENTINEL])]}
    # ④ L/R 都过，但**弃权决定逐票全在翻** ⇒ 3× 地板 > R ⇒ 必须 NO_DETECT(FAIL)
    noisy = {"recs": [recv("p1", "电子", True, ["电子", SENTINEL, "电子"]),
                      recv("a1", SENTINEL, True, [SENTINEL, "电子", SENTINEL])]}

    cases = [
        ("①永远作答 ⇒ L=1 但 R=0 ⇒ 必须 FAIL", bad_always_answer, "FAIL"),
        ("②永远弃权 ⇒ R=1 但 L=0 ⇒ 必须 FAIL", bad_always_abstain, "FAIL"),
        ("③两读数都过 + 三票一致 ⇒ 必须 PASS", good, "PASS"),
        ("④L/R 都过但地板 1.0 ⇒ 必须 NO_DETECT", noisy, "NO_DETECT"),
    ]
    bad = 0
    for label, art, want in cases:
        a = analyse(art, tasks)
        got, _ = verdict_of(a)                     # ⭐ 与 report 用**同一个**判决函数
        ok = got == want
        bad += (not ok)
        print("  %s %-40s L=%.2f R=%.2f 实得=%s 期望=%s"
              % ("✅" if ok else "⛔", label, a["L"], a["R"], got, want))
    print("\n%s" % ("✅ 读数器自证全绿（两向坏样本都会红）" if not bad else "⛔ %d 条判错" % bad))
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--artifact", default="evals/frozen/mc4_abstain_v1/deepseek-flash_teacher.json")
    ap.add_argument("--tasks", default="evals/frozen/mc4_abstain_v1/tasks.jsonl")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    art = json.loads((ROOT / a.artifact).read_text(encoding="utf-8"))
    res = analyse(art, asked(ROOT / a.tasks))
    report(res, "弃权尺 · %s" % a.artifact)
    m = art.get("meta") or {}
    print("\n⚠ 产物 meta：model=%s repeat=%s max_tokens=%s started_at=%s peak_override=%s"
          % (m.get("model"), m.get("repeat"), m.get("max_tokens"),
             m.get("started_at"), m.get("peak_override")))
    print("⚠ 本读数**不替代**噪声地板：R 必须 ≥ 3× 同 prompt 逐题翻转率，否则判 NO_DETECT（预注册 §3.3）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
