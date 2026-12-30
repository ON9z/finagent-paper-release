# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 合约可用性的【正确判据】：⭐ 参与率（⛔ 不是我拍的量阈值）。

## 为什么（⚠ 我上一个判据错了一个数量级）
⛔ **我要求"日成交量 ≥5000 手"** ⇒ ⚠ **但腿只有 1 手（⚠ 名义 2~12 万元）** ✓
⇒ ⭐ **真正的判据是【参与率】= 我的手数 ÷ 市场成交量** ✓
| 腿 | 成交量 | 参与率 |
|---|---|---|
| `ss2701` | 3,121 手 | ⭐ **0.03%** |
| `MA701` | 627,949 手 | ⭐ **0.0002%** |
⇒ ⭐⭐ **即：两者都【远低于 1%】** ⇒ ⭐ **都可用**（⚠ 而我把它们判成"不可用"是错的）✓

## ⚠ 正确判据（⚠ 阈值来自顾问 Q4）
⭐ **参与率 < 1%**（⚠ 顾问 Q4 的容量要求）⇒ ⭐ **且滑点 ≤ 5 bps** ✓
⚠ **而"取不到盘口"要区分**：⭐ **瞬时无报价**（⚠ 可接受 · 换时刻再取）
⛔ **vs 长期无成交**（⚠ 不可接受）✓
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


def quote(sym: str) -> dict:
    p = subprocess.run([PANDA, "quote", sym, "--json"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=40)
    try:
        return (json.loads(((p.stdout or "") + (p.stderr or "")).strip()).get("data") or {})
    except Exception:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="logs/futures_cup_A_verified_2026-09-30.json")
    ap.add_argument("--max-participation", type=float, default=0.01, help="⚠ 1%")
    ap.add_argument("--max-bps", type=float, default=5.0)
    ap.add_argument("--rounds", type=int, default=3, help="⚠ 每合约取几次（⚠ 处理瞬时无报价）")
    ap.add_argument("--emit", action="store_true")
    a = ap.parse_args()
    p = pathlib.Path(a.file)
    if not p.is_absolute():
        p = ROOT / p
    d = json.loads(p.read_text(encoding="utf-8"))
    print("⭐⭐⭐⭐⭐ 合约可用性的正确判据：参与率（⛔ 不是量阈值）")
    print("═" * 104)
    print("  ⭐ 判据：⭐ **参与率 < %.1f%%**（顾问 Q4）**且** 单边滑点 ≤ %.1f bps" %
          (a.max_participation * 100, a.max_bps))
    print("  ⭐ 参与率 = ⭐ **我的手数 ÷ 市场日成交量**（⚠ 腿 = 1 手）")
    print()
    print("  %-6s %-9s %10s %12s %11s %10s %s"
          % ("品种", "合约", "成交量", "一手名义(元)", "参与率", "滑点bps", "判定"))
    print("  " + "─" * 78)
    legs2, bad = [], []
    for lg in d["legs"]:
        sym = lg.get("contract_hint")
        best = None
        for _r in range(a.rounds):
            q = quote(sym)
            vol = q.get("volume") or 0
            b1, a1 = q.get("bidPrice1"), q.get("askPrice1")
            bps = None
            if b1 and a1 and b1 > 0:
                bps = (a1 - b1) / 2.0 / ((b1 + a1) / 2.0) * 10000.0
            if vol and bps is not None:
                best = (vol, bps, q)
                break
            if vol and best is None:
                best = (vol, None, q)
            time.sleep(0.5)
        if not best:
            print("  %-6s %-9s ⛔ 完全取不到行情" % (lg["symbol"], sym))
            bad.append((lg["symbol"], sym, 0, None))
            lg["contract_ok"] = False
            legs2.append(lg)
            continue
        vol, bps, q = best
        lots = lg.get("lots", 1)
        notion = lg.get("notional", 0)
        part = lots / vol if vol else 9.99
        good = part < a.max_participation and (bps is not None and bps <= a.max_bps)
        tag = "⭐ 可用" if good else (
            "⛔ 参与率超" if part >= a.max_participation else
            ("⛔ 滑点大" if bps is not None and bps > a.max_bps else "⚠ 无报价"))
        if not good:
            bad.append((lg["symbol"], sym, vol, bps))
        print("  %-6s %-9s %10.0f %12.0f %10.4f%% %10s %s"
              % (lg["symbol"], sym, vol, notion, part * 100,
                 ("%.2f" % bps) if bps is not None else "—", tag))
        lg2 = dict(lg)
        lg2["live_volume"] = vol
        lg2["participation"] = round(part, 6)
        lg2["half_spread_bps"] = round(bps, 3) if bps is not None else None
        lg2["contract_ok"] = good
        legs2.append(lg2)
        time.sleep(0.5)
    print()
    print("  ── ⭐⭐⭐ 汇总 ──")
    ok = len(legs2) - len(bad)
    print("     ⭐ **可用 %d / %d 腿**" % (ok, len(legs2)))
    parts = [lg.get("participation") for lg in legs2 if lg.get("participation")]
    if parts:
        ps = sorted(parts)
        print("     ⭐ 参与率：最小 **%.5f%%** · 中位 **%.5f%%** · 最大 **%.5f%%**"
              % (ps[0] * 100, ps[len(ps) // 2] * 100, ps[-1] * 100))
        print("     ⭐ 全部 < 1%% ⇒ %s" % ("✅ **容量不是约束**" if ps[-1] < 0.01
                                            else "⚠ **有超 1% 的**"))
    bs = [lg["half_spread_bps"] for lg in legs2 if lg.get("half_spread_bps")]
    if bs:
        bs.sort()
        print("     ⭐ 单边滑点：最小 **%.2f** · 中位 **%.2f** · 最大 **%.2f** bps"
              % (bs[0], bs[len(bs) // 2], bs[-1]))
    if bad:
        print("     ⛔ **不可用 %d 腿**：%s"
              % (len(bad), " ".join("%s(%s)" % (b[0], b[1]) for b in bad)))
    if a.emit:
        d["legs"] = legs2
        d["availability_rule"] = ("⭐ 参与率 <1%%（顾问 Q4）且 单边滑点 ≤5 bps；"
                                  "⛔ 不用量阈值（⚠ 腿只 1 手 ⇒ 参与率才是判据）")
        out = ROOT / "logs" / ("futures_cup_A_final_%s.json" % d.get("signal_date"))
        out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print()
        print("     ✅ 落盘 `%s`" % out.name)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **成交量/滑点是【瞬时】**（⚠ 取 %d 次里最好的）" % a.rounds)
    print("     ② ⚠ 参与率用【1 手】算 ⇒ ⚠ 手数变多会线性放大")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
