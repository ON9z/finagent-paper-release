# -*- coding: utf-8 -*-
"""生成「歧义首标记」的**封存文档**（⚠ 本脚本存在的理由：⛔ 文本不进 shell）。

⚠⚠ **为什么写成 .py 而不是 shell heredoc**（⭐ 2026-09-29 我当天犯过两次）：
  我在 heredoc 里写了 markdown 反引号 ⇒ ⛔ **shell 把它们当命令执行**，
  第一次坏了自己的 echo，⭐ **第二次生成了一份 912 行全是 `command not found` 的垃圾文档** ✓
  ⭐ 本仓硬规矩逐字：「**文本进 shell ⇒ 先 Write 到 `.py` 文件再跑**」✓

⭐ 输出：`docs/AMBIGUOUS-BASELINE-20260929.md`
⛔ **不生成任何待办** —— ⭐ 账本自己声明过「清零 = 逐条改判决 = 一个决定」⇒ ⭐ 归用户 ✓
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, "scripts")
import backlog_status as bs                                  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "AMBIGUOUS-BASELINE-20260929.md"
BASELINE = 26
GATE = "tests/test_ledger_status_marks_are_ambiguous.py"
CENSUS = "scripts/_census_ambiguous_marks_20260929.py"

HEAD = """# ⭐ 封存：{n} 行「完成类首标记 + 待办词」的**已知基线**

> ⚠ 由 `{census}` 生成（⭐ 判据 = **权威** `backlog_status.creates_ambiguous_head`）。
> ⭐ **本清单【不生成任何待办】** —— 账本**自己声明过**：
> 「这一族**逐条歧义**（有的尾巴写着「✅ 已收口…」⇒ 首标记是对的；
>   有的逐字「待裁 A 还是 B」⇒ 首标记错了）⇒ **清零 = 逐条改判决 = 一个决定**」⇒ ⭐ **归用户** ✓
> ⚠ 闸 `{gate}` 已锁住**只许减不许增**（基线 **{base}** · 工具**事前拒** · 测试**事后抓** ·
>   下界断言 `MIN_CLOSED=150`）✓
> ⚠ 数字与「未收口」**无关**：`_is_done` **只看首标记** ⇒ 这些行**本来就被算成已收口**，
>   所以它们**不在未收口里**（⚠ 本清单纯粹是**可查**用途）✓

## ⭐ 当前 {n} 行（⚠ 权威判据，⛔ 非子串）

"""


def main() -> int:
    d = bs.parse()
    rows = [it for s in d["sections"] for it in s["items"]
            if bs.creates_ambiguous_head(bs._clean(str(it.get("status", ""))))]
    if not rows:
        print("⛔ 0 行 ⇒ ⚠ 先核判据是否失效（⛔ 别读成「问题解决了」）"); return 2
    lines = [HEAD.format(n=len(rows), census=CENSUS, gate=GATE, base=BASELINE)]
    for it in rows:
        st = str(it.get("status", "")).replace("<br>", " ").replace("|", "/")
        lines.append("- `%s` — %.150s\n" % (str(it["id"]), st))
    lines.append("\n⚠ 基线若是 **%d** 而实测 **%d** ⇒ ⛔ **不许增加**（闸会红）；"
                 "⭐ 减少是允许且欢迎的 ✓\n" % (BASELINE, len(rows)))
    OUT.write_text("".join(lines), encoding="utf-8")
    print("✅ 已写 %s（%d 行 · %d 字节）"
          % (OUT.relative_to(ROOT), len(rows), len(OUT.read_bytes())))
    if len(rows) != BASELINE:
        print("⚠ 实测 %d ≠ 基线 %d ⇒ ⭐ 闸的基线该更新了（⚠ 那是一个动作，先看测试怎么说）"
              % (len(rows), BASELINE))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
