"""V7.3 economically tradable opportunity discovery. Research only."""
import argparse,json,os,tempfile
import numpy as np
import pandas as pd
from numba import njit
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.cluster import MiniBatchKMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score,brier_score_loss,mean_absolute_error
from strategy_v71_behavior import load,matrix,event_paths,split_masks,SCENARIOS,clean,stats

# Matched V7.2 barriers and wider-stop alternatives with gross 4:1.
PAIRS=[(.01,.0025,60),(.02,.005,240),(.03,.0075,720),
       (.02,.005,60),(.03,.0075,240),(.04,.01,720)]
Q=[.90,.95,.99,.995]
BASE=SCENARIOS["standard5_assumed"]
def save(name,v):
    with open("v73_"+name+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
    print("V73_"+name.upper()+"="+json.dumps(clean(v),allow_nan=False)[:2500],flush=True)

@njit
def labels(a,ix,tg,st,h,d):
    # One label per completed-bar decision, next-open fill proxy.
    # Outcome: -1 stop, 0 timeout, 1 target; -2 unresolved.
    n=len(ix);g=np.full(n,np.nan);ex=np.full(n,-1,np.int64)
    why=np.full(n,-2,np.int8);mae=np.full(n,np.nan);mfe=np.full(n,np.nan)
    for z in range(n):
        i=ix[z]+1;end=i+h
        if end>=len(a) or not np.isfinite(a[i,0]) or a[i,0]<=0:continue
        p=a[i,0];target=p*(1+d*tg);stop=p*(1-d*st);badmax=goodmax=0.;valid=True
        for j in range(i,end):
            if not np.isfinite(a[j,:]).all():valid=False;break
            bad=a[j,2] if d==1 else a[j,1];good=a[j,1] if d==1 else a[j,2]
            badmax=max(badmax,-d*(bad/p-1.))
            # Stop-first for ambiguous candles; adverse opening gaps included.
            if d*(bad-stop)<=0:
                px=min(a[j,0],stop) if d==1 else max(a[j,0],stop)
                g[z]=d*(px/p-1.);ex[z]=j;why[z]=-1;break
            goodmax=max(goodmax,d*(good/p-1.))
            if d*(good-target)>=0:
                g[z]=tg;ex[z]=j;why[z]=1;break
        if not valid:continue
        if ex[z]<0:
            if not np.isfinite(a[end,0]):continue
            g[z]=d*(a[end,0]/p-1.);ex[z]=end;why[z]=0
        mae[z]=badmax;mfe[z]=goodmax
    return g,ex,why,mae,mfe

def costs(p,sc,h):
    fee,lot,spread,impact,carry=sc
    return 2*fee/(lot*p)+spread+2*impact+carry*h/480.

def diagnostic(a,ix,ts,X,names,clusters,volbins,tg,st,h,d,out,path):
    g,ex,why,mae,mfe=out
    p=a[ix+1,0];net=g-costs(p,BASE,np.maximum(1,ex-ix))
    Y=[];C=[]
    movement=np.isfinite(path[:,5 if d==1 else 6])
    use=["return_5m","return_15m","return_60m","range_15m","volatility_60m","position_15m","flow_5m"]
    for period,m in split_masks(ts,h).items():
        valid=m&np.isfinite(g)&np.isfinite(path[:,0]);win=valid&(why==1);hit=valid&movement
        eligible=valid&((tg-costs(p,BASE,h))>=2*(st+costs(p,BASE,h)))
        Y.append(dict(period=period,horizon=h,target=tg,stop=st,side=d,n=int(valid.sum()),
            movement_hits=int(hit.sum()),target_first=int(win.sum()),stop_first=int((valid&(why==-1)).sum()),
            timeout=int((valid&(why==0)).sum()),movement_but_stop_first=int((hit&(why==-1)).sum()),
            target_first_given_move=float((hit&win).sum()/hit.sum()) if hit.any() else None,
            mean_net=stats(net[valid]),planned_rr_eligible=int(eligible.sum()),eligible_mean_net=stats(net[eligible]),
            target_mae=stats(mae[win]),target_duration=stats((ex-ix)[win])))
        for c in range(12):
            for v in range(5):
                b=valid&(clusters==c)&(volbins==v);w=b&(why==1);l=b&(why==-1)
                if b.sum()<20:continue
                C.append(dict(period=period,horizon=h,target=tg,stop=st,side=d,cluster=c,volbin=v,
                    n=int(b.sum()),target_hits=int(w.sum()),stop_hits=int(l.sum()),
                    timeout_hits=int((b&(why==0)).sum()),mean_net=float(net[b].mean()),
                    target_first_rate=float(w.sum()/b.sum()),
                    wins={k:stats(X[w,names.index(k)]) for k in use},
                    losses={k:stats(X[l,names.index(k)]) for k in use}))
    return Y,C,net

def fit_scores(X,ts,a,ix,clusters,volbins,names,tg,st,h,d,out,net,path):
    g,ex,why,mae,mfe=out
    masks=split_masks(ts,h);tr=masks["train"]&np.isfinite(net)
    pars=dict(max_iter=65,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=12,random_state=73)
    valid=np.isfinite(net);hit=why==1
    if tr.sum()<200 or len(np.unique(why[tr]))<2:raise RuntimeError("insufficient training outcomes")
    clf=HistGradientBoostingClassifier(**pars).fit(X[tr],why[tr])
    probs=clf.predict_proba(X)
    # Train-only mean net outcome for each realized class includes gaps and timeout returns.
    mu=np.array([net[tr&(why==k)].mean() for k in clf.classes_])
    ev=probs@mu
    reg=HistGradientBoostingRegressor(**pars).fit(X[tr],net[tr])
    direct=reg.predict(X)
    # Simple regularized model as a complexity control.
    scaler=StandardScaler().fit(X[tr]);XX=scaler.transform(X)
    lr=LogisticRegression(C=.05,max_iter=300).fit(XX[tr],why[tr])
    linear=lr.predict_proba(XX)@np.array([net[tr&(why==k)].mean() for k in lr.classes_])
    # Cluster + vol-bin conditional training expectancy with 100-observation shrinkage.
    grp=clusters*5+volbins;prior=net[tr].mean()
    counts=np.bincount(grp[tr],minlength=60);sums=np.bincount(grp[tr],weights=net[tr],minlength=60)
    cluster=(sums+100*prior)/(counts+100)
    # Movement-only control uses same data and model family, deliberately ignores stop ordering.
    move=np.isfinite(path[:,5 if d==1 else 6]);mt=tr&np.isfinite(path[:,0])
    mc=HistGradientBoostingClassifier(**pars).fit(X[mt],move[mt])
    mp=mc.predict_proba(X)[:,1]
    # 1h normalized reversal and trend, plus 5m confirmation. Fixed rule weights.
    vol=np.maximum(X[:,names.index("volatility_60m")],1e-5)
    trend=d*X[:,names.index("return_60m")]/vol
    reversal=-trend+.5*d*X[:,names.index("return_5m")]/vol
    # Random uses fixed seed, same anchor and direction, no outcome information.
    random=np.random.default_rng(730+(d==1)).random(len(ix))
    sc={"ordered_path_ev":ev,"direct_net_ev":direct,"linear_path_ev":linear,
        "cluster_ev":cluster[grp],"movement_only":mp,"reversal_rule":reversal,
        "trend_rule":trend,"random_control":random}
    pp=probs[:,np.flatnonzero(clf.classes_==1)[0]] if 1 in clf.classes_ else np.zeros(len(X))
    metrics=[]
    for period,m in masks.items():
        m=m&valid
        if not m.any():continue
        y=hit[m];base=float(hit[tr].mean())
        r=dict(period=period,horizon=h,target=tg,stop=st,side=d,n=int(m.sum()),target_rate=float(y.mean()),
            target_auc=roc_auc_score(y,pp[m]) if len(np.unique(y))>1 else None,
            target_brier=brier_score_loss(y,pp[m]),prior_brier=brier_score_loss(y,np.full(m.sum(),base)),
            mean_net=float(net[m].mean()),baseline_mae=mean_absolute_error(net[m],np.full(m.sum(),prior)))
        for name in ["ordered_path_ev","direct_net_ev","linear_path_ev","cluster_ev"]:
            pred=sc[name][m]
            r[name]=dict(mae=mean_absolute_error(net[m],pred),
                         correlation=float(np.corrcoef(net[m],pred)[0,1]) if np.std(pred)>0 and np.std(net[m])>0 else None)
        metrics.append(r)
    # Probability reliability and high-score economic separation, thresholds frozen on calibration.
    bins=[];cal=masks["calibration"]
    for name,score in sc.items():
        for q in Q:
            cut=float(np.quantile(score[cal],q))
            for period,m in masks.items():
                b=m&valid&(score>=cut)
                bins.append(dict(model=name,period=period,side=d,target=tg,stop=st,horizon=h,q=q,n=int(b.sum()),
                    target_rate=float(hit[b].mean()) if b.any() else None,
                    mean_net=float(net[b].mean()) if b.any() else None))
    return sc,metrics,bins

@njit
def sim(a,ix,scores,cut,scale,mask,g,ex,why,mae,sc,tg,st,h,positive,rows):
    fee,lot,spread,impact,carry=sc
    eq=1000.;peak=eq;dd=0.;nexti=-1;n=0;counts=np.zeros(8,np.int64)
    # Each candidate has one shared long/short position; no leverage.
    for z in range(len(ix)):
        if not mask[z]:continue
        i=ix[z]+1
        if i<nexti:continue
        if eq<=0:break
        a0=scores[z,0];a1=scores[z,1]
        ok0=a0>=cut[0] and (not positive or a0>0.)
        ok1=a1>=cut[1] and (not positive or a1>0.)
        if not ok0 and not ok1:continue
        s=0
        if not ok0 or (ok1 and (a1-cut[1])/scale[1]>(a0-cut[0])/scale[0]):s=1
        counts[0]+=1
        # Entry eligibility using known signal close first, then actual next-open proxy.
        p=a[ix[z],3]
        plan=2*fee/(lot*p)+spread+2*impact+carry*h/480.
        if tg-plan<2*(st+plan):counts[1]+=1;continue
        p=a[i,0]
        if not np.isfinite(p):counts[3]+=1;nexti=i+1;continue
        plan=2*fee/(lot*p)+spread+2*impact+carry*h/480.
        risk=st+plan;reward=tg-plan
        if reward<2*risk:counts[1]+=1;continue
        qty=np.floor(min(eq/p,eq*.005/(p*risk))/lot)*lot
        if qty<lot:counts[2]+=1;continue
        if ex[z,s]<0 or not np.isfinite(g[z,s]):
            counts[3]+=1;nexti=i+h+1;continue
        elapsed=max(1,ex[z,s]-i+1)
        cost=2*fee/(lot*p)+spread+2*impact+carry*elapsed/480.
        pnl=qty*p*(g[z,s]-cost)
        dd=max(dd,1-(eq-qty*p*(mae[z,s]+cost))/peak)
        eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/peak)
        r=why[z,s];counts[4 if r==1 else 5 if r==-1 else 6]+=1
        if pnl==0:counts[7]+=1
        rows[n,0]=i;rows[n,1]=ex[z,s];rows[n,2]=1 if s==0 else -1
        rows[n,3]=pnl;rows[n,4]=qty*p*cost;rows[n,5]=reward/risk;rows[n,6]=r
        rows[n,7]=g[z,s]-cost;rows[n,8]=mae[z,s];n+=1;nexti=ex[z,s]+1
    return eq,dd,counts,n

