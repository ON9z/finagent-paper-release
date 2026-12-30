"""补全活跃股票池(Top50)的行业分类 — 举一反三。

活跃成交股票大多是电子/半导体/通信热点板块。
"""

import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 活跃股票池的行业分类(申万一级)
ACTIVE_POOL_MAP = {
    # 电子/半导体（当前热点）
    "300308": "通信", "688825": "电子", "603986": "电子", "300502": "通信",
    "002384": "电子", "300394": "通信", "000636": "电子", "688256": "电子",
    "600667": "电子", "300476": "电子", "600183": "电子", "688012": "电子",
    "300285": "电子", "688008": "电子", "601138": "电子", "301308": "电子",
    "600584": "电子", "001309": "电子", "688525": "电子", "002475": "电子",
    "603228": "电子", "688766": "电子", "300475": "电子", "600206": "电子",
    "688347": "电子", "603629": "电子", "688146": "电子", "000988": "电子",
    # 通信
    "600487": "通信", "002281": "通信", "600105": "通信", "600522": "通信",
    "688498": "通信",
    # 计算机
    "000938": "计算机",
    # 有色金属
    "002428": "有色金属", "000657": "有色金属", "301217": "有色金属",
    # 其他
    "600176": "建筑材料", "300058": "传媒", "002407": "基础化工", "600664": "医药生物",
}

def fix():
    conn = sqlite3.connect(DB)
    updated = 0
    for code, industry in ACTIVE_POOL_MAP.items():
        r = conn.execute("SELECT industry_sw_l1 FROM stocks WHERE code=?", (code,)).fetchone()
        if r and (not r[0] or r[0] == "待分类" or r[0] == ""):
            conn.execute("UPDATE stocks SET industry_sw_l1=? WHERE code=?", (industry, code))
            updated += 1
    conn.commit()

    # 验证活跃股票池
    pool = [r[0] for r in conn.execute(
        "SELECT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
        "AND close>0 AND amount>10000000 AND code NOT LIKE '1%' AND code NOT LIKE '5%' "
        "AND code NOT LIKE '92%' "
        "AND code NOT LIKE '8%' ORDER BY amount DESC LIMIT 50").fetchall()]
    unclassified = []
    for code in pool:
        r = conn.execute("SELECT industry_sw_l1 FROM stocks WHERE code=?", (code,)).fetchone()
        if not r or not r[0] or r[0] == "待分类":
            unclassified.append(code)
    print(f"补全 {updated} 只")
    print(f"活跃股票池待分类: {len(unclassified)} 只 {unclassified if unclassified else '(无)'}")
    conn.close()

if __name__ == "__main__":
    fix()
