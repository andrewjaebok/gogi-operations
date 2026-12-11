"""V6.22 failure attribution and causal early warning diagnostics. Simulation only."""
import concurrent.futures as cf,json
import numpy as np
from numba import njit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from strategy_v620_flow import BLOCKS,D,read_day,features,outcomes,evaluate
from strategy_v621_winloss import TG,ST,H,COOL,SCENARIOS,paths,run,qualify
from strategy_v619_sol import clean
CHECKS=[5,15,30,60,90]
def emit(k,v):print(k+"="+json.dumps(clean(v),allow_nan=False),flush=True)
def save(n,v):
    with open("v622_"+n+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
def summarize(rows):
    n=len(rows);loss=[r for r in rows if r["pnl"]<0];win=[r for r in rows if r["pnl"]>0]
    cats={}
    for r in loss:
        k=r["category"];z=cats.setdefault(k,dict(n=0,net_loss=0.));z["n"]+=1;z["net_loss"]-=r["pnl"]
    return dict(n=n,wins=len(win),losses=len(loss),categories=cats,stopped_then_target=sum(r["stop_then_target"] for r in loss),fee_flip=sum(r["fee_flip"] for r in loss),gross_target_ever=sum(r["target_ever"] for r in loss),losses_with_favorable_before_exit=sum(r["favorable_before_exit"] for r in loss),median_loss_seconds=float(np.median([r["elapsed"] for r in loss])) if loss else None,median_win_seconds=float(np.median([r["elapsed"] for r in win])) if win else None)
def attribute(a,r,d,sc):
    i=r["i"];j=i+1;k=r["exit_sec"]//5;p=a[j,0];end=min(j+H,len(a)-1)
    fee,lot,spread,impact=sc
    cost=2*fee/(lot*p)+spread+2*impact+.0001*r["elapsed"]/28800
    gross=r["net_fraction"]+cost
    # Strictly AFTER exit bar; no assumption about within-bar order.
    after=a[k+1:end] if k+1<end else a[:0]
    future=a[j:end]
    favorable=(future[:,1]/p-1) if d==1 else (1-future[:,2]/p)
    post=(after[:,1]/p-1) if d==1 else (1-after[:,2]/p)
    stop_recovery=bool(r["reason"]==-1 and len(post) and np.max(post)>=TG)
    ever=bool(len(favorable) and np.max(favorable)>=TG)
    fee_flip=bool(gross>0 and r["pnl"]<0)
    # Existing MFE stops at adverse-first bar; excludes ambiguous favorable extreme.
    gaveback=bool(r["mfe"]>cost)
    if r["pnl"]>=0:cat="nonloss"
    elif r["reason"]==-2:cat="unresolved"
    elif fee_flip:cat="gross_profit_erased_by_cost"
    elif stop_recovery:cat="stop_then_target_within_original_horizon"
    elif gaveback:cat="favorable_excursion_then_loss"
    elif r["reason"]==-1 and r["elapsed"]<=90:cat="rapid_stop_no_cost_cover"
    elif r["reason"]==-1:cat="later_stop_no_cost_cover"
    else:cat="timeout_without_cost_cover"
    return dict(r,category=cat,stop_then_target=stop_recovery,target_ever=ever,fee_flip=fee_flip,favorable_before_exit=gaveback,gross_fraction=gross,cost_fraction=cost)
def observations(a,r,d):
    j=r["i"]+1;exitbar=r["exit_sec"]//5;p=a[j,0];out=[]
    for sec in CHECKS:
        k=j+sec//5-1
        # At checkpoint close only if still alive. Exit bar not used.
        if k>=exitbar:continue
        u=a[j:k+1];gross=d*(a[k,3]/p-1)
        adv=np.max(1-u[:,2]/p) if d==1 else np.max(u[:,1]/p-1)
        fav=np.max(u[:,1]/p-1) if d==1 else np.max(1-u[:,2]/p)
        v=u[:,4].sum();aligned=d*(2*u[:,5].sum()-v)/max(v,1e-12)
        out.append(dict(sec=sec,gross=float(gross),mae=float(adv),mfe=float(fav),aligned_flow=float(aligned),arrivals=float(u[:,6].sum()/len(u)),loss=r["pnl"]<0,net_pnl=r["pnl"]))
    return out
@njit
def overlay(ar,d,g,y,ex,v,mae,mfe,mask,sec,rule,threshold):
    # One predeclared checkpoint, no later outcome information in the trigger.
    # Hard exits already triggered before checkpoint remain unchanged.
    gg=g.copy();yy=y.copy();ee=ex.copy();aa=mae.copy();ff=mfe.copy()
    for i in range(60,len(ar)-H-2):
        if not mask[i] or not v[i]:continue
        j=i+1;k=j+sec//5-1
        if k>=ex[i]:continue
        p=ar[j,0];r=d*(ar[k,3]/p-1);ad=0.;fav=0.;buy=0.;vol=0.
        for m in range(j,k+1):
            bad=ar[m,2] if d==1 else ar[m,1];good=ar[m,1] if d==1 else ar[m,2]
            ad=max(ad,-d*(bad/p-1));fav=max(fav,d*(good/p-1));buy+=ar[m,5];vol+=ar[m,4]
        aligned=d*(2*buy-vol)/max(vol,1e-12)
        trigger=(r<=-threshold) if rule==0 else (ad>=threshold) if rule==1 else (r<0 and aligned<=-threshold)
        if not trigger:continue
        # Decision after checkpoint close; execute at next bar's first print proxy.
        # Empty next bar means no fill; leave original hard stop/target active.
        n=k+1
        if ar[n,6]<=0:continue
        xp=ar[n,0]
        # Gap through target capped at planned target; gap through stop not capped.
        gg[i]=min(d*(xp/p-1),TG);yy[i]=2;ee[i]=n;aa[i]=ad;ff[i]=fav
    return gg,yy,ee,v,aa,ff
def stats(z,rows):
    z=dict(z);z["early_exit"]=sum(r["reason"]==2 for r in rows);return z
def main():
    data=[];names=[];audit=[];groups={k:[] for k in BLOCKS}
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        for day,a,m in pool.map(read_day,sum(BLOCKS.values(),[])):
            audit.append(m);emit("V622_DAY",m)
            if a is not None:
                groups[next(k for k,v in BLOCKS.items() if day in v)].append(len(data));data.append(a);names.append(day)
    save("coverage",dict(groups=groups,audit=audit))
    if any(len(groups[k])!=len(BLOCKS[k]) for k in BLOCKS):raise RuntimeError("exact baseline archive coverage required")
    ar=np.stack(data);del data
    price=np.stack([features(a)[0] for a in ar]);shape=ar.shape[:2]
    tr=np.zeros(shape,bool);tr[groups["train"],:]=True;ca=np.zeros(shape,bool);ca[groups["calibration"],:]=True
    p=ar[:,:,3];time=np.broadcast_to(np.arange(D)[None,:]*5,shape)
    low=SCENARIOS["v620_hypothetical"];cost=2*low[0]/(low[1]*p)+low[2]+2*low[3]+.0001*900/28800
    elig=(TG-cost)>=2*(ST+cost)
    allattr=[];allobs=[];screens=[];selected=[];economics=[];summaries=[];parity=[]
    periods=["calibration","validation","test","recent_reused"]
    # fixed hypotheses, not fit to subsequent winner/loser labels
    rules=[(sec,typ,th) for sec in CHECKS for typ,thresholds in [(0,[.0005,.001]),(1,[.001,.0015]),(2,[.2,.5])] for th in thresholds]
    for d in [-1,1]:
        side="short" if d==-1 else "long"
        old=tuple(np.stack(x) for x in zip(*(outcomes(a,H,TG,ST,d) for a in ar)))
        g,y,ex,v=old;fit=tr&v;fit[:,1::3]=False;fit[:,2::3]=False
        model=HistGradientBoostingClassifier(max_iter=60,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=8,random_state=620)
        model.fit(price[fit],y[fit]);classes=model.classes_
        pr=model.predict_proba(price.reshape(-1,price.shape[-1])).reshape(*shape,-1)
        mu=np.array([g[fit&(y==k)].mean() for k in classes]);score=pr@mu-cost
        cut=max(0.,float(np.quantile(score[ca&v],.999)))
        base=(score>cut)&elig&(time>=300)&(time<86400-(H+2)*5)
        if d==-1:
            expected={"validation":(-1.5856930626683918,23),"test":(1.3046916135899922,49),"recent_reused":(2.3997913369384616,89)}
            for w,(ret,n) in expected.items():
                z=evaluate(groups[w],ar,np.full(shape,d,np.int8),score,cut,g,y,ex,v&elig,TG,ST,low,COOL)
                parity.append(dict(period=w,actual=z["ret"],n=z["n"],pass_parity=abs(z["ret"]-ret)<1e-6 and z["n"]==n))
            if not all(r["pass_parity"] for r in parity):raise RuntimeError("legacy parity failed")
        del old,g,y,ex,v,pr,fit
        out=tuple(np.stack(x) for x in zip(*(paths(a,d) for a in ar)))
        variants={"baseline":base}
        if d==-1:variants["v621_pullback"]=base&(price[:,:,12]>=.0003309888415969908)
        for variant,mask in variants.items():
            for w in periods:
                z,rows=run(groups[w],ar,d,mask,out,low,names,True)
                attr=[attribute(ar[r["di"]],r,d,low) for r in rows]
                for r in attr:
                    r.update(period=w,side_name=side,variant=variant)
                    allattr.append(r)
                    for ob in observations(ar[r["di"]],r,d):
                        allobs.append(dict(ob,period=w,side=side,variant=variant,day=r["day"],entry_sec=r["entry_sec"]))
                sm=summarize(attr);item=dict(side=side,variant=variant,period=w,baseline=z,attribution=sm)
                summaries.append(item);emit("V622_ATTRIBUTION",item)
            # Cost feasibility based on signal-time price, not future outcomes. Counts are overlapping signals.
            for sn,sc in SCENARIOS.items():
                fee,lot,sp,imp=sc;cc=2*fee/(lot*p)+sp+2*imp+.0001*900/28800
                for w in periods:
                    m=mask[groups[w],:];c=cc[groups[w],:][m]
                    for st in [.002,.003,.004]:
                        for tg in [.0075,.01,.0125,.015,.02]:
                            economics.append(dict(side=side,variant=variant,period=w,scenario=sn,target=tg,stop=st,signals=len(c),feasible=int(np.sum(tg-c>=2*(st+c))),median_cost=float(np.median(c)) if len(c) else None,median_min_target=float(np.median(2*st+3*c)) if len(c) else None))
            # Independent early exit replays with original target and stop, same entry signals.
            for sn in ["v620_hypothetical","standard5_assumed","standard5_observed_spread"]:
                sc=SCENARIOS[sn];local=[]
                z,rows=run(groups["validation"],ar,d,mask,out,sc,names,True)
                local.append(dict(side=side,variant=variant,scenario=sn,rule=None,validation=stats(z,rows)))
                for sec,typ,th in rules:
                    # Skip impossible scenarios rather than force entries.
                    if z["n"]==0:break
                    mod=tuple(np.stack(x) for x in zip(*(overlay(a,d,*(x[di] for x in out),mask[di],sec,typ,th) for di,a in enumerate(ar))))
                    zz,rr=run(groups["validation"],ar,d,mask,mod,sc,names,True)
                    local.append(dict(side=side,variant=variant,scenario=sn,rule=[sec,typ,th],validation=stats(zz,rr)))
                    del mod
                screens.extend(local)
                qualified=[r for r in local if qualify(r["validation"])]
                active=[r for r in local if r["validation"]["n"]>=15]
                pool=qualified or active or local
                leader=max(pool,key=lambda r:r["validation"]["ret"]-.5*r["validation"]["drawdown_closed"] if r["validation"]["n"] else -1e9)
                chosen=[local[0]]
                if leader is not local[0]:chosen.append(leader)
                for r in chosen:
                    mod=out if r["rule"] is None else tuple(np.stack(x) for x in zip(*(overlay(a,d,*(x[di] for x in out),mask[di],*r["rule"]) for di,a in enumerate(ar))))
                    zs={}
                    for w in periods:
                        zz,rr=run(groups[w],ar,d,mask,mod,sc,names,True);zs[w]=stats(zz,rr)
                    weekly=[i for i in groups["recent_reused"] if names[i]>="2026-12-07"]
                    zz,rr=run(weekly,ar,d,mask,mod,sc,names,True,True)
                    result=dict(r,qualifies_validation=qualify(r["validation"]),periods=zs,partial_week=stats(zz,rr))
                    selected.append(result);emit("V622_EXIT_SELECTED",result)
                    if mod is not out:del mod
                emit("V622_EXIT_SCREEN",dict(side=side,variant=variant,scenario=sn,screen=len(local),qualified=len(qualified),leader=leader["rule"]))
            for n,x in [("attribution",allattr),("checkpoints",allobs),("screen",screens),("selected",selected),("economics",economics),("summaries",summaries)]:save(n,x)
        del out
    checkpoint=[]
    for side in ["short","long"]:
        for variant in ["baseline","v621_pullback"]:
            for w in periods:
                for sec in CHECKS:
                    rows=[r for r in allobs if r["side"]==side and r["variant"]==variant and r["period"]==w and r["sec"]==sec]
                    if not rows:continue
                    y=np.array([r["loss"] for r in rows]);metrics={}
                    for k,sign in [("gross",-1),("mae",1),("mfe",-1),("aligned_flow",-1),("arrivals",1)]:
                        x=np.array([r[k] for r in rows]);metrics[k]=dict(auc=float(roc_auc_score(y,x*sign)) if len(np.unique(y))==2 else None,winner_median=float(np.median(x[~y])) if (~y).any() else None,loser_median=float(np.median(x[y])) if y.any() else None)
                    z=dict(side=side,variant=variant,period=w,sec=sec,survivors=len(rows),loss_rate=float(y.mean()),metrics=metrics)
                    checkpoint.append(z);emit("V622_CHECKPOINT",z)
    save("checkpoint_summary",checkpoint);save("parity",parity)
    q=[r for r in selected if r["qualifies_validation"]]
    emit("V622_DONE",dict(attributed=len(allattr),checkpoint_observations=len(allobs),screen=len(screens),selected=len(selected),validation_qualified=sum(qualify(r["validation"]) for r in screens),test_qualified=sum(qualify(r["periods"]["test"]) for r in q),all_three=sum(all(qualify(r["periods"][w]) for w in ["validation","test","recent_reused"]) for r in q),parity=parity,no_orders=True,novel_holdout=False))
if __name__=="__main__":main()
