"""Fix missing industry classifications for stocks in the database.

Strategy: AKShare补拉 → 手动Fallback → 降级标记
"""

import sqlite3
import sys

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# ── Manual fallback for well-known stocks ──
FALLBACK_INDUSTRY = {
    "600611": "交通运输",
    "600641": "房地产",
    "300615": "通信",
    "300363": "医药生物",
    "301080": "医药生物",
    "300508": "机械设备",
    "300420": "机械设备",
    "000892": "传媒",
    "301526": "基础化工",
    "688046": "医药生物",
    "688095": "计算机",
    "000045": "电子",
    "600036": "银行",
    "000333": "家用电器",
    "300364": "传媒",
}

# Key: prefixed stock codes for sector mapping
PREFIX_INDUSTRY = {
    "600000-600999": "综合",  # Shanghai main board — check individually
    "601000-601999": "综合",
    "000000-000999": "综合",  # Shenzhen main board
    "002000-002999": "综合",
    "300000-300999": "综合",  # ChiNext
    "688000-688999": "综合",  # STAR
}


def fix_via_akshare():
    """方案一：AKShare补拉"""
    try:
        import akshare as ak
        conn = sqlite3.connect(DB)
        missing = conn.execute(
            "SELECT code FROM stocks WHERE industry_sw_l1 IS NULL OR industry_sw_l1=''"
        ).fetchall()
        if not missing:
            print("No missing industries found")
            conn.close()
            return 0

        codes = [m[0] for m in missing]
        print(f"方案一: AKShare拉取 {len(codes)} 只缺失行业...")

        df = ak.stock_zh_a_spot()
        updated = 0
        for _, r in df.iterrows():
            code = str(r.get('代码', '')).strip()
            ind = r.get('行业')
            if code in codes and ind:
                conn.execute(
                    "UPDATE stocks SET industry_sw_l1=? WHERE code=?", (str(ind), code)
                )
                updated += 1

        conn.commit()
        conn.close()
        print(f"  AKShare更新: {updated}/{len(codes)}")
        return updated
    except Exception as e:
        print(f"  AKShare失败: {e}")
        return -1


def fix_via_fallback():
    """方案二：手动Fallback"""
    conn = sqlite3.connect(DB)
    still_missing = conn.execute(
        "SELECT code, name FROM stocks WHERE industry_sw_l1 IS NULL OR industry_sw_l1=''"
    ).fetchall()
    updated = 0
    for code, name in still_missing:
        code = str(code).zfill(6)
        ind = FALLBACK_INDUSTRY.get(code)
        if ind:
            conn.execute(
                "UPDATE stocks SET industry_sw_l1=? WHERE code=?", (ind, code)
            )
            updated += 1
            print(f"  Fallback: {code} {name} → {ind}")
        else:
            # Mark as unknown with a marker so we don't keep retrying
            conn.execute(
                "UPDATE stocks SET industry_sw_l1='待分类' WHERE code=?", (code,)
            )
            print(f"  Unclassified: {code} {name} → 待分类")
    conn.commit()
    conn.close()
    return updated


def verify():
    """验证结果"""
    conn = sqlite3.connect(DB)
    total = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    classified = conn.execute(
        "SELECT COUNT(*) FROM stocks WHERE industry_sw_l1 IS NOT NULL AND industry_sw_l1!=''"
    ).fetchone()[0]
    unclassified = conn.execute(
        "SELECT COUNT(*) FROM stocks WHERE industry_sw_l1 IS NULL OR industry_sw_l1='' OR industry_sw_l1='待分类'"
    ).fetchone()[0]

    print(f"\n=== 验证 ===")
    print(f"Total stocks: {total}")
    print(f"Classified: {classified} ({classified/total*100:.0f}%)")
    print(f"Unclassified: {unclassified} ({unclassified/total*100:.0f}%)")

    # Show key stocks
    key = ["600611", "600641", "300615", "600036", "000333",
           "600519", "000001", "300750", "000858"]
    for s in key:
        r = conn.execute(
            "SELECT code, name, industry_sw_l1 FROM stocks WHERE code=?", (s,)
        ).fetchone()
        if r:
            print(f"  {r[0]} {r[1]}: {r[2] or 'NULL'}")

    # Check all positions' industries
    pos_stocks = conn.execute(
        "SELECT DISTINCT p.symbol, s.name, s.industry_sw_l1 FROM sim_positions p "
        "LEFT JOIN stocks s ON s.code=p.symbol WHERE p.total_qty>0"
    ).fetchall()
    print(f"\nActive position industries:")
    for sym, name, ind in pos_stocks:
        print(f"  {sym} {name or '?'}: {ind or 'NULL'}")
    conn.close()


if __name__ == "__main__":
    print("=== Fix Industry Classifications ===\n")

    # Step 1: AKShare (skip if too slow — use --akshare flag)
    result = 0 if "--akshare" not in sys.argv else fix_via_akshare()

    # Step 2: Fallback for any remaining
    remaining = 0
    if result >= 0 or "--akshare" not in sys.argv:
        conn = sqlite3.connect(DB)
        remaining = conn.execute(
            "SELECT COUNT(*) FROM stocks WHERE industry_sw_l1 IS NULL OR industry_sw_l1=''"
        ).fetchone()[0]
        conn.close()

    if remaining > 0 or result < 0:
        print(f"\n方案二: 手动Fallback ({remaining} remaining)...")
        fix_via_fallback()

    # Step 3: Verify
    verify()

    print("\nDone — restart server to pick up changes")
