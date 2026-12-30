# -*- coding: utf-8 -*-
"""MC-4 QLoRA 训练器 —— §5 第 −1 步的**探针**与 §6.6 Q5 的**完整语料**同一个脚本。

出处（⛔ 不是我自己定的处方）:
  · 超参 = 设计件 `docs/mc4-criterion-reanchor-and-separation-design-20261008.md` §6.6 Q4（探针）/ Q5（完整）。
  · 训练例形状 = 顾问第 23 轮 G1/G2/G3（`docs/audit-20261008/deepseek-mc4-round23-trainer-shape-20261008.md`）
    —— ⭐ **G2 推翻了原 §6.5 Q3 的 `clean_prompt`**：训练题面一律取 `build_prompt` **原样**。
  · 4-bit NF4 + bf16 = §3.5 R3「乙 = 训练一致 merge」；运行期已由 `scripts/mc4_qlora_smoke.py` 门禁验证。

⛔ 必须用 **venv 的解释器**（父环境没有 peft/accelerate/bitsandbytes/datasets）：
    C:/Users/<USER>\\venvs\\train-qlora\\Scripts\\python.exe -X utf8 scripts\\mc4_qlora_train.py --corpus evals/frozen/mc4_probe_v1

⭐ 训练例（ChatML，⛔ 逐字照 tokenizer 自带 chat_template 渲染，不手拼）：
    <|im_start|>system\\n{SYSTEM}<|im_end|>\\n<|im_start|>user\\n{build_prompt(task)}<|im_end|>\\n<|im_start|>assistant\\n{json(y_hard)}<|im_end|>\\n
  ⭐ loss 遮罩（G1）：system + user + `<|im_start|>assistant\\n` **全 -100**；
    loss 只落 JSON + `<|im_end|>`；⭐ `<|im_end|>` 之后的尾 `\\n` 也 -100。
"""
from __future__ import annotations

import os

# ⚠ 必须在 import transformers 之前设 —— 否则它可能已去连网（本机 huggingface.co 不可达）
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import argparse
import json
import math
import pathlib
import shutil
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent

# ⚠ 2026-10-26：基座从**写死的模块常量**改成显式参数（`--base`）。
#   原因：本文件 2026-10-23 15:22 起指向 **3B**，而在评测的那个 adapter
#   （`logs/tmp/_mc4/distill_v2_magnet_v2_arm_7b/s20261019`）的 TRAIN_MANIFEST 里
#   `base = Qwen2.5-7B-Instruct` / `base_snapshot = a09a3545…`（训练于 2026-10-17T02:55）。
#   ⇒ 用本文件的状态再跑一次，会产出 **3B adapter**，7B 评测面根本加载不上，
#     而这件事**在跑完之前不会有任何报错**（准则 20：隐患被默认值挡着）。
#   ⇒ 默认 = `7b`（与被评测件一致、与 `_eval_magnet_arm.resolve_snap()` 一致）；
#     3B 实验必须显式 `--base 3b`，且会**打印 + 落进 MANIFEST**，⛔ 不再静默漂移。
# ⚠ 两个 HF 缓存根**实测并存且各只装一个**（2026-10-26 逐目录 ls 确认）：
#   3B 只在 C:/Users/<USER>/.cache/huggingface/hub，7B 只在 D:/hf-cache/hub。
#   ⛔ 不写死单条全路径（我第一次写死 C: 根 + 7B，is_dir() 当场就红了）。
SNAP_ROOTS = ("D:/hf-cache/hub", "C:/Users/<USER>/.cache/huggingface/hub")
# 仓库名 → **精确 snapshot 哈希**（⛔ 不按 mtime 取「最新」：那是代理量，
#   可能选到与被评测件不同的那一份 —— 准则 16）。7B 的哈希取自被评测 adapter 的
#   TRAIN_MANIFEST.json:base_snapshot（a09a3545…，训练于 2026-10-17T02:55）。
SNAP_SPEC: dict[str, tuple[str, str]] = {
    "7b": ("Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28"),
    "3b": ("Qwen2.5-3B-Instruct", "aa8e72537993ba99e69dfaafa59ed015b17504d1"),
}


def resolve_snap(key: str) -> str:
    """返回 snapshot 绝对路径。⛔ 找不到就报**探过的每一处**，⛔ 不回退到别的基座。"""
    repo, snap = SNAP_SPEC[key]
    tried = []
    for root in SNAP_ROOTS:
        p = f"{root}/models--Qwen--{repo}/snapshots/{snap}"
        tried.append(p)
        if pathlib.Path(p).is_dir() and pathlib.Path(p, "config.json").is_file():
            return p
    raise SystemExit("⛔ 未找到基座快照 %s/%s，已探：\n  %s" % (repo, snap, "\n  ".join(tried)))


BASE_NAME, SNAP = SNAP_SPEC["7b"][0], ""   # ⚠ main() 按 --base 覆写（global）

