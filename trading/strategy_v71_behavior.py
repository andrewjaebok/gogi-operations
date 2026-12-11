"""V7.1 SOL market-behavior research. Public archives, no trading or account access."""
import argparse, concurrent.futures as cf, datetime as dt, hashlib, io, json, urllib.request, zipfile
import numpy as np
import pandas as pd
from numba import njit
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
from sklearn.metrics import mean_absolute_error, roc_auc_score, brier_score_loss
from strategy_v620_flow import read_day, BLOCKS
from strategy_v619_sol import clean

MONTHS=pd.period_range("2024-01","2026-11",freq="M")
WINDOWS=[1,5,15,30,60,240,1440]
HORIZONS=[15,60,240,720]
LEVELS=[.005,.01,.02,.03,.05]
PAIRS=[(.01,.0025,60),(.02,.005,240),(.03,.0075,720)]
# Previous fee assumptions, not current verified exchange quotes.
SCENARIOS={"standard5_assumed":(.0113,5.,.00036,.00032,.0001),
           "standard5_stress":(.0113,5.,.00072,.00064,.0002),
           "deci_assumed":(.0113,.1,.000535,.00032,.0001),
           "hypothetical_low":(.00001,.001,.0002,.00005,.0001)}
def save(name,v):
    with open("v71_"+name+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
    print("V71_"+name.upper()+"="+json.dumps(clean(v),allow_nan=False)[:2000],flush=True)
def archive(month):
    m=str(month);url=f"https://data.binance.vision/data/futures/um/monthly/klines/SOLUSDT/1m/SOLUSDT-1m-{m}.zip"
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"V71-public-research"})
        with urllib.request.urlopen(req,timeout=90) as r:raw=r.read()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            a=pd.read_csv(z.open(z.namelist()[0]),header=None,usecols=[0,1,2,3,4,5,8,9],low_memory=False)
        a=a.apply(pd.to_numeric,errors="coerce").dropna()
        t=a[0].to_numpy(np.int64);t=np.where(t>=10**14,t//1000000,t//1000)
        a.index=pd.to_datetime(t,unit="s",utc=True)
        a=a.drop(columns=0);a.columns=["o","h","l","c","v","n","buy"]
        if a.index.has_duplicates or not a.index.is_monotonic_increasing:raise ValueError("duplicate/nonmonotone timestamps")
        start=pd.Timestamp(month.start_time,tz="UTC");end=pd.Timestamp((month+1).start_time,tz="UTC")
        if not ((a.index>=start)&(a.index<end)).all():raise ValueError("wrong month")
        good=(a[["o","h","l","c"]]>0).all(axis=1)&(a.h>=a[["o","c","l"]].max(axis=1))&(a.l<=a[["o","c","h"]].min(axis=1))&(a.v>=0)&(a.buy>=0)&(a.buy<=a.v+1e-8)&(a.n>=0)
        if not good.all():raise ValueError("invalid OHLCV")
        return a,dict(month=m,rows=len(a),expected=int((end-start).total_seconds()/60),sha256=hashlib.sha256(raw).hexdigest())
    except Exception as e:return None,dict(month=m,error=str(e))
def load():
    with cf.ThreadPoolExecutor(max_workers=4) as pool: out=list(pool.map(archive,MONTHS))
    audit=[v for a,v in out];save("coverage",audit)
    if any(a is None for a,v in out):raise RuntimeError("monthly coverage failed; no fabricated data")
    df=pd.concat([a for a,v in out]).sort_index()
    return df.reindex(pd.date_range(df.index[0],df.index[-1],freq="min"))
def matrix(df,ix):
    c=df.c;lp=np.log(c);r=lp.diff();out=[];names=[]
    for k in WINDOWS:
        roll=lambda x:x.rolling(k,min_periods=k)
        high=roll(df.h).max();low=roll(df.l).min()
        v=roll(df.v).sum()
        f={"return":lp-lp.shift(k),"range":np.log(high/low),
           "position":(c-low)/(high-low).clip(lower=1e-9),
           "volatility":np.sqrt(roll(r*r).sum()),
           "volume":np.log1p(v/k),"flow":(2*roll(df.buy).sum()-v)/v.clip(lower=1e-9),
           "activity":np.log1p(roll(df.n).sum()/k)}
        for name,x in f.items():out.append(x.to_numpy()[ix]);names.append(f"{name}_{k}m")
    for k in [5,15,60,240]:
        for j in [1,2,3,4]:
            out.append((lp.shift((j-1)*k)-lp.shift(j*k)).to_numpy()[ix]);names.append(f"sequence_{k}m_lag{j}")
    return np.column_stack(out).astype(np.float32),names
@njit
def event_paths(a,ix,h,levels):
    # Signal at completed minute, anchor next minute open. Future-only labels.
    out=np.full((len(ix),5+2*len(levels)),np.nan)
    for z in range(len(ix)):
        i=ix[z]+1;end=i+h
        if end>=len(a):continue
        p=a[i,0]
        if not np.isfinite(p):continue
        up=0.;dn=0.;ok=True
        for j in range(i,end):
            if not np.isfinite(a[j,1]) or not np.isfinite(a[j,2]):
                ok=False;break
            u=a[j,1]/p-1;d=1-a[j,2]/p;up=max(up,u);dn=max(dn,d)
            for k in range(len(levels)):
                if u>=levels[k] and np.isnan(out[z,5+k]):out[z,5+k]=j-i+1
                if d>=levels[k] and np.isnan(out[z,5+len(levels)+k]):out[z,5+len(levels)+k]=j-i+1
        if not ok or not np.isfinite(a[end,0]):
            out[z,:]=np.nan;continue
        out[z,0]=up;out[z,1]=dn;out[z,2]=a[end,0]/p-1
        out[z,3]=p;out[z,4]=end
    return out
@njit
def barriers(a,ix,tg,st,h,side):
    ret=np.full(len(ix),np.nan);ex=np.full(len(ix),-1,np.int64);reason=np.zeros(len(ix),np.int8)
    for z in range(len(ix)):
        i=ix[z]+1;end=i+h
        if end>=len(a) or not np.isfinite(a[i,0]):continue
        p=a[i,0];target=p*(1+side*tg);stop=p*(1-side*st);ok=True
        for j in range(i,end):
            if not np.isfinite(a[j,0]) or not np.isfinite(a[j,1]) or not np.isfinite(a[j,2]):
                ok=False;break
            bad=a[j,2] if side==1 else a[j,1];good=a[j,1] if side==1 else a[j,2]
            # Stop first on ambiguous same-minute bars; adverse opening gaps honored.
            if side*(bad-stop)<=0:
                px=min(a[j,0],stop) if side==1 else max(a[j,0],stop)
                ret[z]=side*(px/p-1);ex[z]=j;reason[z]=-1;break
            if side*(good-target)>=0:
                ret[z]=tg;ex[z]=j;reason[z]=1;break
        if not ok:continue
        if ex[z]<0 and np.isfinite(a[end,0]):
            ret[z]=side*(a[end,0]/p-1);ex[z]=end
    return ret,ex,reason
def split_masks(ts,h,micro=False):
    # All older history is development evidence, not claimed pristine.
    if micro:
        defs={k:(min(v),str(pd.Timestamp(max(v))+pd.Timedelta(days=1))[:10]) for k,v in BLOCKS.items()}
    else:
        defs={"train":("2024-01-01","2025-01-01"),"calibration":("2025-01-01","2025-07-01"),
              "validation":("2025-07-01","2026-01-01"),"test_reused":("2026-01-01","2026-11-15"),
              "late_nov_unverified":("2026-11-15","2026-12-01")}
    return {k:(ts>=pd.Timestamp(s,tz="UTC"))&(ts+pd.Timedelta(minutes=h+1)<pd.Timestamp(e,tz="UTC")) for k,(s,e) in defs.items()}
def stats(a):
    a=np.asarray(a);a=a[np.isfinite(a)]
    return dict(n=len(a),median=np.median(a) if len(a) else None,q10=np.quantile(a,.1) if len(a) else None,q90=np.quantile(a,.9) if len(a) else None,mean=np.mean(a) if len(a) else None)
def event_report(df,a,ix,X,names,ts):
    result=[];profiles=[]
    for h in HORIZONS:
        y=event_paths(a,ix,h,np.array(LEVELS))
        for period,m in split_masks(ts,h).items():
            ok=m&np.isfinite(y[:,0])
            for k,tg in enumerate(LEVELS):
                for side in [1,-1]:
                    times=y[:,5+k+(0 if side==1 else len(LEVELS))]
                    hits=ok&np.isfinite(times);other=y[:,5+k+(len(LEVELS) if side==1 else 0)]
                    result.append(dict(period=period,horizon=h,side=side,threshold=tg,anchors=int(ok.sum()),hit_rate=float(hits.sum()/max(1,ok.sum())),both=int((hits&np.isfinite(other)).sum()),first_touch_minutes=stats(times[hits]),opposite_excursion=stats(y[hits,1 if side==1 else 0]),terminal_signed=stats(side*y[hits,2])))
                    if tg not in [.01,.02,.03] or h not in [60,240,720]:continue
                    # Non-overlapping retrospective anchor episodes, not tradable signals.
                    selected=[];nexti=-1
                    for z in np.flatnonzero(hits):
                        if ix[z]<nexti:continue
                        selected.append(z);nexti=ix[z]+h+61
                    s=np.array(selected,dtype=np.int64)
                    touch=ix[s]+times[s].astype(np.int64)
                    # Keep all profile stages in the same labeled split.
                    future_ok=split_masks(ts,h+60)[period][s]
                    s=s[future_ok];touch=touch[future_ok]
                    stages={}
                    for name,offset in [("before_60",-60),("before_15",-15),("anchor",0),("mid_move",None),("touch",None),("after_15",15),("after_60",60)]:
                        ids=ix[s]+offset if name.startswith("before") or name=="anchor" else touch+(offset or 0)
                        if name=="mid_move":ids=(ix[s]+touch)//2
                        valid=(ids>=1440)&(ids<len(a));ids=ids[valid]
                        xx,nn=matrix_at_profile(df,ids)
                        stages[name]={n:stats(xx[:,j]*(side if n.startswith("return") or n.startswith("flow") else 1)) for j,n in enumerate(nn)}
                    profiles.append(dict(period=period,horizon=h,side=side,threshold=tg,episodes=len(s),stages=stages))
    save("event_rates",result);save("event_profiles",profiles)
def matrix_at_profile(df,ids):
    # Precomputed full-resolution profile features, supplied via module cache.
    return PROFILE[ids],PROFILE_NAMES
def cost(price,scenario,h):
    fee,lot,spread,impact,carry=scenario
    return 2*fee/(lot*price)+spread+2*impact+carry*h/480
def replay(a,ix,score,cut,m,tg,st,h,side,scenario,out):
    gross,ex,reason=out;fee,lot,spread,impact,carry=scenario
    eq=1000.;peak=eq;dd=0.;pn=[];rr=[];costs=0.;nexti=-1;rej=0;unresolved=0;rows=[]
    for z in np.flatnonzero(m&(score>=cut)&np.isfinite(score)):
        i=ix[z]+1
        if i<nexti:continue
        p=a[i,0]
        if not np.isfinite(p):unresolved+=1;nexti=i+h+1;continue
        plan=cost(p,scenario,h)
        risk=st+plan;reward=tg-plan
        if reward<2*risk:rej+=1;continue
        qty=np.floor(min(eq/p,eq*.005/(p*risk))/lot)*lot
        if qty<lot:rej+=1;continue
        if ex[z]<0 or not np.isfinite(gross[z]):unresolved+=1;nexti=i+h+1;continue
        actual=cost(p,scenario,max(1,ex[z]-i+1));pnl=qty*p*(gross[z]-actual)
        eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/peak);pn.append(pnl);rr.append(reward/risk);costs+=qty*p*actual
        rows.append([int(i),int(ex[z]),side,float(pnl),int(reason[z])]);nexti=ex[z]+1
    pn=np.array(pn);w=pn[pn>0];l=-pn[pn<0]
    return dict(n=len(pn),net=eq-1000,ret=100*(eq/1000-1),win_rate=len(w)/len(pn) if len(pn) else None,
        payoff=w.mean()/l.mean() if len(w) and len(l) else None,pf=w.sum()/l.sum() if len(l) else None,
        planned_rr=np.mean(rr) if rr else None,closed_dd=100*dd,cost=costs,rejected=rej,unresolved=unresolved,
        target_hits=sum(r[4]==1 for r in rows),stop_hits=sum(r[4]==-1 for r in rows),timeout_hits=sum(r[4]==0 for r in rows))
