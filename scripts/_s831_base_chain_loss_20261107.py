# -*- coding: utf-8 -*-
"""S831 —— §17 的分母：**基座**与 T 臂在同一 200 条链上的 teacher-forced loss。

## 为什么要有这一件
`_s763` 的 T 臂在含链行上 loss=0.4006 nats/token。⛔ 这是**没有分母的读数**：
基座若本来就是 0.45，那 0.40 = 什么都没学到；基座若是 1.5，那 0.40 = 学了很多。
两者对下一臂的信号**完全相反**。见 `docs/research/marathon-20261103/
FINDING-PROMPT-CONTRADICTS-PROCESS-SUPERVISION-20261107.md` §17。

## ⚠ 口径：本件两侧都跑 `model.eval()`
训练日志里的那个 0.3937 取自 **train 模式**（dropout=0.05 开着）⇒
⛔ **不要拿本件的 T 读数与日志里的 0.3937 直接相等**；要相等就得两边同模式。
本件的用法是「两侧同模式**并排**」，这才是 §17 要的那个分母。

## ⛔ 不做什么
· ⛔ 不改任何冻结件 —— 模型构建**直接复用** `evals/exam_v4_student_eval.build_model`
· ⛔ 不训练、不写 adapter、不碰 `evals/frozen/**`
· ⛔ 不设「通过线」：这是**分母**，不是闸

## 用法（一条臂一个进程 ⇒ 峰值只扛一份 7B）
  $PY -X utf8 scripts/_s831_base_chain_loss_20261107.py --which base --out <json>
  $PY -X utf8 scripts/_s831_base_chain_loss_20261107.py --which t    --out <json>
⚠ 两次**必须**用同一个 `--corpus` / `--seq` / `--adapter`，否则比的是不同的行。
"""
import argparse
import hashlib
import importlib.util
import json
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "logs/tmp/_mc4/mc4_corpus_v9dose_teacher200_20261106"
ADAPTER = ROOT / "logs/tmp/_mc4/arms_v9t200_s2048_r2_20261106"
# ⭐ 消融臂：同语料、同题面、同超参，**只把 200 行的 reasoning 去掉**（C）。⚠ 它要等 `_s763` 队列跑完才存在。
ADAPTER_C = ROOT / "logs/tmp/_mc4/arms_v9c200_s2048_r2_20261106"
# ⭐ T 臂训练时打印过 loss 的那 13 个 opt_step（§14.2 已核行号映射）⇒ 用来逐行对齐
LOGGED_STEPS = list(range(253, 266))


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    # ⭐ 三条臂，⛔ 不是两条：`c` = **同语料、同题面、只把 y_hard 的 reasoning 去掉** ⇒
    #    它就是 §17.1 第 2 条说「缺」的那条消融臂（tasks.jsonl / train_prompts.jsonl 两份
    #    语料 sha256 逐字相同，y_hard 只在那 200 行上不同 —— 2026-11-07 实测）。
    ap.add_argument("--which", required=True, choices=["base", "t", "c"])
    ap.add_argument("--corpus", default=str(CORPUS))
    ap.add_argument("--adapter", default=str(ADAPTER))
    ap.add_argument("--seq", type=int, default=2048)
    ap.add_argument("--rows", default="1212:1412",
                    help="python 切片式行区间 START:END。默认=T 训练过的那 200 条链（in-sample）。"
                         "⭐ held-out 用 --corpus mc4_corpus_v8proc_20261103 --rows 1212:2411")
    # ⚠ 抽样只许用**确定性步长**（⛔ 不许按 loss/结果挑行）——1,199 条全跑约 8–12 分钟，
    #    跑得动就别抽；抽的时候 stride 必须落进结果 JSON，否则读数不可复现。
    ap.add_argument("--stride", type=int, default=1,
                    help="行区间内每 stride 行取 1（默认 1 = 全取）。值会写进结果 JSON。")
    ap.add_argument("--align", action="store_true",
                    help="只对 T 语料有意义：把 LOGGED_STEPS 映射成 row 并与本件逐行对齐。")
    ap.add_argument("--dry-run", action="store_true",
                    help="只走参数+语料+守卫，⛔ 不 import torch、⛔ 不建模型。自证守卫专用。")
    # ⚠ H 的 1212..2411 里 idx 1224 **没有 reasoning**（只有 fields）⇒ 它不是链行。
    #    剔除规则**预先写死**为「没有 answer.reasoning 的行」，⛔ 不是按结果挑。
    ap.add_argument("--drop-non-chain", action="store_true",
                    help="跳掉 answer 里没有 reasoning 的行（预先写死的规则，非结果导向）。")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    tr = _load(ROOT / "scripts" / "mc4_qlora_train.py", "_s831_tr")
    sys.path.insert(0, str(ROOT / "evals"))
    ev = _load(ROOT / "evals" / "exam_v4_student_eval.py", "_s831_ev")

    snap = tr.resolve_snap("7b")
    rows = tr.load_corpus(Path(a.corpus))
    _s, _e = (int(x) if x else None for x in a.rows.split(":"))
    tgt_rows = list(range(len(rows)))[_s:_e][::max(1, a.stride)]
    n_drop = 0
    if a.drop_non_chain:
        def _has_chain(r):
            ans = r.get("answer")
            if isinstance(ans, str):
                ans = json.loads(ans)
            return bool(isinstance(ans, dict) and ans.get("reasoning"))
        _before = len(tgt_rows)
        tgt_rows = [i for i in tgt_rows if _has_chain(rows[i])]
        n_drop = _before - len(tgt_rows)
    print("[%s] 语料 %d 行，本次量 %d 行（%s · stride=%d · 剔非链 %d）"
          % (a.which, len(rows), len(tgt_rows), a.rows, a.stride, n_drop), flush=True)

    # ⚠ 守卫要在**开工之前**就红：`--align` 的步号→行号映射是 T 那份语料专属的，
    #    换语料还照算 = 拿 T 的映射去钉 H 的行，产出**看着像读数**的垃圾。
    #    ⛔ 上面这行断言必须住在建模型之前 —— 否则它会先烧 200 行 GPU 再报错。
    if a.align and len(rows) != 1412:
        raise SystemExit("⛔ --align 只对 T 语料(1412 行)有意义，本语料 %d 行" % len(rows))

    # ⚠   --corpus 决定的是**目标**（我们要问「这个模型有多可能写出这条链」），
    #     ⛔ 不是模型。⇒ 三条臂量同一批行时必须用**同一个** --corpus。
    if a.which == "base":
        arm, adapter = "B_nf4", None
    elif a.which == "c":
        arm, adapter = "R_nf4", str(ADAPTER_C)
    else:
        arm, adapter = "R_nf4", a.adapter
    # ⚠⚠ `Path(adapter).exists()` **不够**：训练器边跑边往 `_ckpt/` 里写，
    #     ⇒ **在训的臂目录也存在**，挂上去会读到一个**半训的 adapter**，而它的读数
    #     长得和真读数一模一样（2026-11-07 14:4x 干跑当场抓到）。
    #     判据 = 训练器**收尾**才写的那两份件（对照已完成的 T 臂实测）。
    if adapter is not None:
        need = [Path(adapter) / n for n in ("adapter_config.json", "adapter_model.safetensors")]
        miss = [str(p.name) for p in need if not p.is_file()]
        if miss:
            raise SystemExit("⛔ adapter 未收尾（缺 %s）：%s —— %s 臂还没训完？"
                             % ("/".join(miss), adapter, a.which))

    # ⭐ `--dry-run`：只走「参数解析 + 语料 + 守卫」，⛔ **不 import torch、⛔ 不建模型**。
    #    存在的理由是一条实伤（2026-11-07 14:4x）：我想自证 `--which base` 的守卫，
    #    而 base 本来就没有 adapter ⇒ 守卫不适用 ⇒ 它**真去加载了 7B**，而那会儿
    #    C 训练正占着 GPU。⛔ 自证不许变成一次真作业。
    if a.dry_run:
        print("[%s] DRY-RUN ✅ arm=%s adapter=%s corpus=%s 行=%d 首/末=%s/%s"
              % (a.which, arm, adapter, Path(a.corpus).name, len(tgt_rows),
                 tgt_rows[0] if tgt_rows else None, tgt_rows[-1] if tgt_rows else None))
        return 0

    # ⚠ `import torch` 与 tokenizer 都**搬到守卫之后**：⛔ 自证不该付 GPU/大内存的钱。
    import torch
    # ⚠ 传给 build_model 的必须是 **transformers.BitsAndBytesConfig**（它拿它当构造器调用），
    #    ⛔ 不是 `bitsandbytes` 模块 —— 传模块会在 build_model 里 `TypeError: 'module' object is
    #    not callable`，而那句崩在第 1 行之前（2026-11-07 干跑自证当场抓到）。
    from transformers import AutoTokenizer, BitsAndBytesConfig as BnB

    tok = AutoTokenizer.from_pretrained(snap)
    print("[%s] arm=%s adapter=%s" % (a.which, arm, adapter), flush=True)
    t0 = time.time()
    model = ev.build_model(arm, adapter, torch, BnB, snapshot=snap)
    model.eval()
    print("[%s] 模型就绪 %.1fs" % (a.which, time.time() - t0), flush=True)

    # ⚠ 只量末 200 行（含链区）；逐行记，⛔ 不先取均值掩盖分布
    recs = []
    with torch.no_grad():
        for i in tgt_rows:
            e = tr.encode(tok, rows[i], a.seq)
            if e is None:
                recs.append({"row": i, "status": "encode_none"})
                continue
            x = torch.tensor([e[0]], device="cuda")
            y = torch.tensor([e[1]], device="cuda")
            out = model(input_ids=x, attention_mask=torch.ones_like(x), labels=y)
            rec = {"row": i, "status": "ok",
                   "loss": round(float(out.loss), 6),
                   "n_sup": sum(1 for t in e[1] if t != -100),
                   "n_tok": len(e[0])}
            # ⭐ 直接量「greedy 能不能复现」：teacher-forced argmax 命中率。
            # ⚠ 这才是判据本体；联合似然**不是**它的界（见记忆
            # work-style-joint-likelihood-is-not-a-bound-on-greedy-reproduction）。
            try:
                lg = out.logits[0, :-1, :].argmax(dim=-1)
                tgt = y[0, 1:]
                m = tgt != -100
                hit = (lg == tgt) & m
                rec["n_match"] = int(hit.sum())
                rec["match_rate"] = round(float(hit.sum()) / max(1, int(m.sum())), 4)
                # 首个被监督位置起，连续命中的最长前缀（= greedy 逐字复现的长度）
                idx = m.nonzero().flatten()
                run = 0
                for j in idx.tolist():
                    if bool(hit[j]):
                        run += 1
                    else:
                        break
                rec["greedy_prefix_ok"] = run
                rec["greedy_exact"] = bool(run == int(m.sum()))
            except Exception as ex:          # ⚠ OOM 不许毁掉 loss 读数
                rec["argmax_status"] = "%s: %s" % (type(ex).__name__, str(ex)[:80])
            del out
            recs.append(rec)
    del model
    torch.cuda.empty_cache()

    n_all = len(rows)
    ok = [r for r in recs if r["status"] == "ok"]
    losses = [r["loss"] for r in ok]
    # 与 T 训练日志逐行对齐的那 13 条 —— ⚠ 只有 T 那份语料才有意义。
    # ⛔ 换语料还照算 = 拿 T 的步号映射去钉 H 的行，产出的是**看着像读数**的垃圾。
    aligned = []
    if a.align:
        for N in LOGGED_STEPS:
            # ⚠ 末步 N=265 走的是 `or gstep == len(data)*epochs` 分支，公式会给出 1415（越界）。
            # 实测那一行是 len(rows)-1 = 1411（红队 2026-11-07 复核 C1/C6④ 指出）。
            row = (16 * N - 1) - 2 * 1412
            if not (0 <= row < len(rows)):
                row = len(rows) - 1
            hit = next((r for r in ok if r["row"] == row), None)
            if hit:
                aligned.append({"step": N, "row": row, "loss": hit["loss"],
                                "log10p": round(-hit["loss"] * hit["n_sup"] / 2.302585, 1)})

    res = {
        "which": a.which, "arm": arm, "adapter": (adapter and str(adapter)),
        "corpus": str(Path(a.corpus).relative_to(ROOT)),
        "corpus_sha256": hashlib.sha256(
            (Path(a.corpus) / "tasks.jsonl").read_bytes()).hexdigest(),
        "seq": a.seq, "snapshot": snap,
        "n_rows_total": n_all, "rows_spec": a.rows, "stride": a.stride,
        "n_dropped_non_chain": n_drop,
        "n_rows_measured": len(ok), "n_encode_none": len(recs) - len(ok),
        "loss_median": round(st.median(losses), 6) if losses else None,
        "loss_mean": round(sum(losses) / len(losses), 6) if losses else None,
        "loss_p10": round(sorted(losses)[len(losses) // 10], 6) if losses else None,
        "loss_p90": round(sorted(losses)[9 * len(losses) // 10], 6) if losses else None,
        "loss_best": min(losses) if losses else None,
        "loss_worst": max(losses) if losses else None,
        "elapsed_s": round(time.time() - t0, 1),
        "argmax": {
            "n_rows": len([r for r in ok if "match_rate" in r]),
            "greedy_exact_rows": sum(1 for r in ok if r.get("greedy_exact")),
            "match_rate_median": (round(st.median([r["match_rate"] for r in ok
                                                   if "match_rate" in r]), 4)
                                  if any("match_rate" in r for r in ok) else None),
            "greedy_prefix_median": (st.median([r["greedy_prefix_ok"] for r in ok
                                                if "greedy_prefix_ok" in r])
                                     if any("greedy_prefix_ok" in r for r in ok) else None),
        },
        "aligned_13": aligned, "per_row": recs, "done": True,
    }
    print("[%s] n=%d 中位=%.4f 均值=%.4f 最好=%.4f 最差=%.4f" %
          (a.which, len(ok), res["loss_median"] or -1, res["loss_mean"] or -1,
           res["loss_best"] or -1, res["loss_worst"] or -1), flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[%s] 落盘 %s" % (a.which, a.out), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
