# -*- coding: utf-8 -*-
"""v4 闸门：S（subject∧op）、E（答案）、选行失败数；按族与中期 n=20。"""
from __future__ import annotations
import json,pathlib,sys
def main():
    p=pathlib.Path(sys.argv[1]); rows=[json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    n=len(rows)
    if not n: print("no rows"); return 0
    S=sum(1 for r in rows if r["arms"]["open"]["span_exact"])/n
    E=sum(1 for r in rows if r["arms"]["open"]["final"])/n
    fail=sum(1 for r in rows if not r["arms"]["open"]["span_exact"])
    print(p.name,"n",n,"S",round(S,3),"E",round(E,3),"select_fail",fail)
    for k in sorted({r["kind"] for r in rows}):
        sub=[r for r in rows if r["kind"]==k]
        print(f"  {k:12s} S {sum(1 for r in sub if r['arms']['open']['span_exact'])/len(sub):.3f} "
              f"E {sum(1 for r in sub if r['arms']['open']['final'])/len(sub):.3f}")
    mid=rows[:20]
    if len(mid)==20:
        mS=sum(1 for r in mid if r["arms"]["open"]["span_exact"])/20
        mf=sum(1 for r in mid if not r["arms"]["open"]["span_exact"])
        print("MID n=20 S",round(mS,3),"select_fail",mf,"=> mid-stop" if (mS<0.72 or mf>4) else "=> mid-ok")
    return 0
if __name__=="__main__": raise SystemExit(main())
