# -*- coding: utf-8 -*-
"""给账本 `W74` 补【完成证据】锚点（⚠ 它被 `test_closed_rows_have_evidence` 拦下）。

⚠⚠ **本脚本存在的理由**（⚠ 2026-09-29 当天第 3 次同型）：
  我**在 shell 里内联写带反引号的文本** ⇒ **shell 把反引号当命令执行** ⇒
  第一次坏了自己的 `echo`、第二次生成 912 行垃圾文档、⭐ **第三次让 Python 语法错** ✓
  ⭐ 本仓明训逐字：「**文本进 shell ⇒ 先 Write 到 `.py` 文件再跑**」✓
"""
from __future__ import annotations

import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None
P = pathlib.Path("docs/backlog-master-20260917.md")

ADD = (
    "  <br>⭐ **完成证据（四条都可复跑）**："
    "① `curl -s -m 8 http://localhost:8888/api/liveness` ⇒ "
    "`{alive:true, frozen:false, last_tick:2026-09-29 15:04:52}`；"
    "② `.watchdog.lock` 的 mtime = **18:22**（`ls -la` 可复跑）；"
    "③ `grep -c` 本日 FROZEN/HUNG 于仓根 `watchdog.log` ⇒ **0**；"
    "④ 采集读数：`stock_daily` 09-29 共 **7,080** 行，其中 `68` 前缀 **618** 行（= 基准）。"
)


def main() -> int:
    lines = P.read_text(encoding="utf-8").splitlines(keepends=True)
    for i, l in enumerate(lines):
        if l.startswith("| **W74** |"):
            assert "完成证据" not in l, "⛔ 已有证据锚点（幂等）"
            lines[i] = l.rstrip("\n") + ADD + "\n"
            P.write_text("".join(lines), encoding="utf-8")
            print("  ⭐ W74 已补证据（+%d 字）" % len(ADD))
            return 0
    print("  ⛔ 没找到 W74")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
