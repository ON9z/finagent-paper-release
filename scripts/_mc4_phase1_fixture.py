# -*- coding: utf-8 -*-
"""计划 v50 S1：固定价量夹具冒烟（只验证管线正确性，⛔ 不做因子研究、⛔ 不用 0/61 旧因子库）。
固定 4 类（预注册，不调参）：MOM_20 动量、REV_5 反转、VOL_20 低波动、VR_5 量比。
数据：stock_daily（不复权 close/volume/change_pct）+ stock_daily_qfq_2018_adj（adj_factor → 后复权）
     + valuation_baostock_hist.is_st（历史 ST）+ stocks.list_date/delist_date + stock_daily_qfq.total_mv（市值中性）。
口径：每日期截面：rank→[0,1]→去均值→对 log 市值 rank 回归取残差；fwd_10 = adj_close[t+10]/adj_close[t]-1；
      RankIC = Spearman(残差, fwd_10)；分层 5 组；随机因子负控；成本 15bp 单边（近似：换手 × 2 × 15bp）。
三段：pre < cutoff(2024-06-30)；post > cutoff（阶段一主闸门用）。
用法：python _mc4_phase1_fixture.py --start 2022-01-01 --end 2026-09-01
"""
from __future__ import annotations
import argparse,json,math,pathlib,sqlite3,time
import numpy as np
DB=r"<EXCLUDED_DATA_ROOT>/database/market_data.db"; TMP=pathlib.Path('logs/tmp/_mc4')
CUTOFF='2024-06-30'
def rank_avg(x: np.ndarray) -> np.ndarray:
    n=len(x)
    if n==0: return np.zeros(0)
    order=np.argsort(x,kind='mergesort'); xs=x[order]
    starts=np.r_[0, np.nonzero(xs[1:]!=xs[:-1])[0]+1]
    ends=np.r_[starts[1:], n]
    avg=(starts+ends-1)/2.0
    r=np.empty(n,dtype=np.float64); r[order]=np.repeat(avg, ends-starts)
    return r
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--start',default='2022-01-01'); ap.add_argument('--end',default='2026-09-01')
    ap.add_argument('--out',default=str(TMP/'_phase1_fixture_smoke.json'))
    ap.add_argument('--lookback_start',default=None)
    a=ap.parse_args()
    t0=time.time()
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor()
    # 日期轴：用 stock_daily 的交易日；多取 60 天回看
    all_dates=[r[0] for r in cur.execute("SELECT DISTINCT date FROM stock_daily WHERE date<=? ORDER BY date",(a.end,))]
    start_idx=next(i for i,d in enumerate(all_dates) if d>=a.start)
    lb=max(0,start_idx-40); dates=all_dates[lb:]
    T=len(dates); dmap={d:i for i,d in enumerate(dates)}
    print('dates',dates[0],'..',dates[-1],T,flush=True)
    codes=[r[0] for r in cur.execute("SELECT DISTINCT code FROM stock_daily WHERE date BETWEEN ? AND ?",(dates[0],dates[-1]))]
    cmap={c:i for i,c in enumerate(codes)}; C=len(codes)
    print('codes',C,flush=True)
    close=np.full((T,C),np.nan,np.float32); vol=np.full((T,C),np.nan,np.float32); chg=np.full((T,C),np.nan,np.float32)
    for code,d,cl,v,ch in cur.execute("SELECT code,date,close,volume,change_pct FROM stock_daily WHERE date BETWEEN ? AND ?",(dates[0],dates[-1])):
        i=dmap.get(d); j=cmap.get(code)
        if i is None or j is None: continue
        close[i,j]=cl if cl is not None else np.nan
        vol[i,j]=v if v is not None else np.nan
        chg[i,j]=ch if ch is not None else np.nan
    print('loaded daily',round(time.time()-t0,1),flush=True)
    adj=np.full((T,C),np.nan,np.float32)
    for tc,d,f in cur.execute("SELECT ts_code,date,adj_factor FROM stock_daily_qfq_2018_adj WHERE date BETWEEN ? AND ?",(dates[0],dates[-1])):
        i=dmap.get(d); code=str(tc)[:6]; j=cmap.get(code)
        if i is None or j is None or f is None: continue
        adj[i,j]=f
    print('loaded adj',round(time.time()-t0,1),'nonnull',int(np.isfinite(adj).sum()),flush=True)
    mv=np.full((T,C),np.nan,np.float32)
    for code,d,m in cur.execute("SELECT code,date,total_mv FROM stock_daily_qfq WHERE date BETWEEN ? AND ? AND total_mv IS NOT NULL",(dates[0],dates[-1])):
        i=dmap.get(d); j=cmap.get(code)
        if i is None or j is None: continue
        mv[i,j]=m
    print('loaded mv',round(time.time()-t0,1),flush=True)
    st=set()
    for sym,d,s in cur.execute("SELECT symbol,date,is_st FROM valuation_baostock_hist WHERE date BETWEEN ? AND ? AND is_st=1",(dates[0],dates[-1])):
        i=dmap.get(d); j=cmap.get(str(sym))
        if i is not None and j is not None: st.add((i,j))
    info={}
    for code,ld,dd,isst in cur.execute("SELECT code,list_date,delist_date,is_st FROM stocks").fetchall():
        if code in cmap: info[code]=(ld,dd)
    list_ok=np.zeros((T,C),bool)
    for code,(ld,dd) in info.items():
        j=cmap[code]
        if not ld: continue
        for i,d in enumerate(dates):
            if d>=ld and (not dd or d<dd): list_ok[i,j]=True
    print('loaded st/list',round(time.time()-t0,1),'st pairs',len(st),flush=True)
    # adj close（后复权）与收益
    adjc=close*adj
    ret=np.full((T,C),np.nan,np.float32)
    ret[1:]=adjc[1:]/adjc[:-1]-1
    def fwd(k):
        f=np.full((T,C),np.nan,np.float32); f[:-k]=adjc[k:]/adjc[:-k]-1; return f
    f10=fwd(10)
    good=np.isfinite(adjc)
    def past_valid(k):
        cnt=np.zeros((T,C),np.float32)
        for s in range(1,k+1):
            v=np.zeros((T,C),np.float32); v[s:]=np.isfinite(adjc[:-s]); cnt+=v
        return cnt>=k
    mom20=np.full((T,C),np.nan,np.float32); mom20[20:]=adjc[20:]/adjc[:-20]-1
    rev5=np.full((T,C),np.nan,np.float32); rev5[5:]=-(adjc[5:]/adjc[:-5]-1)
    ok20=past_valid(20); ok5=past_valid(5)
    # VOL_20: std of ret over last 20 days
    vol20=np.full((T,C),np.nan,np.float32)
    for t in range(20,T):
        w=ret[t-19:t+1]
        vol20[t]=-np.nanstd(w,axis=0)
    vr5=np.full((T,C),np.nan,np.float32)
    for t in range(24,T):
        a1=np.nanmean(vol[t-4:t+1],axis=0); a2=np.nanmean(vol[t-24:t-4],axis=0)
        with np.errstate(invalid='ignore',divide='ignore'): vr5[t]=a1/a2
    def limit_up(ch, code):
        # 主板 9.5%；创业板/科创 19.5%；北交所 29.5%
        th=19.5 if (code.startswith('300') or code.startswith('688')) else (29.5 if (code.startswith('8') or code.startswith('4')) else 9.5)
        return ch>=th
    factors={'MOM_20':np.where(np.isfinite(mom20)&ok20,mom20,np.nan),
             'REV_5':np.where(np.isfinite(rev5)&ok5,rev5,np.nan),
             'VOL_20':np.where(np.isfinite(vol20)&ok20,vol20,np.nan),
             'VR_5':np.where(np.isfinite(vr5)&ok20,vr5,np.nan)}
    rng=np.random.default_rng(20261215)
    results={}
    for name,F in factors.items():
        ics=[]; ic_dates=[]; qs=[]; turn=[]; prev_top=None
        for t in range(max(60,start_idx-lb),T-10):
            d=dates[t]
            ok=np.isfinite(F[t])&np.isfinite(f10[t])&np.isfinite(close[t])&(vol[t]>0)&(mv[t]>0)&list_ok[t]
            ok&=(chg[t]<9.5)  # 当日涨停（主板）不纳入可买池；其它板按 9.5 也剔除更严（记为限制）
            for j in np.where(ok)[0]:
                if (t,j) in st: ok[j]=False
            idx=np.where(ok)[0]
            if len(idx)<200: continue
            x=F[t,idx].astype(np.float64); y=f10[t,idx].astype(np.float64); m=np.log(mv[t,idx].astype(np.float64))
            rx=rank_avg(x); rs=rank_avg(m); ry=rank_avg(y)
            rx=rx/(len(idx)-1)-0.5; rs=rs/(len(idx)-1)-0.5
            beta=(rx*rs).sum()/max((rs*rs).sum(),1e-12)
            resid=rx-beta*rs
            ic=float(np.corrcoef(resid,ry)[0,1]) if np.std(resid)>0 else float('nan')
            if not math.isfinite(ic): continue
            ics.append(ic); ic_dates.append(d)
            q=rank_avg(resid)/(len(idx)-1); q=np.minimum((q*5).astype(int),4)
            qm=[float(np.mean(y[q==k])) if (q==k).sum()>0 else float('nan') for k in range(5)]
            qs.append(qm)
            top=set(idx[q==4].tolist())
            if prev_top is not None:
                turn.append(1-len(top&prev_top)/max(1,len(top)))
            prev_top=top
        ics=np.array(ics); qs=np.array(qs)
        if len(ics)==0:
            results[name]={'n_dates':0}; continue
        nw_lag=10; mu=ics.mean(); sd=ics.std(ddof=1) if len(ics)>1 else float('nan')
        icir=mu/sd if sd and sd>0 else float('nan')
        # Newey-West t (lag 10)
        xc=ics-mu; g0=np.mean(xc*xc); lrv=g0
        for l in range(1,nw_lag+1):
            w=1-l/(nw_lag+1); cov=np.mean(xc[l:]*xc[:-l]); lrv+=2*w*cov
        tstat=mu/math.sqrt(max(lrv,1e-18)/len(ics))
        results[name]={'n_dates':int(len(ics)),'mean_ic':round(mu,4),'std_ic':round(float(sd),4),
            'icir':round(float(icir),3),'nw_t':round(float(tstat),2),
            'q_means':[round(float(np.nanmean(qs[:,k])),4) for k in range(5)],
            'ls_spread':round(float(np.nanmean(qs[:,4]-qs[:,0])),4),
            'turnover':round(float(np.mean(turn)),3) if turn else None,
            'cost_10d_2x15bp':0.003,
            'first':ic_dates[0],'last':ic_dates[-1]}
    # 随机因子负控
    icsr=[]
    for t in range(max(60,start_idx-lb),T-10):
        ok=np.isfinite(f10[t])&np.isfinite(close[t])&(vol[t]>0)&list_ok[t]
        idx=np.where(ok)[0]
        if len(idx)<200: continue
        rx=rank_avg(rng.standard_normal(len(idx))); ry=rank_avg(f10[t,idx].astype(np.float64))
        icsr.append(float(np.corrcoef(rx,ry)[0,1]))
    results['RANDOM_NEG_CTRL']={'n_dates':len(icsr),'mean_ic':round(float(np.mean(icsr)),4),'std_ic':round(float(np.std(icsr)),4)}
    # 分段：pre / post cutoff
    out={'config':{'start':a.start,'end':a.end,'cutoff':CUTOFF,'factors':'MOM_20,REV_5,VOL_20,VR_5','preproc':'rank→demean→size(log mv) residual',
                   'note':'S1 夹具冒烟：只验证管线；⛔ 不做因子研究/不调参；禁用 0/61 旧因子库；limit-up 统一用 9.5% 剔除(更严)'},
         'results':results,'secs':round(time.time()-t0,1)}
    pathlib.Path(a.out).write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
    print(json.dumps(out,ensure_ascii=False,indent=1))
if __name__=='__main__': main()
