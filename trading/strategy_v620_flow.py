"""V6.20 trade-flow research. Public data only, no account access or orders."""
import datetime as dt, json, os, tempfile, urllib.request, zipfile, hashlib, concurrent.futures as cf
import numpy as np
import pandas as pd
from numba import njit
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score, average_precision_score, log_loss
from strategy_v619_sol import clean
D=17280 # five-second bars per UTC day
ROOT="https://data.binance.vision/data/futures/um/daily"
def emit(k,v):print(k+"="+json.dumps(clean(v),allow_nan=False),flush=True)
def save(n,v):
    with open("v620_"+n+".json","w") as f:json.dump(clean(v),f,allow_nan=False)
def dates(start,n):return [(dt.date.fromisoformat(start)+dt.timedelta(days=i)).isoformat() for i in range(n)]
# All periods fixed before downloading. Recent period already used in earlier candle research.
BLOCKS={"train":dates("2026-09-01",21),"calibration":dates("2026-10-01",7),"validation":dates("2026-10-08",14),"test":dates("2026-11-01",14),"recent_reused":dates("2026-12-01",10)}
def download(kind,day):
    base=f"{ROOT}/{kind}/SOLUSDT/SOLUSDT-{kind}-{day}.zip"
    req=urllib.request.Request(base,headers={"User-Agent":"V620-public-research"})
    fd,path=tempfile.mkstemp(suffix=".zip");os.close(fd)
    try:
        sha=hashlib.sha256()
        with urllib.request.urlopen(req,timeout=60) as r,open(path,"wb") as f:
            while True:
                b=r.read(1024*1024)
                if not b:break
                f.write(b);sha.update(b)
        return path,sha.hexdigest()
    except Exception:
        os.unlink(path);raise
def read_day(day):
    # Trade rows in timestamp order. Do not forward-fill missing entire days.
    path=None
    try:
        path,digest=download("aggTrades",day)
        start=int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp())
        count=np.zeros(D);vol=np.zeros(D);buy=np.zeros(D);dollars=np.zeros(D);large=np.zeros(D);trades=np.zeros(D)
        hi=np.full(D,-np.inf);lo=np.full(D,np.inf);op=np.full(D,np.nan);cl=np.full(D,np.nan)
        prev=-1;rows=0
        with zipfile.ZipFile(path) as z,z.open(z.namelist()[0]) as f:
            # Header may be present. Use named positions from documented USD-M schema.
            for chunk in pd.read_csv(f,header=None,usecols=[1,2,3,4,5,6],chunksize=250000,low_memory=False):
                p=pd.to_numeric(chunk[1],errors="coerce").to_numpy(float);q=pd.to_numeric(chunk[2],errors="coerce").to_numpy(float)
                t=pd.to_numeric(chunk[5],errors="coerce").to_numpy(float)
                a=pd.to_numeric(chunk[3],errors="coerce").to_numpy(float);b=pd.to_numeric(chunk[4],errors="coerce").to_numpy(float)
                maker=chunk[6].astype(str).str.lower().to_numpy()
                m=np.isfinite(t)&np.isfinite(p)&np.isfinite(q)&(p>0)&(q>0)&np.isin(maker,["true","false"])
                p,q,t,a,b,maker=p[m],q[m],t[m],a[m],b[m],maker[m]
                if not len(t):continue
                t=np.where(t>=1e14,t/1e6,t/1e3);k=np.floor((t-start)/5).astype(np.int64)
                if np.any(np.diff(t)<0) or t[0]<prev:raise ValueError("nonmonotone trade times")
                prev=t[-1];m=(k>=0)&(k<D)
                k,p,q,a,b,maker=k[m],p[m],q[m],a[m],b[m],maker[m]
                if not len(k):continue
                rows+=len(k);count+=np.bincount(k,minlength=D);vol+=np.bincount(k,weights=q,minlength=D)
                buy+=np.bincount(k,weights=q*(maker=="false"),minlength=D)
                dollars+=np.bincount(k,weights=q*p,minlength=D)
                large+=np.bincount(k,weights=q*(q*p>=10000),minlength=D)
                trades+=np.bincount(k,weights=np.maximum(1,np.nan_to_num(b-a+1,nan=1)),minlength=D)
                np.maximum.at(hi,k,p);np.minimum.at(lo,k,p)
                first=np.r_[True,k[1:]!=k[:-1]];last=np.r_[k[:-1]!=k[1:],True]
                fi=k[first];m=np.isnan(op[fi]);op[fi[m]]=p[first][m];cl[k[last]]=p[last]
        if rows<1000 or np.mean(count>0)<.8:raise ValueError("insufficient coverage")
        # Empty bins carry last price for features only; no entry on an empty bin.
        for i in range(1,D):
            if count[i]==0:op[i]=cl[i-1];cl[i]=cl[i-1];hi[i]=cl[i-1];lo[i]=cl[i-1]
        if count[0]==0:raise ValueError("no initial quote proxy")
        arr=np.column_stack([op,hi,lo,cl,vol,buy,count,trades,dollars,large])
        if not np.isfinite(arr).all():raise ValueError("nonfinite bar")
        return day,arr,dict(day=day,rows=rows,nonempty=int((count>0).sum()),sha256=digest)
    except Exception as e:return day,None,dict(day=day,error=str(e))
    finally:
        if path and os.path.exists(path):os.unlink(path)