def models(a,ix,X,names,ts,sets,micro=False):
    result=[];prediction=[]
    for tg,st,h in PAIRS:
        masks=split_masks(ts,h,micro)
        for side in [1,-1]:
            out=barriers(a,ix,tg,st,h,side);g,ex,why=out
            tr=masks["train"]&np.isfinite(g);cal=masks["calibration"]
            if tr.sum()<100 or cal.sum()<100:raise RuntimeError("insufficient chronological data")
            p=a[ix,3];base=SCENARIOS["standard5_assumed"];baseline=np.full(len(ix),np.mean(g[tr]))-cost(p,base,h)
            for label,cols in sets.items():
                xx=X[:,cols];reg=HistGradientBoostingRegressor(max_iter=65,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=12,random_state=71)
                reg.fit(xx[tr],g[tr]);pred=reg.predict(xx);score=pred-cost(p,base,h)
                # Select only on calibration; test never used to choose cutoff.
                choices=[]
                for q in [.90,.95,.99,.995]:
                    cut=max(0.,float(np.quantile(score[cal&np.isfinite(score)],q)))
                    r=replay(a,ix,score,cut,cal,tg,st,h,side,base,out);choices.append((r["net"] if r["n"]>=20 and r["unresolved"]==0 else -np.inf,cut,q,r))
                best=max(choices,key=lambda x:x[0]);cut=best[1] if best[0]>0 else np.inf
                for period,m in masks.items():
                    good=m&np.isfinite(g)&np.isfinite(pred)
                    if not good.any():continue
                    prediction.append(dict(model=label,period=period,side=side,horizon=h,target=tg,n=int(good.sum()),mae=mean_absolute_error(g[good],pred[good]),baseline_mae=mean_absolute_error(g[good],np.full(good.sum(),np.mean(g[tr]))),correlation=np.corrcoef(g[good],pred[good])[0,1] if np.std(pred[good])>0 else None))
                    if period=="train":continue
                    for name,sc in SCENARIOS.items():
                        r=replay(a,ix,score,cut,m,tg,st,h,side,sc,out)
                        result.append(dict(model=label,period=period,side=side,horizon=h,target=tg,stop=st,scenario=name,calibration_quantile=best[2],calibration_pass=bool(np.isfinite(cut)),cutoff=cut,**r))
                    # Fixed, non-learned benchmark: same sampled anchors, same barriers.
                    r=replay(a,ix,baseline,0.,m,tg,st,h,side,base,out)
                    if label==next(iter(sets)):result.append(dict(model="unconditional_mean",period=period,side=side,horizon=h,target=tg,stop=st,scenario="standard5_assumed",**r))
    tag="micro_" if micro else ""
    save(tag+"predictions",prediction);save(tag+"replay",result)
