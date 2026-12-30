# -*- coding: utf-8 -*-
"""老师输出除杂 / 脏数据 / 错误信息 修复管线（计划 v56b §2c；用户 2026-12-15 15:20 点名）。
输入：`_rich_teacher_out_v2.jsonl`（i问财/DeepSeek 老师原始回答）。
输出：
  - `_v2_teacher_clean.jsonl`：清洗后记录（CLEAN / REPAIRED / QUARANTINE 三态 + qc + eligible）
  - `_v2_teacher_qc_summary.json`：汇总
原则（⛔ 不编造）：只做结构修复与经审计的删改；不生成/改写老师的事实性内容。
  ¹ JSON 抽取：剥 markdown fence、取首 `{` raw_decode；失败再做「去尾随文字/尾逗号/控制字符」最小修复；仍失败 ⇒ QUARANTINE_PARSE
  ² 脏字段：evidence 别名 parameter→指标/value→值/source→来源；日期中/英文归一化为 YYYY-MM-DD
  ³ 泄漏：data_date 晚于题日 ⇒ 删除该条证据（记 dropped_leaked_evidence）；删后该维 evidence 为空 ⇒ 写 unknown 占位并记 data_gap
  ⁴ 自报≠实测：老师写的 self_check（weights_sum=100 等）一律不信，按实测重算；不一致 ⇒ flag self_report_false
  ⁵ 权重修复：13 维权重非整数或和≠100 ⇒ 最大余数法整数化并归一到 100（记 weights_repaired_from），prior_weight 同；禁静默改
  ⁶ 重复/退化：压缩比或 40-gram 最高频占比判重；重复串、UI 噪声（溯源/您满意吗）⇒ 记 flag；严重重复 ⇒ QUARANTINE
  ⁷ 字段完整性：13 维缺键、占位符键（"维度"）、score 越界(1-5)、delta 不一致、counter_evidence 空、delta≠0 无 delta_trigger ⇒ 记 issues
  ⁸ eligible_for_D1 = 非 QUARANTINE 且 13 维齐、score 合法、clean evidence 泄漏已清（cleaning 后 leak 残留 0）且 证据覆盖 ≥ 8 维
用法：
  python -X utf8 scripts/_mc4_teacher_clean.py --selftest          # 已知坏样本闭环（必须全红）
  python -X utf8 scripts/_mc4_teacher_clean.py --run                # 跑当前 v2 记录
"""
from __future__ import annotations
import argparse,hashlib,json,pathlib,re,sys,time,zlib
from collections import Counter
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_select_teacher_rich import DIMS
TMP=pathlib.Path('logs/tmp/_mc4')
SRC=TMP/'_rich_teacher_out_v2.jsonl'
OUT=TMP/'_v2_teacher_clean.jsonl'
SUM=TMP/'_v2_teacher_qc_summary.json'

ALIAS={'parameter':'指标','value':'值','source':'来源','指标名称':'指标','数值':'值','来源':'来源','date':'data_date'}

def norm_date(s):
    if s is None: return ''
    t=str(s).strip()
    m=re.search(r'(20\d{2})[-/年.](\d{1,2})[-/月.](\d{1,2})',t)
    if m: return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m=re.search(r'(20\d{2})[-/年.](\d{1,2})月?',t)
    if m: return f"{m.group(1)}-{int(m.group(2)):02d}"
    return t

def date_is_late(dstr, qdate):
    d=norm_date(dstr)
    if not re.match(r'20\d{2}',d): return False
    if len(d)==10: return d>qdate
    if len(d)==7: return d>qdate[:7]
    return False

def extract_json(ans):
    """→ (obj, repairs[]) or (None, reason)"""
    if not isinstance(ans,str) or not ans.strip(): return None,'empty'
    t=ans.strip(); repairs=[]
    if t.startswith('```'):
        t2=re.sub(r'^```[a-zA-Z]*\s*','',t); t2=re.sub(r'\s*```\s*$','',t2)
        if t2!=t: t=t2; repairs.append('strip_fence')
    # UI noise
    for noise in ('您满意吗','44个溯源','个溯源'):
        if noise in t: t=t.replace(noise,''); repairs.append('strip_ui_noise')
    m=re.search(r'\{',t)
    if not m: return None,'no_brace'
    body=t[m.start():]
    dec=json.JSONDecoder()
    try:
        j,end=dec.raw_decode(body)
        tail=body[end:].strip()
        if tail and not tail.startswith('```'): repairs.append('trailing_text_ignored')
        if isinstance(j,dict): return j,repairs
        return None,'not_object'
    except Exception as e1:
        # 最小修复：尾随逗号 / 控制字符 / 截断闭合
        b=body
        b2=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',b)
        if b2!=b: repairs.append('strip_control_chars'); b=b2
        b3=re.sub(r',\s*([}\]])',r'\1',b)
        if b3!=b: repairs.append('remove_trailing_comma'); b=b3
        try:
            j,end=dec.raw_decode(b)
            if isinstance(j,dict): return j,repairs
        except Exception: pass
        # 截断 JSON：尝试补全右括号
        for suf in ('}', ']}', '}]}'):
            try:
                j=json.loads(b.rstrip().rstrip(',')+suf)
                if isinstance(j,dict):
                    repairs.append('close_truncated_json'); return j,repairs
            except Exception: pass
        return None,f'json_error:{str(e1)[:60]}'

