# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 外部因素 v2（⚠️ 用 akshare 找到的真实源）。

## ⚠️ 找到的高价值源（⚠️ 与能源系直接相关）
| # | 源 | ⭐ 为什么关键 |
|---|---|---|
| **1** | ⭐ **`macro_usa_api_crude_stock`** | ⭐ **美国 API 原油库存**（⚠️ 每周三发布 · 恰在能源系时段）|
| **2** | ⭐ **`macro_usa_cftc_nc_holding`** | ⭐ **CFTC 非商业净持仓**（⚠️ 投机资金方向）|
| **3** | ⭐ **`macro_bank_usa_interest_rate`** | ⭐ **美联储利率**（⚠️ 你点名）|
| **4** | ⭐ **`macro_usa_cpi_monthly`** | ⭐ **美国 CPI** |
| **5** | ⭐ **`index_news_sentiment_scope`** | ⭐ **新闻情绪**（⚠️ LLM 情绪的替代）|
⇒ ⭐ **全部先抓取落盘（带缓存）** ✓
"""
from __future__ import annotations

import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "external_macro.json"

SOURCES = [
    ("api_crude", "macro_usa_api_crude_stock", {}),
    ("cftc_nc", "macro_usa_cftc_nc_holding", {}),
    ("fed_rate", "macro_bank_usa_interest_rate", {}),
    ("usa_cpi", "macro_usa_cpi_monthly", {}),
    ("news_sent", "index_news_sentiment_scope", {}),
]


def main() -> int:
    print("⭐⭐⭐⭐⭐ 外部因素抓取 v2（⚠ 用 akshare 真实源）")
    print("═" * 110)
    cache = {}
    if CACHE.exists():
        try:
            cache = json.loads(CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    print("  ⭐ 已有缓存：%s" % " ".join(cache.keys()) if cache else "  ⭐ 无缓存")
    print()
    import akshare as ak
    for key, fn, kw in SOURCES:
        if key in cache:
            print("  ⭐ %-12s ⇒ 已有（%d 行）" % (key, len(cache[key])))
            continue
        try:
            f = getattr(ak, fn)
            d = f(**kw)
            # ⭐ 转成 {日期: [值...]}（⚠️ 取前 3 列）
            cols = list(d.columns)
            recs = {}
            for _, r in d.iterrows():
                k = str(r[cols[0]])[:10]
                recs[k] = [str(r[c]) for c in cols[1:4]]
            cache[key] = recs
            print("  ⭐ %-12s ✅ **%d 行** · 列 = %s" % (key, len(recs), ",".join(str(c) for c in cols[:4])))
        except Exception as e:
            print("  ⛔ %-12s ⇒ %s" % (key, str(e)[:70]))
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print()
    print("  ⭐ 已写 %s" % CACHE.name)
    print()
    print("  ── ⭐ 各源的样本（⚠ 看日期范围与可用性）──")
    for k, v in cache.items():
        if not v:
            continue
        ds = sorted(v)
        print("     ⭐ %-12s %s ~ %s（%d 个日期）" % (k, ds[0], ds[-1], len(ds)))
        for d in ds[-3:]:
            print("        %s ⇒ %s" % (d, v[d]))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **宏观数据是【低频】**（⚠️ 周/月 ⇒ ⚠️ 样本少）")
    print("     ② ⚠ **发布时刻与生效时刻需确认**（⚠️ 否则前视）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
