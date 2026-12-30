# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 逐合约链式数据库：⭐ 增量抓取 + 缓存（⚠ 治复权污染的根因）。

## 为什么（⚠ 由轮 25 定案推出）
⛔ 主连是**前向复权** ⇒ ⚠ **段收益与真实合约逐日不一致（0.17~0.19%）** ⇒
⛔ **大于信号边 0.0972%** ⇒ ⭐ **所以必须用【逐合约】重建** ✓

## ⚠ 设计（⚠ 三条硬约束）
| # | 约束 | 做法 |
|---|---|---|
| **1** | ⚠ **新浪有频率限制** | ⭐ **每次只抓 N 个 + `sleep` + ⭐ 缓存**（⚠ 已抓的不重抓）|
| **2** | ⚠ **逐合约只到 ~2024-01** | ⚠ 接受（⚠ 得 ~2.5 年）|
| **3** | ⭐ **链式要无复权** | ⭐ **按合约到期顺序拼接，⛔ 不做任何缩放** |

## ⚠ 合约码生成（⚠ 中国商品期货的主力月规则）
⭐ 上期所/大商所/能源中心：⭐ **主力月 = 1 / 5 / 10**（⚠ 多数品种）⇒ ⭐ `YY01` `YY05` `YY10` ✓
⭐ 郑商所：⭐ **主力月 = 1 / 5 / 9**（⚠ 部分品种是 1/5/10）⇒ ⚠ **本器两种都试** ✓
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
import time
import warnings

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_percontract_cache.json"

# ⭐ 参赛用的品种池（⚠ 与我此前 40 万池一致的小名义品种）
VARIETIES = ["rb", "ru", "v", "bu", "fu", "nr", "sp", "eg", "pg", "ss",
             "sa", "sh", "ap", "cf", "ma", "br", "lc", "cs", "pp", "l",
             "SR", "TA", "MA", "SA", "CF", "AP", "FG", "UR", "PF", "OI"]
# ⭐ 年份范围（⚠ 新浪逐合约只到 ~2024）
YEARS = [24, 25, 26]
MONTHS_A = [1, 5, 10]          # ⚠ 上期所/大商所/能源
MONTHS_B = [1, 5, 9]           # ⚠ 郑商所


def code_of(v: str, y: int, m: int) -> str:
    """⭐ 郑商所用 3 位（1 位年 + 2 位月）；其他用 4 位"""
    if v.isupper() or v in ("SR", "TA", "MA", "SA", "CF", "AP", "FG", "UR", "PF", "OI"):
        return "%s%d%02d" % (v.upper(), y % 10, m)
    return "%s%02d%02d" % (v.lower(), y, m)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=40, help="⚠ 本次最多抓几个")
    ap.add_argument("--sleep", type=float, default=1.2, help="⚠ 每次抓取后的等待")
    ap.add_argument("--emit", action="store_true")
    a = ap.parse_args()
    try:
        import akshare as ak
    except Exception as e:
        print("⛔ akshare 不可用：%s" % str(e)[:60])
        return 2

    cache = {}
    if CACHE.exists():
        try:
            cache = json.loads(CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    print("⭐⭐⭐⭐⭐ 逐合约链式数据库（⚠ 增量抓取 + 缓存）")
    print("═" * 100)
    print("  ⭐ 缓存文件 `%s` · 已有 **%d** 条" % (CACHE.name, len(cache)))
    print("  ⚠ 本次预算 **%d** 个 · 每次等待 **%.1fs**" % (a.budget, a.sleep))

    # ⭐ 生成待抓列表
    todo = []
    for v in VARIETIES:
        months = MONTHS_B if (v.isupper() or v in ("SR", "TA", "MA", "SA", "CF", "AP")) \
            else MONTHS_A
        for y in YEARS:
            for m in months:
                c = code_of(v, y, m)
                if c not in cache:
                    todo.append(c)
    print("  ⭐ 待抓 **%d** 个（⚠ 本次做前 %d 个）" % (len(todo), a.budget))

    got, fail = 0, 0
    for c in todo[:a.budget]:
        try:
            df = ak.futures_zh_daily_sina(symbol=c)
            if df is None or len(df) == 0:
                cache[c] = {"rows": 0}
                fail += 1
            else:
                recs = []
                for _i, r in df.iterrows():
                    try:
                        recs.append([str(r["date"])[:10], float(r["open"]),
                                     float(r["high"]), float(r["low"]),
                                     float(r["close"]), float(r["volume"])])
                    except Exception:
                        continue
                cache[c] = {"rows": len(recs), "data": recs}
                got += 1
                print("     ✅ %-8s %4d 行" % (c, len(recs)))
        except Exception as e:
            cache[c] = {"rows": 0, "err": str(e)[:60]}
            fail += 1
        time.sleep(a.sleep)
    if a.emit:
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        print()
        print("  ✅ 落盘 %d 条 ⇒ %.0f KB" % (len(cache), CACHE.stat().st_size / 1024))
    print()
    print("  ── ⭐ **本次结果** ──")
    print("     ⭐ 成功 **%d** · 失败 **%d** · 缓存累计 **%d**" % (got, fail, len(cache)))
    ok = [k for k, v in cache.items() if v.get("rows", 0) > 50]
    print("     ⭐ 有数据的合约 **%d** 个" % len(ok))
    if not a.emit:
        print("     ⚠ **未落盘**（⚠ 加 `--emit`）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪逐合约只到 ~2024-01** ⇒ ⚠ 只能建 ~2.5 年")
    print("     ② ⚠ **主力月规则是我按常识定的**（⚠ 1/5/10 与 1/5/9）⇒ ⚠ 可能有例外")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
