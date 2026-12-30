# -*- coding: utf-8 -*-
"""难度电池代理（DeepSeek，temp0/32k）：同证据贴题、答案行、严格 round(2)。"""
from __future__ import annotations
import json,os,pathlib,re,time,urllib.request
import sys
TMP=pathlib.Path("logs/tmp/_mc4")
BAT=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else TMP/'_hard150.jsonl'
OUT=pathlib.Path(sys.argv[2]) if len(sys.argv)>2 else TMP/'_hard150_proxy.jsonl'
def key():
    if os.environ.get("DEEPSEEK_API_KEY"): return os.environ["DEEPSEEK_API_KEY"]
    for line in pathlib.Path(".env").read_text(encoding="utf-8",errors="replace").splitlines():
        if line.strip().startswith("DEEPSEEK_API_KEY="): return line.split("=",1)[1].strip().strip('"').strip("'")
    return ""
def render(ss): return "\n".join(f"{s.get('table')} | code={s.get('code')} | date={s.get('date','')} | field={s.get('field','')} | value={s.get('value','')}" for s in ss)
def parse(ans):
    m=re.findall(r"答案\s*[:：]\s*(-?\d+(?:\.\d+)?)",ans or "")
    if m: return float(m[-1]),"answer_line"
    nums=[x for x in re.findall(r"-?\d+(?:\.\d+)?",ans or "") if not re.fullmatch(r"\d{6}",x)]
    return (float(nums[-1]),"last_number") if nums else (None,"none")
def call(p):
    body=json.dumps({"model":"deepseek-flash","temperature":0.0,"top_p":1.0,"max_tokens":32000,
        "messages":[{"role":"user","content":p}]}).encode()
    req=urllib.request.Request("https://api.deepseek.com/v1/chat/completions",data=body,
        headers={"Content-Type":"application/json","Authorization":"Bearer "+key()})
    with urllib.request.urlopen(req,timeout=600) as r:
        return (((json.loads(r.read().decode("utf-8","replace")).get("choices") or [{}])[0].get("message") or {}).get("content") or "")
def main():
    items=[json.loads(l) for l in BAT.read_text(encoding='utf-8').splitlines() if l.strip()]
    done=set()
    if OUT.exists():
        for l in OUT.read_text(encoding='utf-8').splitlines():
            try: done.add(json.loads(l)['id'])
            except Exception: pass
    for it in items:
        if it['id'] in done: continue
        prompt=(f"请只依据下面给出的数据回答，不要使用其他来源。\n\n数据：\n{render(it['sources'])}\n\n"
                f"问题：{it['question']}\n\n最后一行只输出：答案：<数值>")
        t0=time.time(); raw=""
        for _ in range(2):
            try: raw=call(prompt); break
            except Exception: time.sleep(2)
        if not raw.strip(): raw=call(prompt)
        pred,mode=parse(raw)
        g=float(it['gold'])
        m=re.search(r"保留\s*(\d)\s*位", it.get('question','')); p=int(m.group(1)) if m else 2
        ok=pred is not None and round(pred,p)==round(g,p)
        rec={"id":it['id'],"kind":it['kind'],"gold":it['gold'],"answer":raw,"pred":pred,"parse":mode,
             "ok":ok,"dt":round(time.time()-t0,1)}
        with OUT.open("a",encoding="utf-8") as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
        print(it['id'],it['kind'],ok,pred,"dt",rec['dt'],flush=True)
    rows=[json.loads(l) for l in OUT.read_text(encoding='utf-8').splitlines()]
    print("SUMMARY",json.dumps({"n":len(rows),"ok":sum(r['ok'] for r in rows),
        "by_kind":{k:[sum(1 for r in rows if r['kind']==k and r['ok']),sum(1 for r in rows if r['kind']==k)]
                   for k in sorted({r['kind'] for r in rows})}},ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
