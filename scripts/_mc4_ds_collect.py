# -*- coding: utf-8 -*-
"""DeepSeek 老师 PIT 采集（计划 v58 S1；18:00 静默时段后跑）：
- 单股题面（pro_json Call1 / pro_cot Call2）+ PIT 数据包（pit_pack 严格 ≤ date）⇒ 干净证据日期 + reasoning_content 全存
- 训练题：8 持有期（与 batch2 同日/同股）；盲测题：4 新股票新日期 × (pro_json, pro_cot)
- 输出 `_rich_teacher_ds_v2.jsonl`（与 i问财 raw 分开，带 provenance）
用法：
  python -X utf8 scripts/_mc4_ds_collect.py --dry-run
  python -X utf8 scripts/_mc4_ds_collect.py --wait-until 18:00 --out logs/tmp/_mc4/_rich_teacher_ds_v2.jsonl
"""
from __future__ import annotations
import argparse,json,pathlib,sys,time,datetime
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
TMP=pathlib.Path('logs/tmp/_mc4'); OUT=TMP/'_rich_teacher_ds_v2.jsonl'
BLIND=TMP/'_v2_blind_prompts.jsonl'

def build_tasks():
    import _mc4_select_teacher_rich as R
    import sqlite3
    con=sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro",uri=True)
    dates=["2023-03-15","2023-08-15","2023-11-15","2024-01-15","2024-04-15","2025-03-17","2025-07-15","2025-11-14"]
    horizons=[1,5,10,20,30,60,120,240]
    stocks=['600519','000001','300750','002594','601318','000333','600036','600900']
    def nm(c): return (con.execute("SELECT name FROM stocks WHERE code=?",(c,)).fetchone() or (c,))[0]
    tasks=[]
    PIT_NOTE=lambda d: f"\n\n【PIT 数据包（截至 {d}）——只能使用本包内 data_date≤{d} 的数字；不得使用你记忆中 {d} 之后的信息（未来财报/行情/研报/公告）；包内没有的写 unknown】\n"
    for i,h in enumerate(horizons):
        d=dates[i]; c=stocks[i]; n=nm(c); pack=R.pit_pack(c,d)
        tasks.append({"id":f"ds_v2_pro_json_{h}","kind":"memo","horizon":h,"date":d,"stock":c,
                      "prompt":R.prompt_pro_json(d,h,scope=f"{n}（{c}）")+PIT_NOTE(d)+pack})
        tasks.append({"id":f"ds_v2_pro_cot_{h}","kind":"cot","horizon":h,"date":d,"stock":c,
                      "prompt":R.prompt_pro_cot(d,h,scope=f"{n}（{c}）")+PIT_NOTE(d)+pack})
    if BLIND.exists():
        for l in BLIND.read_text(encoding='utf-8').splitlines():
            if not l.strip(): continue
            it=json.loads(l)
            if it['id'].startswith('blind_pro_json_'):
                c=it['stock']; d=it['date']; n=it['name']; pack=R.pit_pack(c,d)
                tasks.append({"id":"ds_"+it['id'],"kind":"memo","horizon":it.get('horizon',20),"date":d,"stock":c,
                              "prompt":R.prompt_pro_json(d,it.get('horizon',20),scope=f"{n}（{c}）")+PIT_NOTE(d)+pack})
                tasks.append({"id":"ds_"+it['id'].replace('pro_json','pro_cot'),"kind":"cot","horizon":it.get('horizon',20),"date":d,"stock":c,
                              "prompt":R.prompt_pro_cot(d,it.get('horizon',20),scope=f"{n}（{c}）")+PIT_NOTE(d)+pack})
    return tasks

