# -*- coding: utf-8 -*-
"""MC-4 语料【重配比】重采样 —— §8.2 的 `A` 臂（照尺子的配比）与其 `C0` 对照臂的语料构建器。

⭐ 依据：顾问第 26 轮 Q3 / 第 27 轮 Q2（见 `docs/mc4-method-update-20261010.md` §8）。
    把某来源的语料**按类型重采样**到目标配比（默认 = frozen 尺子的配比），
    行数保持 `--total`（默认 = 过滤后的行数）⇒ 训练步数与对照臂相同。

⚠⚠ **本仓训练器的硬约束（读 `scripts/mc4_qlora_train.py:67-88` 得到，⛔ 不是猜）**：
    · `load_corpus` 需要 **三份件**：`tasks.jsonl` / `y_hard.jsonl` / `train_prompts.jsonl`，**id 集合必须相等**。
    · 它把 `tasks` 建成 **dict**（`{t["id"]: t}`）⇒ ⭐ **同 id 的重复行会被静默吞掉**
      ⇒ 重采样**必须给重复行发新 id**（本工具用 `__r{k}` 后缀），否则「重配比」会静默失效。
    · 它当场断言 `prompt == build_prompt(task)`（逐字节）⇒ 重复行的题面是从**同一 task** 生成的，恒等 ⇒ 通过。

⛔ 不碰 frozen 语料；只**读**它，产物写到 `--out`。
用法：
    python -X utf8 scripts/mc4_resample_corpus.py \
        --src evals/frozen/mc4_corpus_v1 \
        --keep-ids logs/tmp/_mc4/split/train_fit.jsonl \
        --ruler evals/frozen/tool_contract_v1/tasks.jsonl \
        --out logs/tmp/_mc4/arms/A_corpus --seed 20261010
    # C0 对照臂：同 --keep-ids、同 --total，但 --props 用源自身配比（或 --identity）
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys
from collections import Counter, defaultdict

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "evals"))
from run import build_prompt          # noqa: E402  ⭐ 与训练器同一个函数（准则 32）


def _jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def _read_ids(p: pathlib.Path) -> list[str]:
    return [r["id"] for r in _jsonl(p)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="evals/frozen/mc4_corpus_v1")
    ap.add_argument("--keep-ids", default=None, help="只保留这些 id（JSONL，含 id 字段）")
    ap.add_argument("--ruler", default=None, help="从这把尺子算目标配比（每类型计数）")
    ap.add_argument("--props", default=None, help='显式配比 "tool_call=0.26,classify=0.25,..."')
    ap.add_argument("--total", type=int, default=None, help="输出行数（默认=过滤后行数）")
    ap.add_argument("--identity", action="store_true", help="不重配比（C0 用），仅过滤/复制")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261010)
    a = ap.parse_args()

    src = (REPO / a.src).resolve()
    tasks = {t["id"]: t for t in _jsonl(src / "tasks.jsonl")}
    ys = {y["id"]: y["y_hard"] for y in _jsonl(src / "y_hard.jsonl")}
    pr = {p["id"]: p["prompt"] for p in _jsonl(src / "train_prompts.jsonl")}
    if not (set(tasks) == set(ys) == set(pr)):
        print("⛔ 源件 id 集合不一致"); return 2

    # 过滤
    if a.keep_ids:
        keep = _read_ids((REPO / a.keep_ids).resolve())
        missing = [i for i in keep if i not in tasks]
        if missing:
            print(f"⛔ keep-ids 有 {len(missing)} 个 id 不在源里，例 {missing[:5]}"); return 2
        ids = [i for i in keep if i in tasks]
    else:
        ids = list(tasks)

    by_type: dict[str, list[str]] = defaultdict(list)
    for i in ids:
        by_type[tasks[i]["type"]].append(i)
    src_counts = {t: len(v) for t, v in by_type.items()}
    total = a.total if a.total is not None else len(ids)

    if a.identity:
        target = dict(src_counts)
        # 保持原行数：若给了 total 且不同，则按比例缩放（identity 一般不缩放）
    else:
        if a.props:
            raw = {}
            for kv in a.props.split(","):
                k, v = kv.split("=")
                raw[k.strip()] = float(v)
        elif a.ruler:
            rtasks = _jsonl((REPO / a.ruler).resolve())
            rc = Counter(t["type"] for t in rtasks)
            n = sum(rc.values())
            raw = {k: c / n for k, c in rc.items()}
        else:
            print("⛔ 需要 --identity 或 --props 或 --ruler 之一"); return 2
        target = {t: raw.get(t, 0.0) for t in src_counts}
        s = sum(target.values())
        if s <= 0:
            print("⛔ 目标配比全 0"); return 2
        target = {t: v / s for t, v in target.items()}
        # 按 total 分配（最大余数法，保证各类之和 == total）
        want = {t: target[t] * total for t in src_counts}
        alloc = {t: int(want[t]) for t in src_counts}
        rem = total - sum(alloc.values())
        for t in sorted(src_counts, key=lambda x: -(want[x] - int(want[x])))[:rem]:
            alloc[t] += 1
        target = alloc

    rng = random.Random(a.seed)
    out_rows: list[tuple[str, str]] = []   # (new_id, orig_id)
    for ty, pool in by_type.items():
        need = target.get(ty, 0)
        if need <= 0:
            continue
        p = sorted(pool)
        if need <= len(p):
            pick = rng.sample(p, need)
            for i, oid in enumerate(pick):
                out_rows.append((oid, oid))          # 无重复 ⇒ 保留原 id
        else:
            # 先全取一遍（保留原 id），其余重复（加后缀）
            for oid in p:
                out_rows.append((oid, oid))
            extra = need - len(p)
            for k in range(extra):
                oid = p[k % len(p)]
                out_rows.append((f"{oid}__r{k // len(p) + 1}", oid))

    # 唯一性自证（lesson [22]：训练器会吞同 id）
    new_ids = [n for n, _ in out_rows]
    if len(set(new_ids)) != len(new_ids):
        dup = [i for i, c in Counter(new_ids).items() if c > 1][:5]
        print(f"⛔ 新 id 有重复 {dup} ⇒ 会被训练器吞掉"); return 3

    # 逐行断言题面 == build_prompt(task)（与训练器同一判据）
    outdir = (REPO / a.out).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    rows_task, rows_y, rows_pr = [], [], []
    for nid, oid in out_rows:
        t = tasks[oid]
        want = build_prompt(t)
        if pr[oid] != want:
            print(f"⛔ 源件 {oid} 的 prompt != build_prompt ⇒ 源漂了"); return 2
        nt = dict(t); nt["id"] = nid
        rows_task.append(nt)
        rows_y.append({"id": nid, "y_hard": ys[oid]})
        rows_pr.append({"id": nid, "prompt": want})
    (outdir / "tasks.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows_task) + "\n", encoding="utf-8")
    (outdir / "y_hard.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows_y) + "\n", encoding="utf-8")
    (outdir / "train_prompts.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows_pr) + "\n", encoding="utf-8")

    # 结果统计 + 三件一致性自证
    got = Counter(r["type"] for r in rows_task)
    man = {"src": a.src, "keep_ids": a.keep_ids, "ruler": a.ruler, "props": a.props,
           "identity": a.identity, "seed": a.seed, "total": len(rows_task),
           "src_counts": src_counts, "target_counts": {k: v for k, v in target.items()},
           "got_counts": dict(got)}
    (outdir / "resample_manifest.json").write_text(
        json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"=== 重采样（identity={a.identity} total={len(rows_task)} seed={a.seed}）===")
    print(f"  源   {src_counts}")
    print(f"  目标 {man['target_counts']}")
    print(f"  实得 {dict(got)}")
    ok = all(got[t] == target.get(t, 0) for t in set(list(got) + list(target)) if target.get(t, 0) > 0 or got.get(t, 0) > 0)
    print(f"  [{'✅' if ok else '⛔'}] 实得 == 目标")
    print(f"✅ 落盘 {a.out}/{{tasks,y_hard,train_prompts}}.jsonl + resample_manifest.json")
    return 0 if ok else 4


if __name__ == "__main__":
    raise SystemExit(main())
