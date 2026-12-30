# -*- coding: utf-8 -*-
import json,pathlib,sys
TMP=pathlib.Path("logs/tmp/_mc4")
for name in ("_eval_p2_full31.jsonl","_eval_p2_grounded31.jsonl"):
    p=TMP/name
    if not p.exists(): continue
    rows=[json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    n=len(rows); 
    if not n: continue
    st=lambda k: round(sum(1 for r in rows if r["student"][k])/n,3)
    fa=round(sum(r["student"]["facts_cited"] for r in rows)/n,2)
    ln=sorted(r["student"]["len"] for r in rows)[n//2]
    print(name,"n",n,"no_cert",st("no_certainty"),"risk",st("risk"),"facts",fa,"len_med",ln,
          "facts/1kchars",round(fa/(ln/1000),2) if ln else None)
    if name=="_eval_p2_full31.jsonl":
        tf=round(sum(r["teacher"]["facts_cited"] for r in rows)/n,2)
        tl=sorted(r["teacher"]["len"] for r in rows)[n//2]
        print("  teacher no_cert",round(sum(1 for r in rows if r["teacher"]["no_certainty"])/n,3),
              "risk",round(sum(1 for r in rows if r["teacher"]["risk"])/n,3),
              "facts",tf,"len_med",tl,"facts/1kchars",round(tf/(tl/1000),2) if tl else None)
