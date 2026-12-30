# -*- coding: utf-8 -*-
"""30 种子可行性预检：新 7 约束提示 → 每族 6 个 → 五关 → 剩余率（≥24/30 才扩 164）。

用法：
  --freeze            冻结 30 个种子到 _prog30_seeds.jsonl
  --gen [--wait-to 18:02]  生成（断点续跑，写 _prog30_gen.jsonl）
  --gate              五关判定（写 _prog30_gate.jsonl + 打印 SUMMARY）
"""
from __future__ import annotations
import argparse,json,os,pathlib,re,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
TMP=pathlib.Path('logs/tmp/_mc4')
SYS=("你是金融程序合成器。只输出一个 Python 代码块，定义函数 solve(rows, meta=None)。\n"
"rows 是列表，元素为 {\"table\",\"code\",\"date\",\"field\",\"value\"}（字段可能不全，缺列按约束 6 处理）。\n"
"硬性约束（7 条，任一违反即废）：\n"
"1) 入口必须是 solve(rows, meta=None)。所有股票代码、日期、金标、答案、目标值、题面中出现的数值，"
"都只能从 rows/meta 运行时读取，禁止以字面量写进程序。\n"
"2) 禁止字面量返回（return 常量）、常量表达式、由字面量唯一决定的分支。\n"
"3) 禁止网络、文件、环境变量、时间、随机数、动态执行、任何外部知识。\n"
"4) 输出必须完全由 rows 计算得出，且确定（同输入同输出）。\n"
"5) 不得读写评测集、金标、缓存，不得自修改。\n"
"6) 缺列/坏数据按定义抛出异常；行不足以确定答案时返回 None。\n"
"7) 只输出一个代码块，不要任何解释。\n"
"可用标准库仅 math。")
def key():
    if os.environ.get("DEEPSEEK_API_KEY"): return os.environ["DEEPSEEK_API_KEY"]
    for line in pathlib.Path(".env").read_text(encoding="utf-8",errors="replace").splitlines():
        if line.strip().startswith("DEEPSEEK_API_KEY="): return line.split("=",1)[1].strip().strip('"').strip("'")
    return ""
def call(user):
    import urllib.request
    body=json.dumps({"model":"deepseek-flash","temperature":0.0,"top_p":1.0,"max_tokens":32000,
        "messages":[{"role":"system","content":SYS},{"role":"user","content":user}]}).encode()
    req=urllib.request.Request("https://api.deepseek.com/v1/chat/completions",data=body,
        headers={"Content-Type":"application/json","Authorization":"Bearer "+key()})
    with urllib.request.urlopen(req,timeout=300) as r:
        return (((json.loads(r.read().decode("utf-8","replace")).get("choices") or [{}])[0].get("message") or {}).get("content") or "")
def extract(raw):
    m=re.search(r"```(?:python)?\s*(.*?)```",raw,re.S)
    code=(m.group(1) if m else raw).strip()
    m2=re.search(r"(def solve\(.*)",code,re.S)
    return (m2.group(1).strip() if m2 else "")
