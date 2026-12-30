# -*- coding: utf-8 -*-
"""跑 `mc4_contract_shape_v1`（72 题 / 12 形态），并写出**带测量契约**的产物。

## 产物字段（缺任一项 ⇒ 该产物不进任何判决，见 `docs/audit-20261023/ml-program-root-cause-20261023.md` §3）
`model / ruler / ruler_sha256 / harness_sha256 / budget_max_tokens / votes /
 positive_control / negative_control / noise_floor / n / ok`
⭐ 每条记录都存 `raw` 原文 —— 学生产物当年**只存 ok/why**，导致事后无法重判（RC2 实伤）。

## 用法
```
python -X utf8 evals/contract_shape_eval.py --provider deepseek --max-new 1024 --votes 2
```
⛔ 本脚本**不改** `evals/run.py`、任何 `criteria`、任何冻结件。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from contract_ruler import blank_leaves, score  # noqa: E402
from run import MAX_TOKENS, SYSTEM, build_prompt, parse_json_reply  # noqa: E402

RULER = HERE / "frozen" / "mc4_contract_shape_v1" / "tasks.jsonl"
HARNESS_FILES = [HERE / "run.py", HERE / "contract_ruler.py", pathlib.Path(__file__)]

POSITIVE_CONTROL_PROMPT = '只输出这个 JSON，不要任何别的字：{"ok": true}'


def sha256_of(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def harness_sha256() -> str:
    h = hashlib.sha256()
    for p in HARNESS_FILES:
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def mutate_leaf(v, f: dict):
    t = f["type"]
    if t == "object":
        k = next(iter(f["fields"]))
        return {**v, k: mutate_leaf(v[k], f["fields"][k])}
    if t == "array":
        return list(v) + (["ZZZ"] if v and isinstance(v[0], str) else [999.0])
    if t == "boolean":
        return not v
    if t in ("number", "integer"):
        return v + 1.5
    if t == "null":
        return "X"
    return str(v) + "X"


def gold_of(spec: dict):
    def g(f):
        t = f["type"]
        if t == "null":
            return None
        if t == "object":
            return {k: g(sf) for k, sf in f["fields"].items()}
        if t == "array":
            return list(f["value"])
        return f["value"]
    return {k: g(f) for k, f in spec["required"].items()}


def negative_controls(tasks) -> dict:
    """⭐ 每次跑都算一遍：正解必须过、清空必须红、换值必须红。"""
    r = {"gold_passes": 0, "blank_fails": 0, "swap_fails": 0, "n": len(tasks)}
    for t in tasks:
        spec = t["criteria"]["strict_spec"]
        gold = gold_of(spec)
        r["gold_passes"] += int(score(gold, spec)[0])
        r["blank_fails"] += int(not score(blank_leaves(gold), spec)[0])
        first = next(iter(spec["required"]))
        bad = dict(gold)
        bad[first] = mutate_leaf(gold[first], spec["required"][first])
        r["swap_fails"] += int(not score(bad, spec)[0])
    return r


def make_client(provider: str):
    sys.path.insert(0, str(HERE.parent))
    from src.agent.llm_client import LLMClient
    return LLMClient(provider=provider, temperature=0.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="deepseek")
    ap.add_argument("--max-new", type=int, default=1024)
    ap.add_argument("--votes", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 题（调试用）")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    tasks = [json.loads(l) for l in RULER.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.limit:
        tasks = tasks[: args.limit]
    nc = negative_controls(tasks)
    print("负控：正解过 %d/%d · 清空红 %d/%d · 换值红 %d/%d"
          % (nc["gold_passes"], nc["n"], nc["blank_fails"], nc["n"], nc["swap_fails"], nc["n"]))
    if not (nc["gold_passes"] == nc["n"] == nc["blank_fails"] == nc["swap_fails"]):
        print("⛔ 负控未全绿 ⇒ 判据本身有问题，本次读数不进判决")
        return 2

    llm = make_client(args.provider)

    # ── 正控：证明「API + 解析」这条通路是通的（⛔ 不是证明模型聪明）
    pc_ok, pc_raw = False, ""
    try:
        pc_raw = str(llm.chat(POSITIVE_CONTROL_PROMPT, system=SYSTEM,
                              max_tokens=64) or "")
        pc_ok = (parse_json_reply(pc_raw) or {}) == {"ok": True}
    except Exception as e:  # noqa: BLE001
        pc_raw = f"[!!] {e}"
    print("正控（API 通路）：%s  raw=%r" % ("✓" if pc_ok else "✗", pc_raw[:120]))
    if not pc_ok:
        print("⛔ 正控失败 ⇒ 这是环境故障，⛔ 不是模型失败 ⇒ 本次读数作废")
        return 3

    max_tok = min(args.max_new, MAX_TOKENS)
    recs, t_start = [], time.time()
    for t in tasks:
        prompt = build_prompt(t)
        spec = t["criteria"]["strict_spec"]
        votes = []
        for _ in range(args.votes):
            try:
                raw = str(llm.chat(prompt, system=SYSTEM, max_tokens=max_tok) or "")
            except Exception as e:  # noqa: BLE001
                raw = f"[!!] {e}"
            obj = parse_json_reply(raw)
            ok, why = score(obj, spec)
            votes.append({"raw": raw, "ok": ok, "why": why,
                          "empty": not raw.strip(),
                          "err": raw.startswith("[!!]")})
        n_ok = sum(1 for v in votes if v["ok"])
        recs.append({
            "id": t["id"], "shape": t["shape"],
            "ok": n_ok == len(votes), "ok_votes": n_ok,
            "why": votes[0]["why"], "finish": "",
            "empty": any(v["empty"] for v in votes),
            "err": any(v["err"] for v in votes),
            "votes": votes,
        })
        mark = "✓" if n_ok == len(votes) else ("~" if n_ok else "✗")
        print("  %s %-18s %s" % (mark, t["id"], votes[0]["why"][:70]))

    secs = round(time.time() - t_start, 1)
    n = len(recs)
    ok = sum(1 for r in recs if r["ok"])

    # ── 噪声地板：多票之间的逐题翻转率（需 votes ≥ 2）
    noise = None
    if args.votes >= 2:
        flips = 0
        for r in recs:
            vals = {v["ok"] for v in r["votes"]}
            flips += int(len(vals) > 1)
        noise = {"source": "同 prompt 多票逐题翻转", "rate": round(flips / max(1, n), 4),
                 "n": n, "votes": args.votes}

    by_shape: dict[str, list[int]] = {}
    for r in recs:
        b = by_shape.setdefault(r["shape"], [0, 0])
        b[0] += int(r["ok"])
        b[1] += 1

    out = {
        "model": getattr(llm, "model", args.provider),
        "provider": args.provider,
        "ruler": RULER.name,
        "ruler_sha256": sha256_of(RULER),
        "harness_sha256": harness_sha256(),
        "budget_max_tokens": max_tok,
        "votes": args.votes,
        "positive_control": {"id": "POS_api_echo", "ok": pc_ok, "raw": pc_raw[:200]},
        "negative_control": {"kind": "gold|blank_leaves|swap_value", **nc},
        "noise_floor": noise,
        "n": n, "ok": ok, "secs": secs,
        "n_empty": sum(1 for r in recs if r["empty"]),
        "n_err": sum(1 for r in recs if r["err"]),
        "by_shape": {k: {"ok": v[0], "n": v[1]} for k, v in sorted(by_shape.items())},
        "recs": recs,
    }

    outp = pathlib.Path(args.out) if args.out else (
        HERE.parent / "logs/tmp/_mc4" /
        ("contract_shape_%s_b%d_v%d.json" % (args.provider, max_tok, args.votes)))
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print("\n===== %s · b=%d · votes=%d =====" % (out["model"], max_tok, args.votes))
    for k, v in out["by_shape"].items():
        print("  %-18s %2d/%2d" % (k, v["ok"], v["n"]))
    print("  合计 %d/%d (%.1f%%) · %.1fs" % (ok, n, 100.0 * ok / max(1, n), secs))
    # ⚠ 空回答/调用异常**单列** —— 把它们算成"能力失败"是本仓记过的坑。
    print("  其中空回答 %d 条 · 调用异常 %d 条（%s）"
          % (out["n_empty"], out["n_err"],
             "⛔ 预算或通路问题，⛔ 不是能力" if (out["n_empty"] or out["n_err"]) else "无"))
    if noise:
        print("  噪声地板（%d 票逐题翻转）= %.1f%%" % (noise["votes"], 100 * noise["rate"]))
    else:
        print("  噪声地板：未测（votes=1）⚠ 该读数不足以支撑任何 A vs C 判决")
    print("  →", outp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
