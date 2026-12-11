"""V8.1 research reset: cross-asset, basis, funding and multi-day directional hypotheses.
Public historical proxy data only. No trade, account, or deployment functions."""
import argparse, concurrent.futures as cf, hashlib, io, json, tempfile, os, urllib.request, zipfile
import numpy as np
import pandas as pd
from numba import njit
from strategy_v619_sol import clean
ASSETS=["BTCUSDT","ETHUSDT","SOLUSDT"]
LOTS={"BTCUSDT":.01,"ETHUSDT":.5,"SOLUSDT":5.}
MONTHS=pd.period_range("2024-01","2026-11",freq="M")
# Gross 4:1. Previously used longer swing hypotheses, not historical winner matching.
BRACKETS=[(.04,.01,24),(.08,.02,72),(.12,.03,168)]
PERIODS={"train":("2024-01-01","2025-01-01"),"calibration":("2025-01-01","2025-07-01"),
 "validation":("2025-07-01","2026-01-01"),"test_reused":("2026-01-01","2026-11-15"),
 "late_nov_unverified":("2026-11-15","2026-12-01")}
FEE=.0113
SPREAD=.00036; IMPACT=.00032; CARRY=.0001
def save(name,obj):
    with open("v81_"+name+".json","w") as f:json.dump(clean(obj),f,allow_nan=False)
    print("V81_"+name.upper()+"="+json.dumps(clean(obj),allow_nan=False)[:3000],flush=True)
