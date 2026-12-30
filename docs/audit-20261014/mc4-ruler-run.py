# -*- coding: utf-8 -*-
"""通用尺子跑批器 —— 把某一个 ruler 目录喂给一个云端模型，用**真** `SCORERS` 逐题判分。

用途：① 现在 = 给老师（deepseek-flash）跑 **负对照**（证明新硬尺**没饱和**，准则 10）；
      ② 以后 = 给学生（本地蒸馏模型）跑同一把尺，配对出 Δ。

⛔ 只读 ruler 目录；输出只落自己的文件（`<model>_<tag>.json`）。
⛔ 不联网除 API · ⛔ 只打 key 长度，⛔ 永不打印值 · ⛔ 不写生产库。

用法：
  python -X utf8 docs/audit-20261014/mc4-ruler-run.py \
      --dir logs/tmp/_mc4/hard_ruler_v1 --model deepseek-flash --tag teacher
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import json
import pathlib
import re
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent if HERE.name == "audit-20261014" else HERE.parent
sys.path.insert(0, str(ROOT / "evals"))
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS, tools_hint  # noqa: E402


def _preflight(rows: list) -> None:
    """⛔ **工具 schema 取不到 ⇒ 立刻死**。

    2026-10-19 实伤：`python`（3.14.6）没有 `structlog` ⇒ `tools_hint()` 静默返回
    「（取工具 schema 失败：No module named 'structlog'）」→ prompt 里**根本没有工具清单**
    ⇒ 模型自己编工具名（`get_industry_constituents` / `get_stock_daily` …）
    ⇒ tool_call 从 237/240 塌到 39/240，而**整份报告看起来完全正常**。
    ⇒ 判据：任何 tool_call 题存在时，schema 必须是**真的**；否则拒绝出数。
    """
    if not any(t.get("type") == "tool_call" for t in rows):
        return
    h = tools_hint()
    if h.startswith("（取工具 schema 失败"):
        raise SystemExit(
            "⛔ tools_hint 取不到真实 schema ⇒ 这份卷的 tool_call 测的是「猜 API 名」，不是能力；"
            "换一个能 import structlog 的解释器（实测 3.11.9 可；3.14.6 不可）。"
            "原始错误：%s" % h)


def _key() -> str:
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env.get("DEEPSEEK_API_KEY", "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--tag", default="run")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--repeat", type=int, default=1, help="每题的重复次数（取多数票）")
    ap.add_argument("--max-tokens", type=int, default=3000,
                    help="⚠ 必须与【冻结 eval】一致：evals/run.py MAX_TOKENS=3000。"
                         "deepseek-flash 是【推理模型】，400 会让 reasoning 吃掉预算 ⇒ 截断成非 JSON（假失败）")
    a = ap.parse_args()

    d = pathlib.Path(a.dir)
    rows = [json.loads(l) for l in (d / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    _preflight(rows)
    key = _key()
    print(f"ruler={d}  n={len(rows)}  model={a.model}  key_len={len(key)}  repeat={a.repeat}"
          f"  max_tokens={a.max_tokens}")

    def ask(t: dict) -> tuple[str, str]:
        body = {"model": a.model, "max_tokens": a.max_tokens, "temperature": 0.0,
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": build_prompt(t)}]}
        req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Authorization": "Bearer " + key})
        err = ""
        for _ in range(3):
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    ch = json.loads(r.read().decode())["choices"][0]
                return ch["message"]["content"], ch.get("finish_reason", "")
            except Exception as e:  # noqa: BLE001
                time.sleep(2)
                err = str(e)
        return "__ERR__" + err, "error"

    def score_one(t: dict) -> dict:
        res = [ask(t) for _ in range(a.repeat)]
        raws = [x[0] for x in res]
        fins = [x[1] for x in res]
        oks, whys, tools = [], [], []
        for raw in raws:
            resp = parse_json_reply(raw) if not raw.startswith("__ERR__") else None
            if resp is None:
                ok, why = False, ("ERR:" + raw[:30] if raw.startswith("__ERR__") else "非JSON:" + raw[:40])
                tools.append("<nonJSON>")
            else:
                ok, why = SCORERS[t["type"]](resp, t["criteria"])
                tools.append(resp.get("tool") if isinstance(resp, dict) else "<nonJSON>")
            oks.append(bool(ok))
            whys.append(why)
        maj = sum(oks) * 2 > len(oks)
        # ⚠ 报告口径一致性：why/raw 只对【判决成立的那一方】有意义
        #   ⇒ 取【多数票里第一个与 maj 同侧】的那一票，⛔ 不用 raws[0]（它可能是反侧的一票,
        #     会让人看到「命中 args_any」却 ok=False ⇒ 误判成 scorer 坏了）
        idx = next((i for i, o in enumerate(oks) if o == maj), 0)
        return {"id": t["id"], "type": t["type"], "pair": t.get("pair", ""),
                "sub_axis": t.get("sub_axis", ""), "gold_tool": t.get("gold_tool", ""),
                "distractor_tool": t.get("distractor_tool", ""),
                "ok": maj, "ok_votes": oks, "tools_votes": tools, "finish_votes": fins,
                "why": whys[idx] if whys else "", "raw": raws[idx][:200]}

    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(score_one, rows))
    dt = time.time() - t0

    def acc(key_fn):
        c_ok, c_n = collections.Counter(), collections.Counter()
        for r in recs:
            k = key_fn(r)
            c_ok[k] += int(r["ok"])
            c_n[k] += 1
        return c_ok, c_n

    print(f"\n=== 逐类型 ===")
    c_ok, c_n = acc(lambda r: r["type"])
    for k in sorted(c_n):
        print(f"  {k:12s} {c_ok[k]:3d}/{c_n[k]:3d} = {100 * c_ok[k] / c_n[k]:5.1f}%")
    tot_ok, tot = sum(c_ok.values()), sum(c_n.values())
    print(f"  {'TOTAL':12s} {tot_ok:3d}/{tot:3d} = {100 * tot_ok / tot:5.2f}%")

    print(f"\n=== tool_call 逐对 ===")
    c_ok, c_n = acc(lambda r: r["pair"] if r["type"] == "tool_call" else None)
    for k in sorted(x for x in c_n if x):
        print(f"  {k:16s} {c_ok[k]:3d}/{c_n[k]:3d} = {100 * c_ok[k] / c_n[k]:5.1f}%")

    print(f"\n=== tool_call 逐子轴 ===")
    c_ok, c_n = acc(lambda r: r["sub_axis"] if r["type"] == "tool_call" else None)
    for k in sorted(x for x in c_n if x):
        print(f"  {k:16s} {c_ok[k]:3d}/{c_n[k]:3d} = {100 * c_ok[k] / c_n[k]:5.1f}%")

    out = d / f"{a.model.replace('/', '_')}_{a.tag}.json"
    out.write_text(json.dumps({"meta": {"dir": str(d), "model": a.model, "repeat": a.repeat,
                                        "n": len(recs), "secs": round(dt, 1)},
                               "recs": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n落盘 {out}  用时 {dt:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
