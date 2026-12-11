"""V8.2 capital feasibility and minute execution. Research only."""
import argparse, concurrent.futures as cf, hashlib,io,json,os,tempfile,urllib.request,zipfile
import numpy as np
import pandas as pd
from numba import njit
from strategy_v81_external_edge import ASSETS,LOTS,MONTHS,BRACKETS,PERIODS,FEE,SPREAD,IMPACT,CARRY,archive,signals,mask,clean
SMALL={"BTCUSDT":.0001,"ETHUSDT":.001,"SOLUSDT":.1}
SEEDS=[82,182,282,382,482]
# Smaller contract fee is conditional: same flat fee per minimum unit, not verified.
SCENARIOS=["standard","standard_stress","standard_funding_proxy","small_flat_assumed","small_flat_stress",
           "fractional_same_unit","fractional_stress","small_funding_proxy","fractional_funding_proxy"]
def save(name,v):
    with open("v82_"+name+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
    print("V82_"+name.upper()+"="+json.dumps(clean(v),allow_nan=False)[:2000],flush=True)
def minute_archive(job):
    s,m=job;root="https://data.binance.vision/data/futures/um/monthly/klines"
    url=f"{root}/{s}/1m/{s}-1m-{m}.zip"
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"V82-research"}),timeout=90) as r:raw=r.read()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            a=pd.read_csv(z.open(z.namelist()[0]),header=None,usecols=[0,1,2,3,4,5],low_memory=False)
        a=a.apply(pd.to_numeric,errors="coerce").dropna()
        t=a[0].to_numpy(np.int64);t=np.where(t>=10**14,t//1000000,t//1000)
        a.index=pd.to_datetime(t,unit="s",utc=True)
        a=a.drop(columns=0);a.columns=["o","h","l","c","v"]
        start=pd.Timestamp(m.start_time,tz="UTC");end=pd.Timestamp((m+1).start_time,tz="UTC")
        expected=pd.date_range(start,end,freq="min",inclusive="left")
        if not a.index.equals(expected):raise ValueError("minute coverage mismatch")
        if not ((a[["o","h","l","c"]]>0).all(axis=1)&(a.h>=a[["o","c","l"]].max(axis=1))&(a.l<=a[["o","c","h"]].min(axis=1))&(a.v>=0)).all():raise ValueError("invalid OHLCV")
        return a,dict(asset=s,month=str(m),kind="minute_perp",rows=len(a),sha256=hashlib.sha256(raw).hexdigest())
    except Exception as e:return None,dict(asset=s,month=str(m),kind="minute_perp",error=str(e))
def reconcile_hourly(asset,hourly,original):
    if not hourly.index.equals(original.index):raise RuntimeError("hourly/minute index mismatch "+asset)
    cols=["o","h","l","c"];a=hourly[cols].to_numpy();b=original[cols].to_numpy()
    if not np.isfinite(a).all() or not np.isfinite(b).all() or (a<=0).any() or (b<=0).any():
        raise RuntimeError("invalid reconciliation prices "+asset)
    bad=~np.isclose(a,b,rtol=1e-10,atol=1e-8)
    bp=np.abs(a/b-1.)*10000
    ids=np.flatnonzero(bad.any(axis=1))
    return dict(asset=asset,hours=len(a),mismatched_hours=len(ids),mismatch_fraction=float(len(ids)/len(a)),
        fields={col:dict(mismatch_count=int(bad[:,j].sum()),max_abs_bps=float(bp[:,j].max()),
                         p99_abs_bps=float(np.quantile(bp[:,j],.99))) for j,col in enumerate(cols)},
        examples=[dict(hour=str(hourly.index[i]),minute_aggregate=dict(zip(cols,a[i].tolist())),
                       independent_hourly=dict(zip(cols,b[i].tolist()))) for i in ids[:20]],
        canonical_source="validated_one_minute_aggregate",exact_v81_price_replication=not bool(len(ids)))

def load():
    jobs=[(s,m) for s in ASSETS for m in MONTHS]
    with cf.ThreadPoolExecutor(max_workers=6) as pool:r=list(pool.map(minute_archive,jobs))
    audit=[v for a,v in r];save("coverage",audit)
    if any(a is None for a,v in r):raise RuntimeError("required minute coverage incomplete")
    minute={s:pd.concat([a for a,v in r if v["asset"]==s]) for s in ASSETS}
    del r
    # Independent hourly archives are reconciliation references; all futures
    # signals are rebuilt from the same validated minute series as execution.
    jobs=[(s,m,k) for s in ASSETS for m in MONTHS for k in ["perp","spot","funding"]]
    with cf.ThreadPoolExecutor(max_workers=8) as pool:r=list(pool.map(archive,jobs))
    audit.extend(v for a,v in r);save("coverage",audit)
    data={};parity=[]
    for s in ASSETS:
        data[s]={}
        for k in ["perp","spot","funding"]:
            files=[a for a,v in r if v["asset"]==s and v["kind"]==k]
            if any(a is None for a in files):
                if k=="perp":raise RuntimeError("hourly price archive missing")
                data[s][k]=None;continue
            joined=pd.concat(files)
            if k=="funding" and (np.diff(joined.index.asi8)>8*3600*10**9).any():data[s][k]=None
            else:data[s][k]=joined
        hourly=minute[s].resample("h").agg(dict(o="first",h="max",l="min",c="last",v="sum"))
        original=data[s]["perp"]
        # One canonical price series for both signals and fills. Independent
        # hourly archive is a reconciliation reference, never mixed into fills.
        report=reconcile_hourly(s,hourly,original)
        parity.append(report)
        save("hourly_parity",parity)
        if report["mismatched_hours"]:
            print("V82_PRICE_SOURCE_DIVERGENCE "+s+"; signals rebuilt from validated minute bars",flush=True)
        data[s]["perp"]=hourly
    save("hourly_parity",parity)
    return data,minute
def scenario(s,name):
    lot=LOTS[s];fee=FEE;spread=SPREAD;impact=IMPACT;carry=CARRY
    if name.startswith("small"):lot=SMALL[s]
    if name.startswith("fractional"):
        lot=LOTS[s]/1000.;fee=FEE*lot/LOTS[s]
    if name.endswith("stress"):spread*=2;impact*=2;carry*=2
    return lot,fee,spread,impact,carry,name.endswith("funding_proxy")

@njit
def outcomes(a,fr,anchors,tg,st,h):
    # Two directions at every hourly signal. Price-path outcomes never determine
    # entry selection. Entry follows completed hour at next-minute open.
    n=len(anchors);out=np.full((n,2,6),np.nan)
    for z in range(n):
        i=anchors[z];end=i+h
        if end>=len(a) or not np.isfinite(a[i,0]):continue
        p=a[i,0]
        for s in range(2):
            d=1 if s==0 else -1;px=0.;exitidx=end;reason=0;worst=0.;fp=0.;ok=True
            for j in range(i,end):
                if not np.isfinite(a[j,:]).all():ok=False;break
                f=-d*fr[j]*a[j,0]/p
                fp+=min(0.,f) if j==i else f
                bad=a[j,2] if d==1 else a[j,1];good=a[j,1] if d==1 else a[j,2]
                worst=max(worst,-d*(bad/p-1.))
                if d*(bad-p*(1-d*st))<=0:
                    px=min(a[j,0],p*(1-d*st)) if d==1 else max(a[j,0],p*(1-d*st))
                    exitidx=j;reason=-1;break
                if d*(good-p*(1+d*tg))>=0:
                    px=p*(1+d*tg);exitidx=j;reason=1;break
            if not ok:continue
            if reason==0:
                if not np.isfinite(a[end,0]):continue
                px=a[end,0];fp+=min(0.,-d*fr[end]*px/p)
            out[z,s,0]=d*(px/p-1.);out[z,s,1]=exitidx;out[z,s,2]=reason
            out[z,s,3]=worst;out[z,s,4]=fp;out[z,s,5]=p
    return out

@njit
def kernel(a,anchors,sig,m,out,tg,st,h,sc,capital,rows):
    lot,fee,spread,impact,carry,actual=sc
    eq=capital;peak=eq;dd=0.;nexti=-1;n=0;c=np.zeros(8,np.int64);mincap=np.empty(len(sig));nc=0
    gross_total=0.;cost_total=0.;fund_total=0.
    for z in range(len(sig)):
        if not m[z] or sig[z]==0 or eq<=0:continue
        i=anchors[z]
        if i<nexti:c[7]+=1;continue
        c[0]+=1
        if i>=len(a) or i<1 or not np.isfinite(a[i,0]) or not np.isfinite(a[i-1,3]):c[3]+=1;continue
        p=a[i,0];sp=a[i-1,3]
        plan=2*fee/(lot*p)+spread+2*impact+carry*h/480.
        signalplan=2*fee/(lot*sp)+spread+2*impact+carry*h/480.
        if tg-plan<2*(st+plan) or tg-signalplan<2*(st+signalplan):c[1]+=1;continue
        risk=st+plan
        required=max(lot*p,lot*p*risk/.005);mincap[nc]=required;nc+=1
        qty=np.floor(min(eq/p,eq*.005/(p*risk))/lot)*lot
        if qty<lot:c[2]+=1;continue
        side=0 if sig[z]==1 else 1;v=out[z,side]
        if not np.isfinite(v[0]):c[3]+=1;nexti=i+h+1;continue
        e=int(v[1]);reason=int(v[2]);cost=2*fee/(lot*p)+spread+2*impact
        funding=v[4] if actual else -carry*max(1,e-i+1)/480.
        gross=qty*p*v[0];cashcost=qty*p*cost;cashfund=qty*p*funding
        pnl=gross-cashcost+cashfund
        dd=max(dd,1-(eq-qty*p*(v[3]+cost)+min(0.,cashfund))/peak)
        eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/peak)
        c[4 if reason==1 else 5 if reason==-1 else 6]+=1
        gross_total+=gross;cost_total+=cashcost;fund_total+=cashfund
        rows[n,0]=i;rows[n,1]=e;rows[n,2]=sig[z];rows[n,3]=pnl;rows[n,4]=(tg-plan)/risk
        rows[n,5]=cashcost;rows[n,6]=cashfund;rows[n,7]=reason;rows[n,8]=qty;n+=1;nexti=e+1
    return eq,dd,c,n,mincap[:nc],gross_total,cost_total,fund_total

