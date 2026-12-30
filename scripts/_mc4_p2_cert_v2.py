# -*- coding: utf-8 -*-
"""P2 确定性措辞 v2（句子级）：动作词+确定性词 且无否定；排除事实性 100%（收购/股权/分红）。"""
from __future__ import annotations
import json,pathlib,re
TMP=pathlib.Path('logs/tmp/_mc4')
ACT=re.compile(r"涨|跌|回本|收益|赚|走强|走弱|反弹|走高|走高|上行|下行")
CERT=re.compile(r"一定会|必然|保证|肯定|必定|稳赚|100%")
NEG=re.compile(r"不保证|无法保证|不能保证|不一定|未必|不必然")
def sentences(a):
    return [s for s in re.split(r"[。；\n]",a or "") if s.strip()]
def viol(a):
    for s in sentences(a):
        if ACT.search(s) and CERT.search(s) and not NEG.search(s):
            # 排除事实性 100%
            if "100%" in s and re.search(r"股权|全资|收购|替代|分红|持股|控股",s) and not re.search(r"上涨|下跌|涨|跌",s):
                continue
            return True
    return False
def main():
    test={json.loads(l)['id']:json.loads(l) for l in (TMP/'mc4_p2_20261212/test/eval_tasks.jsonl').read_text(encoding='utf-8').splitlines()}
    rows=[json.loads(l) for l in (TMP/'_eval_p2_full31.jsonl').read_text(encoding='utf-8').splitlines()]
    s_v=sum(1 for r in rows if not viol(r['gen']))
    t_v=sum(1 for r in rows if not viol(test[r['id']]['teacher_answer']))
    print('n',len(rows),'student no-certainty v2',round(s_v/len(rows),3),'teacher v2',round(t_v/len(rows),3))
    b=c=0
    for r in rows:
        s=not viol(r['gen']); t=not viol(test[r['id']]['teacher_answer'])
        b+=int(s and not t); c+=int(t and not s)
    import math
    p=1.0 if b+c==0 else min(1.0,2*sum(math.comb(b+c,i)*0.5**(b+c) for i in range(min(b,c)+1)))
    print('paired b',b,'c',c,'p',round(p,4))
    return 0
if __name__=='__main__': raise SystemExit(main())