def movement_models(a,ix,X,ts,sets,micro=False):
    results=[]
    for h,tg in [(60,.01),(240,.02),(720,.03)]:
        masks=split_masks(ts,h,micro);y=event_paths(a,ix,h,np.array([tg]))
        for side in [1,-1]:
            lab=np.isfinite(y[:,5 if side==1 else 6]);valid=np.isfinite(y[:,0]);tr=masks["train"]&valid
            prior=float(lab[tr].mean())
            if not 0<prior<1:continue
            for name,cols in sets.items():
                xx=X[:,cols];clf=HistGradientBoostingClassifier(max_iter=65,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=12,random_state=71)
                clf.fit(xx[tr],lab[tr]);pred=clf.predict_proba(xx)[:,1]
                # Probability thresholds fixed by calibration, not test labels.
                ca=masks["calibration"]&valid;cut=float(np.quantile(pred[ca],.95))
                for period,m in masks.items():
                    m=m&valid
                    if not m.any():continue
                    top=m&(pred>=cut)
                    results.append(dict(model=name,period=period,side=side,horizon=h,target=tg,n=int(m.sum()),
                        base_rate=float(lab[m].mean()),train_prior=prior,auc=roc_auc_score(lab[m],pred[m]) if len(np.unique(lab[m]))==2 else None,
                        brier=brier_score_loss(lab[m],pred[m]),prior_brier=brier_score_loss(lab[m],np.full(m.sum(),prior)),
                        selected=int(top.sum()),selected_hit_rate=float(lab[top].mean()) if top.any() else None,
                        calibration_cutoff=cut))
    save(("micro_" if micro else "")+"movement_prediction",results)
