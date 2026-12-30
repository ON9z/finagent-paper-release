# -*- coding: utf-8 -*-
"""Z125 · 修 §10.49 的标题层级（⚠ 我 3 分钟前自己写错的，**纯格式**，⛔ 不动任何字）。

## 症状
§10.49 的五个子标题被写成了 `## (a) …`（h2）⇒ 在论文大纲里与 `## §10.48` 平级，
读起来像**三个孤儿章**夹在 §10.48 与 §10.50 之间；而且 §10.49 自己**没有标题行**。

## 修法（字节锚定）
1. 只在 **`## §10.49` 区域**（从 `## (a) 为什么要改 §10.41(d) 的前置条件` 起、到 `## §10.50` 止）内操作。
2. 该区域内把行首 `## (` 改成 `### (` —— **必须恰好 5 处**（⛔ 多一处少一处都红）。
3. 在该区域第一行前插入 `## §10.49 预注册（修正件）…`。
4. 复核：全文 h2 里 `## (a)`/`## (b)`/… 的数量必须为 **0**；`## §10.49` 必须恰好 1 处。

## 闸
① 区域内 `\r\n## (` 恰好 5 处。
② 区域**不含**任何 `### (`（否则说明已经被改过 ⇒ 幂等退出，⛔ 不重复插标题）。
③ 改完 h2 大纲里不得再出现 `## (` 开头的行。
"""
from __future__ import annotations
import pathlib, sys

PAPER = pathlib.Path(r"C:/Users/<USER>\finagent\docs\research\marathon-20261103\PAPER-SKELETON-20261103.md")
START = "\r\n## (a) 为什么要改 §10.41(d) 的前置条件"
END = "\r\n## §10.50 "


def main() -> int:
    b = PAPER.read_bytes()
    i = b.find(START.encode("utf-8"))
    j = b.find(END.encode("utf-8"), i + 1)
    if i < 0 or j < 0:
        print("⛔ 找不到区域边界：i=%d j=%d" % (i, j), flush=True); return 2
    reg = b[i:j]
    if b"### (" in reg:                                                        # ── 闸②
        print("✅ 闸② 区域里已有 `### (` ⇒ 已经改过，幂等退出"); return 0
    n = reg.count(b"\r\n## (")
    if n != 5:                                                               # ── 闸①
        print("⛔ 闸① 区域里 `## (` 有 %d 处 ≠ 5" % n, flush=True); return 2
    new_reg = reg.replace(b"\r\n## (", b"\r\n### (")
    title = ("\r\n## §10.49 预注册（修正件）—— 那 183 道「换工具」到底是不是尺子过严"
             "\r\n\r\n> ⚠ 本节**只登记口径**，⛔ 不含任何读数；结果见 §10.51（跑完后追加）。"
             "\r\n> 预注册的作用是：让判决**不能**在看过结果之后再挑口径。").encode("utf-8")
    out = b[:i] + title + new_reg + b[j:]
    if PAPER.read_bytes().count(b"\r\n## (a) ") > 1:                           # 保险：别处不能有同名
        print("⚠ 全文别处还有 `## (a) ` —— 本次只改区域内的，⚠ 请人工核一遍", flush=True)

    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(out)
    import os
    os.replace(tmp, PAPER)
    after = PAPER.read_bytes()
    h2 = [ln for ln in after.decode("utf-8").replace("\r\n", "\n").split("\n") if ln.startswith("## (")]
    if h2:                                                                   # ── 闸③
        print("⛔ 闸③ 仍有 %d 行 h2 以 `## (` 开头：%s" % (len(h2), h2[:3]), flush=True); return 2
    if after.count("\r\n## §10.49 ".encode("utf-8")) != 1:
        print("⛔ §10.49 标题不是恰好 1 处", flush=True); return 2
    print("→ 修好：%d → %d B（+%d）· 区域内 5 处 `## (` → `### (` · 新增 1 个 §10.49 标题"
          % (len(b), len(after), len(after) - len(b)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
