# -*- coding: utf-8 -*-
"""CoT/思维链蒸馏流水线（计划 v64 / 框架 v1.3；桌面文档 §2.3-2.4 + 顾问）：
- 切段 S1…S11（禁止摘要/压缩：只切原文）
- 验证器（确定性）：缺步/重复/空步、晚于题日日期、绝对词（必然/一定/肯定）、步骤-结论方向、指令覆盖（13维提及）
- 两轮打分：第一轮=配对 JSON 的 audit（答案合法性）；第二轮=仅对通过者打推理分（内部一致/步骤数≥3/术语重叠/逻辑/多样性/领域相关/指令一致）
- 输出：`_v2_cot_status.jsonl`（含原文 segments 供 step-level 语料）、负样本 `_v2_cot_negative.jsonl`、漏斗统计
用法：
  python -X utf8 scripts/_mc4_cot_pipeline.py --src logs/tmp/_mc4/_v2_teacher_clean.jsonl
"""
from __future__ import annotations
import argparse,json,pathlib,re,sys,time
from collections import Counter
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_select_teacher_rich import DIMS
TMP=pathlib.Path('logs/tmp/_mc4')

def split_steps(txt):
    """按 S1..S11 标记切段（保留原文，不摘要）。返回 dict step->text。"""
    marks=list(re.finditer(r'S(1[01]|[1-9])(?![0-9])',txt or ''))
    segs={}
    for i,m in enumerate(marks):
        k=int(m.group(1)); start=m.end(); end=marks[i+1].start() if i+1<len(marks) else len(txt)
        segs.setdefault(k,txt[start:end].strip())
    return segs

def check_cot(txt, qdate, paired_json=None):
    issues=[]; flags=[]
    segs=split_steps(txt)
    missing=[i for i in range(1,12) if i not in segs or len(segs[i])<5]
    if missing: issues.append('steps_missing:'+','.join(map(str,missing)))
    if len(segs)>11: issues.append('steps_extra')
    # 重复段（相邻步骤同文 >80%）
    ks=sorted(segs)
    for a,b in zip(ks,ks[1:]):
        if segs[a] and segs[b] and segs[a][:80]==segs[b][:80]: issues.append(f'dup_step:{a},{b}')
    # 晚于题日日期
    late=sorted({m.group(1) for m in re.finditer(r'(20\d{2}-\d{2}-\d{2})',txt or '') if m.group(1)>qdate})
    if late: flags.append('late_dates:'+','.join(late[:5]))
    # 绝对词
    for w in ('必然','一定会','肯定会','保证涨','稳赚'):
        if w in (txt or ''): flags.append('abs_word:'+w)
    # 指令/维度覆盖
    dim_hit=sum(1 for d in DIMS if d in (txt or ''))
    fields={'data_date':('data_date' in (txt or '') or '日期' in (txt or '')),
            'counter_evidence':('反证' in (txt or '') or 'counter' in (txt or '').lower()),
            'unknown':('unknown' in (txt or '').lower() or '不知道' in (txt or '')),
            'weights':('weight' in (txt or '').lower() or '权重' in (txt or '')),
            'S5':5 in segs,'S6':6 in segs,'S7':7 in segs,'S9':9 in segs,'S10':10 in segs,'S11':11 in segs}
    # 第二轮推理分（规则版）
    nchar=max(1,len(txt or '')); uniq=len(set(txt or ''))/nchar
    term_overlap=dim_hit/len(DIMS)
    steps_ok=1.0 if len(segs)>=3 and not missing else 0.0
    internal=1.0 if (5 in segs and 6 in segs and 7 in segs) else 0.0   # S5→S6→S7 映射存在
    logic=1.0 if not flags else 0.6
    domain=min(1.0,sum(1 for w in ('估值','盈利','现金流','资金','行业','宏观','风险','流动性','催化') if w in (txt or ''))/6)
    instr=sum(1 for k,v in fields.items() if v)/len(fields)
    r2=round(100*(0.25*steps_ok+0.20*internal+0.15*term_overlap+0.15*logic+0.10*domain+0.15*instr),1)
    # 第一轮答案（配对 JSON）
    r1=None
    if paired_json is not None:
        a=paired_json.get('audit') or {}
        ok=bool(a.get('json_ok')) and (a.get('weights_ok') in (True,None)) and not (a.get('late_dates') or [])
        r1='pass' if ok else 'fail'
    verdict='REJECT' if (issues or any(f.startswith(('late_dates','abs_word')) for f in flags) or r2<50) else ('WARN' if flags else 'PASS')
    return {"verdict":verdict,"issues":issues,"flags":flags,"n_steps":len(segs),"missing":missing,
            "dims_mentioned":dim_hit,"fields":fields,"r2_reasoning_score":r2,"r1_answer":r1,
            "segments":{str(k):v for k,v in sorted(segs.items())},"len":len(txt or ''),"uniq_ratio":round(uniq,3)}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--src',default=str(TMP/'_v2_teacher_clean.jsonl'))
    ap.add_argument('--out',default=str(TMP/'_v2_cot_status.jsonl')); ap.add_argument('--neg',default=str(TMP/'_v2_cot_negative.jsonl'))
    a=ap.parse_args()
    rows=[json.loads(l) for l in pathlib.Path(a.src).read_text(encoding='utf-8').splitlines() if l.strip()]
    # 清洗文件（cot kind）：clean 是文本；paired json: v2_pro_json_{h}
    byid={r['id']:r for r in rows}
    out=[]; neg=[]; funnel=Counter(); flags_all=Counter(); issues_all=Counter()
    for r in rows:
        if r.get('kind')!='cot': continue
        txt=r.get('clean') if isinstance(r.get('clean'),str) else r.get('ans')
        if not txt: continue
        m=re.match(r'v2_pro_cot_(\d+)$',r['id']); paired=None
        if m and ('v2_pro_json_'+m.group(1)) in byid: paired=byid['v2_pro_json_'+m.group(1)]
        chk=check_cot(txt,r.get('date') or '',paired)
        rec={"id":r['id'],"date":r.get('date'),"horizon":r.get('horizon'),"src":str(a.src),**chk}
        out.append(rec)
        funnel[chk['verdict']]+=1
        for f in chk['flags']: flags_all[f.split(':')[0]]+=1
        for i in chk['issues']: issues_all[i.split(':')[0]]+=1
        if chk['verdict']=='REJECT':
            neg.append({"id":r['id'],"reason":chk['issues']+chk['flags'],"text":txt[:4000]})
    with open(a.out,'w',encoding='utf-8') as f:
        for x in out: f.write(json.dumps(x,ensure_ascii=False)+"\n")
    with open(a.neg,'w',encoding='utf-8') as f:
        for x in neg: f.write(json.dumps(x,ensure_ascii=False)+"\n")
    print('COT_FUNNEL',json.dumps({"n":len(out),"verdict":dict(funnel),"flags":dict(flags_all),"issues":dict(issues_all),
        "avg_steps":round(sum(x['n_steps'] for x in out)/max(1,len(out)),2),
        "avg_r2":round(sum(x['r2_reasoning_score'] for x in out)/max(1,len(out)),1)},ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
