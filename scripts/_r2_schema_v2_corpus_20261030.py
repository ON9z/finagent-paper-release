# -*- coding: utf-8 -*-
"""D3-**S2** 的 6 键训练语料：把 `d2_mix` 里**抽取那 850 行**改成 6 键 schema，其余 1212 行**逐字节不动**。

⚠ 本件是 **S2 的准备件，不是 S2 的起跑件**：S2 只在 S1（prompt-only）通过后立项（预注册 §2）。
   提前建它只为**去掉 S2 的等待时间**（`/goal` 三：提高效率）；⛔ 它本身不构成训练。

⭐⭐ 为什么不能「只改题面前缀」（这是本件存在的理由，实测）：
   一个抽取训练行在语料里是**三处**东西，少改一处就是**训练/评测契约不一致**：
     ① `tasks.jsonl.input` —— 任务描述前缀（规则 1–7 + schema 块）
     ② `train_prompts.jsonl.prompt` —— 前缀 **+** 末尾「输出契约」后缀（`fields 必须且只能包含这些键：…`）
        ⚠ 后缀里还有一句「数值字段**只填数字**，不要带 % 或单位」—— 它与 `金额原文`（必须**带单位**）**直接冲突**，
          不改它 = 训练模型把单位删掉。
     ③ `y_hard.jsonl.y_hard` —— 目标（7 键 ⇒ 6 键）

⛔ 不改的：非抽取的 1212 行（它们的 schema 是 `tool/args`、`event_type/symbol` 等，与抽取无关）；
   行数、id、顺序、`skeleton_id`、`slots`、`type`、`doc` 全部照抄。

自证（全部要求 0）：
  ① 行数/ids/顺序 与源相同；② 非抽取行**逐字节**相同；
  ③ 抽取行：`=== 公告标题 ===` 之后逐字节相同、非金额字段相同；
  ④ **F4′**：新 `金额原文` 派生出的 (金额, 单位) 必须逐行等于旧 `首个金额_元`/`金额单位原文`；
  ⑤ 新 prompt 里不得残留 `首个金额_元` / `金额单位原文` / `7 个字段` / `7 个键`。
⚠ ⑤ 是**两侧**的：旧 prompt 必须**恰好**含有要被替换的那些串（`sub_once` 会断言命中 1 次）。

用法：python -X utf8 scripts/_r2_schema_v2_corpus_20261030.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
SRC_DIR = REPO / "logs/tmp/_mc4/r2_corpus_20261027/d2_mix"
OUT_DIR = REPO / "logs/tmp/_mc4/r2_corpus_20261027/d3_mix6"
TASK_PREFIX_SCRIPT = REPO / "scripts/_r2_schema_v2_tasks_20261030.py"
RULER = REPO / "scripts/_extract_ruler_20261027.py"

MARK_T = "=== 公告标题 ==="
MARK_B = "=== 公告正文 ==="
EXTRACT_KEYS = ("证券代码", "证券简称", "公告类型", "是否关联交易", "首个金额_元", "金额单位原文", "依据语句")
KEYS6 = ("证券代码", "证券简称", "公告类型", "是否关联交易", "金额原文", "依据语句")
LEFTOVER_BAN = ("首个金额_元", "金额单位原文", "7 个字段", "7 个键")

OLD_SUFFIX = ("\nfields 必须且只能包含这些键：证券代码, 证券简称, 公告类型, 是否关联交易, 首个金额_元, 金额单位原文, 依据语句\n"
              "数值字段**只填数字**，不要带 % 或单位。")
NEW_SUFFIX = ("\nfields 必须且只能包含这些键：证券代码, 证券简称, 公告类型, 是否关联交易, 金额原文, 依据语句\n"
              "数值字段**只填数字**，不要带 % 或单位（⚠ `金额原文` 例外：必须**逐字带上单位**，如 `1,234.56 万元`）。")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


TP = _load("schema_v2_tasks", TASK_PREFIX_SCRIPT)   # ⭐ 题面前缀**只有一个产出者**
R = _load("extract_ruler", RULER)


def sub_once(s: str, old: str, new: str, label: str) -> str:
    n = s.count(old)
    if n != 1:
        raise SystemExit("⛔ 替换 %s 命中 %d 次（要求恰好 1 次）⇒ 停" % (label, n))
    return s.replace(old, new)


def amount_token(content: str):
    """`金额原文` 标签 = `gold_of` 用的**同一个** token（同一条正则、同一个 `group(0).strip()`）。"""
    m = R.AMOUNT.search(content)
    return m.group(0).strip() if m else None


def derive(raw):
    if not isinstance(raw, str):
        return None, None
    m = R.AMOUNT.search(raw)
    if not m:
        return None, None
    try:
        return int(round(float(m.group(1).replace(",", "")) * R.MULT[m.group(2)])), m.group(2)
    except (ValueError, KeyError):
        return None, None


def is_extract(row) -> bool:
    f = ((row.get("criteria") or {}).get("fields") or {})
    return tuple(EXTRACT_KEYS)[0] in f and "首个金额_元" in f


def main() -> int:
    tasks = [json.loads(l) for l in (SRC_DIR / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    prompts = [json.loads(l) for l in (SRC_DIR / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    yhards = [json.loads(l) for l in (SRC_DIR / "y_hard.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    print("[源] tasks %d · train_prompts %d · y_hard %d" % (len(tasks), len(prompts), len(yhards)))

    ext_ids = [r["id"] for r in tasks if is_extract(r)]
    print("[源] 抽取行 %d · 非抽取行 %d" % (len(ext_ids), len(tasks) - len(ext_ids)))
    if not ext_ids:
        print("⛔ 没认出抽取行 ⇒ 停（判别式写错了）")
        return 2

    # 前缀必须**唯一**（否则手术不安全）—— 与题面件同一道自证
    prefixes = {r["input"].split(MARK_T, 1)[0] for r in tasks if is_extract(r) and MARK_T in r["input"]}
    print("[自证] 抽取行前缀种数 = %d（要求 1）" % len(prefixes))
    if len(prefixes) != 1:
        return 2
    old_prefix = prefixes.pop()
    new_prefix = TP.build_prefix(old_prefix)
    print("[前缀] %d → %d 字符" % (len(old_prefix), len(new_prefix)))

    # ── ① tasks.jsonl
    new_tasks, f4_bad, f4_tot = [], [], 0
    for r in tasks:
        if not is_extract(r):
            new_tasks.append(r)
            continue
        tail = r["input"].split(MARK_T, 1)[1]
        content = r["input"].split(MARK_B, 1)[1]
        raw = amount_token(content)
        n = dict(r)
        n["input"] = new_prefix + MARK_T + tail
        f = r["criteria"]["fields"]
        g = derive(raw)
        f4_tot += 1
        if g != (f.get("首个金额_元"), f.get("金额单位原文")):
            f4_bad.append((r["id"], raw, g, f.get("首个金额_元"), f.get("金额单位原文")))
        nf = {k: f.get(k) for k in KEYS6 if k != "金额原文"}
        nf["金额原文"] = raw
        n["criteria"] = dict(r["criteria"]); n["criteria"]["fields"] = nf
        new_tasks.append(n)

    # ── ② train_prompts.jsonl
    ext_set = set(ext_ids)
    new_prompts, p_stat = [], {"ext": 0, "verb": 0}
    for r in prompts:
        if r["id"] not in ext_set:
            new_prompts.append(r); p_stat["verb"] += 1; continue
        p = r["prompt"]
        p = TP.build_prefix(p)                    # 同一组 4 处替换（会断言各自命中 1 次）
        p = sub_once(p, OLD_SUFFIX, NEW_SUFFIX, "输出契约后缀")
        new_prompts.append({"id": r["id"], "prompt": p}); p_stat["ext"] += 1

    # ── ③ y_hard.jsonl
    new_y, y_stat = [], {"ext": 0, "verb": 0}
    for r in yhards:
        if r["id"] not in ext_set:
            new_y.append(r); y_stat["verb"] += 1; continue
        y = r["y_hard"]
        f = y.get("fields") or {}
        nf = {k: f.get(k) for k in KEYS6 if k != "金额原文"}
        # `y_hard` 里没有正文 ⇒ 从 tasks 的同 id 行取同一个 token（⛔ 不在这里重算第二种口径）
        nf["金额原文"] = next(amount_token(t["input"].split(MARK_B, 1)[1])
                              for t in tasks if t["id"] == r["id"] and is_extract(t))
        new_y.append({"id": r["id"], "y_hard": dict(y, fields=nf)}); y_stat["ext"] += 1

    # ── 自证 ①–⑤
    errs = []
    if len(new_tasks) != len(tasks) or len(new_prompts) != len(prompts) or len(new_y) != len(yhards):
        errs.append("行数变了")
    if [r["id"] for r in new_tasks] != [r["id"] for r in tasks]:
        errs.append("tasks id/顺序变了")
    if [r["id"] for r in new_prompts] != [r["id"] for r in prompts]:
        errs.append("prompts id/顺序变了")
    if [r["id"] for r in new_y] != [r["id"] for r in yhards]:
        errs.append("y_hard id/顺序变了")
    verb_bad = sum(1 for a, b in zip(tasks, new_tasks)
                   if not is_extract(a) and json.dumps(a, ensure_ascii=False) != json.dumps(b, ensure_ascii=False))
    body_bad = same4_bad = 0
    for a, b in zip(tasks, new_tasks):
        if not is_extract(a):
            continue
        if a["input"].split(MARK_T, 1)[1] != b["input"].split(MARK_T, 1)[1]:
            body_bad += 1
        fa, fb = a["criteria"]["fields"], b["criteria"]["fields"]
        if any(fa.get(k) != fb.get(k) for k in ("证券代码", "证券简称", "公告类型", "是否关联交易", "依据语句")):
            same4_bad += 1
    left = [r["id"] for r in new_prompts if r["id"] in ext_set
            and any(x in r["prompt"] for x in LEFTOVER_BAN)]
    print("[自证②③] 非抽取行改动 %d（要 0）· 抽取行正文改动 %d（要 0）· 非金额字段改动 %d（要 0）"
          % (verb_bad, body_bad, same4_bad))
    print("[自证④·F4′] 金额原文派生 == 旧标签：不符 %d / %d" % (len(f4_bad), f4_tot))
    for e in f4_bad[:5]:
        print("   ⚠ %s raw=%r derive=%r 旧=(%r,%r)" % e)
    print("[自证⑤] 新 prompt 残留禁用串的行 %d（要 0）" % len(left))
    for e in left[:5]:
        print("   ⚠ %s" % e)
    if errs or verb_bad or body_bad or same4_bad or f4_bad or left:
        print("⛔ 自证不过：%s ⇒ 停，⛔ 不落盘" % (errs or "-"))
        return 2

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shas = {}
    for name, rows in (("tasks.jsonl", new_tasks), ("train_prompts.jsonl", new_prompts), ("y_hard.jsonl", new_y)):
        txt = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        (OUT_DIR / name).write_text(txt, encoding="utf-8")
        shas[name] = hashlib.sha256((OUT_DIR / name).read_bytes()).hexdigest()
        print("[落盘] %s · %d 行 · sha256 %s" % (name, len(rows), shas[name][:16]))
    (OUT_DIR / "MIX_META.json").write_text(json.dumps({
        "_what": "D3-S2 语料 = d2_mix 的**抽取 850 行**改成 6 键（金额原文 + 派生），其余 1212 行逐字节不动",
        "_status": "预备件：S2 只在 D3-S1 通过后立项（docs/mc4-d3-schema-arithmetic-prereg-20261030.md §2）",
        "_prereg": "docs/mc4-d3-schema-arithmetic-prereg-20261030.md",
        "_src": str(SRC_DIR.relative_to(REPO)),
        "_n_rows": len(new_tasks), "_n_extract_converted": len(ext_ids),
        "_sha256": shas,
        "_three_places": ["tasks.jsonl.input", "train_prompts.jsonl.prompt(前缀+输出契约后缀)", "y_hard.jsonl.y_hard"],
        "_known_risk": "训练 prompt 与评测 prompt 本就不同（训练行末尾有输出契约后缀；评测没有）——"
                       "⚠ 这是 d2 就存在的差异，⛔ 不是本件引入的；S2 的判决必须带这一条读。",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[落盘] MIX_META.json")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