# ⚠ 评测面的 system 提示：⛔ 从 evals/run.py **import**，⛔ 不手抄（准则 32）
sys.path.insert(0, str(REPO / "evals"))
from run import SYSTEM, build_prompt                                    # noqa: E402

# ── 两套超参（⛔ 逐字抄 §6.6 Q4 / Q5，⛔ 不改数） ─────────────────────────
CONFIGS: dict[str, dict] = {
    "probe": dict(r=8, alpha=16, dropout=0.0, seq=512, lr=2e-4,
                  epochs=2, grad_accum=16, warmup_ratio=0.03, seed=20261008),
    "full":  dict(r=16, alpha=32, dropout=0.05, seq=1024, lr=1e-4,
                  epochs=3, grad_accum=16, warmup_ratio=0.03, seed=20261008),
}
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def _die(msg: str, code: int = 1) -> int:
    print()
    print("=" * 72)
    print("⛔ 训练器 FAIL")
    print("   " + msg)
    print("=" * 72)
    return code


def _sha(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ══════════════════════════════════════════════════════ 语料读取 + 一致性自证
def load_corpus(cdir: pathlib.Path) -> list[dict]:
    """读三份件并**当场断言它们互相一致**（⛔ 不假设）。"""
    def _jsonl(n):
        p = cdir / n
        if not p.exists():
            raise SystemExit(f"⛔ 缺件 {p}")
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]

    tasks = {t["id"]: t for t in _jsonl("tasks.jsonl")}
    ys = {y["id"]: y["y_hard"] for y in _jsonl("y_hard.jsonl")}
    pr = {p["id"]: p["prompt"] for p in _jsonl("train_prompts.jsonl")}
    if not (set(tasks) == set(ys) == set(pr)):
        raise SystemExit("⛔ 三份件的 id 集合不一致 ⇒ 不许开始训练")
    rows = []
    for tid, t in tasks.items():
        # ⭐ 准则 32：冻结的题面必须**就是**评测面那个函数此刻的产出（⛔ 不许是「看起来一样」的手抄）
        want = build_prompt(t)
        if pr[tid] != want:
            raise SystemExit(f"⛔ {tid} 的题面与 build_prompt(task) **不逐字节相等** ⇒ "
                             "冻结件漂了（训练题面必须 == 评测题面）")
        rows.append({"id": tid, "type": t["type"], "prompt": want, "answer": ys[tid]})
    return rows


def encode(tok, row: dict, seq: int):
    """→ (input_ids, labels)；⭐ 遮罩规则见文件头。⛔ 不做 packing。"""
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": row["prompt"]},
            {"role": "assistant", "content": json.dumps(row["answer"], ensure_ascii=False)}]
    full = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
    pre = tok.apply_chat_template(msgs[:2], tokenize=False, add_generation_prompt=True)
    if not full.startswith(pre):
        raise SystemExit(f"⛔ {row['id']}：assistant 段前缀对不上（chat_template 变了？）")
    ids_f = tok(full, add_special_tokens=False).input_ids
    ids_p = tok(pre, add_special_tokens=False).input_ids
    if ids_f[:len(ids_p)] != ids_p:
        raise SystemExit(f"⛔ {row['id']}：**token 级**前缀不相等（字符级相等 ≠ token 级相等）")
    eos = tok.convert_tokens_to_ids("<|im_end|>")
    ids_a = tok(msgs[2]["content"], add_special_tokens=False).input_ids
    want_tail = ids_a + [eos]
    got_tail = ids_f[len(ids_p):len(ids_p) + len(want_tail)]
    if got_tail != want_tail:
        raise SystemExit(f"⛔ {row['id']}：答案段 token 与「JSON + <|im_end|>」不符 ⇒ 遮罩会错位")
    if len(ids_f) > seq:
        # ⛔ 不许把答案/eos 截掉（G1d）—— 宁可从**左边**砍题面，砍到放得下为止。
        keep_a = len(want_tail)
        room = seq - keep_a
        if room < 1:
            return None                       # 答案本身就超长 ⇒ 丢样本（由上层数出来）
        ids_p = ids_p[-room:]
        ids_f = ids_p + want_tail
    labels = ([-100] * len(ids_p)
              + ids_f[len(ids_p):len(ids_p) + len(want_tail)]
              + [-100] * (len(ids_f) - len(ids_p) - len(want_tail)))   # ⭐ 尾 \n 也 -100
    if len(labels) != len(ids_f):
        raise SystemExit(f"⛔ {row['id']}：labels 与 input_ids 长度不等")
    if all(x == -100 for x in labels):
        raise SystemExit(f"⛔ {row['id']}：labels 全是 -100 ⇒ 这条样本不产生梯度")
    return ids_f, labels


