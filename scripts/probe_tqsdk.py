# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ tqsdk 实测：⭐ 能否拿到期货【分钟/tick】（⚠ 补最大盲区）。

## 为什么（⚠ 关键）
⭐ tqsdk 3.10.2 有 `get_kline_serial` 与 `get_tick_data_series` ⇒
⭐⭐ **这可能补我"库无分钟表"的盲区** ⇒ ⚠️ **而分钟数据能解决**：
| # | 能解决什么 |
|---|---|
| **1** | ⭐ **09:00 进场的实际收益**（⚠️ 我层 3 的关键未知）|
| **2** | ⭐ **夜盘 vs 日盘的贡献分解**（⚠️ 盲区 #14）|
| **3** | ⭐ **开盘瞬间的成交可能性**（⚠️ 盲区 #46/#47）|
| **4** | ⭐ **跳空后的路径**（⚠️ 盲区 #22）|
⚠️ **凭据来自用户自己的 `~/.tqsdk`** ⇒ ⛔ **本器不打印任何凭据值** ✓
"""
from __future__ import annotations

import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

print("⭐⭐⭐⭐⭐ tqsdk 实测（⚠ 找期货分钟/tick）")
print("═" * 104)
# ⭐ 读凭据（⚠ 只取值 · 不打印）
CRED = pathlib.Path.home() / ".tqsdk"
user = pwd = None
if CRED.exists():
    txt = CRED.read_text(encoding="utf-8", errors="replace")
    for line in txt.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            k = k.strip().lower()
            if "user" in k or "name" in k or "account" in k:
                user = v.strip().strip('"').strip("'")
            elif "pass" in k or "pwd" in k:
                pwd = v.strip().strip('"').strip("'")
        elif user is None:
            user = line
        elif pwd is None:
            pwd = line
print("  ⭐ 凭据：user=%s · pwd=%s（⚠️ 只报是否存在）"
      % ("已读" if user else "无", "已读" if pwd else "无"))
print()
if not user or not pwd:
    print("  ⛔ 凭据不完整 ⇒ 无法用 tqsdk")
    sys.exit(2)

try:
    from tqsdk import TqApi, TqAuth
except Exception as e:
    print("  ⛔ 导入失败：%s" % str(e)[:80])
    sys.exit(2)

try:
    api = TqApi(auth=TqAuth(user, pwd))
    print("  ✅ TqApi 连接成功（⚠️ 未打印凭据）")
except Exception as e:
    print("  ⛔ 连接失败：%s" % str(e)[:200])
    sys.exit(2)

print()
# ⭐ ① 实时行情
print("  ── ① ⭐ 实时行情（get_quote）──")
try:
    q = api.get_quote("SHFE.rb2701")
    api.wait_update()
    print("     ⭐ rb2701：last=%s · open=%s · preclose=%s · datetime=%s"
          % (q.last_price, q.open, q.pre_close, q.datetime))
except Exception as e:
    print("     ⛔ %s" % str(e)[:100])
print()
# ⭐ ② 分钟 K 线
print("  ── ② ⭐ 分钟 K 线（get_kline_serial）──")
for dur, n in ((60, 300), (300, 300), (900, 300)):
    try:
        k = api.get_kline_serial("SHFE.rb2701", duration_seconds=dur, data_length=n)
        api.wait_update()
        import pandas as pd
        df = pd.DataFrame(k)
        print("     ⭐ %d 秒 K 线：%d 行 · %s ~ %s"
              % (dur, len(df), str(df["datetime"].iloc[0]), str(df["datetime"].iloc[-1])))
        print("        末行：close=%s · volume=%s" % (df["close"].iloc[-1], df["volume"].iloc[-1]))
    except Exception as e:
        print("     ⛔ %d 秒：%s" % (dur, str(e)[:90]))
print()
# ⭐ ③ tick
print("  ── ③ ⭐ tick（get_tick_data_series）──")
try:
    t = api.get_tick_data_series("SHFE.rb2701", data_length=10)
    api.wait_update()
    import pandas as pd
    df = pd.DataFrame(t)
    print("     ⭐ tick：%d 行 · 列=%s" % (len(df), ",".join(list(df.columns)[:8])))
    if len(df):
        print("        末行：%s" % str(df.iloc[-1].to_dict())[:200])
except Exception as e:
    print("     ⛔ %s" % str(e)[:120])
print()
# ⭐ ④ 日线（⚠ 用于交叉验证）
print("  ── ④ ⭐ 日线（duration=86400）──")
try:
    k = api.get_kline_serial("SHFE.rb2701", duration_seconds=86400, data_length=30)
    api.wait_update()
    import pandas as pd
    df = pd.DataFrame(k)
    print("     ⭐ 日线 %d 行 · %s ~ %s" % (len(df), str(df["datetime"].iloc[0]), str(df["datetime"].iloc[-1])))
    print("        末 3 行：")
    for _, r in df.tail(3).iterrows():
        print("           %s O=%s H=%s L=%s C=%s V=%s" % (str(r["datetime"])[:16], r["open"],
                                                          r["high"], r["low"], r["close"], r["volume"]))
except Exception as e:
    print("     ⛔ %s" % str(e)[:100])
print()
print("  ⚠ 三条边界（照实）：")
print("     ① ⚠ **用用户自己的 tqsdk 凭据**（⛔ 未打印其值）")
print("     ② ⚠ **tqsdk 有免费额度限制**（⚠️ 大量抓取可能受限）")
print("     ③ ⛔ 本器不下单")
try:
    api.close()
except Exception:
    pass
