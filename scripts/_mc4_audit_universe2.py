# -*- coding: utf-8 -*-
"""审计抽样框 v2（计划 v46 §1）：
- 来源扩到 handoff(2866)/backlog-master/INDEX/audit-*/memory 正文/transcript（关键词抽样）
- 否定词入类型（否定五型的关键词）+ 去重（归一化）+ 唯一声明数
- 修 trace 恒真：引文=该行 ⇒ 标 SELF（无独立证据），⛔ 不判 GREEN；glob 展开；NA 原因码
--selftest：GREEN(独立产物) / RED(引文不符) / NA(缺产物+原因码) / SELF(引文=该行) / GLOB(通配展开) 全按预期
"""
from __future__ import annotations
import argparse,datetime,glob,json,os,pathlib,re,sys,collections,hashlib
ROOT=pathlib.Path(__file__).resolve().parent.parent; DOCS=ROOT/'docs'; TMP=ROOT/'logs/tmp/_mc4'
MEM=pathlib.Path(r'C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory')
TRANS=pathlib.Path(r'C:/Users/<USER>\.claude\projects\C--Users-<USER>')

KW_VERDICT=re.compile(r"撤回|判决|判定|保留|未核|结论|证实|否证|证明|超越|饱和|成立|不成立|PASS|FAIL|仪器混淆")
KW_NEG=re.compile(r"不存在|未发现|没有发现|未观察到|不支持|不显著|无显著|未达显著|不能证明|无法证明|无法复算|零结果|否证|未检出|不成立|未证实|不足以|不可得|未观察到")
KW_RISK_A=re.compile(r"撤回|超越|老师|饱和|安全|合规|选股|红旗|泄漏|污染|判据|定义|前提|基线|口径|判决")
KW_TYPE=[("否定",KW_NEG),
 ("定义",re.compile(r"定义|口径|什么叫|术语")),
 ("判据",re.compile(r"判据|闸门|标准|阈值|门槛")),
 ("前提",re.compile(r"前提|假设|假定")),
 ("条件",re.compile(r"条件|充要|必要|充分")),
 ("验证",re.compile(r"验证|复测|复算|自检|正控|负控")),
 ("结论",re.compile(r"结论|判决|判定|撤回|保留|未核|超越|饱和"))]
PATH_RE=re.compile(r"(?:docs|scripts|logs/tmp/_mc4)/[A-Za-z0-9_\-./*]+?\.(?:md|jsonl|json|py|log|txt)")
ADAPTER_RE=re.compile(r"_adapter_[A-Za-z0-9_]+")
def month_of(p):
    m=re.search(r"(20\d{2})(\d{2})(\d{2})",p.name)
    if m: return f"{m.group(1)}-{m.group(2)}"
    try: return datetime.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m")
    except Exception: return "unknown"
def ctype(text):
    for name,rx in KW_TYPE:
        if rx.search(text): return name
    return "陈述"
def risk_of(text,src):
    if src in ('ledger','retest','face_corrections'): return 'A'
    if KW_RISK_A.search(text): return 'A'
    if KW_VERDICT.search(text) or KW_NEG.search(text): return 'B'
    return 'C'
def artifacts_of(text):
    out=set(PATH_RE.findall(text))
    for a in ADAPTER_RE.findall(text): out.add('logs/tmp/_mc4/'+a)
    return sorted(out)
def art_exists(a):
    if any(c in a for c in '*?['):
        return len(glob.glob(str(ROOT/a)))>0
    p=ROOT/a
    if p.exists(): return True
    if a.startswith('logs/tmp/_mc4/_adapter_'):
        return (p/'adapter_config.json').exists()
    return False
def iter_md_lines(path):
    try: lines=path.read_text(encoding='utf-8',errors='replace').splitlines()
    except Exception: return
    in_fence=False
    for i,l in enumerate(lines,1):
        s=l.strip()
        if s.startswith('```'): in_fence=not in_fence; continue
        if in_fence: continue
        yield i,s
def claimish(s):
    return bool(s) and len(s)>=12 and (KW_VERDICT.search(s) or KW_NEG.search(s))
def norm(s):
    s=re.sub(r"[\s*`>|\-—–]+","",s); return s[:120]

_LINES_CACHE={}
def _get_lines(p):
    k=str(p)
    if k not in _LINES_CACHE:
        try: _LINES_CACHE[k]=p.read_text(encoding='utf-8',errors='replace').splitlines()
        except Exception: _LINES_CACHE[k]=None
    return _LINES_CACHE[k]

