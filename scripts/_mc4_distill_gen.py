# -*- coding: utf-8 -*-
"""蒸馏首批：老师为每个种子生成 3 个候选程序（JSON；无金标）。"""
from __future__ import annotations
import json,os,pathlib,time,urllib.request
TMP=pathlib.Path("logs/tmp/_mc4"); OUT=TMP/'_distill_gen.jsonl'
SYS=("你是金融程序合成器。只输出 JSON 数组，元素形如 "
     "{\"program\":\"def solve(rows): ...\",\"operator_route\":\"filter|join|calc|compare|abstain\","
     "\"atomic_claims\":[\"...\"],\"answer_type\":\"number|string|abstain\"}。"
     "rows 是列表，元素 {table,code,date,field,unit,value}。程序不得读取外部数据；数值保留 2 位小数。"
     "若给定行不足以确定答案，answer_type=abstain 且 program=null。给 3 个候选。不得输出解释。")
def key():
    if os.environ.get("DEEPSEEK_API_KEY"): return os.environ["DEEPSEEK_API_KEY"]
    for line in pathlib.Path(".env").read_text(encoding="utf-8",errors="replace").splitlines():
        if line.strip().startswith("DEEPSEEK_API_KEY="): return line.split("=",1)[1].strip().strip('"').strip("'")
    return ""
def call(user):
    body=json.dumps({"model":"deepseek-flash","temperature":0.0,"top_p":1.0,"max_tokens":32000,
                     "messages":[{"role":"system","content":SYS},{"role":"user","content":user}]}).encode()
    req=urllib.request.Request("https://api.deepseek.com/v1/chat/completions",data=body,
        headers={"Content-Type":"application/json","Authorization":"Bearer "+key()})
    with urllib.request.urlopen(req,timeout=600) as r:
        return (((json.loads(r.read().decode("utf-8","replace")).get("choices") or [{}])[0].get("message") or {}).get("content") or "")
def main():
    seeds=[json.loads(l) for l in (TMP/'_distill_seeds200.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    done=set()
    if OUT.exists():
        for l in OUT.read_text(encoding='utf-8').splitlines():
            try: done.add(json.loads(l)['id'])
            except Exception: pass
    for it in seeds:
        if it['id'] in done: continue
        user=(f"问题：{it['question']}\n\nrows：\n"+json.dumps(it['sources'],ensure_ascii=False))
        t0=time.time(); raw=""
        for _ in range(2):
            try: raw=call(user); break
            except Exception: time.sleep(2)
        rec={"id":it['id'],"kind":it['kind'],"raw":raw,"dt":round(time.time()-t0,1)}
        with OUT.open("a",encoding="utf-8") as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
        print(it['id'],it['kind'],"len",len(raw),"dt",rec['dt'],flush=True)
    print("DONE")
    return 0
if __name__=='__main__': raise SystemExit(main())