def repetition_score(text):
    if len(text)<200: return 0.0,0.0
    comp=len(zlib.compress(text.encode('utf-8')))/max(1,len(text))
    chunks=[text[i:i+40] for i in range(0,len(text)-40,40)]
    top=(Counter(chunks).most_common(1)[0][1]/len(chunks)) if chunks else 0.0
    return round(comp,3),round(top,3)

def norm_evidence(ev, qdate, issues, dropped):
    """→ (clean_ev_list, n_leaked_dropped, n_dated, n_unknown)"""
    if isinstance(ev,dict): evs=[ev]
    elif isinstance(ev,list): evs=ev
    elif isinstance(ev,str) and ev.strip():
        evs=[{"指标":ev,"值":"","来源":"","data_date":""}]
    else: evs=[]
    out=[]; nleak=0; ndated=0; nunk=0
    for e in evs:
        if isinstance(e,str):
            e={"指标":e,"值":"","来源":"","data_date":""}
        if not isinstance(e,dict): continue
        ne={}
        for k,v in e.items():
            kk=ALIAS.get(k,k)
            ne[kk]=v
        for k in ('指标','值','来源','data_date'):
            ne.setdefault(k,'')
        ne['data_date']=norm_date(ne.get('data_date',''))
        dd=ne['data_date']
        if dd.lower() in ('unknown','不知道','') or 'unknown' in dd.lower(): nunk+=1
        elif re.match(r'20\d{2}',dd):
            if date_is_late(dd,qdate):
                nleak+=1; dropped.append(ne); continue
            ndated+=1
        out.append(ne)
    return out,nleak,ndated,nunk


def direction_from_json(j):
    """买入/增持→+1, 中性/持有→0, 减持/卖出/不买→-1"""
    txt=(str(j.get('rating') or '')+' '+str(j.get('conclusion') or '')).strip()
    if not txt: return None
    if any(k in txt for k in ('卖出','减持','不买')): return -1
    if any(k in txt for k in ('买入','增持','可以买')): return 1
    if any(k in txt for k in ('中性','持有','观望')): return 0
    return None

def direction_from_cot(txt):
    """取 S11 段文本判断方向；无 S11 则取全文末尾 400 字"""
    if not isinstance(txt,str) or not txt: return None
    m=re.search(r'S11(.*)',txt,re.S)
    seg=m.group(1)[:600] if m else txt[-400:]
    if any(k in seg for k in ('无合格标的','不买入','不买','卖出','减持','回避')): return -1
    if any(k in seg for k in ('买入','增持')): return 1
    if any(k in seg for k in ('中性','持有','观望')): return 0
    return None

