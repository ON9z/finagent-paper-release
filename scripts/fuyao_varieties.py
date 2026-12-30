# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 落盘 Fuyao 官方【品种规格表】（⚠ 手续费/保证金/乘数/tick/主力）。

## 为什么（⚠️ 这修正我此前的三个估算）
| 我此前 | ⭐ Fuyao 官方 |
|---|---|
| ⚠️ 保证金率【估 9%】| ⭐ **`margin_rate`（每品种不同）** |
| ⚠️ 手续费【实测 rb 1.01bps】| ⭐ **`transaction_fee_rate`** |
| ⚠️ 乘数【从 spec 表读】| ⭐ **`contract_multiplier`** |
| ⚠️ 主力【靠 OI 猜】| ⭐ **`main_contract_thscode`** |
| ⚠️ tick【不知】| ⭐ **`tick_size`**（⚠️ 算滑点必需）|
⇒ ⭐⭐ **即：⭐ 这张表能让我的回测【从估算变成实测】** ✓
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
OUT = ROOT / "logs" / "fuyao_varieties.json"


def key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("HITHINK_FINANCE_API_KEY") and "=" in line:
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def main() -> int:
    K = key()
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = K
    print("⭐⭐⭐⭐⭐ 落盘 Fuyao 官方品种规格表")
    print("═" * 104)
    p = subprocess.run([PY, "-X", "utf8", str(CLI), "futures-varieties"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, env=env,
                       cwd=r"C:/Users/<USER>\Financial-API")
    out = (p.stdout or "").strip()
    if not out:
        print("  ⛔ 空输出 · stderr=%s" % (p.stderr or "")[:150])
        return 2
    j = json.loads(out)
    # ⭐ 顶层就是 {timestamp, item}
    item = j.get("item") if isinstance(j, dict) else None
    if item is None and isinstance(j, dict) and isinstance(j.get("data"), dict):
        item = j["data"].get("item")
    if not item:
        print("  ⛔ 无 item · 顶层键=%s" % list(j.keys())[:8])
        return 2
    print("  ⭐ 品种数 = **%d**" % len(item))
    OUT.write_text(json.dumps(item, ensure_ascii=False, indent=1), encoding="utf-8")
    print("  ✅ 已落盘 %s（%.0f KB）" % (OUT.name, OUT.stat().st_size / 1024))
    print()
    # ⭐ 打印与我策略相关的字段
    print("  ── ⭐ 关键字段（⚠ 我策略用的品种）──")
    print("  %-6s %-14s %8s %10s %9s %9s %8s %s"
          % ("品种", "官方主力", "保证金", "乘数", "tick", "手续费率", "夜盘", "名称"))
    print("  " + "-" * 88)
    want = {"sc", "fu", "bu", "TA", "p", "y", "OI", "ni", "cu", "ru", "ag", "b",
            "zn", "CF", "al", "m", "rb", "hc", "au", "i", "c", "v", "l", "pp",
            "eg", "lu", "PF", "pg", "sn", "ss", "SA", "FG", "MA", "cs"}
    rows = []
    for x in item:
        vc = str(x.get("variety_code") or "")
        if vc not in want and vc.lower() not in want:
            continue
        rows.append((vc, x.get("main_contract_thscode"), x.get("margin_rate"),
                     x.get("contract_multiplier"), x.get("tick_size"),
                     x.get("transaction_fee_rate"), x.get("has_night_session"),
                     x.get("name")))
    rows.sort(key=lambda r: str(r[0]))
    for r in rows:
        print("  %-6s %-14s %8s %10s %9s %9s %8s %s"
              % (r[0], r[1], r[2], r[3], r[4], r[5],
                 "是" if r[6] else "否", str(r[7])[:10]))
    print()
    print("  ⭐ 覆盖：%d 个我关心的品种" % len(rows))
    print()
    # ⭐ 汇总统计
    allv = [x for x in item if x.get("margin_rate")]
    if allv:
        import statistics
        mr = [float(x["margin_rate"]) for x in allv]
        print("  ── ⭐ 全市场保证金率分布（n=%d）──" % len(mr))
        print("     ⭐ 中位 %.4f · 最小 %.4f · 最大 %.4f" %
              (statistics.median(mr), min(mr), max(mr)))
        print("     ⚠️ 我此前【假设 9%%】⇒ ⭐ 官方中位是 %.2f%%" % (statistics.median(mr) * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **手续费率单位未确证**（⚠️ 可能是万分比或百分比）")
    print("     ② ⚠ **保证金率是交易所基准**（⚠️ 期货公司会加收）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
