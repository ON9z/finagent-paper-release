# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ Fuyao 期货接口实测 v2（⚠️ 用【查明的真参数】）。

## ⭐ 参数（⚠️ 从 `--help` 读出 · ⛔ 不猜）
| 接口 | 参数 |
|---|---|
| `futures-varieties` | 无 |
| `futures-contracts` | `--limit` `--offset` |
| `futures-main` | 无 |
| `futures-latest-basis` | 无 |
| `futures-basis-history` | `--thscode` `--spot-indicator-id` |
| `futures-warehouse-receipts` | `--thscode` `--start-date` `--end-date` |
| `futures-daily` | `--thscode` `--start` `--end` |
| `futures-contract-positions` | `--thscode` `--variety` `--date` |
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


def load_key() -> str:
    p = ROOT / ".env"
    if not p.exists():
        return ""
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("HITHINK_FINANCE_API_KEY") and "=" in line:
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def run(args: list, key: str) -> str:
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = key
    p = subprocess.run([PY, "-X", "utf8", str(CLI)] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120,
                       env=env, cwd=str(pathlib.Path(r"C:/Users/<USER>\Financial-API")))
    return (p.stdout or "").strip()


def show(nm: str, args: list, key: str, dump: int = 1) -> bool:
    out = run(args, key)
    if not out:
        print("  ⚠ %-26s 空输出" % nm)
        return False
    try:
        j = json.loads(out)
    except Exception:
        print("  ⚠ %-26s 非 JSON：%s" % (nm, out[:90]))
        return False
    if isinstance(j, dict) and j.get("code") not in (None, 0):
        print("  ⛔ %-26s code=%s · %s" % (nm, j.get("code"), str(j.get("message"))[:60]))
        return False
    # ⭐ 拿 item
    item = None
    if isinstance(j, dict):
        d = j.get("data")
        if isinstance(d, dict):
            item = d.get("item")
        elif isinstance(d, list):
            item = d
    else:
        item = j
    n = len(item) if isinstance(item, list) else "?"
    print("  ✅ %-26s **%s 条**" % (nm, n))
    if isinstance(item, list):
        for k in range(min(dump, len(item))):
            print("     ⭐ [%d] %s" % (k, str(item[k])[:260]))
    return True


def main() -> int:
    key = load_key()
    print("⭐⭐⭐⭐⭐ Fuyao 期货接口实测 v2（⚠ 真参数）")
    print("═" * 104)
    print("  ⭐ key：%s" % (("从 finagent/.env 读到 · %d 字符" % len(key)) if key else "⛔ 未找到"))
    print()
    tests = [
        ("⭐ 品种清单", ["futures-varieties"], 2),
        ("⭐ 官方主力", ["futures-main"], 2),
        ("⭐⭐ 最新基差", ["futures-latest-basis"], 2),
        ("⭐ 合约（前 3）", ["futures-contracts", "--limit", "3"], 2),
        ("⭐⭐ 仓单（rb 主连）", ["futures-warehouse-receipts", "--thscode",
                              "RB.SHF", "--start-date", "2026-09-01",
                              "--end-date", "2026-10-09"], 2),
        ("⭐⭐ 仓单（rb2601）", ["futures-warehouse-receipts", "--thscode",
                             "RB2601.SHF", "--start-date", "2026-09-01",
                             "--end-date", "2026-10-09"], 2),
        ("⭐ 日线（rb2701）", ["futures-daily", "--thscode", "RB2701.SHF",
                            "--start", "2026-09-25", "--end", "2026-10-09"], 2),
        ("⭐ 合约持仓", ["futures-contract-positions", "--thscode", "RB2701.SHF",
                     "--variety", "RB", "--date", "2026-09-30"], 1),
    ]
    ok = 0
    for nm, args, d in tests:
        try:
            if show(nm, args, key, d):
                ok += 1
        except Exception as e:
            print("  ⛔ %-26s %s" % (nm, str(e)[:70]))
    print()
    print("  ⭐ 成功 %d / %d" % (ok, len(tests)))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **thscode 格式可能错**（⚠️ 我用了 `RB.SHF`/`RB2601.SHF`）")
    print("     ② ⚠ **key 来自 `finagent/.env`**（⛔ 未打印）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
