# -*- coding: utf-8 -*-
"""v7 复合语料构建：battery(4 类) → 候选池 + 题面 + target；可选直接产训练器语料。"""
from __future__ import annotations
import argparse,json,pathlib,random,sqlite3,sys
HERE=pathlib.Path('scripts').resolve(); REPO=HERE.parent
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(REPO/'evals'))
from run import build_prompt
from _mc4_quote_common import compute_subject, render_user_v4
DB=r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
UNIT={"close":"元","pe_ttm":"倍","pe_ttm_median":"倍","profit_growth":"%"}
def row(s):
    f=s.get("field",""); return {"table":s.get("table",""),"code":s.get("code",""),"date":s.get("date",""),
        "field":f,"unit":UNIT.get(f,""),"value":s.get("value")}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--battery',required=True); ap.add_argument('--out',required=True)
    ap.add_argument('--corpus',default=""); ap.add_argument('--seed',type=int,default=20261330); a=ap.parse_args()
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor(); rng=random.Random(a.seed)
    items=[json.loads(l) for l in pathlib.Path(a.battery).read_text(encoding='utf-8').splitlines() if l.strip()]
    d=items[0]['date']; allc=[r[0] for r in cur.execute("SELECT code FROM stock_daily_qfq WHERE date=?",(d,))]
    ind=dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    med={}
    for c in allc:
        i=ind.get(c); r=cur.execute("SELECT pe_ttm FROM stock_daily_qfq WHERE code=? AND date=?",(c,d)).fetchone()
        if i and r and r[0] is not None: med.setdefault(i,[]).append(r[0])
    med={i:sorted(v)[len(v)//2] for i,v in med.items() if len(v)>=5}
    fin={c:(r,n,g,t) for c,r,n,g,t in cur.execute(
        "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators "
        "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)")}
    def close_at(c,dd):
        r=cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",(c,dd)).fetchone()
        return None if not r else r[0]
    tasks=[]; bad=0
    for it in items:
        kind,code=it['kind'],it['code']; pos=[row(s) for s in it['sources']]
        # 去重（rv/ret_minus_vol 的 D 收盘在 ret/vol 两处出现）
        seen={}; pos2=[]
        for c in pos:
            k=(c['code'],c['date'],c['field'])
            if k in seen: continue
            seen[k]=1; pos2.append(c)
        pos=pos2; cands=list(pos)
        oc=[c for c in allc if c!=code][:6]
        if kind in ('rv_ratio','ret_minus_vol'):
            ds=sorted({c['date'] for c in pos if c['field']=='close'})
            for o in oc[:1]:
                for dd in ds[:2]:
                    v=close_at(o,dd)
                    if v: cands.append({"table":"stock_daily_qfq","code":o,"date":dd,"field":"close","unit":"元","value":v})
        elif kind=='prem_peg':
            o=oc[0]; peo=cur.execute("SELECT pe_ttm FROM stock_daily_qfq WHERE code=? AND date=?",(o,d)).fetchone()
            if peo and peo[0] is not None and o in fin and fin[o][2] is not None:
                cands.append({"table":"stock_daily_qfq","code":o,"date":d,"field":"pe_ttm","unit":"倍","value":peo[0]})
                cands.append({"table":"fundamental_indicators","code":o,"date":"","field":"profit_growth","unit":"%","value":fin[o][2]})
            i2=next((i for i in med if i!=ind.get(code)),None)
            if i2: cands.append({"table":"derived","code":i2,"date":d,"field":"pe_ttm_median","unit":"倍","value":med[i2]})
        else:  # ret_diff
            o=oc[0]; ds=sorted({c['date'] for c in pos if c['field']=='close'})
            for dd in ds:
                v=close_at(o,dd)
                if v: cands.append({"table":"stock_daily_qfq","code":o,"date":dd,"field":"close","unit":"元","value":v})
        idx=list(range(len(cands))); rng.shuffle(idx); sh=[cands[i] for i in idx]
        for cid,c in enumerate(sh): c['cid']=cid
        t={"id":it['id'],"kind":kind,"code":code,"question":it['question'],"cands":sh,
           "gold_subject":code,"gold_op":kind,"gold_answer":it['gold']}
        ok,v=compute_subject(t,code,kind)
        if not ok or abs(float(v)-float(it['gold']))>1e-4:
            bad+=1
            if bad<=5: print('SELFCHECK_BAD',it['id'],v,it['gold'])
        tt={"id":t['id'],"type":"format","input":render_user_v4(t),"criteria":{},"skeleton_id":"sk_quote_v4","slots":{"kind":kind}}
        tt["_item"]=t; tt["_prompt"]=build_prompt(tt); tasks.append(tt)
    pathlib.Path(a.out).write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in tasks)+"\n",encoding='utf-8')
    print('tasks',len(tasks),'selfcheck_bad',bad)
    if a.corpus:
        OUT=pathlib.Path(a.corpus); OUT.mkdir(parents=True,exist_ok=True)
        tr=[];pr=[];ys=[]
        for t in tasks:
            it=t['_item']
            tt={"id":it['id'],"type":"format","input":render_user_v4(it),"criteria":{},"skeleton_id":"sk_quote_v4","slots":{"kind":it['kind']}}
            tr.append(tt); pr.append({"id":tt['id'],"prompt":build_prompt(tt)})
            ys.append({"id":tt['id'],"y_hard":json.dumps({"subject":it['code'],"op":it['gold_op']},ensure_ascii=False)})
        def dump(p,rows): p.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in rows),encoding='utf-8')
        dump(OUT/'tasks.jsonl',tr); dump(OUT/'train_prompts.jsonl',pr); dump(OUT/'y_hard.jsonl',ys)
        print('corpus',OUT,len(tr))
    con.close(); return 0
if __name__=='__main__': raise SystemExit(main())
