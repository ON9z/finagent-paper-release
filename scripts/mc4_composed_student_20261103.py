# -*- coding: utf-8 -*-
"""`mc4_composed_v1` 的**学生侧**执行器：本地 7B + adapter，两轮协议，逐题落盘。

预注册：`docs/research/marathon-20261103/PREREG-COMPOSED-FACE-20261103.md`
⛔ 本文件是**新文件**；不改 `evals/**`、不改训练器、不改任何在跑的臂。

与老师侧（`mc4_composed_run_20261103.py`）**逐项对齐的三件事**
--------------------------------------------------------------
① `end_date` 由执行端注入（= 题面 asof）。⛔ 不用模型的、⛔ 不用 today()。
② 模型给的 `days` **原样用**；它调出什么表就按什么表算，⛔ 不代改成 20。
③ 判分器**同一个**（`score` 从 `mc4_composed_eval_20261103` 导入），⛔ 不另写一个。

三条本侧独有的
--------------
④ **基座自断言**：adapter_config.base_model 必须含 `7B`，且与 `--snapshot` 同源；
   不成立就 rc=3 退出（3B 引擎装 7B adapter 会照常跑出正常外观的垃圾）。
⑤ **显存闸**：加载前量 `torch.cuda.mem_get_info()`，空闲 < 9 GiB 就 rc=7 退出，
   ⛔ 不与训练抢卡。
⑥ **首读不出判决词**（预注册 S1）：只打印分型与失败形态，⛔ 不打印「通过/超越」。

用法
----
    "$PYV" -X utf8 scripts/mc4_composed_student_20261103.py --selftest
    "$PYV" -X utf8 scripts/mc4_composed_student_20261103.py \
        --adapter logs/tmp/_mc4/arms_v7exp_20261102/s20261019 --arm R_nf4 --max-new 1024
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "scripts"))

SNAP7B = ("D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/"
          "a09a35458c702b33eeacc393d103063234e8bc28")
OUT = REPO / "evals/frozen/mc4_composed_v1"
# ⑤ 显存闸的常数 —— 2026-11-03 修：原写死 9.0 GiB，在**本机永远不可能满足**
#    本机卡 total = 8188 MiB = 8.00 GiB ⇒ 旧闸恒 rc=7，且打印「训练在跑」= **恒假 + 误诊**
#    （准则 6：判据在什么输入下会为假？—— 答不出 ⇒ 它可能恒假）。
#    声明意图是「⛔ 不与训练抢卡」，不是「要 9 GiB」⇒ 按【卡总盘的比例】表达才对：
#    训练在跑时本机空闲只剩 ~0.1 GiB，而空卡时 ~7.9 GiB。
MIN_FREE_FRAC = 0.90          # 取 total 的这个比例
MIN_FREE_GIB_CAP = 9.0        # 大卡上仍不超过 9 GiB


def gate_need(total_bytes: int) -> float:
    """显存闸的门槛（GiB）。⛔ 必须 **严格小于本卡总量** —— 否则这道闸永远为假。"""
    return min(MIN_FREE_GIB_CAP, MIN_FREE_FRAC * total_bytes / 2 ** 30)


def load_tasks():
    t = [json.loads(x) for x in (OUT / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    g = {json.loads(x)["id"]: json.loads(x) for x in
         (OUT / "gold.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
    return t, g


def _read_base(d: dict) -> str:
    """⭐ PEFT 真实写的是 `base_model_name_or_path`；`base_model` 只作旧夹具兜底。

    ⚠ 2026-11-03 实伤：这里原先只读 `base_model` ⇒ 真实 adapter 恒得 `''`，
      而 selftest 的夹具**正好写的就是** `base_model` ⇒ 夹具绿、生产红（负控建在了
      闸不读的坐标上）。⇒ 现在夹具必须同时覆盖**两种键名**。
    """
    return (d.get("base_model_name_or_path") or d.get("base_model") or "")


def _norm(p: str) -> str:
    return p.replace("\\", "/").rstrip("/").lower()


def assert_base(adapter: pathlib.Path, snapshot: str | None = None) -> str:
    """④ 基座自断言（**双向**）：必须含 `7B`，且与 `--snapshot` **同源**。返回基座原文。"""
    cfg = adapter / "adapter_config.json"
    if not cfg.is_file():
        raise SystemExit("⛔ %s 缺 adapter_config.json" % adapter)
    base = _read_base(json.loads(cfg.read_text(encoding="utf-8")))
    print("  adapter base =", base)
    if "7B" not in base:
        raise SystemExit("⛔ 基座不是 7B（%r）⇒ 停" % base)
    if snapshot is not None and _norm(base) != _norm(snapshot):
        raise SystemExit("⛔ 基座与 --snapshot 不同源：adapter=%r snapshot=%r" % (base, snapshot))
    return base


def _gen_msgs(model, tok, msgs, max_new):
    """⭐ 与 `exam_v4_student_eval.gen` **同一组生成参数**（greedy、同一 pad 兜底），
    唯一区别是本函数收**完整 message 列表** —— 第 2 轮是多轮的，那边的 system+user 签名装不下。
    ⚠ 截断判据用**生成长度顶到上限**，⛔ 不用「没有 EOS」（见该文件 `:89-91` 的同一理由）。"""
    import torch
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(text, return_tensors="pt").input_ids.to(model.device)
    with torch.no_grad():
        out = model.generate(ids, do_sample=False, max_new_tokens=max_new,
                             pad_token_id=tok.pad_token_id or tok.eos_token_id)
    new = out[0][ids.shape[1]:]
    n_out = int(new.shape[0])
    return (tok.decode(new, skip_special_tokens=True),
            "length" if n_out >= max_new else "stop", n_out, int(ids.shape[1]))


def two_round(model, tok, task, gold, max_new):
    from mc4_composed_run_20261103 import exec_tool
    from run import SYSTEM, parse_json_reply
    from mc4_composed_eval_20261103 import score

    rec = {"id": task["id"], "type": task["type"], "symbol": task["symbol"]}
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": task["prompt"]}]
    raw1, fin1, n1, i1 = _gen_msgs(model, tok, msgs, max_new)
    rec.update({"raw1": raw1, "fin1": fin1, "n1": n1, "in1": i1})
    r1 = parse_json_reply(raw1)
    if not isinstance(r1, dict) or "tool" not in r1:
        rec.update({"ok": False, "tool_ok": False, "why": "第1轮非工具调用", "stage": "r1_bad"})
        return rec
    tool_name, args = r1.get("tool"), (r1.get("args") or {})
    rec.update({"tool_name": tool_name, "tool_args": args})
    rec["tool_ok"] = (tool_name == "query_market_data"
                      and str(args.get("symbol", "")).strip() == task["symbol"])
    if tool_name != "query_market_data":
        res, note = {"error": "未知工具 %r" % tool_name}, "未知工具"
    else:
        res, note = exec_tool(args, task["asof"])
    rec["exec_note"] = note
    payload = json.dumps(res, ensure_ascii=False)
    if len(payload) > 6000:
        payload = payload[:6000] + "…(截断)"
    msgs.append({"role": "assistant", "content": raw1})
    msgs.append({"role": "user", "content": "工具返回：\n" + payload + "\n\n" + task["followup"]})
    raw2, fin2, n2, i2 = _gen_msgs(model, tok, msgs, max_new)
    rec.update({"raw2": raw2, "fin2": fin2, "n2": n2, "in2": i2})
    r2 = parse_json_reply(raw2)
    ans = r2.get("answer") if isinstance(r2, dict) else None
    ok, why = score(ans, gold["gold"], task["type"])
    rec.update({"ok": bool(ok), "why": why, "answer": ans, "stage": "ok"})
    return rec


def selftest() -> int:
    """零 GPU：只验 ① 基座自断言的**两个方向** ② 判分器接线 ③ 任务数/分型计数闭合。"""
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d)
        # ⭐ 夹具必须覆盖**两种键名** + **同源/不同源** 两个方向（准则 5 / 10）
        #   ⚠ 2026-11-03 实伤：原夹具只写 `base_model`（闸原先也只读它）⇒ 真实 adapter 恒空。
        cases = (
            ("peft7b", {"base_model_name_or_path": "Qwen/Qwen2.5-7B-Instruct"}, None, True),
            ("peft3b", {"base_model_name_or_path": "Qwen/Qwen2.5-3B-Instruct"}, None, False),
            ("legacy7b", {"base_model": "Qwen/Qwen2.5-7B-Instruct"}, None, True),
            ("empty", {}, None, False),
            # 同为 7B 但**不是 --snapshot 那一份** ⇒ 必须红（单向断言对它失明）
            ("other7b", {"base_model_name_or_path": "Qwen/Qwen2.5-7B-Instruct"},
             "Qwen/Qwen2.5-7B-Instruct-v2", False),
            ("same7b", {"base_model_name_or_path": "Qwen/Qwen2.5-7B-Instruct"},
             "qwen/qwen2.5-7b-instruct/", True),
        )
        for name, cfg, snap, want in cases:
            q = p / name
            q.mkdir()
            (q / "adapter_config.json").write_text(json.dumps(cfg), encoding="utf-8")
            try:
                assert_base(q, snap)
                got = True
            except SystemExit:
                got = False
            ok = (got is want)
            bad += 0 if ok else 1
            print("  %-14s got=%-5s want=%-5s %s" % ("基座断言 " + name, got, want, "OK" if ok else "⛔FAIL"))
    t, g = load_tasks()
    from mc4_composed_eval_20261103 import score
    by = {}
    for x in t:
        by[x["type"]] = by.get(x["type"], 0) + 1
        assert x["id"] in g, x["id"]
    print("  任务 %d → %s ；gold 覆盖 %d/%d" % (len(t), by, len(g), len(t)))
    cases = [("C1 对", score(g[t[0]["id"]]["gold"], g[t[0]["id"]]["gold"], t[0]["type"])[0], True),
             ("C1 错", score("1999-01-01", g[t[0]["id"]]["gold"], t[0]["type"])[0], False)]
    for name, got, want in cases:
        ok = (got is want)
        bad += 0 if ok else 1
        print("  %-12s got=%-5s want=%-5s %s" % (name, got, want, "OK" if ok else "⛔FAIL"))
    # ⑤ 显存闸：**双向夹逼**（准则 5）—— 两个方向都要覆盖，单向对「放松」那一侧失明
    TOTAL = 8188 * 2 ** 20                      # 本机实测 total（nvidia-smi）
    need = gate_need(TOTAL)
    cases = [("闸·空卡必放行", 7.9 >= need, True),      # 空卡 ~7.9 GiB free ⇒ 必须**能过**
             ("闸·训练中必拦", 0.1 >= need, False),    # 训练在跑 free ~0.1 GiB ⇒ 必须**拦住**
             ("闸·低于总盘", need < TOTAL / 2 ** 30, True)]
    for name, got, want in cases:
        ok = (got is want)
        bad += 0 if ok else 1
        print("  %-14s got=%-5s want=%-5s %s" % (name, got, want, "OK" if ok else "⛔FAIL"))
    print("  （闸 = %.2f GiB / 总盘 %.2f GiB）" % (need, TOTAL / 2 ** 30))
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过（已知坏样本确实变红）")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default="")
    ap.add_argument("--snapshot", default=SNAP7B)
    ap.add_argument("--arm", default="R_nf4")
    ap.add_argument("--max-new", type=int, default=1024)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--min-free-gib", type=float, default=0.0,
                    help="0 = 按卡总量自动定（min(CAP, FRAC×total)）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=str(REPO / "logs/tmp/_mc4/mc4_composed_v1_student.json"))
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if not a.adapter:
        print("⛔ 缺 --adapter")
        return 2
    adapter = pathlib.Path(a.adapter)
    assert_base(adapter, a.snapshot)

    import torch
    from transformers import AutoTokenizer
    if not torch.cuda.is_available():
        print("⛔ CUDA 不可用")
        return 7
    free, total = torch.cuda.mem_get_info()
    free_gib, total_gib = free / 2 ** 30, total / 2 ** 30
    need = a.min_free_gib if a.min_free_gib > 0 else gate_need(total)
    print("  VRAM free = %.2f / %.2f GiB（闸 = %.2f GiB）" % (free_gib, total_gib, need))
    if free_gib < need:                               # ⑤ 不与训练抢卡
        print("⛔ 空闲 %.2f < 闸 %.2f GiB ⇒ 不加载" % (free_gib, need))
        return 7

    from exam_v4_student_eval import build_model
    from transformers import BitsAndBytesConfig
    model = build_model(a.arm, str(adapter), torch, BitsAndBytesConfig, a.snapshot)
    tok = AutoTokenizer.from_pretrained(a.snapshot)

    tasks, golds = load_tasks()
    if a.limit:
        tasks = tasks[:a.limit]
    print("  题数 =", len(tasks), "| arm =", a.arm, "| max_new =", a.max_new)

    recs, t0 = [], time.time()
    for i, t in enumerate(tasks, 1):
        recs.append(two_round(model, tok, t, golds[t["id"]], a.max_new))
        if i % 20 == 0 or i == len(tasks):
            ok = sum(1 for r in recs if r.get("ok") is True)
            print("  %d/%d  ok=%d  %.1fs" % (i, len(tasks), ok, time.time() - t0), flush=True)

    n = len(recs)
    okn = sum(1 for r in recs if r.get("ok") is True)
    by = {}
    for r in recs:
        d = by.setdefault(r["type"], [0, 0]); d[0] += 1; d[1] += int(r.get("ok") is True)
    # ⚠ 预注册 S1：首读只贴分型与失败形态，⛔ 不出判决词
    print("  —— 分型（首读，无判决词）——")
    for k in sorted(by):
        print("  %-3s %3d/%3d = %.1f%%" % (k, by[k][1], by[k][0], 100.0 * by[k][1] / by[k][0]))
    print("  工具调用正确 = %d/%d" % (sum(1 for r in recs if r.get("tool_ok")), n))
    shapes = {}
    for r in recs:
        s = r.get("stage") if r.get("ok") is not True else "ok"
        shapes[s] = shapes.get(s, 0) + 1
    print("  失败形态 =", shapes)

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "meta": {"ruler": "mc4_composed_v1", "side": "student", "arm": a.arm,
                 "adapter": str(adapter), "snapshot": a.snapshot, "max_new": a.max_new,
                 "n": n, "ok": okn, "by_type": by, "shapes": shapes,
                 "tool_ok": sum(1 for r in recs if r.get("tool_ok")),
                 "ts": time.strftime("%F %T"), "verdict_words": "none (prereg S1)"},
        "recs": recs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("→", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
