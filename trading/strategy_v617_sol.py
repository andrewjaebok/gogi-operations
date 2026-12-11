"""V6.17 exceptional movement research. Public candle proxies, research only."""
import concurrent.futures as cf, datetime as dt, json, csv
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, log_loss
from strategy_v616_sol import get_day
from strategy_v615_sol import variable_out, sim_fee
from strategy_v68_intraday import get_month, START, END, D, ext, metrics, emit

HORIZONS=[30,60,120,240,480,720]
LEVELS=[.02,.03,.05,.08,.10]
def clean(v):
    if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [clean(x) for x in v]
    if isinstance(v,np.generic):return clean(v.item())
    if isinstance(v,float) and not np.isfinite(v):return None
    return v
def report(k,v):emit(k,clean(v))
def save(name,rows):
    with open("v617_"+name+".json","w") as f:json.dump(clean(rows),f,allow_nan=False)
def binary(y,p):
    n=len(y)
    if not n:return dict(n=0,rate=None,auc=None,ap=None,brier=None)
    return dict(n=n,rate=float(y.mean()),auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,ap=float(average_precision_score(y,p)) if y.sum()>0 else None,brier=float(brier_score_loss(y,p)))
def model(X,y,tr):
    m=HistGradientBoostingClassifier(max_iter=70,max_leaf_nodes=15,min_samples_leaf=120,l2_regularization=8,random_state=617)
    m.fit(X[tr],y[tr]);return m
