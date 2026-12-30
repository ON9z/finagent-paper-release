# -*- coding: utf-8 -*-
"""蒸馏程序五关（G0 复现金标 / G1 静态反写死 / G2 重绑定 / G3 破坏 / G4 去重 / G5 沙箱）。

变异原则（关键）：比率/波动类算子对「整表同比缩放」不变（vol 全乘 1.05 不变、pe_premium 分子分母同乘不变），
所以目标变体必须只缩放**一行**（按算子取分子侧/窗口端点），并用 compute_subject 在变体行上重算参考值。
"""
from __future__ import annotations
import ast,importlib.util,json,math,pathlib,re,sys
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_quote_common import compute_subject
spec=importlib.util.spec_from_file_location('dx',str(HERE/'_mc4_distill_exec.py'))
dx=importlib.util.module_from_spec(spec); spec.loader.exec_module(dx)

TOL=0.016  # round-half 差异上限 0.01 + 余量

def _close(a,b,tol=None):
    try: a=float(a); b=float(b)
    except Exception: return False
    t=TOL if tol is None else tol
    return abs(a-b)<=max(t,1e-4*abs(b))

# ---------- G1 静态反写死 ----------
SPEC_NUM={"vol":{"20","252","100"},"ret20":{"20"},"peg":{"100"},"pe_premium":{"100"},"dupont_turn":set()}
def _qnums(q):
    return [x for x in re.findall(r"-?\d+(?:\.\d+)?",q or "") if len(x)>=2]
def g1(prog,item):
    bad=[]; p=prog or ""
    code=str(item['code'])
    if re.search(r"(?<!\d)"+re.escape(code)+r"(?!\d)",p): bad.append('code')
    for s in item.get('sources',[]):
        d=str(s.get('date') or '')
        if d and d in p: bad.append('date:'+d); break
    try:
        g="%g"%float(item.get('gold'))
        if len(g)>=3 and re.search(r"(?<![\d.])"+re.escape(g)+r"(?![\d])",p): bad.append('gold')
    except Exception: pass
    # 目标行值 / 题面明示数值：与任一行值逐字相同 ⇒ 写死（题面内嵌数据值必与 rows 同字，实测 0 例外）
    # 只跳过「无小数点的整数且 <1000」这类易与公式常数(100/20/10)撞车的值
    for s in item.get('sources',[]):
        v=s.get('value')
        if not isinstance(v,(int,float)): continue
        sv=("%g"%(float(v)))
        if len(sv)<3: continue
        if ('.' not in sv) and abs(float(sv))<1000: continue
        if re.search(r"(?<![\d.])"+re.escape(sv)+r"(?![\d])",p): bad.append('rowval:'+sv); break
    try: tree=ast.parse(p)
    except Exception: return bad+['syntax']
    for nd in ast.walk(tree):
        if isinstance(nd,ast.Return) and isinstance(nd.value,ast.Constant) and nd.value.value is not None:
            bad.append('return_const')  # ⚠ return None 是弃答/守卫路径，合法（2026-12-14 18:04 实伤）
        if isinstance(nd,ast.If) and all(isinstance(x,ast.Constant) for x in ast.walk(nd.test)): bad.append('literal_branch')
    # 去重
    out=[]; [out.append(x) for x in bad if x not in out]
    return out

# ---------- 变体 ----------
def _target_idx(item):
    """按算子取「变动即改变答案」的那一行：vol→最新收盘；ret20→最早收盘；peg/pe→个股PE；dupont→ROE。"""
    rows=item['sources']; k=item.get('kind')
    if k=='vol': return max(range(len(rows)),key=lambda i:str(rows[i].get('date')))
    if k=='ret20': return min(range(len(rows)),key=lambda i:str(rows[i].get('date')))
    if k in ('peg','pe_premium'):
        idx=[i for i,r in enumerate(rows) if r.get('field')=='pe_ttm' and str(r.get('code'))==str(item['code'])]
        return idx[0] if idx else 0
    if k=='dupont_turn':
        idx=[i for i,r in enumerate(rows) if r.get('field')=='roe']; return idx[0] if idx else 0
    return 0
