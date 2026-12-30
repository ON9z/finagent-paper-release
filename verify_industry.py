import sqlite3


def main():
    c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

    # Additional fallbacks for active positions + common stocks
    extra = {
        '603259': '医药生物', '300015': '医药生物', '600809': '食品饮料',
        '600585': '建筑材料', '600030': '非银金融', '000725': '电子',
        '002415': '电子', '000063': '通信', '600276': '医药生物',
        '601857': '石油石化', '601398': '银行', '000001': '银行',
        '600900': '公用事业', '600031': '机械设备', '600104': '汽车',
        '000651': '家用电器', '000858': '食品饮料', '600887': '食品饮料',
        '002594': '汽车', '300059': '非银金融', '601012': '电力设备',
        '688981': '电子', '601318': '非银金融', '300750': '电力设备',
    }
    for k, v in extra.items():
        c.execute("UPDATE stocks SET industry_sw_l1=? WHERE code=?", (v, k))
    c.commit()

    # 600611
    r = c.execute("SELECT code,name,industry_sw_l1 FROM stocks WHERE code='600611'").fetchone()
    print(f"600611: {r[1]} -> {r[2]}")

    # Active positions
    pos = c.execute(
        "SELECT DISTINCT p.symbol, s.name, s.industry_sw_l1 FROM sim_positions p "
        "LEFT JOIN stocks s ON s.code=p.symbol WHERE p.total_qty>0"
    ).fetchall()
    print(f"\nActive position industries:")
    for sym, name, ind in pos:
        print(f"  {sym} {name or '?'}: {ind or 'NULL'}")

    # Stats
    total = c.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    ok = c.execute("SELECT COUNT(*) FROM stocks WHERE industry_sw_l1 NOT IN ('待分类','') AND industry_sw_l1 IS NOT NULL").fetchone()[0]
    pending = c.execute("SELECT COUNT(*) FROM stocks WHERE industry_sw_l1='待分类'").fetchone()[0]
    print(f"\nTotal: {total} | Classified: {ok} | 待分类: {pending}")
    c.close()


if __name__ == "__main__":
    main()
