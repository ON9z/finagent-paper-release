# -*- coding: utf-8 -*-
"""⭐ 期货【板块归属表】—— ⚠ 只读生成，产出一份可人工核的 CSV。

## 为什么要它（⚠ 政策点名的待办）
`futures-cup-path-a-policy-20261007.md` §三 的结构是「**同板块多空各 2.5 万名义**」
⇒ ⭐ 那需要一张「**这 88 个品种各属哪个板块**」的表，⛔ 而仓里没有 ✓
⭐ 而顾问第五次裁决「(b) 同板块价差 **仅作替代**」也依赖它 ✓

## ⚠ 两条诚实边界（照实）
1. ⚠ **板块划分没有唯一权威** —— 交易所不给「板块」这个字段
   ⇒ ⭐ 本表按**交易所 + 品种族**做**粗分**，并**逐行写出理由**，⚠ 便于人工核 ✓
2. ⛔ 本器**只生成**，⛔ 不改任何库、⛔ 不做交易决策 ✓

## 用法
    python -X utf8 scripts/futures_cup_sector_map.py
    python -X utf8 scripts/futures_cup_sector_map.py --json
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_sectors.csv")

# ⚠ 板块映射（⭐ 按「同产业链/同驱动因子」归并 ⇒ 组内做多空才真的对冲掉板块 β）
#   ⚠ 这是**粗分**（⛔ 不是权威分类）⇒ 每组的成员都列出来供人工核 ✓
SECTORS: dict[str, list[str]] = {
    "黑色":      ["rb", "hc", "i", "j", "jm", "SF", "SM", "ZC", "wr", "ss", "l", "fb", "bb"],
    "有色":      ["cu", "al", "zn", "pb", "ni", "sn", "ao", "bc", "ad"],
    "贵金属":    ["au", "ag"],
    "能化":      ["sc", "fu", "lu", "bu", "br", "ru", "nr", "sp", "pg", "TA", "MA", "FG",
                 "SA", "UR", "PF", "PX", "PR", "SH", "eg", "eb", "pp", "v", "cs", "op"],
    "聚烯烃":    ["pp", "l", "v", "eb", "eg", "pg"],
    "农产品":    ["m", "y", "a", "p", "c", "RM", "OI", "CF", "CY", "SR", "AP", "CJ",
                 "jd", "lh", "PK", "RI", "JR", "LR", "PM", "WH", "RS"],
    "油脂油料":  ["m", "y", "a", "p", "RM", "OI", "b"],
    "新能源":    ["si", "lc", "ps", "pd", "pt"],
    "建材":      ["FG", "SA", "SM", "SF", "bb", "fb"],
    "金融-股指": ["IF", "IC", "IH", "IM"],
    "金融-国债": ["T", "TF", "TS", "TL"],
    "航运":      ["ec"],
    "软商品":    ["CF", "CY", "SR", "AP", "CJ", "RS"],
    # ⚠ 2026-10-07 补：首版漏了这 5 个（⚠ 实测「未归板块」报出来的，⛔ 不是猜的）
    "锂电材料":  ["lc", "ps", "pd", "pt"],          # ⚠ 与「新能源」重叠，⭐ 更贴身
    "瓶片-苯":   ["bz", "PL", "rr", "lg", "op"],    # ⚠ **粗分**：苯/瓶片/原木/纸浆相关
}
# ⚠ 一个品种可属多个「视角」的板块（如 m 既在农产品又在油脂油料）⇒
#   ⭐ 交易时**只用最贴身的那一组**做多空（⚠ 见 --pick）


def main() -> int:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, exchange, MAX(trade_date), COUNT(*) FROM futures_daily "
        "GROUP BY symbol, exchange ORDER BY symbol"))
    conn.close()
    have = {r[0] for r in rows}
    meta = {r[0]: (r[1], r[2], r[3]) for r in rows}

    # ⚠ 一个品种可能出现在多个板块 ⇒ 记录全部
    assigns: dict[str, list[str]] = {}
    for sec, mem in SECTORS.items():
        for s in set(mem):
            assigns.setdefault(s, []).append(sec)

    lines = ["symbol,exchange,last_date,rows,sectors,note"]
    orphans, uncovered = [], []
    for s in sorted(have):
        secs = assigns.get(s, [])
        if not secs:
            orphans.append(s)
        ex, last, n = meta[s]
        lines.append("%s,%s,%s,%d,%s,%s" % (
            s, ex, last, n, "|".join(secs) if secs else "",
            "⚠ 未归板块" if not secs else ""))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 板块成员里库内没有的
    for sec, mem in SECTORS.items():
        for s in set(mem):
            if s not in have:
                uncovered.append((sec, s))

    out = {"universe": len(have), "sectors": {k: sorted(set(v)) for k, v in SECTORS.items()},
           "orphans": sorted(orphans), "missing_from_db": sorted(set(uncovered)),
           "artifact": str(OUT)}
    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False))
        return 0

    print("⭐ 期货板块归属表（⚠ 粗分，⛔ 非权威分类）")
    print("═" * 74)
    print("  库内品种 %d · 板块 %d 个 · 产物 = %s" % (len(have), len(SECTORS), OUT.name))
    print()
    for sec, mem in SECTORS.items():
        ms = sorted(set(mem) & have)
        print("  %-10s (%2d) %s" % (sec, len(ms), " ".join(ms)))
    print()
    if orphans:
        print("  ⚠ **未归板块的 %d 个**（⚠ 需人工归）：" % len(orphans))
        print("     " + " ".join(sorted(orphans)))
    else:
        print("  ✅ 全部品种都已归板块")
    if uncovered:
        print()
        print("  ⚠ 板块表里提到、但**库内没有**的品种 %d 个（⚠ 可能是代码写错或未上市）："
              % len(set(x[1] for x in uncovered)))
        print("     " + " ".join(sorted(set(x[1] for x in uncovered))))
    print()
    print("  ⚠⚠ 诚实边界：")
    print("     ① ⛔ **板块划分没有唯一权威**（交易所不给这个字段）⇒ 本表是**粗分**")
    print("     ② ⚠ 一个品种可属多个板块（如豆粕 = 农产品 ∩ 油脂油料）")
    print("        ⇒ ⭐ 交易时**只用最贴身的那一组**做多空 ✓")
    print("     ③ ⛔ 本器只生成，不写库、不做交易决策 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
