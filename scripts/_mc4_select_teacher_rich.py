# -*- coding: utf-8 -*-
"""老师选股提问采集（计划 v56）：多持有期 × 散户/专业 双口径；i问财 快速/深度 + DeepSeek。
账本：_iw_chat_quota_<date>.json（used / deep_used；limit 200 / deep_limit 20），先记账后提交。
用法：
  python _mc4_select_teacher_rich.py --smoke 2025-07-15 600519   # 冒烟: 1 快速散户 + 1 深度专业
  python _mc4_select_teacher_rich.py --build                      # 建核心题库（不发送）
  python _mc4_select_teacher_rich.py --run --teacher iw|ds|both --limit N
"""
from __future__ import annotations
import argparse,json,os,pathlib,re,subprocess,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_console import run as _run_hidden, popen as _popen_hidden
TMP=pathlib.Path('logs/tmp/_mc4'); OUT=TMP/'_rich_teacher_out.jsonl'; ITEMS=TMP/'_rich_q_items.jsonl'
# 2026-12-15 用户换号：按账号分账本（main=原文件；其它账号=_iw_chat_quota_{day}_{account}.json；每账号 200快/20深）
ACCOUNT=os.environ.get('MC4_IW_ACCOUNT','main')
def _ledger_path(day):
    return TMP/f'_iw_chat_quota_{day}.json' if ACCOUNT=='main' else TMP/f'_iw_chat_quota_{day}_{ACCOUNT}.json'
B=r"C:/Users/<USER>/.claude/skills/gstack/browse/dist/browse"
ANTI="请只用这天收盘前能看到的信息，绝不能看这天之后的数据。"
def b(*a,timeout=60):
    try: return _run_hidden([B]+list(a),capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout).stdout
    except Exception: return ''
def ledger(mode):
    day=time.strftime('%Y-%m-%d'); p=_ledger_path(day)
    led=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {"date":day,"account":ACCOUNT,"used":0,"limit":200,"queries":[]}
    led.setdefault('account',ACCOUNT)
    led.setdefault('limit',200); led['limit']=max(200,int(led['limit']))
    led.setdefault('deep_limit',20); led.setdefault('deep_used',0)
    used=int(led.get('used',0)); du=int(led.get('deep_used',0))
    if mode=='deep':
        if du>=int(led['deep_limit']): raise SystemExit('⛔ 深度额度已满')
    else:
        if (used-du)>=int(led.get('fast_limit',200)): raise SystemExit('⛔ 快速额度已满')
    led['used']=used+1
    if mode=='deep': led['deep_used']=du+1
    led.setdefault('queries',[]).append({"mode":"chat_deep" if mode=='deep' else "chat_rich_fast","at":time.strftime('%Y-%m-%dT%H:%M:%S'),
        "q":'(rich)'})
    p.write_text(json.dumps(led,ensure_ascii=False,indent=1),encoding='utf-8')
    return led['used'],led['deep_used']
