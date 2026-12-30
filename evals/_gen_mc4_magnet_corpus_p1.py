# -*- coding: utf-8 -*-
"""MC-4 · **剂量安慰剂臂 P1** 语料 —— 确定性派生，⛔ 不生成任何新内容。

⭐ 唯一变化（相对冻结的 `distill_v2_corpus_mix71` = 对照臂 C 的语料，871 行）：
   **追加 341 行「基础行自身的复制」**（持有新 id），使
   ① 行数 871 → **1212**（= 磁铁臂 v2 的行数），
   ② `total_steps = 1212*3//16 = **227**`（= 磁铁臂的步数；⛔ 不改 epochs/grad_accum），
   ③ **不教任何「行业口语名 → get_industry_stocks」映射**（复制行的 input/criteria 全来自基础行）。

为什么必须是「复制」而不是「新内容」：本臂要检验的是 **剂量假说**
（"M 的守卫损伤来自多训了 39% 的步数"）。任何新内容都会把自变量重新变回内容。

⚠⚠ **三条由实测决定的硬约束（写下来，否则下一个人会重犯）**：
  1. `scripts/mc4_qlora_train.py::load_corpus` 把三份件读成 **以 id 为键的 dict**
     ⇒ **同 id 会被静默去重**，语料又缩回 871 行、步数回到 163。⇒ 复制行**必须**换新 id。
  2. `_train7b_student.py` 的 `--max_steps` 是 **smoke 路径**（`:116-122` 打印 SMOKE 后
     `:135-136` **直接 return 0、不存 adapter**）⇒ **不能用它做「同内容、少步数」的剂量下切**。
  3. `_train7b_student.py:96` 的 `total_steps` 同时决定 **LR 余弦日程的横轴**
     ⇒ 「改语料行数」是一次**步数 + 日程**的联合改动，⛔ 不是纯步数。

分层抽样（固定、可复现）：层 = `(type, tool)`（tool 仅 tool_call 有），
按基础语料各层行数**按比例**分配 341 个复制名额（最大余数法），
层内按 `sha256(id)` 升序取前 m_s 行。⇒ 复制行保留**基础语料自己的**题型/工具分布，
   ⛔ **不**模仿磁铁行的参数个数分布（那会把「工具调用密度」变成第二个自变量）。

⛔ 本脚本只读冻结件、只写新目录；⛔ 不改 C 的语料、⛔ 不改 v2/v3 任何文件。
"""
from __future__ import annotations

import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_corpus_mix71"
DST = ROOT / "logs" / "tmp" / "_mc4" / "magnet_corpus_p1"
FILES = ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl")
N_PAD = 341                      # = v2 的磁铁行数
EXPECT_N = 871 + N_PAD           # 1212
EXPECT_STEPS = (EXPECT_N * 3) // 16

# 冻结件 sha256（前 16）—— 与 `docs/mc4-magnet-p1-prereg-20261017.md` §6 逐字对拍
EXPECT_SHA16 = {
    "tasks.jsonl": "7dce89ff4777b4b9",
    "y_hard.jsonl": "d59829d53282172a",
    "train_prompts.jsonl": "fdec2ed944ff98cf",
}


def _sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def _read(name: str) -> list[dict]:
    p = SRC / name
    if not p.exists():
        raise SystemExit(f"⛔ 缺冻结件 {p}")
    raw = p.read_bytes()
    got = _sha16(raw)
    if got != EXPECT_SHA16[name]:
        raise SystemExit(f"⛔ {name} sha256 前16={got} ≠ 预注册冻结值 {EXPECT_SHA16[name]} ⇒ 冻结件已漂，拒跑")
    return [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]


def _stratum(t: dict) -> tuple[str, str]:
    if t["type"] == "tool_call":
        return ("tool_call", str(((t.get("criteria") or {}).get("tool"))))
    return (t["type"], "")


def allocate(tasks: list[dict], n: int) -> dict[tuple, int]:
    """按层的行数比例分配 n 个名额（最大余数法 · 完全确定性）。"""
    tot = len(tasks)
    per: dict[tuple, int] = {}
    for t in tasks:
        per[_stratum(t)] = per.get(_stratum(t), 0) + 1
    quota = {k: n * v / tot for k, v in per.items()}
    base = {k: int(q) for k, q in quota.items()}
    rem = n - sum(base.values())
    order = sorted(quota, key=lambda k: (-(quota[k] - base[k]), str(k)))
    for k in order[:rem]:
        base[k] += 1
    return base


def main() -> int:
    tasks = _read("tasks.jsonl")
    ys = _read("y_hard.jsonl")
    prs = _read("train_prompts.jsonl")
    if not (len(tasks) == len(ys) == len(prs) == 871):
        raise SystemExit("⛔ 三份件行数不一致")
    if not ([t["id"] for t in tasks] == [y["id"] for y in ys] == [p["id"] for p in prs]):
        raise SystemExit("⛔ 三份件 id 顺序不一致")
    ymap = {y["id"]: y["y_hard"] for y in ys}
    pmap = {p["id"]: p["prompt"] for p in prs}

    alloc = allocate(tasks, N_PAD)
    by_stratum: dict[tuple, list[dict]] = {}
    for t in tasks:
        by_stratum.setdefault(_stratum(t), []).append(t)

    picks: list[dict] = []
    for k in sorted(alloc, key=str):
        cand = sorted(by_stratum[k], key=lambda t: hashlib.sha256(t["id"].encode()).hexdigest())
        picks += cand[: alloc[k]]
    if len(picks) != N_PAD:
        raise SystemExit(f"⛔ 分配数 {len(picks)} ≠ {N_PAD}")

    out_t = list(tasks)
    out_y = list(ys)
    out_p = list(prs)
    for i, src in enumerate(picks):
        nid = f"p1_dup_{i:04d}"
        dup = dict(src)
        dup["id"] = nid                      # ⚠ 必须换 id，否则 load_corpus 按 id 去重
        # ⛔ 内容逐字不动：input / criteria / type / 其余键全部来自基础行
        out_t.append(dup)
        out_y.append({"id": nid, "y_hard": ymap[src["id"]]})
        out_p.append({"id": nid, "prompt": pmap[src["id"]]})

    # ── 自证（⛔ 不靠"看起来一样"）────────────────────────────────
    assert len(out_t) == len(out_y) == len(out_p) == EXPECT_N, "行数不等"
    assert len({t["id"] for t in out_t}) == EXPECT_N, "id 不唯一 ⇒ 会被 load_corpus 去重"
    src_key = {(t["input"], json.dumps(t.get("criteria"), sort_keys=True, ensure_ascii=False))
               for t in tasks}
    for t in out_t[871:]:                        # 只看追加段
        key = (t["input"], json.dumps(t.get("criteria"), sort_keys=True, ensure_ascii=False))
        assert key in src_key, f"⛔ 复制行 {t['id']} 的内容不在基础语料里"
    print(f"[p1] base=871 + dup={N_PAD} ⇒ {EXPECT_N} 行 · total_steps={EXPECT_STEPS}（v2=227）")
    print(f"[p1] 层分配: { {str(k): v for k, v in sorted(alloc.items(), key=str) if v} }")

    DST.mkdir(parents=True, exist_ok=True)
    for name, rows in (("tasks.jsonl", out_t), ("y_hard.jsonl", out_y), ("train_prompts.jsonl", out_p)):
        b = ("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n").encode("utf-8")
        (DST / name).write_bytes(b)
        print(f"[p1] {name}: {len(rows)} 行 · {len(b)} B · sha256 前16={_sha16(b)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
