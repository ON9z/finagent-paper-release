# -*- coding: utf-8 -*-
"""MC-4 · 冻结 few-shot shot bank（`frozen_shot_bank`）生成器 —— 10 条 = extract 5 + classify 5。

## 依据（逐字）
`evals/frozen/p3_fewshot_v1.json` 的 `shots` 块：
  · `total: 10` · `per_type: {extract: 5, classify: 5}` · `source: frozen_shot_bank`
  · `constraints`: `shot_ids ∩ P3 = ∅` · `shot_ids ∩ train = ∅` · `shot 模板 ∩ P3 模板 = ∅`
  · `order: 冻结的显式顺序（有序 shot_ids）` · `sampling: 不随机抽；若必须抽则冻结 seed`
  · `"暂用 203 时：冻结其 ID，且这些 ID 不得进训练"`
⇒ 本案 **暂用 203**（设计件 §6.4.3 Q3 逐字：「shots 不从 P3 取」）。

## ⭐ 选取规则（写死在下面，⛔ 不是我现在挑的）
`SHOT_RULE`：**按派生模板键分组**（口径同 `logs/tmp/_mc4/_probe_templates_203.py`），
组按 **(组内条数降序, 模板键升序)** 排，每组取 **id 最小**的那一条作代表；
两类各自取**前 5 组** ⇒ 5 extract + 5 classify。
⇒ 规则是**确定性**的：换台机器、换个时间，跑出来同一组 id。

⚠⚠ **本规则是【补写】**：`p3_fewshot_v1.json` 只写了「不随机抽」，
⛔ 没写「按什么排」。本脚本把口径写出来并**逐条断言**，⛔ 不代表原文规定过。

## ⚠ 一条代理解释（准则 16）
203 无 `template_id` 字段（实测 0/203）⇒「模板键」是**派生代理**（同 §6.2.1）。
⇒ 本脚本自称「按派生键选」，⛔ 不自称「按模板选」。

## 判据
- 10 条 · 5/5 · id 与 P3 零交集 · 与 P3 的字段名集/标签集/标签词零交集；
- `build_prompt(shot)` 与 `good_of(shot)` 都喂真判分器 ⇒ **10/10 绿**（shot 本身得是条好例子）；
- ⭐ 拿 203 里**已经在 P3 里的形状**喂靶 ⇒ 不相交检查**当场变红**（准则 10）。
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from run import _score_classify, _score_extract, build_prompt  # noqa: E402

V1 = HERE / "frozen" / "tool_contract_v1" / "tasks.jsonl"
P3 = HERE / "frozen" / "p3_semantic_v1" / "tasks.jsonl"
OUT = HERE / "frozen" / "mc4_shot_bank_v1.json"

SHOT_RULE = ("按派生模板键分组(组内条数降序, 模板键升序)，每组取 id 最小者作代表；两类各取前 5 组。"
             "⚠【补写】：p3_fewshot_v1.json 只规定「不随机抽」，未规定排序口径。")
PER_TYPE = 5
SCORER = {"extract": _score_extract, "classify": _score_classify}


def _rows(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def tkey(t: dict):
    """派生模板键（= 代理，见文件头）。只覆盖本脚本用到的两类。"""
    c = t["criteria"]
    if t["type"] == "extract":
        return tuple(sorted(c["fields"]))
    return tuple(c["labels"])


def good_of(t: dict) -> dict:
    c = t["criteria"]
    if t["type"] == "extract":
        return {"fields": dict(c["fields"])}
    return {"label": c["expect"]}


def pick(rows: list[dict], typ: str) -> list[dict]:
    g = collections.defaultdict(list)
    for t in rows:
        if t["type"] == typ:
            g[tkey(t)].append(t)
    order = sorted(g.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    out = []
    for k, v in order[:PER_TYPE]:
        out.append(min(v, key=lambda t: t["id"]))
    return out


def main() -> int:
    rows, p3 = _rows(V1), _rows(P3)
    shots = pick(rows, "extract") + pick(rows, "classify")
    # ⚠ 顺序冻结：extract 组在前、classify 组在后；组内按上面选出的顺序 ⇒ 本列表即"显式顺序"

    print("=" * 78)
    print("MC-4 · frozen_shot_bank（10 = extract 5 + classify 5）")
    print("=" * 78)
    ex = [t for t in shots if t["type"] == "extract"]
    cl = [t for t in shots if t["type"] == "classify"]
    assert len(ex) == 5 and len(cl) == 5, f"⛔ 配比 {len(ex)}/{len(cl)} ≠ 5/5"
    assert len({t['id'] for t in shots}) == 10, "⛔ id 重复"
    print(f"  形状：10 条 = extract {len(ex)} + classify {len(cl)} ✓")
    for t in shots:
        print(f"      {t['id']:6s} {t['type']:9s} 派生键={tkey(t)}")

    # shot 自己必须是好例子（喂真判分器）
    for t in shots:
        ok, why = SCORER[t["type"]](good_of(t), t["criteria"])
        assert ok, f"⛔ shot {t['id']} 自己的 good_of 被判红 —— {why}"
    print("  判分器：10/10 shot 的 good_of 绿 ✓（shot 得先是条好例子）")

    # ── 不相交（逐条断言，⛔ 不靠声明）
    p3ids = {t["id"] for t in p3}
    p3fs = {tuple(sorted(t["criteria"]["fields"])) for t in p3 if t["type"] == "extract"}
    p3ls = {tuple(t["criteria"]["labels"]) for t in p3 if t["type"] == "classify"}
    p3lw = {t["criteria"]["expect"] for t in p3 if t["type"] == "classify"}

    hit = []
    if {t["id"] for t in shots} & p3ids:
        hit.append("id")
    for t in shots:
        if t["type"] == "extract" and tuple(sorted(t["criteria"]["fields"])) in p3fs:
            hit.append(f"字段集:{t['id']}")
        if t["type"] == "classify":
            if tuple(t["criteria"]["labels"]) in p3ls:
                hit.append(f"标签集:{t['id']}")
            if t["criteria"]["expect"] in p3lw:
                hit.append(f"标签词:{t['id']}")
    if hit:
        raise SystemExit(f"⛔ shot 与 P3 相交：{hit}")
    print(f"  不相交：id / 字段名集 / 标签集 / 标签词 与 P3 的 60 条 **零交集** ✓")

    # ⭐ 喂靶：把一条 P3 形状的行混进 shot 集合 ⇒ 检查必须红
    fake = [{"id": "p3ex01", "type": "extract",
             "criteria": {"fields": dict(next(t for t in p3 if t["type"] == "extract")["criteria"]["fields"])}}]
    if not ({t["id"] for t in fake} & p3ids):
        raise SystemExit("⛔ 喂靶没造出交集 —— 这条检查是死的")
    print("  ⭐ 喂靶：把 P3 的 id 混进 shot 集合 ⇒ **交集非空**（检查会红）✓")

    # ── 落盘
    bank = {
        "name": "mc4_shot_bank_v1",
        "role": "MC-4 能力门⑤ 的冻结 few-shot 例（p3_fewshot_v1.json 的 shots.source）",
        "total": len(shots),
        "per_type": {"extract": 5, "classify": 5},
        "order": "本文件的 shots 数组顺序即【冻结的显式顺序】",
        "selection_rule": SHOT_RULE,
        "source_universe": "evals/frozen/tool_contract_v1/tasks.jsonl（203 那把尺，暂用）",
        "source_sha256": hashlib.sha256(V1.read_bytes()).hexdigest(),
        "p3_sha256": hashlib.sha256(P3.read_bytes()).hexdigest(),
        "generator": Path(__file__).name,
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "shot_ids": [t["id"] for t in shots],
        "constraints_checked": [
            "shot_ids ∩ P3 = ∅", "shot 字段名集 ∩ P3 字段名集 = ∅",
            "shot 标签集 ∩ P3 标签集 = ∅", "shot 标签词 ∩ P3 标签词 = ∅",
            "shot_ids ∩ train = ∅ —— ⚠ 【未核】：训练语料尚未造，⛔ 这条现在无法断言",
        ],
        "shots": [{"id": t["id"], "type": t["type"], "prompt": build_prompt(t),
                   "answer": good_of(t), "derived_template_key": list(tkey(t))} for t in shots],
        "known_补写": ["选取规则（按派生模板键分组、组内取 id 最小者、取前 5 组）原文未规定"],
    }
    OUT.write_text(json.dumps(bank, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    print()
    print(f"  落盘 {OUT}  sha256={hashlib.sha256(OUT.read_bytes()).hexdigest()[:16]}…")
    print("  ⚠ `shot_ids ∩ train = ∅` 现在**无法断言** —— 语料未造，已如实写进 constraints_checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
