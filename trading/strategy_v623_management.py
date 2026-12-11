"""V6.23 trade-management intelligence. Public market data, simulation only."""
import concurrent.futures as cf,json
import numpy as np
from numba import njit
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score,mean_absolute_error
from strategy_v620_flow import BLOCKS,D,read_day,features,outcomes,evaluate
from strategy_v621_winloss import H,COOL,SCENARIOS
from strategy_v619_sol import clean
from strategy_v622_failures import overlay as fixed_overlay
CHECKS=np.array([5,15,30,60,90,120,180,300,600],dtype=np.int64)
def emit(k,v):print(k+"="+json.dumps(clean(v),allow_nan=False),flush=True)
def save(n,v):
    with open("v623_"+n+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
@njit
def paths(ar,d,TG,ST):
    # Signal at completed bar, entry at next bar if there is a print.
    # Never reject a signal based on whether a future timeout bar has a print.
    N=len(ar);gross=np.zeros(N);label=np.zeros(N,np.int8);ex=np.zeros(N,np.int64);valid=np.zeros(N,np.bool_);mae=np.zeros(N);mfe=np.zeros(N)
    for i in range(60,N-H-2):
        j=i+1
        if ar[j,6]<=0:continue
        p=ar[j,0];end=j+H
        target=p*(1+d*TG);stop=p*(1-d*ST)
        k=end
        while k<N-1 and ar[k,6]<=0:k+=1
        # If no subsequent print, last close is an indicative mark, not a fill.
        why=0 if ar[k,6]>0 else -2;xp=ar[k,0]
        a=0.;f=0.
        for m in range(j,k):
            if ar[m,6]<=0:continue
            bad=ar[m,2] if d==1 else ar[m,1];good=ar[m,1] if d==1 else ar[m,2]
            a=max(a,-d*(bad/p-1))
            if d*(bad-stop)<=0:
                xp=min(ar[m,0],stop) if d==1 else max(ar[m,0],stop);k=m;why=-1;break
            f=max(f,d*(good/p-1))
            if d*(good-target)>=0:
                xp=target;k=m;why=1;break
        gross[i]=d*(xp/p-1);label[i]=why;ex[i]=k;valid[i]=True;mae[i]=a;mfe[i]=f
    return gross,label,ex,valid,mae,mfe
def run(days,ar,d,mask,out,scenario,daynames,TG,ST,detail=False,week=False):
    fee,lot,spread,impact=scenario;g,y,ex,v,mae,mfe=out
    eq=1000.;peak=eq;dd=0.;rows=[];rej=miss=small=0
    for di in days:
        nexti=0
        for i in np.flatnonzero(mask[di]):
            if i<nexti:continue
            if week and (daynames[di]=="2026-12-07" and i<8*3600//5):continue
            # No future data in signal or budget; next print is simulated execution.
            if not v[di,i]:miss+=1;continue
            p=ar[di,i+1,0];plan=2*fee/(lot*p)+spread+2*impact+.0001*900/28800
            risk=ST+plan;reward=TG-plan
            if reward<2*risk:rej+=1;continue
            qty=np.floor(min(eq*1.5/p,eq*.005/(p*risk))/lot)*lot
            if qty<lot:small+=1;continue
            elapsed=max(1,ex[di,i]-i)*5
            cost=2*fee/(lot*p)+spread+2*impact+.0001*elapsed/28800
            pnl=qty*p*(g[di,i]-cost);eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/peak)
            rows.append(dict(di=int(di),i=int(i),day=daynames[di],entry_sec=int((i+1)*5),exit_sec=int(ex[di,i]*5),side=int(d),pnl=float(pnl),net_fraction=float(g[di,i]-cost),cost=float(qty*p*cost),rr=float(reward/risk),reason=int(y[di,i]),mae=float(mae[di,i]),mfe=float(mfe[di,i]),elapsed=int(elapsed)))
            nexti=int(ex[di,i])+1+COOL
    p=np.array([r["pnl"] for r in rows]);win=p[p>0];loss=-p[p<0];n=len(rows)
    z=dict(ret=100*(eq/1000-1),net=eq-1000,n=n,wins=len(win),losses=len(loss),win_rate=100*len(win)/n if n else None,payoff=float(win.mean()/loss.mean()) if len(win) and len(loss) else None,pf=float(win.sum()/loss.sum()) if len(loss) else None,drawdown_closed=100*dd,days=len(days),trades_day=n/len(days) if days else 0.,cost=sum(r["cost"] for r in rows),planned_rr=float(np.mean([r["rr"] for r in rows])) if n else None,rr_rejected=rej,unfilled=miss,min_rejected=small,target=sum(r["reason"]==1 for r in rows),stop=sum(r["reason"]==-1 for r in rows),timeout=sum(r["reason"]==0 for r in rows),unresolved=sum(r["reason"]==-2 for r in rows))
    return z,rows if detail else []
def qualify(z):return z["n"]>=30 and z["ret"]>0 and (z["payoff"] or 0)>=2 and z["trades_day"]>=1 and z["unresolved"]==0

@njit
def states(a,d,ix,g,ex,v,TG,ST):
    # Training labels are separate from features. Decision after completed bar,
    # early exit next bar first print if present; no future input in state features.
    X=np.zeros((len(ix)*len(CHECKS),14),np.float32)
    Y=np.zeros((len(X),5),np.float64);keys=np.zeros((len(X),2),np.int64);n=0
    for i in ix:
        if not v[i]:continue
        j=i+1;p=a[j,0];ad=0.;fav=0.;vol=0.;buy=0.;arr=0.;last=j-1
        for sec in CHECKS:
            k=j+sec//5-1
            if k>=ex[i]:break
            for m in range(last+1,k+1):
                bad=a[m,2] if d==1 else a[m,1];good=a[m,1] if d==1 else a[m,2]
                ad=max(ad,-d*(bad/p-1));fav=max(fav,d*(good/p-1));vol+=a[m,4];buy+=a[m,5];arr+=a[m,6]
            last=k
            cur=d*(a[k,3]/p-1);l=max(j,k-2);rv=0.;rb=0.
            for m in range(l,k+1):rv+=a[m,4];rb+=a[m,5]
            recent=d*(a[k,3]/a[max(i,k-3),3]-1)
            X[n]=np.array([cur,ad,fav,fav-cur,sec/900.,d*(2*buy-vol)/max(vol,1e-12),d*(2*rb-rv)/max(rv,1e-12),np.log1p(arr/(k-j+1)),recent,d*(a[i,3]/a[i-36,3]-1),d*(a[i,3]/a[i-60,3]-1),TG,ST,(k*5%86400)/86400],dtype=np.float32)
            # Next bar may be empty. Keep state for inference, mark label unavailable.
            fill=a[k+1,6]>0
            immediate=min(d*(a[k+1,0]/p-1),TG)
            Y[n,0]=g[i]-immediate-.0001*max(0,ex[i]-k-1)*5/28800
            Y[n,1]=g[i];Y[n,2]=immediate;Y[n,3]=1.0 if fill else 0.0;Y[n,4]=p
            keys[n,0]=i;keys[n,1]=k+1;n+=1
    return X[:n],Y[:n],keys[:n]
def fit_manager(ar,d,out,train,TG,ST):
    xx=[];yy=[]
    # Sample every minute from earlier training dates, not retrospective winners.
    # Candidate-entry state distribution differs from broad training sample.
    for di in train:
        x,y,k=states(ar[di],d,np.arange(60,D-H-2,12,dtype=np.int64),out[0][di],out[2][di],out[3][di],TG,ST)
        m=y[:,3]>0;xx.append(x[m]);yy.append(y[m])
    X=np.concatenate(xx);Y=np.concatenate(yy)
    reg=HistGradientBoostingRegressor(max_iter=65,max_leaf_nodes=15,min_samples_leaf=150,l2_regularization=12,random_state=623)
    reg.fit(X,Y[:,0]);models={}
    # Favorable-to-loss and adverse-to-win conditional models, with cost benchmark.
    low=SCENARIOS["v620_hypothetical"];c=2*low[0]/(low[1]*Y[:,4])+low[2]+2*low[3]+.0001*900/28800
    for name,m,label in [("reverse",X[:,0]>c,Y[:,1]<c),("recover",X[:,0]<0,Y[:,1]>c)]:
        if m.sum()>=100 and len(np.unique(label[m]))==2:
            clf=HistGradientBoostingClassifier(max_iter=55,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=10,random_state=623)
            clf.fit(X[m],label[m]);models[name]=clf
    emit("V623_TRAIN",dict(side=int(d),target=TG,stop=ST,states=len(X),reversal_model="reverse" in models,recovery_model="recover" in models))
    return reg,models
def cache_states(ar,d,out,mask,reg,models,TG,ST):
    cache={}
    for di in range(len(ar)):
        x,y,k=states(ar[di],d,np.flatnonzero(mask[di]),out[0][di],out[2][di],out[3][di],TG,ST)
        if len(x):
            pred=reg.predict(x)
            rev=models["reverse"].predict_proba(x)[:,1] if "reverse" in models else np.zeros(len(x))
            rec=models["recover"].predict_proba(x)[:,1] if "recover" in models else np.ones(len(x))
        else:pred=rev=rec=np.zeros(0)
        cache[di]=(x,y,k,pred,rev,rec)
    return cache
def diagnostic(cache,days,sc):
    X=np.concatenate([cache[i][0] for i in days]);Y=np.concatenate([cache[i][1] for i in days]);pred=np.concatenate([cache[i][3] for i in days]);rev=np.concatenate([cache[i][4] for i in days]);rec=np.concatenate([cache[i][5] for i in days])
    fill=Y[:,3]>0;fee,lot,sp,imp=sc;c=2*fee/(lot*Y[:,4])+sp+2*imp+.0001*900/28800
    def auc(m,y,p):return float(roc_auc_score(y[m],p[m])) if m.sum() and len(np.unique(y[m]))==2 else None
    a=fill&(X[:,0]>c);b=fill&(X[:,0]<0)
    return dict(states=len(X),label_available=int(fill.sum()),hold_advantage_mae=float(mean_absolute_error(Y[fill,0],pred[fill])) if fill.any() else None,zero_baseline_mae=float(np.mean(abs(Y[fill,0]))) if fill.any() else None,exit_better_auc=auc(fill,Y[:,0]<0,-pred),favorable_states=int(a.sum()),favorable_to_loss_rate=float(np.mean(Y[a,1]<c[a])) if a.any() else None,reversal_auc=auc(a,Y[:,1]<c,rev),adverse_states=int(b.sum()),adverse_to_win_rate=float(np.mean(Y[b,1]>c[b])) if b.any() else None,recovery_auc=auc(b,Y[:,1]>c,rec))
def modify(out,ar,cache,d,sc,TG,rule):
    # Full replay receives the earliest valid trigger; no labels used for decision.
    g,y,ex,v,mae,mfe=out;gg=g.copy();yy=y.copy();ee=ex.copy();aa=mae.copy();ff=mfe.copy()
    mode,margin=rule;fee,lot,sp,imp=sc
    for di,(x,labels,k,pred,rev,rec) in cache.items():
        if not len(x):continue
        i=k[:,0];n=k[:,1]
        c=2*fee/(lot*ar[di,i+1,0])+sp+2*imp+.0001*900/28800
        if mode=="value":trigger=pred < -margin
        elif mode=="protect":trigger=(x[:,2]>c+.0005)&(x[:,3]>=margin)&(pred<0)
        elif mode=="reversal":trigger=(x[:,0]>c)&(rev>=margin)&(pred<0)
        elif mode=="failure":trigger=(x[:,0]<0)&(rec<=margin)&(pred<-.00025)
        elif mode=="trail_control":trigger=(x[:,2]>c+.001)&(x[:,3]>=margin)
        else:raise ValueError(mode)
        # Check actual next print only at execution, not signal selection.
        valid=trigger&(ar[di,n,6]>0)
        ids=np.flatnonzero(valid)
        if not len(ids):continue
        _,first=np.unique(i[ids],return_index=True);z=ids[first];ii=i[z];nn=n[z]
        gg[di,ii]=np.minimum(d*(ar[di,nn,0]/ar[di,ii+1,0]-1),TG);yy[di,ii]=2;ee[di,ii]=nn;aa[di,ii]=x[z,1];ff[di,ii]=x[z,2]
    return gg,yy,ee,v,aa,ff
def compare(z,rows,out,ar,d,sc):
    fee,lot,sp,imp=sc;early=[r for r in rows if r["reason"]==2];saved=lost=flips=rescued=0;delta=0.
    for r in early:
        di=r["di"];i=r["i"];p=ar[di,i+1,0];elapsed=max(1,out[2][di,i]-i)*5
        orig=out[0][di,i]-2*fee/(lot*p)-sp-2*imp-.0001*elapsed/28800
        actual=r["net_fraction"];delta+=actual-orig
        saved+=actual>orig;lost+=actual<orig;flips+=orig>0 and actual<=0;rescued+=orig<0 and actual>=0
    return dict(z,early_exit=len(early),improved_vs_same_entry_hold=saved,worsened_vs_same_entry_hold=lost,baseline_winners_turned_nonpositive=flips,baseline_losers_rescued=rescued,early_exit_net_fraction_delta_sum=delta)
def main():
    data=[];names=[];audit=[];groups={k:[] for k in BLOCKS}
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        for day,a,m in pool.map(read_day,sum(BLOCKS.values(),[])):
            audit.append(m);emit("V623_DAY",m)
            if a is not None:
                groups[next(k for k,v in BLOCKS.items() if day in v)].append(len(data));data.append(a);names.append(day)
    save("coverage",dict(audit=audit,groups=groups))
    if any(len(groups[k])!=len(BLOCKS[k]) for k in BLOCKS):raise RuntimeError("exact coverage required")
    ar=np.stack(data);del data;price=np.stack([features(a)[0] for a in ar]);shape=ar.shape[:2]
    tr=np.zeros(shape,bool);tr[groups["train"],:]=True;ca=np.zeros(shape,bool);ca[groups["calibration"],:]=True
    p=ar[:,:,3];time=np.broadcast_to(np.arange(D)[None,:]*5,shape);low=SCENARIOS["v620_hypothetical"];cost=2*low[0]/(low[1]*p)+low[2]+2*low[3]+.0001*900/28800;elig=(.0075-cost)>=2*(.002+cost)
    screens=[];selected=[];diagnostics=[];parity=[]
    periods=["calibration","validation","test","recent_reused"]
    policies=[("value",0.),("value",.00025),("value",.0005),("protect",.0005),("protect",.001),("reversal",.6),("reversal",.75),("failure",.25),("failure",.4),("trail_control",.001),("trail_control",.002)]
    for d in [-1,1]:
        side="short" if d==-1 else "long"
        g,y,ex,v=[np.stack(x) for x in zip(*(outcomes(a,H,.0075,.002,d) for a in ar))]
        fit=tr&v;fit[:,1::3]=False;fit[:,2::3]=False
        model=HistGradientBoostingClassifier(max_iter=60,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=8,random_state=620)
        model.fit(price[fit],y[fit]);classes=model.classes_;pr=model.predict_proba(price.reshape(-1,price.shape[-1])).reshape(*shape,-1)
        mu=np.array([g[fit&(y==k)].mean() for k in classes]);score=pr@mu-cost;cut=max(0.,float(np.quantile(score[ca&v],.999)))
        if d==-1:
            for w,ret,n in [("validation",-1.5856930626683918,23),("test",1.3046916135899922,49),("recent_reused",2.3997913369384616,89)]:
                z=evaluate(groups[w],ar,np.full(shape,d,np.int8),score,cut,g,y,ex,v&elig,.0075,.002,low,COOL)
                parity.append(dict(period=w,n=z["n"],ret=z["ret"],passed=abs(z["ret"]-ret)<1e-6 and z["n"]==n))
            if not all(r["passed"] for r in parity):raise RuntimeError("entry parity failed")
        del g,y,ex,v,fit,pr
        base=(score>cut)&elig&(time>=300)&(time<86400-(H+2)*5)
        pull=base&(price[:,:,12]>=.0003309888415969908)
        for TG,ST in [(.0075,.002),(.01,.002),(.0125,.003)]:
            out=tuple(np.stack(x) for x in zip(*(paths(a,d,TG,ST) for a in ar)))
            reg,models=fit_manager(ar,d,out,groups["train"],TG,ST)
            variants={"baseline":base}
            if d==-1:variants["v621_pullback"]=pull
            for variant,mask in variants.items():
                cache=cache_states(ar,d,out,mask,reg,models,TG,ST)
                for w in periods:
                    diag=dict(side=side,variant=variant,target=TG,stop=ST,period=w,**diagnostic(cache,groups[w],low));diagnostics.append(diag);emit("V623_DIAGNOSTIC",diag)
                for sn in ["v620_hypothetical","standard5_assumed","standard5_observed_spread","standard5_stress","deci_assumed"]:
                    sc=SCENARIOS[sn]
                    def replay(w,mod):
                        z,rows=run(groups[w],ar,d,mask,mod,sc,names,TG,ST,True);return compare(z,rows,out,ar,d,sc)
                    baseline=replay("validation",out);local=[dict(rule=None,validation=baseline)]
                    if baseline["n"]:
                        # Fixed V6.22 benchmark only for original barriers.
                        if TG==.0075 and ST==.002:
                            fixed=(60,0,.0005) if variant=="v621_pullback" else (60,1,.001) if d==-1 else (90,1,.001)
                            mod=tuple(np.stack(x) for x in zip(*(fixed_overlay(a,d,*(x[di] for x in out),mask[di],*fixed) for di,a in enumerate(ar))))
                            local.append(dict(rule=["v622_fixed",*fixed],validation=replay("validation",mod)));del mod
                        for rule in policies:
                            mod=modify(out,ar,cache,d,sc,TG,rule)
                            local.append(dict(rule=list(rule),validation=replay("validation",mod)));del mod
                    common=dict(side=side,variant=variant,target=TG,stop=ST,scenario=sn)
                    screens.extend(dict(common,**r) for r in local)
                    # Select using October validation only; test and December never tune.
                    ai=[r for r in local if r["rule"] and r["rule"][0] in ["value","protect","reversal","failure"]]
                    q=[r for r in ai if qualify(r["validation"])]
                    active=[r for r in ai if r["validation"]["n"]>=15]
                    pool=q or active or ai
                    lead=max(pool,key=lambda r:r["validation"]["ret"]-.5*r["validation"]["drawdown_closed"]) if pool else None
                    chosen=[local[0]]+[r for r in local if r["rule"] and r["rule"][0] in ["v622_fixed","trail_control"]]
                    if lead is not None:chosen.append(lead)
                    for r in chosen:
                        rule=r["rule"]
                        if rule is None:mod=out
                        elif rule[0]=="v622_fixed":mod=tuple(np.stack(x) for x in zip(*(fixed_overlay(a,d,*(x[di] for x in out),mask[di],*rule[1:]) for di,a in enumerate(ar))))
                        else:mod=modify(out,ar,cache,d,sc,TG,rule)
                        ps={w:replay(w,mod) for w in periods}
                        week=[i for i in groups["recent_reused"] if names[i]>="2026-12-07"]
                        z,rows=run(week,ar,d,mask,mod,sc,names,TG,ST,True,True)
                        item=dict(common,**r,qualifies_validation=qualify(r["validation"]),periods=ps,partial_week=compare(z,rows,out,ar,d,sc))
                        selected.append(item)
                        if r is lead or rule is None:emit("V623_SELECTED",item)
                        if mod is not out:del mod
                    emit("V623_SCREEN",dict(common,screen=len(local),qualified=sum(qualify(r["validation"]) for r in local),ai_selected=lead["rule"] if lead else None))
                for n,val in [("screen",screens),("selected",selected),("diagnostics",diagnostics),("parity",parity)]:save(n,val)
                del cache
            del out,reg,models
    q=[r for r in selected if r["qualifies_validation"]]
    emit("V623_DONE",dict(screen=len(screens),selected=len(selected),validation_qualified=sum(qualify(r["validation"]) for r in screens),test_qualified=sum(qualify(r["periods"]["test"]) for r in q),all_three=sum(all(qualify(r["periods"][w]) for w in ["validation","test","recent_reused"]) for r in q),parity=parity,no_orders=True,novel_holdout=False))
if __name__=="__main__":main()
