# -*- coding: utf-8 -*-
"""把总账里【嵌在别人行内】的 `| **A5x** |` 拆成独立行（A63）。

## 病灶（我今晚自己造的）
每次加行都用 `Edit` 把旧文本后面接 `<br>| **A5x** | …` ⇒ **`<br>` 之后没有【真换行】**
⇒ markdown 表格行没断开 ⇒ 新内容全塞进上一个 cell。
⚠ 而**状态机仍在涨**（382→390）⇒ **"逐项加行"每次都看起来成功了**。

## ⚠ 为什么用脚本而不是手工 Edit
**12 处手工编辑 = 12 次出错机会** —— 而"12 项嵌套"正是手工造成的。
⇒ 机械做，**且带三件套：备份 → 改 → 校验（不通过则还原）**。

## ⚠ 安全设计（准则 03：被打断在任意一点，留下的是不是原状？）
1. **先写备份**（`.bak_<时刻>`），且**备份存在才继续**
2. **只改【精确模式】**：`\\s*<br>\\| \\*\\*A5x/6x\\*\\* \\|` ⇒ 旧行首（`^| **A5x**`）**天然不匹配**
   （因为旧行首前面是 `\\n`，不是 `<br>`）⇒ **幂等**：跑第二遍不会重复改
3. **改后校验两条**：① 每个目标编号 `^| **Axx**` 命中 **恰好 1** ② 文件行数**只增不减**
4. **任一不过 ⇒ 从备份还原并退出非 0**

用法：
    python -X utf8 scripts/_fix_backlog_embedded_rows.py --dry    # 只看会改几处
    python -X utf8 scripts/_fix_backlog_embedded_rows.py          # 真改
"""
from __future__ import annotations

import argparse
import datetime as _dt
import pathlib as P
import re
import shutil
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BL = P.Path(__file__).resolve().parent.parent / "docs" / "backlog-master-20260917.md"

# ⚠ 精确模式：`<br>` + 可选空白 + `| **Axx** |`
#   ⚠ 旧行首长这样：`\n| **A50** |` ⇒ **前面是换行不是 `<br>`** ⇒ 不会误匹配 ⇒ **幂等**
TARGET = re.compile(r"\s*<br>\s*\| \*\*(A(?:5[0-9]|6[0-2]))\*\* \|")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    text = BL.read_text(encoding="utf-8", errors="replace")
    hits = TARGET.findall(text)

    # ⚠ 目标清单（A51 是真独立行，**不在目标内** —— 那是数据不是猜测）
    targets = sorted({m for m in hits})
    print(f"将拆分 {len(hits)} 处，涉及编号：{targets}")

    if a.dry:
        for m in TARGET.finditer(text):
            s = max(0, m.start() - 40)
            print("   …" + text[s:m.end() + 30].replace("\n", "\\n")[:110])
        return 0

    if not hits:
        print("⚠ 没有可拆的 ⇒ 要么已修好，要么模式不对。**不做任何事。**")
        return 1 if not targets else 0

    # ── 1. 备份（存在才继续）──
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = BL.with_suffix(BL.suffix + f".bak_{stamp}")
    shutil.copy2(BL, bak)
    assert bak.exists(), "备份没写成 ⇒ 中止"
    print(f"备份 → {bak.name}")

    before_lines = len(text.splitlines())
    new = TARGET.sub(lambda m: "\n| **" + m.group(1) + "** |", text)
    BL.write_text(new, encoding="utf-8")

    # ── 2. 校验 ──
    after = BL.read_text(encoding="utf-8", errors="replace")
    after_lines = len(after.splitlines())
    bad: list[str] = []
    for name in targets:
        n = len(re.findall(rf"^\| \*\*{name}\*\*", after, re.M))
        if n != 1:
            bad.append(f"{name}: 行首命中 {n}（应为 1）")
    if after_lines < before_lines:
        bad.append(f"行数减少 {before_lines}→{after_lines}")

    if bad:
        shutil.copy2(bak, BL)          # ⚠ 还原
        print("❌ 校验失败 ⇒ **已还原**：")
        for b in bad:
            print("   ", b)
        return 2

    print(f"✅ 通过：行数 {before_lines} → {after_lines}；每个编号行首命中 = 1")
    print(f"   ⚠ 备份保留在 {bak.name}（确认无误后可删）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
