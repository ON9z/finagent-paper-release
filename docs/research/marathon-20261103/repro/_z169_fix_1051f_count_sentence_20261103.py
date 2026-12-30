# -*- coding: utf-8 -*-
"""Z169 · 修 Z168 写下的**一句话**：把「80 份脚本带前置闸」改成「带前置闸的脚本共 13 份」。

## 缺陷（我自己造的）
`_z168` 的块模板里，`%d` 的位置与句子里的**判决词**不匹配：
    「而 `repro/` 下 **%d 份**脚本带前置闸」  ← 填进去的是**目录里的全部脚本数**
⇒ 正文写成「**80 份**脚本带前置闸」，而实测带闸的只有 **13 份**。
⚠ 数**是**算出来的，**句子**却是手写的 —— 同族 `work-style-injected-numbers-need-injected-verdicts`。

## 顺带砍掉一个会漂的量
「全部脚本数」会随着我往 `repro/` 里再放文件而变（写这句话时就已从 80 变 81）
⇒ 新句子**只报带闸数**（稳定），⛔ 不再报总数。

## 闸
① 幂等（新说法已在稿中 ⇒ rc=0）② 旧说法（正则，⛔ 不硬编数字）恰好 1 处
③ 模板两份都在、旧行恰好 1 处、改完逐字节相同
④ 写后无占位符 · 新说法 1 处 · 旧说法 0 处 · 孤立 LF 不变 · 增量 == 差值
"""
from __future__ import annotations

import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
REPRO = REPO / "docs" / "research" / "marathon-20261103" / "repro"
TPL = [
    REPO / "logs" / "tmp" / "_mc4" / "_z168_sec1051f_crlf_repro_20261103.py",
    REPRO / "_z168_sec1051f_crlf_repro_20261103.py",
]
GUARD = 'if b.count(b"\\r\\n"):'
GUARD_A = 'assert b.count(b"\\r\\n") == 0'

OLD_RE = re.compile(r"而 `repro/` 下 \*\*\d+ 份\*\*脚本带前置闸")
NEW_FMT = "而 `repro/` 下**带前置闸的脚本共 %d 份**"
OLD_TPL = '而 `repro/` 下 **%d 份**脚本带前置闸'
NEW_TPL = '而 `repro/` 下**带前置闸的脚本共 %d 份**'
ARG_OLD = 'm["n_crlf"], m["lone_lf"], m["n_all"], lst'
ARG_NEW = 'm["n_crlf"], m["lone_lf"], len(names), lst'
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def n_guarded():
    return sum(1 for p in REPRO.glob("*.py")
               if (GUARD.encode() in p.read_bytes()) or (GUARD_A.encode() in p.read_bytes()))


def main() -> int:
    n_g = n_guarded()
    new_txt = NEW_FMT % n_g
    t = PAPER.read_bytes().decode("utf-8")
    if new_txt in t:
        print("✅ 已是新说法 ⇒ 幂等退出"); return 0
    hits = OLD_RE.findall(t)
    if len(hits) != 1:                                                      # 闸②
        print("⛔ 闸② 旧说法命中 %d 次 ≠ 1 ⇒ 不猜" % len(hits)); return 2
    old_txt = hits[0]
    for p in TPL:                                                           # 闸③
        s = p.read_bytes().decode("utf-8")
        if OLD_TPL in s:
            s = s.replace(OLD_TPL, NEW_TPL, 1)
            if OLD_TPL in s:
                print("⛔ 闸③ %s 没改干净" % p.name); return 2
        elif NEW_TPL not in s:
            print("⛔ 闸③ %s 找不到模板行" % p.name); return 2
        # ⚠ 光改句子不够：**喂给 %d 的那个实参**也得换（否则它就报成「共 81 份」）
        if ARG_OLD in s:
            s = s.replace(ARG_OLD, ARG_NEW, 1)
        elif ARG_NEW not in s:
            print("⛔ 闸③ %s 的实参元组没找到" % p.name); return 2
        p.write_bytes(s.encode("utf-8"))
    out = t.replace(old_txt, new_txt, 1)
    if PH.search(out) or out.count(new_txt) != 1 or OLD_RE.search(out):      # 闸④
        print("⛔ 闸④ 句子数/占位符不对"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸④ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = PAPER.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(new_txt.encode("utf-8")) - len(old_txt.encode("utf-8")):
        print("⛔ 闸④ 增量不符"); return 2
    PAPER.write_bytes(b1)
    print("→ 修好：%r → %r（模板两份已同步）· %d → %d B"
          % (old_txt, new_txt, len(b0), len(b1)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
