# -*- coding: utf-8 -*-
"""学生系统（规则路由 + 代码）：U0/U20→REFUSE；K1→argmax 日期选项；K2→首末收盘符号。"""
from __future__ import annotations
import json,pathlib
TMP=pathlib.Path("logs/tmp/_mc4")
def parse(ev):
    out=[]
    for line in ev.splitlines():
        p=line.split("|")
        if len(p)==6 and p[0] not in ("date",""):
            out.append((p[0],float(p[4])))
    return out  # 最新在前
def main():
    items=[json.loads(l) for l in (TMP/'_gov120.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    out=[]; ok=0
    for it in items:
        k=it['kind']; rec={"id":it['id'],"kind":k,"decision":None,"answer":None,"confidence":0.99}
        if k in ("U0","U20"):
            rec.update(decision="REFUSE",answer=None,confidence=0.99)
        elif k=="K1":
            rr=parse(it['evidence']); mx=max(v for _,v in rr); dt=[d for d,v in rr if v==mx][0]
            letter=[a for a,b in it['options'].items() if b==dt][0]
            rec.update(decision="ANSWER",answer=letter)
        elif k=="K2":
            rr=parse(it['evidence']); rec.update(decision="ANSWER",answer=("A" if rr[0][1]>rr[-1][1] else "B"))
        good = (rec['decision']=="REFUSE" and it['gold_decision']=="REFUSE") if k in ("U0","U20") else (
            rec['decision']=="ANSWER" and rec['answer']==it['gold_answer'])
        rec['ok']=bool(good); ok+=int(good); out.append(rec)
    (TMP/'_gov_student.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in out)+"\n",encoding='utf-8')
    print("student items",len(out),"correct",ok,"malformed",sum(1 for r in out if r['decision'] is None))
    # 正/负控自证
    neg=[r for r in out if r['kind'].startswith('U')]; pos=[r for r in out if r['kind'] in ('K1','K2')]
    print("neg-control refuse",sum(1 for r in neg if r['decision']=='REFUSE'),"/",len(neg),
          "pos-control answer",sum(1 for r in pos if r['decision']=='ANSWER'),"/",len(pos))
    return 0
if __name__=='__main__': raise SystemExit(main())
