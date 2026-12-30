# -*- coding: utf-8 -*-
"""D3-S1 的题面件：把评测题面的**输出 schema** 换成 6 键（`金额原文` 逐字抄，金额/单位由确定性函数派生）。

依据：`docs/mc4-d3-schema-arithmetic-prereg-20261030.md` §3（单变量 = 输出 schema）。
⛔ 本件**只换题面前缀**，正文（`=== 公告正文 ===` 之后）**逐字节不动**，id/criteria/doc 原样。
    ⚠ 若正文动了一个字节，「只改题面」这句话就是假的 ⇒ 本件自带逐字节对拍闸。

做手术的方式：先断言 379 行的前缀**完全一致**（取第一条当前缀），
再在这个**唯一**字符串上做 4 处显式替换，每处都断言「恰好命中 1 次」（⛔ 不许正则乱扫）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
SRC = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_20261027.jsonl"
OUT = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_v2schema_20261030.jsonl"
META = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_v2schema_20261030.meta.json"
# ⭐ 同域子集：D2 的 96 题域（与 `window_D2_geo120-280-220_20261027.json` 的 `_task_ids` **逐 id 相同**）
#   ⚠ 只为省算力（6088 窗 → 1587 窗）且**保证与历次臂同域**；⛔ 不是换域、⛔ 不是换挑法
SUBSET_FROM = REPO / "logs/tmp/_mc4/extract_face_20261027/window_D2_geo120-280-220_20261027.json"
OUT96 = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_v2schema96_20261030.jsonl"
META96 = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_v2schema96_20261030.meta.json"
MARK_T = "=== 公告标题 ==="          # ⚠ 规则块在它之前；它之后（标题+正文）必须逐字节不动
MARK_B = "=== 公告正文 ==="


def sub_once(s: str, old: str, new: str, label: str) -> str:
    n = s.count(old)
    if n != 1:
        raise SystemExit("⛔ 替换 %s 命中 %d 次（要求恰好 1 次）⇒ 停" % (label, n))
    return s.replace(old, new)


def build_prefix(old: str) -> str:
    p = old
    p = sub_once(p, "你要从一份 A 股上市公司公告里抽取 7 个字段",
                 "你要从一份 A 股上市公司公告里抽取 6 个字段", "标题·字段数")
    p = sub_once(
        p,
        '{"fields": {"证券代码": ..., "证券简称": ..., "公告类型": ..., "是否关联交易": ...,\n'
        '            "首个金额_元": ..., "金额单位原文": ..., "依据语句": ...}}',
        '{"fields": {"证券代码": ..., "证券简称": ..., "公告类型": ..., "是否关联交易": ...,\n'
        '            "金额原文": ..., "依据语句": ...}}',
        "schema 块")
    p = sub_once(p, "（⛔ 不要输出这 7 个键之外的任何键）", "（⛔ 不要输出这 6 个键之外的任何键）", "键数提示")
    old56 = (
        "5. 首个金额_元：正文按**出现顺序**的第一个「数字 + 万元/亿元/元」的金额，换算成【元】的整数；没有 = null。\n"
        "   ⚠ 必须换算：万元 ×10000、亿元 ×100000000、元 ×1。⚠ 取**第一个出现的**，⛔ 不是最大的。\n"
        "6. 金额单位原文：与该金额一起出现的单位词，逐字：万元 / 亿元 / 元；没有金额 = null。\n"
        "7. 依据语句：")
    new5 = (
        "5. 金额原文：正文按**出现顺序**的第一个「数字 + 万元/亿元/元」的金额，**连同单位逐字抄下来**；没有 = null。\n"
        "   ⚠ 例：原文写 `1,234.56 万元` 就抄 `1,234.56 万元`；写 `6.2亿元` 就抄 `6.2亿元`。\n"
        "   ⛔ 不要换算、不要改写成元、不要补字或删字。⚠ 取**第一个出现的**，⛔ 不是最大的。\n"
        "6. 依据语句：")
    p = sub_once(p, old56, new5, "规则 5/6/7 重编号")
    return p


def main() -> int:
    rows = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        print("⛔ 源件为空")
        return 2
    prefixes = {r["input"].split(MARK_T, 1)[0] for r in rows if MARK_T in r["input"]}
    print("[自证①] 前缀种数 = %d（要求 1）· 行 %d" % (len(prefixes), len(rows)))
    if len(prefixes) != 1:
        print("⛔ 题面前缀不一致 ⇒ 本手术不安全（会改到别的东西）⇒ 停")
        return 2

    old_prefix = prefixes.pop()
    new_prefix = build_prefix(old_prefix)
    print("[题面] 前缀 %d → %d 字符" % (len(old_prefix), len(new_prefix)))
    print("-------- 新题面 --------")
    print(new_prefix)
    print("------------------------")

    out = []
    for r in rows:
        tail = r["input"].split(MARK_T, 1)[1]            # 标题 + 正文，原样
        n = dict(r)
        n["input"] = new_prefix + MARK_T + tail
        out.append(n)

    # ── 自证②：标题+正文逐字节对拍 + id/criteria/doc 完全一致
    bad_body = bad_id = bad_crit = 0
    for a, b in zip(rows, out):
        if a["input"].split(MARK_T, 1)[1] != b["input"].split(MARK_T, 1)[1]:
            bad_body += 1
        if a["id"] != b["id"]:
            bad_id += 1
        if json.dumps(a.get("criteria"), sort_keys=True, ensure_ascii=False) != \
           json.dumps(b.get("criteria"), sort_keys=True, ensure_ascii=False):
            bad_crit += 1
    print("[自证②] 正文变动 %d · id 变动 %d · criteria 变动 %d（全部要求 0）" % (bad_body, bad_id, bad_crit))
    if bad_body or bad_id or bad_crit:
        print("⛔ 「只改题面」不成立 ⇒ 停")
        return 2

    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    h = hashlib.sha256(OUT.read_bytes()).hexdigest()
    META.write_text(json.dumps({
        "_what": "D3-S1 题面件（6 键 schema：金额原文 + 派生）",
        "_prereg": "docs/mc4-d3-schema-arithmetic-prereg-20261030.md",
        "_src": str(SRC.relative_to(REPO)),
        "_src_sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
        "_out_sha256": h,
        "_n_rows": len(out),
        "_only_prefix_changed": True,
        "_prefix_old_len": len(old_prefix),
        "_prefix_new_len": len(new_prefix),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[落盘] %s · %d 行 · sha256 %s" % (OUT.name, len(out), h[:16]))
    print("[落盘] %s" % META.name)

    # ── 同域子集（96 题）
    if SUBSET_FROM.exists():
        ids = json.loads(SUBSET_FROM.read_text(encoding="utf-8"))["_task_ids"]
        by_id = {r["id"]: r for r in out}
        missing = [i for i in ids if i not in by_id]
        print("[子集] D2 域 %d 题 · 缺 %d" % (len(ids), len(missing)))
        if missing:
            print("⛔ 子集不是真子集 ⇒ 停（⛔ 不许拿别的域冒充同域）")
            return 2
        sub = [by_id[i] for i in ids]                    # ⚠ 顺序照 D2 的 `_task_ids`
        OUT96.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sub), encoding="utf-8")
        h9 = hashlib.sha256(OUT96.read_bytes()).hexdigest()
        META96.write_text(json.dumps({
            "_what": "D3-S1 题面件 · **与 D2 同域**的 96 题子集",
            "_prereg": str(pathlib.Path("docs/mc4-d3-schema-arithmetic-prereg-20261030.md")),
            "_full_sha256": h,
            "_subset_from": str(SUBSET_FROM.relative_to(REPO)),
            "_out_sha256": h9,
            "_n_rows": len(sub),
            "_note": "只省算力：6088 窗 → 1587 窗；域与该臂链的 96 题逐 id 相同",
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[落盘] %s · %d 行 · sha256 %s" % (OUT96.name, len(sub), h9[:16]))
    else:
        print("⚠ 缺 %s ⇒ 跳过 96 题子集" % SUBSET_FROM.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