def features(ar):
    o,h,l,c,v,b,n,tr,usd,large=ar.T
    out=[];flow=[]
    for k in [1,3,6,12,36,60]:
        lag=np.maximum(0,np.arange(D)-k)
        r=c/c[lag]-1
        def sm(x):
            cs=np.r_[0.,np.cumsum(x)];return cs[np.arange(D)+1]-cs[np.maximum(0,np.arange(D)+1-k)]
        vv=sm(v);nn=sm(n);signed=sm(2*b-v)
        out += [r,sm((h-l)/c)/k,sm(abs(np.diff(np.log(c),prepend=np.log(c[0]))))/k]
        flow += [signed/np.maximum(vv,1e-12),nn/k,sm(tr)/k,vv/np.maximum(nn,1),sm(large)/np.maximum(vv,1e-12),sm(usd)/np.maximum(nn,1),r/(1+abs(signed)),nn/np.maximum(sm(n*0+1),1)]
    return np.column_stack(out).astype(np.float32),np.column_stack(out+flow).astype(np.float32)
@njit
def outcomes(ar,h,tg,st,side):
    # decision at bar i; entry at next nonempty bar open i+1. stop first if both within 5s.
    N=len(ar);gross=np.zeros(N);label=np.zeros(N,np.int8);exitidx=np.zeros(N,np.int64);valid=np.zeros(N,np.bool_)
    for i in range(60,N-h-2):
        j=i+1
        if ar[j,6]<=0:continue
        p=ar[j,0];end=j+h
        if ar[end,6]<=0:continue
        target=p*(1+side*tg);stop=p*(1-side*st)
        ex=ar[end,0];k=end;why=0
        for m in range(j,end):
            if ar[m,6]<=0:continue
            bad=ar[m,2] if side==1 else ar[m,1];good=ar[m,1] if side==1 else ar[m,2]
            if side*(bad-stop)<=0:
                ex=min(ar[m,0],stop) if side==1 else max(ar[m,0],stop);k=m;why=-1;break
            if side*(good-target)>=0:ex=target;k=m;why=1;break
        gross[i]=side*(ex/p-1);label[i]=why;exitidx[i]=k;valid[i]=True
    return gross,label,exitidx,valid
