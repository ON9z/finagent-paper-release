"""as-of-date chase filter audit: 08-26 前全部鳄鱼 BUY, 用买入日时点数据重跑 8 道闸。

目的: 两口径并列——58/84=as-of-date 全量复验(逐闸 date<=买入日, 09-16 实跑), 答「历史买入日会不会触发」; 51/84=当前数据近似(快衰减漏报/慢陈旧 phantom), 答「今天用当前数据看」, 是不同问题非作废。逐闸看哪些是 PIT 膨胀哪些真触发。
用法: python scripts/_chase_asof_audit.py
"""
import sqlite3, math, sys
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8')
DB = r'<EXCLUDED_DATA_ROOT>\database\market_data.db'

_dt_cache = {}


def last_dates(c, asof, n):
    if asof not in _dt_cache:
        _dt_cache[asof] = [r[0] for r in c.execute(
            "SELECT DISTINCT date FROM stock_daily WHERE close>0 AND date<=? ORDER BY date DESC LIMIT 200", (asof,))]
    return _dt_cache[asof][:n]


def gate_asof(c, sym, asof):
    """用 asof 时点(<= asof)数据重跑 8 道闸, 返回触发闸号列表。"""
    hits = []
    # #24/#25
    chgs = [r[0] for r in c.execute(
        "SELECT change_pct FROM stock_daily WHERE code=? AND close>0 AND change_pct IS NOT NULL "
        "AND change_pct>-90 AND change_pct<90 AND date<=? ORDER BY date DESC LIMIT 20", (sym, asof))]
    if len(chgs) >= 20:
        lr = [math.log(1 + r / 100) for r in chgs]
        tr5 = math.exp(sum(lr[:5])) - 1
        tr20 = math.exp(sum(lr)) - 1
        if tr5 >= 0.15 and tr20 >= 0.30:
            hits.append('24')
        day_chg = chgs[0]
        if 1.5 <= day_chg <= 3.0 and tr5 < 0:
            hits.append('25')
    # #26
    vr = c.execute("SELECT pe_ttm FROM valuation_daily WHERE symbol=? AND pe_ttm IS NOT NULL "
                   "AND date<=? ORDER BY date DESC LIMIT 1", (sym, asof)).fetchone()
    if vr is None:
        vr = c.execute("SELECT pe_ttm FROM valuation_baostock_daily WHERE symbol=? AND pe_ttm IS NOT NULL "
                       "AND date<=? ORDER BY date DESC LIMIT 1", (sym, asof)).fetchone()
    if vr is not None and (vr[0] < 0 or vr[0] > 200):
        hits.append('26')
    # #27/#28/#30
    if sym[0] in ('5', '1'):
        er = c.execute("SELECT premium_rate FROM etf_premium_daily WHERE symbol=? AND premium_rate IS NOT NULL "
                       "AND date<=? ORDER BY date DESC LIMIT 1", (sym, asof)).fetchone()
        if er is not None and er[0] > 5.0:
            hits.append('28')
    else:
        mf = [r[0] for r in c.execute("SELECT main_net FROM money_flow_daily WHERE symbol=? AND main_net IS NOT NULL "
                                      "AND date<=? ORDER BY date DESC LIMIT 5", (sym, asof))]
        if len(mf) >= 3:
            if sum(mf) < -15 and mf[0] < 0:
                hits.append('27')
            if sum(mf) / len(mf) > 8.0:
                hits.append('30')
    # #29 板块内胜者
    ind = c.execute("SELECT industry_sw_l1 FROM stocks WHERE code=? AND industry_sw_l1 IS NOT NULL "
                    "AND industry_sw_l1!='' AND industry_sw_l1!='未知'", (sym,)).fetchone()
    dts = last_dates(c, asof, 11)
    if ind is not None and len(dts) >= 6:
        ph = ",".join("?" * len(dts))
        rows = c.execute(
            f"SELECT s.code,d.date,d.change_pct FROM stock_daily d JOIN stocks s ON s.code=d.code "
            f"WHERE s.industry_sw_l1=? AND d.date IN ({ph}) AND d.close>0 AND d.change_pct IS NOT NULL "
            f"AND d.change_pct>-90 AND d.change_pct<90", [ind[0]] + dts).fetchall()
        per = {}
        for code, dt, chg in rows:
            per.setdefault(code, []).append((dt, chg))
        cums = []
        self_cum = None
        for code, pairs in per.items():
            if len(pairs) < 3:
                continue
            pairs.sort()
            cum = sum(math.log(1 + c / 100) for _, c in pairs[1:])
            cums.append(cum)
            if code == sym:
                self_cum = cum
        if len(cums) >= 5 and self_cum is not None:
            rel = (self_cum - sum(cums) / len(cums)) * 100
            if rel >= 11:
                hits.append('29')
    return hits


def main():
    c = sqlite3.connect(DB)
    rows = c.execute("SELECT symbol, substr(placed_at,1,10) FROM sim_orders "
                     "WHERE portfolio_id=2 AND direction='BUY' AND placed_at<'2026-08-26' "
                     "ORDER BY placed_at").fetchall()
    print(f'08-26 前鳄鱼 BUY 总数: {len(rows)}')
    gate_counter = Counter()
    hit_counter = Counter()
    any_trigger = 0
    per_gate_details = {g: [] for g in ['24', '25', '26', '27', '28', '29', '30']}
    for i, (sym, d) in enumerate(rows):
        hits = gate_asof(c, sym, d)
        hit_counter[sym] = hits
        if hits:
            any_trigger += 1
        for g in hits:
            gate_counter[g] += 1
            per_gate_details[g].append((d, sym))
    c.close()

    print(f'\n=== as-of-date 全量结果 (08-26 前 {len(rows)} 笔) ===')
    print(f'至少触发一道闸的笔数: {any_trigger}/{len(rows)} = {any_trigger/len(rows)*100:.1f}%')
    print(f'\n逐闸 as-of 触发 (对比当前数据近似 51 笔拆分: #26=20 #27=11 #29=11 #28=3 #24=2 #25=2 #30=2):')
    for g in ['24', '25', '26', '27', '28', '29', '30']:
        print(f'  #{g}: {gate_counter[g]} 笔')
    print(f'\n注: 一笔可触发多闸, 故逐闸之和 >= 至少触发一笔数')
    print('\n明细(触发笔):')
    for g in ['24', '25', '26', '27', '28', '29', '30']:
        if per_gate_details[g]:
            print(f'  #{g}: ' + ', '.join(f'{s}@{d}' for d, s in per_gate_details[g]))


if __name__ == '__main__':
    main()
