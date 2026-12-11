"""V7.4 natural market structure and causal capture. Research only."""
import argparse, concurrent.futures as cf, hashlib,io,json,os,tempfile,urllib.request,zipfile
import numpy as np
import pandas as pd
from numba import njit
from strategy_v71_behavior import load,matrix,split_masks,SCENARIOS,clean,stats

BASE=SCENARIOS["standard5_assumed"]
# Same per-SOL fee, spread, impact, carry, different sizing only.
COSTS=dict(SCENARIOS)
COSTS["fractional_same_cost"]=(BASE[0]*.001/BASE[1],.001,*BASE[2:])
COSTS["fractional_stress"]=(SCENARIOS["standard5_stress"][0]*.001/BASE[1],.001,*SCENARIOS["standard5_stress"][2:])
SCALES=[.75,1.5,3.]
METHODS=["adaptive_bracket","adaptive_swing_exit","fixed_bracket","fixed_swing_exit"]
CONTROL_SEEDS=[74,174,274,374,474]
def save(name,v):
    with open("v74_"+name+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
    print("V74_"+name.upper()+"="+json.dumps(clean(v),allow_nan=False)[:2500],flush=True)

def daily(day):
    d=str(day)[:10];url=f"https://data.binance.vision/data/futures/um/daily/klines/SOLUSDT/1m/SOLUSDT-1m-{d}.zip"
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"V74-public-research"})
        with urllib.request.urlopen(req,timeout=45) as r:raw=r.read()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            f=pd.read_csv(z.open(z.namelist()[0]),header=None,usecols=[0,1,2,3,4,5,8,9],low_memory=False)
        f=f.apply(pd.to_numeric,errors="coerce").dropna()
        t=f[0].to_numpy(np.int64);t=np.where(t>=10**14,t//1000000,t//1000)
        f.index=pd.to_datetime(t,unit="s",utc=True)
        f=f.drop(columns=0);f.columns=["o","h","l","c","v","n","buy"]
        expected=pd.date_range(d,periods=1440,freq="min",tz="UTC")
        if not f.index.equals(expected):raise ValueError("incomplete/nonmonotone day")
        good=(f[["o","h","l","c"]]>0).all(axis=1)&(f.h>=f[["o","c","l"]].max(axis=1))&(f.l<=f[["o","c","h"]].min(axis=1))&(f.v>=0)&(f.buy>=0)&(f.buy<=f.v+1e-8)&(f.n>=0)
        if not good.all():raise ValueError("invalid OHLCV")
        return f,dict(day=d,rows=len(f),sha256=hashlib.sha256(raw).hexdigest())
    except Exception as e:return None,dict(day=d,error=str(e))
def extend(df,forward):
    end="2027-01-10" if forward else "2026-12-10"
    days=pd.date_range("2026-12-01",end,freq="D")
    with cf.ThreadPoolExecutor(max_workers=4) as pool:r=list(pool.map(daily,days))
    save("daily_audit",[v for _,v in r])
    if any(f is None for f,_ in r):
        if forward:raise RuntimeError("prospective archive incomplete; no partial claim")
        print("V74_RECENT_UNAVAILABLE: historical study retained; December not evaluated",flush=True)
        return df
    return pd.concat([df]+[f for f,_ in r]).reindex(pd.date_range(df.index[0],r[-1][0].index[-1],freq="min"))

def masks(ts,h,forward=False):
    r=split_masks(ts,h)
    extra={"dec_recent_unverified":("2026-12-01","2026-12-11")}
    if forward:extra["prospective_fixed"]=("2026-12-12","2027-01-11")
    for k,(s,e) in extra.items():
        r[k]=(ts>=pd.Timestamp(s,tz="UTC"))&(ts+pd.Timedelta(minutes=h+1)<pd.Timestamp(e,tz="UTC"))
    return r

@njit
def swings(p,vol,ix,k):
    # Causal directional change. Threshold set at previous confirmation and held
    # fixed until next confirmation. Pivot index is retrospective; signal index is not.
    n=len(p);out=np.empty((n,5),np.float64);m=0;direction=0;ext=0.;ep=0;threshold=0.;segment=0
    for z in range(n):
        if z==0 or ix[z]-ix[z-1]!=5:
            direction=0;ext=p[z];ep=z;threshold=max(.001,k*vol[z]);segment+=1;continue
        if direction==0:
            if p[z]>=ext+threshold:
                direction=1;out[m,0]=z;out[m,1]=ep;out[m,2]=1;out[m,3]=threshold;out[m,4]=segment;m+=1
                ext=p[z];ep=z;threshold=max(.001,k*vol[z])
            elif p[z]<=ext-threshold:
                direction=-1;out[m,0]=z;out[m,1]=ep;out[m,2]=-1;out[m,3]=threshold;out[m,4]=segment;m+=1
                ext=p[z];ep=z;threshold=max(.001,k*vol[z])
            continue
        if direction==1:
            if p[z]>ext:ext=p[z];ep=z
            elif p[z]<=ext-threshold:
                direction=-1;out[m,0]=z;out[m,1]=ep;out[m,2]=-1;out[m,3]=threshold;out[m,4]=segment;m+=1
                ext=p[z];ep=z;threshold=max(.001,k*vol[z])
        else:
            if p[z]<ext:ext=p[z];ep=z
            elif p[z]>=ext+threshold:
                direction=1;out[m,0]=z;out[m,1]=ep;out[m,2]=1;out[m,3]=threshold;out[m,4]=segment;m+=1
                ext=p[z];ep=z;threshold=max(.001,k*vol[z])
    return out[:m]

@njit
def episodes(a,ix,ev,vol):
    # Complete swings only; oracle pivots for description, confirmation-to-
    # confirmation return is causally executable next-open proxy (no risk limits).
    n=max(0,len(ev)-1);R=np.full((n,12),np.nan)
    for z in range(n):
        c=int(ev[z,0]);p=int(ev[z,1]);d=int(ev[z,2]);nc=int(ev[z+1,0]);npiv=int(ev[z+1,1])
        if ev[z,4]!=ev[z+1,4] or npiv<c or nc<=c:continue
        start=ix[c]+1;end=ix[nc]+1
        if end>=len(a) or not np.isfinite(a[start,0]) or not np.isfinite(a[end,0]):continue
        entry=a[start,0];fav=adv=0.;ok=True
        for j in range(start,end):
            if not np.isfinite(a[j,:]).all():ok=False;break
            fav=max(fav,d*((a[j,1] if d==1 else a[j,2])/entry-1.))
            adv=max(adv,-d*((a[j,2] if d==1 else a[j,1])/entry-1.))
        if not ok:continue
        oracle=d*(a[ix[npiv],3]/a[ix[p],3]-1.)
        gross=d*(a[end,0]/entry-1.)
        R[z,0]=c;R[z,1]=nc;R[z,2]=d;R[z,3]=oracle;R[z,4]=gross
        R[z,5]=ix[npiv]-ix[p];R[z,6]=ix[c]-ix[p];R[z,7]=end-start
        R[z,8]=fav;R[z,9]=adv;R[z,10]=fav/max(vol[c],1e-6);R[z,11]=adv/max(vol[c],1e-6)
    return R

def structure(a,ix,ts,ev,E,k,forward):
    rows=[];examples=[]
    for period,m in masks(ts,0,forward).items():
        valid=np.flatnonzero(np.isfinite(E[:,0]))
        c=E[valid,0].astype(int);end=E[valid,1].astype(int)
        zz=valid[m[c]&m[end]]
        if not len(zz):continue
        for d in [1,-1,0]:
            e=E[zz];e=e[e[:,2]==d] if d else e
            if not len(e):continue
            start=ix[e[:,0].astype(int)]+1;price=a[start,0]
            fee,lot,spread,impact,carry=BASE
            net=e[:,4]-(2*fee/(lot*price)+spread+2*impact+carry*e[:,7]/480.)
            rows.append(dict(scale=k,period=period,side=d,n=len(e),oracle_size=stats(e[:,3]),oracle_duration=stats(e[:,5]),
                confirmation_delay=stats(e[:,6]),causal_duration=stats(e[:,7]),causal_gross=stats(e[:,4]),causal_net=stats(net),
                positive_net_fraction=float(np.mean(net>0)),capture_fraction=stats(e[:,4]/np.maximum(e[:,3],1e-9)),
                favorable=stats(e[:,8]),adverse=stats(e[:,9])))
        for z in zz[:100]:
            c=int(E[z,0]);nc=int(E[z,1])
            examples.append(dict(scale=k,period=period,side=int(E[z,2]),pivot=str(ts[int(ev[z,1])]),
                confirm=str(ts[c]),next_pivot=str(ts[int(ev[z+1,1])]),exit_confirm=str(ts[nc]),
                oracle=E[z,3],causal_gross=E[z,4],mfe=E[z,8],mae=E[z,9]))
    return rows,examples

def derive(E,ts):
    v=E[np.isfinite(E[:,0])]
    tr=split_masks(ts,0)["train"];e=v[tr[v[:,0].astype(int)]&tr[v[:,1].astype(int)]]
    if len(e)<30:raise RuntimeError("insufficient training swings")
    # Derive parameters from observed remaining excursions, not full hindsight swing.
    h=int(np.clip(np.ceil(np.quantile(e[:,7],.75)/15)*15,30,1440))
    t=float(np.clip(np.quantile(e[:,10],.60),.1,20))
    s=float(np.clip(np.quantile(e[:,11],.50),.1,20))
    return dict(n=len(e),horizon=h,target_vol_mult=t,stop_vol_mult=s,
        train_causal_mfe=stats(e[:,8]),train_causal_mae=stats(e[:,9]),train_duration=stats(e[:,7]))

@njit
def replay_kernel(a,ix,signals,exits,mask,targets,stops,h,sc,exit_swing,rows):
    fee,lot,spread,impact,carry=sc;eq=1000.;peak=eq;dd=0.;nexti=-1;n=0
    counts=np.zeros(9,np.int64)
    for z in range(len(ix)):
        if not mask[z] or signals[z]==0:continue
        i=ix[z]+1
        if i<nexti:counts[8]+=1;continue
        if eq<=0:break
        counts[0]+=1;d=signals[z];tg=targets[z];st=stops[z];p=a[ix[z],3]
        plan=2*fee/(lot*p)+spread+2*impact+carry*h/480.
        if tg-plan<2*(st+plan):counts[1]+=1;continue
        p=a[i,0]
        if not np.isfinite(p):counts[3]+=1;nexti=i+1;continue
        plan=2*fee/(lot*p)+spread+2*impact+carry*h/480.;risk=st+plan;reward=tg-plan
        if reward<2*risk:counts[1]+=1;continue
        qty=np.floor(min(eq/p,eq*.005/(p*risk))/lot)*lot
        if qty<lot:counts[2]+=1;continue
        end=i+h;jexit=end;reason=0;px=0.;worst=0.;badgap=False;zz=z+1
        for j in range(i,end):
            if not np.isfinite(a[j,:]).all():badgap=True;break
            bad=a[j,2] if d==1 else a[j,1];good=a[j,1] if d==1 else a[j,2]
            worst=max(worst,-d*(bad/p-1.))
            if d*(bad-p*(1-d*st))<=0:
                px=min(a[j,0],p*(1-d*st)) if d==1 else max(a[j,0],p*(1-d*st));jexit=j;reason=-1;break
            if d*(good-p*(1+d*tg))>=0:
                px=p*(1+d*tg);jexit=j;reason=1;break
            while zz<len(ix) and ix[zz]<j:zz+=1
            if exit_swing and zz<len(ix) and ix[zz]==j and exits[zz]==-d:
                jexit=j+1;reason=2
                if not np.isfinite(a[jexit,0]):badgap=True
                else:px=a[jexit,0]
                break
        if reason==0 and not badgap:
            if not np.isfinite(a[end,0]):badgap=True
            else:px=a[end,0]
        if badgap:counts[3]+=1;nexti=end+1;continue
        actual=2*fee/(lot*p)+spread+2*impact+carry*max(1,jexit-i+1)/480.
        pnl=qty*p*(d*(px/p-1.)-actual)
        dd=max(dd,1-(eq-qty*p*(worst+actual))/peak);eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/peak)
        counts[4 if reason==1 else 5 if reason==-1 else 6 if reason==0 else 7]+=1
        rows[n,0]=i;rows[n,1]=jexit;rows[n,2]=d;rows[n,3]=pnl;rows[n,4]=reward/risk;rows[n,5]=qty*p*actual;rows[n,6]=reason;rows[n,7]=qty;rows[n,8]=tg;rows[n,9]=st
        n+=1;nexti=jexit+1
    return eq,dd,counts,n

