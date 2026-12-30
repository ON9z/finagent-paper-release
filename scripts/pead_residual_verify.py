# -*- coding: utf-8 -*-
"""PEAD 残项收口的【只读复核】工具（账本 id 45）。

⚠ 它只【报】，⛔ 不拦：**未接进任何钩子 / 测试 / 自动动作**（🧊 机制冻结）。
⭐ 判据（顾问 Q5 硬门）：预注册 · 分析脚本 · 主结果 JSON **三个 hash 前后全等**；
   报告 md **只追加**（前 N 字节逐字节不变，N = 基线里记的字节数）。

用法：  python -X utf8 scripts/pead_residual_verify.py
退出码：0 = 全符 · 1 = 有越界（打印每一条）
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = ROOT / "docs" / "pead-residual-20261004" / "freeze-baseline.json"
REPORT = "docs/pead-result-20261002.md"


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if not BASE.exists():
        print("⛔ 找不到基线：%s" % BASE)
        return 1
    base = json.loads(BASE.read_text(encoding="utf-8"))
    bad = 0
    print("PEAD 残项收口 · 只读复核（基线 %s）" % base.get("date"))
    for p, rec in base["files"].items():
        f = ROOT / p
        if not f.exists():
            print("  ⛔ 缺文件 %s" % p)
            bad += 1
            continue
        b = f.read_bytes()
        n0, h0 = rec["bytes"], rec["sha256_16"]
        if rec["policy"] == "forbidden_to_touch":
            same = (len(b) == n0) and (sha16(b) == h0)
            print("  %s %-34s %s" % ("✅" if same else "⛔", p,
                                     "未动" if same else f"变了！{h0}->{sha16(b)} ({n0}->{len(b)}B)"))
            bad += 0 if same else 1
        else:  # append_only：前 n0 字节必须逐字节不变
            pref_ok = len(b) >= n0 and sha16(b[:n0]) == h0
            grew = len(b) - n0
            print("  %s %-34s 只追加：前缀%s · 新增 %+d B" %
                  ("✅" if pref_ok else "⛔", p, "不变" if pref_ok else "**变了！**", grew))
            bad += 0 if pref_ok else 1
    print("\n结论：%s" % ("✅ 全符 —— 冻结面未动、报告只追加" if bad == 0 else f"⛔ {bad} 条越界"))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
