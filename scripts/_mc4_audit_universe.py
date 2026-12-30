# -*- coding: utf-8 -*-
"""审计总体重建（计划 v45 §1）：从全历史原始产物机械抽取 判据/定义/条件/前提/验证/结论/证据 声明。
输出 docs/mc4-audit-universe-20261214.jsonl + 覆盖率摘要。
--selftest：好卡绿 / 坏卡红 / 缺产物→无法判定（灵敏度+特异度）。
"""
from __future__ import annotations
import argparse,datetime,json,os,pathlib,re,sys,collections
ROOT=pathlib.Path(__file__).resolve().parent.parent; DOCS=ROOT/'docs'; TMP=ROOT/'logs/tmp/_mc4'
MEM=pathlib.Path(r'C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory')
KW_VERDICT=re.compile(r"撤回|判决|判定|保留|未核|结论|证实|否证|证明|超越|饱和|成立|不成立|PASS|FAIL|仪器混淆")
KW_RISK_A=re.compile(r"撤回|超越|老师|饱和|安全|合规|选股|红旗|泄漏|污染|判据|定义|前提|基线|口径|判决")
KW_TYPE=[
 ("定义",re.compile(r"定义|口径|什么叫|术语")),
 ("判据",re.compile(r"判据|闸门|标准|阈值|门槛")),
 ("前提",re.compile(r"前提|假设|假定")),
 ("条件",re.compile(r"条件|充要|必要|充分")),
 ("验证",re.compile(r"验证|复测|复算|自检|正控|负控")),
 ("结论",re.compile(r"结论|判决|判定|撤回|保留|未核|超越|饱和")),
]
PATH_RE=re.compile(r"(?:docs|scripts|logs/tmp/_mc4)/[A-Za-z0-9_\-./]+?\.(?:md|jsonl|json|py|log|txt)")
ADAPTER_RE=re.compile(r"_adapter_[A-Za-z0-9_]+")

def month_of(p: pathlib.Path) -> str:
    m=re.search(r"(20\d{2})(\d{2})(\d{2})",p.name)
    if m: return f"{m.group(1)}-{m.group(2)}"
    try: t=datetime.datetime.fromtimestamp(p.stat().st_mtime); return t.strftime("%Y-%m")
    except Exception: return "unknown"

def ctype(text):
    for name,rx in KW_TYPE:
        if rx.search(text): return name
    return "陈述"

def risk_of(text,src):
    if src in ('ledger','retest','face_corrections'): return 'A'
    if KW_RISK_A.search(text): return 'A'
    if KW_VERDICT.search(text): return 'B'
    return 'C'

def artifacts_of(text):
    out=set(PATH_RE.findall(text))
    for a in ADAPTER_RE.findall(text):
        out.add('logs/tmp/_mc4/'+a)
    return sorted(out)

def art_exists(a):
    p=ROOT/a
    if p.exists(): return True
    if a.startswith('logs/tmp/_mc4/_adapter_'):
        return (p/'adapter_config.json').exists()
    return False

def iter_md_lines(path):
    """返回 (lineno, text) 跳过代码块。"""
    try: lines=path.read_text(encoding='utf-8',errors='replace').splitlines()
    except Exception: return
    in_fence=False
    for i,l in enumerate(lines,1):
        s=l.strip()
        if s.startswith('```'): in_fence=not in_fence; continue
        if in_fence: continue
        yield i,s

def extract_docs():
    cards=[]
    for p in sorted((ROOT/'docs').glob('mc4-*.md')):
        mon=month_of(p); rel=str(p.relative_to(ROOT)).replace('\\','/')
        for lineno,s in iter_md_lines(p):
            if not s or len(s)<8: continue
            is_row=s.startswith('|') or s.startswith('- ') or s.startswith('* ') or s.startswith('> ')
            if not (is_row or len(s)>30): continue
            if not KW_VERDICT.search(s): continue
            if set(s)<=set('|-: '): continue
            cards.append(dict(uid=f"DOC:{rel}:{lineno}",source=rel,line=lineno,month=mon,
                type=ctype(s),risk=risk_of(s,'docs'),text=s[:600],artifacts=artifacts_of(s),in_ledger=False))
    return cards

