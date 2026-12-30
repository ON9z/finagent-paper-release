# -*- coding: utf-8 -*-
"""选股能力面共用：提示词 + 解析 + 计分（主指标=top5 前向收益 − 池均值，百分点；次=池内 RankIC）。"""
from __future__ import annotations
import json,re,math
SYS=("你是严谨的 A 股分析助手。给定 30 只候选（代码/名称/行业/收盘价/PE_TTM/PB/总市值(亿)/成交额(亿)/当日涨跌(%)/ROE/净利率(%)/营收增速(%)/净利增速(%)），"
     "请从中选出你最看好的 5 只并排序。只输出一个 JSON：{\"picks\":[\"代码1\",\"代码2\",\"代码3\",\"代码4\",\"代码5\"],"
     "\"reasons\":{\"代码1\":\"一句话理由\",...}}。理由须基于给定数据；仅供研究，不构成投资建议。不要输出其他文字。")
def build_user(it):
    lines=["|代码|名称|行业|收盘|PE_TTM|PB|总市值(亿)|成交额(亿)|当日涨跌%|ROE|净利率%|营收增速%|净利增速%|",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in it['pool']:
        def f(v): return '' if v is None else str(v)
        lines.append(f"|{r['code']}|{r['name']}|{r['industry']}|{f(r['close'])}|{f(r['pe_ttm'])}|{f(r['pb'])}|{f(r['total_mv_yi'])}|{f(r['amount_yi'])}|{f(r['change_pct'])}|{f(r['roe_avg'])}|{f(r['net_margin'])}|{f(r['revenue_growth'])}|{f(r['profit_growth'])}|")
    return f"日期：{it['date']}。\n\n"+"\n".join(lines)+"\n\n请选 5 只并排序（只输出 JSON）。"
def parse_picks(text, pool_codes):
    if not text: return None,'empty'
    m=re.search(r"\{.*\}",text,re.S)
    cands=[m.group(0)] if m else []
    # 也尝试从 picks 数组正则
    for c in cands:
        try:
            j=json.loads(c); picks=j.get('picks')
        except Exception:
            mm=re.search(r'"picks"\s*:\s*\[(.*?)\]',c,re.S)
            picks=re.findall(r'"(\d{6})"',mm.group(1)) if mm else None
        if isinstance(picks,list):
            p=[str(x).strip() for x in picks if str(x).strip()]
            p=[x for x in p if x in pool_codes]
            # 去重保序
            seen=[]; [seen.append(x) for x in p if x not in seen]
            if len(seen)==5: return seen,None
            return seen,f'picks_invalid:{len(seen)}'
    return None,'no_json'
def score(item,picks):
    fwd=item['fwd_ret']
    valid={k:v for k,v in fwd.items() if v is not None}
    if not picks or len(picks)!=5: return {"ok":False}
    vals=[fwd.get(c) for c in picks]
    if any(v is None for v in vals): return {"ok":False,"note":"pick_missing_fwd"}
    top5=sum(vals)/5.0
    excess=round(top5-item['pool_mean_fwd'],3)
    # 池内 RankIC：选中排名 1..5 → 名次分 5..1；未选 0；与 fwd 的 Spearman
    all_codes=list(fwd.keys())
    sel_rank={c:(5-i) for i,c in enumerate(picks)}  # 第一名 5 分
    xs=[sel_rank.get(c,0) for c in all_codes if fwd[c] is not None]
    ys=[fwd[c] for c in all_codes if fwd[c] is not None]
    def rank(v):
        order=sorted(range(len(v)),key=lambda i:v[i]); r=[0]*len(v)
        i=0
        while i<len(order):
            j=i
            while j+1<len(order) and v[order[j+1]]==v[order[i]]: j+=1
            for k in range(i,j+1): r[order[k]]=(i+j)/2.0+1
            i=j+1
        return r
    try:
        rx=rank(xs); ry=rank(ys); n=len(xs)
        mx=sum(rx)/n; my=sum(ry)/n
        cov=sum((a-mx)*(b-my) for a,b in zip(rx,ry)); vx=sum((a-mx)**2 for a in rx); vy=sum((b-my)**2 for b in ry)
        ric=cov/math.sqrt(vx*vy) if vx>0 and vy>0 else 0.0
    except Exception:
        ric=None
    pool_top5=sorted([v for v in valid.values()],reverse=True)[:5]
    hit=sum(1 for c in picks if fwd[c] in pool_top5)
    return {"ok":True,"top5_fwd":round(top5,3),"excess":excess,"rankic":round(ric,3) if ric is not None else None,"hit_top5":hit}