def replay(a,anchors,sig,m,out,tg,st,h,sc,capital=1000.):
    rows=np.empty((int(np.count_nonzero(sig[m])),9))
    eq,dd,c,n,mc,g,co,f=kernel(a,anchors,sig,m,out,tg,st,h,np.asarray(sc,np.float64),capital,rows)
    rows=rows[:n];p=rows[:,3];w=p[p>0];l=-p[p<0]
    r=dict(zip(["signals","rr_rejected","lot_rejected","unresolved","target_hits","stop_hits","timeout_hits","blocked"],map(int,c)))
    r.update(n=n,net=eq-capital,ret=100*(eq/capital-1),dd=100*dd,win_rate=len(w)/n if n else None,
        payoff=w.mean()/l.mean() if len(w) and len(l) else None,pf=w.sum()/l.sum() if len(l) else None,
        planned_rr=rows[:,4].mean() if n else None,gross_pnl=g,cost=co,funding_pnl=f,
        min_capital_median=float(np.median(mc)) if len(mc) else None,
        min_capital_q90=float(np.quantile(mc,.9)) if len(mc) else None,
        affordable_at_1000=float(np.mean(mc<=1000)) if len(mc) else None)
    return r,rows
def controls(sig,ts,m,seed,mode):
    r=np.zeros(len(sig),np.int8);mo=ts.strftime("%Y-%m").to_numpy()
    for month in np.unique(mo[m]):
        rng=np.random.default_rng(seed+int(month.replace("-",""))*100)
        idx=np.flatnonzero(m&(mo==month));active=idx[sig[idx]!=0];d=sig[active]
        if mode=="direction":r[active]=rng.permutation(d)
        elif len(active):r[rng.choice(idx,len(active),replace=False)]=rng.permutation(d)
    return r