def replay(a,ix,scores,cut,scale,m,outs,sc,tg,st,h,positive):
    g,ex,why,mae=outs;rows=np.empty((int(m.sum()),9),np.float64)
    eq,dd,c,n=sim(a,ix,scores,cut,scale,m,g,ex,why,mae,np.array(sc),tg,st,h,positive,rows)
    rows=rows[:n];p=rows[:,3];w=p[p>0];l=-p[p<0]
    r=dict(zip(["signals","rr_rejected","lot_rejected","unresolved","target_hits","stop_hits","timeout_hits","flat"],map(int,c)))
    r.update(n=n,net=eq-1000,ret=100*(eq/1000-1),dd=100*dd,
        win_rate=len(w)/n if n else None,payoff=w.mean()/l.mean() if len(w) and len(l) else None,
        pf=w.sum()/l.sum() if len(l) else None,expectancy=p.mean() if n else None,
        planned_rr=rows[:,5].mean() if n else None,cost=rows[:,4].sum(),
        long_n=int((rows[:,2]==1).sum()),short_n=int((rows[:,2]==-1).sum()))
    return r,rows

def evaluate(a,ix,ts,scores,outs,tg,st,h):
    masks=split_masks(ts,h);ca=masks["calibration"];results=[];selected=[];trades=[];controls=[]
    for name,S in scores.items():
        positive=name in ["ordered_path_ev","direct_net_ev","linear_path_ev","cluster_ev"]
        scale=np.maximum(np.std(S[ca],axis=0),1e-12)
        options=[]
        for q in Q:
            cut=np.quantile(S[ca],q,axis=0)
            r,_=replay(a,ix,S,cut,scale,ca,outs,BASE,tg,st,h,positive)
            row=dict(model=name,target=tg,stop=st,horizon=h,q=q,period="calibration",scenario="standard5_assumed",cut=cut.tolist(),**r)
            results.append(row);options.append(row)
        best=max(options,key=lambda r:(r["n"]>=30 and r["unresolved"]==0,r["net"]))
        selected.append((name,S,scale,best,positive))
    leader=max(selected,key=lambda v:(v[3]["n"]>=30 and v[3]["unresolved"]==0,v[3]["net"]))
    for name,S,scale,best,positive in selected:
        eligible=best["n"]>=30 and best["net"]>0 and best["unresolved"]==0
        isleader=name==leader[0];cut=np.array(best["cut"])
        for period,m in masks.items():
            if period=="train":continue
            for scname,sc in SCENARIOS.items():
                r,rows=replay(a,ix,S,cut,scale,m,outs,sc,tg,st,h,positive)
                results.append(dict(model=name,target=tg,stop=st,horizon=h,q=best["q"],period=period,scenario=scname,
                    cut=best["cut"],selected=True,calibration_pass=eligible,calibration_leader=isleader,**r))
                if isleader and scname=="standard5_assumed":
                    for row in rows:
                        trades.append(dict(model=name,target=tg,stop=st,horizon=h,period=period,
                            entry_min=int(row[0]),exit_min=int(row[1]),side=int(row[2]),pnl=row[3],cost=row[4],
                            planned_rr=row[5],reason=int(row[6]),net_fraction=row[7],mae=row[8]))
            # Common 95th percentile rank, no positive-expectancy gate, for matched score comparison.
            r,_=replay(a,ix,S,np.quantile(S[ca],.95,axis=0),scale,m,outs,BASE,tg,st,h,False)
            controls.append(dict(model=name,target=tg,stop=st,horizon=h,q=.95,period=period,**r))
    return results,controls,trades

