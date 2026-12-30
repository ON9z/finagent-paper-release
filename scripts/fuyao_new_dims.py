# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 打开两个新维度：⭐ 仓单 + 基差（⚠️ 用正确的 thscode）。

## ⚠️ 正确的 thscode（⚠️ 刚查明）
| 形式 | 例 |
|---|---|
| ⭐ **连续** | `RB00.SHF` · `A00.DCE` |
| ⭐ **具体合约** | `RB2701.SHF` · `A2611.DCE` |
⚠️ **交易所后缀大小写**：SHFE ⇒ `.SHF` · DCE ⇒ `.DCE` · CZCE ⇒ `.ZCE`（⚠️ 待验）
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
OUT = ROOT / "logs" / "fuyao_new_dims.json"


def key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("HITHINK_FINANCE_API_KEY") and "=" in line:
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def run(args: list, k: str) -> tuple:
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = k
    p = subprocess.run([PY, "-X", "utf8", str(CLI)] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120,
                       env=env, cwd=r"C:/Users/<USER>\Financial-API")
    return (p.stdout or "").strip(), (p.stderr or "").strip()


def parse(out: str):
    if not out:
        return None
    try:
        j = json.loads(out)
    except Exception:
        return None
    if isinstance(j, dict) and j.get("code") not in (None, 0):
        return None
    if isinstance(j, dict):
        d = j.get("data")
        if isinstance(d, dict):
            return d.get("item")
        if isinstance(d, list):
            return d
        return j.get("item")
    return j


def main() -> int:
    K = key()
    print("⭐⭐⭐⭐⭐ 打开新维度：仓单 + 基差")
    print("═" * 104)
    tests = [
        ("⭐⭐ 仓单·螺纹钢连续", ["futures-warehouse-receipts", "--thscode", "RB00.SHF",
                             "--start-date", "2026-08-01", "--end-date", "2026-10-09"]),
        ("⭐⭐ 仓单·豆一连续", ["futures-warehouse-receipts", "--thscode", "A00.DCE",
                            "--start-date", "2026-08-01", "--end-date", "2026-10-09"]),
        ("⭐⭐ 最新基差（无参）", ["futures-latest-basis"]),
        ("⭐ 基差历史·螺纹钢", ["futures-basis-history", "--thscode", "RB00.SHF"]),
        ("⭐ 日线·螺纹钢连续", ["futures-daily", "--thscode", "RB00.SHF",
                           "--start", "2026-09-25", "--end", "2026-10-09"]),
        ("⭐ 合约持仓·螺纹钢", ["futures-contract-positions", "--thscode", "RB00.SHF",
                           "--variety", "RB", "--date", "2026-09-30"]),
    ]
    saved = {}
    ok = 0
    for nm, args in tests:
        out, err = run(args, K)
        item = parse(out)
        if item is None:
            tag = "⚠ 空/错误"
            if err:
                tag += " · " + err[:90].replace("\n", " ")
            print("  %-22s %s" % (nm, tag))
            continue
        n = len(item) if isinstance(item, list) else "?"
        print("  ✅ %-22s **%s 条**" % (nm, n))
        ok += 1
        if isinstance(item, list) and item:
            print("     ⭐ [0] %s" % str(item[0])[:300])
            if len(item) > 1:
                print("     ⭐ [1] %s" % str(item[1])[:220])
        saved[nm] = item
    print()
    print("  ⭐ 成功 %d / %d" % (ok, len(tests)))
    if saved:
        OUT.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
        print("  ✅ 已落盘 %s（%.0f KB）" % (OUT.name, OUT.stat().st_size / 1024))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **CZCE 后缀未验**（⚠️ 我用 `.ZCE` 猜）")
    print("     ② ⚠ **key 取自 `finagent/.env`**（⛔ 未打印）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
