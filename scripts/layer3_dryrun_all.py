# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 执行链路【全腿 dry-run】（⚠️ 在真下单前找 bug）。

## ⚠️ 为什么（⚠️ 层3 从未实盘过）
```
⚠️ 层3（8 腿 · 不同交易所）从未实盘执行 ⇒ ⚠️ 潜在 bug：
   ① ⚠️ 合约代码格式（⚠️ CZCE 是 3 位数字 ⇒ `FG701` vs `FG2701`）
   ② ⚠️ 手数（⚠️ 17 手 FG 会不会超限？）
   ③ ⚠️ 限价（⚠️ 用卖一价是否合理）
   ④ ⚠️ 保证金是否充足
⇒ ⭐ **本器对 8 腿全部跑 dry-run**（⚠️ ⛔ 不真下单）✓
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
PLAN = ROOT / "logs" / "layer3_position_plan.json"

# ⭐ 主力合约映射（⚠️ CZCE 是 3 位数字 · SHFE/DCE 是 4 位）
MAIN = {"FG": "FG701", "MA": "MA701", "TA": "TA701", "SA": "SA701",
        "ag": "ag2701", "rb": "rb2701", "fu": "fu2701", "RM": "RM701",
        "v": "v2701", "m": "m2701", "jm": "jm2701", "b": "b2701",
        "eb": "eb2701", "bu": "bu2701", "eg": "eg2701", "lu": "lu2701",
        "y": "y2701", "p": "p2701", "pp": "pp2701", "c": "c2701"}


def run(args: list) -> str:
    try:
        p = subprocess.run([PANDA] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        return (p.stdout or "").strip()
    except Exception as e:
        return "ERR:" + str(e)[:80]


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 执行链路全腿 dry-run")
    print("═" * 104)
    if not PLAN.exists():
        print("  ⛔ 缺 %s ⇒ 先跑 layer3_sizer.py" % PLAN.name)
        return 2
    d = json.loads(PLAN.read_text(encoding="utf-8"))
    print("  ⭐ 计划：杠杆 %.2fx · 名义 %.0f · 保证金 %.0f"
          % (d["lev"], d["total_notional"], d["total_margin"]))
    print()
    print("  ── ⭐ 逐腿检查（⚠ 报价 + dry-run）──")
    print("  %-6s %-9s %6s %10s %10s %10s %s"
          % ("品种", "合约", "手数", "最新价", "卖一价", "买一价", "dry-run"))
    print("  " + "-" * 76)
    ok = bad = 0
    for p in d["plan"]:
        v = p["variety"]
        sym = MAIN.get(v)
        if not sym:
            print("  %-6s ⛔ 无主力映射" % v)
            bad += 1
            continue
        out = run(["quote", sym, "--json"])
        px = ask = bid = None
        try:
            j = json.loads(out)
            if j.get("ok"):
                px = j["data"].get("last")
                ask = j["data"].get("askPrice1")
                bid = j["data"].get("bidPrice1")
        except Exception:
            pass
        # ⭐ dry-run（⚠️ 用卖一价 · 做多）
        dr = run(["order", "--symbol", sym, "--direction", "buy", "--offset", "open",
                  "--volume", str(p["lots"]),
                  "--client-order-id", "dr-%s-%d" % (v, int(time.time()) % 100000),
                  "--dry-run"])
        tag = "✅" if ("最新价" in dr or "手" in dr) else "⛔"
        if tag == "✅":
            ok += 1
        else:
            bad += 1
        print("  %-6s %-9s %6d %10s %10s %10s %s %s"
              % (v, sym, p["lots"], px, ask, bid, tag,
                 dr.split("\n")[0][:24] if tag == "⛔" else ""))
        time.sleep(1.2)
    print()
    print("  ⭐ dry-run 通过 %d / %d" % (ok, ok + bad))
    print()
    # ⭐ 汇总校验
    print("  ── ⭐ 汇总校验 ──")
    print("     ⭐ 手数合计 = %d" % sum(p["lots"] for p in d["plan"]))
    print("     ⭐ 名义合计 = %.0f（%.3fx NAV）" % (d["total_notional"], d["total_notional"] / 5e6))
    print("     ⭐ 保证金合计 = %.0f（%.2f%% NAV）" % (d["total_margin"], d["total_margin"] / 5e6 * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **dry-run 不等于柜台接受**（⚠️ 只验本地参数与格式）")
    print("     ② ⚠ **未验保证金充足性**（⚠️ 平台会在真下单时判）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