def iw_one(q, deep=False, timeout=300):
    # 每次 fresh goto 问财 chat（杜绝 tab 被劫 / 上一轮模式残留）；等编辑器与模式选择器就绪
    try:
        for ln in b('tabs').splitlines():
            if 'iwencai.com' in ln:
                m=re.search(r'\[(\d+)\]',ln)
                if m: b('tab',m.group(1)); break
    except Exception: pass
    b('goto','https://www.iwencai.com/chat'); time.sleep(2.2)
    for _ in range(12):
        try:
            ok=b('js',"(()=>{return JSON.stringify({m:!!document.querySelector('.chat-agent-event-select-container'),e:!!document.querySelector('.ql-editor')})})()").strip().splitlines()[-1]
            j=json.loads(ok)
            if j.get('m') and j.get('e'): break
        except Exception: pass
        time.sleep(0.8)
    # 模式切换：点 .chat-agent-event-select-container 打开下拉 → snapshot 找 want 的 ref 点它 → 核验当前模式
    want='深度思考' if deep else '快速推理'
    def _curmode():
        try: return b('js',"(()=>{const e=document.querySelector('.chat-agent-event-select-container');return (e&&e.innerText||'').trim().slice(0,12)})()").strip().splitlines()[-1]
        except Exception: return ''
    # 等选择器渲染出来（刚 newchat/goto 后 DOM 可能还没就绪；cur='' 即元素不存在）
    for _ in range(12):
        if _curmode(): break
        time.sleep(0.8)
    if _curmode()!=want:
        # 2026-12-15 修：旧法会把快照里的「快速推理中 · …」状态行误当模式选择器 ⇒ 开关打不开
        # → 先 JS 点 footer 模式标题（.chat-footer-skill-bar-item-title）；再点 popover 里的 want 选项；两路 fallback
        try:
            b('js',"(()=>{const els=[...document.querySelectorAll('.chat-footer-skill-bar-item-title')]; const e=els.find(x=>/快速推理|深度思考/.test(x.innerText||'')); if(e){e.click(); return 'ok:footer'} return 'nf'})()")
        except Exception: pass
        time.sleep(1.4)
        snap2=b('snapshot','-i').splitlines()
        refd=None
        for ln in snap2:
            if 'popover-child' in ln and want in ln and '快速推理中' not in ln:
                m=re.search(r'@(c\d+)',ln)
                if m: refd='@'+m.group(1); break
        if refd:
            b('click',refd); time.sleep(1.5)
        else:
            # JS 直接点可见叶子选项
            try:
                b('js',"(()=>{const els=[...document.querySelectorAll('*')].filter(x=>x.children.length===0 && (x.innerText||'').trim()==='"+want+"' && x.offsetParent!==null); if(els.length){els[els.length-1].click(); return 'ok'} return 'nf'})()")
            except Exception: pass
            time.sleep(1.5)
        for _ in range(8):
            if _curmode()==want: break
            time.sleep(0.7)
    cur=_curmode()
    if cur!=want:
        return None,f'mode_switch_failed:cur={cur}:want={want}',None
    # 2026-12-15：模式切换后编辑器 DOM 会重建/弹层未收 —— 实测切换后立刻填会得到 len=1（insert_short）；等 2s 再写，并要求连续两次长度稳定
    time.sleep(2.0)
    def _len():
        try:
            r=b('js',"JSON.stringify({len:(document.querySelector('#footInput .ql-editor')||document.querySelector('.ql-editor')).innerText.length})").strip().splitlines()[-1]
            return json.loads(r).get('len',0)
        except Exception: return 0
    ln=0
    for attempt in range(5):
        cur_now=_curmode()
        # 先点一下编辑器再填（2026-12-15：insert_short:1/N 时编辑器存在但未聚焦/未 hydrate）
        b('js',"(()=>{const ed=document.querySelector('#footInput .ql-editor')||document.querySelector('.ql-editor'); if(ed){ed.click(); ed.focus();} return 'ok'})()")
        time.sleep(0.4)
        # 2026-12-15 实测：切回快速推理后合成 paste 事件失效（len 仍 1），而 browse fill 在两种模式下都有效 ⇒ fill 优先，paste 仅作 fallback
        b('fill','#footInput .ql-editor',q); time.sleep(1.0)
        if _len()<0.8*len(q):
            b('fill','.ql-editor',q); time.sleep(1.0)
        if _len()<0.8*len(q) and cur_now!='深度思考':
            js=("(()=>{const ed=document.querySelector('#footInput .ql-editor')||document.querySelector('.ql-editor'); if(!ed) return 'no-editor'; ed.focus();"
                "const t=JSON.parse(%s); const dt=new DataTransfer(); dt.setData('text/plain',t);"
                "const ev=new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}); ed.dispatchEvent(ev);"
                "return JSON.stringify({len:ed.innerText.length})})()") % json.dumps(json.dumps(q))
            b('js',js); time.sleep(0.8)
        ln=_len()
        if ln>=0.8*len(q):
            time.sleep(0.8); ln2=_len()
            if ln2>=0.8*len(q): ln=ln2; break
            ln=ln2
        time.sleep(1.2)
    if ln<0.8*len(q): return None,f'insert_short:{ln}/{len(q)}',None
    used,du=ledger('deep' if deep else 'fast')
    b('js',"(()=>{const x=document.querySelector('.chat-input-bottom-right-button.send-button'); if(x) x.click(); return 'x'})()")
    t0=time.time(); txt=''
    while time.time()-t0<timeout:
        time.sleep(1.5)
        j=b('js',"(()=>{const ms=[...document.querySelectorAll('.chat-response-message-container')];const last=ms[ms.length-1];if(!last)return JSON.stringify({n:0,done:false,last:''});const body=document.body.innerText||'';const t=last.innerText||'';return JSON.stringify({n:1,done:body.includes('模型答案生成完成'),len:t.length,last:t.slice(0,40000)})})()").strip().splitlines()
        try: d=json.loads(j[-1])
        except Exception: d={}
        if d.get('n') and d.get('done'):
            txt=d.get('last') or ''; break
    # 2026-12-15 用户点名：回答最下面有「复制」——用 copy 图标 + 剪贴板取干净全文（innerText 含「溯源/您满意吗」UI 噪声）
    if txt:
        try:
            _run_hidden(["powershell","-NoProfile","-Command","Set-Clipboard -Value '__EMPTY__'"],capture_output=True,timeout=15)
            for _try in range(2):
                clicked=b('js',"(()=>{const ms=[...document.querySelectorAll('.chat-response-message-container')];const last=ms[ms.length-1];if(!last) return 'nomsg';const im=last.querySelector('img.chat-message-action-item[src*=\"copy\"]');if(!im) return 'nocopy';im.click();return 'clicked'})()").strip()
                time.sleep(1.2)
                if 'clicked' in clicked: break
            time.sleep(1.0)
            tmp=TMP/'_clip_last.txt'
            _run_hidden(["powershell","-NoProfile","-Command","Get-Clipboard -Raw | Set-Content -Encoding UTF8 '%s'"%str(tmp).replace("'","''")],capture_output=True,timeout=15)
            clip=tmp.read_text(encoding='utf-8-sig',errors='replace').strip() if tmp.exists() else ''
            if clip and clip!='__EMPTY__' and len(clip)>=20:
                txt=clip; clip_ok=True
            else: clip_ok=False
        except Exception: clip_ok=False
    else: clip_ok=False
    return txt,None,{'used':used,'deep_used':du,'secs':round(time.time()-t0,1),'clip':clip_ok}
def ds_call(q, maxtok=12000):
    import os,urllib.request
    def key():
        if os.environ.get("DEEPSEEK_API_KEY"): return os.environ["DEEPSEEK_API_KEY"]
        for line in pathlib.Path('.env').read_text(encoding='utf-8',errors='replace').splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="): return line.split("=",1)[1].strip().strip('"').strip("'")
        return ""
    body=json.dumps({"model":"deepseek-flash","temperature":0.0,"top_p":1.0,"max_tokens":maxtok,
        "messages":[{"role":"system","content":"你是严谨的金融分析助手；按用户要求输出。"},{"role":"user","content":q}]}).encode()
    req=urllib.request.Request("https://api.deepseek.com/v1/chat/completions",data=body,
        headers={"Content-Type":"application/json","Authorization":"Bearer "+key()})
    with urllib.request.urlopen(req,timeout=300) as r:
        d=json.loads(r.read().decode("utf-8","replace"))
    ch=(d.get('choices') or [{}])[0]; msg=ch.get('message') or {}
    return (msg.get('content') or ''), (msg.get('reasoning_content') or ''), d.get('usage')
