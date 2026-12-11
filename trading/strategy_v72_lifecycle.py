"""V7.2 opportunity lifecycle intelligence. Research-only; no order/account APIs."""
import argparse,json,os,tempfile
import numpy as np
import pandas as pd
from numba import njit
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.cluster import MiniBatchKMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score,brier_score_loss,mean_absolute_error
from strategy_v71_behavior import load,matrix,event_paths,split_masks,SCENARIOS,clean,stats

PAIRS=[(.01,.0025,60),(.02,.005,240),(.03,.0075,720)]
WAIT=60
# policies: immediate, fixed 15m delay, recovery confirmation, learned wait.
# adaptive barriers optional, dynamic exit optional; all chosen before historical test.
POLICIES=[("immediate_fixed",0,0,0),("delay15_fixed",1,0,0),
          ("confirmation_fixed",2,0,0),("learned_fixed",3,0,0),
          ("learned_adaptive",3,1,0),("learned_adaptive_dynamic",3,1,1),
          ("immediate_dynamic",0,0,1),("confirmation_dynamic",2,0,1)]
def save(name,v):
    with open("v72_"+name+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
    print("V72_"+name.upper()+"="+json.dumps(clean(v),allow_nan=False)[:3000],flush=True)

@njit
def excursions(a,ix,h,tg,side):
    # Labels from next open. Conservative same-minute adverse move included at first touch.
    # Columns: favorable, adverse, terminal, first touch, adverse before touch,
    # trough minute, 15m adverse, 15m terminal, 30m terminal, post-touch 15/60,
    # best retrospective 5m entry before touch (diagnostic only), delay, remaining to touch.
    out=np.full((len(ix),14),np.nan)
    for z in range(len(ix)):
        i=ix[z]+1;end=i+h
        if end+61>=len(a) or not np.isfinite(a[i,0]):continue
        p=a[i,0];fav=adv=pre=early=0.;touch=-1;trough=0;best=0.;bestj=0;ok=True
        for j in range(i,end):
            if not np.isfinite(a[j,:]).all():ok=False;break
            good=side*((a[j,1] if side==1 else a[j,2])/p-1.)
            bad=-side*((a[j,2] if side==1 else a[j,1])/p-1.)
            fav=max(fav,good);adv=max(adv,bad)
            if touch<0:
                if bad>pre:pre=bad;trough=j-i+1
                if (j-i)%5==0:
                    gain=-side*(a[j,0]/p-1.)
                    if gain>best:best=gain;bestj=j-i
                if good>=tg:touch=j
            if j<i+15:early=max(early,bad)
        if not ok or not np.isfinite(a[end,0]) or not np.isfinite(a[i+15,0]) or not np.isfinite(a[i+30,0]):continue
        out[z,0]=fav;out[z,1]=adv;out[z,2]=side*(a[end,0]/p-1.)
        out[z,6]=early;out[z,7]=side*(a[i+15,0]/p-1.);out[z,8]=side*(a[i+30,0]/p-1.)
        if touch>=0:
            out[z,3]=touch-i+1;out[z,4]=pre;out[z,5]=trough
            for k in range(2):
                offset=15 if k==0 else 60
                if np.isfinite(a[touch+offset,3]):
                    out[z,9+k]=side*(a[touch+offset,3]/a[touch,3]-1.)
            out[z,11]=best;out[z,12]=bestj
            out[z,13]=side*((p*(1+side*tg))/a[i+bestj,0]-1.)
    return out

def splits(ts,h):
    # Allow the full watch, trade horizon and post-event observation within a split.
    return split_masks(ts,h+WAIT+60)

def lifecycle(a,ix,ts,X,names,clusters,volbins,Y,tg,h,side):
    reports=[];matched=[];episodes=[];samples=[]
    keys=["return_5m","return_15m","return_60m","range_15m","volatility_60m","flow_5m","position_15m"]
    cols=[names.index(k) for k in keys]
    for period,m in splits(ts,h).items():
        valid=m&np.isfinite(Y[:,0]);hit=valid&np.isfinite(Y[:,3]);fail=valid&~hit
        ids=[];until=-1
        for z in np.flatnonzero(hit):
            if ix[z]<until:continue
            ids.append(z);until=ix[z]+h+60
        ids=np.asarray(ids,dtype=np.int64)
        reports.append(dict(period=period,side=side,horizon=h,target=tg,anchors=int(valid.sum()),
            hit_rate=float(hit.sum()/max(1,valid.sum())),episodes=len(ids),
            first_touch=stats(Y[ids,3]),adverse_before_touch=stats(Y[ids,4]),
            time_of_worst_pullback=stats(Y[ids,5]),post15=stats(Y[ids,9]),post60=stats(Y[ids,10]),
            hindsight_entry_improvement=stats(Y[ids,11]),hindsight_entry_delay=stats(Y[ids,12]),
            hindsight_remaining_to_target=stats(Y[ids,13])))
        # Match by train-defined sequence cluster and volatility bin, not outcome.
        for c in np.unique(clusters[valid]):
            for v in np.unique(volbins[valid]):
                group=valid&(clusters==c)&(volbins==v);yes=group&hit;no=group&fail
                if group.sum()<20:continue
                matched.append(dict(period=period,side=side,horizon=h,target=tg,cluster=int(c),volatility_bin=int(v),
                    n=int(group.sum()),wins=int(yes.sum()),failures=int(no.sum()),hit_rate=float(yes.sum()/group.sum()),
                    success={k:stats(X[yes,j]) for k,j in zip(keys,cols)},
                    failure={k:stats(X[no,j]) for k,j in zip(keys,cols)},
                    success_adverse=stats(Y[yes,1]),failure_adverse=stats(Y[no,1])))
        for q,z in enumerate(ids):
            i=ix[z]+1;p=a[i,0];touch=i+int(Y[z,3])-1
            episodes.append(dict(period=period,side=side,horizon=h,target=tg,anchor=str(ts[z]),touch=str(ts[z]+pd.Timedelta(minutes=int(Y[z,3]))),
                first_touch_min=Y[z,3],adverse_before_touch=Y[z,4],trough_min=Y[z,5],
                post15=Y[z,9],post60=Y[z,10],oracle_delay=Y[z,12],oracle_remaining=Y[z,13]))
            # Deterministic representative paths; all episode summary rows are exported.
            if q<20:
                jj=np.arange(max(0,i-60),min(len(a),i+h+61),5)
                samples.append(dict(period=period,side=side,horizon=h,target=tg,anchor=str(ts[z]),
                    minute=(jj-i).tolist(),signed_close=(side*(a[jj,3]/p-1.)).tolist(),touch_min=Y[z,3]))
    return reports,matched,episodes,samples

def model_fit(X,Y,ts,h):
    tr=splits(ts,h)["train"]&np.isfinite(Y[:,0])
    if tr.sum()<200:raise RuntimeError("not enough training labels")
    # Inputs only completed-bar features. All labels from the next bar onward.
    pars=dict(max_iter=65,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=12,random_state=72)
    hit=np.isfinite(Y[:,3]);clf=HistGradientBoostingClassifier(**pars).fit(X[tr],hit[tr])
    pred=[clf.predict_proba(X)[:,1]];models=["movement_probability"]
    # Full-window favorable and adverse medians, first 15m adverse 75th percentile,
    # 30m incremental hold return (conditional on current market, not an open trade).
    for name,col,q in [("favorable_q50",0,.5),("adverse_q50",1,.5),("early_adverse_q75",6,.75),("hold30_mean",8,None)]:
        kw=dict(loss="quantile",quantile=q) if q is not None else dict(loss="squared_error")
        reg=HistGradientBoostingRegressor(**pars,**kw).fit(X[tr],Y[tr,col])
        pred.append(reg.predict(X));models.append(name)
    P=np.column_stack(pred)
    P[:,1:4]=np.maximum(P[:,1:4],0.)
    metrics=[]
    for period,m in splits(ts,h).items():
        m=m&np.isfinite(Y[:,0])
        if not m.any():continue
        y=hit[m];p=P[m,0];prior=float(hit[tr].mean())
        row=dict(period=period,n=int(m.sum()),base_rate=float(y.mean()),auc=roc_auc_score(y,p) if len(np.unique(y))>1 else None,
            brier=brier_score_loss(y,p),prior_brier=brier_score_loss(y,np.full(len(y),prior)))
        for j,col,q in [(1,0,.5),(2,1,.5),(3,6,.75),(4,8,None)]:
            v=Y[m,col];b=float(np.quantile(Y[tr,col],q)) if q is not None else float(Y[tr,col].mean())
            row[models[j]]=dict(mae=mean_absolute_error(v,P[m,j]),baseline_mae=mean_absolute_error(v,np.full(len(v),b)),
                actual_below_prediction=float(np.mean(v<=P[m,j])))
        metrics.append(row)
    return P,metrics

@njit
def sim(a,ix,P,mask,cut,tg,st,h,sc,policy,adaptive,dynamic,retrows):
    # P columns for side 0=long, side 1=short; next-open execution.
    fee,lot,spread,impact,carry=sc
    eq=1000.;peak=eq;dd=0.;nexti=-1;watch=-1;anchor=-1;low=0.;prev=0.
    counts=np.zeros(12,np.int64); # detected,expired,invalidated,entered,rrreject,minreject,unresolved,target,stop,timeout,dynamic,blocked
    n=0
    for z in range(len(ix)):
        if not mask[z]:continue
        k=ix[z];i=k+1
        if i<nexti:counts[11]+=1;continue
        if eq<=0:break
        price=a[k,3]
        if not np.isfinite(price):continue
        if watch<0:
            sideidx=0 if P[z,0,0]-cut[0]>=P[z,1,0]-cut[1] else 1
            if P[z,sideidx,0]<cut[sideidx]:continue
            watch=sideidx;anchor=k;low=price;prev=price;counts[0]+=1
        s=watch;d=1 if s==0 else -1;age=k-anchor
        if age>WAIT:counts[1]+=1;watch=-1;continue
        if d*(price-low)<0:low=price
        p=P[z,s,0];f=P[z,s,1];adv=P[z,s,3];hold=P[z,s,4]
        # Invalidation uses current forecast only; do not abandon at future trough.
        if age>0 and p<cut[s]*.60:counts[2]+=1;watch=-1;continue
        confirm=d*(price/low-1.)>=.0015 and d*(price/prev-1.)>0.
        prev=price
        enter=policy==0 or (policy==1 and age>=15) or (policy==2 and age>=5 and confirm) or (policy==3 and p>=cut[s] and hold>0. and f>2*adv and (age==0 or confirm))
        if not enter:continue
        target=tg;stop=st
        if adaptive:
            target=min(2*tg,max(.005,f));stop=min(.02,max(.002,adv))
        # Size and planned net RR using observable close, then reject if the actual
        # next print is economically ineligible. No future outcome in either gate.
        plan=2*fee/(lot*price)+spread+2*impact+carry*h/480.
        if target-plan<2*(stop+plan):
            counts[4]+=1
            if policy==0 or policy==1:watch=-1
            continue
        if not np.isfinite(a[i,0]):
            counts[6]+=1;watch=-1;nexti=i+1;continue
        entry=a[i,0];plan=2*fee/(lot*entry)+spread+2*impact+carry*h/480.
        risk=stop+plan;reward=target-plan
        if reward<2*risk:counts[4]+=1;watch=-1;continue
        qty=np.floor(min(eq/entry,eq*.005/(entry*risk))/lot)*lot
        if qty<lot:counts[5]+=1;watch=-1;continue
        counts[3]+=1
        end=i+h;exitidx=end;px=0.;reason=0;worst=0.;best=0.;badgap=False
        zz=z+1
        for j in range(i,end):
            if not np.isfinite(a[j,:]).all():badgap=True;exitidx=j;break
            bad=a[j,2] if d==1 else a[j,1];good=a[j,1] if d==1 else a[j,2]
            worst=max(worst,-d*(bad/entry-1.))
            # Adverse first, no optimistic same-minute target sequencing.
            if d*(bad-entry*(1-d*stop))<=0:
                px=min(a[j,0],entry*(1-d*stop)) if d==1 else max(a[j,0],entry*(1-d*stop));exitidx=j;reason=-1;break
            best=max(best,d*(good/entry-1.))
            if d*(good-entry*(1+d*target))>=0:
                px=entry*(1+d*target);exitidx=j;reason=1;break
            while zz<len(ix) and ix[zz]<j:zz+=1
            if dynamic and zz<len(ix) and ix[zz]==j and j-i>=5:
                cur=d*(a[j,3]/entry-1.)
                # Forecast of incremental hold value, probability deterioration,
                # or profit giveback with small remaining favorable forecast.
                pp=P[zz,s,0];ff=P[zz,s,1];hh=P[zz,s,4]
                if np.isfinite(hh) and ((hh<-.0005 and pp<cut[s]*.75) or (cur>plan and best-cur>=max(.001,stop*.5) and hh<0. and ff<target*.5)):
                    exitidx=j+1
                    if not np.isfinite(a[exitidx,0]):badgap=True
                    else:px=a[exitidx,0];reason=2
                    break
        if reason==0 and not badgap:
            if not np.isfinite(a[end,0]):badgap=True
            else:px=a[end,0]
        # Missing prices are not treated as known exits or removed silently.
        if badgap:
            counts[6]+=1;watch=-1;nexti=end+1;continue
        elapsed=max(1,exitidx-i+1)
        actual=2*fee/(lot*entry)+spread+2*impact+carry*elapsed/480.
        gross=d*(px/entry-1.);pnl=qty*entry*(gross-actual)
        dd=max(dd,1-(eq-qty*entry*(worst+actual))/peak)
        eq+=pnl;peak=max(eq,peak);dd=max(dd,1-eq/peak)
        counts[7 if reason==1 else 8 if reason==-1 else 10 if reason==2 else 9]+=1
        retrows[n,0]=i;retrows[n,1]=exitidx;retrows[n,2]=d;retrows[n,3]=pnl
        retrows[n,4]=reward/risk;retrows[n,5]=qty*entry*actual;retrows[n,6]=reason
        retrows[n,7]=age;retrows[n,8]=target;retrows[n,9]=stop;retrows[n,10]=worst;retrows[n,11]=best
        n+=1;nexti=exitidx+1;watch=-1
    return eq,dd,counts,n

def replay(a,ix,P,m,cut,tg,st,h,sc,policy,adaptive,dynamic,detail=False):
    rows=np.empty((int(m.sum()),12),dtype=np.float64)
    eq,dd,counts,n=sim(a,ix,P,m,cut,tg,st,h,np.array(sc),policy,adaptive,dynamic,rows)
    rows=rows[:n];p=rows[:,3];w=p[p>0];l=-p[p<0]
    r=dict(zip(["detected","expired","invalidated","entries","rr_rejected","lot_rejected","unresolved","target_hits","stop_hits","timeout_hits","dynamic_exits","blocked"],map(int,counts)))
    r.update(n=n,net=eq-1000,ret=100*(eq/1000-1),dd=100*dd,win_rate=len(w)/n if n else None,
             payoff=float(w.mean()/l.mean()) if len(w) and len(l) else None,
             pf=float(w.sum()/l.sum()) if len(l) else None,expectancy=float(p.mean()) if n else None,
             planned_rr=float(rows[:,4].mean()) if n else None,cost=float(rows[:,5].sum()),
             mean_wait=float(rows[:,7].mean()) if n else None,long_n=int((rows[:,2]==1).sum()),
             short_n=int((rows[:,2]==-1).sum()))
    return r,rows if detail else None

def opportunity_checkpoints(a,ix,ts,P,Y,tg,h,side):
    # Frozen movement detection at each split's start, then score the same opportunity
    # after waiting; evaluate only original horizon remaining, not a hindsight-selected trough.
    s=0 if side==1 else 1
    masks=splits(ts,h);cut=float(np.quantile(P[masks["calibration"],s,0],.95))
    result=[]
    for period,m in masks.items():
        if period=="train":continue
        base=np.flatnonzero(m&(P[:,s,0]>=cut)&np.isfinite(Y[:,0]))
        for wait in [0,5,15,30,60]:
            if wait>=h:continue
            j=ix[base]+wait;k=np.searchsorted(ix,j)
            good=(k<len(ix));k=np.minimum(k,len(ix)-1);good&=ix[k]==j
            anchor=base[good];now=k[good]
            if not len(now):continue
            remaining=excursions(a,ix[now],h-wait,tg,side) if h-wait>=30 else None
            if remaining is None:continue
            ok=np.isfinite(remaining[:,0]);anchor=anchor[ok];now=now[ok];remaining=remaining[ok]
            if not len(now):continue
            p=P[now,s,1];ad=P[now,s,3];old=a[ix[anchor]+1,0];new=a[ix[now]+1,0]
            need=side*(old*(1+side*tg)/new-1.)
            hit=remaining[:,0]>=np.maximum(need,0.)
            # A positive need means original target is still ahead at delayed entry.
            ahead=need>0
            result.append(dict(period=period,side=side,horizon=h,target=tg,wait_min=wait,
                n=len(now),original_target_ahead=int(ahead.sum()),original_target_hit_rate=float(hit[ahead].mean()) if ahead.any() else None,
                remaining_favorable=stats(remaining[:,0]),remaining_adverse=stats(remaining[:,1]),
                predicted_rolling_favorable=stats(p),rolling_forecast_vs_residual_mae=mean_absolute_error(remaining[:,0],p),
                early_adverse_q75_coverage=float(np.mean(remaining[:,6]<=ad)),price_change_since_detection=stats(side*(new/old-1.))))
    return result

def robustness(trades,df):
    # Weekly chronological P&L blocks for frozen leaders. Bootstrap block totals,
    # not individual trades; diagnostic only (not a fresh test or compounding CI).
    if not trades:return []
    t=pd.DataFrame(trades);t["entry_time"]=df.index[t.entry_min.to_numpy()]
    t["week"]=t.entry_time.dt.strftime("%G-W%V")
    out=[];rng=np.random.default_rng(72)
    for (period,h,policy),g in t.groupby(["period","horizon","policy"]):
        x=g.groupby("week").pnl.sum().to_numpy()
        if not len(x):continue
        b=rng.choice(x,size=(1000,len(x)),replace=True).sum(axis=1)
        out.append(dict(period=period,horizon=int(h),policy=policy,n=len(g),active_weeks=len(x),
            positive_active_week_fraction=float(np.mean(x>0)),worst_active_week=float(x.min()),
            best_active_week=float(x.max()),block_bootstrap_pnl_q05=float(np.quantile(b,.05)),
            block_bootstrap_pnl_q95=float(np.quantile(b,.95)),block_bootstrap_positive_fraction=float(np.mean(b>0))))
    return out

def experiments(a,ix,ts,P,tg,st,h):
    masks=splits(ts,h);ca=masks["calibration"];base=SCENARIOS["standard5_assumed"]
    allrows=[];choices=[]
    for name,policy,adapt,dyn in POLICIES:
        for q in [.90,.95,.99]:
            cut=np.quantile(P[ca,:,0],q,axis=0)
            r,_=replay(a,ix,P,ca,cut,tg,st,h,base,policy,adapt,dyn)
            rec=dict(policy=name,q=q,cut=cut.tolist(),target=tg,stop=st,horizon=h,period="calibration",scenario="standard5_assumed",**r)
            allrows.append(rec);choices.append((rec,policy,adapt,dyn))
    # Freeze one threshold per policy using calibration only. Freeze overall leader separately.
    selected=[]
    for name,_,_,_ in POLICIES:
        sub=[v for v in choices if v[0]["policy"]==name]
        best=max(sub,key=lambda v:(v[0]["n"]>=30 and v[0]["unresolved"]==0,v[0]["net"]))
        selected.append(best)
    leader=max(selected,key=lambda v:(v[0]["n"]>=30 and v[0]["unresolved"]==0,v[0]["net"]))
    leaders=[];tradefiles=[]
    for rec,policy,adapt,dyn in selected:
        eligible=rec["n"]>=30 and rec["unresolved"]==0 and rec["net"]>0
        isleader=rec is leader[0]
        cut=np.array(rec["cut"])
        for period,m in masks.items():
            if period=="train":continue
            for scname,sc in SCENARIOS.items():
                r,rows=replay(a,ix,P,m,cut,tg,st,h,sc,policy,adapt,dyn,True)
                # Diagnostics include failed calibration candidates, never eligible to promote.
                rec2=dict(policy=rec["policy"],q=rec["q"],cut=rec["cut"],target=tg,stop=st,horizon=h,period=period,scenario=scname,
                    calibration_pass=eligible,calibration_leader=isleader,**r)
                allrows.append(rec2)
                if isleader:
                    leaders.append(rec2)
                    if scname=="standard5_assumed":
                        for row in rows:
                            tradefiles.append(dict(period=period,horizon=h,policy=rec["policy"],entry_min=int(row[0]),exit_min=int(row[1]),side=int(row[2]),
                                pnl=row[3],planned_rr=row[4],cost=row[5],reason=int(row[6]),wait_min=row[7],target=row[8],stop=row[9],mae=row[10],mfe=row[11]))
    # Matched fixed-threshold controls isolate timing/exit changes from calibration tuning.
    matched=[]
    cut=np.quantile(P[ca,:,0],.95,axis=0)
    for name,policy,adapt,dyn in POLICIES:
        for period,m in masks.items():
            if period=="train":continue
            r,_=replay(a,ix,P,m,cut,tg,st,h,base,policy,adapt,dyn)
            matched.append(dict(policy=name,q=.95,cut=cut.tolist(),target=tg,stop=st,horizon=h,period=period,scenario="standard5_assumed",**r))
    return allrows,leaders,tradefiles,matched

def run(df,smoke=False):
    a=np.ascontiguousarray(df[["o","h","l","c"]].to_numpy(dtype=np.float64))
    ix=np.arange(1440,len(df)-900,5,dtype=np.int64)
    X,names=matrix(df,ix);valid=np.isfinite(X).all(axis=1);ix=ix[valid];X=X[valid];ts=df.index[ix]
    tr=splits(ts,720)["train"]
    # Learn structural sequence types from earlier history only. No outcome labels.
    cols=[j for j,n in enumerate(names) if n.startswith(("sequence_","return_","range_","volatility_","position_","flow_"))]
    scale=StandardScaler().fit(X[tr][:,cols]);Z=scale.transform(X[:,cols])
    km=MiniBatchKMeans(n_clusters=12,batch_size=2048,n_init=3,random_state=72).fit(Z[tr]);clusters=km.predict(Z)
    v=X[:,names.index("volatility_60m")];vb=np.digitize(v,np.quantile(v[tr],[.2,.4,.6,.8]))
    save("B_patterns",dict(features=[names[j] for j in cols],centers=scale.inverse_transform(km.cluster_centers_).tolist(),
         counts={period:np.bincount(clusters[m],minlength=12).tolist() for period,m in splits(ts,720).items()}))
    save("design",dict(anchors=len(ix),features=names,pairs=PAIRS,policies=POLICIES,scenarios=SCENARIOS,
         periods={k:int(v.sum()) for k,v in splits(ts,720).items()},wait_minutes=WAIT))
    A=[];C=[];D=[];F=[];episodes=[];samples=[];R=[];L=[];T=[];M=[]
    for tg,st,h in PAIRS:
        PP=[];YY=[]
        for side in [1,-1]:
            Y=excursions(a,ix,h,tg,side)
            r,c,e,s=lifecycle(a,ix,ts,X,names,clusters,vb,Y,tg,h,side);A+=r;C+=c;episodes+=e;samples+=s
            P,metrics=model_fit(X,Y,ts,h);PP.append(P);YY.append(Y)
            D.extend(dict(side=side,horizon=h,target=tg,**v) for v in metrics)
        P=np.stack(PP,axis=1)
        for side,Y in zip([1,-1],YY):F+=opportunity_checkpoints(a,ix,ts,P,Y,tg,h,side)
        r,l,t,m=experiments(a,ix,ts,P,tg,st,h);R+=r;L+=l;T+=t;M+=m
        save("A_lifecycles",A);save("A_episodes",episodes);save("A_sample_paths",samples);save("C_matched_success_failure",C)
        save("DF_forecasts",D);save("F_checkpoints",F);save("EGH_replay",R);save("I_frozen_leaders",L);save("I_leader_trades",T);save("I_weekly_robustness",robustness(T,df));save("EG_matched_controls",M)
    # Require positive out-of-calibration performance and realized R:R >=2 in all periods,
    # >=30 trades each, no unresolved observations, including cost stress.
    qualified=[]
    for tg,st,h in PAIRS:
        r=[v for v in L if v["horizon"]==h and v["period"]!="calibration" and v["scenario"] in ["standard5_assumed","standard5_stress"]]
        passed=len(r)==6 and all(v["calibration_pass"] and v["n"]>=30 and v["unresolved"]==0 and v["net"]>0 and (v["payoff"] or 0)>=2 for v in r)
        qualified.append(dict(horizon=h,target=tg,qualified=passed,period_scenario_rows=len(r)))
    save("I_gate",qualified)
    if smoke:
        assert len(A)==30 and len(D)==30 and len(F)>0
        assert len(R)==3*(8*3+8*4*4)
        assert len(L)==3*4*4 and len(M)==3*8*4
        assert all(v["n"]==v["target_hits"]+v["stop_hits"]+v["timeout_hits"]+v["dynamic_exits"] for v in R)
        print("V72_SMOKE_PASSED: all nine research components and JSON outputs",flush=True)

def smoke():
    # Contiguous synthetic series with year-spanning labels mapped to five separate blocks.
    # Full integration smoke uses shorter genuine continuous date range in each block;
    # split boundaries are real dates, synthetic gaps are intentionally NaN.
    rng=np.random.default_rng(72)
    dates=["2024-06-01","2025-03-01","2025-09-01","2026-06-01","2026-11-20"]
    blocks=[]
    for date in dates:
        n=7000;p=100*np.exp(np.cumsum(rng.normal(0,.002,n)));o=np.r_[p[0],p[:-1]]
        idx=pd.date_range(date,periods=n,freq="min",tz="UTC")
        blocks.append(pd.DataFrame(dict(o=o,h=np.maximum(o,p)*1.0002,l=np.minimum(o,p)*.9998,c=p,
            v=rng.uniform(1,10,n),n=rng.integers(1,20,n),buy=rng.uniform(.1,.9,n)),index=idx))
    # Concatenate blocks with explicit gap rows; rolling features recover only after warmup.
    df=pd.concat(blocks)
    # Smoke uses dense arrays with split timestamps, and anchors stay >=900m before block ends.
    for b in blocks:assert len(b)>2000
    # Real gaps are represented by 1,500 NaN rows after each block. Timestamp labels retained.
    parts=[]
    for b in blocks:
        parts.append(b);parts.append(pd.DataFrame(np.nan,index=pd.date_range(b.index[-1]+pd.Timedelta(minutes=1),periods=1500,freq="min"),columns=b.columns))
    df=pd.concat(parts)
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        try:os.chdir(folder);run(df,True)
        finally:os.chdir(cwd)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");args=p.parse_args()
    if args.smoke:smoke()
    else:run(load())
