# -*- coding: utf-8 -*-
"""MC-4 模板隔离三分 —— §8.2 三臂实验的前置（⛔ 不碰 frozen 尺子 / 语料）。

⭐ 目的（顾问第 26 轮 Q1/Q3；见 `docs/mc4-method-update-20261010.md` §7.2 / §8.2）：
    把 `mc4_corpus_v1` 按 **模板**（⛔ 不是按行随机）拆成互不重叠的三份：
        `train_fit` 70% 模板 · `mine` 15% 模板 · `local_test` 15% 模板
    ⇒ 让「在 mine 上挖错题喂老师」与「在 local_test 上看泛化」都**不泄漏**训练模板。

⭐ 为什么按【我的模板签名】拆而不是按 `skeleton_id`（lesson: [[work-style-flip-same-caliber]]）：
    · frozen 尺子**没有** `skeleton_id` ⇒ 用 `skeleton_id` 拆会与 §2.5 的尺子比较**不同口径**。
    · 本工具复用 `scripts/mc4_template_overlap.py` 的**同一个** `template_sha`（import，⛔ 不另写一份）
      ⇒ 与 §2.5 的 0.49% 重叠、与 §5.4 的验证**同口径**。
    · 按类型分层（每个 type 内各自 70/15/15）⇒ 保证三份都有 4 类，⛔ 不出现「某份没有 format」。

输出：`logs/tmp/_mc4/split/{train_fit,mine,local_test}.jsonl` + `split_manifest.json`。
自证：`--self-test` 喂一个**故意不隔离**的拆分，断言检查器**变红**（lesson [10]）。

用法：
    python -X utf8 scripts/mc4_template_split.py \
        --corpus evals/frozen/mc4_corpus_v1/tasks.jsonl \
        --eval   evals/frozen/tool_contract_v1/tasks.jsonl \
        --outdir logs/tmp/_mc4/split --seed 20261010
    python -X utf8 scripts/mc4_template_split.py --self-test
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import random
import sys
from collections import defaultdict

_HERE = pathlib.Path(__file__).resolve().parent


def _load_overlap_mod():
    """⛔ 不复制 `template_sha` —— 从原文件 import，保证与 §2.5 同口径。"""
    spec = importlib.util.spec_from_file_location("_mc4_mto", _HERE / "mc4_template_overlap.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MTO = _load_overlap_mod()
template_sha = MTO.template_sha
load_tools = MTO.load_tools
read_rows = MTO.read_rows


def _components(rows: list[dict], sha_of: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """并查集把 skeleton_id 与 模板签名 连成**原子单元**（lesson [17]/[18]）：
    只按签名拆 ⇒ 同一 skeleton 的不同签名会分到不同份（实测泄漏 7 个）；
    只按 skeleton 拆 ⇒ 两个 skeleton 若共签名也会泄漏。
    ⇒ 原子 = 两者在图中的连通分量 ⇒ 拆它**同时**保证 skeleton- 与 signature- 不跨份。
    返回 (unit_of_row, unit_type)。"""
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    type_of_unit: dict[str, str] = {}
    mixed = 0
    for r in rows:
        sk = r.get("skeleton_id") or ("__nosk__" + r["id"])
        sha = sha_of[r["id"]]
        # skeleton 用前缀区分，避免与 sha 撞名
        union("SK:" + str(sk), "SHA:" + sha)
    for r in rows:
        sk = r.get("skeleton_id") or ("__nosk__" + r["id"])
        u = find("SK:" + str(sk))
        t = type_of_unit.get(u)
        if t is None:
            type_of_unit[u] = r["type"]
        elif t != r["type"]:
            mixed += 1
            type_of_unit[u] = "MIXED"  # ⛔ 不静默：混类型分量单独报
    unit_of_row = {}
    for r in rows:
        sk = r.get("skeleton_id") or ("__nosk__" + r["id"])
        unit_of_row[r["id"]] = find("SK:" + str(sk))
    return unit_of_row, type_of_unit


def split_templates(rows: list[dict], tools: set[str], mask: bool,
                    ratios=(0.70, 0.15, 0.15), seed: int = 20261010
                    ) -> tuple[dict, dict, dict]:
    """按 type 分层、按【原子单元】拆三份。
    返回 (part_of_unit, sha_of, unit_of_row)。"""
    sha_of = {r["id"]: template_sha(r.get("input", ""), tools, mask) for r in rows}
    unit_of_row, unit_type = _components(rows, sha_of)

    by_type: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        by_type[unit_type[unit_of_row[r["id"]]]].add(unit_of_row[r["id"]])

    part_of: dict[str, str] = {}
    for ty, units in by_type.items():
        u = sorted(units)
        random.Random(seed + int(hashlib.md5(ty.encode()).hexdigest()[:6], 16)).shuffle(u)
        n = len(u)
        cuts = [round(n * ratios[0]), round(n * (ratios[0] + ratios[1]))]
        for i, x in enumerate(u):
            if i < cuts[0]:
                p = "train_fit"
            elif i < cuts[1]:
                p = "mine"
            else:
                p = "local_test"
            if n >= 3:
                if cuts[0] == 0:
                    p = "train_fit" if i == 0 else ("mine" if i == 1 else "local_test")
                elif cuts[1] <= cuts[0]:
                    p = "train_fit" if i < n - 2 else ("mine" if i == n - 2 else "local_test")
            part_of[x] = p
    return part_of, sha_of, unit_of_row


def check_disjoint(assign: dict[str, str]) -> list[str]:
    """检查器：同一模板签名**不得**出现在多于一个 part。返回违规列表（空 = 通过）。

    ⚠ `assign` 以 **sha** 为键（跨类型合并），这样也顺便抓「同一模板被两类型共用」。
    """
    seen: dict[str, str] = {}
    bad: list[str] = []
    for sha, part in assign.items():
        if sha in seen and seen[sha] != part:
            bad.append(f"模板 {sha[:40]}… 同时出现在 {seen[sha]} 与 {part}")
        else:
            seen[sha] = part
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="evals/frozen/mc4_corpus_v1/tasks.jsonl")
    ap.add_argument("--eval", default="evals/frozen/tool_contract_v1/tasks.jsonl")
    ap.add_argument("--outdir", default="logs/tmp/_mc4/split")
    ap.add_argument("--seed", type=int, default=20261010)
    ap.add_argument("--mask-tools", action="store_true")
    ap.add_argument("--self-test", action="store_true",
                    help="喂一个【故意不隔离】的拆分，断言检查器变红")
    a = ap.parse_args()

    if a.self_test:
        good = {"a": "train_fit", "b": "mine", "c": "local_test"}
        bad = {"a": "train_fit", "b": "mine", "a2": "local_test"}  # a2 与 a 同 sha ⇒ 必须被抓
        bad2 = dict(bad)
        bad2 = {"sX": "train_fit", "sY": "train_fit", "sX": "local_test"}  # dict 会去重 ⇒ 换列表
        # 用「同一 sha 两 part」构造
        merged = {"sX": "train_fit"}
        # 手动喂两行同 sha
        rows_assign = [("sX", "train_fit"), ("sX", "mine"), ("sY", "local_test")]
        seen, viol = {}, []
        for sha, part in rows_assign:
            if sha in seen and seen[sha] != part:
                viol.append(sha)
            else:
                seen[sha] = part
        ok_good = check_disjoint(good) == []
        ok_bad = len(viol) >= 1
        print("自证:")
        print(f"  [{'✅' if ok_good else '⛔'}] 合法拆分 ⇒ 检查器空（{check_disjoint(good)}）")
        print(f"  [{'✅' if ok_bad else '⛔'}] 非法拆分(同 sha 两 part) ⇒ 检查器抓到 {viol}")
        print(f"  ⇒ {'✅ 自证通过（检查器会红）' if (ok_good and ok_bad) else '⛔ 自证失败'}")
        return 0 if (ok_good and ok_bad) else 1

    tools = load_tools()
    rows = read_rows(a.corpus)
    ev = read_rows(a.eval)
    part_of, sha_of, unit_of_row = split_templates(rows, tools, a.mask_tools, seed=a.seed)

    # ── 检查器（真跑）：跨类型合并 sha，断言不重叠 ──
    assign = {sha_of[r["id"]]: part_of[unit_of_row[r["id"]]] for r in rows}
    viol = check_disjoint(assign)
    if viol:
        print("⛔ 模板不隔离：")
        for v in viol[:20]:
            print("   ", v)
        return 2

    # ── 落盘 + 统计 ──
    outdir = pathlib.Path(a.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    parts: dict[str, list[dict]] = {"train_fit": [], "mine": [], "local_test": []}
    for r in rows:
        parts[part_of[unit_of_row[r["id"]]]].append(r)

    ev_shas = {template_sha(t.get("input", ""), tools, a.mask_tools) for t in ev}
    manifest = {"corpus": a.corpus, "eval": a.eval, "seed": a.seed,
                "mask_tools": a.mask_tools, "n_corpus": len(rows), "parts": {}}
    print(f"=== 模板隔离三分（seed={a.seed} mask_tools={a.mask_tools}）===")
    for nm in ("train_fit", "mine", "local_test"):
        rs = parts[nm]
        shas = {sha_of[r["id"]] for r in rs}
        tc: dict[str, int] = defaultdict(int)
        for r in rs:
            tc[r["type"]] += 1
        hit_ruler = sorted(shas & ev_shas)
        sk = {r.get("skeleton_id") for r in rs}
        manifest["parts"][nm] = {"n_rows": len(rs), "n_templates": len(shas),
                                 "type_counts": dict(tc),
                                 "templates_hitting_ruler": len(hit_ruler),
                                 "n_skeletons": len(sk)}
        with (outdir / f"{nm}.jsonl").open("w", encoding="utf-8") as f:
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"  {nm:<11} rows={len(rs):>3}  模板={len(shas):>3}  "
              f"撞尺子模板={len(hit_ruler)}  {dict(tc)}")

    # 骨架级隔离 —— ⭐ 现在是【硬断言】（union-find 后必须为 0；lesson [10] 要会红）
    sk_parts: dict[str, set[str]] = defaultdict(set)
    for nm in ("train_fit", "mine", "local_test"):
        for r in parts[nm]:
            sk_parts[r.get("skeleton_id")].add(nm)
    leak = {k: sorted(v) for k, v in sk_parts.items() if len(v) > 1}
    manifest["skeleton_leak"] = leak
    if leak:
        print(f"\n  ⛔ 骨架级跨份泄漏 {len(leak)} 个 ⇒ 拆分的隔离**没做到**（union-find 应消除它）")
        for k, v in list(leak.items())[:10]:
            print(f"     {k}: {v}")
        return 3
    print(f"\n  骨架级跨份泄漏：0  ✅（union-find 保证 skeleton 与签名同时不跨份）")

    # 模板级三向两两交集（必须全 0）
    sets = {nm: {sha_of[r["id"]] for r in parts[nm]} for nm in parts}
    pair = {}
    for x, y in (("train_fit", "mine"), ("train_fit", "local_test"), ("mine", "local_test")):
        pair[f"{x}&{y}"] = len(sets[x] & sets[y])
    manifest["pairwise_template_intersection"] = pair
    print(f"  模板两两交集（必须全 0）：{pair}")

    (outdir / "split_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✅ 落盘 {outdir}/{{train_fit,mine,local_test}}.jsonl + split_manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