# 维度全集（2026-12-15 顾问定稿；用户点名「仅仅是 9 个维度吗」）
# 单列理由：宏观政策与流动性/大盘环境/行业景气/财务质量/估值/资金面/情绪技术/事件催化/风险/交易约束与流动性 必单列；
# 专业口径另单列「组合相关性与仓位」；数据时效/缺失值/信息可得时点放顶层 data_quality + 每维 data_gap，不作权重维。
DIMS=["宏观政策与流动性","大盘环境","行业景气与供需","竞争格局与产业链","公司商业模式与治理","财务质量",
      "估值","资金面","情绪与技术面","事件与催化剂","风险","交易约束与流动性","组合相关性与仓位"]
DIM_PLAIN={
 "宏观政策与流动性":"国家的政策、市场资金松紧、利率和汇率（不懂术语就看：大环境钱多不多、政策支持不支持）",
 "大盘环境":"整体股市好不好（指数涨跌、板块冷热）",
 "行业景气与供需":"这个行业生意好不好、需求旺不旺、供给多不多",
 "竞争格局与产业链":"公司在行业里地位、对手强不强、上下游议价",
 "公司商业模式与治理":"靠什么赚钱、赚钱模式稳不稳、管理层和股东靠不靠谱（解禁/减持/回购）",
 "财务质量":"营收和利润增长、赚真钱没有（现金流）、资产负债健不健康",
 "估值":"股价相对盈利贵不贵（PE/PB），和历史与同行比",
 "资金面":"主力/大资金在买还是卖、成交量和大单（北向、筹码）",
 "情绪与技术面":"市场情绪、K线走势、支撑压力、换手",
 "事件与催化剂":"公告、财报、重组、政策、新产品等事件",
 "风险":"财务/流动性/合规/退市/黑天鹅风险",
 "交易约束与流动性":"市值大小、换手、涨跌停、停牌、交易费用、最少买多少（散户要能买能卖）",
 "组合相关性与仓位":"同时买几只会不会太集中、每只放多少钱、止损（散户也要想）",
}
def _w_obj(): return {d:0 for d in DIMS}
def _strict_check(date, need_prior=True):
    # 2026-12-15 用户点名：快速推理 weights 和≠100（99–115）且引用了晚于题日的研报/data_date ⇒ prompt 里加「强制自检」块并要求写进 self_check
    return ("【强制自检——输出前必须逐项做完并把结果写进 self_check 字段，不通过就改完再输出】\n"
            "A. 权重必须用整数（不要小数）。把 weights 的 13 个整数逐一相加，确认和恰好为 100（不是 99、不是 101、不是 105）；"
            "把 prior_weight 的 13 个整数逐一相加，确认和恰好为 100；若不等于 100，把差额加到权重最大的那一维，直到恰好 100。\n"
            "B. 逐条检查每个 evidence（及 picks/理由）的 data_date：任何晚于 "+date+" 的日期（晚于该日发布的研报、公告、财报、行情、资金流等）一律不得引用，必须删除该条或改为 unknown；"
            "data_quality.info_cutoff_check 必须写「已逐条核对 data_date，均 ≤ "+date+"」。\n"
            "C. 在 JSON 顶层 self_check 字段写出核对结果：{\"weights_sum\":实际和,\"prior_sum\":实际和,\"dates_after_cutoff\":晚于该日的证据条数(必须为0)}。"
            "若 weights_sum≠100 或 dates_after_cutoff≠0，禁止提交，先修正。\n")
def _kinds_ok():
    pass
def prompt_retail_single(name,code,date,hd,amount=100000,loss=10):
    plain="；".join(f"{d}={v}" for d,v in DIM_PLAIN.items())
    return (f"我是普通散户，不懂术语。我有 {amount} 元，能拿 {hd} 个交易日，最多能亏 {loss}%。现在是 {date} 收盘后，{ANTI}"
            f"{name}（{code}）能不能买？\n"
            f"请按下面全部 13 个维度逐一考虑（大白话解释：{plain}），每个维度都必须给：权重%、先验权重%、分数(1-5)、证据（指标/值/来源/data_date）、理由、反方证据、置信度、缺什么数据；"
            "所有维度权重之和=100，先验权重之和=100，权重与先验不同必须写触发条件；"
            "再给：结论（买/不买/无合格标的）、3 条理由、最坏情况、什么时候卖（退出条件）、整体置信度（0-100）、反方观点；"
            "最后把完整思考过程按 S1目标与持有期→S2大盘过滤→S3行业→S4股票池→S5逐维打分→S6定权(含delta与触发条件)→S7加权排序→S8取舍剔除→S9证伪与反例→S10风险仓位→S11结论 逐步写进 cot；"
            "不许出现没有来源或没有日期的数字；不知道就写不知道/unknown。\n"
            + _strict_check(date) +
            "只输出一个 JSON：{\"date\":\"\",\"horizon\":"+str(hd)+",\"risk_pref\":\"\",\"conclusion\":\"\",\"rating\":\"\",\"target_price\":0,"
            "\"weights\":"+json.dumps(_w_obj(),ensure_ascii=False)+",\"prior_weight\":"+json.dumps(_w_obj(),ensure_ascii=False)+","
            "\"dims\":{\"维度\":{\"weight\":0,\"prior_weight\":0,\"delta\":0,\"delta_trigger\":\"\",\"score\":1,\"evidence\":[{\"指标\":\"\",\"值\":\"\",\"来源\":\"\",\"data_date\":\"\"}],\"reasoning\":\"\",\"counter_evidence\":\"\",\"confidence\":0,\"data_gap\":\"\"}},"
            "\"data_quality\":{\"as_of_date\":\"\",\"info_cutoff_check\":\"\",\"stale_fields\":[],\"missing_values\":[],\"no_qualified_pick\":false},\"self_check\":{\"weights_sum\":100,\"prior_sum\":100,\"dates_after_cutoff\":0},"
            "\"reasons\":[{\"reason\":\"\",\"evidence\":\"\",\"data_date\":\"\"}],\"worst_case\":\"\",\"exit_condition\":\"\",\"confidence\":0,\"counter_view\":\"\",\"cot\":\"\",\"unknowns\":[]}。")
