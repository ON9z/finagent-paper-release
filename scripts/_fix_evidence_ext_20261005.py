# -*- coding: utf-8 -*-
"""一次性修复：`docs/audit-20261005/*.txt` 被 `.gitignore:114 (*.txt)` 吃掉 ⇒ 改名 `.md` + 改引用。

⚠ 为什么必须修（2026-10-05 一手实测）：
   `.gitignore:114` 是 `*.txt` ⇒ 该目录 **8 个 .txt · 0 个被跟踪** ⇒
   我写的「原始输出落盘在【仓内跟踪路径】」是**假声明**（`work-style-salvage-must-scan-credentials`：
   一旦 ignore ⇒ 它就是**唯一副本**）。⛔ `logs/tmp` 那条教训我**看着它又犯了一次**。
⚠ ⛔ 不改 `.gitignore`（那是机制面，MECH_FROZEN）⇒ 只**改名**。
⚠ 逐字节替换（⛔ 不用 `Path.write_text` —— 它在 Windows 上把 LF 翻成 CRLF）。
⚠ ⛔ 不用通配符：文件清单**写死**。
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "audit-20261005"

FILES = [
    "F2F5-alpha-observability-20261005.txt",
    "F4-negcontrol-20261005.txt",
    "F4-oracle-20261005.txt",
    "F4-oracle-preflight-20261005.txt",
    "F4-synthetic-positive-control-20261005-BROKEN-instrument.txt",
    "F4-synthetic-positive-control-20261005.txt",
    "feedgate-announcement-parser-20261005.txt",
    "ollama-l0-offline-eval-20261005.txt",
]
REFERRERS = [
    "docs/audit-20261005/F2F5-baseline-and-untested-20261005.md",
    "docs/audit-20261005/LLM-AGENT-LANDING-VERDICT-20261005.md",
    "docs/audit-20261005/deepseek-f1beta-reframe-20261005.md",
    "docs/audit-20261005/land-A-distill-local.md",
    "tests/test_announcement_parser_contract_gate.py",
]


def main() -> int:
    # ① 改名（⛔ 显式清单，⛔ 无通配符）
    moved = []
    for name in FILES:
        src = D / name
        dst = D / (name[:-4] + ".md")
        if not src.exists():
            print("⚠ 不存在，跳过:", name)
            continue
        if dst.exists():
            print("⛔ 目标已存在，停:", dst.name)
            return 2
        src.rename(dst)
        moved.append((name, dst.name))
    print("① 改名 %d 个" % len(moved))
    for a, b in moved:
        print("   %s -> %s" % (a, b))

    # ② 改引用（逐字节）
    pairs = [(a, b) for a, b in moved]
    tot = 0
    for rel in REFERRERS:
        p = ROOT / rel
        if not p.exists():
            print("⚠ 引用件不存在:", rel)
            continue
        data = p.read_bytes()
        n = 0
        for a, b in pairs:
            if a.encode("utf-8") in data:
                n += data.count(a.encode("utf-8"))
                data = data.replace(a.encode("utf-8"), b.encode("utf-8"))
        if n:
            p.write_bytes(data)                      # ⛔ 逐字节，⛔ 不走 write_text
            print("   %-64s 改 %d 处" % (rel, n))
            tot += n
    print("② 改引用 %d 处" % tot)

    # ③ 读回核（⚠ 基准取自改【之前】的清单，⛔ 不是改后重算）
    print("③ 读回核：")
    ok = True
    for rel in REFERRERS:
        p = ROOT / rel
        if not p.exists():
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        hit_txt = sum(txt.count(a) for a, _ in pairs)
        hit_md = sum(txt.count(b) for _, b in pairs)
        flag = "✅" if hit_txt == 0 else "⛔"
        if hit_txt:
            ok = False
        print("   %s %-64s 旧名残留=%d 新名=%d" % (flag, rel, hit_txt, hit_md))
    for _, b in pairs:
        if not (D / b).exists():
            print("   ⛔ 目标不在盘:", b)
            ok = False
    print("③", "✅ 全绿" if ok else "⛔ 有残留")
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