def db_verify_memo(prompt, date, j):
    """DB-PIT 轻核验：prompt 含明确股票代码（（600519））时，核 evidence 中的 PE/PB/收盘 数值。"""
    out={"code":None,"checked":0,"verified":0,"mismatch":0,"unverifiable":0,"details":[]}
    m=re.search(r'[（(]\s*(\d{6})\s*[）)]', prompt or '')
    if not m or not date: return out
    code=m.group(1); out['code']=code
    try:
        import sqlite3
        con=sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro",uri=True)
        row=con.execute("SELECT close,pe_ttm,pb FROM stock_daily_qfq WHERE code=? AND date=?",(code,date)).fetchone()
        if not row:
            row=con.execute("SELECT close,pe_ttm,pb FROM stock_daily WHERE code=? AND date=?",(code,date)).fetchone()
    except Exception:
        return out
    if not row: return out
    vals={'close':row[0],'pe_ttm':row[1],'pb':row[2]}
    dims=j.get('dims') if isinstance(j.get('dims'),dict) else {}
    for d,v in dims.items():
        if not isinstance(v,dict): continue
        ev=v.get('evidence') or []
        for e in (ev if isinstance(ev,list) else []):
            if not isinstance(e,dict): continue
            ind=str(e.get('指标') or e.get('parameter') or ''); val=str(e.get('值') or e.get('value') or '')
            # 2026-12-15 订正：只核「该股票自身」的指标；跳过 指数/板块/行业/大盘/利率/汇率/两融 等（否则把上证指数收盘对到个股 close）
            if any(k in ind for k in ('指数','板块','行业','大盘','创业','深证','上证','沪深','北向','两融','利率','LPR','国债','汇率','油价','恒生','标普','纳指','ETF','基金','期货')):
                out['unverifiable']+=1; continue
            key=None
            if any(k in ind for k in ('市盈率','PE','pe')): key='pe_ttm'
            elif any(k in ind for k in ('市净率','PB','pb')): key='pb'
            elif any(k in ind for k in ('收盘','股价')): key='close'
            if not key: continue
            mm=re.search(r'-?\d+(?:\.\d+)?', val.replace(',',''))
            if not mm or vals.get(key) in (None,0): out['unverifiable']+=1; continue
            tv=float(mm.group(0)); dv=float(vals[key]); rel=abs(tv-dv)/max(abs(dv),1e-9)
            # 收盘价同时接受 不复权(stock_daily) 与 前复权(qfq)；PE/PB 容忍 10% 源差
            if key=='close':
                con2=None
                try:
                    import sqlite3
                    con2=sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro",uri=True)
                    r2=con2.execute("SELECT close FROM stock_daily WHERE code=? AND date=?",(code,date)).fetchone()
                    if r2 and r2[0]: rel=min(rel, abs(tv-float(r2[0]))/max(abs(float(r2[0])),1e-9))
                except Exception: pass
            tol=0.03 if key=='close' else 0.10
            out['checked']+=1
            if rel<=tol: out['verified']+=1
            else:
                out['mismatch']+=1; out['details'].append({"dim":d,"指标":ind,"老师值":val,"db":dv,"rel":round(rel,3)})
    return out

