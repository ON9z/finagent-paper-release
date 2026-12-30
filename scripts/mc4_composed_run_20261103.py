# -*- coding: utf-8 -*-
"""`mc4_composed_v1` 的两轮执行器：第 1 轮出工具调用 → 执行端真跑工具 → 第 2 轮出答案。

预注册：`docs/research/marathon-20261103/PREREG-COMPOSED-FACE-20261103.md`

⛔ 三条不许越：
  ① `end_date` 由**执行端注入**（= 题面的 asof），⛔ 用模型的、⛔ 用 today()。
  ② 模型给的 `days` **原样用**，⛔ 不代它改成 20（改了就是把一条真红洗成绿）。
  ③ 发 API 前必须过 `_quiet_hours.gate`；`--selftest` 只验闸不发调用。

用法
----
    "$PYV" -X utf8 scripts/mc4_composed_run_20261103.py --selftest
    "$PYV" -X utf8 scripts/mc4_composed_run_20261103.py --workers 6
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "logs/tmp/_mc4"))

from _quiet_hours import gate, peak_now            # noqa: E402
from run import SYSTEM, parse_json_reply            # noqa: E402

from scripts.mc4_composed_eval_20261103 import OUT, score   # noqa: E402

MODEL = "deepseek-flash"
MAXTOK = 3000
ALLOWED_ARGS = ("symbol", "days")            # ⛔ 只接受工具 schema 里声明的这两个


def _key() -> str:
    env = {}
    for line in (REPO / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env.get("DEEPSEEK_API_KEY", "")


def ask(key: str, messages: list, timeout: int = 600) -> dict:
    body = {"model": MODEL, "max_tokens": MAXTOK, "temperature": 0.0, "messages": messages}
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def exec_tool(args: dict, asof: str) -> tuple[dict, str]:
    """真跑工具。返回 (结果 dict, 执行说明)。⛔ 不代填、⛔ 不改 days。"""
    from datetime import date
    from src.agent.tools.market_query import query_market_data

    if not isinstance(args, dict):
        return {"error": "args 不是对象"}, "args 非法"
    extra = {k: v for k, v in args.items() if k not in ALLOWED_ARGS}
    clean = {k: v for k, v in args.items() if k in ALLOWED_ARGS}
    if "symbol" not in clean:
        return {"error": "缺少 symbol，执行端不代填"}, "缺 symbol"
    try:
        res = query_market_data(**clean, end_date=date.fromisoformat(asof))
    except Exception as e:                        # noqa: BLE001
        return {"error": "%s: %s" % (type(e).__name__, str(e)[:120])}, "工具抛错"
    note = "days=%s" % clean.get("days", "(默认 60)")
    if extra:
        note += " · 忽略多余参数 %s" % sorted(extra)
    return res, note


def one(task: dict, gold: dict, key: str) -> dict:
    rec = {"id": task["id"], "type": task["type"], "symbol": task["symbol"]}
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": task["prompt"]}]
    # ── 第 1 轮 ──
    try:
        j1 = ask(key, msgs)
        raw1 = j1["choices"][0]["message"].get("content") or ""
        r1 = parse_json_reply(raw1)
    except Exception as e:                        # noqa: BLE001
        rec.update({"ok": False, "why": "第1轮异常 %s" % type(e).__name__, "stage": "r1_err"})
        return rec
    rec["raw1"] = raw1
    if not isinstance(r1, dict) or "tool" not in r1:
        rec.update({"ok": False, "why": "第1轮非工具调用: " + raw1[:60], "stage": "r1_bad",
                    "tool_ok": False})
        return rec
    tool_name = r1.get("tool")
    args = r1.get("args") or {}
    rec["tool_name"] = tool_name
    rec["tool_args"] = args
    tool_ok = (tool_name == "query_market_data"
               and str(args.get("symbol", "")).strip() == task["symbol"])
    rec["tool_ok"] = tool_ok
    # ── 执行 ──
    if tool_name != "query_market_data":
        res, note = {"error": "未知工具 %r，执行端只接 query_market_data" % tool_name}, "未知工具"
    else:
        res, note = exec_tool(args, task["asof"])
    rec["exec_note"] = note
    # ── 第 2 轮 ──
    payload = json.dumps(res, ensure_ascii=False)
    if len(payload) > 6000:                       # 防爆：只截断给模型看的那份
        payload = payload[:6000] + "…(截断)"
    msgs.append({"role": "assistant", "content": raw1})
    msgs.append({"role": "user",
                 "content": "工具返回：\n" + payload + "\n\n" + task["followup"]})
    try:
        j2 = ask(key, msgs)
        raw2 = j2["choices"][0]["message"].get("content") or ""
        r2 = parse_json_reply(raw2)
        u = j2.get("usage") or {}
        det = u.get("completion_tokens_details") or {}
    except Exception as e:                        # noqa: BLE001
        rec.update({"ok": False, "why": "第2轮异常 %s" % type(e).__name__, "stage": "r2_err"})
        return rec
    rec.update({"raw2": raw2, "finish_reason": j2["choices"][0].get("finish_reason") or "",
                "completion_tokens": u.get("completion_tokens"),
                "reasoning_tokens": det.get("reasoning_tokens"),
                "prompt_tokens": u.get("prompt_tokens"),
                "usage_present": bool(u)})
    ans = r2.get("answer") if isinstance(r2, dict) else None
    ok, why = score(ans, gold["gold"], task["type"])
    rec.update({"ok": bool(ok), "why": why, "answer": ans, "stage": "ok"})
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=str(REPO / "logs/tmp/_mc4/mc4_composed_v1_teacher.json"))
    a = ap.parse_args()

    key = _key()
    print("key_len =", len(key), " (⛔ 不打印值)")
    pk = peak_now()
    print("peak_now =", pk)
    if a.selftest:
        rc = gate(allow_peak=False, calls=0, who="selftest")
        print("gate(allow_peak=False) →", rc, "(None = 放行)")
        return 0 if (key and rc is None) else 2
    if not key:
        print("⛔ 没有 key")
        return 2

    tasks = [json.loads(x) for x in
             (OUT / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.limit:
        tasks = tasks[:a.limit]
    # ⚠ 两轮协议 ⇒ 每题最多 2 次调用；闸按这个数报
    if gate(allow_peak=False, calls=2 * len(tasks), who="mc4_composed_v1") is not None:
        print("⛔ 静默时段闸拒绝（峰时）—— 不跑")
        return 2
    golds = {json.loads(x)["id"]: json.loads(x) for x in
             (OUT / "gold.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
    print("题数 =", len(tasks))

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(lambda t: one(t, golds[t["id"]], key), tasks))

    n = len(recs)
    okn = sum(1 for r in recs if r.get("ok") is True)
    by = {}
    for r in recs:
        d = by.setdefault(r["type"], [0, 0]); d[0] += 1; d[1] += int(r.get("ok") is True)
    print("总分 %d/%d = %.2f%%" % (okn, n, 100.0 * okn / max(n, 1)))
    for k in sorted(by):
        print("  %-3s %3d/%3d = %.1f%%" % (k, by[k][1], by[k][0], 100.0 * by[k][1] / by[k][0]))
    print("工具调用正确 = %d/%d" % (sum(1 for r in recs if r.get("tool_ok")), n))

    out = pathlib.Path(a.out)
    out.write_text(json.dumps({
        "meta": {"ruler": "mc4_composed_v1", "model": MODEL, "max_tokens": MAXTOK,
                 "temperature": 0.0, "n": n, "by_type": by, "ok": okn,
                 "tool_ok": sum(1 for r in recs if r.get("tool_ok")),
                 "peak_now": pk, "gated": True},
        "recs": recs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("→", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
