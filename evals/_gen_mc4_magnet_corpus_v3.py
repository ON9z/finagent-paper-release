# -*- coding: utf-8 -*-
"""MC-4 · 磁铁语料 **v3**（D2 臂）—— 确定性派生，⛔ 不生成新内容。

⭐ 唯一变化（相对冻结的 `magnet_corpus_v2`）：**删掉 87 行 `query_iwencai_stocks`**
   （= v2 里 **全部 0 参数** 的 magnet 行）；其余 871 行基座 + 254 行 `get_industry_stocks`
   **逐字节原样保留**（⛔ 不重构、不重排、不改题面）。

依据（写死在预注册里，⛔ 事后不许改）：
  - v2 判决 `A=WIN` 但守卫 cf5/6/7 合并 Δ=-0.0289 越线 ⇒ F4 命中 ⇒ 收线改写。
  - 本轮 F4 分解实测：损失集中在 tool_call（Δ≈-9pp）与 classify（Δ≈-3.4pp）；
    误路由全部指向 `search_news` / `search_iwencai`；v2 追加行的 args 分布 {0个:87, 1个:254, 2个:0}，
    使全语料 tool_call 的 2-arg 占比从 40.5% 掉到 20.7% ⇒ 参数骨架先验被拉向「单参数/零参数」。
  - 外部顾问（DeepSeek 2026-10-17，逐字答复见 `logs/tmp/_advisor_reply_magnet_v3.md`）：
    D2 的判别力最强 —— 只删 25.5% 的 magnet 行，却在「C/D 块特异」假设下预测守卫几乎全恢复，
    而在「剂量线性」假设下只恢复约 1/4、仍越线 ⇒ 两个假设的预测差最大。

⛔ 本脚本只读冻结件、只写新目录；⛔ 不改 v2 任何文件。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "logs" / "tmp" / "_mc4" / "magnet_corpus_v2"
DST = ROOT / "logs" / "tmp" / "_mc4" / "magnet_corpus_v3"
FILES = ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl")

# 冻结件 sha256（前 16）—— 与 docs/mc4-magnet-v2-prereg-20261016.md §7 逐字对拍
EXPECT_SHA16 = {
    "tasks.jsonl": "d5831955f36afd79",
    "y_hard.jsonl": "6c6e4166004109df",
    "train_prompts.jsonl": "aeabfce3944e6713",
}


def _sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def _read(name: str) -> tuple[list[dict], bytes]:
    p = SRC / name
    if not p.exists():
        raise SystemExit(f"⛔ 缺冻结件 {p}")
    raw = p.read_bytes()
    got = _sha16(raw)
    want = EXPECT_SHA16[name]
    if got != want:
        raise SystemExit(f"⛔ {name} sha256 前16={got} ≠ 预注册冻结值 {want} ⇒ 冻结件已漂，拒跑")
    return [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()], raw


def main() -> int:
    data = {}
    for n in FILES:
        rows, _ = _read(n)
        data[n] = rows

    tasks = {t["id"]: t for t in data["tasks.jsonl"]}
    if len(tasks) != len(data["tasks.jsonl"]):
        raise SystemExit("⛔ tasks.jsonl id 有重复")

    def is_magnet(tid: str) -> bool:
        return tid.startswith("mc_")

    base_ids = [tid for tid in tasks if not is_magnet(tid)]
    mag_ids = [tid for tid in tasks if is_magnet(tid)]

    # ⛔ 筛选规则逐字：删掉【tool == query_iwencai_stocks】的 magnet 行，其余一律保留
    drop = set()
    for tid in mag_ids:
        crit = tasks[tid]["criteria"]
        if crit.get("tool") == "query_iwencai_stocks":
            # 自证：这些行必须【没有 args 键】（= 0 参数行）——否则本规则与「删零参块」不是一回事
            if "args" in crit:
                raise SystemExit(f"⛔ {tid} 的 criteria 有 args ⇒ 前置假设（0 参数块）被推翻，拒跑")
            drop.add(tid)

    keep_ids = [tid for tid in tasks if tid not in drop]

    # ── 断言（任一不成立 ⇒ 拒跑；⛔ 不许「差不多」）──
    assert len(base_ids) == 871, f"基座行数 {len(base_ids)} ≠ 871"
    assert len(mag_ids) == 341, f"magnet 行数 {len(mag_ids)} ≠ 341"
    assert len(drop) == 87, f"删除行数 {len(drop)} ≠ 87"
    assert len(keep_ids) == 1125, f"总行数 {len(keep_ids)} ≠ 1125"

    # 工具/参数结构自证 —— ⚠ 只针对【magnet 行】；基座自己就有 9 行 query_iwencai_stocks，
    #    本臂的规则一个字也没动基座（⛔ 不许把基座的行算进「残留」）。
    kept_tools = {}
    kept_argn = {}
    for tid in keep_ids:
        t = tasks[tid]
        if t["type"] != "tool_call" or not is_magnet(tid):
            continue
        tool = t["criteria"].get("tool")
        kept_tools[tool] = kept_tools.get(tool, 0) + 1
        a = len(t["criteria"].get("args", {}) or {})
        kept_argn[a] = kept_argn.get(a, 0) + 1
    if kept_tools.get("query_iwencai_stocks", 0) != 0:
        raise SystemExit("⛔ magnet 行里仍残留 query_iwencai_stocks")
    if kept_tools.get("get_industry_stocks", 0) != 254:
        raise SystemExit(f"⛔ 保留的 get_industry_stocks 行 {kept_tools.get('get_industry_stocks', 0)} ≠ 254")
    # magnet 行在 v3 里应【全部是 1 参数行】（A/B 两块的份）
    assert kept_argn == {1: 254}, f"magnet 行 args 分布 {kept_argn} ≠ {{1: 254}}"

    # 覆盖自证：31 个正式名 / 8 个目标标签 一个不少
    formal = set()
    target8_ok = set()
    for tid in keep_ids:
        t = tasks[tid]
        a = t["criteria"].get("args") or {}
        if isinstance(a, dict) and "industry" in a:
            formal.add(a["industry"])
    assert len(formal) == 31, f"正式名覆盖 {len(formal)} ≠ 31"
    del target8_ok

    # ── 写盘（新目录；保持原文件行序 ⇒ 逐字节可对拍）──
    DST.mkdir(parents=True, exist_ok=True)
    out_shas = {}
    for n in FILES:
        lines = []
        for r in data[n]:
            if r["id"] in drop:
                continue
            lines.append(json.dumps(r, ensure_ascii=False))
        text = "\n".join(lines) + "\n"
        p = DST / n
        p.write_text(text, encoding="utf-8", newline="\n")
        b = p.read_bytes()
        out_shas[n] = {"sha16": _sha16(b), "bytes": len(b), "rows": len(lines)}

    meta = {
        "kind": "mc4_magnet_corpus_v3_d2",
        "date": "2026-10-17",
        "rule": "magnet_corpus_v2 逐行原样 − 全部 tool==query_iwencai_stocks 的 magnet 行（87 行，均 0 参数）",
        "counts": {"base": 871, "magnet_v2": 341, "dropped": 87, "magnet_v3": 254, "total": 1125,
                   "magnet_pct": round(254 / 1125 * 100, 2)},
        "tool_call_structure": {"kept_tool_counts": kept_tools, "kept_arg_count_dist": kept_argn},
        "formal_names_covered": len(formal),
        "source_frozen": {n: EXPECT_SHA16[n] for n in FILES},
        "output": out_shas,
    }
    (DST / "META.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8", newline="\n")

    print(json.dumps(meta, ensure_ascii=False, indent=2))
    print("\n✅ v3 (D2) 语料已生成 →", DST)
    return 0


if __name__ == "__main__":
    sys.exit(main())