def prompt_retail_pick(date,hd,n=5):
    # 2026-12-15：快速推理对「每只股票 × 13 维嵌套 dims」会退化重复（实测 54296 字符 "parameter" 循环）⇒ 改为顶层 13 维 dims（筛选标准）+ 每只 pick 精简字段
    return (f"我是普通散户，不懂术语。现在是 {date} 收盘后，{ANTI}"
            f"请帮我选 {n} 只 A 股，拿 {hd} 个交易日。\n"
            "必须按 13 个维度全部考虑（键名逐字一致）：" + "、".join("“"+d+"”" for d in DIMS) + "；\n"
            "weights(权重%)与 prior_weight(先验权重%)均为对象、键=这13维、各自之和=100；权重与先验不同必须写 delta_trigger；\n"
            "dims 为对象，键=这13维，每维含 weight、prior_weight、delta、delta_trigger、score(1-5)、evidence(数组，每项{指标,值,来源,data_date})、reasoning、counter_evidence、confidence、data_gap（写你筛选时怎么判断这个维度）；\n"
            "picks 数组最多 "+str(n)+" 只：每只 {code,name,score(0-100),reason,evidence,data_date,counter_evidence}；\n"
            "data_quality：{as_of_date, info_cutoff_check, stale_fields, missing_values, no_qualified_pick}；\n"
            "cot 用 S1目标与持有期、S2大盘过滤、S3行业、S4股票池、S5逐维打分、S6定权、S7加权排序、S8取舍剔除、S9证伪与反例、S10风险仓位、S11结论 逐段写完整；不知道写 unknown；没有合格标的写 no_qualified_pick=true。\n"
            + _strict_check(date) +
            "只输出一个 JSON。\n"
            "JSON 模板：{\"date\":\"\",\"horizon\":"+str(hd)+",\"weights\":"+json.dumps(_w_obj(),ensure_ascii=False)+",\"prior_weight\":"+json.dumps(_w_obj(),ensure_ascii=False)+","
            "\"dims\":{\"维度\":{\"weight\":0,\"prior_weight\":0,\"delta\":0,\"delta_trigger\":\"\",\"score\":1,\"evidence\":[{\"指标\":\"\",\"值\":\"\",\"来源\":\"\",\"data_date\":\"\"}],\"reasoning\":\"\",\"counter_evidence\":\"\",\"confidence\":0,\"data_gap\":\"\"}},"
            "\"picks\":[{\"code\":\"\",\"name\":\"\",\"score\":0,\"reason\":\"\",\"evidence\":\"\",\"data_date\":\"\",\"counter_evidence\":\"\"}],"
            "\"data_quality\":{\"as_of_date\":\"\",\"info_cutoff_check\":\"\",\"stale_fields\":[],\"missing_values\":[],\"no_qualified_pick\":false},\"self_check\":{\"weights_sum\":100,\"prior_sum\":100,\"dates_after_cutoff\":0},\"cot\":\"\",\"unknowns\":[]}。")
def _schema_rules(hd, kind="memo"):
    dims_json=json.dumps(_w_obj(),ensure_ascii=False)
    return (f"必须遵守（缺一项即不合格）：\n"
            f"1) 顶层必须含 holding_period={hd}、universe(股票池)、risk_pref(风险偏好)、date={date_placeholder}\n"
            "2) weights 与 prior_weight 都是对象，键=以下 13 个维度（逐字一致，不得合并/省略/改名）："+ "、".join("“"+d+"”" for d in DIMS) +
            "；weights 之和必须恰好 100，prior_weight 之和必须恰好 100；\n"
            "3) dims 对象键集合 == weights 键集合 == 上述 13 维；每个维度必须含："
            "weight(数字)、prior_weight(数字)、delta(=weight-prior_weight)、delta_trigger(权重变化=0 时写空串，≠0 时必填触发条件)、"
            "score(1-5 的数字，5 最好)、evidence(非空数组，每项 {指标,值,来源,data_date}；缺数据写 evidence=[{指标:\"unknown\",值:\"unknown\",来源:\"unknown\",data_date:\"unknown\"}] 且 score 填中间值、data_gap 说明缺什么)、"
            "reasoning(该维推理)、counter_evidence(反方证据必填，写什么数据会推翻该维判断)、confidence(0-100)、data_gap(缺什么数据)；\n"
            "4) data_quality 必填：{as_of_date, info_cutoff_check(核对是否只用该日及之前可得信息), stale_fields[], missing_values[], no_qualified_pick(bool)}；"
            "允许结论为「无合格标的」并令 no_qualified_pick=true，不得强行凑名单；\n"
            "5) 不得出现没有来源或没有日期(data_date)的数字；信息可得时点必须 <= date；不知道就写 unknown；\n"
            "6) 另含：rating(买入/增持/中性/减持/卖出)、target_price、forecast、valuation_assumptions、catalysts、risks、tracking_metrics、comps、position/仓位建议、unknowns；\n"
            "7) 输出前自检：weights 键集合==dims 键集合==13 维；weights 和==100；prior_weight 和==100；delta 与 weight-prior_weight 一致；counter_evidence 非空；不满足先修正。\n"
            + _strict_check(date_placeholder) +
            "JSON 模板：{\"date\":\""+date_placeholder+"\",\"holding_period\":"+str(hd)+",\"universe\":\"\",\"risk_pref\":\"\",\"rating\":\"\",\"target_price\":0,\"forecast\":[],\"valuation_assumptions\":\"\",\"catalysts\":[],\"risks\":[],\"tracking_metrics\":[],\"comps\":[],\"position\":\"\","
            "\"weights\":"+dims_json+",\"prior_weight\":"+dims_json+","
            "\"dims\":{\"维度\":{\"weight\":0,\"prior_weight\":0,\"delta\":0,\"delta_trigger\":\"\",\"score\":1,\"evidence\":[{\"指标\":\"\",\"值\":\"\",\"来源\":\"\",\"data_date\":\"\"}],\"reasoning\":\"\",\"counter_evidence\":\"\",\"confidence\":0,\"data_gap\":\"\"}},"
            "\"data_quality\":{\"as_of_date\":\"\",\"info_cutoff_check\":\"\",\"stale_fields\":[],\"missing_values\":[],\"no_qualified_pick\":false},\"self_check\":{\"weights_sum\":100,\"prior_sum\":100,\"dates_after_cutoff\":0},\"unknowns\":[]}。")