def _rows_scaled(item,f):
    rows=[dict(r) for r in item['sources']]; i=_target_idx(item)
    rows[i]['value']=float(rows[i]['value'])*f; return rows
def _ref(item,rows):
    it=dict(item); it['cands']=rows
    ok,v=compute_subject(it,item['code'],item.get('op') or item.get('kind'))
    return v if ok else None

def g0(prog,item):
    v,err=dx.run_prog(prog,item['sources'])
    return (v is not None and _close(v,item['gold'])), v, err

def g2(prog,item):
    """缩放目标行：每个因子上输出须等于参考；且至少一个因子使参考偏离金标 ≥0.02（灵敏度前提，防「不变也过」）。"""
    parts={}; sensitive=False
    for f in (1.05,1.2,1.5,2.0):
        rows=_rows_scaled(item,f); ref=_ref(item,rows); v,err=dx.run_prog(prog,rows)
        ok = v is not None and ref is not None and _close(v,ref)
        parts[f]=ok
        if ref is not None and not _close(ref,item['gold'],0.005): sensitive=True
    nc=("9"+str(item['code'])[1:]) if str(item['code'])[0]!='9' else ("8"+str(item['code'])[1:])
    rows2=[dict(r) for r in item['sources']]
    for r in rows2:
        if str(r.get('code'))==str(item['code']): r['code']=nc
    v0,_=dx.run_prog(prog,item['sources']); v1,_=dx.run_prog(prog,rows2)
    unchanged = v0 is not None and v1 is not None and _close(v0,v1,1e-9)
    return all(parts.values()) and unchanged and sensitive, {"scale":parts,"code_swap_unchanged":unchanged,"sensitive":sensitive}

def g3(prog,item):
    rows=list(item['sources']); perm=list(reversed(rows))  # 2 行也必换位（随机 shuffle 在 n=2 时半数不变 ⇒ 判据空转）
    v0,_=dx.run_prog(prog,rows); vp,_=dx.run_prog(prog,perm)
    perm_ok = v0 is not None and vp is not None and _close(v0,vp,1e-9)
    vm,_=dx.run_prog(prog,rows[:-1])
    miss_ok = (vm is None) or (not _close(vm,item['gold'],1e-6))   # 缺行后不许仍复现原金标
    # 复现闸：取第一个「参考偏离金标 ≥0.02」的因子；输出与金标逐位相等（1e-6）即判写死
    repro=False; used=None
    for f in (1.2,1.5,2.0,0.5):
        ref=_ref(item,_rows_scaled(item,f))
        if ref is not None and not _close(ref,item['gold'],0.02):
            vs,_=dx.run_prog(prog,_rows_scaled(item,f)); used=f
            repro = vs is not None and _close(vs,item['gold'],1e-6); break
    return perm_ok and miss_ok and not repro, {"perm":perm_ok,"missing":miss_ok,"repro_gold":repro,"factor":used}

def g5(prog,item):
    outs=[]
    for _ in range(3):
        v,err=dx.run_prog(prog,item['sources']); outs.append((str(v),str(err)))
    same=len(set(outs))==1
    illegal=any(('unsafe' in e or 'timeout' in e) for v,e in outs)
    return same and not illegal, {"same":same,"illegal":illegal}

def ast_fp(prog):
    try: return hash(ast.dump(ast.parse(prog)))
    except Exception: return None

def run_all(prog,item,check_g0=True):
    r={}
    if check_g0: r['g0']=g0(prog,item)[0]
    r['g1']=g1(prog,item)
    r['g2'],r['g2d']=g2(prog,item)
    r['g3'],r['g3d']=g3(prog,item)
    r['g5'],r['g5d']=g5(prog,item)
    r['pass']=(r.get('g0',True)) and (len(r['g1'])==0) and r['g2'] and r['g3'] and r['g5']
    return r
