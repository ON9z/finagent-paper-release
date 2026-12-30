"""分析缺失股票的构成(股票 vs ETF vs 基金)。"""
import sqlite3

conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

# 缺失股票
all_stocks = set(r[0] for r in conn.execute("SELECT code FROM stocks").fetchall())
has_data = set(r[0] for r in conn.execute(
    "SELECT DISTINCT code FROM stock_daily WHERE close>0").fetchall())
missing = sorted(all_stocks - has_data)

# 按前缀分类
categories = {
    "ETF(沪510/511)": 0, "ETF(深159)": 0, "LOF(501/502)": 0,
    "可转债(110/113/118)": 0, "债券": 0, "股票(正常)": 0,
    "ST股": 0, "新股(次新)": 0, "其他": 0,
}

detail = []
for code in missing:
    c = str(code).zfill(6)
    prefix = c[:3]
    if prefix in ("510", "511", "512", "513", "515", "516", "518", "560", "561", "562", "563", "588"):
        categories["ETF(沪510/511)"] += 1
    elif prefix in ("159",):
        categories["ETF(深159)"] += 1
    elif prefix in ("501", "502"):
        categories["LOF(501/502)"] += 1
    elif prefix in ("110", "113", "118", "127", "128"):
        categories["可转债(110/113/118)"] += 1
    elif c.startswith("12") or c.startswith("11"):
        categories["债券"] += 1
    elif c[0] in ("6", "0", "3", "8"):
        categories["股票(正常)"] += 1
        detail.append(c)
    else:
        categories["其他"] += 1

print("=== 缺失股票构成 ===")
for cat, cnt in sorted(categories.items(), key=lambda x: -x[1]):
    if cnt > 0:
        pct = cnt / len(missing) * 100
        print(f"  {cat}: {cnt} ({pct:.0f}%)")

print(f"\n总缺失: {len(missing)}")

# 正常股票的样本(需要真正补拉的)
print(f"\n=== 真正需要补拉的股票({len(detail)}只) ===")
if detail:
    # 查这些股票的名称
    for code in detail[:30]:
        r = conn.execute("SELECT name FROM stocks WHERE code=?", (code,)).fetchone()
        print(f"  {code} {r[0] if r else '?'}")
else:
    print("  无——缺失的全是ETF/基金/债券")

conn.close()