def archive(job):
    sym,month,kind=job;m=str(month)
    root="https://data.binance.vision/data/"
    if kind=="funding":
        path=f"futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip"
    else:
        prefix="spot" if kind=="spot" else "futures/um"
        path=f"{prefix}/monthly/klines/{sym}/1h/{sym}-1h-{m}.zip"
    try:
        with urllib.request.urlopen(urllib.request.Request(root+path,headers={"User-Agent":"V81-public-research"}),timeout=50) as r:raw=r.read()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            with z.open(z.namelist()[0]) as f:
                if kind=="funding":
                    a=pd.read_csv(f)
                    if not {"calc_time","last_funding_rate"}.issubset(a.columns):raise ValueError("unexpected funding schema")
                    t=pd.to_numeric(a.calc_time,errors="raise").to_numpy(np.int64)
                    a=pd.DataFrame({"funding":pd.to_numeric(a.last_funding_rate,errors="raise")})
                else:
                    a=pd.read_csv(f,header=None,usecols=[0,1,2,3,4,5],low_memory=False)
                    a=a.apply(pd.to_numeric,errors="coerce").dropna()
                    t=a[0].to_numpy(np.int64);a=a.drop(columns=0);a.columns=["o","h","l","c","v"]
        t=np.where(t>=10**14,t//1000000,t//1000)
        a.index=pd.to_datetime(t,unit="s",utc=True)
        start=pd.Timestamp(month.start_time,tz="UTC");end=pd.Timestamp((month+1).start_time,tz="UTC")
        if a.index.has_duplicates or not a.index.is_monotonic_increasing or not ((a.index>=start)&(a.index<end)).all():raise ValueError("invalid archive times")
        if kind=="funding":
            if len(a)<1 or not np.isfinite(a.funding).all() or (a.funding.abs()>.1).any():raise ValueError("invalid funding")
            if not (a.index==a.index.floor("h")).all():raise ValueError("non-hourly funding timestamp")
            if (a.index[0]-start).total_seconds()>8*3600 or (end-a.index[-1]).total_seconds()>8*3600 or (np.diff(a.index.asi8)>8*3600*10**9).any():raise ValueError("funding coverage gap")
        else:
            expected=pd.date_range(start,end,freq="h",inclusive="left")
            if not a.index.equals(expected):raise ValueError("hourly coverage gap")
            if not ((a[["o","h","l","c"]]>0).all(axis=1)&(a.h>=a[["o","c","l"]].max(axis=1))&(a.l<=a[["o","c","h"]].min(axis=1))&(a.v>=0)).all():raise ValueError("invalid OHLC")
        return a,dict(asset=sym,month=m,kind=kind,rows=len(a),sha256=hashlib.sha256(raw).hexdigest())
    except Exception as e:return None,dict(asset=sym,month=m,kind=kind,error=str(e))
def load():
    jobs=[(s,m,k) for s in ASSETS for m in MONTHS for k in ["perp","spot","funding"]]
    with cf.ThreadPoolExecutor(max_workers=10) as pool:r=list(pool.map(archive,jobs))
    save("coverage",[v for _,v in r]);out={}
    for s in ASSETS:
        out[s]={}
        for kind in ["perp","spot","funding"]:
            files=[a for a,v in r if v["asset"]==s and v["kind"]==kind]
            if any(a is None for a in files):
                if kind=="perp":raise RuntimeError("perpetual archive coverage failed: "+s)
                out[s][kind]=None
            else:
                joined=pd.concat(files)
                if kind=="funding" and (np.diff(joined.index.asi8)>8*3600*10**9).any():
                    out[s][kind]=None
                    print("V81_FUNDING_DISABLED: cross-month settlement gap "+s,flush=True)
                else:out[s][kind]=joined
    return out
def mask(ts,*,period,h):
    start,end=PERIODS[period]
    return np.asarray((ts>=pd.Timestamp(start,tz="UTC"))&(ts+pd.Timedelta(hours=h+1)<pd.Timestamp(end,tz="UTC")))
def signals(data,s):
    a=data[s]["perp"];c=a.c;lp=np.log(c);r=lp.diff()
    vol=r.rolling(24).std()*np.sqrt(24);r24=lp.diff(24);r168=lp.diff(168)
    trend=np.sign(r168);strong=(r168.abs()>2*vol)
    prev_hi=c.shift(1).rolling(168).max();prev_lo=c.shift(1).rolling(168).min()
    other=[x for x in ASSETS if x!=s]
    peer24=sum(np.log(data[x]["perp"].c).diff(24) for x in other)/2
    peer6=sum(np.log(data[x]["perp"].c).diff(6) for x in other)/2
    residual=r24-peer24;sd=residual.rolling(168).std()
    cross=pd.DataFrame({x:np.log(data[x]["perp"].c).diff(168) for x in ASSETS})
    rank=cross.rank(axis=1,method="average")[s]
    squeeze=vol<vol.rolling(168).quantile(.25)
    # first event rather than continuous re-entry for technical hypotheses
    def transition(x):
        x=pd.Series(x,index=a.index).fillna(0).astype(np.int8)
        return x.where(x!=x.shift(1),0)
    out={
      "weekly_trend":transition(np.where(strong,trend,0)),
      "seven_day_breakout":transition(np.where(c>prev_hi,1,np.where(c<prev_lo,-1,0))),
      "market_confirmed_trend":transition(np.where(strong&(np.sign(peer24)==trend),trend,0)),
      "cross_asset_leadlag":transition(np.where((peer6.abs()>vol*.5)&(np.sign(peer6)*r24<peer6.abs()),np.sign(peer6),0)),
      "relative_reversion":transition(np.where(residual>2*sd,-1,np.where(residual< -2*sd,1,0))),
      "relative_momentum":transition(np.where((rank==3)&(r168>0),1,np.where((rank==1)&(r168<0),-1,0))),
      "compression_breakout":transition(np.where(squeeze.shift(1,fill_value=False)&(r.abs()>vol*.25),np.sign(r),0)),
      "bear_regime_short":transition(np.where((r168< -2*vol)&(r24<0)&(peer24<0),-1,0)),
      "pullback_in_trend":transition(np.where((trend*r24< -vol*.5)&strong&(trend*r>0),trend,0))
    }
    spot=data[s]["spot"]
    if spot is not None:
        basis=(c/spot.c-1).reindex(a.index);z=(basis-basis.rolling(168).mean())/basis.rolling(168).std().clip(lower=1e-6)
        out["basis_dislocation"]=transition(np.where(z>2,-1,np.where(z< -2,1,0)))
    fund=data[s]["funding"]
    if fund is not None:
        # At completed hour only funding prints already published at or before its start.
        f=fund.funding.reindex(a.index).ffill(limit=8)
        qhi=f.rolling(168,min_periods=168).quantile(.9);qlo=f.rolling(168,min_periods=168).quantile(.1)
        out["crowded_funding_reversal"]=transition(np.where((f>qhi)&(f>0)&(r24<0),-1,np.where((f<qlo)&(f<0)&(r24>0),1,0)))
    return out
@njit
def replay_kernel(a,funding,sig,m,tg,st,h,lot,fee,spread,impact,carry,actualfund):
    eq=1000.;peak=eq;dd=0.;nexti=0;n=0;wins=0;losses=0;pos=0.;neg=0.;costs=0.;fundpnl=0.
    rej=0;lotrej=0;unresolved=0;th=0;sh=0;to=0;planned=0.;grosspnl=0.
    pn=np.empty(len(sig));entries=np.empty(len(sig),np.int64)
    for z in range(len(sig)):
        if not m[z] or sig[z]==0 or z+1<nexti or eq<=0:continue
        i=z+1;end=i+h;d=sig[z];p=a[i,0]
        if end>=len(a) or not np.isfinite(p):unresolved+=1;continue
        # Check eligibility at the completed signal close, then at the next-open
        # execution proxy. Reserve adverse funding even in signed-funding replay.
        signal_price=a[z,3]
        if not np.isfinite(signal_price) or signal_price<=0:unresolved+=1;continue
        signal_plan=2*fee/(lot*signal_price)+spread+2*impact+carry*h/8.
        plan=2*fee/(lot*p)+spread+2*impact+carry*h/8.
        if tg-signal_plan<2*(st+signal_plan) or tg-plan<2*(st+plan):rej+=1;continue
        qty=np.floor(min(eq/p,eq*.005/(p*(st+plan)))/lot)*lot
        if qty<lot:lotrej+=1;continue
        px=0.;exitidx=end;why=0;badpath=False;worst=0.;fp=0.
        for j in range(i,end):
            if not np.isfinite(a[j,:]).all():badpath=True;break
            # Funding at the entry-hour boundary is ambiguous: charge debits,
            # never credit receipts. Interior settled hours use signed funding.
            if actualfund:
                payment=-d*funding[j]*a[j,0]/p
                fp+=min(0.,payment) if j==i else payment
            bad=a[j,2] if d==1 else a[j,1];good=a[j,1] if d==1 else a[j,2]
            worst=max(worst,-d*(bad/p-1.))
            if d*(bad-p*(1-d*st))<=0:
                px=min(a[j,0],p*(1-d*st)) if d==1 else max(a[j,0],p*(1-d*st));exitidx=j;why=-1;break
            if d*(good-p*(1+d*tg))>=0:
                px=p*(1+d*tg);exitidx=j;why=1;break
        if why==0 and not badpath:
            if not np.isfinite(a[end,0]):badpath=True
            else:
                px=a[end,0]
                # Timeout exit at settlement boundary: debit only.
                if actualfund:fp+=min(0.,-d*funding[end]*px/p)
        if badpath:unresolved+=1;nexti=end+1;continue
        cost=2*fee/(lot*p)+spread+2*impact
        if not actualfund:fp=-carry*max(1,exitidx-i+1)/8.
        # Stress reserve applied separately by caller via carry on proxy-only run.
        gross=qty*p*d*(px/p-1.)
        cashfund=qty*p*fp
        pnl=gross-qty*p*cost+cashfund
        dd=max(dd,1-(eq-qty*p*(worst+cost)+min(0.,cashfund))/peak)
        eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/peak)
        if pnl>0:wins+=1;pos+=pnl
        elif pnl<0:losses+=1;neg-=pnl
        th+=why==1;sh+=why==-1;to+=why==0
        costs+=qty*p*cost;fundpnl+=cashfund;grosspnl+=gross;planned+=(tg-plan)/(st+plan)
        pn[n]=pnl;entries[n]=i;n+=1;nexti=exitidx+1
    return (eq,dd,n,wins,losses,pos,neg,costs,fundpnl,rej,lotrej,unresolved,th,sh,to,planned,grosspnl,pn[:n],entries[:n])
