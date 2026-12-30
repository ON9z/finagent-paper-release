# -*- coding: utf-8 -*-
"""v4 考卷的**学生侧**评测器 —— 与老师侧**工具对等**。

⛔ 为什么不直接用 `scripts/mc4_probe_eval.py`（它已冻结，我没有改它）：
  1. 它**不记录 `finish_reason`** ⇒ 学生侧的截断率**不可见**（设计 §2 ⑥ 的同一条缺陷换个地方：
     老师那边 `finish_votes` 是有的，学生这边没有 ⇒ 两边的截断率没法对拍）。
     ⚠ 本卷金标实测 ≤48 字，**规整作答**在 256 token 内答得完 ⇒ 「256 一定会截断」**我没有实测支撑**；
     真实危害是**看不见**，而不是必然发生。
  2. 它的 `MAX_NEW = 256` 与老师侧的 3000 不是同一个契约 —— 对齐预算是**契约要求**，⛔ 不是实测出来的实伤。
  3. 它把报告分母写死成 `/32`（那是 32 题探针卷），跑 384 题会打印出错的数。

本件只保证四件事，其余一概不做：
  · 同一 `SYSTEM` / 同一 `build_prompt` / 同一 `SCORERS`（直接 import `evals/run.py`）；
  · 同一 token 预算（默认 = `run.MAX_TOKENS`，打印出来，⛔ 不写在两个地方各算一次）；
  · **逐题记录 `finish` 与 `n_out`** ⇒ 截断在两个方向上都可量；
  · ⭐ **生成文本原样落盘，且工件自声明**：`raw`（全文）+ `raw_len` + `raw_sha256`
    + `raw_truncated`，收尾从**盘上那份文件**读回来重放判决做自证。

⚠ **2026-11-06 订正：`raw` 原先写 `raw[:200]`** —— 那是**写盘侧**的字符上限，而 `n_out`
  记的是**截断前**的 token 数 ⇒ `ok` 在截断前算完，全绿，而盘上 183/601 条 raw 解不开，
  且**非随机**（avg_close 96/121 · med_close 86/114 解不开，另三族 ≈0）
  ⇒ 任何「逐族 / 步骤级」结论在 avg_close/med_close 上只是**可解析子样本**。
  ⚠ 而它当初唯一的理由「省字节」**在数量级上不成立**：全卷 raw 合计 ≈ 92 KB（实测）。
  ⇒ 现在默认**不截断**；要截断必须同时给 `--raw-sidecar`，不可恢复的截断被闸死。

输出与老师件**同形**：`{"meta": {...}, "recs": [{id,type,pair,sub_axis,ok,why,raw,finish,n_out,
raw_len,raw_sha256,raw_truncated}]}`（新增三键是**增量**的，老消费方不受影响）
⇒ `exam_v4_verdict.py --student <本件> ` 直接吃。

用法（GPU 空闲时；用 venv 的 python）：
  $PYV -X utf8 evals/exam_v4_student_eval.py --arm R_bf16 --adapter <adapter 目录>
  $PYV -X utf8 evals/exam_v4_student_eval.py --arm R_bf16 --adapter <目录> --limit 8   # 冒烟
"""
from __future__ import annotations

import os

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import argparse
import hashlib
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
SNAPSHOT = ("C:/Users/<USER>/.cache/huggingface/hub/"
            "models--Qwen--Qwen2.5-3B-Instruct/snapshots/"
            "aa8e72537993ba99e69dfaafa59ed015b17504d1")

sys.path.insert(0, str(HERE))
from run import SYSTEM, MAX_TOKENS, build_prompt, parse_json_reply, SCORERS   # noqa: E402


