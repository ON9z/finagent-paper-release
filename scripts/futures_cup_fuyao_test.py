# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ Fuyao / 同花顺期货接口【实测】（⚠️ 用 FinAgent .env 里的 key · ⛔ 不打印）。

## ⭐ 目标：拿我【从未有过】的两个维度
| # | 维度 | 接口 |
|---|---|---|
| **1** | ⭐⭐ **仓单** | `futures-warehouse-receipts` |
| **2** | ⭐⭐ **基差** | `futures-latest-basis` / `futures-basis-history` |
| **3** | ⭐⭐ **官方主力** | `futures-main` / `futures-secondary-main` |
| **4** | ⭐ 品种/合约 | `futures-varieties` / `futures-contracts` |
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
FAPI = pathlib.Path(r"C:/Users/<USER>\Financial-API")
CLI = FAPI / "python" / "toolkit" / "fuyao" / "scripts" / "fuyao.py"
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"


def load_key() -> str:
    """⭐ 从 FinAgent .env 读 key（⛔ 不打印值）"""
    p = ROOT / ".env"
    if not p.exists():
        return ""
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line.startswith("HITHINK_FINANCE_API_KEY"):
            if "=" in line:
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def run(args: list, key: str) -> tuple:
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = key
    p = subprocess.run([PY, "-X", "utf8", str(CLI)] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=90,
                       env=env, cwd=str(FAPI))
    return ((p.stdout or "").strip(), (p.stderr or "").strip())


def main() -> int:
    key = load_key()
    print("⭐⭐⭐⭐⭐ Fuyao 期货接口实测")
    print("═" * 104)
    print("  ⭐ key：%s（⚠️ 只报来源与长度 · ⛔ 不打印值）"
          % (("从 finagent/.env 读到 · %d 字符" % len(key)) if key else "⛔ 未找到"))
    if not key:
        return 2
    print()
    tests = [
        ("⭐ 品种清单", ["futures-varieties"]),
        ("⭐ 螺纹钢合约", ["futures-contracts", "--variety", "RB"]),
        ("⭐⭐ 官方主力", ["futures-main", "--variety", "RB"]),
        ("⭐⭐ 仓单（螺纹钢）", ["futures-warehouse-receipts", "--variety", "RB"]),
        ("⭐⭐ 最新基差（螺纹钢）", ["futures-latest-basis", "--variety", "RB"]),
        ("⭐ 交易时段", ["futures-session-timeline", "--thscode", "RB2701.SHF"]),
    ]
    ok = 0
    for nm, args in tests:
        try:
            out, err = run(args, key)
        except Exception as e:
            print("  ⛔ %-22s %s" % (nm, str(e)[:70]))
            continue
        if not out:
            print("  ⚠ %-22s 空输出 · stderr=%s" % (nm, (err or "")[:80]))
            continue
        try:
            j = json.loads(out)
        except Exception:
            print("  ⚠ %-22s 非 JSON：%s" % (nm, out[:100]))
            continue
        if isinstance(j, dict) and j.get("code") is not None and j.get("code") != 0:
            print("  ⛔ %-22s code=%s · %s" % (nm, j.get("code"), str(j.get("message"))[:70]))
            continue
        # ⭐ 提取条数
        item = None
        if isinstance(j, dict):
            d = j.get("data")
            if isinstance(d, dict):
                item = d.get("item")
            elif isinstance(d, list):
                item = d
        if item is None and isinstance(j, list):
            item = j
        n = len(item) if isinstance(item, list) else "?"
        print("  ✅ %-22s **%s 条**" % (nm, n))
        ok += 1
        if isinstance(item, list) and item:
            print("     ⭐ 样例：%s" % str(item[0])[:230])
            if len(item) > 1:
                print("     ⭐ 第2条：%s" % str(item[1])[:180])
    print()
    print("  ⭐ 成功 %d / %d" % (ok, len(tests)))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **参数名可能不对**（⚠️ 我按接口名猜的 `--variety`/`--thscode`）")
    print("     ② ⚠ **key 来自 `finagent/.env`**（⛔ 未打印）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
