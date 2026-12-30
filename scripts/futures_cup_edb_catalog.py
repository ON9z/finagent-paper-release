# -*- coding: utf-8 -*-
"""⭐⭐⭐ 枚举 tqsdk 的 EDB（宏观/基本面）指标库 —— ⚠ 这是用户说的"外因"。

## 为什么值得枚举（⚠ 一手实测支持）
`TqApi.query_edb_data(ids=[...])` 逐字文档：「查询**非量价指标数据**」
⇒ ⭐ 那正是我缺的「**外因**」（宏观/库存/开工/利率…）✓
⚠ 而文档**不给 id 列表** ⇒ ⭐ 但实测发现 **id 空间有界**：
- `ids=[1]` ⇒ ✅ 返回 4 行（⚠ 是个**月度**指标，9 月内 4 个值？）
- `ids=[100]` ⇒ ✅ 但 0 行（⚠ **存在但该区间无值**）
- `ids=[1000]` / `[999999]` ⇒ ⛔ 「**包含不存在的指标 id**」
⇒ ⭐ 所以可以**枚举**：⚠ 存在性由报错区分，⛔ 不用猜 ✓

## 本器做什么
1. 按**小批**探测 id 1..`--max-id`（⚠ 分批以减请求数）
2. 对每个**存在且有值**的 id：记录**行数 / 日期范围 / 末值**
3. 产出 `logs/tqsdk_edb_catalog.csv`（⚠ 供人工看，⛔ 不猜含义）
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
OUT = ROOT / "logs" / "tqsdk_edb_catalog.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-id", type=int, default=1000)
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--start", default="2015-01-01")
    ap.add_argument("--end", default="2026-10-07")
    a = ap.parse_args()

    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth(env["TQ_USER"].strip(), env["TQ_PASSWORD"].strip()))
    s, e = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    found, missing, empty = [], 0, 0
    try:
        for lo in range(1, a.max_id + 1, a.batch):
            ids = list(range(lo, min(lo + a.batch, a.max_id + 1)))
            try:
                df = api.query_edb_data(ids=ids, start_dt=s, end_dt=e)
            except Exception as ex:                            # noqa: BLE001
                # ⚠ 一批里有不存在的 id ⇒ 该批**整批失败** ⇒ ⭐ 退化成逐个
                if "不存在" in str(ex):
                    for i in ids:
                        try:
                            d1 = api.query_edb_data(ids=[i], start_dt=s, end_dt=e)
                        except Exception:                      # noqa: BLE001
                            missing += 1
                            continue
                        if d1 is None or len(d1) == 0:
                            empty += 1
                            continue
                        found.append((i, len(d1), str(d1.index[0])[:10],
                                      str(d1.index[-1])[:10],
                                      float(d1.iloc[-1, 0]) if len(d1) else None))
                    continue
                print("  ⚠ 批 %d-%d 失败：%s" % (ids[0], ids[-1], str(ex)[:70]))
                continue
            if df is None or len(df) == 0:
                empty += len(ids)
                continue
            for c in df.columns:
                col = df[c].dropna()
                if len(col) == 0:
                    empty += 1
                    continue
                found.append((int(c), len(col), str(col.index[0])[:10],
                              str(col.index[-1])[:10], float(col.iloc[-1])))
            if lo % 200 == 1:
                print("  … 已探到 id %d（发现 %d 个有值）" % (lo, len(found)))
    finally:
        api.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["edb_id", "rows", "first_date", "last_date", "last_value"])
        for r in sorted(found):
            w.writerow(r)
    print()
    print("⭐ tqsdk EDB 指标枚举（⚠ 只读）")
    print("═" * 70)
    print("  探测 id 1..%d · **有值 %d 个** · 存在但空 %d · 不存在 %d"
          % (a.max_id, len(found), empty, missing))
    print("  产物 = %s" % OUT.relative_to(ROOT))
    print()
    if found:
        print("  ⭐ 有值的 id（前 20，⚠ 含义未核，⛔ 不猜）：")
        for i, n, f0, f1, lv in sorted(found)[:20]:
            print("     id=%-5d 行=%-6d %s → %s  末值=%.4f" % (i, n, f0, f1, lv))
        # ⚠ 按"末值日期"分组 ⇒ 能看出频率（日/周/月）
        bylast = {}
        for i, n, f0, f1, lv in found:
            bylast.setdefault(f1[:7], []).append(i)
        print()
        print("  ⭐ 按【末值月份】分组（⚠ 可推频率：末值停在 2026-09 的 = 仍在更新）：")
        for m in sorted(bylast, reverse=True)[:6]:
            print("     %s : %d 个" % (m, len(bylast[m])))
    print()
    print("  ⚠ 三条边界：① ⛔ **指标含义未核**（⚠ 文档不给 ⇒ 要另找字典）")
    print("     ② ⚠ 分批时「一批含不存在的 id ⇒ 整批失败」⇒ 已退化为**逐个**重试 ✓")
    print("     ③ ⛔ 本器只**编目**，⛔ 不做任何策略判断 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
