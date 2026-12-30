# -*- coding: utf-8 -*-
"""多步复合电池 100（4 类×25）：rv_ratio / prem_peg / ret_minus_vol / ret_diff。金标代码复算。"""
from __future__ import annotations
import json,math,pathlib,random,sqlite3
DB=r"<EXCLUDED_DATA_ROOT>/database/market_data.db"; TMP=pathlib.Path("logs/tmp/_mc4")
def load_codes(paths):
    out=set()
    for p in paths:
        try:
            for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines():
                if not l.strip(): continue
                r=json.loads(l)
                for c in [r.get("code")]+[s.get("code") for s in (r.get("sources") or [])]:
                    if c and len(str(c))==6: out.add(str(c))
        except Exception: pass
    return out
def main():
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor()
    D="2026-12-11"; rng=random.Random(20261310)
    dates=[r[0] for r in cur.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=? ORDER BY date DESC",(D,))]
    excl=load_codes([TMP/f for f in ("_calc_battery.jsonl","_quote_battery_train.jsonl","_quote_train.jsonl",
        "_quote_eval.jsonl","_openbook_tasks.jsonl","_battery_confirm.jsonl","_quote_battery_eval.jsonl",
        "_fresh50.jsonl","_product40.jsonl","_gov120.jsonl","_hard150.jsonl","_hard_train400.jsonl",
        "_ood_dev200.jsonl","_ood_test200.jsonl","_distill_seeds200.jsonl","_peg_hard100.jsonl")])
    rows=cur.execute("SELECT code,pe_ttm FROM stock_daily_qfq WHERE date=? AND pe_ttm IS NOT NULL AND close>0",(D,)).fetchall()
    pe={c:v for c,v in rows}; ind=dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    fin={c:(r,n,g,t) for c,r,n,g,t in cur.execute(
        "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators "
        "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)")}
    pool=[c for c in pe if c not in excl]; rng.shuffle(pool)
    med={}
    for c in pool:
        i=ind.get(c)
        if i: med.setdefault(i,[]).append(pe[c])
    med={i:sorted(v)[len(v)//2] for i,v in med.items() if len(v)>=5}
    def close_at(c,d):
        r=cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",(c,d)).fetchone()
        return None if not r else r[0]
    def ret(c,d0):
        p1,p0=close_at(c,D),close_at(c,d0)
        return None if (not p1 or not p0) else (p1/p0-1)*100
    def vol(c):
        ds=dates[:20]; ps=[close_at(c,x) for x in ds]
        if any(p is None for p in ps): return None,None
        rs=[ps[i]/ps[i+1]-1 for i in range(len(ps)-1)]
        mu=sum(rs)/len(rs); sd=math.sqrt(sum((x-mu)**2 for x in rs)/(len(rs)-1))
        return sd*math.sqrt(252)*100, [(x,p) for x,p in zip(ds,ps)]   # ⚠ 不预先舍入
    out=[]; ci=0
    def add(kind,c,q,g,src):
        if g is not None: out.append({"id":f"cp_{kind}_{len(out):03d}","kind":kind,"code":c,"date":D,"question":q,"gold":g,"sources":src})
    need=25; d20=dates[20]
    got=0
    while got<need and ci<len(pool):
        c=pool[ci]; ci+=1
        r=ret(c,d20); v,series=vol(c)
        if r is None or not v: continue
        g=round(r/v,2)
        add("rv_ratio",c,f"{c} 的 20 日收益率（%）与 20 日年化波动率（%）之比是多少？口径：收益=((今收/20日前收)−1)×100；波动=日收益样本标准差×sqrt(252)×100；答案=收益/波动，保留 2 位；只答数值。",g,
            [{"table":"stock_daily_qfq","code":c,"date":D,"field":"close","value":close_at(c,D)},
             {"table":"stock_daily_qfq","code":c,"date":d20,"field":"close","value":close_at(c,d20)}]+
            [{"table":"stock_daily_qfq","code":c,"date":x,"field":"close","value":p} for x,p in series])
        got+=1
    got=0
    while got<need and ci<len(pool):
        c=pool[ci]; ci+=1; i=ind.get(c)
        if not i or i not in med: continue
        f=fin.get(c)
        if not f or f[2] is None or f[2]<=0: continue
        prem=(pe[c]/med[i]-1)*100; pg=pe[c]/f[2]   # ⚠ 不预先舍入
        if pg==0: continue
        g=round(prem/pg,4)
        add("prem_peg",c,f"{c} 的（PE_TTM 相对行业中位 PE 的溢价 %）除以（PEG）是多少？口径：溢价=((个股PE/行业中位PE)−1)×100；PEG=PE/净利同比增速（增速按百分数数值）；答案=溢价/PEG，保留 4 位；只答数值。",g,
            [{"table":"stock_daily_qfq","code":c,"date":D,"field":"pe_ttm","value":pe[c]},
             {"table":"derived","code":i,"date":D,"field":"pe_ttm_median","value":med[i]},
             {"table":"fundamental_indicators","code":c,"field":"profit_growth","value":f[2]}])
        got+=1
    got=0
    while got<need and ci<len(pool):
        c=pool[ci]; ci+=1
        r=ret(c,d20); v,series=vol(c)
        if r is None or not v: continue
        g=round(r-v,2)
        add("ret_minus_vol",c,f"{c} 的 20 日收益率（%）减去 20 日年化波动率（%）是多少？（百分点，保留 2 位；只答数值）",g,
            [{"table":"stock_daily_qfq","code":c,"date":D,"field":"close","value":close_at(c,D)},
             {"table":"stock_daily_qfq","code":c,"date":d20,"field":"close","value":close_at(c,d20)}]+
            [{"table":"stock_daily_qfq","code":c,"date":x,"field":"close","value":p} for x,p in series])
        got+=1
    got=0
    while got<need and ci+1<len(pool):
        c=pool[ci]; ci+=1; o=pool[ci]; ci+=1
        r1=ret(c,d20); r2=ret(o,d20)
        if r1 is None or r2 is None: continue
        g=round(r1-r2,2)
        add("ret_diff",c,f"{c} 与 {o} 的 20 日收益率之差（{c}−{o}，百分点，保留 2 位；只答数值）是多少？口径：收益=((今收/20日前收)−1)×100。",g,
            [{"table":"stock_daily_qfq","code":c,"date":D,"field":"close","value":close_at(c,D)},
             {"table":"stock_daily_qfq","code":c,"date":d20,"field":"close","value":close_at(c,d20)},
             {"table":"stock_daily_qfq","code":o,"date":D,"field":"close","value":close_at(o,D)},
             {"table":"stock_daily_qfq","code":o,"date":d20,"field":"close","value":close_at(o,d20)}])
        got+=1
    (TMP/'_composite100.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in out)+"\n",encoding='utf-8')
    import collections
    print("composite",len(out),collections.Counter(x['kind'] for x in out),"codes",len({x['code'] for x in out}))
    con.close(); return 0
if __name__=='__main__': raise SystemExit(main())
