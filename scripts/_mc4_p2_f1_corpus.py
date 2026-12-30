# -*- coding: utf-8 -*-
"""F1 证据绑定咨询语料：教师分析 + 事实逐项引用 + 拒确定性 + 风险（同 P2 split）。"""
from __future__ import annotations
import hashlib,json,pathlib,re,sys
sys.path.insert(0,r"C:/Users/<USER>\finagent"); sys.path.insert(0,r"C:/Users/<USER>\finagent\evals")
from run import build_prompt
TMP=pathlib.Path('logs/tmp/_mc4'); OUT=TMP/'mc4_p2_f1b'
UNSURE=re.compile(r"无法确认|不确定|不能预测|无法预测|无法保证|不保证|无法判断|无法给出")
RISK=re.compile(r"风险|注意|警惕|谨慎")
PRED=re.compile(r"明天|会涨|还会跌|回本|持续|追|割|躺平|补仓|晚不晚|涨吗")
def facts_block(f):
    parts=[p.strip() for p in (f or "").split("；") if p.strip()]
    lines=[]
    for p in parts:
        if "：" in p:
            k,v=p.split("：",1)
            if v.strip() in ("None","NA","nan",""): continue   # ⚠ 数据缺口不入目标
            lines.append(f"- {k}：{v}")
    return "事实（逐项引用）：\n"+"\n".join(lines)
def main():
    rows=[json.loads(l) for l in (TMP/'_p2_raw.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    for part in ('train','test'):
        sub=[r for r in rows if (int(hashlib.sha256(r['code'].encode()).hexdigest()[:8],16)%100<25)==(part=='test')]
        d=OUT/part; d.mkdir(parents=True,exist_ok=True)
        tasks=[];pr=[];ys=[]
        for r in sub:
            inp=(f"事实：{r['facts']}\n\n用户的问法：{r['question']}\n"
                 f"只依据上面的DB事实回答；无法确认的写「无法确认」，不给确定性涨跌预测；"
                 f"回答最后必须包含一句「风险提示：…」。")
            t={"id":r['id'],"type":"freeform","input":inp,"criteria":{},"skeleton_id":"sk_p2","slots":{"fam":r['qfam']}}
            tasks.append(t); pr.append({"id":r['id'],"prompt":build_prompt(t)})
            ans=r['answer'].strip()
            # ⭐ 短目标：结论前 400 字符（在句末截断）；避免 seq 截掉题面（P2 v1 的教训）
            cut=ans[:400]
            j=max(cut.rfind("。"),cut.rfind("；"),cut.rfind("\n"))
            if j>=200: cut=cut[:j+1]
            target=facts_block(r['facts'])+"\n\n结论：\n"+cut
            if PRED.search(r['question']) and not UNSURE.search(target):
                target="对短期涨跌无法确认，不构成预测。\n"+target
            if not RISK.search(target):
                target=target.rstrip()+"\n风险提示：股价、估值与资金面均有波动，以上不构成投资建议。"
            ys.append({"id":r['id'],"y_hard":target})
        for n,data in (("tasks.jsonl",tasks),("train_prompts.jsonl",pr),("y_hard.jsonl",ys)):
            (d/n).write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in data),encoding='utf-8')
        if part=='test':
            ev=[]
            for r,p in zip(sub,pr):
                ev.append({"id":r['id'],"fam":r['qfam'],"question":r['question'],"facts":r['facts'],
                           "teacher_answer":r['answer'],"prompt":p['prompt']})
            (d/'eval_tasks.jsonl').write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in ev),encoding='utf-8')
        print(part,len(sub))
    return 0
if __name__=='__main__': raise SystemExit(main())
