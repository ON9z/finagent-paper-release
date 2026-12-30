# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 找正确的 thscode 格式 ⇒ 打开【仓单 + 基差】两个新维度。

## 为什么（⚠️ 我此前用 `RB.SHF` 失败）
⭐ `futures-warehouse-receipts --thscode RB.SHF` ⇒ **空输出** ⇒ ⚠️ 格式不对
⇒ ⭐ **本器从 `futures-contracts` / `tickers-search` 拿【真 thscode】** ✓
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CLI = pathlib.Path(r"C:/Users/<USER>\Financial-API\python\toolkit\fuyao\scripts\fuyao.py")
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"


def key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("HITHINK_FINANCE_API_KEY") and "=" in line:
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def run(args: list, k: str, n: int = 2000) -> str:
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = k
    p = subprocess.run([PY, "-X", "utf8", str(CLI)] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120,
                       env=env, cwd=r"C:/Users/<USER>\Financial-API")
    return ((p.stdout or "").strip() + ("||ERR:" + (p.stderr or "").strip()[:150]
                                        if p.stderr else ""))[:n]


K = key()
print("⭐⭐⭐⭐⭐ 找 thscode 格式 ⇒ 打开仓单/基差")
print("═" * 104)
# ⭐ ① 合约清单（⚠ 看 thscode 长什么样）
print("  ── ① ⭐ futures-contracts（⚠ 看 thscode 格式）──")
out = run(["futures-contracts", "--limit", "3"], K, 1500)
print(out[:1200])
print()
# ⭐ ② 标的检索
print("  ── ② ⭐ tickers-search（⚠ 搜螺纹钢）──")
print(run(["tickers-search", "--q", "螺纹钢", "--limit", "5"], K, 1200))
print()
# ⭐ ③ 期货品种的 main_contract_thscode（⚠ 看金融期货的格式作参照）
print("  ── ③ ⭐ 金融期货的 main_contract_thscode（⚠ 作格式参照）──")
print(run(["futures-main"], K, 900))
