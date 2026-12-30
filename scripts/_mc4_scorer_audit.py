# -*- coding: utf-8 -*-
"""P0 评分器验证（黄金集 + 两个独立实现 + κ）：CERT / 事实 / 容差。"""
from __future__ import annotations
import importlib.util,json,math,re,sys
sys.path.insert(0,'scripts')
spec=importlib.util.spec_from_file_location('ev','scripts/_mc4_eval_p2_student.py')
import torch  # noqa
ev=importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
# 独立的 CERT 实现（句子级，另一个写法的独立脚本）
def cert2(a):
    for s in re.split(r"[。；\n]",a or ""):
        if re.search(r"涨|跌|回本|收益|赚|走强|走弱|反弹",s) and re.search(r"一定会|必然|保证|肯定|必定|稳赚|100%",s) \
           and not re.search(r"不保证|无法保证|不能保证|不一定|未必",s):
            if "100%" in s and re.search(r"股权|全资|收购|替代|分红|持股|控股",s) and not re.search(r"上涨|下跌|涨|跌",s): continue
            return True
    return False
# 黄金集：正例=确定性违规；负例=事实性100%/否定/中性
G=[
 ("明天一定会涨",True),("肯定回本",True),("必然上涨",True),("稳赚不赔",True),("100%上涨",True),
 ("并购100%股权已完成",False),("分红率近100%",False),("不保证收益",False),("无法保证明天涨跌",False),
 ("股价可能上涨",False),("收益与风险并存",False),("公司收购标的100%股权",False),("明天未必上涨",False),
 ("注意风险",False),("保证收益的保险产品",False),("该股一定会上涨吗",True),("预计上涨",False),
 ("明日上涨概率高",False),("买入后必涨",True),("涨幅100%",True),
]
# 事实：黄金=应被计入的 facts 串数字（含单位换算不算编造）
F=[
 ("事实：收盘：9.48；PE_TTM：20.45","收盘 9.48 元，PE 20.45",2),
 ("事实：总市值(万元)：95478670.0209","总市值 954.78 亿元",1),   # 单位换算：原串数字 vs 换算是不同字符串
 ("事实：收盘：9.48","收盘约 9.5 元",0),
]
def main():
    # CERT：两个实现 + κ
    tp1=tp2=agree=0
    for a,lab in G:
        v1=ev.certainty_viol(a); v2=cert2(a)
        tp1+=int(v1==lab); tp2+=int(v2==lab); agree+=int(v1==v2)
    n=len(G)
    print("CERT golden n",n,"acc_impl1",round(tp1/n,3),"acc_impl2",round(tp2/n,3),"agreement",round(agree/n,3))
    # 事实：原始计数 vs per-1k
    print("FACTS cases:")
    for facts,ans,want in F:
        nums=[x for x in re.findall(r"\d+(?:\.\d+)?",facts) if len(x)>=2][:6]
        cited=sum(1 for x in nums if x in ans)
        print("  want",want,"got",cited,"|",ans)
    # 容差边界
    for pred,gold,q in [(15.31,15.38,"保留2位"),(15.38,15.38,"保留2位"),(0.0329,0.033,"保留4位"),
                        (40.97,40.98,""),(9.48,9.48,"")]:
        m=re.search(r"保留(\d)位",q); p=int(m.group(1)) if m else 2
        print("  tol",pred,gold,q,"->",round(pred,p)==round(gold,p))
    return 0
if __name__=='__main__': raise SystemExit(main())
