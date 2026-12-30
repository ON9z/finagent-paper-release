# -*- coding: utf-8 -*-
"""切分/去重清单（计划 v58 S2；顾问纠错：split-first，先按日期+股票分组、时间外推，再只清洗 train）。
输入：`_rich_teacher_out_v2.jsonl`（原始采集，只读）
输出：`_v2_split_manifest.json`
规则：
  - group = (date, stock)；stock=prompt 中的 6 位代码（（600519）），无则 "MARKET"
  - 按日期时间外推：dates 升序，train=除最后2个日期外的全部；dev=倒数第2个日期；test=最后1个日期
  - prompt_sha1 = 规范化题面（压缩空白）的 sha1；同 sha1 不得跨 split
  - 组内近重复：同一 group 两题 5-gram shingle Jaccard >= 0.8 → 同簇（cluster id），全簇同 split
  - 断言：组不跨 split；prompt_sha1 不跨 split；同题多老师同组（同 prompt 即同 group）
用法：
  python -X utf8 scripts/_mc4_split_manifest.py            # 跑并写 manifest
  python -X utf8 scripts/_mc4_split_manifest.py --selftest
"""
from __future__ import annotations
import argparse,hashlib,json,pathlib,re,sys,time
from collections import defaultdict
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
TMP=pathlib.Path('logs/tmp/_mc4'); SRC=TMP/'_rich_teacher_out_v2.jsonl'; OUT=TMP/'_v2_split_manifest.json'

def norm_prompt(p):
    return re.sub(r'\s+',' ',str(p or '')).strip()

def shingles(t,k=5):
    return frozenset(t[i:i+k] for i in range(max(0,len(t)-k+1)))

def jaccard(a,b):
    if not a or not b: return 0.0
    return len(a&b)/len(a|b)

def stock_of(prompt):
    m=re.search(r'[（(]\s*(\d{6})\s*[）)]',prompt or '')
    return m.group(1) if m else 'MARKET'

def build_manifest(records):
    # records: dict id -> {prompt,date,kind,horizon}
    dates=sorted({r.get('date') for r in records.values() if r.get('date')})
    if len(dates)>=5:
        split_by_date={d:('train' if d not in (dates[-2],dates[-1]) else ('dev' if d==dates[-2] else 'test')) for d in dates}
    elif len(dates)>=2:
        split_by_date={d:('train' if d!=dates[-1] else 'test') for d in dates}
    else:
        split_by_date={d:'train' for d in dates}
    recs={}
    for iid,r in records.items():
        p=norm_prompt(r.get('prompt'))
        sha=hashlib.sha1(p.encode('utf-8')).hexdigest()[:16]
        st=stock_of(p)
        g=f"{r.get('date')}|{st}"
        recs[iid]={"id":iid,"date":r.get('date'),"stock":st,"group":g,"kind":r.get('kind'),"horizon":r.get('horizon'),
                   "prompt_sha1":sha,"split":split_by_date.get(r.get('date'),'train')}
    # 组内近重复聚类
    bygroup=defaultdict(list)
    for iid,x in recs.items(): bygroup[x['group']].append(iid)
    clusters={}
    sh_cache={}
    for g,ids in bygroup.items():
        sh_cache[g]={i:shingles(norm_prompt(records[i].get('prompt'))) for i in ids}
        # union-find simple
        parent={i:i for i in ids}
        def find(a):
            while parent[a]!=a: parent[a]=parent[parent[a]]; a=parent[a]
            return a
        for a_i in range(len(ids)):
            for b_i in range(a_i+1,len(ids)):
                a,b=ids[a_i],ids[b_i]
                if jaccard(sh_cache[g][a],sh_cache[g][b])>=0.8:
                    ra,rb=find(a),find(b)
                    if ra!=rb: parent[rb]=ra
        for i in ids:
            recs[i]['cluster']=f"{g}#{find(i)[:10]}"
    # 断言
    gs=defaultdict(set)
    for i,x in recs.items(): gs[x['group']].add(x['split'])
    bad_groups=[g for g,s in gs.items() if len(s)>1]
    sh=defaultdict(set)
    for i,x in recs.items(): sh[x['prompt_sha1']].add(x['split'])
    bad_sha=[k for k,v in sh.items() if len(v)>1]
    # 跨 split 最大 Jaccard（诊断）
    max_cross=0.0
    idl=list(recs); shl={i:shingles(norm_prompt(records[i].get('prompt'))) for i in idl}
    for a_i in range(len(idl)):
        for b_i in range(a_i+1,len(idl)):
            a,b=idl[a_i],idl[b_i]
            if recs[a]['split']!=recs[b]['split']:
                j=jaccard(shl[a],shl[b])
                if j>max_cross: max_cross=j
    from collections import Counter
    summ={"n":len(recs),"split_counts":dict(Counter(x['split'] for x in recs.values())),
          "split_by_date":split_by_date,"groups":dict(Counter(f"{x['split']}" for x in recs.values())),
          "date_counts":dict(Counter(x['date'] for x in recs.values())),
          "bad_groups":bad_groups,"bad_prompt_sha":bad_sha,"max_cross_split_jaccard":round(max_cross,3),
          "assert_ok":(not bad_groups and not bad_sha)}
    return recs,summ

def selftest():
    recs=build_manifest({
        "a":{"prompt":"日期：2023-01-01。选股 A 股全市场","date":"2023-01-01","kind":"memo","horizon":1},
        "b":{"prompt":"日期：2023-01-01。选股 A 股全市场","date":"2023-01-01","kind":"memo","horizon":1},
        "c":{"prompt":"日期：2023-05-01。贵州茅台（600519）能不能买","date":"2023-05-01","kind":"memo","horizon":5},
        "d":{"prompt":"日期：2023-09-01。选股 A 股全市场","date":"2023-09-01","kind":"memo","horizon":20},
        "e":{"prompt":"日期：2023-12-01。选股 A 股全市场","date":"2023-12-01","kind":"memo","horizon":20},
        "f":{"prompt":"日期：2024-03-01。选股 A 股全市场","date":"2024-03-01","kind":"memo","horizon":60},
    })
    m,s=recs
    ok=(s['assert_ok'] and m['a']['split']=='train' and m['d']['split']=='train' and m['e']['split']=='dev' and m['f']['split']=='test'
        and m['a']['cluster']==m['b']['cluster'] and m['c']['stock']=='600519' and m['c']['group']=='2023-05-01|600519')
    print('SPLIT_SELFTEST','PASS' if ok else 'FAIL',json.dumps(s,ensure_ascii=False))
    return 0 if ok else 1

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--src',default=str(SRC)); ap.add_argument('--out',default=str(OUT))
    a=ap.parse_args()
    if a.selftest: return selftest()
    rows=[json.loads(l) for l in pathlib.Path(a.src).read_text(encoding='utf-8').splitlines() if l.strip()]
    seen={}
    for r in rows:
        if r.get('err') is None and r.get('ans'): seen[r['id']]=r
    recs,summ=build_manifest(seen)
    man={"ts":time.strftime('%Y-%m-%dT%H:%M:%S'),"src":str(a.src),"summary":summ,"records":recs}
    pathlib.Path(a.out).write_text(json.dumps(man,ensure_ascii=False,indent=1),encoding='utf-8')
    print('SPLIT_MANIFEST',json.dumps(summ,ensure_ascii=False))
    return 0 if summ['assert_ok'] else 2
if __name__=='__main__': raise SystemExit(main())