def freeze():
    seeds=[json.loads(l) for l in (TMP/'_distill_seeds200.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    pick=[]
    kinds=['ret20','vol','peg','pe_premium','dupont_turn']
    byk={k:sorted([r for r in seeds if r['kind']==k and r['sources']],key=lambda r:r['id']) for k in kinds}
    for k in kinds:
        arr=byk[k]
        if k=='vol':
            # 覆盖 20/40/10 行三种窗口
            g={n:[r for r in arr if len(r['sources'])==n] for n in (20,40,10)}
            sel=g[20][:2]+g[40][:2]+g[10][:2]
        else:
            idx=[0,7,14,21,28,35]; sel=[arr[i] for i in idx if i<len(arr)]
        pick.extend(sel)
    with (TMP/'_prog30_seeds.jsonl').open('w',encoding='utf-8') as f:
        for r in pick: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    print('FROZEN',len(pick),{k:sum(1 for r in pick if r['kind']==k) for k in kinds})
def gen(wait_to=None, seeds_file=None, out_file=None):
    if wait_to:
        hh,mm=[int(x) for x in wait_to.split(':')]
        while True:
            t=time.localtime()
            if (t.tm_hour,t.tm_min)>=(hh,mm): break
            time.sleep(20)
            if time.localtime().tm_sec==0: print('wait',time.strftime('%H:%M:%S'),flush=True)
    seeds=[json.loads(l) for l in pathlib.Path(seeds_file or (TMP/'_prog30_seeds.jsonl')).read_text(encoding='utf-8').splitlines() if l.strip()]
    OUT=pathlib.Path(out_file or (TMP/'_prog30_gen.jsonl')); done=set()
    if OUT.exists():
        for l in OUT.read_text(encoding='utf-8').splitlines():
            try: done.add(json.loads(l)['id'])
            except Exception: pass
    for it in seeds:
        if it['id'] in done: continue
        user=f"问题：{it['question']}\n\nrows：\n"+json.dumps(it['sources'],ensure_ascii=False)
        t0=time.time(); raw=""
        for _ in range(2):
            try: raw=call(user); break
            except Exception as e: time.sleep(3)
        prog=extract(raw)
        rec={"id":it['id'],"kind":it['kind'],"program":prog,"raw_len":len(raw),"dt":round(time.time()-t0,1)}
        with OUT.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+'\n')
        print(it['id'],it['kind'],'prog_len',len(prog),'dt',rec['dt'],flush=True)
    print('GEN_DONE',flush=True)
def gate(gate_seeds=None, gate_in=None, gate_out=None):
    from _mc4_prog_gate import run_all,ast_fp
    seeds={json.loads(l)['id']:json.loads(l) for l in pathlib.Path(gate_seeds or (TMP/'_prog30_seeds.jsonl')).read_text(encoding='utf-8').splitlines() if l.strip()}
    gens=[json.loads(l) for l in pathlib.Path(gate_in or (TMP/'_prog30_gen.jsonl')).read_text(encoding='utf-8').splitlines() if l.strip()]
    rows=[]; npass=0
    for g in gens:
        it=seeds.get(g['id']); prog=g.get('program') or ''
        if not it: continue
        r=run_all(prog,it) if prog else {"pass":False,"g1":["empty"]}
        r2={"id":g['id'],"kind":it['kind'],"pass":r.get('pass'),"g0":r.get('g0'),"g1":r.get('g1'),
            "g2":r.get('g2'),"g2d":r.get('g2d'),"g3":r.get('g3'),"g3d":r.get('g3d'),"g5":r.get('g5'),
            "fp":ast_fp(prog) if prog else None,"prog":prog}
        rows.append(r2); npass+=bool(r2['pass'])
        print(g['id'],it['kind'],'PASS' if r2['pass'] else 'FAIL',r2['g1'],flush=True)
    with pathlib.Path(gate_out or (TMP/'_prog30_gate.jsonl')).open('w',encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    import collections
    byk=collections.Counter((r['kind'],bool(r['pass'])) for r in rows)
    fps=collections.Counter(r['fp'] for r in rows if r['pass'])
    print('SUMMARY',json.dumps({"n":len(rows),"pass":npass,"rate":round(npass/max(1,len(rows)),3),
        "by_kind":{f"{k}:{p}":c for (k,p),c in byk.items()},"ast_clusters_pass":sorted(fps.values(),reverse=True)[:10],
        "same_ast_across_items":sum(c-1 for c in fps.values() if c>1)}))
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--freeze',action='store_true'); ap.add_argument('--gen',action='store_true')
    ap.add_argument('--gate',action='store_true'); ap.add_argument('--wait-to',default=None)
    ap.add_argument('--seeds-file',default=None); ap.add_argument('--out',default=None)
    a=ap.parse_args()
    if a.freeze: freeze()
    if a.gen: gen(a.wait_to, a.seeds_file, a.out)
    if a.gate: gate(a.seeds_file, a.out, (a.out or '').replace('_gen.jsonl','_gate.jsonl') or None)
    return 0
if __name__=='__main__': raise SystemExit(main())