# ══════════════════════════════════════════════════════ 断点
# ⚠ 为什么加这一段（2026-10-26 实伤，不是预防性设计）：
#   本文件的训练循环原本**只在最后一行才落 adapter**（`model.save_pretrained`）。
#   而 227 步要跑 **3h26–3h57**（历史四次 MANIFEST 间隔实测）。⇒ 中途任何一次死亡
#   （2026-10-26 21:18 那次是 harness 的内存压力收割）**一步都抢救不回来**。
#   实测代价：一整晚 = 0 读数，`arms_aa_20261026/` 连目录都没建出来。
#   ⇒ 每 `--ckpt-every` 个优化步存一次（adapter + **RNG**），死了最多损失那一步数。
# ⚠⚠ **续跑【不是】逐位等价**（2026-10-26 22:0x 订正 —— 原注释写的是「逐位精确」，那是错的）：
#   ① **优化器状态存不下来**（见 `_save_ckpt` 里那段实伤：存它会把 GPU 打死）；
#   ② 就算存下来了，8-bit 分页状态跨进程也未必认。
#   ⇒ 续跑 = 权重接上 + lr/步数接上 + RNG 接上，**但动量归零**。
#   本循环**不打乱顺序**（无 shuffle）⇒ 数据序列相同；但 Adam 的一阶/二阶矩从 0 重来
#   ⇒ 续跑出来的权重 **≠** 不停机跑出来的权重。STATE.json 的 `optimizer_saved` 逐次记这件事，
#   ⛔ 不许把它读成「续跑 = 没停过」。
#   ⚠ 这条断言的前提一旦被打破（将来加了 shuffle），连「数据序列相同」也不成立。
CKPT_SUB = "_ckpt"


def _ckpt_key(which: str, cfg: dict, key_corpus: dict, n_train: int, total: int) -> dict:
    """参与「这份 ckpt 还认不认」的字段。

    ⛔ 少一个字段 = 允许一次错配（拿 A 语料的半截去续 B 语料的训练，而**跑得通**）。
    ⛔ 不把 `finished_at` 之类会变的字段放进来。
    """
    return {
        "corpus_sha256": key_corpus,
        "seed": cfg["seed"],
        "config_name": which,
        "config": dict(cfg),
        "target_modules": list(TARGETS),
        "base_snapshot": SNAP.rsplit("/", 1)[-1],
        "total_opt_steps": total,
        "n_train": n_train,
    }


def _ckpt_mismatch(want: dict, got: dict) -> list[str]:
    """返回**具体**不一致的字段名；空表 = 可以续。⛔ 不回退到「差不多就行」。"""
    return [k for k in want if got.get(k, "<缺>") != want[k]]