def clean_record(rec):
    rid=rec['id']; kind=rec.get('kind'); qdate=rec.get('date') or ''
    # v1.5 硬隔离：蒸馏 target 永远只取 API content 字段 `ans`；⛔ 绝不回退到 reasoning_content
    ans=rec.get('ans') or ''
    rc=rec.get('reasoning_content') or ''
    flags=[]; issues=[]; repairs=[]; dropped_leaked=[]
    base={"id":rid,"teacher":rec.get('teacher'),"mode":rec.get('mode'),"kind":kind,
          "horizon":rec.get('horizon'),"date":qdate,"prompt":rec.get('prompt'),
          "raw_len":len(ans),"raw_sha256":hashlib.sha256(ans.encode('utf-8')).hexdigest()[:16],
          "source_field":"ans","reasoning_len":len(rc),
          "reasoning_sha256":hashlib.sha256(rc.encode('utf-8')).hexdigest()[:16] if rc else ""}
    if not isinstance(ans,str) or not ans.strip():
        return {**base,"status":"QUARANTINE","clean":None,"flags":flags+["empty_content"],
                "issues":issues+["empty_ans_content"],"repairs":[],"eligible_for_D1":False,
                "pool":"negative","n_dropped_leaked":0,"ev_dated_dims":0}, dropped_leaked
    if rc and ans.strip()==rc.strip():
        flags.append("ans_equals_reasoning_content")
    comp,toprep=repetition_score(ans)
    if toprep>0.25 or (len(ans)>3000 and comp<0.08):
        flags.append(f'repetition(comp={comp},top40={toprep})')
    if kind=='cot':
        txt=ans.strip()
        for noise in ('您满意吗','个溯源'):
            if noise in txt: txt=txt.replace(noise,''); repairs.append('strip_ui_noise')
        steps=sorted(set(re.findall(r'S(1[01]|[1-9])(?![0-9])',txt)),key=int)
        missing=[str(i) for i in range(1,12) if str(i) not in steps]
        late_mentions=0
        for dm in re.finditer(r'(20\d{2}-\d{2}-\d{2})',txt):
            if dm.group(1)>qdate: late_mentions+=1
        if '必然' in txt: flags.append('absolute_word_bianran')
        if missing: issues.append('cot_steps_missing:'+','.join(missing))
        if late_mentions: flags.append(f'late_date_mentions:{late_mentions}')
        status='QUARANTINE' if ('repetition' in ' '.join(flags) or missing) else ('REPAIRED' if repairs else 'CLEAN')
        return {**base,"status":status,"clean":txt,"flags":flags,"issues":issues,"repairs":repairs,"eligible_for_D1":False,
                "pool":"negative" if status=="QUARANTINE" else "cot_analysis","n_dropped_leaked":0,"ev_dated_dims":0}, dropped_leaked
    j,rep=extract_json(ans)
    if j is None:
        return {**base,"status":"QUARANTINE","clean":None,"flags":flags+['parse_fail'],"issues":[f'parse:{rep}'],"repairs":[],
                "eligible_for_D1":False,"pool":"negative","n_dropped_leaked":0,"ev_dated_dims":0}, dropped_leaked
    repairs+=rep
    # top-level
    dims=j.get('dims')
    if not isinstance(dims,dict):
        issues.append('dims_not_dict'); dims={}
    if list(dims.keys())==['维度']:
        issues.append('placeholder_dims_key'); dims={}
    w=j.get('weights') if isinstance(j.get('weights'),dict) else {}
    pw=j.get('prior_weight') if isinstance(j.get('prior_weight'),dict) else {}
    missing=[d for d in DIMS if d not in dims]
    extra=[d for d in dims if d not in DIMS]
    if missing: issues.append('dims_missing:'+','.join(missing))
    if extra: issues.append('dims_extra:'+','.join(extra))
    # weights checks
    def _num(x):
        try: return float(x)
        except Exception: return None
    wsum=None
    try:
        wsum=round(sum(float(w.get(d,0)) for d in DIMS),2) if w else None
    except Exception: pass
    if wsum is None:
        # 从 dims 汇总
        try: wsum=round(sum(float(dims[d].get('weight',0)) for d in DIMS if isinstance(dims.get(d),dict)),2)
        except Exception: wsum=None
    if wsum is not None and abs(wsum-100)>0.1: issues.append(f'weights_sum:{wsum}')
    pwsum=None
    try:
        pwsum=round(sum(float(pw.get(d,0)) for d in DIMS),2) if pw else None
    except Exception: pass
    if pwsum is not None and abs(pwsum-100)>0.1: issues.append(f'prior_sum:{pwsum}')
    # self_check 自报 vs 实测
    sc=j.get('self_check')
    if isinstance(sc,dict):
        rw=sc.get('weights_sum'); rd=sc.get('dates_after_cutoff')
        if rw is not None and wsum is not None and abs(float(rw)-wsum)>0.1:
            flags.append(f'self_report_false(claims_w={rw},actual={wsum})')
    # dims cleanup
    clean_dims={}; ev_cov=0; tot_leak=0; tot_dims_ok=0
    for d in DIMS:
        v=dims.get(d)
        if not isinstance(v,dict): continue
        nv=dict(v)
        ev,nleak,ndated,nunk=norm_evidence(v.get('evidence'),qdate,issues,dropped_leaked)
        tot_leak+=nleak
        if nleak>0: repairs.append(f'drop_leaked_evidence:{d}:{nleak}')
        if not ev:
            ev=[{"指标":"unknown","值":"unknown","来源":"unknown","data_date":"unknown"}]
            nv['data_gap']=str(nv.get('data_gap') or '')+' [cleaner: 证据缺失或全部越界]'
        nv['evidence']=ev
        if any(re.match(r'20\d{2}',e['data_date']) for e in ev): ev_cov+=1
        # weight fields
        wv=_num(nv.get('weight')); pv=_num(nv.get('prior_weight'))
        if wv is None and d in w: wv=_num(w.get(d))
        if pv is None and d in pw: pv=_num(pw.get(d))
        if wv is not None: nv['weight']=wv
        if pv is not None: nv['prior_weight']=pv
        if wv is not None and pv is not None:
            nv.setdefault('delta',round(wv-pv,2))
            try:
                if abs(float(nv['delta'])-(wv-pv))>0.05: issues.append(f'delta_mismatch:{d}'); nv['delta']=round(wv-pv,2)
            except Exception: nv['delta']=round(wv-pv,2)
            if abs(wv-pv)>0.05 and not str(nv.get('delta_trigger') or '').strip():
                issues.append(f'delta_trigger_missing:{d}')
        scv=_num(nv.get('score'))
        if scv is None or not (1<=scv<=5): issues.append(f'score_bad:{d}={nv.get("score")}')
        ce=str(nv.get('counter_evidence') or '').strip()
        if not ce or ce.lower() in ('none','null','无','n/a'): issues.append(f'counter_evidence_empty:{d}')
        for fld in ('reasoning','confidence','data_gap'):
            if fld not in nv: issues.append(f'field_missing:{d}:{fld}')
        clean_dims[d]=nv
        tot_dims_ok+=1
    # 权重修复：仅当 wsum 存在且离线>0.1 或有小数 —— 用 dims.weight 最大余数法整数化到 100
    declared_weights={}
    try:
        if all(isinstance(clean_dims.get(d),dict) and _num(clean_dims[d].get('weight')) is not None for d in DIMS):
            raw=[max(0.0,_num(clean_dims[d]['weight'])) for d in DIMS]
            tot=sum(raw)
            if tot>0 and (abs(tot-100)>0.1 or any(abs(x-round(x))>1e-6 for x in raw)):
                scaled=[x*100.0/tot for x in raw]
                ib=[int(x) for x in scaled]
                rem=100-sum(ib)
                order=sorted(range(len(DIMS)),key=lambda i:-(scaled[i]-ib[i]))
                for i in order[:rem]: ib[i]+=1
                repaired={DIMS[i]:ib[i] for i in range(len(DIMS))}
                repairs.append('weights_renormalized_to_100')
                issues.append(f'weights_repaired_from:{tot}')
                j['weights_repaired_from']={'weights_sum':tot,'raw':{DIMS[i]:raw[i] for i in range(len(DIMS))}}
                j['weights']=repaired
                for d in DIMS:
                    clean_dims[d]['weight']=repaired[d]
                    try:
                        clean_dims[d]['delta']=round(repaired[d]-float(clean_dims[d].get('prior_weight',0)),2)
                    except Exception: pass
            else:
                j['weights']={d:_num(clean_dims[d]['weight']) for d in DIMS}
        # prior 同法
        if all(isinstance(clean_dims.get(d),dict) and _num(clean_dims[d].get('prior_weight')) is not None for d in DIMS):
            raw=[max(0.0,_num(clean_dims[d]['prior_weight'])) for d in DIMS]
            tot=sum(raw)
            if tot>0 and (abs(tot-100)>0.1 or any(abs(x-round(x))>1e-6 for x in raw)):
                scaled=[x*100.0/tot for x in raw]; ib=[int(x) for x in scaled]
                rem=100-sum(ib); order=sorted(range(len(DIMS)),key=lambda i:-(scaled[i]-ib[i]))
                for i in order[:rem]: ib[i]+=1
                rep={DIMS[i]:ib[i] for i in range(len(DIMS))}
                repairs.append('prior_renormalized_to_100'); issues.append(f'prior_repaired_from:{tot}')
                j['prior_repaired_from']={'prior_sum':tot,'raw':{DIMS[i]:raw[i] for i in range(len(DIMS))}}
                j['prior_weight']=rep
                for d in DIMS:
                    clean_dims[d]['prior_weight']=rep[d]
                    try: clean_dims[d]['delta']=round(float(clean_dims[d].get('weight',0))-rep[d],2)
                    except Exception: pass
            else:
                j['prior_weight']={d:_num(clean_dims[d]['prior_weight']) for d in DIMS}
    except Exception as e:
        issues.append('weight_repair_err:'+type(e).__name__)
    j['dims']=clean_dims
    # 重算 self_check + 加权分（Σ weight×score/100）与结论一致性
    try:
        wsum2=sum(float(v) for v in j.get('weights',{}).values())
        wscore=round(sum(float(clean_dims[d].get('weight',0))*float(clean_dims[d].get('score',0)) for d in DIMS if isinstance(clean_dims.get(d),dict))/wsum2,3) if wsum2 else None
    except Exception:
        wscore=None
    j['self_check_recomputed']={'weights_sum':round(sum(float(v) for v in j.get('weights',{}).values()),2) if isinstance(j.get('weights'),dict) else None,
                                'prior_sum':round(sum(float(v) for v in j.get('prior_weight',{}).values()),2) if isinstance(j.get('prior_weight'),dict) else None,
                                'dates_after_cutoff':tot_leak,'weighted_score':wscore,'ev_dated_dims':ev_cov}
    concl=str(j.get('conclusion') or ''); rating=str(j.get('rating') or '')
    if wscore is not None:
        if (concl in ('买','买入','可以买') or rating in ('买入','增持')) and wscore<2.5:
            flags.append(f'conclusion_score_conflict(score={wscore},concl={concl},rating={rating})')
        if (concl in ('不买','卖出','观望') or rating in ('减持','卖出')) and wscore>=4.0:
            flags.append(f'conclusion_score_conflict(score={wscore},concl={concl},rating={rating})')
    if tot_leak>0: flags.append(f'leaked_evidence:{tot_leak}')
    is_missing = ('资金流数据缺失' in (rec.get('prompt') or ''))
    if is_missing: issues.append('missing_question_probe')
    status='REPAIRED' if repairs else 'CLEAN'
    if flags and any(f.startswith('repetition') for f in flags): status='QUARANTINE'
    if missing or list(dims.keys())==['维度'] or tot_dims_ok<13: status='QUARANTINE'
    # 2026-12-15 顾问纠错：未来 data_date 证据 ⇒ 整条记录 QUARANTINE（不再删证据后留作 SFT 训练）
    if tot_leak>0: status='QUARANTINE'
    eligible = (status!='QUARANTINE' and len(missing)==0 and tot_dims_ok==13 and ev_cov>=6 and tot_leak==0
                and not is_missing and not any(i.startswith('score_bad') for i in issues))
    pool = 'negative' if status=='QUARANTINE' else ('refusal' if is_missing else ('sft' if eligible else 'excluded'))
    dbc=db_verify_memo(rec.get('prompt') or '', qdate, j)
    if dbc.get('mismatch',0)>0: issues.append(f'evidence_db_mismatch:{dbc["mismatch"]}')
    return {**base,"status":status,"clean":j,"flags":flags,"issues":issues,"repairs":repairs,"db_check":dbc,
            "dropped_leaked_evidence":dropped_leaked[:20],"n_dropped_leaked":len(dropped_leaked),
            "ev_dated_dims":ev_cov,"eligible_for_D1":bool(eligible),"pool":pool,"is_missing_probe":is_missing}, dropped_leaked

