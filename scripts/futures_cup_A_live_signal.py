# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 用 CLI 实时行情算信号（⚠ 因为本地库停在 2026-09-30）。

## 为什么（⚠ 必须解决的真问题）
⛔ **本地 `market_data.db` 最新只到 `2026-09-30`** ⇒ ⚠️ **A 路线日更管线出不了 10-09 清单** ✓
⭐ **而 `panda quote <symbol>` 返回 `open` / `last` / `preclose` / `tradeDate`** ⇒
⭐⭐ **所以可以【只用 CLI 数据】算信号** ✓

## ⚠ 信号口径（⚠ 与规格一致）
```
⭐ 段收益 = `last/open − 1`（⚠ `open` = 21:00 夜盘开盘 · ⭐ 与库里的 `close/open` 同构）
⭐ 横截面 z 分取负 ⇒ 多前 8 / 空后 8
⭐ 品种池：⭐ 一手名义 ≤ 40 万（⚠ 从 contract_spec 读 multiplier × 现价）
```
⚠ **差异（照实）**：⭐ 库里的信号用**15:00 收盘**算；⭐ 本器用**当下价**算 ⇒
⚠ **所以本器应在【15:00 后】运行**（⚠ 否则是用盘中价算信号）✓
"""
from __future__ import annotations

import argparse
import json
import math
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
SPEC = ROOT / "logs" / "futures_cup_contract_spec.json"
CAP_N1 = 400_000.0
TOPN = 8


def quote(sym: str) -> dict:
    p = subprocess.run([PANDA, "quote", sym, "--json"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=40)
    try:
        return (json.loads(((p.stdout or "") + (p.stderr or "")).strip()).get("data") or {})
    except Exception:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sleep", type=float, default=0.5)
    ap.add_argument("--topn", type=int, default=TOPN)
    ap.add_argument("--emit", action="store_true")
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    # ⭐ 候选品种（⚠ 取 spec 里的 · 只保留有 multiplier 的）
    cands = [s for s, v in spec.items() if v.get("mult")]
    print("⭐⭐⭐⭐⭐ 用 CLI 实时行情算信号（⚠ 本地库停在 2026-09-30）")
    print("═" * 104)
    print("  ⭐ 候选品种 **%d** 个 · 品种池 = ⭐ 一手名义 ≤ **%.0f 万**" % (len(cands),
                                                                      CAP_N1 / 10000))
    print("  ⚠ **应在 15:00 后运行**（⚠ 否则是用盘中价当收盘价）")

    rows, miss = [], 0
    for s in cands:
        # ⛔⛔ 2026-10-08 修正：**不要用 spec 里的合约提示**（⚠ 它全是旧的！实测
        #   spec 称 bu2612 而 CLI 解析为 bu2611；spec 称 ru2610 而实际 ru2701 …）
        #   ⭐ 正解 = ⭐ **直接传【品种码】** ⇒ CLI 会【自动解析到活跃合约】✓
        q = quote(s)
        op, last = q.get("open"), q.get("last")
        mult = spec[s].get("mult")
        if not op or not last or not mult or op <= 0:
            miss += 1
            time.sleep(a.sleep)
            continue
        n1 = last * mult
        if n1 > CAP_N1:
            time.sleep(a.sleep)
            continue
        seg = last / op - 1.0
        if abs(seg) > 0.20:
            time.sleep(a.sleep)
            continue
        rows.append({"symbol": s, "code": q.get("contractCode") or s, "open": op, "last": last,
                     "seg": seg, "n1": n1, "vol": q.get("volume") or 0,
                     "tradeDate": q.get("tradeDate"), "time": q.get("time")})
        time.sleep(a.sleep)
    print("  ⭐ 取到 **%d** 个可用品种（⚠ 跳过 %d 个）" % (len(rows), miss))
    if len(rows) < 2 * a.topn:
        print("  ⛔ 样本不足（%d < %d）⇒ **不出单**" % (len(rows), 2 * a.topn))
        return 2
    vv = [r["seg"] for r in rows]
    mu = sum(vv) / len(vv)
    sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
    for r in rows:
        r["z"] = -(r["seg"] - mu) / sd
    rows.sort(key=lambda r: -r["z"])
    legs = []
    for side, part in (("long", rows[:a.topn]), ("short", rows[-a.topn:])):
        for r in part:
            legs.append({"symbol": r["symbol"], "side": side,
                         "contract_hint": r["code"], "ref_px": r["last"],
                         "z": round(r["z"], 4), "lots": 1, "notional": r["n1"],
                         "seg": round(r["seg"], 6), "live_volume": r["vol"]})
    tot = sum(l["notional"] for l in legs)
    print()
    print("  ⭐ **%d 腿** · 总名义 **%.0f 元**（%.1f%% NAV）" % (len(legs), tot,
                                                            100.0 * tot / 5_000_000))
    print()
    print("  %-6s %-5s %9s %10s %11s %12s %s"
          % ("品种", "方向", "z", "open", "last", "段收益", "实时量"))
    print("  " + "─" * 74)
    for l in legs:
        r = next(x for x in rows if x["symbol"] == l["symbol"])
        print("  %-6s %-5s %+9.3f %10.1f %10.1f %+11.3f%% %12.0f"
              % (l["symbol"], "多" if l["side"] == "long" else "空", l["z"],
                 r["open"], r["last"], r["seg"] * 100, r["vol"]))
    td = rows[0].get("tradeDate")
    print()
    print("  ⚠ 行情 tradeDate = **%s** · time = **%s**" % (td, rows[0].get("time")))
    if a.emit:
        out = {
            "source": "panda quote (live)",
            "signal_trade_date": td,
            "note": "⭐ 用 CLI 实时行情算（⚠ 本地库停在 2026-09-30）",
            "rule": "seg = last/open - 1; cross-sectional z negated; top8/bottom8",
            "total_notional": tot,
            "legs": legs,
        }
        f = ROOT / "logs" / ("futures_cup_A_live_%s.json" % (td or "unknown"))
        f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("  ✅ 落盘 `%s`" % f.name)
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **用【当下价】当收盘价** ⇒ ⚠ 必须在 15:00 后运行")
    print("     ② ⚠ `open` 是【21:00 夜盘开盘】（⚠ 已验）")
    print("     ③ ⚠ 换月期的合约需另核（⚠ 用 `fix_contracts.py`）")
    print("     ④ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
