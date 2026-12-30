# -*- coding: utf-8 -*-
"""开卷评测：闭卷 / 开卷 / 错上下文三臂；EM（数值容差 0.5% 或 0.01）+ source-independence。

- 题集：logs/tmp/_mc4/_openbook_tasks.jsonl（149：lookup/multi-hop/calc）；
- 证据 = 题目的 sources 渲染成「表/行/字段/值」上下文；
- 错上下文 = 另一题的证据（同形状、换内容）；
- source-independence：开卷对 + 错上下文也对 ⇒ 靠记忆，不算开卷能力。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re

import torch

SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是严谨的金融数据助手。只依据给定证据回答；证据不足写「无法确认」。只输出答案。"


def render_sources(sources: list) -> str:
    lines = []
    for s in sources:
        lines.append(f"{s.get('table')} | code={s.get('code')} | date={s.get('date','')} | "
                     f"field={s.get('field','')} | value={s.get('value','')}")
    return "\n".join(lines)


def match(ans: str, gold, question: str = "") -> tuple[bool, bool]:
    """返回 (ok, ok_strict)。

    - 字符串金标（代码/行业名）：子串命中；
    - 数值金标：ok = 答案里任一数字在 0.5% 容差内（预注册口径）；
      ok_strict = 题面写了「保留N位」时按该精度四舍五入后相等（抓操作数回声/错算），
      否则 strict := ok。
    ⛔ 6 位代码不参与数值比对（防「代码恰好等于金标」）。
    """
    if ans is None or gold is None:
        return False, False
    if isinstance(gold, str):
        hit = str(gold) in ans
        return hit, hit
    try:
        gold = float(gold)
    except Exception:
        return False, False
    nums = [x for x in re.findall(r"-?\d+(?:\.\d+)?", ans or "")]
    if not nums:
        return False, False
    tol = max(0.005, 0.005 * abs(gold))
    m = re.search(r"保留(\d)位", question or "")
    ok = ok_s = False
    for x in nums:
        if re.fullmatch(r"\d{6}", x):
            continue
        try:
            v = float(x)
        except Exception:
            continue
        if abs(v - gold) <= tol:
            ok = True
        if m:
            p = int(m.group(1))
            if round(v, p) == round(gold, p):
                ok_s = True
    return ok, (ok_s if m else ok)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-kind", type=int, default=10)
    ap.add_argument("--max-new", type=int, default=120)
    ap.add_argument("--out", default="logs/tmp/_mc4/_openbook_eval.jsonl")
    a = ap.parse_args()
    tasks = [json.loads(l) for l in pathlib.Path(
        "logs/tmp/_mc4/_openbook_tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    sel = []
    for k in ("lookup", "multi-hop", "calc"):
        sel.extend([t for t in tasks if t["kind"] == k][:a.per_kind])
    from transformers import AutoTokenizer, BitsAndBytesConfig, AutoModelForCausalLM
    tok = AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        SNAP, device_map={"": 0},
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    model.eval()
    by_kind = {}
    for t in sel:
        by_kind.setdefault(t["kind"], []).append(t)
    out = pathlib.Path(a.out)
    rows = []
    with torch.no_grad():
        for i, t in enumerate(sel):
            ctx = render_sources(t["sources"])
            peers = by_kind[t["kind"]]
            j = peers.index(t)
            wrong = render_sources(peers[(j + 5) % len(peers)]["sources"])  # 同形状换内容
            conds = {"closed": f"{t['question']}",
                     "open": f"{t['question']}\n\n证据：\n{ctx}",
                     "corrupt": f"{t['question']}\n\n证据：\n{wrong}"}
            rec = {"id": t["id"], "kind": t["kind"], "gold": t["gold"], "arms": {}}
            for c, up in conds.items():
                msgs = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": up}]
                text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                ids = tok(text, return_tensors="pt").to(model.device)
                g = model.generate(**ids, max_new_tokens=a.max_new, do_sample=False,
                                   pad_token_id=tok.pad_token_id)
                gen = tok.decode(g[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
                ok, ok_s = match(gen, t["gold"], t["question"])
                rec["arms"][c] = {"ok": ok, "strict": ok_s, "gen": gen[:200]}
            rec["memorized"] = rec["arms"]["open"]["ok"] and rec["arms"]["corrupt"]["ok"]
            rows.append(rec)
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(t["id"], t["kind"], {c: rec["arms"][c]["ok"] for c in conds},
                  "mem", rec["memorized"], flush=True)
    n = len(rows)
    summ = {c: round(sum(1 for r in rows if r["arms"][c]["ok"]) / n, 3) for c in ("closed", "open", "corrupt")}
    summ["strict"] = {c: round(sum(1 for r in rows if r["arms"][c]["strict"]) / n, 3)
                      for c in ("closed", "open", "corrupt")}
    summ["memorized"] = round(sum(1 for r in rows if r["memorized"]) / n, 3)
    summ["open_only"] = round(sum(1 for r in rows if r["arms"]["open"]["ok"] and not r["arms"]["closed"]["ok"]) / n, 3)
    summ["by_kind"] = {k: {c: round(sum(1 for r in rows if r["kind"] == k and r["arms"][c]["ok"])
                                / max(1, sum(1 for r in rows if r["kind"] == k)), 3)
                           for c in ("closed", "open", "corrupt")}
                       for k in ("lookup", "multi-hop", "calc")}
    print("SUMMARY", json.dumps(summ, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
