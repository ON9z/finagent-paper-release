# -*- coding: utf-8 -*-
"""量「可达」—— ⚠ **本文件 2026-09-29 已被【订正过一次】，底下记着为什么。**

## ⚠⚠ 订正记录（⚠ 订正的是**我自己**的错误判据）
⭐ **第一版**（本次同日早些）把「可达」定义成 **「id 在注入面里【字面出现】」**，
  于是报出 **33 条 / 44 条「够不到」**，并**据此提出要建一道可达性闸**。
⛔ **那是假缺陷。** 理由：
  · ⭐ 注入块**按设计就不列条目正文**（外部顾问逐字：「**注入只放控制面，⛔ 不放数据面**」）
    —— 它给的是**分组计数 + 判据式片名**，⛔ 不是 id 清单 ✓
  · ⭐⭐ **可达的正确判据是「注入面给没给出【到达它的路】」**，⛔ 不是「id 字面出现」✓
  · ⭐ **实测验证（6 条抽样，走它自己声称的路）**：`--open` 里 **6/6 全部出现**（1–4 次）⇒ **可达** ✓
⇒ ⭐ 这与本仓那条一样：**判据用错 ⇒ 会造出看起来可信的假结论** ✓

## ⭐ 本版的两把尺子（⚠ **两个数都报，⛔ 不把口径藏起来**）
    A = 账本全表「首标记 == ⏳」的 id                （⚠ 权威 `backlog_status.parse()`）
    B = 在【注入面】里**字面出现**的 A 的 id           （⚠ 只作**观测**，⛔ 不是可达性）
    C = 走**注入面声称的那条路**（`backlog_status.py --open`）能取到的 A 的 id
  ⇒ ⭐ **A − C 才是「够不到」**；⚠ **A − B 只是「不字面出现」（⭐ 那是设计）** ✓

## ⚠ 空满足防线（本仓已记：两边都空 ⇒ 判据恒真）
    |A| == 0 或 |C| == 0 ⇒ **亮红**，⛔ 不当「全部可达」✓
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

sys.path.insert(0, "scripts")
import backlog_status as bs                                  # noqa: E402

PY = sys.executable
ROOT = pathlib.Path(".").resolve()


def main() -> int:
    d = bs.parse()
    items = [it for s in d["sections"] for it in s["items"]]
    A = sorted({re.sub(r"[\s*~]", "", str(it["id"]))
                for it in items if bs._lead_mark(str(it.get("status", ""))) == "⏳"})
    print("⭐ |A| 全表 ⏳ = %d" % len(A))

    r = subprocess.run([PY, "-X", "utf8", "scripts/check_pending.py"],
                       capture_output=True, cwd=str(ROOT))
    inject = r.stdout.decode("utf-8", "replace")
    sj = ROOT / "docs" / "anchor" / "slices.json"
    surface = inject + "\n" + (sj.read_text(encoding="utf-8") if sj.is_file() else "")
    print("   注入面 = check_pending %d 字节 + slices.json %d 字节" % (len(inject), len(surface) - len(inject)))

    r2 = subprocess.run([PY, "-X", "utf8", "scripts/backlog_status.py", "--open"],
                        capture_output=True, cwd=str(ROOT))
    openout = r2.stdout.decode("utf-8", "replace")
    print("   ⭐ 声称的路 `--open` = %d 字节" % len(openout))

    B = [x for x in A if x in surface]
    C = [x for x in A if x in openout]
    print()
    print("   ⚠ A − B（**不字面出现**）= %d  ← ⭐ 那是注入块的【设计】，⛔ 不是缺口" % (len(A) - len(B)))
    print("   ⭐ A − C（**走声称的路也取不到**）= %d  ← ⭐ **这才是「够不到」**" % (len(A) - len(C)))
    if A and (len(A) - len(C)):
        print("       ⚠ 明细（前 12）：%s" % ", ".join(sorted(set(A) - set(C))[:12]))

    # ⚠ 空满足防线：⛔ 两边都空 ⇒ 这条判据是恒真的
    if not A or not C:
        print()
        print("⛔⛔ **空满足风险**：|A|=%d |C|=%d ⇒ ⚠ 本判据在此输入下会【假绿】" % (len(A), len(C)))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