def trace_check(card):
    """返回 (status, reason_codes)。status: GREEN(有独立产物且引文对) / RED(引文不符) / NA(缺产物/原因码) / SELF(引文=该行本身)"""
    codes=[]
    src=card.get('source','')
    if src.startswith('memory/'): p=MEM/src.split('/',1)[1]
    elif src.startswith('transcript/'): p=TRANS/src.split('/',1)[1]
    else: p=ROOT/src
    if not p.exists():
        return 'NA',['source_missing']
    if card.get('line'):
        lines=_get_lines(p)
        if lines is None: return 'NA',['unreadable']
        if card['line']<1 or card['line']>len(lines): return 'RED',['line_out_of_range']
        q=re.sub(r"\s+","",str(card.get('text',''))[:60]); ln=re.sub(r"\s+","",lines[card['line']-1])
        if q and q[:40] not in ln: codes.append('quote_mismatch')
    arts=card.get('artifacts') or []
    missing=[a for a in arts if not art_exists(a)]
    if 'quote_mismatch' in codes: return 'RED',codes
    if missing:
        codes.append('artifact_missing:'+','.join(missing[:2])); return 'NA',codes
    if not arts:
        return 'SELF',['no_independent_artifact(quote=line)']
    return 'GREEN',codes

def selftest():
    import tempfile
    d=pathlib.Path(tempfile.mkdtemp(prefix='au2_'))
    f=d/'src.md'; f.write_text("第一行：学生系统在真实多步计算上对代理有可复算超越（C01）。\n",encoding='utf-8')
    art=d/'art.jsonl'; art.write_text("{}\n",encoding='utf-8')
    good=dict(uid='T1',source=str(f),line=1,text='第一行：学生系统在真实多步计算上对代理有可复算超越',artifacts=[str(art)])
    bad=dict(uid='T2',source=str(f),line=1,text='完全不同的一句引文不该出现在第一行',artifacts=[str(art)])
    na=dict(uid='T3',source=str(f),line=1,text='第一行：学生系统在真实多步计算上对代理有可复算超越',artifacts=[str(d/'missing.jsonl')])
    selfq=dict(uid='T4',source=str(f),line=1,text='第一行：学生系统在真实多步计算上对代理有可复算超越',artifacts=[])
    gl=dict(uid='T5',source=str(f),line=1,text='第一行：学生系统在真实多步计算上对代理有可复算超越',artifacts=[str(d/'art*')])
    res=[trace_check(c)[0] for c in (good,bad,na,selfq,gl)]
    ok=(res==['GREEN','RED','NA','SELF','GREEN'])
    print('AUDIT_UNIVERSE2_SELFTEST','PASS' if ok else 'FAIL',res)
    return 0 if ok else 1

