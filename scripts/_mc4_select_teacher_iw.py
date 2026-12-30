# -*- coding: utf-8 -*-
"""选股面 i问财 老师基线（headed 浏览器 + Quill paste 事件；sel_00_0 已做，其余 49 题）。
账本：_iw_chat_quota_<date>.json（先记账后提交）；每答 JSON 数组 [{rank,code,name,reason}]；解析 code 顺序打分。"""
from __future__ import annotations
import json,pathlib,re,subprocess,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_select_common import build_user,score
B=r"C:/Users/<USER>/.claude/skills/gstack/browse/dist/browse"
TMP=pathlib.Path('logs/tmp/_mc4'); OUT=TMP/'_select_teacher_iw.jsonl'
def b(*a,timeout=40):
    try: return subprocess.run([B]+list(a),capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout).stdout
    except Exception: return ''
def ledger_add(q):
    day=time.strftime('%Y-%m-%d'); p=TMP/f'_iw_chat_quota_{day}.json'
    led=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {"date":day,"used":0,"limit":40,"queries":[]}
    led['used']=int(led.get('used',0))+1; led['limit']=max(200,int(led.get('limit',40)))
    led.setdefault('queries',[]).append({"q":q[:120]+'...[select50]',"mode":"chat_headed_paste","at":time.strftime('%Y-%m-%dT%H:%M:%S')})
    p.write_text(json.dumps(led,ensure_ascii=False,indent=1),encoding='utf-8')
def one(q, timeout=180):
    # 效率（用户 02:10 提醒：i问财快速推理思考仅 ~7 s）：先点「新对话」复用页面，没有才 goto
    clicked=b('js',"(()=>{const els=[...document.querySelectorAll('a,button,div,span')];const t=els.find(e=>/^(新对话|新建对话|开启新对话)$/.test((e.innerText||'').trim()));if(t){t.click();return 'newchat'}return 'none'})()").strip().splitlines()[-1]
    if 'newchat' not in clicked:
        b('goto','https://www.iwencai.com/chat',timeout=60); time.sleep(2.5)
    else:
        time.sleep(0.5)
    js=("(()=>{const ed=document.querySelector('.ql-editor'); if(!ed) return 'no-editor'; ed.focus();"
        "const t=JSON.parse(%s); const dt=new DataTransfer(); dt.setData('text/plain',t);"
        "const ev=new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}); ed.dispatchEvent(ev);"
        "return JSON.stringify({len:ed.innerText.length})})()") % json.dumps(json.dumps(q))
    r=b('js',js).strip().splitlines()[-1]
    time.sleep(0.5)
    ln=len(q)
    try: ln=json.loads(r).get('len',0)
    except Exception: ln=0
    if ln < 0.8*len(q):
        return None, f'insert_short:{ln}/{len(q)}'
    ledger_add(q)
    b('js',"(()=>{const x=document.querySelector('.chat-input-bottom-right-button.send-button'); if(x) x.click(); return 'x'})()")
    t0=time.time(); txt=''
    while time.time()-t0<timeout:
        time.sleep(1)
        j=b('js',"(()=>{const ms=[...document.querySelectorAll('.chat-response-message-container')];const last=ms[ms.length-1];if(!last)return JSON.stringify({n:0,done:false,last:''});const rts=[...last.querySelectorAll('.rich-text-container')].map(e=>(e.innerText||'').trim()).filter(Boolean);return JSON.stringify({n:rts.length,done:((document.body.innerText||'').includes('模型答案生成完成')||!!last.querySelector('.message-actions-container')),last:rts.join('\\n').slice(0,4000)})})()").strip().splitlines()
        try: d=json.loads(j[-1])
        except Exception: d={}
        if d.get('n') and d.get('done'):
            txt=d.get('last',''); break
    return txt, None
def picks_from(txt, pool):
    cs=re.findall(r'"code"\s*:\s*"(\d{6})"',txt)
    out=[]; [out.append(c) for c in cs if c in pool and c not in out]
    return out[:5]
def main():
    ap_limit=None
    items=[json.loads(l) for l in (TMP/'_select50.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    done=set()
    if OUT.exists():
        for l in OUT.read_text(encoding='utf-8').splitlines():
            try: done.add(json.loads(l)['id'])
            except Exception: pass
    # 把探针结果并入
    probe=TMP/'_select_iw_probe.json'
    if probe.exists() and 'sel_00_0' not in done:
        pr=json.loads(probe.read_text(encoding='utf-8'))
        it0=items[0]
        with OUT.open('a',encoding='utf-8') as f:
            f.write(json.dumps({"id":it0['id'],"date":it0['date'],"picks":pr.get('picks'),"ans_len":len(pr.get('ans','')),
                "score":pr.get('score'),"raw":(pr.get('ans') or '')[:400]},ensure_ascii=False)+"\n")
        done.add('sel_00_0')
    for it in items:
        if it['id'] in done: continue
        q=build_user(it); pool={r['code'] for r in it['pool']}
        try:
            txt,err=one(q)
        except Exception as e:
            txt,err=None,type(e).__name__
        picks=picks_from(txt,pool) if txt else []
        sc=score(it,picks) if len(picks)==5 else {"ok":False}
        rec={"id":it['id'],"date":it['date'],"picks":picks,"err":err,"score":sc,"raw":(txt or '')[:400]}
        with OUT.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
        print(it['id'],'ok' if sc.get('ok') else 'BAD',picks,sc.get('excess'),flush=True)
    rows=[json.loads(l) for l in OUT.read_text(encoding='utf-8').splitlines() if l.strip()]
    ok=[r for r in rows if r.get('score',{}).get('ok')]
    print("SUMMARY",json.dumps({"teacher":"iwencai_chat","n":len(rows),"valid":len(ok),
        "mean_excess":round(sum(r['score']['excess'] for r in ok)/max(1,len(ok)),3)}))
    return 0
if __name__=='__main__': raise SystemExit(main())
