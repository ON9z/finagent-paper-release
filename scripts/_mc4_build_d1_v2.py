# -*- coding: utf-8 -*-
"""D1 语料构建 v2（计划 v64 / 框架 v1.3）：
- 合并多个 cleaned 源（i问财 + DeepSeek），只取 pool=sft、date split=train、非盲测 id（blind）
- open-book 协议：prompt 无 PIT 包时按 prompt 中个股代码追加 PIT 包（pit_pack，≤date）；无代码跳过
- 只做 step 级维度 JSON 块 + weights/prior 对（⛔ 压缩式摘要；短完整原链候选后续）
- 长度硬闸：prompt+target+system ≤ seq（不左截题面）；丢弃按桶
- 输出 raw.jsonl / BUILD_STATS.json / `_v2_d1_manifest.json`
用法：python -X utf8 scripts/_mc4_build_d1_v2.py --out logs/tmp/_mc4/v2_d1_raw --seq 1792
"""
from __future__ import annotations
import argparse,hashlib,json,pathlib,re,sys,time
from collections import Counter
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
TMP=pathlib.Path('logs/tmp/_mc4')
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYS="你是金融分析助手。按用户要求输出。"
PIT_NOTE=lambda d: f"\n\n【PIT 数据包（截至 {d}，open-book 协议）——只能使用本包内 data_date≤{d} 的数字；包内没有的写 unknown；不得用记忆中 {d} 之后的信息】\n"

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',default=str(TMP/'v2_d1_raw')); ap.add_argument('--seq',type=int,default=1792)
    ap.add_argument('--sources',default=str(TMP/'_v2_teacher_clean.jsonl')+','+str(TMP/'_ds_teacher_clean.jsonl'))
    ap.add_argument('--split-manifest',default=str(TMP/'_v2_split_manifest_v2.json'))
    ap.add_argument('--max-date',default='2024-06-30',help='阶段一训练只取 date<=该值（Qwen cutoff≈2024-06-30，未核官方）')
    ap.add_argument('--dry-run',action='store_true',help='只统计/打印（不写 raw.jsonl / manifest）')
    ap.add_argument('--raw-only',action='store_true',help='只取 raw_v1 提示(不复权 raw / 无前复权) 排除 legacy_qfq')
    ap.add_argument('--manifest',default=str(TMP/'_v2_d1_manifest.json'))
    a=ap.parse_args()
    from _mc4_select_teacher_rich import DIMS,pit_pack
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(SNAP)
    def nt(s): return len(tok(s,add_special_tokens=False).input_ids)
    split_by_id={}; split_reason={}
    split_p=pathlib.Path(a.split_manifest)
    split_sha=''
    if split_p.exists():
        split_sha=hashlib.sha256(split_p.read_bytes()).hexdigest()[:16]
        mrec=json.loads(split_p.read_text(encoding='utf-8')).get('records',{})
        for iid,x in mrec.items():
            split_by_id[iid]=x.get('split'); split_reason[iid]=x.get('split_reason')
    else:
        raise SystemExit(f'⛔ 缺少 split manifest v2: {a.split_manifest}（未知日期必须 quarantine，⛔ 不回退默认 train）')
    rows=[]; stats={'sources':[],'split_manifest_sha':split_sha,'skipped_no_code':0,'skipped_split':0,'skipped_quarantine':0,
                    'skipped_unassigned':0,'skipped_context_dirty':0,'skipped_kind':0,'skipped_blind':0,'skipped_pool':0,'dropped_oversize':0}
    for src in a.sources.split(','):
        p=pathlib.Path(src)
        if not p.exists(): continue
        stats['sources'].append({'path':str(p),'sha':hashlib.sha256(p.read_bytes()).hexdigest()[:16]})
        for l in p.read_text(encoding='utf-8').splitlines():
            if not l.strip(): continue
            r=json.loads(l); iid=str(r.get('id') or '')
            if r.get('context_dirty') or iid.startswith(('w2_','w2r_')):
                stats['skipped_context_dirty']+=1; continue
            if r.get('teacher')=='iw' and r.get('mode')=='fast':
                stats['skipped_quarantine']+=1; continue
            if r.get('kind')!='memo': stats['skipped_kind']+=1; continue
            if 'blind' in iid: stats['skipped_blind']+=1; continue
            if r.get('pool')!='sft': stats['skipped_pool']+=1; continue
            if iid not in split_by_id:
                stats['skipped_unassigned']+=1; continue   # ⛔ 未知日期/未分配一律跳过，绝不默认 train
            sp=split_by_id.get(iid)
            if sp=='quarantine': stats['skipped_quarantine']+=1; continue
            if sp!='train': stats['skipped_split']+=1; continue
            if (r.get('date') or '')>a.max_date: stats['skipped_post_cutoff']=stats.get('skipped_post_cutoff',0)+1; continue
            j=r.get('clean')
            if not isinstance(j,dict): continue
            prompt=r.get('prompt') or ''
            if '【PIT 数据包' not in prompt:
                m=re.search(r'[（(]\s*(\d{6})\s*[）)]',prompt)
                if not m: stats['skipped_no_code']+=1; continue
                pack=pit_pack(m.group(1),r.get('date'))
                prompt=prompt+PIT_NOTE(r.get('date'))+pack
            _pv = ('legacy_qfq' if ('前复权' in prompt and '不复权 raw' not in prompt) else 'raw_v1')
            if a.raw_only and _pv != 'raw_v1':
                stats['skipped_legacy_qfq']=stats.get('skipped_legacy_qfq',0)+1; continue
            rows.append((r,j,prompt,_pv))
    out=pathlib.Path(a.out); out.mkdir(parents=True,exist_ok=True)
    samples=[]; dbd=Counter(); dist=Counter()
    for r,j,prompt,_pv in rows:
        rid=r['id']; dist['records_'+str(r.get('horizon'))]+=1
        for d in DIMS:
            if d not in j.get('dims',{}): continue
            p=prompt+f"\n\n【只输出 dims 中「{d}」这一项的 JSON 对象，不要其它文字】"
            t=json.dumps(j['dims'][d],ensure_ascii=False)
            lt=nt(p)+nt(t)+nt(SYS)+20
            if lt>a.seq: stats['dropped_oversize']+=1; dbd[f'dim_h{r.get("horizon")}']+=1; continue
            samples.append({"id":f"{rid}__dim__{d}","task_type":"schema_dim_block","system":SYS,"prompt":p,"target":t,"record":rid,"horizon":r.get('horizon'),"date":r.get('date'),"source":'ds' if rid.startswith('ds_') else 'iw',"pit_version":_pv})
            dbd['dim_ok']+=1
        if isinstance(j.get('weights'),dict) and isinstance(j.get('prior_weight'),dict):
            p=prompt+"\n\n【只输出 weights 与 prior_weight 两个对象（JSON）：{\"weights\":...,\"prior_weight\":...}】"
            t=json.dumps({"weights":j['weights'],"prior_weight":j['prior_weight']},ensure_ascii=False)
            lt=nt(p)+nt(t)+nt(SYS)+20
            if lt>a.seq: stats['dropped_oversize']+=1; dbd[f'w_h{r.get("horizon")}']+=1
            else:
                samples.append({"id":f"{rid}__weights","task_type":"weights_pair","system":SYS,"prompt":p,"target":t,"record":rid,"horizon":r.get('horizon'),"date":r.get('date'),"source":'ds' if rid.startswith('ds_') else 'iw',"pit_version":_pv})
                dbd['w_ok']+=1
    task_types=dict(Counter(x.get('task_type') for x in samples))
    stats.update({'records_used':len(rows),'valid_independent_records':len({r['id'] for r,_,_,_pv in rows}),
                  'pit_version_counts':dict(Counter(x[3] for x in rows)),
                  'task_type_counts':task_types,
                  'total_samples':len(samples),'seq':a.seq,'dropped_by_bucket':dict(dbd),'dist_by_horizon':dict(dist),
                  'n_train':len(samples),'ts':time.strftime('%Y-%m-%dT%H:%M:%S'),'rule_version':'d1_build_v2.2_20261216_v2split_maxdate_'+a.max_date})
    if a.dry_run:
        print('D1_V2_DRYRUN',json.dumps({k:stats.get(k) for k in ('split_manifest_sha','records_used','valid_independent_records','task_type_counts','total_samples','dropped_oversize','skipped_no_code','skipped_split','skipped_quarantine','skipped_unassigned','skipped_context_dirty','skipped_kind','skipped_blind','skipped_pool','skipped_post_cutoff','dropped_by_bucket','dist_by_horizon')},ensure_ascii=False))
        return 0
    (out/'raw.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in samples)+"\n",encoding='utf-8')
    (out/'BUILD_STATS.json').write_text(json.dumps(stats,ensure_ascii=False,indent=1),encoding='utf-8')
    man={"ts":stats['ts'],"src_sources":stats['sources'],"out":str(out),"seq":a.seq,"system":SYS,
         "system_sha1":hashlib.sha1(SYS.encode('utf-8')).hexdigest()[:12],"raw_sha256":hashlib.sha256((out/'raw.jsonl').read_bytes()).hexdigest()[:16],
         "stats":stats,"records_used":[r['id'] for r,_,_,_pv in rows],"rule_version":"d1_build_v2.3_20261216_pitversion"}
    pathlib.Path(a.manifest).write_text(json.dumps(man,ensure_ascii=False,indent=1),encoding='utf-8')
    print('D1_V2_BUILD',json.dumps({k:stats.get(k) for k in ('split_manifest_sha','records_used','valid_independent_records','task_type_counts','total_samples','dropped_oversize','skipped_no_code','skipped_split','skipped_quarantine','skipped_unassigned','skipped_context_dirty','skipped_kind','skipped_blind','skipped_pool','skipped_post_cutoff','dropped_by_bucket','dist_by_horizon')},ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