def run(df,smoke=False):
    a=np.ascontiguousarray(df[["o","h","l","c"]].to_numpy(dtype=np.float64))
    ix=np.arange(1440,len(df)-800,5,dtype=np.int64)
    X,names=matrix(df,ix);valid=np.isfinite(X).all(axis=1);ix=ix[valid];X=X[valid];ts=df.index[ix]
    tr=split_masks(ts,720)["train"]
    cols=[j for j,n in enumerate(names) if n.startswith(("sequence_","return_","range_","volatility_","position_","flow_"))]
    scaler=StandardScaler().fit(X[tr][:,cols]);Z=scaler.transform(X[:,cols])
    km=MiniBatchKMeans(n_clusters=12,batch_size=2048,n_init=3,random_state=73).fit(Z[tr])
    cl=km.predict(Z);v=X[:,names.index("volatility_60m")];vb=np.digitize(v,np.quantile(v[tr],[.2,.4,.6,.8]))
    save("design",dict(anchors=len(ix),features=names,pairs=PAIRS,quantiles=Q,scenarios=SCENARIOS,
        cluster_centers=scaler.inverse_transform(km.cluster_centers_).tolist(),cluster_features=[names[j] for j in cols]))
    A=[];B=[];C=[];D=[];R=[];M=[];T=[]
    for tg,st,h in PAIRS:
        path=event_paths(a,ix,h,np.array([tg]));sides=[];oo=[]
        for d in [1,-1]:
            out=labels(a,ix,tg,st,h,d);oo.append(out)
            ar,cr,net=diagnostic(a,ix,ts,X,names,cl,vb,tg,st,h,d,out,path);A+=ar;B+=cr
            ss,metrics,bins=fit_scores(X,ts,a,ix,cl,vb,names,tg,st,h,d,out,net,path)
            sides.append(ss);C+=metrics;D+=bins
        scores={k:np.column_stack([s[k] for s in sides]) for k in sides[0]}
        outs=tuple(np.column_stack([o[j] for o in oo]) for j in range(4))
        r,m,t=evaluate(a,ix,ts,scores,outs,tg,st,h);R+=r;M+=m;T+=t
        save("A_path_attribution",A);save("B_clusters",B);save("C_forecast_metrics",C);save("D_score_buckets",D)
        save("E_replays",R);save("F_matched_controls",M);save("G_leader_trades",T)
    gates=[]
    for tg,st,h in PAIRS:
        r=[v for v in R if v.get("calibration_leader") and v["target"]==tg and v["stop"]==st and v["horizon"]==h and v["period"]!="calibration" and v["scenario"] in ["standard5_assumed","standard5_stress"]]
        ok=len(r)==6 and all(v["calibration_pass"] and v["n"]>=30 and v["unresolved"]==0 and v["net"]>0 and (v["payoff"] or 0)>=2 for v in r)
        gates.append(dict(target=tg,stop=st,horizon=h,model=r[0]["model"] if r else None,qualified=ok))
    save("H_gate",gates)
    if T:
        t=pd.DataFrame(T);t["week"]=df.index[t.entry_min.to_numpy()].strftime("%G-W%V")
        rob=[]
        for (tg,h,p),b in t.groupby(["target","horizon","period"]):
            x=b.groupby("week").pnl.sum().to_numpy();rng=np.random.default_rng(73)
            boot=rng.choice(x,size=(1000,len(x)),replace=True).sum(axis=1)
            rob.append(dict(target=tg,horizon=h,period=p,n=len(b),active_weeks=len(x),positive_week_fraction=float(np.mean(x>0)),pnl_q05=float(np.quantile(boot,.05)),pnl_q95=float(np.quantile(boot,.95))))
        save("I_robustness",rob)
    else:save("I_robustness",[])
    if smoke:
        assert len(A)==len(PAIRS)*2*5 and len(C)==len(A)
        assert len(R)==len(PAIRS)*8*(4+4*4)
        assert len(M)==len(PAIRS)*8*4
        assert all(v["n"]==v["target_hits"]+v["stop_hits"]+v["timeout_hits"] for v in R)
        assert len(gates)==len(PAIRS)
        print("V73_SMOKE_PASSED full path/model/replay/output pipeline",flush=True)