def main():
    months=[f"{y:04d}-{m:02d}" for y in range(2023,2027) for m in range(1,13) if "2023-09"<=f"{y:04d}-{m:02d}"<"2026-12"]
    chunks={"SOL":[],"BTC":[]}
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for a,m,ar,e in pool.map(lambda q:get_month(*q),[(a,m) for a in chunks for m in months]):
            if e:raise RuntimeError(str((a,m,e)))
            chunks[a].append(ar)
    data={a:np.concatenate(v) for a,v in chunks.items()};del chunks
    old_end=int(data["SOL"][-1,0])+60;days=[];errors=[]
    # December 1–10 was already inspected in V6.16; it is a reused recent diagnostic.
    for day in [f"2026-12-{i:02d}" for i in range(1,11)]:
        batch={a:get_day(a,day) for a in data}
        if any(e for _,e in batch.values()):errors.append([day,{a:e for a,(_,e) in batch.items()}]);break
        if any(int(ar[0,0])!=int(data[a][-1,0])+60 for a,(ar,_) in batch.items()):errors.append([day,"gap"]);break
        for a,(ar,_) in batch.items():data[a]=np.concatenate([data[a],ar])
        days.append(day)
    raw=data["SOL"];T=raw[:,0].astype(np.int64)
    assert np.all(np.diff(T)==60) and np.array_equal(T,data["BTC"][:,0].astype(np.int64))
    op,hi,lo,c,vol,buy=raw[:,1:].T;bc=data["BTC"][:,4];N=len(T)
    ix=np.flatnonzero((np.arange(N)>=50*1440)&((T//60)%5==0));ts=T[ix];j=ix-1;p=c[j]
    def ret(k,x=c):return x[j]/x[j-k]-1
    def avg(x,k):
        cs=np.r_[0.,np.cumsum(x,dtype=np.float64)];return (cs[ix]-cs[ix-k])/k
    def prior_range(k):
        return ext(hi[::-1].copy(),k,True)[::-1][j],ext(lo[::-1].copy(),k,False)[::-1][j]
    lr=np.diff(np.log(c),prepend=np.log(c[0]));sig=np.sqrt(np.maximum(1e-12,avg(lr*lr,240)-avg(lr,240)**2))
    feat={}
    for k in [5,15,30,60,120,240]:
        u,l=prior_range(k);r=ret(k)
        feat.update({f"return_{k}":r,f"btc_return_{k}":ret(k,bc),f"relative_{k}":r-ret(k,bc),f"range_{k}":(u-l)/p,f"position_{k}":(p-l)/np.maximum(u-l,1e-10),f"flow_{k}":2*avg(buy,k)/np.maximum(avg(vol,k),1e-12)-1,f"volume_ratio_{k}":avg(vol,k)/np.maximum(avg(vol,1440),1e-12),f"normalized_return_{k}":r/(sig*np.sqrt(k))})
    feat["volatility"]=sig;feat["volatility_ratio"]=sig/np.sqrt(np.maximum(1e-12,avg(lr*lr,1440)-avg(lr,1440)**2))
    feat["compression"]=feat["range_60"]/np.maximum(feat["range_240"],1e-10)
    feat["flow_acceleration"]=feat["flow_5"]-feat["flow_60"]
    feat["hour_sin"]=np.sin(2*np.pi*(ts%86400)/86400);feat["hour_cos"]=np.cos(2*np.pi*(ts%86400)/86400)
    X=np.column_stack(list(feat.values())).astype(np.float32);assert np.isfinite(X).all()
    train_end=START+365*D;cal_end=train_end+90*D;val_start=END-455*D;test_start=END-180*D
    windows={"train":(START,train_end),"calibration":(train_end,cal_end),"development":(cal_end,val_start),"validation":(val_start,test_start),"test":(test_start,old_end)}
    if int(T[-1]+60)>old_end:windows["recent_reused"]=(old_end,int(T[-1]+60))
    train0=(ts>=START)&(ts<train_end);volcuts=np.quantile(sig[train0],[.25,.75])
    trend=ret(240)/(sig*np.sqrt(240))
    regimes={"all":np.ones(len(ix),bool),"high_vol":sig>=volcuts[1],"low_vol":sig<=volcuts[0],"uptrend":trend>1,"downtrend":trend<-1,"range":abs(trend)<=1}
    report("V617_DATA",dict(minutes=N,decisions=len(ix),features=len(feat),days=days,errors=errors,windows=windows,price_proxy="Binance USD-M futures",fee_verified=False,no_orders=True))
    discoveries=[];predictions=[];precursors=[];screen=[];selected=[];paths=[]
    # Model all decision bars, not only retrospectively known large moves.
    # Same UTC day entry cutoff, no positions beyond 12h; exclude overlapping boundary labels.
    for h in HORIZONS:
        valid=(ix+h<N)&(ts//86400==(ts+h*60)//86400)
        msk={w:valid&(ts>=a)&(ts+h*60<b) for w,(a,b) in windows.items()}
        tr=msk["train"];ca=msk["calibration"]
        fh=ext(hi,h,True)[ix]/op[ix]-1;fl=1-ext(lo,h,False)[ix]/op[ix]
        # Excursions are not necessarily tradeable and both can occur in one window.
        for level in LEVELS:
            up=fh>=level;down=fl>=level;anymove=up|down
            for w,m in msk.items():
                for rg,rm in regimes.items():
                    z=m&rm;n=int(z.sum())
                    if not n:continue
                    row=dict(h=h,threshold=level,period=w,regime=rg,n=n,up=int((z&up).sum()),down=int((z&down).sum()),both=int((z&up&down).sum()),any=int((z&anymove).sum()),days_with_event=int(len(np.unique(ts[z&anymove]//86400))),eligible_days=int(len(np.unique(ts[z]//86400))))
                    discoveries.append(row)
            # descriptive train-only precursor contrasts, not evidence of causality
            if level in [.03,.05]:
                for side,event in [("up",up&~down),("down",down&~up)]:
                    pos=tr&event;neg=tr&~event
                    if pos.sum()<20 or neg.sum()<20:continue
                    effect=(X[pos].mean(axis=0)-X[neg].mean(axis=0))/np.maximum(X[tr].std(axis=0),1e-8)
                    order=np.argsort(abs(effect))[-8:][::-1]
                    precursors.append(dict(h=h,threshold=level,side=side,train_events=int(pos.sum()),features=[dict(name=list(feat)[i],effect=float(effect[i])) for i in order]))
            if level not in [.02,.03,.05]:continue
            for label,y in [("any",anymove),("up",up),("down",down)]:
                y=y.astype(np.int8)
                if len(np.unique(y[tr]))<2 or min(np.bincount(y[tr]))<30:continue
                mdl=model(X,y,tr);prob=mdl.predict_proba(X)[:,1];threshold=float(np.quantile(prob[ca],.99))
                for w,m in msk.items():
                    if w=="train":continue
                    top=m&(prob>=threshold);row=dict(h=h,threshold=level,label=label,period=w,**binary(y[m],prob[m]),top_n=int(top.sum()),top_precision=float(y[top].mean()) if top.any() else None,base_brier=float(np.mean((y[m]-y[tr].mean())**2)) if m.any() else None)
                    predictions.append(row)
        # Economics: direct barrier outcome models for both sides, including timeout net P&L.
        # Volatility-scaled stop and pre-entry cost proxy; actual entry fee gate checked in replay.
        for stop_mode in ["tight","adaptive"]:
            st=np.full(len(ix),.0075) if stop_mode=="tight" else np.clip(sig*np.sqrt(h),.005,.02)
            for desired in [2.,2.5]:
                fee_proxy=2*.0113/(.1*p)+.002+.0001*h/480
                tg=desired*st+(desired+1)*fee_proxy+.001
                out=variable_out(ix,op,hi,lo,h,tg,st)
                scores=[];probtarget=[];outcome=[]
                for side in [-1,1]:
                    oo=out[:,(side+1)//2];labels=oo[:,3].astype(np.int8)
                    gross=side*(oo[:,1]/op[ix]-1);net=gross-fee_proxy
                    # Train classifier on outcome categories; training class returns estimate timeout economics.
                    if len(np.unique(labels[tr]))<3:
                        scores.append(np.full(len(ix),-1.));probtarget.append(np.zeros(len(ix)));outcome.append(labels);continue
                    mdl=model(X,labels,tr);probs=mdl.predict_proba(X);classes=list(mdl.classes_)
                    class_pay=np.array([net[tr&(labels==k)].mean() for k in classes])
                    score=probs@class_pay
                    scores.append(score);probtarget.append(probs[:,classes.index(1)]);outcome.append(labels)
                    pri=np.array([np.mean(labels[tr]==k) for k in classes])
                    for w,m in msk.items():
                        if w=="train" or not m.any():continue
                        paths.append(dict(h=h,stop_mode=stop_mode,desired=desired,side=side,period=w,n=int(m.sum()),target=float(np.mean(labels[m]==1)),stop=float(np.mean(labels[m]==-1)),timeout=float(np.mean(labels[m]==0)),logloss=float(log_loss(labels[m],probs[m],labels=classes)),baseline=float(log_loss(labels[m],np.tile(pri,(m.sum(),1)),labels=classes))))
                score=np.maximum(scores[0],scores[1]);direction=np.where(scores[1]>=scores[0],1,-1).astype(np.int64);tp=np.where(direction==1,probtarget[1],probtarget[0])
                # Calibration-fixed filters; select configurations using validation only.
                def replay(mask,w,scenario="base"):
                    a,b=windows[w];aa,bb=map(int,np.searchsorted(T,[a,b]));ks=np.flatnonzero(mask&valid&(ts>=a)&(ts+h*60<b));ds=direction[ks]
                    if bb<=aa:return dict(ret=0.,n=0.,payoff=None,pf=None,trades_day=0.,planned_rr_mean=0.)
                    costs={"base":(0.,.0113,.001,.0001),"pct25":(.0025,0.,.001,.0001),"stress":(.004,0.,.003,.0005)}
                    v,z=sim_fee(ks,ds,ix,T,op,out,h,aa,bb,0,100.,.5,*costs[scenario],tg,st,True)
                    d=metrics(v);d.update(dict(zip(["mean_minutes","target_exits","stop_exits","time_exits","rr_rejections","planned_rr_mean"],map(float,z))));return d
                local=[]
                for quant in [.90,.95,.99,.995]:
                    cutoff=max(0.,float(np.quantile(score[ca],quant)))
                    for rg,rm in regimes.items():
                        for side in ["both","long","short"]:
                            sm=np.ones(len(ix),bool) if side=="both" else direction==(1 if side=="long" else -1)
                            mask=rm&sm&(score>cutoff)
                            v=replay(mask,"validation")
                            row=dict(h=h,stop_mode=stop_mode,desired=desired,quantile=quant,regime=rg,side=side,cutoff=cutoff,validation=v)
                            screen.append(row);local.append((row,mask))
                # Include all validation qualifiers, plus one diagnostic leader per barrier family.
                qualify=lambda v:v["n"]>=30 and v["ret"]>0 and (v["payoff"] or 0)>=2
                chosen=[(r,m) for r,m in local if qualify(r["validation"])]
                active=[(r,m) for r,m in local if r["validation"]["n"]>=30]
                if active:
                    lead=max(active,key=lambda x:x[0]["validation"]["ret"]-.5*x[0]["validation"]["dd_proxy"])
                    if not any(r is lead[0] for r,_ in chosen):chosen.append(lead)
                for row,mask in chosen:
                    res=dict(row,qualifies_validation=bool(qualify(row["validation"])),periods={w:replay(mask,w) for w in windows if w not in ["train","calibration"]},stress={w:replay(mask,w,"pct25") for w in windows if w in ["test","recent_reused"]})
                    selected.append(res);report("V617_CANDIDATE",res)
                del out
        report("V617_HORIZON",dict(h=h,discovery_rows=len(discoveries),prediction_rows=len(predictions),screen_rows=len(screen),selected=len(selected)))
        for name,rows in [("discovery",discoveries),("precursors",precursors),("predictions",predictions),("paths",paths),("screen",screen),("selected",selected)]:save(name,rows)
    qualified=[r for r in selected if r["qualifies_validation"]]
    def passes(v):return v["n"]>=30 and v["ret"]>0 and (v["payoff"] or 0)>=2
    report("V617_DONE",dict(screen=len(screen),validation_qualified=len(qualified),test_qualified=sum(passes(r["periods"]["test"]) for r in qualified),all_three_qualified=sum(all(passes(r["periods"][w]) for w in ["development","validation","test"]) for r in qualified),days=days,novel_holdout=False,no_orders=True))
if __name__=="__main__":main()
