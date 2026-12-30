# -*- coding: utf-8 -*-
"""Z190 · **最便宜的那个判决**：`arms_L0_rat` 用**它自己训练时的 prompt**重测。

## 要回答的那一句
§10.64 已证：`arms_L0_rat` 的 −30 **不是污染**；它在 `{reasoning, answer}` 契约上训练，
却在**扁平契约**上被判分。⇒ 那 −30 到底是
  ⓐ **契约迁移代价**（换个 prompt 就回来），还是
  ⓑ **过程监督本身有代价**（换回来也回不来）？
⛔ **不需要重训** —— 拿已有的 adapter，把训练时那段 374 字符后缀加回评测 prompt 即可。

## 三个条件（同一个 adapter / 同一个底座 / 同一批 390 题 / 同一解码）
| 条件 | adapter | prompt | 判分对象 | 记录值 |
|---|---|---|---|---|
| `A_plain` | `arms_L0` | `build_prompt` | 整个回复 | **304**（`s20261019_v3exam_arms_L0.json`） |
| `B_plain` | `arms_L0_rat` | `build_prompt` | 整个回复 | **274**（`s20261019_v3exam_arms_L0_rat.json`） |
| `B_own`   | `arms_L0_rat` | `build_prompt` + 训练后缀 | 先取 `answer` 字段，取不到就判整个回复 | **新** |

## 闸（本件自己的判据，跑之前就写死）
- **R1 仪器自证**：`A_plain` 必须 **逐题**重现 304；`B_plain` 必须 **逐题**重现 274。
  ⛔ 不相等 ⇒ 我这套 harness 与当初那套不是同一把尺 ⇒ **`B_own` 一个数都不许用**。
- **R2 后缀自证**：加进 prompt 的后缀必须与 `arms_L0_rat/train_prompts.jsonl` 里那一段**逐字节相同**（长度 374）。
- **判决**（预先写死，⛔ 事后不改）：
  - `B_own ≥ A_plain − 3`（同语料 seed 极差）⇒ **ⓐ 契约迁移代价**
  - `B_own ≤ A_plain − 10` ⇒ **ⓑ 监督本身有代价**
  - 之间 ⇒ **判不了**

## ⛔ 不做
⛔ 不改任何冻结件 / 语料 / adapter；⛔ 不训练；⛔ 不写生产库；⛔ 不越 GPU 闸（<6500 MiB 空闲就等）。
"""
from __future__ import annotations

import gc
import json
import os
import pathlib
import subprocess
import sys
import time

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
sys.stdout.reconfigure(encoding="utf-8")

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
M = REPO / "logs" / "tmp" / "_mc4"
SNAP7B = ("D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/"
          "a09a35458c702b33eeacc393d103063234e8bc28")
CORPUS = REPO / "evals/frozen/mc4_exam_v3"
ARM_A = M / "_arms_7b" / "arms_L0" / "s20261019"
ARM_B = M / "_arms_7b" / "arms_L0_rat" / "s20261019"
REF_A = M / "_ruler_runs" / "s20261019_v3exam_arms_L0.json"
REF_B = M / "_ruler_runs" / "s20261019_v3exam_arms_L0_rat.json"
OUT = M / "s211_rat_owncontract_20261103.json"
REPORT = M / "s211_rat_owncontract_report.txt"
LOG = M / "_s211_driver.log"
MAX_NEW = 256
sys.path.insert(0, str(REPO / "evals"))
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS   # noqa: E402


def log(s: str) -> None:
    line = "%s %s" % (time.strftime("%H:%M:%S"), s)
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def wait_gpu(need: int = 6800, minutes: int = 2400) -> bool:
    """⚠ 比链上其他件**更严**（它们要 6500 / 3 次，本件要 6800 / 5 次）：
    本件只是插在队列空隙里的一个判决，⛔ 不能和训练臂抢卡、更不能抢到一半 OOM。"""
    t0 = time.time()
    hits = 0
    while time.time() - t0 < minutes * 60:
        try:
            o = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.total,memory.used", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=20).stdout.strip().splitlines()[0]
            tot, used = [int(x) for x in o.split(",")]
            free = tot - used
        except Exception:
            free = -1
        if free >= need:
            hits += 1
            if hits >= 5:
                log("GPU 闸：空闲 %d MiB（连续 5 次）⇒ 放行" % free)
                return True
        else:
            hits = 0
        time.sleep(20)
    log("GPU 闸：等满 %d 分钟仍不满 %d MiB ⇒ 放弃" % (minutes, need))
    return False


