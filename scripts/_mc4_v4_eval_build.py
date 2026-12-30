# -*- coding: utf-8 -*-
"""把 battery 格式（id/kind/code/question/gold/sources）转成 v4 评测题（subject+op schema）。"""
from __future__ import annotations
import json, pathlib, random, sqlite3, sys
HERE=pathlib.Path('scripts').resolve(); REPO=HERE.parent
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(REPO/'evals'))
from run import build_prompt
from _mc4_quote_common import compute_subject, render_user_v4
DB=r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
UNIT={"close":"元","pe_ttm":"倍","pb":"倍","roe":"%","net_margin":"%","revenue_growth":"%",
      "profit_growth":"%","debt_to_asset":"%","pe_ttm_median":"倍"}
def row(s):
    f=s.get("field",""); return {"table":s.get("table",""),"code":s.get("code",""),"date":s.get("date",""),
        "field":f,"unit":UNIT.get(f,""),"value":s.get("value")}
def mk(rng,iid,kind,code,q,cands,op,ans):
    idx=list(range(len(cands))); rng.shuffle(idx); sh=[cands[i] for i in idx]
    for cid,c in enumerate(sh): c["cid"]=cid
    return {"id":iid,"kind":kind,"code":code,"question":q,"cands":sh,
            "gold_subject":code,"gold_op":op,"gold_answer":ans}
def main():
    ap=__import__('argparse').ArgumentParser()
    ap.add_argument('--battery',required=True); ap.add_argument('--out',required=True)
    ap.add_argument('--seed',type=int,default=20261231)
    a=ap.parse_args()
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor(); rng=random.Random(a.seed)
    items=[json.loads(l) for l in pathlib.Path(a.battery).read_text(encoding='utf-8').splitlines() if l.strip()]
    d=items[0].get('date')
    allc=[r[0] for r in cur.execute("SELECT code FROM stock_daily_qfq WHERE date=?",(d,))]
    ind=dict(cur.execute("SELECT code,industry_sw_l1 FROM stocks").fetchall())
    med={}
    for c in allc:
        i=ind.get(c); pe=cur.execute("SELECT pe_ttm FROM stock_daily_qfq WHERE code=? AND date=?",(c,d)).fetchone()
        if i and pe and pe[0] is not None: med.setdefault(i,[]).append(pe[0])
    med={i:sorted(v)[len(v)//2] for i,v in med.items() if len(v)>=5}
    fin={c:(r,n,g,t) for c,r,n,g,t in cur.execute(
        "SELECT code,roe_avg,net_margin,profit_growth,debt_to_asset FROM fundamental_indicators "
        "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)")}
    def close_at(c,dd):
        r=cur.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",(c,dd)).fetchone()
        return None if not r else r[0]
    def others(code,k=4):
        out=[]
        for c in allc:
            if c!=code: out.append(c)
            if len(out)>=k: break
        return out
    tasks=[]; bad=0
    for it in items:
        kind,code=it['kind'],it['code']; pos=[row(s) for s in it['sources']]; oc=others(code)
        if kind=='vol':
            cands=list(pos)+[{"table":"stock_daily_qfq","code":oc[0],"date":s["date"],"field":"close","unit":"元",
                              "value":close_at(oc[0],s["date"])} for s in pos[:3] if close_at(oc[0],s["date"])]
            op='vol'
        elif kind=='ret20':
            cands=list(pos)+[{"table":"stock_daily_qfq","code":oc[0],"date":s["date"],"field":"close","unit":"元",
                              "value":close_at(oc[0],s["date"])} for s in pos if close_at(oc[0],s["date"])]
            op='ret20'
        elif kind=='pe_premium':
            cands=list(pos)
            peo=cur.execute("SELECT pe_ttm FROM stock_daily_qfq WHERE code=? AND date=?",(oc[0],d)).fetchone()
            if peo and peo[0] is not None:
                cands.append({"table":"stock_daily_qfq","code":oc[0],"date":d,"field":"pe_ttm","unit":"倍","value":peo[0]})
            for i2,m in med.items():
                if i2!=pos[1]["code"]:
                    cands.append({"table":"derived","code":i2,"date":d,"field":"pe_ttm_median","unit":"倍","value":m}); break
            op='pe_premium'
        elif kind=='peg':
            cands=list(pos)
            if oc[0] in fin and fin[oc[0]][2] is not None:
                peo=cur.execute("SELECT pe_ttm FROM stock_daily_qfq WHERE code=? AND date=?",(oc[0],d)).fetchone()
                if peo and peo[0] is not None:
                    cands+= [{"table":"stock_daily_qfq","code":oc[0],"date":d,"field":"pe_ttm","unit":"倍","value":peo[0]},
                             {"table":"fundamental_indicators","code":oc[0],"date":"","field":"profit_growth","unit":"%","value":fin[oc[0]][2]}]
            op='peg'
        else:
            cands=list(pos)
            if oc[0] in fin and None not in fin[oc[0]]:
                for f,vi in (("roe",0),("net_margin",1),("debt_to_asset",3)):
                    cands.append({"table":"fundamental_indicators","code":oc[0],"date":"","field":f,"unit":"%","value":fin[oc[0]][vi]})
            op='dupont_turn'
        t=mk(rng,it['id'],kind,code,it['question'],cands,op,it['gold'])
        ok,v=compute_subject(t,code,op)
        if not ok or round(float(v),2)!=round(float(it['gold']),2):
            bad+=1
            if bad<=5: print('SELFCHECK_BAD',it['id'],v,it['gold'])
        tt={"id":t['id'],"type":"format","input":render_user_v4(t),"criteria":{},
            "skeleton_id":"sk_quote_v4","slots":{"kind":kind}}
        tt["_item"]=t; tt["_prompt"]=build_prompt(tt); tasks.append(tt)
    pathlib.Path(a.out).write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in tasks)+"\n",encoding='utf-8')
    print('tasks',len(tasks),'selfcheck_bad',bad)
    con.close(); return 0
if __name__=='__main__': raise SystemExit(main())
