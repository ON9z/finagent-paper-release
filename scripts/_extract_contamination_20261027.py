# -*- coding: utf-8 -*-
"""第二能力面（抽取）· 污染审计：三个镜 + 负控 + 实体计数（可复算）。

⭐ `measure()` 返回**一个 dict**，`main()` 只负责打印，台账（`_mc4_ledger_20261027.py` §10.3）
  直接 `import` 这个函数取值 —— ⛔ 不许台账里再手写一份数字（准则 32：量到的 = 写下的）。

⚠ 训练面 = **学生臂真正看过的** `train_prompts.jsonl` 的 `prompt`（1212 行）。
⚠ 比对前**两侧都去掉全部空白**：训练件是 CRLF，题面里的正文换行位置也不同，
  不归一化 ⇒ 名字镜会把「本来就有」的算成「没有」（假阴性）。

⚠ 语料 sha 说明（2026-10-27 当场核）：`scripts/mc4_qlora_train.py::_sha()` 哈希的是
  `read_text()` 之后的 **LF 文本**，而盘上是 **CRLF** ⇒ 直接对字节算 sha 会「对不上」。
  本脚本按同一口径（LF 文本）复算，并与 `TRAIN_MANIFEST.json` 对拍 —— 对不上就 rc=2。

用法：
  python -X utf8 scripts/_extract_contamination_20261027.py
"""
from __future__ import annotations

import collections
import hashlib
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
TASKS = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_20261027.jsonl"
CORPUS = REPO / "logs/tmp/_mc4/magnet_corpus_v5_axes_20261026"
MANIFEST = REPO / "logs/tmp/_mc4/arms_v5_20261026/s20261019/TRAIN_MANIFEST.json"
BODY_SNIP = 40


def ws(s: str) -> str:
    return re.sub(r"\s+", "", s)


