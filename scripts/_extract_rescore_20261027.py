# -*- coding: utf-8 -*-
"""用**尺 v2** 离线重判两臂（决定件 §13.1）。

⛔ 本件不跑模型、不调 API：老师用已落盘的 `votes[].cand`，学生用已落盘的 `raw` 重新 parse。
⭐ 为什么要重判：v1 有两个**放松**口子（`fields` 内层多余键不拦；金标 `依据语句=null` 时答真子串判绿），
   v2 是**事前**定下的严格叠加层（只会绿→红）。两个读数都要报，结论以 v2 为准。

用法：
  python -X utf8 scripts/_extract_rescore_20261027.py
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
D = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = D / "tasks_extract_20261027.jsonl"
TEA_IN = D / "teacher_extract_votes_v2_20261027.json"
STU_IN = D / "student_extract_20261027.json"
TEA_OUT = D / "teacher_extract_votes_v2_RESCORED_v2.json"
STU_OUT = D / "student_extract_RESCORED_v2.json"
# ⚠ v2 口径必须用**字节级快照**（修订前）：现行 `scripts/_extract_ruler_v2_20261027.py`
#   已被 2026-10-27 18:1x 的金额写法修复改动过 ⇒ 它不是预注册那个 v2。
SNAP = D / "_ruler_prefix_snapshot" / "scripts" / "_extract_ruler_v2_20261027.py"
SCORER = ("%s::score_v2（sha256 2265a34e…）" % SNAP.as_posix())



def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def run() -> int:
    sys.path.insert(0, str(REPO / "evals"))
    import run as H                      # noqa: E402  parse_json_reply（与两臂同一个解析器）
    # ⚠ 2026-10-27 订正：原先加载的是**现行** v2 模块，而那份在 18:1x 被修过金额写法
    #   ⇒ 跑出来的就不是「预注册的 v2」了，而产物里 `_scorer` 还写着同一个路径
    #   （同一个名字、两份字节 —— 准则 09 的典型）。改为加载**字节级快照**，
    #   并把快照 sha256 写进产物，让读数与代码一一对应。
    V2 = _load("_extract_ruler_v2", SNAP)

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    if not (TEA_IN.exists() and STU_IN.exists()):
        miss = [p.name for p in (TEA_IN, STU_IN) if not p.exists()]
        print("⛔ 未就绪：缺 %s" % "、".join(miss))
        return 2

    # ── 老师：逐票用 cand 重判 ──
    TJ = json.loads(TEA_IN.read_text(encoding="utf-8"))
    trows, flips_g2r, flips_r2g = [], 0, 0
    for r in TJ["per_task"]:
        t = tasks[r["id"]]
        gold = t["criteria"]["fields"]
        doc = t["input"].split("=== 公告正文 ===\n", 1)[-1]
        votes = []
        for v in r["votes"]:
            ok2, why2 = V2.score_v2(gold, v.get("cand"), doc) if v.get("cand") is not None \
                else (False, v.get("why") or {"_无候选": "未解析出 JSON"})
            old = bool(v.get("ok"))
            flips_g2r += (old and not ok2)
            flips_r2g += (ok2 and not old)
            votes.append({"ok": ok2, "why": why2, "cand": v.get("cand"),
                          "raw": v.get("raw"), "finish": v.get("finish"),
                          "reasoning_tokens": v.get("reasoning_tokens"), "_v1_ok": old})
        n_ok = sum(x["ok"] for x in votes)
        trows.append({"id": r["id"], "doc_symbol": r["doc_symbol"], "n_ok": n_ok,
                      "pass": n_ok >= 2, "_v1_pass": r.get("pass"), "votes": votes})
    TEA_OUT.write_text(json.dumps(
        {"_what": "尺 v2 离线重判（不重跑模型）", "_source": TEA_IN.name,
         "_scorer": SCORER,
         "n_tasks": len(trows), "n_pass_majority": sum(r["pass"] for r in trows),
         "per_task": trows}, ensure_ascii=False, indent=1), encoding="utf-8")

    # ── 学生：从 raw 重新 parse 再判 ──
    SJ = json.loads(STU_IN.read_text(encoding="utf-8"))
    srows, s_g2r, s_r2g = [], 0, 0
    for r in SJ["per_task"]:
        t = tasks[r["id"]]
        gold = t["criteria"]["fields"]
        doc = t["input"].split("=== 公告正文 ===", 1)[-1]
        raw = r.get("raw")
        cand = H.parse_json_reply(raw) if isinstance(raw, str) else None
        ok2, why2 = V2.score_v2(gold, cand, doc) if cand is not None \
            else (False, {"_解析": "回复不是 JSON"})
        old = bool(r.get("pass"))
        s_g2r += (old and not ok2)
        s_r2g += (ok2 and not old)
        srows.append({**{k: v for k, v in r.items() if k not in ("pass", "fields_ok")},
                      "pass": ok2, "fields_ok": why2, "_v1_pass": old})
    STU_OUT.write_text(json.dumps(
        {"_what": "尺 v2 离线重判（不重跑模型）", "_source": STU_IN.name,
         "_scorer": SCORER,
         "n_tasks": len(srows), "n_pass": sum(r["pass"] for r in srows),
         "per_task": srows}, ensure_ascii=False, indent=1), encoding="utf-8")

    n = len(trows)
    print("重判完成（⛔ 没有重跑任何模型）")
    print("  老师 %d/%d = %.1f%%  （v1 读数为 5 票判据前的原值；绿→红 %d 票 / 红→绿 %d 票）"
          % (sum(r["pass"] for r in trows), n, 100 * sum(r["pass"] for r in trows) / n,
             flips_g2r, flips_r2g))
    print("  学生 %d/%d = %.1f%%  （绿→红 %d 题 / 红→绿 %d 题）"
          % (sum(r["pass"] for r in srows), n, 100 * sum(r["pass"] for r in srows) / n,
             s_g2r, s_r2g))
    print("  落盘：%s · %s" % (TEA_OUT.name, STU_OUT.name))
    if flips_r2g or s_r2g:
        print("⛔ 出现「红→绿」⇒ v2 不是严格叠加层，违背设计，必须查")
        return 3
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(run())
