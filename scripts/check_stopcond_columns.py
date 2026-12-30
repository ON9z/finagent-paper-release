# -*- coding: utf-8 -*-
"""核：`docs/pending-decisions-20260926.md` 的「默认动作」块里，§A–§F 每节是否都已有「不做后果」栏。

⭐ 为什么有这个脚本：该页 §F 第 2 条（逐字）要求「为上面任何一条写『什么情况下不做/回退/升级』」——
   ⚠ 而那句话**没有可复跑的判据**，于是「做没做」只能靠读 ⇒ ⭐ 本脚本把它变成一个数 ✓

⭐ 只读。⭐ 用法：
     python -X utf8 scripts/check_stopcond_columns.py          # 人读
     python -X utf8 scripts/check_stopcond_columns.py --json   # 机读
   ⚠ 退出码：**0 = 六节都有** · **1 = 有缺**（⚠ 从不因「找不到节」而静默返回 0）

⚠ 下界断言（本仓规矩：**数出来的闸必须断言下界**）—— 节数 < 6 直接算失败，
   ⛔ 否则解析一塌（`STARTS` 空）它会报「缺 0 个」而全绿。
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "pending-decisions-20260926.md"
COL = "不做后果"
MIN_SECTIONS = 6
# ⭐ 只认「默认动作」块里的那 6 个节标题（⚠ 该页别处也有 `## §F`，别把两个 `§F` 混了）
_START = re.compile(r"^### §([A-F])（")
_BLOCK_FROM = 60          # ⚠ 「默认动作」块起于 :68 附近（这页更早的部分没有这些 `###`）


def sections(text: str) -> list[tuple[str, int, int]]:
    lines = text.split("\n")
    starts: dict[str, int] = {}
    for i, ln in enumerate(lines, 1):
        m = _START.match(ln)
        if m and i > _BLOCK_FROM:
            starts.setdefault(m.group(1), i)
    order = sorted(starts, key=lambda k: starts[k])
    out = []
    for idx, k in enumerate(order):
        end = starts[order[idx + 1]] if idx + 1 < len(order) else len(lines)
        out.append((k, starts[k], end))
    return out


def main(argv: list[str]) -> int:
    text = PAGE.read_text(encoding="utf-8")
    secs = sections(text)
    lines = text.split("\n")
    rows = []
    for k, a, b in secs:
        seg = "\n".join(lines[a - 1:b - 1])
        rows.append({"section": k, "start": a, "end": b, "has_col": COL in seg,
                     "n": seg.count(COL)})
    have = [r["section"] for r in rows if r["has_col"]]
    lack = [r["section"] for r in rows if not r["has_col"]]
    ok = (len(secs) >= MIN_SECTIONS) and not lack

    if "--json" in argv:
        print(json.dumps({"sections": rows, "have": have, "lack": lack,
                          "min_sections": MIN_SECTIONS, "ok": ok},
                         ensure_ascii=False, indent=1))
    else:
        print("页 = %s（%d 行）" % (PAGE.name, text.count("\n") + 1))
        print("节数 = %d（下界 %d）%s" % (len(secs), MIN_SECTIONS,
                                       "" if len(secs) >= MIN_SECTIONS else "  ⛔ 塌了"))
        for r in rows:
            print("   §%s 行 %d-%d ⇒ 「%s」%d 次 %s"
                  % (r["section"], r["start"], r["end"], COL, r["n"],
                     "✅" if r["has_col"] else "⛔ 缺"))
        print("\n有 = %s" % (have or "（无）"))
        # ⚠ 节数塌了的时候**不许**印「全有」—— ⛔ 否则退出码对、文字撒谎
        #   （⚠ 本仓：静默失败与正常不可区分）；⭐ 由喂靶案例③抓到。
        if len(secs) < MIN_SECTIONS:
            print("缺 = ⚠ 判不了（节数 %d < %d，解析塌了 —— ⛔ 这不是「全有」）"
                  % (len(secs), MIN_SECTIONS))
        else:
            print("缺 = %s" % (lack or "（无）✅ 全有"))
        if not ok and len(secs) >= MIN_SECTIONS:
            print("\n⚠ 缺的是 §%s —— ⚠ 本页 §F 第 2 条的剩余动作"
                  "（给这两张表补「不做后果」栏；⚠ 内容决策相关，⛔ 不代写）" % " · §".join(lack))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