def replay(a,ix,signals,exits,m,tg,st,h,sc,swing):
    rows=np.empty((int(np.count_nonzero(signals[m])),10),np.float64)
    eq,dd,c,n=replay_kernel(a,ix,signals,exits,m,tg,st,h,np.array(sc),swing,rows)
    rows=rows[:n];p=rows[:,3];w=p[p>0];l=-p[p<0]
    r=dict(zip(["signals","rr_rejected","lot_rejected","unresolved","target_hits","stop_hits","timeout_hits","swing_exits","blocked"],map(int,c)))
    r.update(n=n,net=eq-1000.,ret=100*(eq/1000.-1),dd=100*dd,win_rate=len(w)/n if n else None,
        payoff=w.mean()/l.mean() if len(w) and len(l) else None,pf=w.sum()/l.sum() if len(l) else None,
        planned_rr=rows[:,4].mean() if n else None,cost=rows[:,5].sum(),expectancy=p.mean() if n else None,
        long_n=int((rows[:,2]==1).sum()),short_n=int((rows[:,2]==-1).sum()))
    return r,rows

def control_signals(sig,ts,vol,seed):
    # Offline placebo: same timestamps with randomized directions, and random
    # timestamps matched by calendar month and causal volatility bin. No labels.
    flip=np.zeros(len(sig),np.int8);rand=np.zeros(len(sig),np.int8)
    month=ts.strftime("%Y-%m").to_numpy()
    tr=split_masks(ts,0)["train"];binid=np.digitize(vol,np.quantile(vol[tr],[.2,.4,.6,.8]))
    for mon in np.unique(month):
        # Independent per-month RNG; appending future data cannot change prior controls.
        rng=np.random.default_rng(seed+int(mon.replace("-",""))*1000)
        active=np.flatnonzero((month==mon)&(sig!=0))
        flip[active]=rng.permutation(sig[active])
        for b in range(5):
            ids=np.flatnonzero((month==mon)&(binid==b));s=sig[ids];d=s[s!=0]
            if len(d):rand[rng.choice(ids,len(d),replace=False)]=rng.permutation(d)
    return flip,rand

