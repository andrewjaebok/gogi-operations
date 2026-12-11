"""V6.21 frozen leader reproduction and pre-entry win/loss attribution. No orders."""
import datetime as dt, concurrent.futures as cf, json
import numpy as np
from numba import njit
from sklearn.ensemble import HistGradientBoostingClassifier
from strategy_v620_flow import BLOCKS,D,read_day,features,outcomes,evaluate
from strategy_v619_sol import clean
TG=.0075;ST=.002;H=180;COOL=6
SCENARIOS={
 "v620_hypothetical":(.00001,.001,.0002,.00005),
 "standard5_assumed":(.0113,5.,.00036,.00032),
 "standard5_observed_spread":(.0113,5.,.000535,.00032),
 "standard5_stress":(.0113,5.,.00072,.00064),
 "deci_assumed":(.0113,.1,.000535,.00032)}
def emit(k,v):print(k+"="+json.dumps(clean(v),allow_nan=False),flush=True)
def save(n,v):
    with open("v621_"+n+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
@njit
def paths(ar,d):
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
def run(days,ar,d,mask,out,scenario,daynames,detail=False,week=False):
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
def main():
    data=[];daynames=[];audit=[];groups={k:[] for k in BLOCKS}
    all_days=sum(BLOCKS.values(),[])
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        for day,a,m in pool.map(read_day,all_days):
            audit.append(m);emit("V621_DAY",m)
            if a is not None:
                groups[next(k for k,v in BLOCKS.items() if day in v)].append(len(data));data.append(a);daynames.append(day)
    save("coverage",dict(audit=audit,groups=groups))
    if any(len(groups[k])!=len(BLOCKS[k]) for k in BLOCKS):raise RuntimeError("exact baseline coverage required")
    ar=np.stack(data);del data
    xs=[features(a) for a in ar];price=np.stack([x[0] for x in xs]);flow=np.stack([x[1] for x in xs]);del xs
    shape=ar.shape[:2];tr=np.zeros(shape,bool);tr[groups["train"],:]=True;ca=np.zeros(shape,bool);ca[groups["calibration"],:]=True
    p=ar[:,:,3];time=np.broadcast_to(np.arange(D)[None,:]*5,shape)
    # All diagnostic features are completed-bar values, not outcomes.
    fs={"return_5s":price[:,:,0],"return_15s":price[:,:,3],"return_30s":price[:,:,6],"return_60s":price[:,:,9],"return_180s":price[:,:,12],"return_300s":price[:,:,15],"range_60s":price[:,:,10],"range_300s":price[:,:,16],"volatility_60s":price[:,:,11],"volatility_300s":price[:,:,17],"aggressor_15s":flow[:,:,18+7],"aggressor_60s":flow[:,:,18+21],"aggressor_300s":flow[:,:,18+35],"arrival_60s":flow[:,:,18+22],"average_size_60s":flow[:,:,18+24],"large_share_60s":flow[:,:,18+25],"hour_utc":time/3600}
    screens=[];selected=[];diagnostics=[];tradefile=[];parity=[]
    for d in [-1,1]:
        side="short" if d==-1 else "long"
        old=tuple(np.stack(x) for x in zip(*(outcomes(a,H,TG,ST,d) for a in ar)))
        g,y,ex,v=old;fit=tr&v;fit[:,1::3]=False;fit[:,2::3]=False
        model=HistGradientBoostingClassifier(max_iter=60,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=8,random_state=620)
        model.fit(price[fit],y[fit]);classes=model.classes_
        pr=model.predict_proba(price.reshape(-1,price.shape[-1])).reshape(*shape,-1)
        mu=np.array([g[fit&(y==k)].mean() for k in classes]);pred=pr@mu
        low=SCENARIOS["v620_hypothetical"];cost=2*low[0]/(low[1]*p)+low[2]+2*low[3]+.0001*900/28800
        score=pred-cost;cut=max(0.,float(np.quantile(score[ca&v],.999)))
        elig=(TG-cost)>=2*(ST+cost)
        legacy={w:evaluate(days,ar,np.full(shape,d,np.int8),score,cut,g,y,ex,v&elig,TG,ST,low,COOL) for w,days in groups.items() if w not in ["train","calibration"]}
        if d==-1:
            expected={"validation":(-1.5856930626683918,23),"test":(1.3046916135899922,49),"recent_reused":(2.3997913369384616,89)}
            for w,(r,n) in expected.items():
                parity.append(dict(period=w,expected_ret=r,actual_ret=legacy[w]["ret"],expected_n=n,actual_n=legacy[w]["n"],pass_parity=abs(r-legacy[w]["ret"])<.000001 and n==legacy[w]["n"]))
        emit("V621_LEGACY",dict(side=side,cutoff=cut,periods=legacy,parity=parity))
        save("parity",parity)
        if d==-1 and not all(x["pass_parity"] for x in parity):raise RuntimeError("V6.20 leader not reproduced")
        out=tuple(np.stack(x) for x in zip(*(paths(a,d) for a in ar)))
        del old,g,y,ex,v,fit
        # Preserve the old signal threshold, but do not filter using future timeout liquidity.
        base=(score>cut)&elig&(time>=300)&(time<86400-(H+2)*5)
        localfs=dict(fs,expected_net=score,target_probability=pr[:,:,list(classes).index(1)],stop_probability=pr[:,:,list(classes).index(-1)])
        del pr
        baseperiod={}
        for w,days in groups.items():
            if w=="train":continue
            z,rows=run(days,ar,d,base,out,low,daynames,True);baseperiod[w]=z
            for r in rows:
                vals={k:float(a[r["di"],r["i"]]) for k,a in localfs.items()}
                tradefile.append(dict(r,period=w,side_name=side,features=vals,variant="baseline"))
            wins=[r for r in rows if r["pnl"]>0];loss=[r for r in rows if r["pnl"]<0]
            for k,a in localfs.items():
                x=[a[r["di"],r["i"]] for r in wins];y=[a[r["di"],r["i"]] for r in loss]
                diagnostics.append(dict(side=side,period=w,feature=k,wins=len(x),losses=len(y),winner_median=float(np.median(x)) if x else None,loser_median=float(np.median(y)) if y else None))
        emit("V621_BASELINE",dict(side=side,periods=baseperiod))
        # Thresholds from calibration signals only, not winners in test.
        cm=ca&base
        rules=[("baseline",None)]
        bounds={}
        if cm.sum()>=10:
            for k,a in localfs.items():
                if k=="hour_utc":continue
                lo,mid,hi=np.quantile(a[cm],[.25,.5,.75]);bounds[k]=[float(lo),float(mid),float(hi)]
                for q,t in [("q25",lo),("q50",mid),("q75",hi)]:
                    rules += [(k+"_ge_"+q,(k,">=",float(t))),(k+"_le_"+q,(k,"<=",float(t)))]
        for start in [0,6,12,18]:rules.append(("UTC_"+str(start)+"_"+str(start+6),("hour_utc","window",start)))
        # Small predeclared paired hypothesis: flow aligned with direction + range filter.
        if "aggressor_60s" in bounds and "range_60s" in bounds:
            a=("aggressor_60s",">=" if d==1 else "<=",bounds["aggressor_60s"][1])
            for op,t in [(">=",bounds["range_60s"][1]),("<=",bounds["range_60s"][1])]:rules.append(("aligned_flow_range_"+op,(a,("range_60s",op,t))))
        def apply(rule):
            if rule is None:return base
            if isinstance(rule[0],tuple):return apply(rule[0])&apply(rule[1])
            k,op,t=rule;a=localfs[k]
            return base&((a>=t) if op==">=" else (a<=t) if op=="<=" else ((a>=t)&(a<t+6)))
        for sn,sc in SCENARIOS.items():
            local=[]
            for name,rule in rules:
                mask=apply(rule)
                z,_=run(groups["validation"],ar,d,mask,out,sc,daynames)
                r=dict(side=side,scenario=sn,rule=name,definition=rule,validation=z)
                screens.append(r);local.append(r)
            q=[r for r in local if qualify(r["validation"])]
            # Freeze at most one qualifying leader per side/cost scenario and a diagnostic leader.
            active=[r for r in local if r["validation"]["n"]>=15]
            pool=q or active or local
            lead=max(pool,key=lambda r:r["validation"]["ret"]-.5*r["validation"]["drawdown_closed"] if r["validation"]["n"] else -1e9)
            candidates=[local[0]]
            if lead is not local[0]:candidates.append(lead)
            for r in candidates:
                mask=apply(r["definition"])
                periods={}
                for w,days in groups.items():
                    if w=="train":continue
                    z,rows=run(days,ar,d,mask,out,sc,daynames,True)
                    periods[w]=z
                    if r is lead:
                        for x in rows:tradefile.append(dict(x,period=w,side_name=side,variant=sn+":"+r["rule"]))
                weekdays=[i for i in groups["recent_reused"] if daynames[i]>="2026-12-07"]
                weekly,_=run(weekdays,ar,d,mask,out,sc,daynames,week=True)
                item=dict(r,validation_qualifies=qualify(r["validation"]),periods=periods,partial_week=weekly)
                selected.append(item);emit("V621_SELECTED",item)
            emit("V621_FILTER_SCREEN",dict(side=side,scenario=sn,rules=len(local),qualified=len(q),baseline=local[0]["validation"],selected_rule=lead["rule"]))
        for name,val in [("screen",screens),("selected",selected),("diagnostics",diagnostics),("trades",tradefile)]:save(name,val)
    emit("V621_DONE",dict(screen=len(screens),selected=len(selected),validation_qualified=sum(qualify(r["validation"]) for r in screens),selected_test_qualified=sum(r["validation_qualifies"] and qualify(r["periods"]["test"]) for r in selected),all_three=sum(r["validation_qualifies"] and qualify(r["periods"]["test"]) and qualify(r["periods"]["recent_reused"]) for r in selected),parity=parity,no_orders=True,novel_holdout=False))
if __name__=="__main__":main()
