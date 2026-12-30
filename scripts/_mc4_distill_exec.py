# -*- coding: utf-8 -*-
"""执行验证：3 候选程序 → 沙箱执行 → 与 DB 金标比较（rel 1e-4）→ 最短通过 → verified 语料。"""
from __future__ import annotations
import json,pathlib,re,subprocess,sys
TMP=pathlib.Path("logs/tmp/_mc4"); PY=sys.executable
HARNESS=r'''
import json,sys,math
d=json.load(sys.stdin); prog=d["program"]; rows=d["rows"]
safe={"len":len,"range":range,"sorted":sorted,"float":float,"int":int,"abs":abs,"min":min,"max":max,
      "sum":sum,"round":round,"zip":zip,"list":list,"dict":dict,"enumerate":enumerate,"str":str,"bool":bool,
      "next":next,"iter":iter,"any":any,"all":all,"tuple":tuple,"set":set,"reversed":reversed,
      "isinstance":isinstance,"type":type,
      "Exception":Exception,"TypeError":TypeError,"ValueError":ValueError,"KeyError":KeyError,
      "IndexError":IndexError,"ZeroDivisionError":ZeroDivisionError,"ArithmeticError":ArithmeticError,
      "OverflowError":OverflowError,"AttributeError":AttributeError,"RuntimeError":RuntimeError}  # ⭐ 纯函数/异常类，无副作用（教师提示要求「缺列按定义抛异常」⇒ 必须可用）
def _imp(name,*a,**k):
    if name=="math": return math
    raise ImportError("blocked")
safe["__import__"]=_imp
ns={"math":math,"__builtins__":safe}
try:
    exec(prog,ns)
except Exception as e:
    print(json.dumps({"err":"exec:"+type(e).__name__})); sys.exit(0)
fn=ns.get("solve")
if fn is None: print(json.dumps({"err":"no_solve"})); sys.exit(0)
try:
    v=fn(rows); print(json.dumps({"v":v},ensure_ascii=False,default=str))
except Exception as e:
    print(json.dumps({"err":"run:"+type(e).__name__}))
'''
import ast
DANGER={"open","exec","eval","compile","globals","locals","input","__builtins__","getattr","setattr","delattr"}
def safe_prog(prog):
    try:
        tree=ast.parse(prog)
    except Exception:
        return False,"syntax"
    for n in ast.walk(tree):
        if isinstance(n,(ast.Import,ast.ImportFrom)):
            mods=[a.name for a in n.names] if isinstance(n,ast.Import) else [n.module or ""]
            if any(m.split(".")[0]!="math" for m in mods): return False,"import"
        if isinstance(n,ast.Name) and n.id in DANGER: return False,"name:"+n.id
        if isinstance(n,ast.Attribute) and n.attr.startswith("__"): return False,"dunder"
    return True,None
def run_prog(prog,rows):
    if not prog: return None,"empty"
    okp,why=safe_prog(prog)
    if not okp: return None,"unsafe:"+str(why)
    try:
        r=subprocess.run([PY,"-I","-c",HARNESS],input=json.dumps({"program":prog,"rows":rows},ensure_ascii=False),
                         capture_output=True,text=True,timeout=10)
        j=json.loads((r.stdout or "").strip().splitlines()[-1]); 
        if "err" in j: return None,j["err"]
        return j.get("v"),None
    except Exception as e:
        return None,"timeout/parse"
def match(v,gold):
    if v is None: return False
    try:
        g=float(gold); x=float(v)
        return abs(x-g)<=max(1e-4,1e-4*abs(g))
    except Exception:
        return str(v)==str(gold)
def main():
    seeds={json.loads(l)['id']:json.loads(l) for l in (TMP/'_distill_seeds200.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()}
    gens=[json.loads(l) for l in (TMP/'_distill_gen.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    ver=[]; acc=rej=0; reasons={}
    for g in gens:
        it=seeds.get(g['id']);
        if not it: continue
        m=re.search(r"\[.*\]",g.get('raw') or "",re.S)
        cands=[]
        if m:
            try: cands=json.loads(m.group(0))
            except Exception: cands=[]
        if not isinstance(cands,list): cands=[]
        chosen=None
        if it.get('gold_op')=='abstain' or it.get('gold') is None:
            for c in cands:
                if isinstance(c,dict) and c.get('answer_type')=='abstain':
                    chosen={"program":None,"abstain":True,"cand":c}; break
        else:
            passing=[]
            for c in cands:
                if not isinstance(c,dict) or not c.get('program'): continue
                v,err=run_prog(c['program'],it['sources'])
                if match(v,it['gold']): passing.append((len(c['program']),c,v))
                else:
                    k="exec:"+str(err) if err else "value"
                    reasons[k]=reasons.get(k,0)+1
            if passing:
                passing.sort(key=lambda x:x[0]); chosen={"program":passing[0][1]['program'],"abstain":False,"cand":passing[0][1]}
        if chosen:
            acc+=1
            ver.append({"id":it['id'],"kind":it['kind'],"code":it['code'],"gold":it['gold'],
                        "gold_op":it.get('gold_op') or {"ret20":"ret20","vol":"vol","pe_premium":"pe_premium",
                        "peg":"peg","dupont_turn":"dupont_turn"}.get(it['kind']),"abstain":chosen['abstain'],
                        "program":chosen['program'],"route":chosen['cand'].get('operator_route')})
        else:
            rej+=1
    (TMP/'_distill_verified.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in ver)+"\n",encoding='utf-8')
    n=acc+rej
    print("verified",acc,"rejected",rej,"accept_rate",round(acc/n,3) if n else None,"reasons",reasons)
    return 0
if __name__=='__main__': raise SystemExit(main())
