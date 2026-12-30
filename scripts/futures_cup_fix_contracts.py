# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A 路线清单的【合约月份修正】：⭐ 换到期后仍活跃的合约。

## 为什么（⚠ 由轮 38 的实测推出）
⛔ **轮 38 实测：我原清单里的 16 个 `2610` 合约【已经换月过去了】**
| 合约 | 成交量 | 单边 bps |
|---|---|---|
| `SH610` | ⛔ **4 手** | **102.69** |
| `ru2610` | ⛔ **16 手** | **91.48** |
| `lc2610` | ⚠ 952 手 | **138.50** |
⇒ ⛔ **中位 25.84 bps = 假设的 13 倍** ⇒ ⭐ **会摧毁策略** ✓
⭐ **而 `2701` 序列 13/14 个品种活跃**（⚠ 0.72~2.90 bps）✓

## ⚠ 本器做什么
⭐ **把 A 路线清单里的合约码【整体换成 2701 序列】**
⭐ **并【逐个取盘口验证】成交量与滑点**（⚠ 不换"死合约"）✓

## ⚠ 合约码规则（⚠ 从实测反推）
| 品种 | `2610` 形式 | ⭐ `2701` 形式 |
|---|---|---|
| 小写（上期/大商/能源）| `ru2610` | `ru2701` |
| 大写（郑商所）| `AP610` · `CF611` · `SA610` · `SH610` · `MA610` | ⭐ `AP701` · `CF701` · `SA701` · `SH701` · `MA701` |
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
# ⭐ 郑商所品种（⚠ 大写 + 3 位：1 位年 + 2 位月）
CZCE = {"AP", "CF", "SA", "SH", "MA", "SR", "TA", "OI", "RM", "FG", "SM", "SF",
        "UR", "PF", "PK", "LH", "CJ", "CY", "ZC", "WH", "PM", "RI", "PX", "PR"}


def code2701(var: str) -> str:
    if var.upper() in CZCE:
        return "%s701" % var.upper()
    return "%s2701" % var.lower()


def quote(sym: str) -> dict:
    p = subprocess.run([PANDA, "quote", sym, "--json"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=40)
    try:
        return (json.loads(((p.stdout or "") + (p.stderr or "")).strip()).get("data") or {})
    except Exception:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="logs/futures_cup_A_daily_2026-09-30.json")
    ap.add_argument("--min-vol", type=float, default=5000.0, help="⚠ 最低日成交量")
    ap.add_argument("--max-bps", type=float, default=5.0, help="⚠ 最高单边滑点")
    ap.add_argument("--emit", action="store_true")
    a = ap.parse_args()
    p = pathlib.Path(a.file)
    if not p.is_absolute():
        p = ROOT / p
    d = json.loads(p.read_text(encoding="utf-8"))
    print("⭐⭐⭐⭐⭐ A 路线清单的合约月份修正（⚠ 换到期后仍活跃的合约）")
    print("═" * 100)
    print("  ⭐ 原清单：%d 腿（⚠ 信号日 %s）" % (len(d["legs"]), d.get("signal_date")))
    print("  ⭐ 判定条件：⭐ 成交量 ≥ %.0f **且** 单边滑点 ≤ %.1f bps" % (a.min_vol, a.max_bps))
    print()
    print("  %-6s %-5s %-9s %-9s %12s %12s %10s %s"
          % ("品种", "方向", "原合约", "**新合约**", "成交量", "买一/卖一", "单边bps", "判定"))
    print("  " + "─" * 88)
    new_legs, bad = [], []
    for lg in d["legs"]:
        var = lg["symbol"]
        new = code2701(var)
        q = quote(new)
        vol = q.get("volume") or 0
        oi = q.get("openInterest") or 0
        b1, a1 = q.get("bidPrice1"), q.get("askPrice1")
        bps = None
        if b1 and a1 and b1 > 0:
            mid = (b1 + a1) / 2.0
            bps = (a1 - b1) / 2.0 / mid * 10000.0
        good = vol >= a.min_vol and bps is not None and bps <= a.max_bps
        tag = "⭐ 可用" if good else ("⛔ 量不足" if vol < a.min_vol else "⛔ 滑点大")
        if not good:
            bad.append((var, new, vol, bps))
        print("  %-6s %-5s %-9s %-9s %12.0f %12s %10s %s"
              % (var, "多" if lg["side"] == "long" else "空",
                 lg.get("contract_hint") or "—", new, vol,
                 ("%.1f/%.1f" % (b1, a1)) if b1 and a1 else "—",
                 ("%.2f" % bps) if bps is not None else "—", tag))
        lg2 = dict(lg)
        lg2["contract_hint"] = new
        lg2["live_volume"] = vol
        lg2["live_oi"] = oi
        lg2["half_spread_bps"] = round(bps, 3) if bps is not None else None
        lg2["contract_ok"] = good
        new_legs.append(lg2)
        time.sleep(0.6)
    print()
    print("  ── ⭐⭐⭐ 汇总 ──")
    print("     ⭐ **可用 %d / %d 腿**" % (len(new_legs) - len(bad), len(new_legs)))
    if bad:
        print("     ⛔ **不可用 %d 腿**：" % len(bad))
        for var, new, vol, bps in bad:
            print("        %s ⇒ %s（⚠ 量 %.0f · 滑点 %s）"
                  % (var, new, vol, ("%.2f bps" % bps) if bps else "—"))
        print("     ⇒ ⭐ **建议：⭐ 这些腿【跳过】或【换更远月】** ✓")
    bs = [lg["half_spread_bps"] for lg in new_legs if lg["half_spread_bps"] is not None]
    if bs:
        bs.sort()
        print("     ⭐ 新的单边滑点：最小 **%.2f** · 中位 **%.2f** · 最大 **%.2f**"
              % (bs[0], bs[len(bs) // 2], bs[-1]))
    if a.emit:
        d["legs"] = new_legs
        d["contract_month_rule"] = ("⭐ 2026-10-08 修正：⭐ 从『信号日主力』改为"
                                    "『持有期内仍活跃』（⚠ 实测 2610 已换月死掉）")
        d["verified_live"] = True
        out = ROOT / "logs" / ("futures_cup_A_verified_%s.json" % d.get("signal_date"))
        out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print()
        print("     ✅ 落盘 `%s`" % out.name)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **成交量/滑点是【瞬时】**（⚠ 实际会变）")
    print("     ② ⚠ 只取 1 次快照/合约（⛔ 非统计量）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