def replay(a,f,sig,m,tg,st,h,lot,scenario):
    fee=FEE;spread=SPREAD;impact=IMPACT;carry=CARRY
    actual=f is not None and scenario=="historical_funding_proxy"
    if scenario=="stress":spread*=2;impact*=2;carry*=2
    if scenario=="fractional_same_fee":
        newlot=lot/1000.;fee*=newlot/lot;lot=newlot
    fr=f if f is not None else np.zeros(len(a))
    e,dd,n,w,l,pos,neg,cost,fp,r,lr,u,th,sh,to,rr,g,pn,entries=replay_kernel(a,fr,sig,m,tg,st,h,lot,fee,spread,impact,carry,actual)
    return dict(n=n,ret=100*(e/1000-1),net=e-1000,dd=100*dd,win_rate=w/n if n else None,payoff=(pos/w)/(neg/l) if w and l else None,
      pf=pos/neg if neg else None,planned_rr=rr/n if n else None,fee_spread_impact=cost,funding_pnl=fp,gross_pnl=g,rr_rejected=r,lot_rejected=lr,
      unresolved=u,target_hits=th,stop_hits=sh,timeout_hits=to),pn,entries
def carry_diagnostic(data,s):
    # Equal unit long spot / short perp. Diagnostic only, not same directional
    # criteria. No leveraged hedge; 50% spot and 50% derivative notional.
    x=data[s]
    if x["spot"] is None or x["funding"] is None:return []
    c=x["perp"].c;sp=x["spot"].c;ts=c.index;fr=x["funding"].funding.reindex(ts).fillna(0)
    basis=c/sp-1
    out=[]
    for period in PERIODS:
        m=mask(ts,period=period,h=168);idx=np.flatnonzero(m & (basis.to_numpy()>.002))
        nexti=-1;rs=[]
        for i in idx:
            if i<nexti:continue
            j=i+1;k=j+168
            if k>=len(c):continue
            p=x["perp"].o.iloc[j];q=x["spot"].o.iloc[j]
            qty=1000/(2*max(p,q))
            # Conservative low-tier spot round trip 0.8%; derivative modeled
            # commissions/spread/impact. Funding settles on proxy venue.
            funding=float((fr.iloc[j+1:k]*x["perp"].o.iloc[j+1:k]).sum())
            funding+=min(0.,float(fr.iloc[j]*p))+min(0.,float(fr.iloc[k]*x["perp"].o.iloc[k]))
            cash=qty*((x["spot"].o.iloc[k]-q)-(x["perp"].o.iloc[k]-p)+funding)
            cash-=qty*q*.008+qty*p*(SPREAD+2*IMPACT)+2*FEE*qty/LOTS[s]
            rs.append(cash);nexti=k
        out.append(dict(asset=s,period=period,n=len(rs),mean_net=float(np.mean(rs)) if rs else None,total_noncompounded=float(np.sum(rs)),status="diagnostic_not_qualified"))
    return out
