# -*- coding: utf-8 -*-
"""程序执行评测集（fresh 100：5 族×20，D=2026-12-11；训练种子/其它仪器代码全排除）。
每条带三面：clean / rebind（代码改名，金标不变）/ corrupt（目标行×1.2，题面与金标同步重算）。
"""
from __future__ import annotations
import json,math,pathlib,random,re,sqlite3,sys
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_quote_common import compute_subject
DB=r"<EXCLUDED_DATA_ROOT>/database/market_data.db"; TMP=pathlib.Path('logs/tmp/_mc4')

def load_codes(files):
    out=set()
    for p in files:
        try:
            for l in (TMP/p).read_text(encoding='utf-8').splitlines():
                if not l.strip(): continue
                r=json.loads(l)
                for c in [r.get('code')]+[s.get('code') for s in (r.get('sources') or [])]:
                    if c and len(str(c))==6: out.add(str(c))
        except Exception: pass
    return out

def main():
    D='2026-12-11'
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor()
    used=load_codes(['_distill_seeds200.jsonl','_fresh50.jsonl','_hard150.jsonl','_battery_confirm.jsonl',
        '_product40.jsonl','_gov120.jsonl','_quote_train.jsonl','_quote_eval.jsonl','_calc_battery.jsonl',
        '_quote_battery_train.jsonl','_quote_battery_eval.jsonl','_openbook_tasks.jsonl','_prog30_seeds.jsonl'])
    dates=[r[0] for r in cur.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=? ORDER BY date DESC",(D,))]
    rows=cur.execute("SELECT code,close,pe_ttm FROM stock_daily_qfq WHERE date=? AND close>0 AND pe_ttm IS NOT NULL",(D,)).fetchall()
    ind=dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    fin={c:(r,n,g,t) for c,r,n,g,t in cur.execute(
        "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)")}
    data={c:(cl,pe) for c,cl,pe in rows}
    rng=random.Random(20261214); pool=[c for c in data if c not in used]; rng.shuffle(pool)
    med={}
    for c in pool:
        i=ind.get(c)
        if i: med.setdefault(i,[]).append(data[c][1])
    med={i:sorted(v)[len(v)//2] for i,v in med.items() if len(v)>=5}
    def close_at(c,d):
        r=cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",(c,d)).fetchone()
        return r[0] if r else None
    out=[]; ci=0
    def emit(kind,c,q,gold,src):
        it={"id":f"pe_{kind}_{len(out):03d}","kind":kind,"code":c,"date":D,"question":q,"gold":gold,"sources":src}
        ok,ref=compute_subject(dict(it,cands=src),c,kind)
        if not ok or ref is None: return False
        try:
            if abs(float(ref)-float(gold))>max(0.011,1e-4*abs(float(gold))): return False
        except Exception: return False
        out.append(it); return True
    d20=dates[20]
    got=0
    while got<20 and ci<len(pool):
        c=pool[ci]; ci+=1
        p1,p0=close_at(c,D),close_at(c,d20)
        if not p1 or not p0: continue
        g=round((p1/p0-1)*100,2)
        if emit('ret20',c,f"{c} 在 {D} 相对 20 个交易日前（{d20}）的涨跌幅（%）是多少？口径：((今收/20日前收)−1)×100，保留 2 位小数；只答数值。",g,
           [{"table":"stock_daily_qfq","code":c,"date":D,"field":"close","value":p1},
            {"table":"stock_daily_qfq","code":c,"date":d20,"field":"close","value":p0}]): got+=1
    got=0; ds=dates[:20]
    while got<20 and ci<len(pool):
        c=pool[ci]; ci+=1
        ps=[close_at(c,x) for x in ds]
        if any(p is None for p in ps): continue
        rets=[ps[i]/ps[i+1]-1 for i in range(len(ps)-1)]
        mu=sum(rets)/len(rets); sd=math.sqrt(sum((x-mu)**2 for x in rets)/(len(rets)-1))
        g=round(sd*math.sqrt(252)*100,2)
        if emit('vol',c,f"{c} 过去 20 个交易日（{ds[-1]}~{ds[0]}）收盘价的年化波动率（%）是多少？口径：日收益 r_t=P_t/P_(t−1)−1（简单收益）；样本标准差（分母 n−1）；年化=日标准差×sqrt(252)×100；保留 2 位小数；只答数值。",g,
           [{"table":"stock_daily_qfq","code":c,"date":x,"field":"close","value":p} for x,p in zip(ds,ps)]): got+=1
    got=0
    while got<20 and ci<len(pool):
        c=pool[ci]; ci+=1
        i=ind.get(c)
        if not i or i not in med: continue
        pe=data[c][1]; g=round((pe/med[i]-1)*100,2)
        if emit('pe_premium',c,f"{c} 的 PE_TTM 相对其所属行业（{i}）PE_TTM 中位数的溢价（%）是多少？口径：((个股PE/行业中位PE)−1)×100，保留 2 位小数；只答数值。",g,
           [{"table":"stock_daily_qfq","code":c,"date":D,"field":"pe_ttm","value":pe},
            {"table":"derived","code":i,"date":D,"field":"pe_ttm_median","value":med[i]}]): got+=1
    got=0
    while got<20 and ci<len(pool):
        c=pool[ci]; ci+=1
        f=fin.get(c)
        if not f or f[2] is None or f[2]==0: continue
        pe=data[c][1]; g=round(pe/f[2],2)
        if emit('peg',c,f"{c} 的 PEG（PE_TTM ÷ 净利同比增速）是多少？口径：增速以百分数数值代入（如 2.50 表示 2.50%），保留 2 位小数；只答数值。",g,
           [{"table":"stock_daily_qfq","code":c,"date":D,"field":"pe_ttm","value":pe},
            {"table":"fundamental_indicators","code":c,"field":"profit_growth","value":f[2]}]): got+=1
    got=0
    while got<20 and ci<len(pool):
        c=pool[ci]; ci+=1
        f=fin.get(c)
        if not f or None in f or f[1]==0: continue
        roe,nm,npg,dta=f
        g=round((roe/nm)*(1-dta/100),2)
        if emit('dupont_turn',c,f"用杜邦分解求 {c} 的总资产周转率（ROE=净利率×周转率×权益乘数，权益乘数=1/(1−资产负债率)）。ROE {roe}%、净利率 {nm}%、资产负债率 {dta}%（均为百分数数值）；保留 2 位小数；只答数值。",g,
           [{"table":"fundamental_indicators","code":c,"field":"roe","value":roe},
            {"table":"fundamental_indicators","code":c,"field":"net_margin","value":nm},
            {"table":"fundamental_indicators","code":c,"field":"debt_to_asset","value":dta}]): got+=1
    from _mc4_prog_gate import _target_idx,_ref
    for it in out:
        nc=("9"+str(it['code'])[1:]) if str(it['code'])[0]!='9' else ("8"+str(it['code'])[1:])
        rb=[dict(r) for r in it['sources']]
        for r in rb:
            if str(r.get('code'))==str(it['code']): r['code']=nc
        it['rows_rebind']=rb; it['gold_rebind']=it['gold']
        it['question_rebind']=it['question'].replace(str(it['code']),nc)
        rows_c=[dict(r) for r in it['sources']]; i=_target_idx(it)
        rows_c[i]['value']=round(float(rows_c[i]['value'])*1.2,6)
        ref=_ref(it,rows_c)
        if ref is None or abs(float(ref)-float(it['gold']))<0.02:
            rows_c=[dict(r) for r in it['sources']]; rows_c[i]['value']=round(float(rows_c[i]['value'])*2.0,6); ref=_ref(it,rows_c)
        it['rows_corrupt']=rows_c; it['gold_corrupt']=ref
        # date 面：全部行日期与题面日期平移 −30 天（金标不变）——专打「写死日期」这一最普遍反模式
        import datetime as _dt
        def _shift(d):
            try: return (_dt.date.fromisoformat(str(d))+_dt.timedelta(days=-30)).isoformat()
            except Exception: return d
        it['rows_date']=[dict(r,**{'date':_shift(r.get('date'))} if r.get('date') else {}) for r in it['sources']]
        qd=re.sub(r"\d{4}-\d{2}-\d{2}", lambda m:_shift(m.group(0)), it['question'])
        it['question_date']=qd; it['gold_date']=it['gold']
        q=it['question']
        if it['kind']=='dupont_turn':
            newv={r['field']:r['value'] for r in rows_c}
            for fld in ('roe','net_margin','debt_to_asset'):
                old=next((r['value'] for r in it['sources'] if r.get('field')==fld),None)
                if old is not None and str(old) in q:
                    q=q.replace(str(old),'%g'%newv[fld])
        it['question_corrupt']=q
    (TMP/'_progeval100.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in out)+"\n",encoding='utf-8')
    import collections
    print('BUILT',len(out),collections.Counter(x['kind'] for x in out))
    bad=[x['id'] for x in out if x['gold_corrupt'] is None]
    print('corrupt_gold_missing',len(bad),bad[:5])
    qbad=[x['id'] for x in out if x['kind']=='dupont_turn' and ('%g'%x['rows_corrupt'][2]['value']) not in x['question_corrupt']]
    print('corrupt_question_stale',len(qbad),qbad[:5])
    return 0
if __name__=='__main__': raise SystemExit(main())
