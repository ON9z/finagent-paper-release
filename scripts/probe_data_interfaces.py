# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 探查 FinAgent 的全部数据接口（⚠ tqsdk / Hikey / Baostock / 其它）。

## 为什么（⚠ 用户点名）
⭐ 我只用了 `akshare` + 本地库 ⇒ ⚠️ **而 FinAgent 有多个数据源客户端**：
| 源 | 能力（⚠ 待实测）|
|---|---|
| ⭐ **tqsdk** | ⭐⭐ **期货 tick + 分钟 + 实时行情**（⚠️ 这可能解决我的【分钟盲区】！）|
| ⭐ **hikey** | ⚠️ 需 key（⚠️ 不打印凭据）|
| ⭐ **baostock** | 股票/指数 |
| ⭐ mairui / itick / sina / tushare | 其它 |
⚠️ **本器只探"能力"，⛔ 不打印任何凭据** ✓
"""
from __future__ import annotations

import importlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

print("⭐⭐⭐⭐⭐ FinAgent 数据接口探查（⚠ 找能补【分钟/tick】的源）")
print("═" * 104)
MODS = ["tqsdk", "tqsdk2", "hikey", "baostock", "akshare", "tushare",
        "mairui", "itick", "efinance", "adata", "pytdx", "openctp",
        "vnpy", "ctpbee", "futures", "sina", "requests"]
print("  ── ① ⭐ 已安装的包 ──")
for m in MODS:
    try:
        mod = importlib.import_module(m)
        v = getattr(mod, "__version__", "?")
        print("     ✅ %-12s 版本 %s" % (m, v))
    except Exception as e:
        print("     ⛔ %-12s %s" % (m, str(e)[:50]))
print()
# ⭐ FinAgent 自己的数据源模块
print("  ── ② ⭐ FinAgent 的 src/data 模块 ──")
import pathlib
p = pathlib.Path(r"C:/Users/<USER>\finagent\src\data")
if p.exists():
    fs = sorted(x.name for x in p.glob("*.py"))
    print("     ⭐ %d 个文件：" % len(fs))
    for i in range(0, len(fs), 4):
        print("        %s" % "  ".join("%-26s" % x for x in fs[i:i + 4]))
else:
    print("     ⛔ 目录不存在：%s" % p)
print()
# ⭐ tqsdk 能力测试（⚠ 不连账号）
print("  ── ③ ⭐ tqsdk 能力（⚠ 不登录 · 只探 API）──")
try:
    import tqsdk
    print("     ✅ tqsdk 可导入 · 版本 %s" % getattr(tqsdk, "__version__", "?"))
    names = [n for n in dir(tqsdk) if not n.startswith("_")]
    key = [n for n in names if any(k in n.lower() for k in
           ("tick", "quote", "klines", "minute", "api", "data"))][:14]
    print("     ⭐ 关键符号：%s" % " ".join(key))
    # ⭐ TqApi 的能力
    try:
        import inspect
        sig = str(inspect.signature(tqsdk.TqApi.__init__))
        print("     ⭐ TqApi.__init__ %s" % sig[:200])
        meths = [n for n in dir(tqsdk.TqApi) if not n.startswith("_")][:20]
        print("     ⭐ TqApi 方法：%s" % " ".join(meths))
    except Exception as e:
        print("     ⚠ TqApi 探查失败：%s" % str(e)[:60])
except Exception as e:
    print("     ⛔ tqsdk 不可用：%s" % str(e)[:80])
print()
# ⭐ baostock
print("  ── ④ ⭐ baostock ──")
try:
    import baostock as bs
    print("     ✅ baostock 可导入")
    names = [n for n in dir(bs) if not n.startswith("_")]
    print("     ⭐ 查询函数：%s" % " ".join(n for n in names if "query" in n.lower())[:300])
except Exception as e:
    print("     ⛔ %s" % str(e)[:80])
print()
# ⭐ hikey
print("  ── ⑤ ⭐ hikey（⚠ 不打印凭据）──")
try:
    import hikey
    print("     ✅ hikey 可导入")
    names = [n for n in dir(hikey) if not n.startswith("_")]
    print("     ⭐ 符号（前 30）：%s" % " ".join(names[:30]))
except Exception as e:
    print("     ⛔ %s" % str(e)[:80])
