# -*- coding: utf-8 -*-
"""OOD 建集（dev/test）：混合 horizon/窗口/量级；fresh 股票/日期；代码金标。"""
from __future__ import annotations
import argparse,json,math,pathlib,random,sqlite3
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
    ap=argparse.ArgumentParser(); ap.add_argument('--date',required=True); ap.add_argument('--seed',type=int,required=True)
    ap.add_argument('--n-per',type=int,default=40); ap.add_argument('--out',required=True); a=ap.parse_args()
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor(); D=a.date; rng=random.Random(a.seed)
    dates=[r[0] for r in cur.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=? ORDER BY date DESC",(D,))]
    excl=load_codes([TMP/f for f in ("_calc_battery.jsonl","_quote_battery_train.jsonl","_quote_train.jsonl",
        "_quote_eval.jsonl","_openbook_tasks.jsonl","_battery_confirm.jsonl","_quote_battery_eval.jsonl",
        "_fresh50.jsonl","_product40.jsonl","_gov120.jsonl","_hard150.jsonl","_hard_train400.jsonl","_ood_dev200.jsonl","_ood_test200.jsonl","_hard150.jsonl")])
    rows=cur.execute("SELECT code,close,pe_ttm FROM stock_daily_qfq WHERE date=? AND close>0 AND pe_ttm IS NOT NULL",(D,)).fetchall()
    ind=dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    fin={c:(r,n,g,t) for c,r,n,g,t in cur.execute(
        "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators "
        "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)")}
    data={c:(cl,pe) for c,cl,pe in rows}; pool=[c for c in data if c not in excl]; rng.shuffle(pool)
    med={}
    for c in pool:
        i=ind.get(c)
        if i: med.setdefault(i,[]).append(data[c][1])
    med={i:sorted(v)[len(v)//2] for i,v in med.items() if len(v)>=5}
    def close_at(c,d):
        r=cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",(c,d)).fetchone()
        return None if not r else r[0]
    out=[]
    def add(kind,c,q,g,src):
        if g is not None: out.append({"id":f"ood_{kind}_{len(out):03d}","kind":kind,"code":c,"date":D,"question":q,"gold":g,"sources":src})
    ci=0; need=a.n_per
    got=0
    while got<need and ci<len(pool):
        c=pool[ci]; ci+=1; h=[5,20,40,60][got%4]; dd=dates[h]
        p1,p0=close_at(c,D),close_at(c,dd)
        if not p1 or not p0: continue
        g=round((p1/p0-1)*100,2)
        add("ret20",c,f"{c} 在 {D} 相对 {h} 个交易日前（{dd}）的涨跌幅（%）是多少？口径：((今收/{h}日前收)−1)×100，保留 2 位小数；只答数值。",g,
            [{"table":"stock_daily_qfq","code":c,"date":D,"field":"close","value":p1},
             {"table":"stock_daily_qfq","code":c,"date":dd,"field":"close","value":p0}]); got+=1
    got=0
    while got<need and ci<len(pool):
        c=pool[ci]; ci+=1; n=[10,20,40][got%3]; ds=dates[:n]
        ps=[close_at(c,x) for x in ds]
        if any(p is None for p in ps): continue
        rets=[ps[i]/ps[i+1]-1 for i in range(len(ps)-1)]
        mu=sum(rets)/len(rets); sd=math.sqrt(sum((x-mu)**2 for x in rets)/(len(rets)-1))
        g=round(sd*math.sqrt(252)*100,2)
        add("vol",c,f"{c} 过去 {n} 个交易日（{ds[-1]}~{ds[0]}）收盘价的年化波动率（%）是多少？口径：日收益 r_t=P_t/P_(t−1)−1（简单收益）；样本标准差（分母 n−1）；年化=日标准差×sqrt(252)×100；保留 2 位小数；只答数值。",g,
            [{"table":"stock_daily_qfq","code":c,"date":x,"field":"close","value":p} for x,p in zip(ds,ps)]); got+=1
    got=0
    while got<need and ci<len(pool):
        c=pool[ci]; ci+=1; i=ind.get(c)
        if not i or i not in med: continue
        pe=data[c][1]; g=round((pe/med[i]-1)*100,2)
        add("pe_premium",c,f"{c} 的 PE_TTM 相对其所属行业（{i}）PE_TTM 中位数的溢价（%）是多少？口径：((个股PE/行业中位PE)−1)×100，保留 2 位小数；只答数值。",g,
            [{"table":"stock_daily_qfq","code":c,"date":D,"field":"pe_ttm","value":pe},
             {"table":"derived","code":i,"date":D,"field":"pe_ttm_median","value":med[i]}]); got+=1
    got=0
    while got<need and ci<len(pool):
        c=pool[ci]; ci+=1; f=fin.get(c)
        if not f or f[2] is None or f[2]<=0: continue
        pe=data[c][1]; g=round(pe/f[2],2)
        add("peg",c,f"{c} 的 PEG（PE_TTM ÷ 净利同比增速）是多少？口径：增速以百分数数值代入（如 2.50 表示 2.50%），保留 2 位小数；只答数值。",g,
            [{"table":"stock_daily_qfq","code":c,"date":D,"field":"pe_ttm","value":pe},
             {"table":"fundamental_indicators","code":c,"field":"profit_growth","value":f[2]}]); got+=1
    got=0
    while got<need and ci<len(pool):
        c=pool[ci]; ci+=1; f=fin.get(c)
        if not f or None in f or f[1]==0: continue
        roe,nm,npg,dta=f; g=round((roe/nm)*(1-dta/100),2)
        add("dupont_turn",c,f"用杜邦分解求 {c} 的总资产周转率（ROE=净利率×周转率×权益乘数，权益乘数=1/(1−资产负债率)）。ROE {roe}%、净利率 {nm}%、资产负债率 {dta}%（均为百分数数值）；保留 2 位小数；只答数值。",g,
            [{"table":"fundamental_indicators","code":c,"field":"roe","value":roe},
             {"table":"fundamental_indicators","code":c,"field":"net_margin","value":nm},
             {"table":"fundamental_indicators","code":c,"field":"debt_to_asset","value":dta}]); got+=1
    pathlib.Path(a.out).write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in out)+"\n",encoding='utf-8')
    import collections
    print(a.out,len(out),collections.Counter(x['kind'] for x in out),"codes",len({x['code'] for x in out}))
    con.close(); return 0
if __name__=='__main__': raise SystemExit(main())