def extract_ledger():
    p=TMP.parent.parent.parent/'docs/mc4-conclusion-ledger-20261214.jsonl'
    out=[]
    if not p.exists(): return out
    for i,l in enumerate(p.read_text(encoding='utf-8').splitlines(),1):
        if not l.strip(): continue
        try: r=json.loads(l)
        except Exception: continue
        txt=' '.join(str(r.get(k,'')) for k in ('claim','reason','limits'))
        out.append(dict(uid=f"CL:{r.get('id','?')}",source='docs/mc4-conclusion-ledger-20261214.jsonl',line=i,
            month='2026-12',type='结论',risk='A',text=str(r.get('claim',''))[:600],
            artifacts=[a for a in (r.get('artifacts') or [])],in_ledger=True,ledger_id=r.get('id')))
    return out

def extract_table_doc(fname,src,prefix):
    p=DOCS/fname; out=[]
    if not p.exists(): return out
    for lineno,s in iter_md_lines(p):
        if not s.startswith('|') or set(s)<=set('|-: '): continue
        if s.startswith('| #') or '研究/主张' in s or '原声称' in s or s.startswith('|---'): continue
        out.append(dict(uid=f"{prefix}:{fname[:18]}:{lineno}",source=f'docs/{fname}',line=lineno,month=month_of(p),
            type=ctype(s),risk=risk_of(s,src),text=s[:600],artifacts=artifacts_of(s),in_ledger=False))
    return out

def extract_face_register():
    p=TMP/'_face_register.json'; out=[]
    if not p.exists(): return out
    try: d=json.loads(p.read_text(encoding='utf-8'))
    except Exception: return out
    for x in d:
        txt=f"{x.get('id')} {x.get('name')} status={x.get('status')} instrument={x.get('instrument')} teacher={x.get('teacher')} student={x.get('student')} next={x.get('next')}"
        out.append(dict(uid=f"FR:{x.get('id')}",source='logs/tmp/_mc4/_face_register.json',line=0,month='2026-12',
            type='结论',risk='A' if x.get('kind')!='market' else 'B',text=txt[:600],artifacts=[],in_ledger=False))
    return out

def extract_method_register():
    p=DOCS/'mc4-method-register-20261214.md'; out=[]
    if not p.exists(): return out
    for lineno,s in iter_md_lines(p):
        m=re.match(r"^(\d+)\.\s+(.*)",s)
        if not m: continue
        out.append(dict(uid=f"MR:{m.group(1)}",source='docs/mc4-method-register-20261214.md',line=lineno,
            month=month_of(p),type='判据',risk='B' if '✅' in s else 'C',text=s[:600],artifacts=artifacts_of(s),in_ledger=False))
    return out

def extract_memory(limit=2000):
    out=[]
    if not MEM.exists(): return out
    for p in sorted(MEM.glob('*.md'))[:limit]:
        try: t=p.read_text(encoding='utf-8',errors='replace')
        except Exception: continue
        m=re.search(r"^description:\s*(.+)$",t,re.M)
        if not m: continue
        desc=m.group(1).strip().strip('"')
        out.append(dict(uid=f"MEM:{p.stem}",source='memory/'+p.name,line=0,month=month_of(p),
            type='结论' if KW_VERDICT.search(desc) else '陈述',risk=risk_of(desc,'memory') if KW_VERDICT.search(desc) else 'C',
            text=f"{p.stem}: {desc}"[:600],artifacts=artifacts_of(desc),in_ledger=False))
    return out

def trace_check(card):
    """来源可追溯检查：引文须在所指文件该行（±0）出现；产物路径存在。
    返回 ('GREEN'|'RED'|'NA', reasons)。"""
    reasons=[]
    src=card.get('source','')
    if src.startswith('memory/'):
        p=MEM/src.split('/',1)[1]
    elif src.startswith('logs/') or src.startswith('docs/'):
        p=ROOT/src
    else:
        p=ROOT/src
    if not p.exists(): return 'NA',['source_missing']
    if card.get('line'):
        try: lines=p.read_text(encoding='utf-8',errors='replace').splitlines()
        except Exception: return 'NA',['unreadable']
        if card['line']<1 or card['line']>len(lines): return 'RED',['line_out_of_range']
        q=re.sub(r"\s+","",card.get('text','')[:60])
        ln=re.sub(r"\s+","",lines[card['line']-1])
        if q and q[:40] not in ln:
            reasons.append('quote_mismatch')
    arts=card.get('artifacts') or []
    missing=[a for a in arts if not art_exists(a)]
    if missing:
        reasons.append('artifact_missing:'+','.join(missing[:3]))
    if 'quote_mismatch' in reasons or any(r.startswith('artifact_missing') for r in reasons):
        # 引文对不上=红；产物缺=无法判定（除非引文也对不上）
        if 'quote_mismatch' in reasons: return 'RED',reasons
        return 'NA',reasons
    return 'GREEN',reasons

