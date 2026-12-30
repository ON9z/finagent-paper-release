# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 10-09 建仓清单：⭐ 用 10-08 收盘信号（⚠ 固化 · 不猜）。

## 为什么
⛔ **本地库停在 `2026-09-30`** ⇒ ⚠ **A 路线日更管线出不了新清单** ✓
⭐ **而 `panda quote` 能取到 `open`（21:00 夜盘开盘）与 `last`（收盘）** ⇒
⭐⭐ **所以 10-08 收盘信号【现在就能固化】** ✓
⭐ **口径**：⭐ `段收益 = last/open − 1` ⇒ ⭐ 横截面 z 取负 ⇒ ⭐ 多前 8 / 空后 8 ✓

## ⚠ 限流（⚠ 新发现的硬约束）
```
⛔ rate_limit_exceeded：上限 60，请 5 秒后重试   （轮询类接口）
```
⇒ ⭐ **约 90 个品种 ⇒ 必须分批 + 每次之间的等待** ✓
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


def quote(sym: str, retries: int = 3) -> dict:
    """⭐ 带限流重试（⚠ 上限 60/5 秒）"""
    for k in range(retries):
        p = subprocess.run([PANDA, "quote", sym, "--json"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=40)
        raw = ((p.stdout or "") + (p.stderr or "")).strip()
        try:
            d = json.loads(raw)
        except Exception:
            d = {}
        if d.get("ok"):
            return d.get("data") or {}
        if "rate_limit" in raw or "限流" in raw:
            time.sleep(6.0)
            continue
        return {}
    return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sleep", type=float, default=0.12, help="⚠ 每次取行情的间隔")
    ap.add_argument("--topn", type=int, default=TOPN)
    ap.add_argument("--emit", action="store_true")
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    syms = sorted(s for s, v in spec.items() if v.get("mult"))
    print("⭐⭐⭐⭐⭐ 10-09 建仓清单（⭐ 用 10-08 收盘信号固化）")
    print("═" * 104)
    print("  ⭐ 候选 **%d** 个品种 · 品种池 = ⭐ 一手名义 ≤ **%.0f 万** · 每条腿 1 手"
          % (len(syms), CAP_N1 / 10000))
    print("  ⚠ 限流：⭐ 上限 60 次/5 秒 ⇒ ⭐ 间隔 %.2fs（⚠ 撞限流则等 6s 重试）" % a.sleep)

    rows, miss, td, tm = [], 0, None, None
    for s in syms:
        q = quote(s)                      # ⭐ 传【品种码】⇒ CLI 自动解析活跃合约
        op, last, mult = q.get("open"), q.get("last"), spec[s].get("mult")
        if not op or not last or not mult or op <= 0:
            miss += 1
            time.sleep(a.sleep)
            continue
        n1 = last * mult
        seg = last / op - 1.0
        if n1 > CAP_N1 or abs(seg) > 0.25:
            miss += 1
            time.sleep(a.sleep)
            continue
        td = td or q.get("tradeDate")
        tm = tm or q.get("time")
        rows.append({"symbol": s, "code": q.get("contractCode"),
                     "open": op, "last": last, "seg": seg, "n1": n1,
                     "vol": q.get("volume") or 0})
        time.sleep(a.sleep)
    print("  ⭐ 取到 **%d** 个可用品种（⚠ 跳过 %d）" % (len(rows), miss))
    if len(rows) < 2 * a.topn:
        print("  ⛔ 样本不足 ⇒ **不出单**")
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
                         "z": round(r["z"], 4), "lots": 1,
                         "notional": r["n1"], "seg": round(r["seg"], 6),
                         "live_volume": r["vol"]})
    tot = sum(l["notional"] for l in legs)
    print()
    print("  ⭐ **%d 腿** · 总名义 **%.0f 元**（%.1f%% NAV）"
          % (len(legs), tot, 100.0 * tot / 5_000_000))
    print()
    print("  %-6s %-5s %9s %10s %10s %11s %12s"
          % ("品种", "方向", "z", "open", "last", "段收益", "实时量"))
    print("  " + "─" * 70)
    for l in legs:
        r = next(x for x in rows if x["symbol"] == l["symbol"])
        print("  %-6s %-5s %+9.3f %10.1f %10.1f %+10.3f%% %12.0f"
              % (l["symbol"], "多" if l["side"] == "long" else "空", l["z"],
                 r["open"], r["last"], r["seg"] * 100, r["vol"]))
    print()
    print("  ⚠ 行情 tradeDate = **%s** · time = **%s**" % (td, tm))
    # ⚠ 自检：⭐ 腿的实时量必须够（⚠ 腿 = 1 手）
    thin = [l for l in legs if l["live_volume"] < 200]
    if thin:
        print("  ⛔ **警告：%d 条腿的实时量 < 200 手** ⇒ ⚠ 可能是死合约：%s"
              % (len(thin), " ".join(l["symbol"] for l in thin)))
    else:
        print("  ⭐ 全部腿的实时量 ≥ 200 手 ✅（⚠ 1 手 ⇒ 参与率极小）")
    if a.emit:
        out = {"source": "panda quote (live, 品种码自动解析)",
               "signal_trade_date": td, "entry_date": None,
               "rule": "seg = last/open - 1; z negated; top8/bottom8; 1 lot/leg",
               "total_notional": tot, "legs": legs,
               "note": "⭐ 10-08 收盘信号 ⇒ ⭐ 用于 10-09 15:00 建仓（⚠ 持 24h）"}
        f = ROOT / "logs" / "futures_cup_A_entry_20261009.json"
        f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("  ✅ 落盘 `%s`" % f.name)
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **用【收盘价】当 `last`**（⚠ 16:0x 取的 ⇒ ✅ 已收盘）")
    print("     ② ⚠ `open` 是【21:00 夜盘开盘】（⚠ 已验）")
    print("     ③ ⚠ 换月期的合约需另核（⚠ 用 `fix_contracts.py` + `availability.py`）")
    print("     ④ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