def suffix_from_corpus() -> str:
    """从 `arms_L0_rat/train_prompts.jsonl` 里把那一段**原样**取出来（⛔ 不在本件手打）。"""
    A = {o["id"]: o["prompt"] for o in (
        json.loads(x) for x in (M / "arms_L0" / "train_prompts.jsonl").open(encoding="utf-8") if x.strip())}
    B = {o["id"]: o["prompt"] for o in (
        json.loads(x) for x in (M / "arms_L0_rat" / "train_prompts.jsonl").open(encoding="utf-8") if x.strip())}
    sufs = {B[i][len(A[i]):] for i in A if B[i] != A[i] and B[i].startswith(A[i])}
    assert len(sufs) == 1, "⛔ R2 后缀不是恰好 1 种：%d" % len(sufs)
    s = sufs.pop()
    assert len(s) == 374, "⛔ R2 后缀长度不是 374：%d" % len(s)
    assert s.startswith("\n\n【本次要求"), "⛔ R2 后缀开头不对：%r" % s[:20]
    log("R2 ✅ 后缀 374 字符，取自语料本身")
    return s


def rows():
    ts = [json.loads(x) for x in (CORPUS / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return ts


def load_model(adapter: pathlib.Path):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel
    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                             bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
    base = AutoModelForCausalLM.from_pretrained(SNAP7B, quantization_config=bnb, device_map={"": 0})
    m = PeftModel.from_pretrained(base, str(adapter))
    m.eval()
    tok = AutoTokenizer.from_pretrained(SNAP7B)
    return m, tok


def gen(model, tok, prompt: str):
    import torch
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(text, add_special_tokens=False, return_tensors="pt").input_ids.to(model.device)
    with torch.no_grad():
        out = model.generate(input_ids=ids, do_sample=False, max_new_tokens=MAX_NEW,
                             pad_token_id=tok.pad_token_id or tok.eos_token_id)
    return tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)


def run_cond(model, tok, tasks, with_suffix: bool, suffix: str, take_answer: bool, tag: str):
    recs = []
    t0 = time.time()
    for k, t in enumerate(tasks, 1):
        p = build_prompt(t) + (suffix if with_suffix else "")
        raw = gen(model, tok, p)
        resp = parse_json_reply(raw)
        body, src = resp, "whole"
        if take_answer and isinstance(resp, dict) and "answer" in resp:
            body, src = resp["answer"], "answer"
        if body is None:
            ok, why = False, "不是 JSON 对象: %r" % raw[:60]
        else:
            ok, why = SCORERS[t["type"]](body, t["criteria"])
        recs.append({"id": t["id"], "type": t["type"], "sub_axis": t.get("sub_axis", ""),
                     "ok": bool(ok), "why": why, "body_src": src, "n_out": len(raw)})
        if k % 50 == 0:
            log("  %s %d/%d  ok=%d  (%.0fs)" % (tag, k, len(tasks), sum(r["ok"] for r in recs), time.time() - t0))
    n_ok = sum(1 for r in recs if r["ok"])
    log("  == %s: %d/%d  (%.0fs)" % (tag, n_ok, len(tasks), time.time() - t0))
    return {"tag": tag, "n_ok": n_ok, "n": len(tasks), "recs": recs}


def main() -> int:
    LOG.write_text("", encoding="utf-8")
    suffix = suffix_from_corpus()
    tasks = rows()
    assert len(tasks) == 390, "⛔ 题数不是 390：%d" % len(tasks)
    refA = {r["id"]: r for r in json.loads(REF_A.read_text(encoding="utf-8"))["detailed"]["R_nf4"]}
    refB = {r["id"]: r for r in json.loads(REF_B.read_text(encoding="utf-8"))["detailed"]["R_nf4"]}
    log("参考件：A=%d  B=%d  (n=%d)" % (sum(r["ok"] for r in refA.values()),
                                        sum(r["ok"] for r in refB.values()), len(refA)))
    if OUT.is_file():
        log("已有 %s ⇒ 跳过全部生成" % OUT.name)
        return report()
    if not wait_gpu():
        return 6
    res = {}
    PLAN = ((ARM_A, (("A_plain", False, False),)),
            (ARM_B, (("B_plain", False, False), ("B_own", True, True))))
    for arm, conds in PLAN:
        log("加载 %s" % arm)
        model, tok = load_model(arm)
        for tag, suf, ta in conds:
            res[tag] = run_cond(model, tok, tasks, suf, suffix, ta, tag)
        del model
        gc.collect()
        try:
            import torch
            torch.cuda.empty_cache()
        except Exception:
            pass
    OUT.write_text(json.dumps({"provider": "transformers 本地 NF4（⛔ 非 ollama / GGUF）",
                               "corpus": "evals/frozen/mc4_exam_v3", "max_new": MAX_NEW,
                               "decoding": "greedy(do_sample=False)",
                               "suffix_len": len(suffix), "conds": res,
                               "ref_A": 304, "ref_B": 274}, ensure_ascii=False), encoding="utf-8")
    return report()


def report() -> int:
    d = json.loads(OUT.read_text(encoding="utf-8"))
    c = d["conds"]
    A, B, O = c["A_plain"], c["B_plain"], c["B_own"]
    comply = sum(1 for r in O["recs"] if r.get("body_src") == "answer")
    refA = {r["id"]: r["ok"] for r in json.loads(REF_A.read_text(encoding="utf-8"))["detailed"]["R_nf4"]}
    refB = {r["id"]: r["ok"] for r in json.loads(REF_B.read_text(encoding="utf-8"))["detailed"]["R_nf4"]}
    dA = sum(1 for r in A["recs"] if bool(r["ok"]) != bool(refA[r["id"]]))
    dB = sum(1 for r in B["recs"] if bool(r["ok"]) != bool(refB[r["id"]]))
    r1 = (A["n_ok"] == 304 and dA == 0 and B["n_ok"] == 274 and dB == 0)
    L = []
    L.append("=" * 78)
    L.append("s211 · `arms_L0_rat` 用【自己训练时的 prompt】重测 mc4_exam_v3（390 题）")
    L.append("=" * 78)
    L.append("仪器：%s · %s · max_new=%d" % (d["provider"], d["decoding"], d["max_new"]))
    L.append("")
    L.append("R1 仪器自证（逐题对拍当初那两件）：")
    L.append("   A_plain %d/390 · 与 s20261019_v3exam_arms_L0 逐题不一致 %d 题 ⇒ %s"
             % (A["n_ok"], dA, "✅" if (A["n_ok"] == 304 and dA == 0) else "✗"))
    L.append("   B_plain %d/390 · 与 s20261019_v3exam_arms_L0_rat 逐题不一致 %d 题 ⇒ %s"
             % (B["n_ok"], dB, "✅" if (B["n_ok"] == 274 and dB == 0) else "✗"))
    L.append("")
    L.append("| 条件 | prompt | 判分对象 | 判对 |")
    L.append("|---|---|---|---:|")
    L.append("| A_plain | 扁平 | 整个回复 | **%d** |" % A["n_ok"])
    L.append("| B_plain | 扁平 | 整个回复 | **%d** |" % B["n_ok"])
    L.append("| B_own | 训练后缀 | 取 `answer` | **%d** |" % O["n_ok"])
    L.append("")
    L.append("R2 合规（它到底有没有照自己的契约吐 `{reasoning, answer}`）：**%d/%d** 题取到了 `answer` 字段"
             % (comply, len(O["recs"])))
    L.append("")
    if not r1:
        L.append("⛔ **R1 红 ⇒ 我这套 harness 与当初那套不是同一把尺 ⇒ `B_own` 一个数都不许用。**")
        L.append("   原因要查清楚再重跑（准则 10：入口条件不成立时它也必须红）。")
        verdict = "判不了"
    elif comply * 2 < len(O["recs"]):
        L.append("⛔ **合规率 < 50% ⇒ 连在它自己的契约上它都没照做 ⇒ 本探针只能回答「契约没被执行」，"
                 "⛔ 回答不了「过程监督有没有代价」。**（同 §10.63 的教训）")
        verdict = "判不了（指令未执行）"
    else:
        gap = A["n_ok"] - O["n_ok"]
        L.append("R1 ✅ ⇒ 三个条件可比。**B_own − A_plain = %+d 道**" % (-gap))
        L.append("")
        if O["n_ok"] >= A["n_ok"] - 3:
            verdict = "ⓐ 契约迁移代价"
            L.append("⇒ **判决 ⓐ：契约迁移代价。** 把训练时那段后缀加回 prompt，这条臂就回到（甚至超过）基线水平。")
            L.append("   ⇒ 「过程监督降低能力」这个读法被**否证**；§10.64 的归因成立。")
        elif O["n_ok"] <= A["n_ok"] - 10:
            verdict = "ⓑ 监督本身有代价"
            L.append("⇒ **判决 ⓑ：过程监督本身有代价。** 在自己的契约上测，仍比基线低 %d 道。" % gap)
            L.append("   ⇒ 契约不一致**不是**全部原因；下一步才轮到查监督本身的代价来源。")
        else:
            verdict = "判不了"
            L.append("⇒ **判决：判不了**（落在 −3 与 −10 之间，即落在同语料 seed 极差之外、但不足以定案）。")
        L.append("")
        L.append("**判决：%s**" % verdict)
        L.append("**判据（跑之前写死，⛔ 事后未改）：** ≥ A_plain−3 ⇒ ⓐ · ≤ A_plain−10 ⇒ ⓑ · 之间 ⇒ 判不了。")
    txt = "\n".join(L) + "\n"
    REPORT.write_text(txt, encoding="utf-8")
    print(txt)
    return 0 if r1 else 7


if __name__ == "__main__":
    sys.exit(main())