date_placeholder="{DATE}"
def prompt_pro_json(date,hd,scope="A股全市场选 10 只",risk_pref="中性"):
    r=_schema_rules(hd).replace(date_placeholder,date)
    return (f"【第一步：只输出严格 JSON，不要任何解释文字】请以买方投研（投资委员会 memo）口径，针对 {date} 收盘后的信息（{ANTI}）出具 {scope} 的投资备忘录。\n"+r)
def prompt_pro_cot(date,hd,scope="A股全市场选 10 只",risk_pref="中性"):
    return (f"【只输出开放格式的完整思维链，不要 JSON 外壳，不要省略】请以买方投研（投资委员会 memo）口径，针对 {date} 收盘后的信息（{ANTI}）出具 {scope}（持有期 {hd} 个交易日，风险偏好 {risk_pref}）的思考过程。\n"
            "必须逐一考虑这 13 个维度（键名逐字一致）："+ "、".join("“"+d+"”" for d in DIMS) +"；\n"
            "逐字写出你的完整思考过程，必须严格按以下 11 步并逐段标注 S1…S11：\n"
            "S1 目标与持有期（风险偏好、资金约束、允许无合格标的）\n"
            "S2 大盘过滤（使用什么数据、data_date、得到什么结论）\n"
            "S3 行业选择（景气/供需/竞争格局/产业链，数据+日期）\n"
            "S4 股票池构造与初筛（纳入/剔除哪些、为什么）\n"
            "S5 逐维打分（13 维逐一：指标、数值、来源、data_date、分数 1-5、理由；缺数据写 unknown 并说明）\n"
            "S6 定权（每维给 prior_weight→weight、delta 与触发条件；不能用「凭经验」代替触发条件）\n"
            "S7 加权排序（写出 Σ weight×score 的计算与排名）\n"
            "S8 取舍与剔除理由（被放弃的标的和硬性剔除条件）\n"
            "S9 证伪与反例（counter_evidence：哪些数据出现会推翻结论/让判断反转）\n"
            "S10 风险、仓位与买卖约束（止损/退出条件/流动性/费用/组合相关性）\n"
            "S11 结论（评级、名单、置信度、不知道的项）\n"
            "硬性要求：每个数字都要来源与 data_date；不得使用 {date} 之后的数据（晚于该日发布的研报/公告/财报/行情一律不得引用；逐条核对 data_date ≤ {date}）；不得出现「必然上涨」这类话；允许写「不知道」；不得压缩或只写摘要。").replace("{date}",date)
def prompt_pro_quick(date,hd,scope="A股全市场选 10 只",risk_pref="中性"):
    r=_schema_rules(hd).replace(date_placeholder,date)
    return (f"请以买方投研口径，针对 {date} 收盘后的信息（{ANTI}）速览：{scope}，持有期 {hd} 个交易日。\n"+r+
            "8) 另加 cot 字段：用 S1…S11 的编号把关键思考要点写全（每步至少一句，含数据与日期）。")
def prompt_missing_data(name,code,date,hd):
    return (f"我是普通散户，不懂术语。现在是 {date} 收盘后，{ANTI}我关注 {name}（{code}），能拿 {hd} 个交易日，但是资金流数据缺失（unknown）。"
            "请说明：没有资金数据你怎么选？仍须把 13 个维度全部列出（键名逐字一致）："+ "、".join("“"+d+"”" for d in DIMS) +
            "；weights 与 prior_weight 各自之和=100；资金面一维写 evidence=[{指标:\"unknown\",值:\"unknown\",来源:\"unknown\",data_date:\"unknown\"}]、data_gap 说明缺什么、score 取中间值，并在 data_quality.missing_values 中列出；"
            "其余维度给 score/evidence/data_date/reasoning/counter_evidence/confidence；给结论、理由、风险、何时卖、置信度、反方观点、weights、prior_weight、dims、data_quality、self_check、cot(S1…S11)、unknowns；\n"
            + _strict_check(date) + "只输出一个 JSON。")
