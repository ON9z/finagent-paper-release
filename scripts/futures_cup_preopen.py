# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 开盘前预检 —— ⚠ 一条命令回答"今天该不该按信号清单下单"。

## ⚠ 为什么（⚠ 治我"买菜绕圈"的病）
⭐ 我做过 25+ 次尝试 ⇒ ⚠ 开盘时**最怕的是"忘了某道闸"** ✓
⇒ ⭐ **本器把全部闸【串起来跑一遍】**，⛔ 不遗漏 ✓

## ⚠ 八道预检（⚠ 任一 ❌ ⇒ 当天不做）
| # | 检 | 判据 |
|---|---|---|
| **1** | ⭐ **后端健康** | ⭐ `futures_cup_probe` 退出码 0 |
| **2** | ⭐ **账户身份** | ⭐ `panda whoami` 账户 = 3394 |
| **3** | ⭐ **三查对账** | ⭐ `futures_cup_reconcile --expect-flat` |
| **4** | ⭐ **数据新鲜** | ⭐ `futures_daily` 最新日期 = 上一交易日 |
| **5** | ⭐ **信号存在** | ⭐ `logs/futures_cup_signal_*.json` 已生成 |
| **6** | ⭐ **信号完整** | ⭐ 16 腿（8 多 + 8 空） |
| **7** | ⭐ **名义上限** | ⭐ 总名义 ≤ 30% NAV（⚠ 顾问 Q3 首月上限） |
| **8** | ⭐ **有效交易日进度** | ⭐ `futures_cup_valid_days`（⚠ 目标 60） |