def measure() -> dict:
    """全部读数。⚠ 只读盘上文件，⛔ 不写任何东西、不调 API。"""
    out: dict = {}

    # ── 0. 语料指纹：按训练器自己的口径（LF 文本）对拍 manifest ──
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))["corpus_sha256"]
    fp = {}
    for name, want in man.items():
        got = hashlib.sha256((CORPUS / name).read_text(encoding="utf-8").encode()).hexdigest()
        fp[name] = {"sha": got, "want": want, "ok": got == want}
    out["fingerprints"] = fp

    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    # ⚠ 两个训练面**都量**：prereg §1.2.6 点名的 v5 方法是 tasks.jsonl 的 `input`（子集），
    #   而模型真正看到的是 train_prompts.jsonl 渲染后的 `prompt`（**超集** = input + system + 输出契约）。
    #   ⭐ 超集只会**多命中**、不会少命中 ⇒ 用它测出来的 0 比用子集测出来的 0 **更强**。
    tr = [json.loads(l) for l in (CORPUS / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    big = ws(" ".join(r["prompt"] for r in tr))                     # 超集（更严）
    tr2 = [json.loads(l) for l in (CORPUS / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
           if l.strip()]
    big2 = ws(" ".join(r.get("input") or "" for r in tr2))          # 子集（沿用 v5 口径)
    out.update(n_tasks=len(tasks), n_train_rows=len(tr), big_len=len(big), big2_len=len(big2))

    # ── 1. 正文镜：模型看到的那篇正文的开头，训练里有没有逐字出现过 ──
    body_hit = [t["id"] for t in tasks
                if ws(t["input"].split("=== 公告正文 ===", 1)[-1])[:BODY_SNIP] in big]
    body_hit2 = [t["id"] for t in tasks
                 if ws(t["input"].split("=== 公告正文 ===", 1)[-1])[:BODY_SNIP] in big2]

    # ── 2/3. 名字镜 / 代码镜：**题级**（有几题）与 **值级**（有几个 distinct 值）分开报 ──
    name_tasks, code_tasks = [], []
    names, codes = collections.Counter(), collections.Counter()
    name_null = code_null = name_sub = code_sub = 0
    for t in tasks:
        g = t["criteria"]["fields"]
        nm, cd = g.get("证券简称"), g.get("证券代码")
        name_null += nm is None
        code_null += cd is None
        if nm is not None:
            names[nm] += 1
            # ⚠ 长度 ≤2 的值（如债券简称被截成 '26'）**在 79 万字里必然平凡命中**
            #   ⇒ 不算进有效曝光（否则名字镜会虚高）
            if len(nm) > 2 and nm in big:
                name_tasks.append({"id": t["id"], "val": nm})
            if len(nm) > 2 and nm in big2:
                name_sub += 1
        if cd is not None:
            codes[cd] += 1
            if cd in big:
                code_tasks.append({"id": t["id"], "val": cd})
            if cd in big2:
                code_sub += 1

    # ── 3.5 ⭐ 镜子的**负控**：证明「0」不是「恒假」──────────────
    # ⚠ 准则 10：机能不能只证「绿」，要先证它**会红**。
    # ⚠ 走**与上面完全同一行**的表达式 —— 第一版我把 `=== 公告正文 ===` 也算进了 40 字切片，
    #   负控因此假红（镜没坏，是我的控制组装坏了）。控制组必须复用被测代码路径。
    probe = big[1000:1000 + BODY_SNIP]
    ctrl_body = ("=== 公告正文 ===\n" + probe).split("=== 公告正文 ===", 1)[-1]
    ctrl_snip = ws(ctrl_body)[:BODY_SNIP]
    ctrl_ok = bool(ctrl_snip) and ctrl_snip in big
    ctrl_name = next((c for c in names if len(c) > 2 and c in big), None)

    docsym = {t["doc"]["symbol"] for t in tasks}
    out.update(
        body_hit=body_hit, body_hit2=body_hit2,
        name_tasks=name_tasks, name_sub=name_sub,
        code_tasks=code_tasks, code_sub=code_sub,
        n_names_distinct=len(names), n_codes_distinct=len(codes),
        name_null=name_null, code_null=code_null,
        ctrl_ok=ctrl_ok, ctrl_name=ctrl_name, ctrl_probe=probe[:20],
        n_docsym=len(docsym),
        ok=all(v["ok"] for v in fp.values()) and ctrl_ok,   # ⚠ 镜恒假 ⇒ 整体不算成功
    )
    return out


def main() -> int:
    m = measure()
    print("【语料指纹】口径 = mc4_qlora_train._sha（sha256(read_text().encode())）")
    for name, v in m["fingerprints"].items():
        print("  %-20s %s  manifest=%s" % (name, "✅ 一致" if v["ok"] else "⛔ 不一致", v["want"][:12]))
    print()
    n = m["n_tasks"]
    print("题 %d · 训练行 %d · 超集(去空白) %d 字 · 子集(去空白) %d 字"
          % (n, m["n_train_rows"], m["big_len"], m["big2_len"]))
    print()
    print("【正文镜】模型所见正文前 %d 字（去空白）逐字出现：超集 %d/%d · 子集(v5 口径) %d/%d"
          % (BODY_SNIP, len(m["body_hit"]), n, len(m["body_hit2"]), n))
    for i in m["body_hit"][:10]:
        print("    ⚠ " + i)
    print()
    print("【名字镜】题级 超集 %d/%d · 子集 %d/%d · 值级 %d/%d distinct（金标 null 的 %d 题不计）"
          % (len(m["name_tasks"]), n, m["name_sub"], n,
             len({r["val"] for r in m["name_tasks"]}), m["n_names_distinct"], m["name_null"]))
    for r in m["name_tasks"]:
        print("    %s  %s" % (r["id"], r["val"]))
    print()
    print("【代码镜】题级 超集 %d/%d · 子集 %d/%d · 值级 %d/%d distinct（金标 null 的 %d 题不计）"
          % (len(m["code_tasks"]), n, m["code_sub"], n,
             len({r["val"] for r in m["code_tasks"]}), m["n_codes_distinct"], m["code_null"]))
    for r in m["code_tasks"]:
        print("    %s  %s" % (r["id"], r["val"]))
    print()
    print("【正文镜负控】塞入训练面第 1000–%d 字 ⇒ 镜%s（%s…）"
          % (1000 + BODY_SNIP, "命中 ✅ 非恒假" if m["ctrl_ok"]
             else "未命中 ⛔ 镜恒假，上面 0/379 不可用", m["ctrl_probe"]))
    print("【名字镜负控】已知有曝光的简称 %s ⇒ 镜%s"
          % (m["ctrl_name"] or "（无）",
             "命中 ✅ 非恒假" if m["ctrl_name"] else "⚠ 本批无已知曝光值，此镜未自证"))
    print()
    print("【实体】文档证券代码 %d 个 · 金标代码 %d 个 distinct · 金标简称 %d 个 distinct"
          % (m["n_docsym"], m["n_codes_distinct"], m["n_names_distinct"]))
    print("⚠ %d 题 ⇒ %d 个实体 ⇒ **题级 p 会被伪重复撑大**，必须同时报实体级符号检验。"
          % (n, m["n_docsym"]))
    if not m["ok"]:
        print()
        print("⛔ 语料指纹对不上 or 镜恒假 ⇒ 本节所有读数**不可用**（rc=2）")
        return 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