def load_rows(d: pathlib.Path) -> list:
    return [json.loads(x) for x in (d / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()]


def build_model(arm: str, adapter: str, torch, BnB, snapshot: str = SNAPSHOT):
    """四种臂，⛔ 不做 `M_dqnf4_fp16`（CPU 反量化那一路与本次比较无关，且 8 GB 卡上更易碎）。

    ⚠ **基座必须可配**（2026-10-19）：`_train7b_student.py` 训的是 **Qwen2.5-7B**，
    而本文件原先把基座写死成 **3B** ⇒ 拿 7B 的 adapter 挂 3B 会**加载即崩**（或更糟：
    悄悄评测一个未训练的 3B）。默认值保持 3B ⇒ **v4 的既有行为逐字节不变**。
    """
    from transformers import AutoModelForCausalLM
    nf4 = "nf4" in arm
    kw = dict(device_map={"": 0})
    if nf4:
        kw["quantization_config"] = BnB(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                        bnb_4bit_compute_dtype=torch.bfloat16,
                                        bnb_4bit_use_double_quant=True)
    else:
        kw["dtype"] = torch.bfloat16
    m = AutoModelForCausalLM.from_pretrained(snapshot, **kw)
    if arm.startswith("R_"):
        from peft import PeftModel
        m = PeftModel.from_pretrained(m, adapter)          # ⭐ 运行期 Δ，⛔ 不 merge
    elif arm.startswith("M_"):
        from peft import PeftModel
        m = PeftModel.from_pretrained(m, adapter).merge_and_unload()
    m.eval()
    return m


def gen(model, tok, prompt: str, max_new: int) -> tuple:
    """greedy（与老师 temperature=0.0 对齐）。返回 (文本, finish, 生成长度)。"""
    import torch
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(text, return_tensors="pt").input_ids.to(model.device)
    with torch.no_grad():
        out = model.generate(ids, do_sample=False, max_new_tokens=max_new,
                             pad_token_id=tok.pad_token_id or tok.eos_token_id)
    new = out[0][ids.shape[1]:]
    n_out = int(new.shape[0])
    # ⚠ 判据必须是「**顶到上限**」而不是「没有 EOS」：两者在「模型恰好输出满长」时重合，
    #   但只有前者能区分「答完了正好 N 个 token」与「被截断」—— 取生成器自己的长度。
    finish = "length" if n_out >= max_new else "stop"
    return tok.decode(new, skip_special_tokens=True), finish, n_out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="evals/frozen/mc4_exam_v4")
    ap.add_argument("--arm", default="R_bf16", choices=["B_bf16", "R_bf16", "M_bf16",
                                                        "B_nf4", "R_nf4", "M_nf4"])
    ap.add_argument("--adapter", default=None, help="B_* 臂可省略")
    ap.add_argument("--max-new", type=int, default=MAX_TOKENS,
                    help="默认 = evals/run.py 的 MAX_TOKENS（老师侧同一预算）")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 题（冒烟用；0=全部）")
    ap.add_argument("--snapshot", default=SNAPSHOT,
                    help="基座 snapshot 目录。默认=3B（v4 行为不变）；7B 臂**必须显式给**，"
                         "否则 adapter 与基座不匹配")
    ap.add_argument("--out", default=None)
    ap.add_argument("--max-raw-chars", type=int, default=0,
                    help="0 = 不截断（默认，推荐）。非零 ⇒ 必须同时给 --raw-sidecar，"
                         "否则拒绝运行：⛔ 不允许【不可恢复】的截断")
    ap.add_argument("--raw-sidecar", default=None,
                    help="全文 JSONL 旁路（每题一行，flush+fsync）。"
                         "⚠ 只在 --max-raw-chars 非零时被使用；默认落盘件里已是全文")
    a = ap.parse_args()
    if not a.arm.startswith("B_") and not a.adapter:
        raise SystemExit("⛔ %s 臂必须给 --adapter" % a.arm)
    if a.max_raw_chars and not a.raw_sidecar:
        raise SystemExit("⛔ --max-raw-chars=%d 但没有 --raw-sidecar ⇒ 截掉的那部分"
                         "【不可恢复】。要么不给这个参数（默认存全文），要么给旁路。"
                         % a.max_raw_chars)
    side = None
    if a.max_raw_chars:
        # ⚠ "w" 模式 = 本轮从头写（⛔ 不 append 到上一轮的尾上，否则旁路行数与本次 n 对不上）
        sp = pathlib.Path(a.raw_sidecar)
        sp.parent.mkdir(parents=True, exist_ok=True)
        side = open(sp, "w", encoding="utf-8")
        print("⚠ raw 截断到 %d 字符；全文走旁路 %s"
              % (a.max_raw_chars, a.raw_sidecar), flush=True)

    d = (HERE.parent / a.dir).resolve() if not pathlib.Path(a.dir).is_absolute() \
        else pathlib.Path(a.dir)
    rows = load_rows(d)
    if a.limit:
        rows = rows[:a.limit]
    out = pathlib.Path(a.out) if a.out else d / ("student_%s.json" % a.arm)

    from transformers import AutoTokenizer, BitsAndBytesConfig
    import torch
    tok = AutoTokenizer.from_pretrained(a.snapshot)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = build_model(a.arm, a.adapter, torch, BitsAndBytesConfig, a.snapshot)

    print("exam       = %s   n=%d" % (d / "tasks.jsonl", len(rows)), flush=True)
    print("base       = %s" % a.snapshot, flush=True)
    print("arm        = %s   adapter=%s" % (a.arm, a.adapter), flush=True)
    print("max_new    = %d   （老师侧 run.MAX_TOKENS=%d）" % (a.max_new, MAX_TOKENS), flush=True)

    recs, t0, n_cut_raw = [], time.time(), 0
    for i, t in enumerate(rows, 1):
        raw, fin, n_out = gen(model, tok, build_prompt(t), a.max_new)
        # ⚠ 判分与落盘必须吃**同一条** raw（准则 32：量到的那一份 = 写下的那一份）
        resp = parse_json_reply(raw)
        if resp is None:
            ok, why = False, "非JSON:" + raw[:40]
        else:
            ok, why = SCORERS[t["type"]](resp, t["criteria"])
        # 落盘全文；截断只在显式要求时发生，且当场进旁路
        kept, cut = raw, False
        if a.max_raw_chars and len(raw) > a.max_raw_chars:
            kept, cut, n_cut_raw = raw[:a.max_raw_chars], True, n_cut_raw + 1
            side.write(json.dumps({"id": t["id"], "raw": raw, "finish": fin,
                                   "n_out": n_out}, ensure_ascii=False) + "\n")
            side.flush()
            os.fsync(side.fileno())      # ⚠ 崩溃时**已生成的那几条**必须已经真在盘上
        recs.append({"id": t["id"], "type": t["type"], "pair": t.get("pair", ""),
                     "sub_axis": t.get("sub_axis", ""), "ok": bool(ok), "why": why,
                     "raw": kept,
                     # ⭐ 自声明三件套：下游一眼能判「这份 raw 是不是完整的」
                     "raw_len": len(raw),
                     "raw_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                     "raw_truncated": cut,
                     "finish": fin, "n_out": n_out})
        if i % 10 == 0 or i == len(rows):
            el = time.time() - t0
            print("  %3d/%3d  ok=%3d  截断=%d  %.1fs  预计剩 %.0fs"
                  % (i, len(rows), sum(r["ok"] for r in recs),
                     sum(1 for r in recs if r["finish"] == "length"),
                     el, el / i * (len(rows) - i)), flush=True)
            # ⚠ 增量落盘：崩溃/中断也留得下已完成的题（⛔ 不把全部产出押在最后一步）
            out.write_text(json.dumps(
                {"meta": {"dir": str(d), "arm": a.arm, "adapter": a.adapter,
                          "snapshot": a.snapshot,
                          "max_new": a.max_new, "n_done": len(recs), "n_total": len(rows),
                          "done": len(recs) == len(rows)},
                 "recs": recs}, ensure_ascii=False, indent=1), encoding="utf-8")

    if side is not None:
        side.close()

    ok = sum(r["ok"] for r in recs)
    cut = sum(1 for r in recs if r["finish"] == "length")
    print("\nTOTAL %d/%d = %.3f   截断 %d/%d = %.3f   用时 %.0fs"
          % (ok, len(recs), ok / len(recs), cut, len(recs), cut / len(recs), time.time() - t0))
    print("落盘 %s" % out)

    # ⭐⭐ 终局自证：从**刚落盘的那份文件**读回来重放（⛔ 不用内存对象）
    #    ① 存下的 raw 能不能重现存下的判决 —— 抓「判分吃了 A、落盘写了 B」
    #    ② raw_len / raw_sha256 与盘上 bytes 对不对得上 —— 抓序列化损失
    #    ③ 默认路径下 raw_truncated 必须**全 False** —— 抓 write-side 静默截断（旧 `raw[:200]`）
    disk = json.loads(out.read_text(encoding="utf-8"))
    by_id = {t["id"]: t for t in rows}
    # ⚠ 截断件里 `raw` 是 200 字而 `raw_len` 是全文长 ⇒ 校验**必须**用旁路里的全文，
    #   否则「哈希闸」会与「截断功能」互相矛盾（首版就撞了这个，见 _s572 的 C 靶）。
    side_raw = {}
    if a.max_raw_chars:
        for _ln in open(a.raw_sidecar, encoding="utf-8"):
            if _ln.strip():
                _o = json.loads(_ln)
                side_raw[_o["id"]] = _o["raw"]
    bad_replay, bad_hash = [], []
    for r in disk["recs"]:
        full = side_raw.get(r["id"]) if r["raw_truncated"] else r["raw"]
        if full is None or len(full) != r["raw_len"] or \
           hashlib.sha256(full.encode("utf-8")).hexdigest() != r["raw_sha256"]:
            bad_hash.append(r["id"])
        elif r["raw_truncated"] and r["raw"] != full[:a.max_raw_chars]:
            bad_hash.append(r["id"])          # 截断件必须逐字等于全文的前缀
        _p = parse_json_reply(full or "")
        _ok = False if _p is None else SCORERS[by_id[r["id"]]["type"]](_p, by_id[r["id"]]["criteria"])[0]
        if bool(_ok) != bool(r["ok"]):
            bad_replay.append(r["id"])
    n_tr = sum(1 for r in disk["recs"] if r.get("raw_truncated"))
    longest = max((r["raw_len"] for r in disk["recs"]), default=0)
    total = sum(r["raw_len"] for r in disk["recs"])
    print("⭐ 终局自证（从盘上读回）：raw 完整性 %d/%d · 判决重放不一致 %d/%d · "
          "raw_truncated %d/%d · 最长 %d 字符 · raw 合计 %.0f KB"
          % (len(disk["recs"]) - len(bad_hash), len(disk["recs"]),
             len(bad_replay), len(disk["recs"]), n_tr, len(disk["recs"]),
             longest, total / 1024.0))
    # ⚠ 判决重放对「截断后仍能为 False」是**失明**的（旧 `raw[:200]` 正是这样漏过去的），
    #   所以真正的闸是下面这条 n_tr，⛔ 不是上面那个不一致数。
    if a.max_raw_chars == 0 and n_tr:
        raise SystemExit("⛔ 默认路径下出现 %d 条 raw_truncated —— 不可能，检查写盘副作用" % n_tr)
    if bad_hash:
        raise SystemExit("⛔ raw_len/raw_sha256 与盘上字节不符：%s" % bad_hash[:5])
    if bad_replay:
        print("⚠ 判决重放不一致 %d 条（探针；截断越界时它**必然**不报，别把它当闸）：%s"
              % (len(bad_replay), bad_replay[:8]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