def evaluate(days,ar,side,score,cutoff,gross,labels,ex,valid,tg,st,scenario,cool,capital=1000.,lev=3.):
    fee,lot,spread,impact=scenario
    eq=capital;peak=eq;dd=0.;wins=[];loss=[];totalcost=0.;n=0;longn=shortn=0;target=stop=timeout=0;rrs=[];pnl_l=pnl_s=0.;cost_l=cost_s=0.;rej=0;minimum=0
    for di in days:
        a=ar[di];nexti=0
        for i in np.flatnonzero(valid[di]&(score[di]>cutoff)):
            if i<nexti:continue
            d=int(side[di,i]);p=a[i+1,0];cost=2*fee/(lot*p)+spread+2*impact+.0001*max(1,ex[di,i]-i)*5/28800
            # Charge full horizon funding buffer for entry gate, actual hold proxy for P&L.
            plan=2*fee/(lot*p)+spread+2*impact+.0001*900/28800
            risk=st+plan;reward=tg-plan
            if reward<2*risk:rej+=1;continue
            qty=np.floor(min(eq*.5*lev/p,eq*.005/(p*risk))/lot)*lot
            if qty<lot:minimum+=1;continue
            pnl=qty*p*(gross[di,i]-cost);c=qty*p*cost;totalcost+=c
            eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/peak);n+=1;rrs.append(reward/risk)
            if pnl>0:wins.append(pnl)
            elif pnl<0:loss.append(-pnl)
            if d==1:longn+=1;pnl_l+=pnl;cost_l+=c
            else:shortn+=1;pnl_s+=pnl;cost_s+=c
            target+=labels[di,i]==1;stop+=labels[di,i]==-1;timeout+=labels[di,i]==0
            nexti=int(ex[di,i])+1+cool
    return dict(ret=100*(eq/capital-1),n=n,win_rate=100*len(wins)/n if n else None,payoff=float(np.mean(wins)/np.mean(loss)) if wins and loss else None,pf=sum(wins)/sum(loss) if loss else None,drawdown_closed=100*dd,days=len(days),trades_day=n/len(days) if len(days) else 0,cost=totalcost,long_n=longn,short_n=shortn,long_pnl=pnl_l,short_pnl=pnl_s,long_cost=cost_l,short_cost=cost_s,planned_rr=float(np.mean(rrs)) if rrs else None,target=target,stop=stop,timeout=timeout,rr_rejected=rej,min_rejected=minimum)