def run(df,forward=False,smoke=False):
    a=np.ascontiguousarray(df[["o","h","l","c"]].to_numpy(dtype=np.float64))
    # Do not discard tail signal state; split masks enforce complete evaluation windows.
    ix=np.arange(1440,len(df)-1,5,dtype=np.int64);X,names=matrix(df,ix)
    valid=np.isfinite(X).all(axis=1);ix=ix[valid];X=X[valid];ts=df.index[ix]
    vol=np.maximum(X[:,names.index("volatility_60m")].astype(np.float64),1e-6)
    p=np.log(a[ix,3]);structures=[];examples=[];params=[];R=[];controls=[];T=[];candidates=[]
    for k in SCALES:
        ev=swings(p,vol,ix,k);E=episodes(a,ix,ev,vol)
        sr,ex=structure(a,ix,ts,ev,E,k,forward);structures+=sr;examples+=ex
        par=derive(E,ts);params.append(dict(scale=k,**par))
        sig=np.zeros(len(ix),np.int8);sig[ev[:,0].astype(int)]=ev[:,2].astype(np.int8)
        for method in METHODS:
            adapt=method.startswith("adaptive");swing=method.endswith("swing_exit")
            h=par["horizon"] if adapt else 240
            tg=np.clip(vol*par["target_vol_mult"],.003,.15) if adapt else np.full(len(ix),.02)
            st=np.clip(vol*par["stop_vol_mult"],.001,.05) if adapt else np.full(len(ix),.005)
            mm=masks(ts,h,forward);r,_=replay(a,ix,sig,sig,mm["calibration"],tg,st,h,BASE,swing)
            candidates.append(dict(scale=k,method=method,horizon=h,**r))
            for period,m in mm.items():
                if not m.any() or period=="train":continue
                for name,sc in COSTS.items():
                    r,rows=replay(a,ix,sig,sig,m,tg,st,h,sc,swing)
                    R.append(dict(scale=k,method=method,horizon=h,period=period,scenario=name,**r))
                    if name=="standard5_assumed":
                        for row in rows:T.append(dict(scale=k,method=method,period=period,entry_min=int(row[0]),exit_min=int(row[1]),side=int(row[2]),pnl=row[3],rr=row[4],cost=row[5],reason=int(row[6]),qty=row[7],target=row[8],stop=row[9]))
            # Directional controls at identical confirmation timestamps.
            trend=np.where(sig!=0,np.where(X[:,names.index("return_60m")]>=0,1,-1),0).astype(np.int8)
            for kind,s in [("trend_same_anchor",trend),("reversal_same_anchor",-trend)]:
                for period,m in mm.items():
                    if period=="train" or not m.any():continue
                    r,_=replay(a,ix,s,sig,m,tg,st,h,BASE,swing)
                    controls.append(dict(scale=k,method=method,period=period,seed=None,control=kind,**r))
            # Same economics and exit rule for controls, including causal swing exits.
            for seed in CONTROL_SEEDS:
                flip,rand=control_signals(sig,ts,vol,seed)
                for kind,s in [("direction_shuffle",flip),("matched_random_anchor",rand)]:
                    for period,m in mm.items():
                        if period=="train" or not m.any():continue
                        r,_=replay(a,ix,s,sig,m,tg,st,h,BASE,swing)
                        controls.append(dict(scale=k,method=method,period=period,seed=seed,control=kind,**r))
        save("A_structure",structures);save("A_examples",examples);save("B_train_parameters",params)
        save("C_replay",R);save("D_controls",controls);save("E_trades",T)
    # Freeze ONE global leader from calibration, no test-based model selection.
    lead=max(candidates,key=lambda r:(r["n"]>=30 and r["unresolved"]==0,r["net"]))
    selected=[r for r in R if r["scale"]==lead["scale"] and r["method"]==lead["method"]]
    req=[r for r in selected if r["period"] in ["validation","test_reused","late_nov_unverified"] and r["scenario"] in ["standard5_assumed","standard5_stress"]]
    base_ok=lead["n"]>=30 and lead["net"]>0 and lead["unresolved"]==0
    hist_ok=base_ok and len(req)==6 and all(r["n"]>=30 and r["net"]>0 and r["unresolved"]==0 and (r["payoff"] or 0)>=2 for r in req)
    # Controls are a diagnostic rather than proof; require outperforming median
    # random control on same policy/scale for main historical and prospective tests.
    def beats(period):
        r=[v for v in selected if v["period"]==period and v["scenario"]=="standard5_assumed"]
        c=[v["ret"] for v in controls if v["scale"]==lead["scale"] and v["method"]==lead["method"] and v["period"]==period and v["control"]=="matched_random_anchor"]
        return bool(len(r)==1 and len(c)==len(CONTROL_SEEDS) and r[0]["ret"]>np.median(c))
    fresh=[r for r in selected if r["period"]=="prospective_fixed" and r["scenario"] in ["standard5_assumed","standard5_stress"]]
    fresh_ok=forward and len(fresh)==2 and all(r["n"]>=30 and r["net"]>0 and r["unresolved"]==0 and (r["payoff"] or 0)>=2 for r in fresh) and beats("prospective_fixed")
    save("F_gate",dict(leader=lead,calibration_candidates=candidates,selected=selected,
        historical_pass=hist_ok and beats("test_reused"),prospective_pass=bool(fresh_ok),
        prospective_evaluated=forward,eligible_for_further_research=bool(hist_ok and beats("test_reused") and fresh_ok),
        decision="continue to frozen prospective test only" if hist_ok and beats("test_reused") else "stop this hypothesis; no further parameter tuning"))
    if T:
        t=pd.DataFrame(T);t["week"]=df.index[t.entry_min.to_numpy()].strftime("%G-W%V")
        rob=[]
        for (k,method,period),b in t.groupby(["scale","method","period"]):
            x=b.groupby("week").pnl.sum().to_numpy()
            boot=np.random.default_rng(74).choice(x,size=(1000,len(x)),replace=True).sum(axis=1)
            rob.append(dict(scale=k,method=method,period=period,n=len(b),active_weeks=len(x),positive_week_fraction=float(np.mean(x>0)),
                pnl_q05=float(np.quantile(boot,.05)),pnl_q95=float(np.quantile(boot,.95))))
        save("G_robustness",rob)
    else:save("G_robustness",[])
    if smoke:
        assert len(params)==3 and len(candidates)==12 and len(R)==3*4*4*len(COSTS)
        assert len(controls)==3*4*4*(len(CONTROL_SEEDS)*2+2)
        assert all(r["n"]==r["target_hits"]+r["stop_hits"]+r["timeout_hits"]+r["swing_exits"] for r in R)
        print("V74_SMOKE_PASSED full swing/parameter/replay/control/gate pipeline",flush=True)

