# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 外部源【穷尽式】批量测试（⚠️ 用户："等等！"）。

## ⚠️ 为什么（⚠️ 我此前只测了 5 个）
```
⚠️ 我只测了 Fed/CPI/API库存/CFTC/新闻情绪 ⇒ ⚠️ **漏了大量源**
⭐ 实际：⭐ `macro_china` **85 个** · `macro_usa` **49 个** · `get_qhkc` **6 个** ·
        `futures_settle` **6 个** · `energy_carbon` 6 个 · `futures_contract` 8 个 …
⇒ ⭐ **本器穷尽式批量测（⚠️ 每个 40 秒超时）** ✓
```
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
OUT = ROOT / "logs" / "external_catalog.json"
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"

CODE = '''
import sys,warnings,json
warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
import akshare as ak
try:
    f=getattr(ak,"%s")
    d=f()
    if not hasattr(d,"columns"):
        print("ERR非表格")
    else:
        cols=[str(c) for c in list(d.columns)]
        print("OK"+json.dumps({"n":len(d),"cols":cols[:6]},ensure_ascii=False))
except TypeError:
    print("ERR需参数")
except Exception as e:
    print("ERR"+str(e)[:60])
'''

# ⭐ 候选（⚠️ 按价值排序 · 只测可能相关的族）
CAND = [
    # ⭐ 中国宏观
    "macro_china_gdp_yearly", "macro_china_cpi_yearly", "macro_china_ppi_yearly",
    "macro_china_pmi_yearly", "macro_china_m2_yearly", "macro_china_lpr",
    "macro_china_shrzgm", "macro_china_fx_gold", "macro_china_foreign_exchange_gold",
    "macro_china_industrial_production_yoy", "macro_china_retail_price_index",
    "macro_china_new_house_price", "macro_china_supply_of_money",
    "macro_china_stock_market_cap", "macro_china_consumer_goods_retail",
    "macro_china_exports_yoy", "macro_china_imports_yoy", "macro_china_trade_balance",
    # ⭐ 美国宏观（⚠️ 商品直接驱动）
    "macro_usa_rig_count", "macro_usa_non_farm", "macro_usa_unemployment_rate",
    "macro_usa_initial_jobless", "macro_usa_gdp_monthly", "macro_usa_phs",
    "macro_usa_retail_sales", "macro_usa_industrial_production",
    "macro_usa_nahb_house_market_index", "macro_usa_services_pmi",
    "macro_usa_ism_pmi", "macro_usa_ism_non_pmi", "macro_usa_job_cuts",
    "macro_usa_import_price", "macro_usa_export_price",
    # ⭐ 能源（⚠️ 最相关）
    "energy_oil_hist", "energy_oil_detail", "macro_china_daily_energy",
    "macro_china_energy_index",
    # ⭐ 期货持仓/结算
    "get_qhkc_index", "get_qhkc_index_trend", "get_qhkc_fund_position",
    "get_qhkc_fund_bs", "futures_settle_zz",
    # ⭐ 库存（⚠️ 仓单）
    "futures_inventory_em", "futures_inventory_99",
    # ⭐ 情绪/资金
    "index_news_sentiment_scope", "stock_hsgt_fund_flow_summary_em",
    "stock_margin_sse", "stock_margin_szse",
    # ⭐ 利率/汇率
    "bond_zh_us_rate", "currency_boc_sina", "macro_fx_sentiment",
    # ⭐ 波罗的海（⚠️ 商品运价）
    "macro_china_baltic_dry_index",
    # ⭐ 股市（⚠️ 风险偏好）
    "stock_zh_index_daily_em",
]


def main() -> int:
    print("⭐⭐⭐⭐⭐ 外部源穷尽式批量测试（⚠ %d 个候选）" % len(CAND))
    print("═" * 110)
    cat = {}
    if OUT.exists():
        try:
            cat = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            cat = {}
    ok = bad = 0
    for i, fn in enumerate(CAND, 1):
        if fn in cat and cat[fn].get("ok"):
            print("  %3d. ⭐ %-42s ⇒ 已测（%s）" % (i, fn, cat[fn].get("detail", "")[:40]))
            ok += 1
            continue
        t0 = time.time()
        try:
            p = subprocess.run([PY, "-X", "utf8", "-c", CODE % fn], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=40)
            o = (p.stdout or "").strip()
            dt = time.time() - t0
            if o.startswith("OK"):
                j = json.loads(o[2:])
                cat[fn] = dict(ok=True, n=j["n"], cols=j["cols"],
                               detail="%d行 %s" % (j["n"], ",".join(j["cols"][:3])))
                print("  %3d. ⭐ %-42s ✅ **%d 行** %.0fs · %s"
                      % (i, fn, j["n"], dt, ",".join(j["cols"][:3])))
                ok += 1
            else:
                cat[fn] = dict(ok=False, detail=o[:70])
                print("  %3d. ⛔ %-42s %s（%.0fs）" % (i, fn, o[:52], dt))
                bad += 1
        except subprocess.TimeoutExpired:
            cat[fn] = dict(ok=False, detail="超时>40s")
            print("  %3d. ⛔ %-42s **超时**" % (i, fn))
            bad += 1
        OUT.write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("  ── ⭐⭐ 结果汇总 ──")
    print("     ⭐ 可用 **%d** 个 · ⛔ 不可用 %d 个" % (ok, bad))
    print()
    print("  ── ⭐⭐⭐ 【可用】的源（⚠ 按行数降序）──")
    good = [(k, v) for k, v in cat.items() if v.get("ok")]
    good.sort(key=lambda x: -x[1].get("n", 0))
    for k, v in good:
        print("     ⭐ %-42s %8d 行 · %s" % (k, v.get("n", 0), ",".join(v.get("cols", [])[:4])))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **每个源 40 秒超时**（⚠️ 慢源可能被误判为不可用）")
    print("     ② ⚠ **未测全部 1137 个**（⚠️ 只测 %d 个高价值候选）" % len(CAND))
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
