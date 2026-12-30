# -*- coding: utf-8 -*-
"""为 v9 的**注意力压力轴**造填充料（⛔ 不含任何申万行业名）。

## 这条轴要回答什么
F18 说「契约只要能写进提示，就没有靶子」。剩下三条逃逸路径里，**只有一条是权重天生赢的**：
契约**仍然完整给老师**，但把**它和问题之间的距离**拉开 —— 老师要靠长上下文去取那一行，
学生靠权重直接答。

⇒ 自变量是**距离**（填充字数），别的一律不动：
   · 契约同一份（`C4_full`）· 金标同一份 · 题目同一份 · 预算同一份
   · ⛔ 不是「更难的知识」，是「同样的知识，放得更远」

## 措辞边界（⛔ 越界就是骗自己）
- 老师在这一轴上变差 ⇒ 只能写「**长上下文检索**上学生更稳」，⛔ 不能写「知道得更多」。
- 若老师不掉 ⇒ 这条轴也关掉，别硬撑。

## 填充料的三条硬要求
① **零泄漏**：一个字符都不许含 31 个一级 / 130 个二级 / 324 个三级行业名（整块扫描，⛔ 不是抽样）
② **多样**：⛔ 不许同一句重复 2000 次 —— 重复文本太容易被「跳读」，那不是注意力压力
③ **确定**：固定 seed 打乱，任何人重跑得到同一块

来源：本仓 `docs/**/*.md` 的中文行，按 ① 过滤后拼接。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import re
import time

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
RULER = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v9_l3map"
OUT = RULER / "filler_ctx.json"
SEED = 20261023
# ⚠ 中文大致 1 字 ≈ 0.6–0.7 token ⇒ 目标 token 数换算成字数取保守下界
TOK2CHAR = 1.6
# ⚠ 2026-10-23 订正：原来最高只到 **8000 token**（≈9k）。现代模型在 9k 上几乎不掉分
#   ⇒ 那一档**判不了**这条轴（X1 会「通过」，但通过的可能是「根本没测到」）。
#   加一档 **48000**（≈77k 字，仍在 128k 上下文内），才是真正的「大海捞针」。
# ⚠ 2026-10-23 第二版（**先量后改**）：用学生自己的 tokenizer 实测（`Qwen2.5-3B`，config 里
#   `max_position_embeddings=32768`、`rope_scaling=None`）：
#     老师题面（含 C4_full 契约）tok：K=0 ⇒ 3833 · 2000 ⇒ 6003 · 8000 ⇒ 11851 · 16000 ⇒ 20339
#       · 48000 ⇒ **52559**（+4k 生成 = 56655 ⇒ 超 32768 上限 23,887）
#   ⇒ **48000 这一档学生根本吃不下**，配对比较不成立 ⇒ 配对轴改用 **16000**（+4k 生成 = 24435 ✓）。
#   ⚠ 上面这组数是按**当前**填充块重量的；之前一版块量到 48000 ⇒ 54291 —— 那是**旧块**，⛔ 别混着引。
#   48000 块**仍生成、但当前没有题面文件消费它**（`tasks_ctx48000.jsonl` 已删）。
#   留着是因为「老师从多远开始掉」这条曲线本身有价值（见 program-critique §3）；
#   要用时改 `_gen_v9_ctx_tasks.py` 的 KS 加回 48000，⛔ 别以为它现在在跑。
TARGETS = [2000, 8000, 16000, 48000]

CJK = re.compile(r"[\u4e00-\u9fff]")
NAME = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]+")


def industry_names() -> set[str]:
    names = set()
    for line in (RULER / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        t = json.loads(line)
        for k in ("l1", "l2", "l3"):
            v = t["slots"].get(k)
            if v:
                names.add(v)
    return {n for n in names if len(n) >= 2}


def candidate_lines(names: set[str]) -> list[str]:
    out = []
    for p in sorted((ROOT / "docs").rglob("*.md")):
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for ln in txt.splitlines():
            ln = ln.strip()
            if len(ln) < 24 or not CJK.search(ln):
                continue
            if ln.startswith(("#", "|", "-", ">", "`", "*")):
                continue
            if any(n in ln for n in names):        # ① 零泄漏
                continue
            out.append(ln)
    return out


def main() -> int:
    names = industry_names()
    print("[1] 行业名总数 %d（一级/二级/三级并集，长度≥2）" % len(names))
    lines = candidate_lines(names)
    uniq = sorted(set(lines))
    print("[2] 候选行 %d / 去重 %d" % (len(lines), len(uniq)))
    if len(uniq) < 500:
        print("⛔ 干净行不足 500 条 ⇒ 造不出多样的填充料，拒绝落盘")
        return 2

    rng = random.Random(SEED)
    rng.shuffle(uniq)
    blocks: dict[str, str] = {}
    buf: list[str] = []
    total = 0
    need = {k: int(k * TOK2CHAR) for k in TARGETS}
    for ln in uniq:
        buf.append(ln)
        total += len(ln) + 1
        for k in TARGETS:
            if k not in blocks and total >= need[k]:
                blocks[k] = "\n".join(buf)
    for k in TARGETS:
        if k not in blocks:
            print("⛔ 干净文本不够拼 %d token（现有 %d 字）" % (k, total))
            return 2

    bad = 0
    for k, txt in blocks.items():
        leak = sorted({n for n in names if n in txt})
        print("[3] %5d token 档：%6d 字 · 泄漏行业名 %d %s"
              % (k, len(txt), len(leak), leak[:5]))
        bad += len(leak)
        # ② 多样：不同的行数占比
        rows = txt.splitlines()
        print("     行数 %d / 去重行数 %d（必须相等 ⇒ 无重复句）" % (len(rows), len(set(rows))))
        bad += len(rows) != len(set(rows))
        print("     sha256 %s" % hashlib.sha256(txt.encode()).hexdigest()[:16])

    if bad:
        print("\n⛔ 自证不全绿 ⇒ 不落盘")
        return 3

    payload = {"_meta": {
        "seed": SEED,
        # ⚠ 输入语料是 `docs/**/*.md`，**它会变**（我每轮都在往里写）⇒ 同一 seed 重跑**不保证**同一块。
        #   所以这里记下**本次**输入语料的指纹；下游只认落盘文本，⛔ 不重算。
        "source_files": len(list((ROOT / "docs").rglob("*.md"))),
        "source_digest": hashlib.sha256(
            "\n".join(sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").rglob("*.md"))).encode()
        ).hexdigest()[:16],
        "candidate_lines": len(lines), "unique_lines": len(uniq),
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "note": "⛔ 重跑不保证等价 —— 只认本文件里落下的文本",
    }}
    payload.update({str(k): v for k, v in blocks.items()})
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘 %s（档位 %s）" % (OUT, sorted(blocks)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