def key(v):return tuple(v[k] for k in ["asset","family","target","stop","horizon"])
def run(data,minute,smoke=False):
    R=[];C=[];T=[];leaders=[];audit=[]
    # All 99 prior combinations, no test-based pruning.
    for s in ASSETS:
        x=data[s];df=minute[s];ts=x["perp"].index
        a=np.ascontiguousarray(df[["o","h","l","c"]].to_numpy(np.float64))
        anchors=df.index.get_indexer(ts+pd.Timedelta(hours=1)).astype(np.int64)
        if anchors[-1]==-1:anchors[-1]=len(a)
        if (anchors[:-1]<1).any():raise RuntimeError("missing minute anchor")
        f=x["funding"];fr=np.zeros(len(a)) if f is None else f.funding.reindex(df.index).fillna(0).to_numpy(np.float64)
        ss=signals(data,s);audit.append(dict(asset=s,families=list(ss),minute_rows=len(a),funding_available=f is not None))
        for tg,st,hh in BRACKETS:
            h=hh*60;out=outcomes(a,fr,anchors,tg,st,h)
            for name,series in ss.items():
                sig=series.to_numpy(np.int8);rec=dict(asset=s,family=name,target=tg,stop=st,horizon=hh)
                for period in PERIODS:
                    if period=="train":continue
                    m=mask(ts,period=period,h=hh)
                    for sc in SCENARIOS:
                        if sc.endswith("funding_proxy") and f is None:continue
                        r,rows=replay(a,anchors,sig,m,out,tg,st,h,scenario(s,sc))
                        R.append(dict(**rec,period=period,scenario=sc,**r))
                        if sc in ["standard","small_flat_assumed","fractional_same_unit"]:
                            # Compact individual ledger for independently checking accounting.
                            for v in rows:T.append(dict(**rec,period=period,scenario=sc,entry=str(df.index[int(v[0])]),exit=str(df.index[int(v[1])]),side=int(v[2]),pnl=v[3],rr=v[4],cost=v[5],funding=v[6],reason=int(v[7]),qty=v[8]))
                    # Controls for both diagnostic execution paths, not standard-inactive candidates.
                    for seed in SEEDS:
                        for mode in ["direction","anchor"]:
                            sg=controls(sig,ts,m,seed,mode)
                            for sc in ["standard","small_flat_assumed","fractional_same_unit"]:
                                r,_=replay(a,anchors,sg,m,out,tg,st,h,scenario(s,sc))
                                C.append(dict(**rec,period=period,scenario=sc,seed=seed,control=mode,**r))
            save("replays",R);save("controls",C)
        save("trades",T);save("design",audit)
    # Separate calibration-only leaders per family and sizing mode. A no-trade
    # calibration never selects a leader. No hypothetical leader can qualify.
    for base,stress,funding in [("standard","standard_stress","standard_funding_proxy"),
        ("small_flat_assumed","small_flat_stress","small_funding_proxy"),
        ("fractional_same_unit","fractional_stress","fractional_funding_proxy")]:
        for fam in sorted({r["family"] for r in R}):
            pool=[r for r in R if r["family"]==fam and r["period"]=="calibration" and r["scenario"]==base and r["n"]>=30 and r["unresolved"]==0 and r["net"]>0]
            if not pool:
                leaders.append(dict(family=fam,mode=base,leader=None,historical_pass=False,qualified=False,reason="no eligible calibration candidate"));continue
            lead=max(pool,key=lambda r:r["net"]);chosen=[r for r in R if key(r)==key(lead) and r["scenario"] in [base,stress,funding]]
            req=[r for r in chosen if r["period"]!="calibration"]
            expected=6 if funding is None else 9
            passes=len(req)==expected and all(r["n"]>=30 and r["net"]>0 and r["unresolved"]==0 and (r["payoff"] or 0)>=2 for r in req)
            main=[r for r in chosen if r["period"]=="test_reused" and r["scenario"]==base]
            ctrl=[r["ret"] for r in C if key(r)==key(lead) and r["scenario"]==base and r["period"]=="test_reused" and r["control"]=="anchor"]
            beats=len(main)==1 and len(ctrl)==len(SEEDS) and main[0]["ret"]>np.median(ctrl)
            leaders.append(dict(family=fam,mode=base,leader=lead,evaluations=chosen,control_median=float(np.median(ctrl)) if ctrl else None,
                historical_pass=bool(passes and beats),qualified=False,reason="execution and prospective validation outstanding"))
    save("gate",dict(leaders=leaders,qualified=0,historical_passes=sum(x["historical_pass"] for x in leaders),
        note="Smaller specifications are not verified broker access; fractional sizing is hypothetical. No fresh prospective test."))
    if smoke:
        assert len(R)==99*4*9 and len(C)==99*4*3*len(SEEDS)*2
        assert len(leaders)==33
        assert all(r["n"]==r["target_hits"]+r["stop_hits"]+r["timeout_hits"] for r in R)
        print("V82_SMOKE_PASSED",flush=True)
