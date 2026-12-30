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


def _ver(name: str):
    """包版本（仅写 manifest 供复现；不参与 ckpt key）。"""
    try:
        import importlib.metadata as _im
        return _im.version(name)
    except Exception:
        try:
            m = __import__(name)
            return getattr(m, "__version__", "?")
        except Exception:
            return None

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

# ⭐ 2026-12-14（v9 程序蒸馏）：raw 模式的 system。默认路径永不用它（--raw-corpus 关闭）。
RAW_SYSTEM = ("只输出一个可执行的 Python 函数 solve(rows)，不要 Markdown、不要解释；"
              "禁止 open、exec、eval、os、sys、subprocess、socket、网络、文件、环境变量；"
              "只允许 import math 与纯计算。")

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
def load_corpus(cdir: pathlib.Path, raw: bool = False) -> list[dict]:
    """读三份件并**当场断言它们互相一致**（⛔ 不假设）。raw=True 时读 raw.jsonl（P3 程序蒸馏）。"""
    if raw:
        p = cdir / "raw.jsonl"
        if not p.exists():
            raise SystemExit(f"⛔ raws 缺件 {p}")
        rows = []
        for l in p.read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            ex = json.loads(l)
            rows.append({"id": ex["id"], "type": "raw", "prompt": ex["prompt"],
                         "system": ex.get("system") or RAW_SYSTEM, "answer": ex["target"]})
        return rows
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


TARGET_RAW = False   # `--target-raw`：字符串目标**原样**写进 assistant（⛔ 不再 json.dumps 二次转义）


def _render_answer(ans):
    """⭐ 2026-11-30：目标渲染。默认路径逐字不变（dict → json.dumps）。
    `--target-raw` 且目标是字符串 ⇒ 原样；用于「老师推理」这类**自由文本**目标。
    ⚠ 默认路径不改 ⇒ T1 的复现不受影响。"""
    if TARGET_RAW and isinstance(ans, str):
        return ans
    return json.dumps(ans, ensure_ascii=False)


def encode(tok, row: dict, seq: int):
    """→ (input_ids, labels)；⭐ 遮罩规则见文件头。⛔ 不做 packing。"""
    msgs = [{"role": "system", "content": row.get("system", SYSTEM)},
            {"role": "user", "content": row["prompt"]},
            {"role": "assistant", "content": _render_answer(row["answer"])}]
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