def microstudy(df,a,ix,X,names,ts):
    # Matched minute anchors, same outcomes and splits; 5s information through minute close only.
    days=sum([v for k,v in BLOCKS.items() if k!="recent_reused"],[])
    available=[];features=[];audit=[]
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        for day,ar,meta in pool.map(read_day,days):
            audit.append(meta);print("V71_MICRO_DAY",meta,flush=True)
            if ar is None:continue
            start=pd.Timestamp(day,tz="UTC");idx=np.flatnonzero((ts>=start)&(ts<start+pd.Timedelta(days=1)))
            mi=((ts[idx]-start).total_seconds()/60).astype(np.int64);k=np.asarray(mi)*12+11
            keep=k>=60;idx=idx[keep];k=k[keep]
            c=ar[:,3];v=ar[:,4];b=ar[:,5];n=ar[:,6];f=[]
            for lag in [1,3,12,36,60]:
                def sums(x):
                    cs=np.r_[0.,np.cumsum(x)];return cs[k+1]-cs[k+1-lag]
                f.extend([np.log(c[k]/c[k-lag]),sums((ar[:,1]-ar[:,2])/c)/lag,
                          sums(2*b-v)/np.maximum(sums(v),1e-12),np.log1p(sums(n)/lag)])
            available.extend(idx.tolist());features.append(np.column_stack(f))
    save("micro_coverage",audit)
    if len(features)!=len(days):raise RuntimeError("micro coverage incomplete")
    ii=np.array(available);M=np.concatenate(features).astype(np.float32);base=X[ii]
    # No decision or model sees the incomplete next-minute or next five-second bar.
    joined=np.column_stack([base,M]);b=base.shape[1]
    sets={"micro_only":np.arange(b,b+M.shape[1]),"matched_multiframe":np.arange(b),"multiframe_plus_micro":np.arange(joined.shape[1])}
    models(a,ix[ii],joined,names,ts[ii],sets,True)
    movement_models(a,ix[ii],joined,ts[ii],sets,True)