def smoke():
    p=np.array([0.,.01,.025,.02,.005,-.01,.005,.02,.03,.01]);vol=np.full(len(p),.01);ix=np.arange(len(p))*5
    e=swings(p,vol,ix,1.)
    assert len(e)>=3 and e[0,0]==1 and e[1,1]==2 and e[1,0]>e[1,1]
    # Prefix stability: later prices cannot alter earlier confirmed events.
    for z in range(2,len(p)):
        r=swings(p[:z],vol[:z],ix[:z],1.);assert np.array_equal(r,e[e[:,0]<z])
    rng=np.random.default_rng(74);parts=[]
    for date in ["2024-06-01","2025-03-01","2025-09-01","2026-06-01","2026-11-20"]:
        n=60000 if date.startswith("2024") else 12000;trend=np.where((np.arange(n)//180)%2==0,.0006,-.0006);p=100*np.exp(np.cumsum(trend+rng.normal(0,.002,n)));o=np.r_[p[0],p[:-1]]
        idx=pd.date_range(date,periods=n,freq="min",tz="UTC")
        b=pd.DataFrame(dict(o=o,h=np.maximum(o,p)*1.0002,l=np.minimum(o,p)*.9998,c=p,v=rng.uniform(1,10,n),n=rng.integers(1,20,n),buy=rng.uniform(.1,.9,n)),index=idx)
        parts.extend([b,pd.DataFrame(np.nan,index=pd.date_range(idx[-1]+pd.Timedelta(minutes=1),periods=1500,freq="min"),columns=b.columns)])
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        try:os.chdir(folder);run(pd.concat(parts),smoke=True)
        finally:os.chdir(cwd)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");p.add_argument("--forward",action="store_true");args=p.parse_args()
    if args.smoke:smoke()
    else:run(extend(load(),args.forward),args.forward)