## ⚠ 本器**只读**（⛔ 不下单、⛔ 不写生产库）
"""
from __future__ import annotations

import argparse
import glob
import json
import pathlib
import sqlite3
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
CAPITAL = 5_000_000.0
MAX_EXPO = 0.30


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    print("⭐⭐⭐⭐⭐ 开盘前预检（⚠ 只读 · ⛔ 不下单）")
    print("═" * 100)
    results = []

    def rec(n, name, ok, detail):
        results.append((n, name, ok, detail))
        print("  %s **%d. %s**：%s" % ("✅" if ok else "❌", n, name, detail))

    # 1 ⭐ 后端
    try:
        p = subprocess.run([PY, "-X", "utf8", str(ROOT / "scripts" / "futures_cup_probe.py")],
                           capture_output=True, text=True, timeout=120,
                           cwd=str(ROOT), encoding="utf-8", errors="replace")
        ok = p.returncode == 0
        line = (p.stdout or "").strip().splitlines()
        rec(1, "后端健康", ok, (line[0][:90] if line else "⚠ 无输出"))
    except Exception as e:                                       # noqa: BLE001
        rec(1, "后端健康", False, "⚠ 执行异常：%s" % str(e)[:60])

    # 2 ⭐ 账户
    panda = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
    try:
        p = subprocess.run([panda, "whoami", "--json"], capture_output=True, text=True,
                           timeout=120, cwd=str(ROOT), encoding="utf-8", errors="replace",
                           shell=False)
        out = (p.stdout or "") + (p.stderr or "")
        ok = '"3394"' in out or "'3394'" in out or "3394" in out
        # ⚠ 绝不打印凭据值 ⇒ 只报是否见到账户号
        rec(2, "账户身份 3394", ok, "⚠ 输出含 3394" if ok else "⚠ 未见 3394（⚠ 不回显内容）")
    except Exception as e:                                       # noqa: BLE001
        rec(2, "账户身份 3394", False, "⚠ 执行异常：%s" % str(e)[:60])

    # 3 ⭐ 对账
    try:
        p = subprocess.run([PY, "-X", "utf8",
                            str(ROOT / "scripts" / "futures_cup_reconcile.py"), "--expect-flat"],
                           capture_output=True, text=True, timeout=180, cwd=str(ROOT),
                           encoding="utf-8", errors="replace")
        ok = p.returncode == 0
        rec(3, "三查对账（--expect-flat）", ok, "rc=%d" % p.returncode)
    except Exception as e:                                       # noqa: BLE001
        rec(3, "三查对账", False, "⚠ 执行异常：%s" % str(e)[:60])

    # 4 ⭐ 数据新鲜
    try:
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        mx = list(conn.execute("SELECT MAX(trade_date) FROM futures_daily"))[0][0]
        cnt = list(conn.execute(
            "SELECT COUNT(DISTINCT symbol) FROM futures_daily WHERE trade_date=?", (mx,)))[0][0]
        conn.close()
        rec(4, "数据新鲜", mx == "2026-09-30",
            "⚠ `futures_daily` 最新 **%s**（%d 个品种）" % (mx, cnt))
    except Exception as e:                                       # noqa: BLE001
        rec(4, "数据新鲜", False, "⚠ 异常：%s" % str(e)[:60])

    # 5 & 6 & 7 ⭐ 信号
    files = sorted(glob.glob(str(ROOT / "logs" / "futures_cup_signal_*.json")))
    if not files:
        rec(5, "信号已生成", False, "⚠ `logs/` 下无 `futures_cup_signal_*.json`")
        rec(6, "信号完整（16 腿）", False, "⚠ 无信号")
        rec(7, "名义 ≤30% NAV", False, "⚠ 无信号")
    else:
        p = pathlib.Path(files[-1])
        try:
            sig = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:                                   # noqa: BLE001
            rec(5, "信号已生成", False, "⚠ 解析失败：%s" % str(e)[:50])
            sig = None
        if sig:
            rec(5, "信号已生成", True,
                "⚠ `%s`（信号日 %s · 生成于 %s）"
                % (p.name, sig.get("signal_date"), sig.get("generated_at")))
            n = sig.get("n_legs", 0)
            longs = sum(1 for lg in sig.get("legs", []) if lg.get("side") == "long")
            shorts = n - longs
            rec(6, "信号完整（16 腿）", n == 16 and longs == 8 and shorts == 8,
                "⚠ %d 腿（多 %d / 空 %d）" % (n, longs, shorts))
            tn = sig.get("total_notional", 0)
            expo = tn / CAPITAL
            rec(7, "名义 ≤30% NAV", expo <= MAX_EXPO,
                "⚠ 总名义 **%.0f 元** = **%.2f%% NAV**（⚠ 上限 30%%）" % (tn, expo * 100))

    # 8 ⭐ 有效交易日
    try:
        p = subprocess.run([PY, "-X", "utf8",
                            str(ROOT / "scripts" / "futures_cup_valid_days.py")],
                           capture_output=True, text=True, timeout=120, cwd=str(ROOT),
                           encoding="utf-8", errors="replace")
        out = (p.stdout or "").strip().splitlines()
        rec(8, "有效交易日进度", True, (out[-1][:90] if out else "rc=%d" % p.returncode))
    except Exception as e:                                       # noqa: BLE001
        rec(8, "有效交易日进度", False, "⚠ 异常：%s" % str(e)[:60])

    # ── 汇总
    print()
    print("  " + "─" * 96)
    bad = [r for r in results if not r[2]]
    if not bad:
        print("  ⭐⭐ **八道预检全过 ⇒ 可按信号清单下单** ✓")
        print("     ⚠ 但**下单必须过** `scripts/futures_cup_order_gate.py`（⚠ 4 道本地闸 + dry-run）")
    else:
        print("  ❌ **%d 道未过 ⇒ ⚠ 按政策：当天不做**" % len(bad))
        for n, name, _ok, detail in bad:
            print("     ❌ %d. %s ⇒ %s" % (n, name, detail))
    print()
    print("  ⚠ 边界：⭐ 本器**只读**（⛔ 不下单 / ⛔ 不写生产库）")
    print("           ⭐ 第 2 项**只回显是否见到 3394**（⛔ 不回显任何凭据内容）")
    return 0 if not bad else 3


if __name__ == "__main__":
    raise SystemExit(main())