def smoke():
    a=np.full((100,4),100.);a[11,1]=103.;a[11,2]=98.
    ix=np.array([10,30])
    g,e,r=barriers(a,ix,.02,.01,5,1)
    assert r[0]==-1 and abs(g[0]+.01)<1e-12 and e[0]==11
    g,e,r=barriers(a,ix,.02,.01,5,-1);assert r[0]==-1
    y=event_paths(a,ix,5,np.array([.01,.02]))
    assert y[0,5]==1 and y[0,7]==1
    a[32,:]=np.nan;g,e,r=barriers(a,ix,.02,.01,5,1);assert e[1]==-1
    df=pd.DataFrame(dict(o=np.ones(1600)*100,h=np.ones(1600)*101,l=np.ones(1600)*99,c=np.ones(1600)*100,v=np.ones(1600),n=np.ones(1600),buy=np.ones(1600)*.5))
    x,names=matrix(df,np.array([1450]));df.loc[1451:,"c"]=200
    x2,_=matrix(df,np.array([1450]));assert np.array_equal(x,x2)
    assert cost(100.,SCENARIOS["standard5_stress"],60)>cost(100.,SCENARIOS["standard5_assumed"],60)
    # Regression test: run the same model -> replay -> JSON result pipeline
    # that failed after the original smoke test. Include every pair and side.
    import os, tempfile
    rng=np.random.default_rng(71)
    dates=["2024-06-01","2025-03-01","2025-09-01","2026-06-01","2026-11-20"]
    blocks=[];ids=[];times=[];xx=[]
    for j,date in enumerate(dates):
        n=2400
        p=100*np.exp(np.cumsum(rng.normal(0,.0015,n)))
        op=np.r_[p[0],p[:-1]]
        blocks.append(np.column_stack([op,np.maximum(op,p)*1.0002,np.minimum(op,p)*.9998,p]))
        k=np.arange(10,1510,5,dtype=np.int64)
        ids.extend(j*n+k)
        times.extend(pd.Timestamp(date,tz="UTC")+pd.to_timedelta(k,unit="min"))
        xx.append(np.column_stack([np.log(p[k]/p[k-1]),np.log(p[k]/p[k-5])]))
    aa=np.concatenate(blocks);ii=np.array(ids);xx=np.concatenate(xx).astype(np.float32);tt=pd.DatetimeIndex(times)
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        try:
            os.chdir(folder)
            models(aa,ii,xx,["synthetic1","synthetic5"],tt,{"smoke":np.arange(2)})
            with open("v71_replay.json") as f:records=json.load(f)
            assert len(records)==len(PAIRS)*2*4*(len(SCENARIOS)+1)
            for row in records:
                assert row["target"] in [p[0] for p in PAIRS]
                assert row["stop"] in [p[1] for p in PAIRS]
                assert row["n"]==row["target_hits"]+row["stop_hits"]+row["timeout_hits"]
            movement_models(aa,ii,xx,tt,{"smoke":np.arange(2)})
            with open("v71_movement_prediction.json") as f:assert len(json.load(f))>0
        finally:os.chdir(cwd)
    print("V71_SMOKE_PASSED: full replay and prediction JSON regression",flush=True)
def main():
    global PROFILE,PROFILE_NAMES
    df=load();a=df[["o","h","l","c"]].to_numpy()
    ix=np.arange(1440,len(df)-781,5,dtype=np.int64)
    X,names=matrix(df,ix);ok=np.isfinite(X).all(axis=1);ix=ix[ok];X=X[ok];ts=df.index[ix]
    save("design",dict(anchors=len(ix),features=names,windows=WINDOWS,horizons=HORIZONS,levels=LEVELS,pairs=PAIRS,scenarios=SCENARIOS,periods={k:int(v.sum()) for k,v in split_masks(ts,720).items()}))
    # Profile cache is retrospective; never supplied to the prediction models.
    PROFILE,PROFILE_NAMES=matrix(df,np.arange(len(df)))
    event_report(df,a,ix,X,names,ts);del PROFILE
    sets={"short_1_5m":np.array([i for i,n in enumerate(names) if n.endswith("_1m") or n.endswith("_5m") ]),
          "multiframe":np.arange(len(names))}
    models(a,ix,X,names,ts,sets)
    movement_models(a,ix,X,ts,sets)
    microstudy(df,a,ix,X,names,ts)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");args=p.parse_args()
    if args.smoke:smoke()
    else:main()