def run(data,smoke=False):
    rows=[];cal=[];controls=[];carry=[];families={}
    for s in ASSETS:
        x=data[s];a=np.ascontiguousarray(x["perp"][["o","h","l","c"]].to_numpy(np.float64));ts=x["perp"].index
        f=x["funding"].funding.reindex(ts).fillna(0).to_numpy(np.float64) if x["funding"] is not None else None
        ss=signals(data,s);families[s]=list(ss);carry+=carry_diagnostic(data,s)
        for name,signal in ss.items():
            sig=signal.to_numpy(np.int8)
            for tg,st,h in BRACKETS:
                rec=dict(asset=s,family=name,target=tg,stop=st,horizon=h)
                r,_,_=replay(a,f,sig,mask(ts,period="calibration",h=h),tg,st,h,LOTS[s],"base")
                cal.append(dict(**rec,**r))
                for period in PERIODS:
                    if period=="train":continue
                    m=mask(ts,period=period,h=h)
                    for scenario in ["base","stress","fractional_same_fee"]+(["historical_funding_proxy"] if f is not None else []):
                        r,pn,entries=replay(a,f,sig,m,tg,st,h,LOTS[s],scenario)
                        # Weekly P&L summaries and actual active weeks.
                        weeks=ts[entries].strftime("%G-W%V")
                        wk=pd.Series(pn).groupby(weeks).sum().to_numpy() if len(pn) else np.array([])
                        rows.append(dict(**rec,period=period,scenario=scenario,**r,active_weeks=len(wk),
                          positive_weeks=float(np.mean(wk>0)) if len(wk) else None))
                    # Placebo with same signal timestamps and shuffled directions
                    # within month; compare five fixed seeds at base economics.
                    for seed in [81,181,281,381,481]:
                        random=np.zeros(len(sig),np.int8);mo=ts.strftime("%Y-%m").to_numpy()
                        for month in np.unique(mo[m]):
                            rng=np.random.default_rng(seed+int(month.replace("-","")))
                            ids=np.flatnonzero(m&(mo==month)&(sig!=0))
                            random[ids]=rng.permutation(sig[ids])
                        r,_,_=replay(a,f,random,m,tg,st,h,LOTS[s],"base")
                        controls.append(dict(**rec,period=period,seed=seed,**r))
        save("replays",rows);save("calibration",cal);save("controls",controls);save("carry_diagnostic",carry)
    # Freeze one leader per family; no test selection. Require all historical
    # gates and actual funding proxy robustness before flagging research candidate.
    gates=[]
    for family in sorted(set(v["family"] for v in cal)):
        pool=[v for v in cal if v["family"]==family]
        lead=max(pool,key=lambda v:(v["n"]>=30 and v["unresolved"]==0,v["net"]))
        match=lambda v:all(v[k]==lead[k] for k in ["asset","family","target","stop","horizon"])
        chosen=[v for v in rows if match(v)]
        req=[v for v in chosen if v["period"]!="calibration" and v["scenario"] in ["base","stress","historical_funding_proxy"]]
        ctrl=[v["ret"] for v in controls if match(v) and v["period"]=="test_reused"]
        main=[v for v in chosen if v["period"]=="test_reused" and v["scenario"]=="base"]
        ok=lead["n"]>=30 and lead["net"]>0 and lead["unresolved"]==0 and len(req)==9 and all(v["n"]>=30 and v["net"]>0 and v["unresolved"]==0 and (v["payoff"] or 0)>=2 for v in req)
        beats=len(main)==1 and len(ctrl)==5 and main[0]["ret"]>np.median(ctrl)
        gates.append(dict(family=family,leader=lead,evaluations=chosen,control_median=float(np.median(ctrl)) if ctrl else None,
            historical_pass=bool(ok and beats),prospective_pass=False))
    save("gate",dict(funding_available={s:data[s]["funding"] is not None for s in ASSETS},spot_available={s:data[s]["spot"] is not None for s in ASSETS},families=families,calibration_candidates=len(cal),historical_passes=sum(v["historical_pass"] for v in gates),leaders=gates,qualified=0,
      note="No qualification without verified venue execution and prospectively frozen data."))
    if smoke:
        assert len(cal)==len(ASSETS)*11*len(BRACKETS)
        assert all(v["n"]==v["target_hits"]+v["stop_hits"]+v["timeout_hits"] for v in rows)
        assert len(gates)==11 and len(carry)==len(ASSETS)*len(PERIODS)
        assert any(v["n"]>0 for v in carry)
        assert len(rows)==len(cal)*4*4 and len(controls)==len(cal)*4*5
        print("V81_SMOKE_PASSED",flush=True)