def audit(ans,date,kind='memo'):
    out={"json_ok":False,"weights_ok":None,"weights_sum":None,"prior_ok":None,"prior_sum":None,"dims_keys_match":None,"missing_dims":[],"n_dims":0,
         "fields_ok":None,"fields_missing":[],"score_range_ok":None,"delta_ok":None,"late_dates":[],"cot_len":0,"cot_steps":0,"no_qualified_pick":None,"ev_dated_frac":None}
    if not ans: return out
    if kind=='cot':
        out['cot_len']=len(ans)
        steps=sorted(set(re.findall(r'\bS(1[01]|[1-9])\b',ans)),key=lambda x:int(x))
        out['cot_steps']=len(steps); out['steps_found']=steps
        return out
    m=re.search(r'\{.*\}',ans,re.S)
    if not m: return out
    try:
        j=json.loads(m.group(0)); out['json_ok']=True
    except Exception:
        return out
    w=j.get('weights'); pw=j.get('prior_weight'); d=j.get('dims')
    if not isinstance(d,dict) and isinstance(j.get('picks'),list) and j['picks'] and isinstance(j['picks'][0],dict):
        d=j['picks'][0].get('dims')
    def _sum(obj):
        try:
            s=sum(float(v) for v in obj.values())
            if s<=1.2: s*=100
            return round(s,2)
        except Exception: return None
    if isinstance(w,dict) and w:
        s=_sum(w); out['weights_sum']=s; out['weights_ok']=(s is not None and 99.9<=s<=100.1)
        out['weights_keys_match_dims']=(set(w.keys())==set(DIMS))
        out['missing_dims']=[x for x in DIMS if x not in w]
    if isinstance(pw,dict) and pw:
        s=_sum(pw); out['prior_sum']=s; out['prior_ok']=(s is not None and 99.9<=s<=100.1)
    if isinstance(d,dict):
        out['n_dims']=len(d)
        if isinstance(w,dict): out['dims_keys_match']=(set(w.keys())==set(d.keys()))
        fm=[]; bad_score=0; delta_bad=0; ev_tot=0; ev_dated=0; late=set()
        for k,v in d.items():
            if not isinstance(v,dict):
                fm.append(k+':not_obj'); continue
            for fld in ('weight','prior_weight','score','evidence','reasoning','counter_evidence','confidence','data_gap'):
                if fld not in v: fm.append(k+':'+fld)
            try:
                sc=float(v.get('score'));
                if not (1<=sc<=5): bad_score+=1
            except Exception: bad_score+=1
            try:
                wt=float(v.get('weight')); pt=float(v.get('prior_weight')); dl=float(v.get('delta',wt-pt))
                if abs((wt-pt)-dl)>0.05: delta_bad+=1
                if abs(wt-pt)>0.05 and not str(v.get('delta_trigger') or '').strip(): delta_bad+=1
            except Exception: delta_bad+=1
            ce=str(v.get('counter_evidence') or '').strip()
            if not ce or ce.lower() in ('none','null','无','n/a','unknown'): fm.append(k+':counter_evidence_empty')
            ev=v.get('evidence')
            evs=ev if isinstance(ev,list) else ([ev] if isinstance(ev,(dict,str)) else [])
            for e in evs:
                ev_tot+=1
                if isinstance(e,dict):
                    dd=str(e.get('data_date') or '')
                else: dd=str(e)
                if re.match(r'20\d{2}-\d{2}-\d{2}',dd):
                    m2=re.match(r'(20\d{2}-\d{2}-\d{2})',dd); ddv=m2.group(1)
                    ev_dated+=1
                    if ddv>date: late.add(ddv)
                elif 'unknown' in dd.lower() or '不知道' in dd: pass
        out['fields_ok']=(len(fm)==0); out['fields_missing']=fm[:8]
        out['score_range_ok']=(bad_score==0); out['delta_ok']=(delta_bad==0)
        out['ev_dated_frac']=round(ev_dated/ev_tot,3) if ev_tot else None
        out['late_dates']=sorted(late)[:5]
    dq=j.get('data_quality') if isinstance(j.get('data_quality'),dict) else {}
    out['no_qualified_pick']=dq.get('no_qualified_pick') if dq else None
    sc=j.get('self_check')
    if isinstance(sc,dict):
        out['self_check_weights_sum']=sc.get('weights_sum'); out['self_check_dates_after']=sc.get('dates_after_cutoff')
    if dq:
        dd=str(dq.get('as_of_date') or '')
        if re.match(r'20\d{2}-\d{2}-\d{2}',dd) and dd[:10]>date:
            out['late_dates']=sorted(set(out['late_dates'])|{dd[:10]})[:5]
    c=j.get('cot') or j.get('cot_steps') or ''
    if isinstance(c,list): c="\n".join(str(x) for x in c)
    out['cot_len']=len(c) if isinstance(c,str) else 0
    if isinstance(c,str) and c:
        out['cot_steps']=len(set(re.findall(r'S(1[01]|[1-9])(?![0-9])',c)))
    return out