def _save_ckpt(outdir: pathlib.Path, torch_mod, model, state: dict) -> None:
    """**先写 tmp、再整体换名** ⇒ 中途死掉只会留下一个没人认的 tmp，
    ⛔ 不会让 `--resume` 读到半份权重。

    ⚠⚠ **为什么这里【没有】`torch.save(opt.state_dict(), ...)`**（2026-10-26 21:48 实伤，
       不是预防性设计 —— ⛔ 以后谁想「顺手把优化器也存上」，先读这一段）：
       · bitsandbytes 的 8-bit 优化器用**分页(paged) 分配**，它的 state 张量是大块 storage 的**视图**；
       · 而 `torch.save` 序列化的是**整块 storage**，不是视图 ⇒ 触发一次巨量 device→host 拷贝；
       · 实测后果：`nvlddmkm` 事件 **ID 14 @ 21:48:20**（GPU 引擎复位）⇒ 进程卡死在
         `_save (torch/serialization.py:1216)`，**CPU user=0.0s / system=60.0s（纯内核态空转）**，
         `optimizer.pt` 停在 286720 B 再不增长，`NtTerminateProcess` 回 `0xC000010A`
         （STATUS_PROCESS_IS_TERMINATING）⇒ **杀不掉**，7821 MiB 显存一直被它占着，只能重启机器。
       ⇒ 代价：续跑的动量从头开始。**如实记进 STATE.json（`optimizer_saved: false`）**，
         ⛔ 不假装等价。
    """
    tmp = outdir / (CKPT_SUB + "_tmp")
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(tmp), safe_serialization=True)
    torch_mod.save({"torch": torch_mod.get_rng_state(),
                    "cuda": torch_mod.cuda.get_rng_state_all()}, str(tmp / "rng.pt"))
    # ⭐ STATE.json **最后写**：它存在 ⇒ 前面的权重/RNG 都已在盘上
    (tmp / "STATE.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    dst = outdir / CKPT_SUB
    if dst.exists():
        old = outdir / (CKPT_SUB + "_old")
        if old.exists():
            shutil.rmtree(old, ignore_errors=True)
        dst.rename(old)
        tmp.rename(dst)
        shutil.rmtree(old, ignore_errors=True)
    else:
        tmp.rename(dst)


def _selftest_ckpt() -> int:
    """喂靶：证明 `_ckpt_mismatch` **在坏输入上真的会红**（准则 10）。⛔ 不碰 CUDA。"""
    want = _ckpt_key("full", {"seed": 20261019, "epochs": 3, "grad_accum": 16},
                     {"a": "1", "b": "2", "c": "3"}, 1212, 227)
    good = json.loads(json.dumps(want))
    assert _ckpt_mismatch(want, good) == [], "干净的一份被判成不能续 ⇒ 判据恒假"
    bads = {
        "语料换了一份": {**good, "corpus_sha256": {**good["corpus_sha256"], "a": "9"}},
        "seed 不同": {**good, "seed": 1},
        "steps 不同": {**good, "total_opt_steps": 76},
        "行数不同": {**good, "n_train": 1095},
        "基座不同": {**good, "base_snapshot": "deadbeef"},
        "cfg 缺键": {**good, "config": {"seed": 20261019}},
    }
    for label, b in bads.items():
        m = _ckpt_mismatch(want, b)
        assert m, "坏样本「%s」没被判出来 ⇒ 判据在这个方向上失明" % label
        print("  ✓ 判红 %-10s → %s" % (label, m))
    m2 = _ckpt_mismatch(want, {})
    assert len(m2) == len(want), m2
    print("  ✓ 判红 空文件 → %d 个字段全缺" % len(m2))
    print("✅ ckpt 判据自检：干净=绿 · %d 个坏样本全红" % (len(bads) + 1))
    return 0


# ══════════════════════════════════════════════════════ 训练
def chunked_ce(logits, labels, chunk=128, ignore_index=-100):
    """与 `model(..., labels=y).loss` **数值等价**，但 fp32 峰值只有 chunk×V，不是 S×V。

    ## 为什么（2026-11-12 一手实测）
    HF 的 `ForCausalLMLoss` 第一行就是 `logits = logits.float()`。seq=2048、V=152064 时
    那一次分配正好是 **2048×152064×4 = 1.1602 GiB** —— 与 a5 报错里
    「Tried to allocate 1.16 GiB」**一位小数不差**。a5 语料里 loss-token 中位只有 24，
    却要为 2048 个位置各留 152064 维 fp32。

    ⚠ 求和顺序与「整段 CE」不同 ⇒ 等价到浮点尾数，⛔ **不是逐位相同**。
    自证见 `logs/tmp/_mc4/_memfix_selftest_20261112.py`（含「已知坏样本必须变红」）。
    """
    import torch    # ⚠ 原件是 main() 里懒加载的 ⇒ 本函数在模块级，必须自带
    S = labels.size(1)
    pad = labels.new_full((labels.size(0), 1), ignore_index)
    tgt = torch.cat([labels, pad], dim=1)[:, 1:]     # 就是 HF 内部那个 shift_labels
    V = logits.size(-1)
    total, cnt = 0.0, 0
    for lo in range(0, S, chunk):
        lg = logits[:, lo:lo + chunk, :].float().reshape(-1, V)
        tg = tgt[:, lo:lo + chunk].reshape(-1)
        total = total + torch.nn.functional.cross_entropy(
            lg, tg, ignore_index=ignore_index, reduction="sum")
        cnt += int((tg != ignore_index).sum())
    return total / max(cnt, 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="evals/frozen/mc4_probe_v1")
    ap.add_argument("--out", default=None, help="adapter 落盘目录（⛔ 必须显式给）")
    ap.add_argument("--config", choices=["auto", "probe", "full"], default="auto")
    ap.add_argument("--epochs", type=int, default=None,
                    help="覆盖 CONFIGS 里的 epochs（默认 None ⇒ ⛔ 逐字节保持旧行为）。"
                         "⚠ 改它会改 MANIFEST.config，⛔ 不许和旧臂做「同预算」对照")
    ap.add_argument("--lr", type=float, default=None,
                    help="覆盖 CONFIGS 里的 lr（默认 None ⇒ ⛔ 逐字节保持旧行为）")
    ap.add_argument("--seed", type=int, default=None,
                    help="覆盖 CONFIGS 里的 seed（默认=None ⇒ ⛔ 逐字节保持旧行为）；"
                         "⭐ 配对实验必须显式给，且要 == 对照臂 TRAIN_MANIFEST.config.seed")
    ap.add_argument("--seq", type=int, default=None,
                    help="覆盖 CONFIGS 里的 seq（默认 None ⇒ ⛔ 逐字节保持旧行为）。"
                         "⭐ 为什么需要它（2026-11-06 实测）：老师真推理链 200 条在 seq=1024 下只有 "
                         # ⚠ 2026-11-18 实伤修复：`%` 必须写 `%%` —— argparse 按 `help % params` 展开，
                         #   单个 `%` 让 `--help` 直接抛 `TypeError: * wants int`（help 一直不可用）
                         "**1.5%%** 装得下 —— `encode()` 超长时**从左边砍题面**，"
                         "于是那些行退化成「题面被砍掉一半的题」而不是「老师真链臂」。"
                         "⛔ 它只改长度预算，⛔ 不改遮罩规则、不改数据、不改 lr/epochs。")
    ap.add_argument("--base", choices=sorted(SNAP_SPEC), default="7b",
                    help="基座（默认 7b = 与被评测的 magnet_v2_arm_7b 一致）。"
                         "⚠ 会打印并落进 TRAIN_MANIFEST.json 的 base/base_snapshot；"
                         "⛔ 不同基座的两次训练不能做「同预算」对照")
    ap.add_argument("--dry-run", action="store_true", help="只编码 + 报长度，⛔ 不建模型不训")
    ap.add_argument("--ckpt-every", type=int, default=20, metavar="N",
                    help="每 N 个优化步落一次断点（默认 20；0 = 关掉）。"
                         "⭐ 227 步的跑法下 20 步 ≈ 18 分钟 ⇒ 死了最多重跑 18 分钟，"
                         "⛔ 不是重跑 3.5 小时。⛔ 不改训练数学（只是多写几次盘）")
    ap.add_argument("--resume", action="store_true",
                    help="从 `<out>/_ckpt/` 续跑。⚠ 只有 STATE.json 的**每个**字段都对得上才续；"
                         "对不上就拒绝（⛔ 不拿别人的半截接着跑）")
    ap.add_argument("--max-steps", type=int, default=None, metavar="N",
                    help="⭐ 2026-11-18 加：跑满 N 个优化步就停（默认 None = 跑满 total_opt_steps）。"
                         "⚠ 只为**计时探针**用（预注册要求把「105–125 h/臂」的推断换成实测）；"
                         "⛔ 不改任何训练数学，且 manifest 会记 max_steps。"
                         "⚠ 语料顺序固定（无 shuffle）⇒ 探针吃的就是前 16N 行")
    ap.add_argument("--selftest-ckpt", action="store_true",
                    help="只喂靶验证断点判据（⛔ 不建模型、不碰 CUDA、不需要 --out）")
    a = ap.parse_args()
    if a.selftest_ckpt:
        return _selftest_ckpt()
    if not a.out:
        return _die("⛔ --out 必须显式给（⛔ 不默认落到任何地方）")

    # ⭐ 覆写模块级 SNAP（AutoTokenizer / AutoModel / MANIFEST 都读它）
    global BASE_NAME, SNAP
    BASE_NAME, SNAP = SNAP_SPEC[a.base][0], resolve_snap(a.base)   # ⛔ 找不到直接 SystemExit
    print("base        = %s  (--base %s)" % (BASE_NAME, a.base))
    print("base_snap   = %s" % SNAP)

    cdir = (REPO / a.corpus).resolve()
    rows = load_corpus(cdir)
    which = a.config
    if which == "auto":
        which = "probe" if "probe" in cdir.name else "full"
    cfg = dict(CONFIGS[which])                 # ⭐ 复制 ⇒ 下面的覆盖不改模块级 CONFIGS（⛔ 无副作用）
    if a.seed is not None:
        cfg["seed"] = a.seed
    # ⭐ 2026-10-23 加：**知识注入**需要比 3 epoch 更长的曝光（事实记忆是「重复次数」的函数，
    #   而 `full` 那套是照 §6.6 Q5 抄的、为目标不同的旧实验定的）。⛔ 默认 None = 逐字节保持旧行为；
    #   ⛔ 不改 CONFIGS 里的数（那是裁决过的一份）。
    for k in ("epochs", "lr", "seq"):
        v = getattr(a, k)
        if v is not None:
            cfg[k] = v
    if any(getattr(a, k) is not None for k in ("epochs", "lr", "seed", "seq")):
        print("⚠ 超参覆盖（非 CONFIGS 原值）:", {k: cfg[k] for k in ("epochs", "lr", "seed", "seq")},
              "· 原值:", {k: CONFIGS[which][k] for k in ("epochs", "lr", "seed", "seq")})

    print("python      =", sys.executable)
    print("corpus      =", cdir)
    print("config      =", which, cfg)
    print("rows        =", len(rows), {t: sum(1 for r in rows if r["type"] == t) for t in
                                      ("tool_call", "classify", "extract", "format")})

    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    if a.dry_run:
        lens, dropped = [], []
        for r in rows:
            e = encode(tok, r, cfg["seq"])
            (dropped.append(r["id"]) if e is None else lens.append((len(e[0]), sum(1 for x in e[1] if x != -100))))
        if lens:
            print("len  min/max =", min(x[0] for x in lens), "/", max(x[0] for x in lens))
            print("loss-tok min/max =", min(x[1] for x in lens), "/", max(x[1] for x in lens))
        print("dropped(超长) =", len(dropped), dropped)
        print("✅ dry-run：编码与遮罩断言全过")
        return 0

    if "train-qlora" not in sys.prefix:
        return _die("当前解释器不是 train-qlora venv（父环境没有 peft/bnb/datasets）")

    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    import bitsandbytes

    if not torch.cuda.is_available():
        return _die("torch.cuda.is_available()=False —— QLoRA 4-bit 需要 CUDA")

    # ── 显存前置闸（2026-10-26 加）：⛔ 不在「显存被别人占着」的卡上开跑 ──
    #   实伤：21:48 那个卡死进程一直占着 **7821 / 8188 MiB**，此时起第二个实例只会 OOM 在
    #   加载权重中途 ⇒ 白烧时间，且日志里看不出「是被别人占着」。
    #   两条线（⛔ 不许合成一条）：
    #     · free < HARD ⇒ **拒绝开跑**（这张卡上已经有别人的 CUDA 上下文）
    #     · free < WARN ⇒ 只警告（可能是桌面/浏览器占的多，仍可能跑得动）
    _free, _total = torch.cuda.mem_get_info()
    _free_mib, _total_mib = _free / 2**20, _total / 2**20
    print("GPU 显存 free=%.0f MiB / total=%.0f MiB" % (_free_mib, _total_mib))
    if _free_mib < 4000:
        return _die("⛔ 可用显存只有 %.0f MiB（< 4000）⇒ 这张卡上已有别的 CUDA 上下文"
                    "（上次 227 步实测峰值 7.88 GB / %.0f MiB）⇒ 拒绝开跑。"
                    "⛔ 别硬上：并 GPU 会 OOM 在 Loading weights 中途，日志里看不出原因。"
                    % (_free_mib, _total_mib))
    if _free_mib < 7000:
        print("⚠ 可用显存 %.0f MiB < 7000 ⇒ 仍开跑，但有 OOM 风险（历史峰值 7.88 GB）"
              % _free_mib)

    torch.manual_seed(cfg["seed"])
    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                             bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
    model = AutoModelForCausalLM.from_pretrained(SNAP, quantization_config=bnb, device_map={"": 0})
    # ⭐ 运行期读回真实 compute_dtype（⛔ 不读我自己写的那一行）
    rt = next((getattr(m, "compute_dtype", None) for _, m in model.named_modules()
               if type(m).__name__ == "Linear4bit"), None)
    print("runtime compute_dtype =", rt)
    if rt != torch.bfloat16:
        return _die(f"运行期 compute_dtype={rt!r}，不是 bfloat16 ⇒ 这一份不是 bf16 那份")

    model = prepare_model_for_kbit_training(
        model, use_gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False})
    model = get_peft_model(model, LoraConfig(
        r=cfg["r"], lora_alpha=cfg["alpha"], lora_dropout=cfg["dropout"], bias="none",
        task_type="CAUSAL_LM", target_modules=TARGETS))
    model.config.use_cache = False
    model.print_trainable_parameters()

    data = [encode(tok, r, cfg["seq"]) for r in rows]
    dropped = [r["id"] for r, e in zip(rows, data) if e is None]
    data = [e for e in data if e is not None]
    if dropped:
        print("⚠ 超长丢弃（已计数，⛔ 不静默）：", len(dropped), dropped)
    if not data:
        return _die("⛔ 没有一条样本可训")

    opt = bitsandbytes.optim.PagedAdamW8bit(
        (p for p in model.parameters() if p.requires_grad), lr=cfg["lr"])
    n_batches = math.ceil(len(data) / 1)                      # batch=1（§6.6 Q5）
    total_steps = max(1, (len(data) * cfg["epochs"]) // cfg["grad_accum"])
    warm = max(1, int(total_steps * cfg["warmup_ratio"])) if total_steps > 1 else 0
    print(f"data={len(data)} epochs={cfg['epochs']} total_opt_steps={total_steps} warmup={warm}")

    def lr_at(step: int) -> float:
        if warm and step < warm:
            return cfg["lr"] * (step + 1) / warm
        prog = (step - warm) / max(1, total_steps - warm)
        return cfg["lr"] * 0.5 * (1 + math.cos(math.pi * min(1.0, prog)))

    # ── 断点：落点 + 「这份 ckpt 还认不认」的键（⭐ 与 MANIFEST 用**同一份**计算，准则 32）──
    outdir = (REPO / a.out) if not pathlib.Path(a.out).is_absolute() else pathlib.Path(a.out)
    outdir.mkdir(parents=True, exist_ok=True)
    key_corpus = {n: _sha((cdir / n).read_text(encoding="utf-8"))
                  for n in ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl")}
    ckkey = _ckpt_key(which, cfg, key_corpus, len(data), total_steps)
    ckdir = outdir / CKPT_SUB
    start_gstep, start_opt, ck = 0, 0, {"resumed": False, "from_opt_step": 0,
                                        "saves_ok": 0, "saves_failed": 0,
                                        "optimizer_restored": None, "rng_restored": None}
    if a.resume:
        if not (ckdir / "STATE.json").exists():
            print("⚠ --resume 给了，但 %s 里没有 STATE.json ⇒ **从 0 开始**（⛔ 不猜）" % ckdir)
        else:
            st = json.loads((ckdir / "STATE.json").read_text(encoding="utf-8"))
            bad_keys = _ckpt_mismatch(ckkey, st.get("key") or {})
            if bad_keys:
                return _die("⛔ ckpt 与本次训练**不是同一次**：%s ≠ 本次\n   盘上 %s\n   本次 %s\n"
                            "   ⛔ 拒绝续跑（⛔ 不拿别的语料/种子/步数的半截接着跑）"
                            % (bad_keys, json.dumps({k: st.get("key", {}).get(k) for k in bad_keys},
                                                    ensure_ascii=False),
                               json.dumps({k: ckkey[k] for k in bad_keys}, ensure_ascii=False)))
            start_gstep, start_opt = int(st["gstep"]), int(st["opt_step"])
            if start_gstep >= len(data) * cfg["epochs"]:
                return _die("⛔ ckpt 已经在 %d/%d 步（已跑完）⇒ 不需要续"
                            % (start_gstep, len(data) * cfg["epochs"]))
            from safetensors.torch import load_file
            from peft import set_peft_model_state_dict
            set_peft_model_state_dict(model, load_file(str(ckdir / "adapter_model.safetensors")))
            # ⚠ 优化器状态**预期就是没有**（`_save_ckpt` 不再存它，见那里的实伤）。
            #   ⛔ 不要为了「看起来完整」把 load 的失败悄悄咽掉 —— 这里显式分两种情形打印。
            _op = ckdir / "optimizer.pt"
            ck["optimizer_restored"] = False
            if not _op.exists():
                print("⚠ 优化器状态⛔ 未保存（8-bit 分页状态存盘会打死 GPU）⇒ "
                      "动量从 0 重来；权重/lr 表/RNG 仍按步数接续")
            else:
                try:
                    opt.load_state_dict(torch.load(str(_op), map_location="cuda",
                                                   weights_only=False))
                    ck["optimizer_restored"] = True
                except Exception as e:                  # ⚠ 8-bit 优化器状态跨进程**可能**不认
                    print("⚠ 盘上有 optimizer.pt 但没接上（%s: %s）⇒ 用新优化器继续"
                          % (type(e).__name__, e))
            try:
                r = torch.load(str(ckdir / "rng.pt"), weights_only=False)
                torch.set_rng_state(r["torch"])
                torch.cuda.set_rng_state_all(r["cuda"])
                ck["rng_restored"] = True
            except Exception as e:
                ck["rng_restored"] = False
                print("⚠ RNG 状态没接上（%s: %s）⇒ 续跑与不停机**不再逐位等价**" % (type(e).__name__, e))
            ck["resumed"], ck["from_opt_step"] = True, start_opt
            ck["elapsed_s"] = float(st.get("elapsed_s") or 0)
            print("⏩ 续跑：gstep=%d/%d opt_step=%d/%d（优化器=%s RNG=%s）"
                  % (start_gstep, len(data) * cfg["epochs"], start_opt, total_steps,
                     ck["optimizer_restored"], ck["rng_restored"]))

    model.train()
    # ⚠ `opt_step` 必须从断点接续（⛔ 不能从 0 起）：lr 表、warmup、存盘节奏全是它的函数
    gstep, opt_step, t0 = 0, start_opt, time.time()
    _state_alloc_done = False      # ⭐ memfix②：本进程是否已做过「首次 opt.step 前的一次 empty_cache」
    if start_gstep:
        t0 -= float(ck.get("elapsed_s") or 0)   # ⚠ 只是让日志里的 t= 好读，⛔ 不参与任何判据
    _stop_probe = False
    for ep in range(cfg["epochs"]):
        if _stop_probe:
            break
        for ids, labs in data:
            if gstep < start_gstep:             # ⭐ 顺序固定（无 shuffle）⇒ 跳过即等价
                gstep += 1
                continue
            x = torch.tensor([ids], device="cuda")
            y = torch.tensor([labs], device="cuda")
            # ⭐ memfix：⛔ 不把 labels 交给模型 ⇒ HF 就不会一次性分配 [1,S,152064] 的 fp32
            out = model(input_ids=x, attention_mask=torch.ones_like(x))
            loss = chunked_ce(out.logits, y)
            del out
            (loss / cfg["grad_accum"]).backward()
            gstep += 1
            if gstep % cfg["grad_accum"] == 0 or gstep == len(data) * cfg["epochs"]:
                for g in opt.param_groups:
                    g["lr"] = lr_at(opt_step)
                # ⭐⭐ memfix②（2026-11-16 加）：`opt.step()` 前把 PyTorch **囤着但没在用**的缓存还给驱动。
                #   ## 为什么（一手证据，⛔ 不是猜）
                #   E 臂 `e_train_a13` 与 12:15 那一次，都在 `⏩ 续跑` 之后**一步没跑**就死在
                #   `Error out of memory at line 559 in .../bitsandbytes/csrc/pythonInterface.cpp`。
                #   py-spy 实测（pid 35680，2026-11-16 12:36）主线程停在 `mc4_qlora_train.py:491`
                #   —— 即 16 次梯度累积的 forward/backward 段，紧接着就是 `:499 opt.step()`。
                #   ⚠ 关键在于：**每次 `--resume` 都没有优化器状态**（`optimizer_saved: false`，
                #     8-bit 分页状态存盘会打死 GPU）⇒ 续跑后的**第一个** `opt.step()` 必须**新分配**
                #     bnb 的 uint8 状态（40.37M 参数 ⇒ 约 77 MB），而那一刻 torch 的缓存池里
                #     还囤着上一步 1.16 GiB logits 峰值留下的空间。
                #   a5 的报错原文写着「**2.41 GiB is reserved by PyTorch but unallocated**」——
                #     内存**存在**，只是 PyTorch 攥着，bnb 的 `cudaMallocManaged` 用不上。
                # ⛔ 这一步**不改变任何数学**：不动 loss、不动梯度、不动 lr、不动动量。
                #   ⚠ 代价：之后要重新 cudaMalloc，会慢一点（本臂只剩个位数步，可忽略）。
                # ⚠ 只在**本进程的第一次** `opt.step()` 前做：病只在「续跑后第一次分配优化器状态」
                #   那一下（`optimizer_saved: false` ⇒ 每次续跑都要重新分配）。
                #   每步都做会把整池缓存退还，逼分配器每步重新 cudaMalloc ⇒ 稳态吞吐白降。
                if not _state_alloc_done:
                    torch.cuda.empty_cache()
                    _state_alloc_done = True
                opt.step()
                opt.zero_grad(set_to_none=True)
                opt_step += 1
                _pk = torch.cuda.max_memory_allocated() / 2**30
                _rv = torch.cuda.max_memory_reserved() / 2**30
                print(f"  ep{ep} opt_step {opt_step}/{total_steps} loss={float(loss):.4f} "
                      f"lr={lr_at(opt_step-1):.2e} t={time.time()-t0:.0f}s "
                      f"peak={_pk:.2f}G resv={_rv:.2f}G")
                # ⭐ 计时探针的停止点（⛔ 只在优化步边界停：与 ckpt 同一处）
                if a.max_steps and opt_step >= a.max_steps:
                    _stop_probe = True
                    break
                # ⭐ 只在**优化步边界**存 ⇒ 不存在「半截梯度累积」这种没法续的状态
                if (a.ckpt_every and opt_step % a.ckpt_every == 0
                        and opt_step < total_steps):
                    try:
                        _save_ckpt(outdir, torch, model,
                                   {"key": ckkey, "gstep": gstep, "opt_step": opt_step,
                                    "epoch": ep, "elapsed_s": time.time() - t0,
                                    # ⭐ 如实记「优化器动量没存」⇒ 读者⛔ 别把续跑当没停过
                                    "optimizer_saved": False,
                                    "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
                        ck["saves_ok"] += 1
                        print("     💾 ckpt @opt_step %d" % opt_step)
                    except Exception as e:          # ⚠ 存盘失败⛔ 不许杀掉这次 3.5h 的训练
                        ck["saves_failed"] += 1
                        print("     ⚠ ckpt 存盘失败（不影响训练继续）：%s: %s" % (type(e).__name__, e))
    opt.zero_grad(set_to_none=True)

    model.save_pretrained(str(outdir), safe_serialization=True)
    ad = outdir / "adapter_model.safetensors"
    size = ad.stat().st_size if ad.exists() else 0
    man = {
        "corpus": str(cdir.relative_to(REPO)).replace("\\", "/"),
        "corpus_sha256": key_corpus,      # ⭐ 与断点判据**同一份**计算（准则 32）
        "config_name": which, "config": cfg, "target_modules": TARGETS, "batch": 1,
        "base": BASE_NAME, "base_arg": a.base,
        "base_snapshot": SNAP.rsplit("/", 1)[-1], "base_path": SNAP,
        "quant": "4bit NF4 double_quant, compute_dtype=bfloat16",
        "system_prompt": SYSTEM, "prompt_source": "evals/run.py:build_prompt (原样)",
        "chat_template": "tokenizer 自带（ChatML）",
        "loss_mask": "system+user+<|im_start|>assistant\\n 全 -100；loss=JSON+<|im_end|>；尾\\n 也 -100",
        "n_train": len(data), "dropped_oversize": dropped,
        "total_opt_steps": total_steps, "warmup_steps": warm,
        # ⚠ 2026-11-18：探针跑的步数（0 = 跑满）。⛔ 不写的话，探针产物会被读成「跑完的臂」
        "max_steps": int(a.max_steps or 0), "opt_steps_done": int(opt_step),
        "elapsed_s": round(time.time() - t0, 2),
        "ckpt_every": a.ckpt_every, "ckpt": ck,
        "adapter_bytes": size, "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "by": "scripts/mc4_qlora_train.py",
    }
    (outdir / "TRAIN_MANIFEST.json").write_text(
        json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print()
    print("=" * 72)
    print(f"✅ adapter 落盘 {outdir}")
    print(f"   adapter_model.safetensors = {size} bytes ({size/1e6:.2f} MB)")
    print("   ⚠ 位置是否在 .gitignore 下请自查（⛔ logs/tmp 是忽略目录 ⇒ 看着已交付实则不在库里）")
    print("=" * 72)
    return 0 if size > 0 else _die("adapter 文件缺失/为空")


if __name__ == "__main__":
    raise SystemExit(main())