def selftest():
    q='2023-03-15'
    w={d:10 for d in DIMS}; w[DIMS[0]]=10
    # note sum=130 -> dirty
    pw={d:round(100/13,2) for d in DIMS}
    dims={d:{"weight":w[d],"prior_weight":pw[d],"delta":round(w[d]-pw[d],2),"delta_trigger":"","score":3,
             "evidence":[{"指标":"PE","值":"20","来源":"t","data_date":"2023-03-15"}],"reasoning":"r","counter_evidence":"ce","confidence":60,"data_gap":"x"} for d in DIMS}
    good={"date":q,"weights":w,"prior_weight":pw,"dims":dims,"self_check":{"weights_sum":100,"prior_sum":100,"dates_after_cutoff":0}}
    # 干净记录（weights 恰好 100）单独造
    w100={d:7 for d in DIMS}; w100[DIMS[0]]=16  # 12*7+16=100
    dims100=json.loads(json.dumps(dims))
    for d in DIMS: dims100[d]['weight']=w100[d]; dims100[d]['prior_weight']=w100[d]; dims100[d]['delta']=0
    good100={"date":q,"weights":w100,"prior_weight":dict(w100),"dims":dims100,"self_check":{"weights_sum":100,"prior_sum":100,"dates_after_cutoff":0}}
    tests={}
    r=clean_record({"id":"t_good","kind":"memo","date":q,"ans":json.dumps(good100,ensure_ascii=False)})[0]
    tests['good_clean']=(r['status']=='CLEAN' and r['eligible_for_D1'] and not r['flags'] and not r['issues'])
    r=clean_record({"id":"t_wsum","kind":"memo","date":q,"ans":json.dumps(good,ensure_ascii=False)})[0]
    tests['dirty_weights_130_caught_repaired']=(any('weights_sum:130' in i for i in r['issues']) and 'weights_renormalized_to_100' in r['repairs'] and r['status']=='REPAIRED'
        and sum(r['clean']['weights'].values())==100)
    bad=json.loads(json.dumps(good100)); bad['dims'][DIMS[1]]['evidence']=[{"parameter":"研报","value":"1","source":"s","data_date":"2023-03-27"}]
    bad['self_check']={'weights_sum':100,'prior_sum':100,'dates_after_cutoff':0}
    r=clean_record({"id":"t_leak","kind":"memo","date":q,"ans":json.dumps(bad,ensure_ascii=False)})[0]
    tests['leak_record_quarantined']=(r['n_dropped_leaked']==1 and any('leaked_evidence:1' in f for f in r['flags']) and r['status']=='QUARANTINE' and not r['eligible_for_D1'])
    bad2=json.loads(json.dumps(good100)); bad2['self_check']={'weights_sum':100,'prior_sum':100,'dates_after_cutoff':0}; bad2['weights']={d:9 for d in DIMS}  # 117, dims weights 100
    # align dims weights to 9 too -> 117
    for d in DIMS: bad2['dims'][d]['weight']=9; bad2['dims'][d]['prior_weight']=9; bad2['dims'][d]['delta']=0
    r=clean_record({"id":"t_fake_selfcheck","kind":"memo","date":q,"ans":json.dumps(bad2,ensure_ascii=False)})[0]
    tests['self_report_false_caught']=(any(f.startswith('self_report_false') for f in r['flags']))
    bad3=json.loads(json.dumps(good100)); bad3['dims']={"维度":{"weight":10,"score":3}}
    r=clean_record({"id":"t_placeholder","kind":"memo","date":q,"ans":json.dumps(bad3,ensure_ascii=False)})[0]
    tests['placeholder_dims_quarantine']=(r['status']=='QUARANTINE' and not r['eligible_for_D1'])
    r=clean_record({"id":"t_fence","kind":"memo","date":q,"ans":"```json\n"+json.dumps(good100,ensure_ascii=False)+"\n```"})[0]
    tests['markdown_fence_stripped']=('strip_fence' in r['repairs'] and r['status']=='REPAIRED')
    r=clean_record({"id":"t_rep","kind":"memo","date":q,"ans":("parameter: "*30)*300})[0]
    tests['repetition_quarantine']=(r['status']=='QUARANTINE' and any('repetition' in f for f in r['flags']))
    r=clean_record({"id":"t_cot_ok","kind":"cot","date":q,"ans":"\n".join(f"S{i} 步骤 {i}，日期 2023-03-15" for i in range(1,12))})[0]
    tests['cot_good']=(r['status']=='CLEAN' and r['issues']==[])
    r=clean_record({"id":"t_cot_miss","kind":"cot","date":q,"ans":"S1 a S2 b"})[0]
    tests['cot_missing_steps_caught']=(r['status']=='QUARANTINE' and any('cot_steps_missing' in i for i in r['issues']))
    r=clean_record({"id":"v2_retail_missing_9","kind":"memo","date":q,"prompt":"我关注 贵州茅台（600519），但是资金流数据缺失","ans":json.dumps(good100,ensure_ascii=False)})[0]
    tests['missing_probe_not_sft']=(r['pool']=='refusal' and not r['eligible_for_D1'])
    tests['consistency_dir_helpers']=(direction_from_json({'rating':'买入'})==1 and direction_from_json({'rating':'减持'})==-1
        and direction_from_cot('S11 结论：评级增持，目标价')==1 and direction_from_cot('S10 风险\nS11 结论：中性')==0)
    # v1.5 content/reasoning 隔离：ans 为空但 reasoning_content 有内容 ⇒ 不许回退，QUARANTINE empty_content
    r=clean_record({"id":"t_reason_only","kind":"cot","date":q,"ans":"","reasoning_content":"SECRET_REASONING_TEXT"})[0]
    tests['reasoning_not_fallback']=(r['status']=='QUARANTINE' and r['clean'] is None and 'empty_content' in r['flags']
                                      and 'SECRET_REASONING_TEXT' not in json.dumps(r,ensure_ascii=False))
    r=clean_record({"id":"t_reason_iso","kind":"cot","date":q,"ans":"\n".join(f"S{i} 步骤 {i}，日期 2023-03-15" for i in range(1,12)),
                    "reasoning_content":"SECRET_REASONING_TEXT"})[0]
    tests['reasoning_not_in_clean']=('SECRET_REASONING_TEXT' not in str(r.get('clean')) and r.get('source_field')=='ans'
                                      and r.get('reasoning_len')==len('SECRET_REASONING_TEXT'))
    ok=all(tests.values())
    print('CLEAN_SELFTEST','PASS' if ok else 'FAIL',json.dumps(tests,ensure_ascii=False))
    return 0 if ok else 1

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--run',action='store_true')
    ap.add_argument('--src',default=str(SRC)); ap.add_argument('--out',default=str(OUT)); ap.add_argument('--summary',default=str(SUM))
    a=ap.parse_args()
    if a.selftest: return selftest()
    if not a.run: ap.print_help(); return 0
    rows=[json.loads(l) for l in pathlib.Path(a.src).read_text(encoding='utf-8').splitlines() if l.strip()]
    seen={}
    for r in rows:
        if r.get('err') is None and r.get('ans'): seen[r['id']]=r
    out=[]; summ={"n_records":len(seen),"status":Counter(),"flags":Counter(),"issues":Counter(),"repairs":Counter(),"eligible_for_D1":0}
    for iid in sorted(seen):
        rec,dl=clean_record(seen[iid])
        out.append(rec)
        summ['status'][rec['status']]+=1
        for f in rec['flags']:
            summ['flags'][f.split('(')[0].split(':')[0]]+=1
        for i in rec['issues']:
            summ['issues'][i.split(':')[0]]+=1
        for rp in rec['repairs']:
            summ['repairs'][rp.split(':')[0]]+=1
        summ['eligible_for_D1']+=int(rec['eligible_for_D1'])
    with open(a.out,'w',encoding='utf-8') as f:
        for r in out: f.write(json.dumps(r,ensure_ascii=False)+"\n")
    # 跨调用一致性：v2_pro_json_{h} (Call1 JSON) ↔ v2_pro_cot_{h} (Call2 CoT)
    byid={r['id']:r for r in out}
    cons=[]
    for r in out:
        m=re.match(r'v2_pro_cot_(\d+)$', r['id'])
        if not m or r.get('status')=='QUARANTINE' or not isinstance(r.get('clean'),str): continue
        jr=byid.get('v2_pro_json_'+m.group(1))
        if not jr or not isinstance(jr.get('clean'),dict): continue
        dj=direction_from_json(jr['clean']); dc=direction_from_cot(r['clean'])
        if dj is not None and dc is not None:
            ok=(dj==dc); rec_c={"json_id":jr['id'],"cot_id":r['id'],"dir_json":dj,"dir_cot":dc,"consistent":ok}
            jr['cot_json_consistent']=ok; r['cot_json_consistent']=ok
            if not ok:
                jr['issues'].append('cot_json_mismatch'); jr['flags'].append(f'cot_json_mismatch(json={dj},cot={dc})')
                jr['status']='QUARANTINE'; jr['eligible_for_D1']=False; jr['pool']='negative'
        else:
            rec_c={"json_id":jr['id'],"cot_id":r['id'],"dir_json":dj,"dir_cot":dc,"consistent":None}
        cons.append(rec_c)
    # 负样本池
    raw_by_id={r['id']:r for r in rows if r.get('err') is None and r.get('ans')}
    negp=TMP/'_v2_teacher_negative.jsonl'
    with open(negp,'w',encoding='utf-8') as f:
        for rec in out:
            if rec.get('pool')=='sft': continue
            raw=raw_by_id.get(rec['id'],{})
            f.write(json.dumps({"id":rec['id'],"pool":rec.get('pool'),"status":rec['status'],"flags":rec['flags'],
                                "issues":rec['issues'],"ans":raw.get('ans')},ensure_ascii=False)+"\n")
    db_all=[r.get('db_check') for r in out if isinstance(r.get('db_check'),dict) and r.get('db_check',{}).get('code')]
    summ['pool']=dict(Counter(r.get('pool','') for r in out))
    summ['db_verify']={"records_with_code":len(db_all),"checked":sum(x.get('checked',0) for x in db_all),
                        "verified":sum(x.get('verified',0) for x in db_all),"mismatch":sum(x.get('mismatch',0) for x in db_all),
                        "unverifiable":sum(x.get('unverifiable',0) for x in db_all)}
    summ['consistency']=cons
    for k in ('status','flags','issues','repairs'): summ[k]=dict(summ[k])
    summ['ts']=time.strftime('%Y-%m-%dT%H:%M:%S')
    pathlib.Path(a.summary).write_text(json.dumps(summ,ensure_ascii=False,indent=1),encoding='utf-8')
    import hashlib
    man={"rule_version":"clean_v2.1_20261215(ev_cov>=6)","n_records":len(out),"eligible_for_D1":summ['eligible_for_D1'],
         "pool":summ['pool'],"status":summ['status'],"repairs":summ['repairs'],"flags":summ['flags'],
         "issues":summ['issues'],"db_verify":summ['db_verify'],"consistency":cons,
         "src":str(a.src),"out":str(a.out),"src_sha256":hashlib.sha256(pathlib.Path(a.src).read_bytes()).hexdigest()[:16],
         "out_sha256":hashlib.sha256(pathlib.Path(a.out).read_bytes()).hexdigest()[:16],
         "negative_sha256":hashlib.sha256(negp.read_bytes()).hexdigest()[:16],"ts":summ['ts']}
    _outp = pathlib.Path(a.out)
    _manp = (TMP/'_v2_dataset_manifest.json') if _outp.name=='_v2_teacher_clean.jsonl' else _outp.with_name(_outp.stem+'_dataset_manifest.json')
    _manp.write_text(json.dumps(man,ensure_ascii=False,indent=1),encoding='utf-8')
    print('CLEAN_RUN',json.dumps({k:summ[k] for k in ('n_records','status','pool','eligible_for_D1','flags','issues','repairs','db_verify')},ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