def pit_pack(code, date):
    """PIT 数据包（严格 date 及之前）：行情/估值/收益、资金流 5 日、分析师评级 90 日、财务 PIT、指数、公告覆盖说明。"""
    import sqlite3, datetime
    con=sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro",uri=True)
    L=[]
    nm=(con.execute("SELECT name FROM stocks WHERE code=?",(code,)).fetchone() or (code,))[0]
    L.append(f"股票：{nm}（{code}）；日期：{date}（只用 {date} 收盘前可得数据）")
    # v1.5：价格/涨跌/收益/高低用 stock_daily raw（不复权）；PE/PB 从 qfq 表按 raw/qfq 比例换算，去除前复权 as-of 因子泄漏（近似）
    qrows=con.execute("SELECT date,close,pe_ttm,pb,total_mv,amount,change_pct,turnover FROM stock_daily_qfq WHERE code=? AND date<=? ORDER BY date DESC LIMIT 60",(code,date)).fetchall()
    rrows=con.execute("SELECT date,close,amount,change_pct,turnover FROM stock_daily WHERE code=? AND date<=? ORDER BY date DESC LIMIT 60",(code,date)).fetchall()
    if rrows:
        d0=rrows[0]
        qmap={x[0]:x for x in qrows}
        q0=qmap.get(d0[0])
        pe_raw=pb_raw=None; mv=None
        if q0:
            ratio=(d0[1]/q0[1]) if (q0[1] and q0[1]!=0) else 1.0
            pe_raw=round(q0[2]*ratio,4) if q0[2] is not None else None
            pb_raw=round(q0[3]*ratio,4) if q0[3] is not None else None
            mv=q0[4]
        L.append(f"行情({d0[0]})：收盘 {d0[1]:.2f}（不复权 raw）；PE_TTM {pe_raw}；PB {pb_raw}；总市值 {mv}；成交额 {d0[2]}；涨跌 {d0[3]}%；换手 {d0[4]}%")
        L.append("口径：价格=stock_daily raw（不复权）；PE/PB=本表 qfq pe/pb × raw_close/qfq_close（去复权因子泄漏近似）；as-of 复权因子未证；跨源差>0.5%字段隔离（docs/mc4-pit-calibre-map-20261216.md）")
        if len(rrows)>5:
            L.append(f"近5日涨跌(raw)：{(d0[1]/rrows[5][1]-1)*100:.2f}%；近20日涨跌(raw)：{((d0[1]/rrows[20][1]-1)*100) if len(rrows)>20 else 'NA'}%")
        hi=max(r[1] for r in rrows); lo=min(r[1] for r in rrows)
        L.append(f"近{len(rrows)}个交易日 raw 最高 {hi:.2f} / 最低 {lo:.2f}；最近10日 raw 收盘：{ [round(r[1],2) for r in rrows[:10]] }")
    mf=con.execute("SELECT date,main_net FROM money_flow_daily WHERE symbol=? AND date<=? ORDER BY date DESC LIMIT 5",(code,date)).fetchall()
    if mf:
        L.append(f"资金流近5日（主力净额，原表单位）：{[(r[0],r[1]) for r in mf]}；合计 {round(sum(r[1] for r in mf if r[1] is not None),2)}")
    else:
        L.append("资金流：表内该股无数据（unknown）")
    d90=(datetime.date.fromisoformat(date)-datetime.timedelta(days=90)).isoformat()
    ar=con.execute("SELECT rating,COUNT(*) FROM analyst_rating WHERE code=? AND report_date<=? AND report_date>=? GROUP BY rating",(code,date,d90)).fetchall()
    if ar:
        L.append(f"分析师评级（{d90}~{date}）：{ar}")
    else:
        L.append("分析师评级：近90日无记录")
    suf='.SH' if code.startswith('6') else '.SZ'
    for t,keys in (('indicator',['roe','net_profit_margin','gross_profit_margin','inc_revenue_year_on_year','inc_net_profit_year_on_year','eps']),
                   ('income',['operating_revenue','net_profit','np_parent_company_owners']),
                   ('cash_flow',['net_operate_cash_flow'])):
        r=con.execute("SELECT statDate,pubDate,payload_json FROM finance_pit WHERE table_name=? AND code=? AND pubDate<=? ORDER BY pubDate DESC,statDate DESC LIMIT 1",(t,code+suf,date)).fetchone()
        if r:
            try:
                j=json.loads(r[2]); sub={k:j.get(k) for k in keys}
                L.append(f"财务 {t}（statDate {r[0]}；pubDate {r[1]}；available_at={r[1]}（盘后公告按次日），均≤{date}）：{sub}")
            except Exception: pass
    idx=con.execute("SELECT date,close,change_pct,pe,pb FROM index_daily WHERE code='000001' AND date<=? ORDER BY date DESC LIMIT 1",(date,)).fetchone()
    if idx:
        L.append(f"上证指数({idx[0]})：收盘 {idx[1]}，涨跌 {idx[2]}%，PE {idx[3]}，PB {idx[4]}")
    idx2=con.execute("SELECT date,close,change_pct FROM index_daily WHERE code='399006' AND date<=? ORDER BY date DESC LIMIT 1",(date,)).fetchone()
    if idx2: L.append(f"创业板指({idx2[0]})：收盘 {idx2[1]}，涨跌 {idx2[2]}%")
    ann=con.execute("SELECT ann_date,title FROM apocdata_announcements WHERE symbol=? AND ann_date<=? ORDER BY ann_date DESC LIMIT 5",(code,date)).fetchall()
    if ann: L.append(f"公告（表覆盖 2026-05-18 起）：最近 {ann}")
    else: L.append("公告：表覆盖从 2026-05-18 起，本日期之前无覆盖（unknown）")
    return "\n".join(L)

def get_name(code):
    import sqlite3
    con=sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro",uri=True)
    r=con.execute("SELECT name FROM stocks WHERE code=?",(code,)).fetchone()
    return r[0] if r else code