def plan_opt_steps(n_rows: int, epochs: int, grad_accum: int):
    """D16 修复（2026-12-17）：总优化步=ceil(总微批/累积)，末尾不足一个累积窗按实际微批数归一化。
    返回 (total_micro, total_opt_steps)。"""
    ga = max(1, int(grad_accum))
    total_micro = max(1, int(n_rows) * int(epochs))
    total_opt = max(1, (total_micro + ga - 1) // ga)
    return total_micro, total_opt


def accum_window_len(gstep_before: int, total_micro: int, grad_accum: int):
    """当前微批所在累积窗的实际微批数（窗口末尾不足 grad_accum 时用剩余数，⛔ 不用固定 grad_accum）。"""
    ga = max(1, int(grad_accum))
    start = (max(0, int(gstep_before)) // ga) * ga
    return max(1, min(ga, int(total_micro) - start))


def _selftest_d16() -> int:
    for n, ep, ga, want_steps, last_len in [(367, 1, 8, 46, 7), (320, 1, 8, 40, 8), (1, 1, 8, 1, 1), (367, 2, 8, 92, 6)]:
        tm, ts = plan_opt_steps(n, ep, ga)
        assert ts == want_steps, (n, ep, ga, ts, want_steps)
        starts = []
        for g in range(tm):
            if (g + 1) % ga == 0 or (g + 1) == tm:
                starts.append(g)
        assert len(starts) == ts, (len(starts), ts)
        lens = [accum_window_len(g, tm, ga) for g in starts]
        assert sum(lens) == tm and lens[-1] == last_len, (sum(lens), tm, lens[-1], last_len)
        # 旧 bug 反例：floor 步数 < 实际触发次数 ⇒ 末步 lr=0 额外 step
        old_floor = max(1, tm // ga)
        if tm % ga and tm >= ga:
            assert old_floor < len(starts)  # 旧 floor 步数 < 触发次数 ⇒ 会多跑一步（lr=0）
        else:
            assert old_floor == len(starts)
        # 新方案最后有效步 index = ts-1，lr 不应落到 0（总步数含末窗）
        warm = max(1, int(ts * 0.03)) if ts > 1 else 0
        idx = ts - 1
        if warm and idx < warm: lr = 0.0001 * (idx + 1) / warm
        else:
            prog = (idx - warm) / max(1, ts - warm)
            lr = 0.0001 * 0.5 * (1 + math.cos(math.pi * min(1.0, prog)))
        assert lr > 0, lr
    print("✅ D16 步数/累积窗自检 PASS（ceil 步数 + 末窗实际微批归一化；旧 floor 额外步反例已红）")
    return 0


def _ckpt_key(which: str, cfg: dict, key_corpus: dict, n_train: int, total: int, runtime_flags: dict | None = None) -> dict:
    """参与「这份 ckpt 还认不认」的字段。

    ⛔ 少一个字段 = 允许一次错配（拿 A 语料的半截去续 B 语料的训练，而**跑得通**）。
    ⛔ 不把 `finished_at` 之类会变的字段放进来。
    ⭐ v1.5：把 loss/sdpa/bf16/raw 等 runtime flags 也纳入 key（改这些开关后 resume 必须被拒）。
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
        "runtime_flags": dict(runtime_flags or {}),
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
        "loss/attention flags 不同": {**good, "runtime_flags": {"sdpa_no_gqa": True}},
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
def _selftest_encode() -> int:
    """⭐ 准则 10：已知好/已知坏两类样本都喂一遍。
    好：raw 模式下字符串**逐字**不变；dict 仍走 json.dumps。
    坏：默认模式下字符串**必须**被引号包住（这就是 2026-11-30 抓到的二次转义）。"""
    global TARGET_RAW
    s = 'We need compute.\n{"fields": {"answer": 1.23}}'
    d = {"steps": ["a"], "fields": {"answer": 1.23}}
    bad = 0
    TARGET_RAW = True
    if _render_answer(s) != s:
        print("⛔ RED raw 模式下字符串被改了"); bad += 1
    else:
        print("OK   raw 模式：字符串原样")
    if _render_answer(d) != json.dumps(d, ensure_ascii=False):
        print("⛔ RED raw 模式下 dict 没走 json.dumps"); bad += 1
    else:
        print("OK   raw 模式：dict 仍 json.dumps")
    TARGET_RAW = False
    q = _render_answer(s)
    if q.startswith('"') and "\\n" in q:
        print("OK   默认模式：字符串被二次转义（已复现，⛔ 这正是不能拿字符串当 dict 目标的理由）")
    else:
        print("⛔ RED 默认模式没有二次转义？实际=%r" % q[:60]); bad += 1
    print("== selftest-encode：%s（bad=%d）" % ("PASS" if bad == 0 else "FAIL", bad))
    return 0 if bad == 0 else 9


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
                         "**1.5%** 装得下 —— `encode()` 超长时**从左边砍题面**，"
                         "于是那些行退化成「题面被砍掉一半的题」而不是「老师真链臂」。"
                         "⛔ 它只改长度预算，⛔ 不改遮罩规则、不改数据、不改 lr/epochs。")
    ap.add_argument("--base", choices=sorted(SNAP_SPEC), default="7b",
                    help="基座（默认 7b = 与被评测的 magnet_v2_arm_7b 一致）。"
                         "⚠ 会打印并落进 TRAIN_MANIFEST.json 的 base/base_snapshot；"
                         "⛔ 不同基座的两次训练不能做「同预算」对照")
    ap.add_argument("--raw-corpus", action="store_true", help="P3 程序蒸馏：读 raw.jsonl（默认关闭）")
    ap.add_argument("--target-raw", action="store_true",
                    help="⭐ 字符串目标**原样**写进 assistant（⛔ 不 json.dumps）—— 用于「老师可见推理」"
                         "这类自由文本目标；默认关 ⇒ 旧路径逐字不变（T1 可复现）")
    ap.add_argument("--bf16-frozen", action="store_true",
                    help="⭐ 2026-12-02 显存修复：把 prepare_model_for_kbit_training 上投射的"
                         "冻结 fp32 参数（norms/embed/lm_head）退回 bf16 ⇒ 省 ~2.1 GB、残差流回 bf16。"
                         "默认关 ⇒ 旧路径逐字不变")
    ap.add_argument("--grad-accum", type=int, default=None,
                    help="覆盖 CONFIGS 的 grad_accum（默认 None ⇒ 旧行为逐字不变）。"
                         "⭐ 小语料下 16 会把 214 个微批压成 13 个优化步 ⇒ 学不动；"
                         "⭐ 4 ⇒ 53 步，**同一条 GPU 时间**。ckpt key 含 cfg 故不兼容旧断点")
    ap.add_argument("--loss-chunk", type=int, default=0, metavar="N",
                    help="⭐ 2026-12-09 显存修复（实测根因）：HF 内部 CE 会把整条 "
                         "[1,seq,152k] logits 上投 fp32（seq1536 ⇒ ~934 MB）；按位置每 N 个 token "
                         "切块做 fp32 CE（reduction='sum' 后 /非忽略 token 数）⇒ 数学等价、省 ~0.9 GB。"
                         "默认 0 ⇒ 旧路径（labels=y，HF 内部 loss）逐字节不变")
    ap.add_argument("--loss-hidden-chunk", type=int, default=0, metavar="N",
                    help="⭐ 2026-12-15 显存修复 v2（WDDM 换出实测根因）：seq3072 下 --loss-chunk 512 "
                         "仍把 [1,seq,152k] logits(934MB bf16) 留图、且各块 CE 的 fp32 log_softmax "
                         "(全 seq 共 1.87GB) 到 backward 才释放 ⇒ 7854/8188 MiB、314 s/微批。"
                         "本路径先取 last_hidden_state，再按 N 个位置切块、每块 lm_head+CE 用 "
                         "checkpoint 包住（反向时重算、立刻释放）⇒ 数学等价；默认 0=关，旧路径不变")
    ap.add_argument("--sdpa-no-gqa", action="store_true",
                    help="⭐ 2026-12-15 性能修复：本机 Windows torch 2.6 的 flash SDPA 不可用，而 "
                         "transformers 5.15 在 attention_mask=None 时对 GQA 传 enable_gqa=True；"
                         "torch 文档：enable_gqa 只支持 flash 与 math ⇒ 落到 math 内核（bf16 也升 fp32，"
                         "seq3072 的 [1,28,3072,3072] fp32≈1.05GB/层、极慢）。本开关把 "
                         "use_gqa_in_sdpa 强制 False ⇒ transformers 自己 repeat_kv、不传 enable_gqa ⇒ "
                         "可选 memory_efficient 内核（O(seq) 显存）。默认关 ⇒ 旧路径不变")
    ap.add_argument("--selftest-encode", action="store_true",
                    help="只喂靶验证 _render_answer（⛔ 不建模型、不碰 CUDA、不需要 --out）")
    ap.add_argument("--dry-run", action="store_true", help="只编码 + 报长度，⛔ 不建模型不训")
    ap.add_argument("--ckpt-every", type=int, default=20, metavar="N",
                    help="每 N 个优化步落一次断点（默认 20；0 = 关掉）。"
                         "⭐ 227 步的跑法下 20 步 ≈ 18 分钟 ⇒ 死了最多重跑 18 分钟，"
                         "⛔ 不是重跑 3.5 小时。⛔ 不改训练数学（只是多写几次盘）")
    ap.add_argument("--snapshot-every", type=int, default=0, metavar="N",
                    help="⭐ 2026-12-09：每 N 个优化步把**当前** ckpt 复制一份到 <out>/_snapshots/optNNNN/，"
                         "用于训练动力学（仓里此前从未有过中间快照，`_save_ckpt` 原地覆盖）。"
                         "默认 0 = 关（旧行为逐字不变）。⚠ 每份 ≈161 MB ⇒ N=50 时 675 步约 2.2 GB")
    ap.add_argument("--grad-probe", type=int, default=0, metavar="N",
                    help="⭐ 2026-12-10 A6：每 N 个优化步存一次**梯度摘要**（按参数固定抽样 ≤4096 维），"
                         "算 ‖g_t‖ 与 cos(g_t, g_{t-1}) ⇒ 跨步梯度是否自我抵消。默认 0=关（旧行为不变）")
    ap.add_argument("--resume", action="store_true",
                    help="从 `<out>/_ckpt/` 续跑。⚠ 只有 STATE.json 的**每个**字段都对得上才续；"
                         "对不上就拒绝（⛔ 不拿别人的半截接着跑）")
    ap.add_argument("--selftest-ckpt", action="store_true",
                    help="只喂靶验证断点判据（⛔ 不建模型、不碰 CUDA、不需要 --out）")
    ap.add_argument("--selftest-d16", action="store_true",
                    help="只喂靶验证 D16 步数/累积窗计划（⛔ 不建模型、不碰 CUDA、不需要 --out）")
    a = ap.parse_args()
    if a.selftest_encode:
        return _selftest_encode()
    global TARGET_RAW
    TARGET_RAW = bool(a.target_raw)
    if TARGET_RAW:
        print("⚠ --target-raw：字符串目标原样写入 assistant（⛔ 不 json.dumps）")
    if a.selftest_ckpt:
        return _selftest_ckpt()
    if a.selftest_d16:
        return _selftest_d16()
    if not a.out:
        return _die("⛔ --out 必须显式给（⛔ 不默认落到任何地方）")

    # ⭐ 覆写模块级 SNAP（AutoTokenizer / AutoModel / MANIFEST 都读它）
    global BASE_NAME, SNAP
    BASE_NAME, SNAP = SNAP_SPEC[a.base][0], resolve_snap(a.base)   # ⛔ 找不到直接 SystemExit
    print("base        = %s  (--base %s)" % (BASE_NAME, a.base))
    print("base_snap   = %s" % SNAP)

    cdir = (REPO / a.corpus).resolve()
    rows = load_corpus(cdir, raw=a.raw_corpus)
    which = a.config
    if which == "auto":
        which = "probe" if "probe" in cdir.name else "full"
    cfg = dict(CONFIGS[which])                 # ⭐ 复制 ⇒ 下面的覆盖不改模块级 CONFIGS（⛔ 无副作用）
    if a.seed is not None:
        cfg["seed"] = a.seed
    # ⭐ 2026-10-23 加：**知识注入**需要比 3 epoch 更长的曝光（事实记忆是「重复次数」的函数，
    #   而 `full` 那套是照 §6.6 Q5 抄的、为目标不同的旧实验定的）。⛔ 默认 None = 逐字节保持旧行为；
    #   ⛔ 不改 CONFIGS 里的数（那是裁决过的一份）。
    for k in ("epochs", "lr", "seq", "grad_accum"):
        v = getattr(a, k)
        if v is not None:
            cfg[k] = v
    if any(getattr(a, k) is not None for k in ("epochs", "lr", "seed", "seq", "grad_accum")):
        print("⚠ 超参覆盖（非 CONFIGS 原值）:", {k: cfg[k] for k in ("epochs", "lr", "seed", "seq", "grad_accum")},
              "· 原值:", {k: CONFIGS[which][k] for k in ("epochs", "lr", "seed", "seq")})

    print("python      =", sys.executable)
    print("corpus      =", cdir)
    print("config      =", which, cfg)
    print("rows        =", len(rows), {t: sum(1 for r in rows if r["type"] == t) for t in
                                      ("tool_call", "classify", "extract", "format", "raw")})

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
    import torch.nn.functional as _F
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    import bitsandbytes
    if a.sdpa_no_gqa:
        try:
            import transformers.integrations.sdpa_attention as _sa
            _sa.use_gqa_in_sdpa = lambda attention_mask, key, value: False
            print("⚠ --sdpa-no-gqa：use_gqa_in_sdpa 强制 False（repeat_kv；绕开 Windows 无 flash 时的 math 回退）")
        except Exception as _e:
            print("⚠ --sdpa-no-gqa patch 失败：%s" % _e)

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
    if a.bf16_frozen:
        # 2026-12-02 显存修复（实测根因，非预防性设计）：
        # prepare_model_for_kbit_training 把**全部非 4bit 参数**上投射到 fp32
        # （embed_tokens + lm_head 各 545M ⇒ +2.08 GB；残差流随之变 fp32）。
        # 实测 after-peft alloc=7588 MiB / free=0（8 GiB 卡）⇒ 一开跑就换出到共享内存。
        # 原始 checkpoint 这些权重就是 bf16 ⇒ fp32→bf16 逐位无损。
        # 回退后 alloc=5507 MiB / free=1556；seq1792 实测 29-36 s/微批（连续 3 步稳定）。
        # 只回退 requires_grad=False 的 fp32；LoRA 仍 fp32；Params4bit(uint8) 不碰。
        _nrb = 0
        with torch.no_grad():
            for _n, _p in model.named_parameters():
                if (not _p.requires_grad) and _p.dtype == torch.float32:
                    _p.data = _p.data.to(torch.bfloat16)
                    _nrb += 1
        torch.cuda.empty_cache()
        print("bf16-frozen rollback: %d 个冻结 fp32 参数退回 bf16" % _nrb)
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
    total_micro, total_steps = plan_opt_steps(len(data), cfg["epochs"], cfg["grad_accum"])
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
    if a.raw_corpus:
        key_corpus = {"raw.jsonl": _sha((cdir / "raw.jsonl").read_text(encoding="utf-8"))}
    else:
        key_corpus = {n: _sha((cdir / n).read_text(encoding="utf-8"))
                      for n in ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl")}
    runtime_flags = {
        "loss_chunk": int(a.loss_chunk or 0),
        "loss_hidden_chunk": int(a.loss_hidden_chunk or 0),
        "sdpa_no_gqa": bool(a.sdpa_no_gqa),
        "bf16_frozen": bool(a.bf16_frozen),
        "raw_corpus": bool(a.raw_corpus),
        "target_raw": bool(a.target_raw),
        "step_plan": "ceil_actual_acc_window_v1",
    }
    ckkey = _ckpt_key(which, cfg, key_corpus, len(data), total_steps, runtime_flags=runtime_flags)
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
    _last_opt_wall = time.time()
    _probe_prev = None      # A6 梯度探针的上一步摘要
    if start_gstep:
        t0 -= float(ck.get("elapsed_s") or 0)   # ⚠ 只是让日志里的 t= 好读，⛔ 不参与任何判据
    for ep in range(cfg["epochs"]):
        for ids, labs in data:
            if gstep < start_gstep:             # ⭐ 顺序固定（无 shuffle）⇒ 跳过即等价
                gstep += 1
                continue
            x = torch.tensor([ids], device="cuda")
            y = torch.tensor([labs], device="cuda")
            _window_len = accum_window_len(gstep, total_micro, cfg["grad_accum"])
            if a.loss_hidden_chunk and a.loss_hidden_chunk > 0:
                # ⭐ 2026-12-15：hidden-chunk CE（数学等价于 HF 的 ForCausalLMLoss：shift + ignore_index）
                #   ⛔ 不物化 [1,seq,152k] logits；每块 lm_head+CE 用 checkpoint（反向重算、即时释放）
                from torch.utils.checkpoint import checkpoint as _ckpt_fn
                _base = model.get_base_model() if hasattr(model, "get_base_model") else model
                _hout = _base.model(input_ids=x, attention_mask=torch.ones_like(x), use_cache=False)
                _hid = _hout.last_hidden_state[:, :-1, :]
                _tg = y[:, 1:]
                _n_all = int((_tg != -100).sum())
                _lm = _base.lm_head

                def _chunk_ce(_h, _t):
                    _lgc = _lm(_h)
                    return _F.cross_entropy(_lgc.reshape(-1, _lgc.shape[-1]).float(),
                                            _t.reshape(-1), ignore_index=-100, reduction="sum")

                _sum = torch.zeros((), device="cuda", dtype=torch.float32)
                for _i in range(0, _hid.shape[1], a.loss_hidden_chunk):
                    _j = min(_i + a.loss_hidden_chunk, _hid.shape[1])
                    _sum = _sum + _ckpt_fn(_chunk_ce,
                                           _hid[:, _i:_j].contiguous(),
                                           _tg[:, _i:_j].contiguous(),
                                           use_reentrant=False, preserve_rng_state=False)
                loss = _sum / max(1, _n_all)
                del _hout, _hid, _tg
                (loss / _window_len).backward()
            elif a.loss_chunk and a.loss_chunk > 0:
                # ⭐ 2026-12-09：分块 CE（数学等价于 HF 的 ForCausalLMLoss：shift + ignore_index）
                _out = model(input_ids=x, attention_mask=torch.ones_like(x))
                _lg = _out.logits[:, :-1, :]
                _tg = y[:, 1:]
                _sum = torch.zeros((), device="cuda", dtype=torch.float32)
                _n = 0
                for _i in range(0, _lg.shape[1], a.loss_chunk):
                    _j = min(_i + a.loss_chunk, _lg.shape[1])
                    _c = _lg[:, _i:_j].reshape(-1, _lg.shape[-1]).float()
                    _t = _tg[:, _i:_j].reshape(-1)
                    _n += int((_t != -100).sum())
                    _sum = _sum + _F.cross_entropy(_c, _t, ignore_index=-100, reduction="sum")
                loss = _sum / max(1, _n)
                del _out, _lg, _tg
                (loss / _window_len).backward()
            else:
                out = model(input_ids=x, attention_mask=torch.ones_like(x), labels=y)
                loss = out.loss
                (loss / _window_len).backward()
            gstep += 1
            if gstep % cfg["grad_accum"] == 0 or gstep == len(data) * cfg["epochs"]:
                # ⭐ A6 梯度探针（在 step 前采，梯度还没被清零）
                if a.grad_probe and (opt_step + 1) % a.grad_probe == 0:
                    try:
                        _parts = []
                        for _n, _p in model.named_parameters():
                            if _p.requires_grad and _p.grad is not None:
                                _f = _p.grad.detach().float().flatten()
                                _st = max(1, _f.numel() // 4096)
                                _parts.append(_f[::_st][:4096])
                        _g = torch.cat(_parts) if _parts else torch.zeros(1)
                        _norm = float(_g.norm())
                        _cos = None
                        if _probe_prev is not None and _probe_prev.shape == _g.shape:
                            _cos = float(torch.nn.functional.cosine_similarity(_g, _probe_prev, dim=0))
                        with (outdir / "_grad_probe.jsonl").open("a", encoding="utf-8") as _fh:
                            _fh.write(json.dumps({"opt_step": opt_step + 1, "gstep": gstep,
                                                  "norm": _norm, "cos_prev": _cos}, ensure_ascii=False) + "\n")
                        _probe_prev = _g
                    except Exception as _e:
                        print("     ⚠ grad-probe 失败（不影响训练）：%s" % _e)
                for g in opt.param_groups:
                    g["lr"] = lr_at(opt_step)
                opt.step()
                opt.zero_grad(set_to_none=True)
                opt_step += 1
                # ⭐ 2026-12-09：分块 CE 路径下每步归还缓存块，抑制变长批次造成的碎片（实测 step12 OOM）
                if a.loss_chunk and a.loss_chunk > 0 or a.loss_hidden_chunk and a.loss_hidden_chunk > 0:
                    torch.cuda.empty_cache()
                _now_wall = time.time()
                _step_s = _now_wall - _last_opt_wall
                _last_opt_wall = _now_wall
                try:
                    _vram = f"{torch.cuda.memory_allocated()/2**20:.0f}MiB"
                    _vram_res = f"{torch.cuda.memory_reserved()/2**20:.0f}MiB"
                except Exception:
                    _vram = _vram_res = "NA"
                print(f"  ep{ep} opt_step {opt_step}/{total_steps} loss={float(loss):.4f} "
                      f"lr={lr_at(opt_step-1):.2e} t={time.time()-t0:.0f}s step_s={_step_s:.0f} "
                      f"vram={_vram}/{_vram_res}")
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
                # ⭐ 训练动力学快照（2026-12-09）：先按**当前步**落一次 ckpt，再复制 ⇒ 快照与步号强绑定
                if (a.snapshot_every and opt_step % a.snapshot_every == 0
                        and opt_step < total_steps):
                    try:
                        _save_ckpt(outdir, torch, model,
                                   {"key": ckkey, "gstep": gstep, "opt_step": opt_step,
                                    "epoch": ep, "elapsed_s": time.time() - t0,
                                    "optimizer_saved": False,
                                    "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
                        snap = outdir / "_snapshots" / ("opt%04d" % opt_step)
                        snap.mkdir(parents=True, exist_ok=True)
                        for _f in ("adapter_model.safetensors", "adapter_config.json",
                                   "STATE.json", "rng.pt", "README.md"):
                            if (ckdir / _f).exists():
                                shutil.copy2(ckdir / _f, snap / _f)
                        print("     📸 snapshot @opt_step %d -> %s" % (opt_step, snap))
                    except Exception as e:
                        print("     ⚠ 快照失败（不影响训练继续）：%s: %s" % (type(e).__name__, e))
    opt.zero_grad(set_to_none=True)

    model.save_pretrained(str(outdir), safe_serialization=True)
    ad = outdir / "adapter_model.safetensors"
    size = ad.stat().st_size if ad.exists() else 0
    if a.raw_corpus:
        _sys_unique = sorted({str(r.get("system") or RAW_SYSTEM) for r in rows})
        _sys_prompt_val = _sys_unique[0] if len(_sys_unique) == 1 else _sys_unique
    else:
        _sys_prompt_val = SYSTEM
    man = {
        "corpus": str(cdir.relative_to(REPO)).replace("\\", "/"),
        "corpus_sha256": key_corpus,      # ⭐ 与断点判据**同一份**计算（准则 32）
        "config_name": which, "config": cfg, "target_modules": TARGETS, "batch": 1,
        "base": BASE_NAME, "base_arg": a.base,
        "base_snapshot": SNAP.rsplit("/", 1)[-1], "base_path": SNAP,
        "quant": "4bit NF4 double_quant, compute_dtype=bfloat16",
        "system_prompt": _sys_prompt_val,
        "prompt_source": "raw.jsonl (P3)" if a.raw_corpus else "evals/run.py:build_prompt (原样)",
        "chat_template": "tokenizer 自带（ChatML）",
        "loss_mask": "system+user+<|im_start|>assistant\\n 全 -100；loss=JSON+<|im_end|>；尾\\n 也 -100",
        "runtime_flags": runtime_flags,
        "loss_mode": ("hidden_chunk" if (a.loss_hidden_chunk and a.loss_hidden_chunk > 0)
                      else ("chunk" if (a.loss_chunk and a.loss_chunk > 0) else "hf_labels")),
        "attention_impl": ("sdpa_no_gqa_repeat_kv" if a.sdpa_no_gqa else "sdpa_default"),
        "grad_checkpoint": True, "packing": False,
        "versions": {
            "python": sys.version.split()[0],
            "torch": getattr(torch, "__version__", None),
            "transformers": _ver("transformers"),
            "peft": _ver("peft"),
            "bitsandbytes": _ver("bitsandbytes"),
            "cuda": getattr(torch.version, "cuda", None),
            "gpu": (torch.cuda.get_device_name(0) if torch.cuda.is_available() else None),
        },
        "n_train": len(data), "dropped_oversize": dropped,
        "total_micro_steps": total_micro, "total_opt_steps": total_steps, "warmup_steps": warm,
        "step_plan": "ceil_actual_acc_window_v1",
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
