"""V5.5 directional research, spot-price proxy only, no authenticated orders."""
import concurrent.futures as cf, json, numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from strategy_v5_research import fetch,build,START,END,H,D,ASSETS,HORIZONS,hold
def r(x):return round(float(x),5)
def main():
    with cf.ThreadPoolExecutor(max_workers=3) as pool:rows=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    X,Y,T,A=build(rows)
    windows={"train":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,END)}
    tr=(T>=windows["train"][0])&(T+72*H<windows["train"][1])
    preds={}
    for i,h in enumerate(HORIZONS):
        threshold=.02 if h<=12 else .05
        up=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000)).fit(X[tr],Y[tr,i]>=threshold).predict_proba(X)[:,1]
        dn=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000)).fit(X[tr],Y[tr,i]<=-threshold).predict_proba(X)[:,1]
        er=make_pipeline(StandardScaler(),Ridge(alpha=200)).fit(X[tr],Y[tr,i]).predict(X)
        preds[h]=(up,dn,er)
    # Fixed 4h grid; non-overlapping slots by horizon. Price proxy for linear futures.
    # Entries at next open, exit at horizon open or hourly stop/liquidation approximation.
    def replay(w,h,signals,alloc=.5,fee=.009,impact=.001,funding=.0001,random_seed=None):
        a,b=windows[w];out=[];rng=np.random.default_rng(random_seed)
        for asset in ASSETS:
            idx=np.flatnonzero((A==asset)&(T>=a)&(T+h*H<b)&((T-a)%(h*H)==0))
            idx=idx[np.argsort(T[idx])]
            ss=signals[idx].copy()
            if random_seed is not None:rng.shuffle(ss)
            eq=1000.;peak=eq;dd=0.;wins=n=nl=ns=0;grossgain=grossloss=fees=carry=0.;stops=liqs=0
            for k,d in zip(idx,ss):
                d=int(d)
                if not d or eq<=0:continue
                t=int(T[k]);entry=rows[asset][t][0];p0=entry*(1+d*impact)
                notional=eq*alloc;qty=notional/p0;end=t+h*H;exitp=rows[asset][end][0];actual_h=h;reason=""
                for u in range(t,end,H):
                    o,hi,lo,c,v=rows[asset][u]
                    # Conservative adverse intrabar mark; 5% risk stop, gaps at open.
                    adverse=lo if d==1 else hi
                    mark=eq+qty*d*(adverse-p0)-fee*notional-fee*qty*adverse-(notional*funding*(u-t+H)/(8*H) if d==-1 else 0)
                    dd=max(dd,1-max(0,mark)/peak)
                    # Simplified isolated collateral threshold: 1x notional collateral,
                    # maintenance 5% of marked notional, liquidation fill at adverse.
                    if notional+qty*d*(adverse-p0)-fee*notional<=.05*qty*adverse:
                        exitp=adverse;actual_h=(u-t)/H+1;reason="liq";break
                    trigger=p0*(1-.05*d)
                    if (d==1 and lo<=trigger) or (d==-1 and hi>=trigger):
                        exitp=min(o,trigger) if d==1 else max(o,trigger);actual_h=(u-t)/H+1;reason="stop";break
                px=exitp*(1-d*impact)
                cost=fee*(notional+qty*px);f=notional*funding*actual_h/8 if d==-1 else 0.
                pnl=qty*d*(px-p0)-cost-f
                eq=max(0,eq+pnl);peak=max(peak,eq);dd=max(dd,1-eq/peak)
                n+=1;nl+=d==1;ns+=d==-1;wins+=pnl>0;grossgain+=max(0,pnl);grossloss+=max(0,-pnl);fees+=cost;carry+=f;stops+=reason=="stop";liqs+=reason=="liq"
            out.append(dict(ret=(eq/1000-1)*100,dd=dd*100,n=n,wins=wins,long=nl,short=ns,gain=grossgain,loss=grossloss,fees=fees,funding=carry,stops=stops,liqs=liqs))
        s=lambda k:sum(v[k] for v in out)
        return dict(ret=r(s("ret")/3),dd=r(s("dd")/3),n=s("n"),wins=s("wins"),long=s("long"),short=s("short"),pf=r(s("gain")/s("loss")) if s("loss") else None,fees=r(s("fees")/3),funding=r(s("funding")/3),stops=s("stops"),liqs=s("liqs"),assets=[r(v["ret"]) for v in out])
    candidates=[];signals={}
    # Predetermined rules and quantiles, threshold from training only.
    for h,(up,dn,er) in preds.items():
        for q in [.85,.95]:
            u=np.quantile(up[tr],q);d=np.quantile(dn[tr],q)
            long=(up>=u)&(up>dn);short=(dn>=d)&(dn>up)
            for name,s in [("ML long",long.astype(int)),("ML short",-short.astype(int)),("ML long-short",long.astype(int)-short.astype(int)),("bear ML short",-(short&(X[:,17]<0)&(X[:,20]<0)).astype(int))]:
                key=f"{h}/{name}/{q}";signals[key]=(h,s);candidates.append(dict(key=key,h=h,rule=name,q=q,validation=replay("validation",h,s)))
        # Conventional breakdown / relative weakness / expected directional return.
        bear=(X[:,17]<0)&(X[:,20]<0)
        for name,s in [("breakdown",-(bear&(X[:,14]<.01)&(X[:,3]<-.02)).astype(int)),("relative weakness",-(bear&(X[:,18]<-.02)&(X[:,3]<0)).astype(int)),("adaptive",np.where(er>.025,1,np.where(er<-.025,-1,0))),("always short",-np.ones(len(T),dtype=int)),("always long",np.ones(len(T),dtype=int))]:
            key=f"{h}/{name}";signals[key]=(h,s);candidates.append(dict(key=key,h=h,rule=name,validation=replay("validation",h,s)))
    # Select one candidate per family exclusively on validation; require sample and positive returns.
    families=["ML long","ML short","ML long-short","bear ML short","breakdown","relative weakness","adaptive"]
    selected=[]
    for family in families:
        c=[c for c in candidates if c["rule"]==family and c["validation"]["n"]>=15 and c["validation"]["ret"]>0]
        if c:selected.append(max(c,key=lambda x:x["validation"]["ret"]-.25*x["validation"]["dd"]))
    # Diagnostics for best validation candidate in each direction even if not qualifying.
    probes=[]
    for fam in families:
        c=[c for c in candidates if c["rule"]==fam and c["validation"]["n"]>=15]
        if c:probes.append(max(c,key=lambda x:x["validation"]["ret"]-.25*x["validation"]["dd"]))
    print("V55_SELECTION="+json.dumps(dict(candidates=candidates,selected=selected,probes=probes),separators=(",",":")),flush=True)
    for p in probes:
        h,s=signals[p["key"]];res={}
        for w in ["validation","test","rising90","recent90"]:
            base=replay(w,h,s);random=[replay(w,h,s,random_seed=i)["ret"] for i in range(100)]
            res[w]=dict(base=base,random_median=r(np.median(random)),random_pct_beaten=r(np.mean(np.array(random)<base["ret"])*100),lower=replay(w,h,s,fee=.004),zero=replay(w,h,s,fee=0,impact=0,funding=0),stress=replay(w,h,s,fee=.012,impact=.002,funding=.0003))
        print("V55_RESULT="+json.dumps(dict(key=p["key"],qualified=p in selected,results=res,sizing={str(a):replay("test",h,s,alloc=a) for a in [.1,.25,.5,1.]}),separators=(",",":")),flush=True)
    print("V55_BENCH="+json.dumps({w:dict(cash=0,hold=hold(rows,*windows[w],1),half_hold=hold(rows,*windows[w],.5),short72=replay(w,72,-np.ones(len(T),dtype=int)),long72=replay(w,72,np.ones(len(T),dtype=int))) for w in ["validation","test","rising90","recent90"]},separators=(",",":")),flush=True)
if __name__=="__main__":main()
