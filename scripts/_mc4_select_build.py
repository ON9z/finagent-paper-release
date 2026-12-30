# -*- coding: utf-8 -*-
"""选股能力面最小仪器（50 题：10 个 as_of 日 × 5 个候选池；硬筛由代码做，LLM 只做软选择）。
数据：stock_daily_qfq + stocks(is_st) + fundamental_indicators(report_date<=as_of 取最新)。
金标：as_of 后第 20 个交易日收益（前向）。指标：top5 平均前向收益 − 池平均（百分点，主指标）；池内 RankIC（次）。
合规：措辞「仅供研究，不构成投资建议」。"""
from __future__ import annotations
import json,pathlib,random,sqlite3,datetime
DB=r"<EXCLUDED_DATA_ROOT>/database/market_data.db"; TMP=pathlib.Path('logs/tmp/_mc4')
def main():
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor()
    dates=[r[0] for r in cur.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date>='2026-07-01' AND date<='2026-12-14' ORDER BY date")]
    cand=dates[:-20]  # 保证 as_of+20 交易日在库内
    idxs=[int(round(i*(len(cand)-1)/9)) for i in range(10)]
    asof=[cand[i] for i in idxs]
    def fwd_date(d):
        i=dates.index(d); return dates[i+20]
    def latest_fin(code, asof_d):
        r=cur.execute("SELECT report_date,roe_avg,net_margin,profit_growth,revenue_growth FROM fundamental_indicators WHERE code=? AND report_date<=? ORDER BY report_date DESC LIMIT 1",(code,asof_d)).fetchone()
        return r if r else (None,None,None,None,None)
    def close_at(code, d):
        r=cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",(code,d)).fetchone()
        return r[0] if r else None
    items=[]
    for di,d in enumerate(asof):
        rows=cur.execute("""SELECT q.code,q.close,q.pe_ttm,q.pb,q.total_mv,q.amount,q.change_pct,s.name,s.industry_sw_l1
            FROM stock_daily_qfq q JOIN stocks s ON q.code=s.code
            WHERE q.date=? AND q.pe_ttm>0 AND q.pe_ttm<60 AND q.total_mv BETWEEN 5e5 AND 1e7
              AND q.amount>5e7 AND q.change_pct<9.5 AND COALESCE(s.is_st,0)=0
            ORDER BY q.code""",(d,)).fetchall()
        if len(rows)<150: print('WARN small universe',d,len(rows))
        rng=random.Random(20261215+di)
        fd=fwd_date(d)
        for pi in range(5):
            pool=rng.sample(rows,30)
            table=[]; fwd={}
            for code,close,pe,pb,mv,amt,chg,name,ind in pool:
                rep,roe,nm,pg,rg=latest_fin(code,d)
                f=close_at(code,fd)
                fr=round((f/close-1)*100,2) if (f and close) else None
                fwd[code]=fr
                table.append({"code":code,"name":name,"industry":ind,"close":close,"pe_ttm":round(pe,2) if pe else None,
                    "pb":round(pb,2) if pb else None,"total_mv_yi":round(mv/1e4,1),"amount_yi":round(amt/1e8,2),
                    "change_pct":chg,"roe_avg":roe,"net_margin":nm,"profit_growth":pg,"revenue_growth":rg})
            valid=[v for v in fwd.values() if v is not None]
            items.append({"id":f"sel_{di:02d}_{pi}","date":d,"fwd_date":fd,"pool":table,"fwd_ret":fwd,
                "pool_mean_fwd":round(sum(valid)/len(valid),3) if valid else None,"n_valid":len(valid)})
    (TMP/'_select50.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in items)+"\n",encoding='utf-8')
    prereg={"created":datetime.datetime.now().isoformat(timespec='seconds'),"n":len(items),"dates":asof,
        "universe_filter":"non-ST; 0<pe_ttm<60; 5e5<=total_mv<=1e7 万元(50-1000亿); amount>5e7 元; change_pct<9.5; pool=30 sampled",
        "forward":"as_of 后第 20 个交易日 close 收益(%)",
        "primary_metric":"mean_i(top5_avg_fwd_i - pool_mean_fwd_i)  [百分点]",
        "secondary":["pool RankIC: selection rank(1-5) vs fwd return, mean over items","top5 hit rate vs pool top5"],
        "baselines":["student base 0-shot","student v8r+guard 0-shot","teacher DeepSeek (同表)"],
        "stop_rule":"若老师与学生在主指标上无显著差或 n=50 功效不足 ⇒ 只记描述，不宣称超越",
        "compliance":"措辞：仅供研究，不构成投资建议"}
    (TMP/'_select50_prereg.json').write_text(json.dumps(prereg,ensure_ascii=False,indent=1),encoding='utf-8')
    print('BUILT',len(items),'dates',asof[0],'..',asof[-1],'valid fwd per item',min(x['n_valid'] for x in items),'..',max(x['n_valid'] for x in items))
    print(json.dumps(items[0]['pool'][0],ensure_ascii=False))
if __name__=='__main__': raise SystemExit(main())
