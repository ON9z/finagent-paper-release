# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 开盘后 DCE 实测（⚠️ 决定 21:00 层3 能否用 DCE 品种）。

## ⚠️ 为什么（⚠️ 照实）
```
⚠️ 实测历史：`合约 c2611.DCE 行情时间超前服务器超过 5 秒，未提交柜台` ⇒ ⛔ DCE 开仓被拒
⚠️ 而 ⚠️ **SHFE 的 rb2701 成交了** ⇒ ⚠️ 疑似交易所差异
⚠️ 我的层3 计划里有 3 个 DCE（v/m/jm）⇒ ⚠️ 若不可用 ⇒ ⭐ 用剔 DCE 版（已验证）
⇒ ⭐⭐ **所以必须实测**（⚠️ 不能靠猜）✓
```
## ⚠️ 本器做（⚠️ 最小代价）
| # | 动作 |
|---|---|
| **1** | ⭐ 读 `rb2701`（SHFE）与 3 个 DCE 的报价（⚠️ 看行情时间是否新鲜）|
| **2** | ⭐ **DCE 下【1 手】最小单**（⚠️ 用 --dry-run 先验！）|
| **3** | ⭐ 若 dry-run 通过 ⇒ ⭐ 再看是否真下单（⚠️ 由调用方决定）|
"""
from __future__ import annotations

import datetime as dt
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
SYMS = ["rb2701", "m2701", "v2701", "jm2701", "FG701", "TA701"]


def run(args: list) -> str:
    try:
        p = subprocess.run([PANDA] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60,
                           shell=False)
        return (p.stdout or "").strip()
    except Exception as e:
        return "ERR:" + str(e)[:80]


def main() -> int:
    print("⭐⭐⭐⭐⭐ 开盘后 DCE 实测")
    print("═" * 104)
    print("  ⭐ 现在 = %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print()
    # ⭐ ① 报价（⚠️ 看行情新鲜度）
    print("  ── ① ⭐ 报价新鲜度（⚠ 关键：DCE 曾报「行情时间超前超过5秒」）──")
    for s in SYMS:
        out = run(["quote", s, "--json"])
        try:
            j = json.loads(out)
            if j.get("ok"):
                d = j["data"]
                qt = str(d.get("quoteTime") or "")
                # ⚠️ 算与现在的差
                try:
                    t0 = dt.datetime.strptime(qt, "%Y-%m-%d %H%M%S")
                    lag = (dt.datetime.now() - t0).total_seconds()
                except Exception:
                    lag = None
                print("     %-8s quoteTime=%-20s last=%-9s 滞后=**%s**"
                      % (s, qt, d.get("last"),
                         ("%.0f 秒" % lag) if lag is not None else "?"))
            else:
                print("     %-8s ⛔ %s" % (s, str(j.get("error", {}).get("message"))[:60]))
        except Exception as e:
            print("     %-8s ⚠ %s" % (s, out[:70]))
        time.sleep(1.2)
    print()
    # ⭐ ② DCE 最小单 dry-run（⚠️ 不真下单）
    print("  ── ② ⭐ DCE 下【1 手】最小单 · --dry-run（⚠ 不真下单）──")
    for s, direction in (("m2701", "buy"), ("v2701", "buy")):
        out = run(["order", "--symbol", s, "--direction", direction,
                   "--offset", "open", "--volume", "1", "--dry-run"])
        print("     ⭐ %-8s %s ⇒ %s" % (s, direction, out[:220].replace("\n", " ")))
        time.sleep(2)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **--dry-run 不等于柜台接受**（⚠️ 只是本地预演）")
    print("     ② ⚠ **真下单需调用方决定**（⚠️ 本器不下单）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