def build_expand_tasks(n_pairs=10, tag='dsx', date_start='2023-01-01', date_end='2024-06-30'):
    """v1.5：在 <=2024-06-30 内扩采 DeepSeek open-book memo+cot（独立 question-date；非 blind；跳过已有 date+stock 与已有 id）。"""
    import _mc4_select_teacher_rich as R
    import sqlite3
    con=sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro",uri=True)
    stocks=['600519','000001','300750','002594','601318','000333','600036','600900','000858','601899']
    def nm(c): return (con.execute("SELECT name FROM stocks WHERE code=?",(c,)).fetchone() or (c,))[0]
    # existing (date,stock) pairs from teacher raws + blind prompts
    used_pairs=set(); existing_ids=set()
    for fn in ('_rich_teacher_ds_v2.jsonl','_rich_teacher_out_v2.jsonl','_v2_blind_prompts.jsonl','_v2_blind_prompts_ob.jsonl'):
        p=TMP/fn
        if not p.exists(): continue
        for l in p.read_text(encoding='utf-8').splitlines():
            if not l.strip(): continue
            r=json.loads(l); existing_ids.add(r.get('id'))
            d=r.get('date'); c=r.get('stock')
            if d and c: used_pairs.add((d,c))
    all_dates=[r[0] for r in con.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date>=? AND date<=? ORDER BY date",(date_start,date_end)).fetchall()]
    # spread: take every step-th trading date (aim enough)
    step=max(1,len(all_dates)//max(1,n_pairs*2))
    cand_dates=all_dates[::step]
    PIT_NOTE=lambda d: f"\n\n【PIT 数据包（截至 {d}，open-book 协议）——只能使用本包内 data_date≤{d} 的数字；包内没有的写 unknown；不得用记忆中 {d} 之后的信息】\n"
    tasks=[]; made=0
    for i,d in enumerate(cand_dates):
        if made>=n_pairs: break
        for j in range(len(stocks)):
            if made>=n_pairs: break
            c=stocks[(i+j)%len(stocks)]
            if (d,c) in used_pairs: continue
            rr=con.execute("SELECT date FROM stock_daily_qfq WHERE code=? AND date<=? ORDER BY date DESC LIMIT 1",(c,d)).fetchone()
            if not rr or rr[0]!=d: continue
            used_pairs.add((d,c)); made+=1
            name=nm(c); pack=R.pit_pack(c,d); hd=20
            iid=f"{tag}_{c}_{d}"
            if iid+'_json' not in existing_ids:
                tasks.append({"id":iid+"_json","kind":"memo","horizon":hd,"date":d,"stock":c,
                              "prompt":R.prompt_pro_json(d,hd,scope=f"{name}（{c}）")+PIT_NOTE(d)+pack})
            if iid+'_cot' not in existing_ids:
                tasks.append({"id":iid+"_cot","kind":"cot","horizon":hd,"date":d,"stock":c,
                              "prompt":R.prompt_pro_cot(d,hd,scope=f"{name}（{c}）")+PIT_NOTE(d)+pack})
    return tasks

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--dry-run',action='store_true'); ap.add_argument('--limit',type=int,default=0)
    ap.add_argument('--out',default=str(OUT)); ap.add_argument('--wait-until',default=''); ap.add_argument('--max-tokens',type=int,default=16384)
    ap.add_argument('--expand',action='store_true',help='在<=2024-06-30扩采独立question-date memo+cot（dsx_*）')
    ap.add_argument('--expand-n',type=int,default=10); ap.add_argument('--expand-tag',default='dsx')
    a=ap.parse_args()
    if a.wait_until:
        hh,mm=[int(x) for x in a.wait_until.split(':')[:2]]
        now=datetime.datetime.now(); target=now.replace(hour=hh,minute=mm,second=5,microsecond=0)
        if target>now:
            print(f"WAIT_UNTIL {target.isoformat()} (now {now.strftime('%H:%M:%S')})",flush=True)
            time.sleep((target-now).total_seconds())
    import _mc4_select_teacher_rich as R
    tasks=build_expand_tasks(n_pairs=a.expand_n, tag=a.expand_tag) if a.expand else build_tasks()
    if a.limit: tasks=tasks[:a.limit]
    outp=pathlib.Path(a.out)
    done=set()
    if outp.exists():
        for l in outp.read_text(encoding='utf-8').splitlines():
            if l.strip():
                try:
                    r=json.loads(l)
                    if r.get('err') is None and r.get('ans'):
                        u=r.get('usage') or {}; ct=u.get('completion_tokens'); mt=int(r.get('max_tokens') or 0)
                        if not (mt>0 and ct is not None and ct>=mt): done.add(r['id'])
                except Exception: pass
    print('DS_TASKS',len(tasks),'done',len(done),flush=True)
    if a.dry_run:
        for t in tasks[:5]: print('DRY',t['id'],'prompt_len',len(t['prompt']))
        print('DRY_TOTAL',len(tasks)); return 0
    for t in tasks:
        if t['id'] in done: continue
        t0=time.time(); err=None
        _mt = 32768 if t.get('kind')=='cot' else a.max_tokens
        try:
            content,reason,usage=R.ds_call(t['prompt'],maxtok=_mt)
        except Exception as e:
            content,reason,usage,err='', '', None, f'{type(e).__name__}:{str(e)[:120]}'
        rec={"id":t['id'],"teacher":"ds","mode":"api","kind":t['kind'],"horizon":t['horizon'],"date":t['date'],"stock":t['stock'],"max_tokens":_mt,
             "prompt":t['prompt'],"ans":content,"reasoning_content":reason,"usage":usage,"err":err,
             "audit":R.audit(content or '',t['date'],t['kind']),"secs":round(time.time()-t0,1),"ts":time.strftime('%Y-%m-%dT%H:%M:%S')}
        with outp.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
        print('DS',t['id'],'err',err,'len',len(content or ''),'reason_len',len(reason or ''),'json',rec['audit'].get('json_ok'),
              'wsum',rec['audit'].get('weights_sum'),'late',len(rec['audit'].get('late_dates') or []),flush=True)
    print('DS_DONE',flush=True)
    return 0
if __name__=='__main__': raise SystemExit(main())