def main():
    all_days=sum(BLOCKS.values(),[]);data=[];audit=[];groups={k:[] for k in BLOCKS}
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        for day,a,m in pool.map(read_day,all_days):
            audit.append(m)
            if a is not None:
                groups[next(k for k,v in BLOCKS.items() if day in v)].append(len(data));data.append(a)
            emit("V620_DAY",m)
    save("coverage",dict(blocks=BLOCKS,groups=groups,audit=audit))
    if any(len(groups[w])<max(3,int(len(BLOCKS[w])*.8)) for w in ["train","calibration","validation","test"]):raise RuntimeError("insufficient archive coverage")
    ar=np.stack(data);del data;price=[];flow=[]
    for a in ar:
        p,f=features(a);price.append(p);flow.append(f)
    price=np.stack(price);flow=np.stack(flow);shape=ar.shape[:2]
    tr=np.zeros(shape,bool);tr[groups["train"],:]=True
    cal=np.zeros(shape,bool);cal[groups["calibration"],:]=True
    models=[];screen=[];results=[]
    scenarios={"deci":(.0113,.1,.00036,.00032),"standard5_assumed":(.0113,5.,.00036,.00032),"standard5_stress":(.0113,5.,.00072,.00064),"hypothetical_low":(.00001,.001,.0002,.00005)}
    for h in [12,60,180]: # 1, 5, 15 minutes
        for tg,st in [(.005,.0015),(.0075,.002),(.01,.0025),(.015,.004)]:
            outcome=[tuple(np.stack(x) for x in zip(*(outcomes(a,h,tg,st,d) for a in ar))) for d in [-1,1]]
            for family,X in [("price",price),("flow",flow)]:
                pred=[]
                for di,d in enumerate([-1,1]):
                    g,y,ex,valid=outcome[di];fit=tr&valid
                    # subsample time grid for fit, no overlap across date partitions
                    fit[:,1::3]=False;fit[:,2::3]=False
                    if len(np.unique(y[fit]))<3:pred.append(np.full(shape,-1.));continue
                    model=HistGradientBoostingClassifier(max_iter=60,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=8,random_state=620)
                    model.fit(X[fit],y[fit]);classes=model.classes_;pr=model.predict_proba(X.reshape(-1,X.shape[-1])).reshape(*shape,-1)
                    mu=np.array([g[fit&(y==k)].mean() for k in classes]);pred.append(pr@mu)
                    prior=np.array([np.mean(y[fit]==k) for k in classes])
                    for w,days in groups.items():
                        if w=="train" or not days:continue
                        m=np.zeros(shape,bool);m[days,:]=True;m&=valid
                        yy=y[m];pp=pr[m];z=pp[:,list(classes).index(1)];truth=yy==1
                        models.append(dict(h=h*5,tg=tg,st=st,family=family,side=d,period=w,n=len(yy),target_rate=float(truth.mean()),auc=float(roc_auc_score(truth,z)) if len(np.unique(truth))==2 else None,ap=float(average_precision_score(truth,z)) if truth.any() else None,logloss=float(log_loss(yy,pp,labels=classes)),baseline=float(log_loss(yy,np.tile(prior,(len(yy),1)),labels=classes))))
                    del pr
                for sn,sc in scenarios.items():
                    fee,lot,spread,impact=sc
                    p=ar[:,:,3];cost=2*fee/(lot*p)+spread+2*impact+.0001*900/28800
                    eligible=(tg-cost)>=2*(st+cost)
                    for side_name in ["long","short","combined"]:
                        side=np.ones(shape,np.int8) if side_name=="long" else -np.ones(shape,np.int8) if side_name=="short" else np.where(pred[1]>=pred[0],1,-1).astype(np.int8)
                        score=np.where(side==1,pred[1],pred[0])-cost
                        g,y,ex,v=[np.where(side==1,outcome[1][k],outcome[0][k]) for k in range(4)]
                        valid=v&eligible
                        local=[]
                        for q in [.95,.99,.999]:
                            cut=max(0.,float(np.quantile(score[cal&v],q)))
                            val=evaluate(groups["validation"],ar,side,score,cut,g,y,ex,valid,tg,st,sc,6)
                            r=dict(h=h*5,tg=tg,st=st,family=family,scenario=sn,side=side_name,quantile=q,cutoff=cut,validation=val)
                            screen.append(r);local.append(r)
                        qual=lambda v:v["n"]>=30 and v["ret"]>0 and (v["payoff"] or 0)>=2
                        chosen=[r for r in local if qual(r["validation"])]
                        lead=max(local,key=lambda r:r["validation"]["ret"]-.5*r["validation"]["drawdown_closed"] if r["validation"]["n"] else -1e9)
                        if not any(r is lead for r in chosen):chosen.append(lead)
                        for r in chosen:
                            res=dict(r,qualifies_validation=bool(qual(r["validation"])),periods={w:evaluate(days,ar,side,score,r["cutoff"],g,y,ex,valid,tg,st,sc,6) for w,days in groups.items() if w not in ["train","calibration"]})
                            results.append(res)
                            if res["qualifies_validation"]:emit("V620_QUALIFIED",res)
            emit("V620_PROGRESS",dict(h=h*5,tg=tg,screen=len(screen),details=len(results)))
            for name,x in [("models",models),("screen",screen),("details",results)]:save(name,x)
    q=[r for r in results if r["qualifies_validation"]];passes=lambda v:v["n"]>=30 and v["ret"]>0 and (v["payoff"] or 0)>=2
    emit("V620_DONE",dict(days={w:len(g) for w,g in groups.items()},screen=len(screen),details=len(results),qualified=len(q),test_qualified=sum(passes(r["periods"]["test"]) for r in q),all_three=sum(all(passes(r["periods"][w]) for w in ["validation","test","recent_reused"]) for r in q),no_orders=True,novel_holdout=False))
if __name__=="__main__":main()