def selftest():
    import tempfile
    d=pathlib.Path(tempfile.mkdtemp(prefix='au_'))
    f=d/'src.md'; f.write_text("第一行：学生系统在真实多步计算上对代理有可复算超越（C01）。\n第二行：普通描述。\n",encoding='utf-8')
    art=d/'art.jsonl'; art.write_text("{}\n",encoding='utf-8')
    good=dict(uid='T1',source=str(f),line=1,text='第一行：学生系统在真实多步计算上对代理有可复算超越',artifacts=[str(art)])
    bad=dict(uid='T2',source=str(f),line=1,text='完全不同的一句引文不该出现在第一行',artifacts=[str(art)])
    na=dict(uid='T3',source=str(f),line=1,text='第一行：学生系统在真实多步计算上对代理有可复算超越',artifacts=[str(d/'missing.jsonl')])
    res=[trace_check(c)[0] for c in (good,bad,na)]
    ok=(res==['GREEN','RED','NA'])
    print('AUDIT_UNIVERSE_SELFTEST','PASS' if ok else 'FAIL',res)
    return 0 if ok else 1

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--out',default='docs/mc4-audit-universe-20261214.jsonl')
    a=ap.parse_args()
    if a.selftest: return selftest()
    cards=[]
    cards+=extract_ledger()
    cards+=extract_docs()
    cards+=extract_table_doc('mc4-face-corrections-20261212.md','face_corrections','FC')
    cards+=extract_table_doc('mc4-retest-register-20261214.md','retest','RT')
    cards+=extract_face_register()
    cards+=extract_method_register()
    cards+=extract_memory()
    # 去重 uid
    seen=set(); uniq=[]
    for c in cards:
        if c['uid'] in seen: continue
        seen.add(c['uid']); uniq.append(c)
    cards=uniq
    CORE=re.compile(r"撤回|不成立|超越|饱和|合规|选股|红旗|泄漏|污染")
    for c in cards:
        v,r=trace_check(c); c['trace']=v; c['trace_reasons']=r; c['audit_status']='unaudited'
        u=c['uid'].split(':')[0]
        if u in ('CL','FC','FR','RT'): c['tier']='A1'
        elif c['risk']=='A' and u=='DOC' and CORE.search(c['text']): c['tier']='A2'
        elif c['risk']=='A': c['tier']='A3'
        else: c['tier']=c['risk']
    out=ROOT/a.out
    with out.open('w',encoding='utf-8') as f:
        for c in cards: f.write(json.dumps(c,ensure_ascii=False)+'\n')
    by=collections.Counter((c['month'],c['risk']) for c in cards)
    bym=collections.Counter(c['month'] for c in cards)
    byr=collections.Counter(c['risk'] for c in cards)
    byt=collections.Counter(c['type'] for c in cards)
    bysrc=collections.Counter(c['source'].split('/')[0] for c in cards)
    bytier=collections.Counter(c['tier'] for c in cards)
    tr=collections.Counter(c['trace'] for c in cards)
    summ=dict(n=len(cards),by_month=dict(bym),by_risk=dict(byr),by_type=dict(byt),by_source=dict(bysrc),by_tier=dict(bytier),
              trace=dict(tr),risk_x_month={f"{k[0]}:{k[1]}":v for k,v in sorted(by.items())},
              in_ledger=sum(1 for c in cards if c['in_ledger']),
              unledgered_verdict=sum(1 for c in cards if not c['in_ledger'] and c['type']=='结论' and c['risk'] in ('A','B')))
    (TMP/'_audit_universe_summary.json').write_text(json.dumps(summ,ensure_ascii=False,indent=1),encoding='utf-8')
    print(json.dumps(summ,ensure_ascii=False,indent=1))
    return 0
if __name__=='__main__': raise SystemExit(main())
