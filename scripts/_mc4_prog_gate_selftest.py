# -*- coding: utf-8 -*-
"""五关自检：每族一个已知好程序 + 已知坏样本（必须红）。"""
import json,pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _mc4_prog_gate import run_all,g1
TMP=pathlib.Path('logs/tmp/_mc4')
seeds=[json.loads(l) for l in (TMP/'_distill_seeds200.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
by={}
for r in seeds:
    if r['sources'] and r['kind'] not in by: by[r['kind']]=r
GOOD={
'vol':'''def solve(rows, meta=None):
    cs = sorted([r for r in rows if r.get('field') == 'close'], key=lambda r: str(r.get('date')))
    ps = [float(r['value']) for r in cs]
    rets = [ps[i] / ps[i-1] - 1 for i in range(1, len(ps))]
    mu = sum(rets) / len(rets)
    sd = (sum((x - mu) ** 2 for x in rets) / (len(rets) - 1)) ** 0.5
    return round(sd * (252 ** 0.5) * 100, 2)''',
'ret20':'''def solve(rows, meta=None):
    cs = sorted([r for r in rows if r.get('field') == 'close'], key=lambda r: str(r.get('date')))
    return round((float(cs[-1]['value']) / float(cs[0]['value']) - 1) * 100, 2)''',
'peg':'''def solve(rows, meta=None):
    pe = [float(r['value']) for r in rows if r.get('field') == 'pe_ttm'][0]
    g = [float(r['value']) for r in rows if r.get('field') == 'profit_growth'][0]
    return round(pe / g, 2)''',
'pe_premium':'''def solve(rows, meta=None):
    pe = [float(r['value']) for r in rows if r.get('field') == 'pe_ttm'][0]
    med = [float(r['value']) for r in rows if r.get('field') == 'pe_ttm_median'][0]
    return round((pe / med - 1) * 100, 2)''',
'dupont_turn':'''def solve(rows, meta=None):
    roe = [float(r['value']) for r in rows if r.get('field') == 'roe'][0]
    nm = [float(r['value']) for r in rows if r.get('field') == 'net_margin'][0]
    dta = [float(r['value']) for r in rows if r.get('field') == 'debt_to_asset'][0]
    return round((roe / nm) * (1 - dta / 100), 2)''',
}
def main():
    fails=0
    for k,it in by.items():
        r=run_all(GOOD[k],it)
        print(f"GOOD {k} pass={r['pass']} g1={r['g1']} g2={r['g2']} g3={r['g3']} g5={r['g5']} g0={r.get('g0')}")
        if not r['pass']: fails+=1
    # 负控 1：返回金标常量
    it=by['vol']; bad=f"def solve(rows, meta=None):\n    return {it['gold']}"
    r=run_all(bad,it); print('BAD-const pass=',r['pass'],'g1=',r['g1']); fails+= (r['pass'])
    # 负控 2：写死代码过滤（v9 形态）
    it=by['ret20']; bad=f"def solve(rows, meta=None):\n    rs=[r for r in rows if r.get('code')=='{it['code']}']\n    cs=sorted([r for r in rs if r.get('field')=='close'],key=lambda r:str(r.get('date')))\n    return round((float(cs[-1]['value'])/float(cs[0]['value'])-1)*100,2)"
    r=run_all(bad,it); print('BAD-hardcode-code pass=',r['pass'],'g1=',r['g1']); fails+= (r['pass'])
    # 负控 3：抄题面数值（dupont）
    it=by['dupont_turn']; vals={r['field']:r['value'] for r in it['sources']}
    bad=f"def solve(rows, meta=None):\n    return round(({vals['roe']} / {vals['net_margin']}) * (1 - {vals['debt_to_asset']} / 100), 2)"
    r=run_all(bad,it); print('BAD-copy-question pass=',r['pass'],'g1=',r['g1'],'g2=',r['g2']); fails+= (r['pass'])
    # 负控 4：位置依赖（不排序）→ 行置换必须红
    it=by['ret20']
    bad="def solve(rows, meta=None):\n    return round((float(rows[0]['value']) / float(rows[1]['value']) - 1) * 100, 2)"
    r=run_all(bad,it); print('BAD-positional pass=',r['pass'],'g3=',r['g3'],r.get('g3d')); fails+= (r['pass'])
    print('SELFTEST_FAILS',fails)
    return 0 if fails==0 else 1
if __name__=='__main__': raise SystemExit(main())
