# -*- coding: utf-8 -*-
"""算子名消歧 + read 单位归一（顾问 Q1/Q3 规则层，离线套在已存输出上验证）。"""
from __future__ import annotations
import json,re,pathlib,sys
sys.path.insert(0,'scripts')
from _mc4_quote_common import compute_subject
TMP=pathlib.Path('logs/tmp/_mc4')
READ_UNIT=re.compile(r"[%％]|（%）|\(%\)|单位[:：]%$|百分比$")
SYN={"净资产收益率":"roe","销售净利率":"net_margin","净利率":"net_margin","资产负债率":"debt_to_asset",
     "营收同比":"revenue_growth","净利同比":"profit_growth","市盈率":"pe_ttm","市净率":"pb","收盘价":"close"}
def canon_read(op):
    if not op.startswith("read:"): return op
    f=op.split(":",1)[1].strip()
    f=READ_UNIT.sub("",f).strip()
    return "read:"+SYN.get(f,f)
def disambig(q,op):
    o=op
    if "相对变化" in q or "同比变动率" in q:
        o="rel_change"
    elif "收益率" in q and "之差" in q:
        o="ret_diff"
    elif "收益率" in q and "波动率" in q and ("减去" in q or "−" in q or "-" in q):
        o="ret_minus_vol"
    elif ("净利率" in q or "ROE" in q) and ("两者之差" in q or "之差" in q):
        o="diff"
    elif "ROE/负债率" in q or ("ROE" in q and "负债率" in q and "比值" in q):
        o="ratio:roe,debt_to_asset"
    elif ("PB" in q and "PE" in q and ("比值" in q or "比PE" in q)) and "溢价" not in q:
        o="ratio:pb,pe_ttm"
    elif "PEG" in q and "溢价" in q and ("除以" in q or "÷" in q):
        o="prem_peg"
    elif "PEG" in q and "溢价" not in q:
        o="peg"
    elif "收益" in q and "波动率" in q and ("之比" in q):
        o="rv_ratio"
    return canon_read(o)
def apply(rows,out):
    n=S=E=0; changed=0; regress=0
    recs=[]
    for r in rows:
        it=r['_item']; q=it['question']
        op0=r['op']; op=disambig(q,op0); subj=r['subject']
        if op!=op0: changed+=1
        s_ok=(subj==it.get("gold_subject") and op==it["gold_op"])
        if it["gold_op"]=="abstain": fin=(subj=="" and op=="abstain")
        else:
            okc,val=compute_subject(it,subj,op)
            fin=bool(okc and round(float(val),2)==round(float(it["gold_answer"]),2))
        n+=1; S+=int(s_ok); E+=int(fin)
        if op0==it["gold_op"] and op!=op0: regress+=1   # 原本就对的被改坏
        recs.append({"face":r['face'],"id":it['id'],"op0":op0,"op":op,"s":s_ok,"fin":fin})
    (TMP/out).write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in recs)+"\n",encoding='utf-8')
    return n,S,E,changed,regress
def main():
    for face,path in (("A","_v8r_multiface.jsonl"),("B","_v8r_multiface.jsonl"),("C","_v8r_multiface.jsonl"),("D","_v8r_multiface.jsonl")):
        pass
    tasks={}
    for f in ("_faceA_code_tasks.jsonl","_dev40_tasks_v4.jsonl","_ood_dev200_tasks.jsonl","_faceD_tasks.jsonl"):
        for t in (TMP/f).read_text(encoding='utf-8').splitlines():
            if t.strip():
                x=json.loads(t); tasks[x['_item']['id']]=x
    rows=[json.loads(l) for l in (TMP/'_v8r_multiface.jsonl').read_text(encoding='utf-8').splitlines()]
    for face in ('A','B','C','D'):
        sub=[dict(r,_item=tasks[r['id']]['_item']) for r in rows if r['face']==face]
        n,S,E,ch,reg=apply(sub,f"_guard_{face}.jsonl")
        print(f"{face}: n={n} S={S/n:.3f} E={E/n:.3f} changed={ch} regress_from_correct={reg}")
    return 0
if __name__=='__main__': raise SystemExit(main())
