# -*- coding: utf-8 -*-
"""open-book 盲测题面（用户 2026-12-15 确认：评测 prompt 附 PIT 数据包）。
在 `_v2_blind_prompts.jsonl` 每个题面后追加同一 PIT 块（pit_pack(code,date)，≤date）：
- 输出 `_v2_blind_prompts_ob.jsonl`（同 id；单独文件）+ `_v2_blind_manifest_ob.json`（protocol=open-book，hash）
- 不改已冻结的 closed-book 盲测 manifest（另立版本）
"""
from __future__ import annotations
import hashlib,json,pathlib,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
TMP=pathlib.Path('logs/tmp/_mc4')
NOTE=lambda d: f"\n\n【PIT 数据包（截至 {d}，open-book 协议）——只能使用本包内 data_date≤{d} 的数字；包内没有的写 unknown；不得用记忆中 {d} 之后的信息】\n"

def main():
    import _mc4_select_teacher_rich as R
    src=TMP/'_v2_blind_prompts.jsonl'
    items=[json.loads(l) for l in src.read_text(encoding='utf-8').splitlines() if l.strip()]
    out=[]; packs={}
    for it in items:
        code=it.get('stock'); d=it.get('date')
        pack=R.pit_pack(code,d)
        p=it['prompt']+NOTE(d)+pack
        rec=dict(it); rec['prompt']=p; rec['protocol']='open-book'; rec['pit_pack_sha1']=hashlib.sha1(pack.encode('utf-8')).hexdigest()[:16]
        out.append(rec); packs[it['id']]=rec['pit_pack_sha1']
    op=TMP/'_v2_blind_prompts_ob.jsonl'
    with open(op,'w',encoding='utf-8') as f:
        for r in out: f.write(json.dumps(r,ensure_ascii=False)+"\n")
    man={"ts":time.strftime('%Y-%m-%dT%H:%M:%S'),"protocol":"open-book","n":len(out),"src":str(src),
         "sealed":True,"pit_pack_template_note":NOTE('{date}'),
         "pit_pack_sha1":packs,
         "prompt_sha1":{r['id']:hashlib.sha1(r['prompt'].encode('utf-8')).hexdigest()[:16] for r in out},
         "file_sha1":hashlib.sha1(op.read_bytes()).hexdigest()[:16]}
    (TMP/'_v2_blind_manifest_ob.json').write_text(json.dumps(man,ensure_ascii=False,indent=1),encoding='utf-8')
    print('BLIND_OB_BUILT',len(out),'file_sha',man['file_sha1'])
    return 0
if __name__=='__main__': raise SystemExit(main())