def smoke():
    # Deterministic unit fixtures exercise boundaries before the broad integration test.
    check_ts=pd.date_range("2025-06-30 20:00",periods=10,freq="h",tz="UTC")
    assert mask(check_ts,period="calibration",h=2).tolist()==[True,False,False,False,False,False,False,False,False,False]
    aa=np.full((12,4),100.);ss=np.zeros(12,np.int8);ss[1]=1
    mm=np.ones(12,dtype=np.bool_);ff=np.zeros(12);ff[2]=.001;ff[4]=.002
    rr,_,_=replay(aa,ff,ss,mm,.04,.01,2,1.,"historical_funding_proxy")
    assert rr["n"]==1 and rr["timeout_hits"]==1 and rr["funding_pnl"]<0
    ff=-ff
    rr,_,_=replay(aa,ff,ss,mm,.04,.01,2,1.,"historical_funding_proxy")
    assert rr["n"]==1 and rr["funding_pnl"]==0.
    aa[2,1]=105.;aa[2,2]=98.
    rr,_,_=replay(aa,ff,ss,mm,.04,.01,2,1.,"base")
    assert rr["n"]==1 and rr["stop_hits"]==1 and rr["target_hits"]==0
    aa[2,:]=np.nan
    rr,_,_=replay(aa,ff,ss,mm,.04,.01,2,1.,"base")
    assert rr["n"]==0 and rr["unresolved"]==1
    rng=np.random.default_rng(81);ts=pd.date_range("2024-01-01","2026-11-30 23:00",freq="h",tz="UTC");out={}
    for s in ASSETS:
        p=100*np.exp(np.cumsum(rng.normal(0,.007,len(ts))));o=np.r_[p[0],p[:-1]]
        a=pd.DataFrame(dict(o=o,h=np.maximum(o,p)*1.001,l=np.minimum(o,p)*.999,c=p,v=1.),index=ts)
        sp=a.copy();sp[["o","h","l","c"]]*=.997
        f=pd.DataFrame(dict(funding=rng.normal(.0001,.0002,len(ts[::8]))),index=ts[::8])
        out[s]=dict(perp=a,spot=sp,funding=f)
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        try:os.chdir(d);run(out,True)
        finally:os.chdir(cwd)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");args=p.parse_args()
    if args.smoke:smoke()
    else:run(load())
