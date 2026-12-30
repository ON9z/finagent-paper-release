# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ `lu` 分钟数据的替代源（⚠️ tqsdk 免费版限制）。

## ⛔ 问题（⚠️ 照实）
```
⛔ tqsdk 免费版：`get_kline_data_series 数据获取方式仅限专业版用户使用`
⇒ ⚠️ **`lu` 的分钟数据只到 2026-09-24** ⇒ ⚠️ 而 **`lu` 是我层3 的核心品种**！
⇒ ⭐ **必须找替代源**（⚠️ 否则层3 的执行质量无法验证）✓
```
## ⚠️ 候选源
| # | 源 |
|---|---|
| **1** | ⭐ `ak.futures_zh_minute_sina`（⭐ 新浪分钟）|
| **2** | ⭐ `ak.futures_zh_realtime`（⭐ 实时）|
| **3** | ⭐ **`panda quote`**（⭐ 平台自己的报价 ⇒ ⚠️ 只有当前值）|
| **4** | ⭐ tqsdk **当前** 数据（⚠️ 免费版给当前合约的近期）|
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

OUT = pathlib.Path(r"C:/Users/<USER>\finagent\logs") / "lu_minute_alt.json"
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"

CODE = '''
import sys,warnings,json
warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
import akshare as ak
for fn,arg in (("futures_zh_minute_sina","LU2701"),("futures_zh_minute_sina","lu2701")):
    try:
        d=getattr(ak,fn)(symbol=arg,period="1")
        print("OK"+json.dumps({"fn":fn,"arg":arg,"n":len(d),"cols":[str(c) for c in d.columns],
                              "head":[str(x) for x in d.tail(3).to_dict("records")]},ensure_ascii=False))
        break
    except Exception as e:
        print("ERR"+fn+":"+arg+":"+str(e)[:50])
'''


def main() -> int:
    print("⭐⭐⭐⭐⭐ `lu` 分钟数据的替代源")
    print("═" * 100)
    try:
        p = subprocess.run([PY, "-X", "utf8", "-c", CODE], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        o = (p.stdout or "").strip()
    except subprocess.TimeoutExpired:
        print("  ⛔ 超时")
        return 2
    print("  ⭐ 结果：%s" % o[:400])
    print()
    # ⭐ 试 panda（⚠️ 平台自己的）
    print("  ── ⭐ 试 `panda quote`（⚠ 只有当前值）──")
    for s in ("lu2701", "lu2612"):
        try:
            r = subprocess.run([r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd", "quote", s, "--json"],
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=60)
            j = json.loads((r.stdout or "").strip())
            if j.get("ok"):
                d = j["data"]
                print("     ⭐ %-8s ✅ last=%s open=%s high=%s low=%s quoteTime=%s"
                      % (s, d.get("last"), d.get("open"), d.get("high"), d.get("low"),
                         d.get("quoteTime")))
            else:
                print("     ⛔ %-8s ⇒ %s" % (s, str(j.get("error"))[:50]))
        except Exception as e:
            print("     ⚠ %-8s ⇒ %s" % (s, str(e)[:50]))
        time.sleep(2)
    print()
    print("  ── ⭐⭐ 结论（⚠ 照实）──")
    print("     ⚠️ **若新浪分钟不可用** ⇒ ⭐ 我只能：")
    print("        ① ⭐ **用 `fu` 代替 `lu` 做执行质量验证**（⚠️ 两者 ρ=+0.802）")
    print("        ② ⭐ **从今天起【每日累积】** `lu` 的分钟（⚠️ 用本任务）")
    print("        ③ ⭐ 用 `panda quote` 的**实时值**做滑点记录")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪分钟只给【当前合约】的近期**（⚠️ 无历史）")
    print("     ② ⚠ **平台报价只有当前快照**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