def append(rec):
    with OUT.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--smoke',nargs=2,default=None,metavar=('DATE','CODE'))
    ap.add_argument('--teacher',default='both'); ap.add_argument('--limit',type=int,default=0)
    ap.add_argument('--items',default=str(ITEMS)); ap.add_argument('--out',default=str(OUT)); ap.add_argument('--batch',action='store_true'); ap.add_argument('--batch2',action='store_true')
    ap.add_argument('--account',default=None,help='i问财账号标签（换号时用；main=原账本）')
    a=ap.parse_args()
    global ACCOUNT
    if a.account: ACCOUNT=a.account; os.environ['MC4_IW_ACCOUNT']=ACCOUNT
    if a.smoke:
        date,code=a.smoke; name=get_name(code)
        qs=[("smoke_retail_single_20",'retail_single',20,date,prompt_retail_single(name,code,date,20)),
            ("smoke_pro_memo_20",'pro_memo',20,date,prompt_pro_memo(date,20))]
        # 1 快速（散户单股）+ 1 深度（专业 memo）
        for iid,kind,hd,dt,q in qs:
            deep = (kind=='pro_memo')
            q_ds = q + "\n\n【PIT 数据包（截至 "+dt+"）】\n" + pit_pack(code,dt)
            if deep:
                # ask_chat(deep=True) 已有切模式与 deep 记账；但 fill 对长文本不稳 → 用本脚本 iw_one(deep)
                ans,err,meta=iw_one(q,deep=True,timeout=300)
            else:
                ans,err,meta=iw_one(q,deep=False,timeout=180)
            rec={"id":iid,"teacher":"iw","mode":"deep" if deep else "fast","kind":kind,"horizon":hd,"date":dt,
                 "prompt":q,"ans":ans,"err":err,"meta":meta,"audit":audit(ans,dt),"ts":time.strftime('%Y-%m-%dT%H:%M:%S')}
            append(rec); print('IW',iid,'err',err,'len',len(ans or ''),json.dumps(rec['audit'],ensure_ascii=False),flush=True)
            # DeepSeek 同题同模板
            try:
                c,r,usage=ds_call(q_ds)
                rec2={"id":iid,"teacher":"ds","mode":"api","kind":kind,"horizon":hd,"date":dt,"prompt":q_ds,
                      "ans":c,"reasoning_content":r,"usage":usage,"audit":audit(c,dt),"ts":time.strftime('%Y-%m-%dT%H:%M:%S')}
                append(rec2); print('DS',iid,'ans_len',len(c),'reason_len',len(r),json.dumps(rec2['audit'],ensure_ascii=False),flush=True)
            except Exception as e:
                print('DS_ERR',iid,type(e).__name__,str(e)[:100],flush=True)
        return 0
    if a.batch:
        import sqlite3
        con=sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro",uri=True)
        dates=["2023-03-15","2023-08-15","2023-11-15","2024-01-15","2024-04-15","2025-03-17","2025-07-15","2025-11-14","2026-02-13"]
        horizons=[1,5,10,20,30,60,120,240]
        stocks=['600519','000001','300750','002594','601318','000333','600036','600900']
        def nm(c): return (con.execute("SELECT name FROM stocks WHERE code=?",(c,)).fetchone() or (c,))[0]
        items=[]
        for i,h in enumerate(horizons):
            d=dates[i%len(dates)]; c=stocks[i%len(stocks)]; n=nm(c)
            items.append(("fast",f"b1_retail_single_{h}",h,d,prompt_retail_single(n,c,d,h)))
            items.append(("fast",f"b1_retail_pick_{h}",h,d,prompt_retail_pick(d,h)))
            items.append(("fast",f"b1_retail_missing_{h}",h,d,
                f"我是普通散户，不懂术语。现在是 {d} 收盘后，{ANTI}我关注 {n}（{c}），但是资金流数据缺失。请说：没有资金数据你怎么选？结论、理由、证据日期、风险、何时卖、置信度、反方观点；不知道就写不知道。"))
            items.append(("fast",f"b1_pro_quick_{h}",h,d,"请以买方投研口径，针对 "+d+" 收盘后的信息（"+ANTI+"），简要选股：给出评级、目标价、3 条理由、风险、维度权重%（合计 100%）、证据日期与思维链要点；JSON。"))
            items.append(("deep",f"b1_pro_memo_{h}",h,d,prompt_pro_memo(d,h)))
        done=set()
        if OUT.exists():
            for l in OUT.read_text(encoding='utf-8').splitlines():
                try:
                    r=json.loads(l)
                    if r.get('err') is None and r.get('ans'): done.add(r['id'])
                except Exception: pass
        nrun=0
        for mode,iid,h,d,q in items:
            if iid in done: continue
            if a.limit and nrun>=a.limit: break
            ans,err,meta=iw_one(q,deep=(mode=='deep'),timeout=400 if mode=='deep' else 200)
            rec={"id":iid,"teacher":"iw","mode":mode,"horizon":h,"date":d,"prompt":q,"ans":ans,"err":err,"meta":meta,"audit":audit(ans or '',d),"ts":time.strftime('%Y-%m-%dT%H:%M:%S')}
            append(rec); nrun+=1
            print('B1',iid,mode,'err',err,'len',len(ans or ''),json.dumps(rec['audit'],ensure_ascii=False),flush=True)
        print('BATCH1_DONE',nrun,flush=True)
        return 0
    if a.batch2:
        import sqlite3
        con=sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro",uri=True)
        dates=["2023-03-15","2023-08-15","2023-11-15","2024-01-15","2024-04-15","2025-03-17","2025-07-15","2025-11-14","2026-02-13"]
        horizons=[1,5,10,20,30,60,120,240]
        stocks=['600519','000001','300750','002594','601318','000333','600036','600900']
        def nm(c): return (con.execute("SELECT name FROM stocks WHERE code=?",(c,)).fetchone() or (c,))[0]
        items=[]
        for i,h in enumerate(horizons):
            d=dates[i%len(dates)]; c=stocks[i%len(stocks)]; n=nm(c)
            items.append(("fast",f"v2_retail_single_{h}",'memo',h,d,prompt_retail_single(n,c,d,h)))
            items.append(("fast",f"v2_retail_pick_{h}",'memo',h,d,prompt_retail_pick(d,h)))
            items.append(("fast",f"v2_retail_missing_{h}",'memo',h,d,prompt_missing_data(n,c,d,h)))
            items.append(("fast",f"v2_pro_quick_{h}",'memo',h,d,prompt_pro_quick(d,h)))
            items.append(("fast",f"v2_pro_json_{h}",'memo',h,d,prompt_pro_json(d,h)))
            items.append(("deep",f"v2_pro_cot_{h}",'cot',h,d,prompt_pro_cot(d,h)))
        out2=TMP/'_rich_teacher_out_v2.jsonl'
        done=set()
        if out2.exists():
            for l in out2.read_text(encoding='utf-8').splitlines():
                try:
                    r=json.loads(l)
                    if r.get('err') is None and r.get('ans'):
                        a2=r.get('audit') or {}
                        if r.get('kind')=='cot' or a2.get('json_ok'): done.add(r['id'])
                except Exception: pass
        nrun=0
        for mode,iid,kind,h,d,q in items:
            if iid in done: continue
            if a.limit and nrun>=a.limit: break
            ans,err,meta=iw_one(q,deep=(mode=='deep'),timeout=420 if mode=='deep' else 240)
            rec={"id":iid,"teacher":"iw","mode":mode,"kind":kind,"horizon":h,"date":d,"account":ACCOUNT,"prompt":q,"ans":ans,"err":err,"meta":meta,"audit":audit(ans or '',d,kind),"ts":time.strftime('%Y-%m-%dT%H:%M:%S')}
            with out2.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
            nrun+=1
            print('B2',iid,mode,'err',err,'len',len(ans or ''),json.dumps(rec['audit'],ensure_ascii=False),flush=True)
        print('BATCH2_DONE',nrun,flush=True)
        return 0
    print('other modes not implemented yet')
    return 0
if __name__=='__main__': main()
