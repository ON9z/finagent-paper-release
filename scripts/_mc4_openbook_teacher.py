# -*- coding: utf-8 -*-
"""开卷题集的老师基线（i问财）：同题、同金标，fast / deep 两档。

- 题集 logs/tmp/_mc4/_openbook_tasks.jsonl（每类前 N 条，与 _mc4_openbook_eval 同一选取）；
- fast：30 条（10/类）；deep：multi-hop+calc 各 10（=20，正好今日深度额度）；
- 逐条记账（_iwencai_quota 自带）、断点续跑（同 id+mode 跳过）；
- 判分口径与学生评测一致（0.5% 容差 + strict 复核）。
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import time

sys.path.insert(0, r"C:/Users/<USER>\finagent\logs\tmp\_mc4")
from _iwencai_quota import ask_chat  # noqa: E402

TASKS = pathlib.Path("logs/tmp/_mc4/_openbook_tasks.jsonl")
OUT = pathlib.Path("logs/tmp/_mc4/_openbook_teacher.jsonl")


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
    nums = re.findall(r"-?\d+(?:\.\d+)?", ans or "")
    tol = max(0.005, 0.005 * abs(gold))
    m = re.search(r"保留(\d)位", question or "")
    ok = ok_s = False
    for x in nums:
        if re.fullmatch(r"\d{6}", x):
            continue
        v = float(x)
        if abs(v - gold) <= tol:
            ok = True
        if m and round(v, int(m.group(1))) == round(gold, int(m.group(1))):
            ok_s = True
    return ok, (ok_s if m else ok)


def main() -> int:
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    mode = sys.argv[2] if len(sys.argv) > 2 else "fast"
    # 账本默认上限 40 是「选股 50/日」时代的旧帽子；chat 的真正额度按用户口径
    # （今日剩余快速 164 / 深度 20）。这里显式抬高总帽，以免 deep 阶段被 40 卡住。
    cap = int(sys.argv[3]) if len(sys.argv) > 3 else None
    # "evidence"：同题 + 把 DB 行贴进题面（与学生的开卷臂同信息预算）
    with_ev = len(sys.argv) > 4 and sys.argv[4] == "evidence"
    mk_mode = mode + ("_ev" if with_ev else "")
    tpath = pathlib.Path(sys.argv[5]) if len(sys.argv) > 5 else TASKS
    opath = pathlib.Path(sys.argv[6]) if len(sys.argv) > 6 else OUT
    tasks = [json.loads(l) for l in tpath.read_text(encoding="utf-8").splitlines() if l.strip()]
    kinds = list(dict.fromkeys(t["kind"] for t in tasks))
    sel = []
    for k in kinds:
        sel.extend([t for t in tasks if t["kind"] == k][:per])
    if mode == "deep":
        sel = [t for t in sel if t["kind"] in ("multi-hop", "calc")]
    done = set()
    if opath.exists():
        for l in opath.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(l)
                done.add((r["id"], r["mode"]))
            except Exception:
                pass
    n_ok = n_all = 0
    for t in sel:
        if (t["id"], mk_mode) in done:
            continue
        q = t["question"]
        if with_ev:
            ev = "\n".join(f"{s.get('table')} | code={s.get('code')} | date={s.get('date','')} | "
                           f"field={s.get('field','')} | value={s.get('value','')}"
                           for s in t["sources"])
            q = q + "\n\n给定数据（请只依据这些数据回答，不要使用其他来源）：\n" + ev
        try:
            r = ask_chat(q, limit=cap, deep=(mode == "deep"))
        except SystemExit as e:
            print("QUOTA_STOP", e, flush=True)
            break
        txt = r.get("text", "")
        ok, ok_s = match(txt, t["gold"], t["question"])
        rec = {"id": t["id"], "kind": t["kind"], "mode": mk_mode, "question": t["question"],
               "gold": t["gold"], "answer": (txt or "")[:4000], "ok": ok, "strict": ok_s,
               "has_code": t["code"] in (txt or ""), "cached": r.get("cached", False),
               "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with opath.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        n_all += 1
        n_ok += int(ok)
        u = "" if r.get("cached") else " used=%s/%s" % (r.get("used"), r.get("limit"))
        print(t["id"], t["kind"], "ok", ok, "strict", ok_s, "code", rec["has_code"],
              "len", len(txt or ""), u, flush=True)
    print("SUMMARY", json.dumps({"mode": mk_mode, "n": n_all, "ok": n_ok,
                                 "rate": round(n_ok / n_all, 3) if n_all else None},
                                ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
