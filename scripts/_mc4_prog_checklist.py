# -*- coding: utf-8 -*-
"""开训前「前错清单」逐条打钩（⛔ 任一不过即冻结；⛔ 不许「平均尚可」放行）。
用法：--seeds <训练种子 jsonl> --eval <评测集 jsonl> --gate <五关结果 jsonl>
"""
from __future__ import annotations
import argparse,json,pathlib,re,sys,collections
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_quote_common import compute_subject
from _mc4_prog_gate import ast_fp
def ngrams(s,n=5):
    s=re.sub(r"\s+","",s or "")
    return {s[i:i+n] for i in range(max(0,len(s)-n+1))}
def jac(a,b):
    if not a or not b: return 0.0
    return len(a&b)/len(a|b)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--seeds',default='logs/tmp/_mc4/_prog30_seeds.jsonl')
    ap.add_argument('--eval',default='logs/tmp/_mc4/_progeval100.jsonl')
    ap.add_argument('--gate',default='logs/tmp/_mc4/_prog30_gate.jsonl')
    a=ap.parse_args()
    seeds=[json.loads(l) for l in pathlib.Path(a.seeds).read_text(encoding='utf-8').splitlines() if l.strip()]
    evals=[json.loads(l) for l in pathlib.Path(a.eval).read_text(encoding='utf-8').splitlines() if l.strip()]
    gate=[json.loads(l) for l in pathlib.Path(a.gate).read_text(encoding='utf-8').splitlines() if l.strip()]
    res={}
    # 1. 暴露=0：按【行三元组】判泄漏（题面 n-gram 会被同模板占满，实测 max 0.912 是不同股票 ⇒ 不作闸，只报）
    def rowset(rows): return {(str(r.get('code')),str(r.get('date') or ''),str(r.get('field')),str(r.get('value'))) for r in rows}
    rs=[rowset(x['sources']) for x in seeds]
    mx=0.0; pair=None
    for e in evals:
        er=rowset(e['sources'])
        for i,tr in enumerate(rs):
            if not er: continue
            f=len(er&tr)/len(er)
            if f>mx: mx=f; pair=(e['id'],seeds[i]['id'])
    res['exposure_rows']={"value":round(mx,4),"pair":pair,"pass":mx==0.0}
    qmx=0.0
    for e in evals:
        eg=ngrams(e['question'])
        for sd in seeds:
            qmx=max(qmx,jac(eg,ngrams(sd['question'])))
    res['question_ngram_diag']={"value":round(qmx,4),"pass":True,
        "note":"同模板题面必然高（实测不同股票 0.912）⇒ 只作诊断，不作泄漏判据"}
    # 2. 代码/日期重叠
    sc={str(s['code']) for s in seeds}; ec={str(e['code']) for e in evals}
    res['code_overlap']={"value":len(sc&ec),"pass":len(sc&ec)==0}
    sd={s.get('date') for s in seeds}; ed={e.get('date') for e in evals}
    res['date_overlap']={"value":sorted(sd&ed),"pass":len(sd&ed)==0}
    # 3. 金标复算（评测集三条面都复算）
    bad=[]
    for e in evals:
        ok,ref=compute_subject(dict(e,cands=e['sources']),e['code'],e['kind'])
        if not ok or abs(float(ref)-float(e['gold']))>max(0.011,1e-4*abs(float(e['gold']))): bad.append(e['id']+':clean')
        for face,rows,gold in (('rebind',e['rows_rebind'],e['gold_rebind']),('corrupt',e['rows_corrupt'],e['gold_corrupt']),('date',e['rows_date'],e['gold_date'])):
            subj=e['code']
            if face=='rebind':  # 代码已改名 ⇒ 主体=改名后的代码
                subj=next((str(r['code']) for r in rows if len(str(r.get('code')))==6 and str(r.get('code')).isdigit() and str(r.get('code'))!=str(e['code'])),e['code'])
            ok2,ref2=compute_subject(dict(e,cands=rows),subj,e['kind'])
            if not ok2 or ref2 is None or abs(float(ref2)-float(gold))>max(0.011,1e-4*abs(float(gold))): bad.append(e['id']+':'+face)
    res['gold_recompute']={"value":len(bad),"examples":bad[:5],"pass":len(bad)==0}
    # 4. 五关：剩余率 + 每族
    n=len(gate); p=sum(1 for g in gate if g.get('pass'))
    byk=collections.Counter((g['kind'],bool(g['pass'])) for g in gate)
    res['gate_pass']={"value":f"{p}/{n}","rate":round(p/max(1,n),3),
        "by_kind":{f"{k}:{pp}":c for (k,pp),c in byk.items()},"pass":p>=0.8*n}
    # 5. 模板簇（G4 诊断：同 AST 跨条）
    fps=collections.Counter(ast_fp(g['prog']) for g in gate if g.get('pass') and g.get('prog'))
    res['ast_clusters']={"value":sorted(fps.values(),reverse=True),"n_clusters":len(fps),"pass":True,
                         "note":"跨题同 AST = 同一通用算法（5 族应各 1 簇）；v9 的病是写死代码，不是同 AST"}
    # 6. A/B 程序长度（目标长度差 —— 这是干预本身，记录不判）
    ga=[g for g in gate if g.get('pass')]
    res['note']={"B_program_source":"_distill_verified.jsonl（旧程序），同种子配对；prompt 逐字相同由 _mc4_prog_corpus 自证"}
    allpass=all(v.get('pass') for k,v in res.items() if isinstance(v,dict) and 'pass' in v)
    print(json.dumps(res,ensure_ascii=False,indent=1))
    print("CHECKLIST",("PASS" if allpass else "FAIL"))
    return 0 if allpass else 1
if __name__=='__main__': raise SystemExit(main())