def extract_file_lines(p, rel, cap=None):
    out=[]; mon=month_of(p)
    for lineno,s in iter_md_lines(p):
        if len(s)>1200: s=s[:1200]   # 超长行截断（backlog 有 69KB 行；防正则慢）
        if not claimish(s): continue
        if set(s)<=set('|-: '): continue
        out.append(dict(uid=f"{rel}:{lineno}",source=rel,line=lineno,month=mon,type=ctype(s),
            risk=risk_of(s,rel.split('/')[0]),text=s[:400],artifacts=artifacts_of(s)))
        if cap and len(out)>=cap: break
    return out

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--selftest',action='store_true')
    ap.add_argument('--out',default='docs/mc4-audit-frame-20261214.jsonl')
    ap.add_argument('--handoff-cap',type=int,default=4000)
    ap.add_argument('--transcript-cap',type=int,default=3000)
    a=ap.parse_args()
    if a.selftest: return selftest()
    cards=[]
    # 1) 已有来源（v1 风格）：台账 / 登记册 / 更正表 / 复测 / mc4 docs / method / memory desc
    sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
    import _mc4_audit_universe as V1
    cards+=V1.extract_ledger()
    cards+=V1.extract_docs()
    cards+=V1.extract_table_doc('mc4-face-corrections-20261212.md','face_corrections','FC')
    cards+=V1.extract_table_doc('mc4-retest-register-20261214.md','retest','RT')
    cards+=V1.extract_face_register()
    cards+=V1.extract_method_register()
    cards+=V1.extract_memory()
    # 2) handoff 2,866
    hd=[]
    for p in sorted((DOCS/'anchor/handoff').glob('*.md')):
        rel=str(p.relative_to(ROOT)).replace('\\','/')
        hd+=extract_file_lines(p,rel)
    hd_cap=hd[:a.handoff_cap]
    cards+=hd_cap
    # 3) anchor 目录其它 md + INDEX.jsonl
    for p in sorted((DOCS/'anchor').glob('*.md')):
        if p.name.startswith('_blk'): continue
        rel=str(p.relative_to(ROOT)).replace('\\','/')
        cards+=extract_file_lines(p,rel)
    ip=DOCS/'anchor/INDEX.jsonl'
    if ip.exists():
        for i,l in enumerate(ip.read_text(encoding='utf-8',errors='replace').splitlines(),1):
            if not l.strip(): continue
            if claimish(l):
                cards.append(dict(uid=f"IDX:{i}",source='docs/anchor/INDEX.jsonl',line=i,month='2026-11',
                    type=ctype(l),risk=risk_of(l,'anchor'),text=l[:400],artifacts=artifacts_of(l)))
    # 4) backlog-master + audit-*/ 文档
    bp=DOCS/'backlog-master-20260917.md'
    if bp.exists():
        cards+=extract_file_lines(bp,'docs/backlog-master-20260917.md')
    for p in sorted((DOCS).glob('audit-*/**/*.md')):
        rel=str(p.relative_to(ROOT)).replace('\\','/')
        cards+=extract_file_lines(p,rel)
    # 5) memory 正文（不只 description）
    for p in sorted(MEM.glob('*.md')):
        rel='memory/'+p.name
        cards+=extract_file_lines(p,rel)
    # 6) transcript：仅关键词抽样（647MB 不全读）
    tcount=0; tbytes=0
    PER_FILE_BYTES=8*1024*1024   # 647MB 不全读：每文件只读前 8MB（声明为前缀抽样）
    for p in sorted(TRANS.glob('*.jsonl')):
        try:
            with p.open('r',encoding='utf-8',errors='replace') as f:
                lines=f.read(PER_FILE_BYTES).splitlines(); tbytes+=PER_FILE_BYTES
                for i,l in enumerate(lines,1):
                    if len(l)>4000: continue
                    if claimish(l) and ('撤回' in l or '不成立' in l or '未发现' in l or '不存在' in l or '超越' in l or '饱和' in l):
                        cards.append(dict(uid=f"TR:{p.name}:{i}",source='transcript/'+p.name,line=i,month=month_of(p),
                            type=ctype(l),risk=risk_of(l,'transcript'),text=l[:400],artifacts=artifacts_of(l)))
                        tcount+=1
                        if tcount>=a.transcript_cap: break
        except Exception:
            pass
        if tcount>=a.transcript_cap: break
    # 去重（uid）+ 归一化声明去重统计
    seen=set(); uniq=[]
    for c in cards:
        if c['uid'] in seen: continue
        seen.add(c['uid']); uniq.append(c)
    for c in uniq:
        st,codes=trace_check(c); c['trace']=st; c['trace_codes']=codes; c['audit_status']='unaudited'
        u=c['uid'].split(':')[0]
        if u in ('CL','FC','FR','RT'): c['tier']='A1'
        elif c['type']=='否定': c['tier']='A2N'
        elif c['risk']=='A': c['tier']='A2'
        else: c['tier']=c['risk'] if c['risk'] in ('B','C') else 'C'
        c['norm']=norm(c['text'])
    out=ROOT/a.out
    with out.open('w',encoding='utf-8') as f:
        for c in uniq: f.write(json.dumps(c,ensure_ascii=False)+'\n')
    bym=collections.Counter(c['month'] for c in uniq); byt=collections.Counter(c['tier'] for c in uniq)
    bytype=collections.Counter(c['type'] for c in uniq); bytr=collections.Counter(c['trace'] for c in uniq)
    bysrc=collections.Counter(c['source'].split('/')[0] for c in uniq)
    norms=collections.Counter(c['norm'] for c in uniq)
    unique_decl=sum(1 for k,v in norms.items() if v==1)
    summ=dict(n=len(uniq),handoff_raw=len(hd),handoff_used=len(hd_cap),transcript_used=tcount,transcript_bytes_read=tbytes,
        by_month=dict(bym),by_tier=dict(byt),by_type=dict(bytype),trace=dict(bytr),by_source=dict(bysrc),
        unique_norm_texts=len(norms),singleton_decls=unique_decl,dedup_ratio=round(len(norms)/max(1,len(uniq)),3))
    (TMP/'_audit_frame_summary.json').write_text(json.dumps(summ,ensure_ascii=False,indent=1),encoding='utf-8')
    print(json.dumps(summ,ensure_ascii=False,indent=1))
    return 0
if __name__=='__main__': raise SystemExit(main())