def smoke():
    # Conservative intrabar ordering, gap-aware stops, missing execution.
    a=np.full((100,4),100.);a[11,1]=103.;a[11,2]=98.
    g,e,r,*_=labels(a,np.array([10]),.02,.01,5,1);assert r[0]==-1 and abs(g[0]+.01)<1e-12
    g,e,r,*_=labels(a,np.array([10]),.02,.01,5,-1);assert r[0]==-1
    a[12,:]=np.nan;g,e,r,*_=labels(a,np.array([11]),.02,.01,5,1);assert r[0]==-2
    rng=np.random.default_rng(73);parts=[]
    for date in ["2024-06-01","2025-03-01","2025-09-01","2026-06-01","2026-11-20"]:
        n=8000;p=100*np.exp(np.cumsum(rng.normal(0,.002,n)));o=np.r_[p[0],p[:-1]]
        idx=pd.date_range(date,periods=n,freq="min",tz="UTC")
        b=pd.DataFrame(dict(o=o,h=np.maximum(o,p)*1.0002,l=np.minimum(o,p)*.9998,c=p,v=rng.uniform(1,10,n),n=rng.integers(1,20,n),buy=rng.uniform(.1,.9,n)),index=idx)
        parts.append(b);parts.append(pd.DataFrame(np.nan,index=pd.date_range(idx[-1]+pd.Timedelta(minutes=1),periods=1500,freq="min"),columns=b.columns))
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        try:os.chdir(folder);run(pd.concat(parts),True)
        finally:os.chdir(cwd)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");args=p.parse_args()
    if args.smoke:smoke()
    else:run(load())