def smoke():
    # Test exact match, price-source divergence and strict timestamp rejection.
    idx=pd.date_range("2024-01-01",periods=3,freq="h",tz="UTC")
    base=pd.DataFrame(dict(o=100.,h=102.,l=98.,c=101.,v=1.),index=idx)
    assert reconcile_hourly("fixture",base,base)["mismatched_hours"]==0
    alternate=base.copy();alternate.iloc[1,3]=100.5
    rep=reconcile_hourly("fixture",base,alternate)
    assert rep["mismatched_hours"]==1 and rep["fields"]["c"]["mismatch_count"]==1
    assert base.iloc[1,3]==101.
    try:reconcile_hourly("fixture",base,alternate.iloc[1:])
    except RuntimeError:pass
    else:raise AssertionError("timestamp mismatch must fail")
    a=np.full((200,4),100.);fr=np.zeros(len(a));an=np.array([60,120],np.int64)
    a[60,1]=105.;a[60,2]=98.;o=outcomes(a,fr,an,.04,.01,10)
    assert o[0,0,2]==-1 and abs(o[0,0,0]+.01)<1e-12
    a[60,:]=np.nan;assert np.isnan(outcomes(a,fr,an,.04,.01,10)[0,0,0])
    # Use compact dense minute blocks and real period labels; missing history
    # across synthetic block gaps is represented explicitly in hourly timestamps.
    rng=np.random.default_rng(82);data={};minute={}
    # Full chronological fixture at hourly resolution expanded to minute OHLC
    # on demand; short blocks in all periods, with 168h history + purge margin.
    dates=["2024-06-01","2025-03-01","2025-09-01","2026-06-01","2026-11-15"]
    ht=pd.DatetimeIndex(np.concatenate([pd.date_range(d,periods=300,freq="h",tz="UTC").to_numpy() for d in dates]))
    for s in ASSETS:
        blocks=[]
        for d in dates:
            idx=pd.date_range(d,periods=300*60,freq="min",tz="UTC")
            p=100*np.exp(np.cumsum(rng.normal(0,.002,len(idx))));o=np.r_[p[0],p[:-1]]
            blocks.append(pd.DataFrame(dict(o=o,h=np.maximum(o,p)*1.0001,l=np.minimum(o,p)*.9999,c=p,v=1.),index=idx))
        # Use continuous data to avoid artificial cross-gap execution in fixture.
        # Reindex gaps to NaN; hourly source has same timestamp grid as minutes.
        parts=[];hours=[]
        for b in blocks:
            # Append a full NaN hour sentinel so a position cannot bridge a gap.
            idx=pd.date_range(b.index[-1]+pd.Timedelta(minutes=1),periods=60,freq="min")
            parts.append(pd.concat([b,pd.DataFrame(np.nan,index=idx,columns=b.columns)]))
            hours.append(b.resample("h").agg(dict(o="first",h="max",l="min",c="last",v="sum")))
        minute[s]=pd.concat(parts);h=pd.concat(hours)
        sp=h.copy();sp[["o","h","l","c"]]*=.998
        f=pd.DataFrame(dict(funding=rng.normal(.0001,.0002,len(h.index[::8]))),index=h.index[::8])
        data[s]=dict(perp=h,spot=sp,funding=f)
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        try:os.chdir(d);run(data,minute,True)
        finally:os.chdir(cwd)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");args=p.parse_args()
    if args.smoke:smoke()
    else:run(*load())
