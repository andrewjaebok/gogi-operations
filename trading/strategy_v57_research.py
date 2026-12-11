"""V5.7 A-F: historical spot proxies only; no authenticated trading."""
import concurrent.futures as cf,datetime as dt,json,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score,brier_score_loss
from strategy_v4_research import END,START,H,D,ASSETS,iso
from historical_research import get
OLD=END-5*365*D; WARM=OLD-100*D; STEP=4*H
def r(x):return round(float(x),5)
def emit(k,x):print(k+"="+json.dumps(x,default=lambda v:v.item() if isinstance(v,np.generic) else str(v),separators=(",",":")),flush=True)
def fetch(a):
    def one(ab):
        l,u=ab
        return get(f"https://api.exchange.coinbase.com/products/{a}-USD/candles?granularity=3600&start={iso(l)}&end={iso(u)}")
    raw={}
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        for rr in pool.map(one,[(t,min(t+280*H,END)) for t in range(WARM,END,280*H)]):
            for t,l,h,o,c,v in rr:
                if WARM<=int(t)<END:raw[int(t)]=[o,h,l,c,v]
    # Missing candles fail closed; no invented prices.
    if len(raw)!=(END-WARM)//H:raise ValueError(f"{a}: missing {((END-WARM)//H)-len(raw)} hours")
    return np.array([raw[t] for t in range(WARM,END,H)],float)
def main():
    with cf.ThreadPoolExecutor(max_workers=3) as pool: data=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    times=np.arange(OLD,END,STEP); ii=((times-WARM)//H).astype(int);N=len(times);M=len(ASSETS)
    raw=np.stack([data[a] for a in ASSETS],axis=1)
    o,hi,lo,c,v=raw.transpose(2,0,1);j=ii-1
    def ret(k):return c[j]/c[j-k]-1
    def rollmean(x,k):
        cs=np.vstack([np.zeros((1,M)),np.cumsum(x,axis=0)])
        return (cs[j+1]-cs[j+1-k])/k
    lr=np.diff(np.log(c),axis=0,prepend=np.log(c[:1]))
    vol=np.sqrt(np.maximum(0,rollmean(lr**2,72)-rollmean(lr,72)**2))
    m20=c[j]/rollmean(c,480)-1;m50=c[j]/rollmean(c,1200)-1
    btc=ret(72)[:,0,None]+np.zeros((N,M))
    bull=(m20>0)&(m50>0)&(btc>0);bear=(m20<0)&(m50<0)&(btc<0)
    features=np.stack([ret(4),ret(12),ret(24),ret(72),ret(168),m20,m50,btc,vol,ret(72)-btc,rollmean(v,24)/np.maximum(rollmean(v,168),1e-9),np.broadcast_to(np.arange(M)[None,:],(N,M))],axis=2)
    # Daily future directional labels and adverse 12h barrier labels, with strict purge.
    safe=np.minimum(ii+168,len(o)-1);future=o[safe]/o[ii]-1
    ups=np.max(np.stack([hi[np.minimum(ii+k,len(o)-1)] for k in range(12)]),axis=0)/o[ii]-1
    dns=1-np.min(np.stack([lo[np.minimum(ii+k,len(o)-1)] for k in range(12)]),axis=0)/o[ii]
    windows={"older_holdout":(OLD+365*D,START),"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,END)}
    # 180-day chronological folds with one year minimum preceding history.
    for a in range(OLD+365*D,END-180*D,180*D):
        if a+180*D<=END:windows["fold_"+iso(a)[:10]]=(a,a+180*D)
    def bounds(w):
        a,b=windows[w];return int((a-OLD)//STEP),int((b-OLD)//STEP)
    def train(w):
        a,b=windows[w];m=times+168*H<a
        xx=features[m].reshape(-1,features.shape[-1]);xx2=features.reshape(-1,features.shape[-1])
        out=[]
        for y in [future>=.03,future<=-.03,ups>=.05,dns>=.05]:
            yy=y[m].ravel()
            if len(np.unique(yy))<2:pr=np.full(N*M,yy.mean())
            else:pr=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000)).fit(xx,yy).predict_proba(xx2)[:,1]
            out.append(pr.reshape(N,M))
        return out
    models={w:train(w) for w in windows}
    met={}
    for w in ["older_holdout","development","validation","test","rising90","recent90"]:
        a,b=bounds(w);b-=42;met[w]={}
        for name,y,p in zip(["up7","down7","adverse_short12","adverse_long12"],[future>=.03,future<=-.03,ups>=.05,dns>=.05],models[w]):
            z=y[a:b].ravel();pr=p[a:b].ravel()
            met[w][name]={"auc":r(roc_auc_score(z,pr)) if len(np.unique(z))>1 else None,"brier":r(brier_score_loss(z,pr)),"n":len(z)}
    emit("V57_C",met)
    # A/B: fixed slots replicate V5.6 stop and cost assumptions; 42 offsets.
    def trade_outcome(h,side,stop):
        valid=ii+h<len(o);idx=ii[valid];ent=o[idx];px=o[idx+h].copy();age=np.full(px.shape,h,dtype=float);live=np.ones(px.shape,bool);adv=np.zeros(px.shape)
        for k in range(h):
            op=o[idx+k];bad=hi[idx+k] if side==-1 else lo[idx+k];trigger=ent*(1-side*stop)
            adv=np.where(live,np.maximum(adv,-side*(bad/ent-1)),adv)
            hit=live&((bad>=trigger) if side==-1 else (bad<=trigger))
            px[hit]=(np.maximum(op,trigger) if side==-1 else np.minimum(op,trigger))[hit];age[hit]=k+1;live[hit]=False
        ratio=np.full((N,M),np.nan);dur=ratio.copy();ad=ratio.copy();ratio[valid]=px/ent;dur[valid]=age;ad[valid]=adv
        return ratio,dur,ad
    def fixed(w,h,side,sig,z,fee=.004,slip=.001,funding=.0001,offset=0,seed=None):
        a,b=bounds(w);ids=np.arange(a+offset,b-h//4,h//4);ratio,age,adv=z
        rr=ratio[ids]*(1-side*slip)/(1+side*slip);p=side*(rr-1)-fee*(1+rr)-funding*age[ids]/8
        s=sig[ids].copy();rng=np.random.default_rng(seed)
        if seed is not None:
            for k in range(M):rng.shuffle(s[:,k])
        pnl=np.where(s,p*.5,0);eq=np.vstack([np.ones(M),np.cumprod(1+pnl,axis=0)])
        dd=1-eq/np.maximum.accumulate(eq,axis=0)
        return {"ret":r((eq[-1].mean()-1)*100),"dd":r(dd.max(axis=0).mean()*100),"n":int(s.sum()),"wins":int((s&(p>0)).sum()),"assets":[r(x) for x in (eq[-1]-1)*100]}
    mainwins=["older_holdout","development","validation","test","rising90","recent90"]
    # Offset statistics aggregate independent schedules, not independent evidence.
    def avg(rs):
        x=np.array([v["ret"] for v in rs]);return {"mean":r(x.mean()),"median":r(np.median(x)),"min":r(x.min()),"max":r(x.max()),"positive_pct":r(np.mean(x>0)*100),"n":r(np.mean([v["n"] for v in rs])),"slot_dd":r(np.mean([v["dd"] for v in rs]))}
    basez=trade_outcome(168,-1,.05)
    base={w:avg([fixed(w,168,-1,bear,basez,offset=i) for i in range(42)]) for w in windows}
    stress={str(f):{w:avg([fixed(w,168,-1,bear,basez,fee=f,offset=i) for i in range(42)]) for w in mainwins} for f in [.001,.009]}
    random={}
    for w in mainwins:
        obs=fixed(w,168,-1,bear,basez)["ret"];rr=[fixed(w,168,-1,bear,basez,seed=i)["ret"] for i in range(100)]
        random[w]={"primary":obs,"random_median":r(np.median(rr)),"beaten":r(np.mean(np.array(rr)<obs)*100)}
    emit("V57_A",{"windows":{w:[iso(a),iso(b)] for w,(a,b) in windows.items()},"base":base,"stress":stress,"random":random})
    table=[]
    for side,sig in [(-1,bear),(1,bull)]:
        for days in [3,5,7,10,14,28]:
            h=days*24;z=basez if h==168 and side==-1 else trade_outcome(h,side,.05)
            table.append({"side":side,"days":days,"results":{w:avg([fixed(w,h,side,sig,z,offset=i) for i in range(h//4)]) for w in mainwins}})
    for stop in [.03,.08,.12]:
        z=trade_outcome(168,-1,stop);table.append({"side":-1,"days":7,"stop":stop,"results":{w:avg([fixed(w,168,-1,bear,z,offset=i) for i in range(42)]) for w in mainwins}})
    emit("V57_B",table)
    # Shared balance simulation with fixed notional, no leverage, hourly stop
    # checks inside each 4-hour decision bar; mark daily and at bar close.
    # Rebalance only at entries/exits, never implicitly daily.
    def shared(w,mode,alloc=.5,fee=.004,slip=.001,funding=.0001,stop=.05,venue=None,capital=1000):
        a,b=bounds(w);pu,pd,sq,cr=models[w]
        cash=float(capital);qty=np.zeros(M);ent=np.zeros(M);rawent=np.zeros(M);start=np.zeros(M,int);paid=np.zeros(M);entrycost=np.zeros(M)
        peak=cash;dd=0.;trades=[];longs=shorts=skipped=0;daily=[cash];exposure=[];liq=0
        def equity(px):return cash+float(np.sum(qty*(px-ent)))
        def close(k,price,t):
            nonlocal cash
            side=np.sign(qty[k]);px=price*(1-side*slip);commission=abs(qty[k])*px*fee
            if venue:commission=contractfee(venue,abs(qty[k])/sizes[k],px*sizes[k])
            pnl=qty[k]*(px-ent[k])-commission;cash+=pnl;trades.append(pnl-entrycost[k]-paid[k]);qty[k]=0;paid[k]=0;entrycost[k]=0
        def contractfee(v,num,notional):return num*(max(.15,.0002*notional) if v=="coinbase" else .0113)
        sizes=np.array([.01,.1,5] if venue=="coinbase" else [.01,.5,5])
        for t in range(a,b):
            i=ii[t];op=o[i];side=np.where(bull[t],1,np.where(bear[t],-1,0))
            if mode=="short":side=np.minimum(side,0)
            elif mode=="long":side=np.maximum(side,0)
            elif mode=="neutral":
                side=np.zeros(M,int)
                if t%42==a%42:
                    k=np.argmax(features[t,:,3]);l=np.argmin(features[t,:,3])
                    if k!=l:side[k]=1;side[l]=-1
            ai=mode in ["ai","full"];dyn=mode in ["dynamic","full"]
            if mode=="transition":
                side=np.where(((side==1)&(pu[t]>=pd[t]))|((side==-1)&(pd[t]>=pu[t])),side,0)
            for k in range(M):
                if qty[k]==0:continue
                d=np.sign(qty[k]);age=t-start[k]
                reverse=(d==1 and bear[t,k]) or (d==-1 and bull[t,k])
                risk=sq[t,k] if d==-1 else cr[t,k]
                riskexit=ai and age>=3 and ((risk>.15 and ((d==-1 and pu[t,k]>pd[t,k]) or (d==1 and pd[t,k]>pu[t,k]))) or reverse)
                if age>=42 or riskexit or (mode=="transition" and reverse):close(k,op[k],t)
            eq=equity(op);gross=float(np.sum(abs(qty)*op));budget=max(0,eq*alloc-gross)
            if eq>0:
                for k in range(M):
                    d=int(side[k])
                    if qty[k] or not d or (mode=="neutral" and t%42!=a%42):continue
                    # Fixed strategies use same weekly slots; adaptive modes can enter any 4h.
                    if mode in ["short","long","adaptive"] and (t-a)%42:continue
                    risk=sq[t,k] if d==-1 else cr[t,k]
                    if ai and risk>.25:continue
                    target=min(budget,eq*alloc/M)
                    if dyn:target*=float(np.clip(.005/max(vol[t,k],1e-8),.25,1))
                    p=op[k]*(1+d*slip);q=target/p
                    if venue:
                        num=int(q/sizes[k]);q=num*sizes[k]
                        if num<1:skipped+=1;continue
                        commission=contractfee(venue,num,p*sizes[k])
                    else:commission=q*p*fee
                    if q<=0:continue
                    qty[k]=d*q;ent[k]=p;rawent[k]=op[k];start[k]=t;paid[k]=0;entrycost[k]=commission;cash-=commission;budget-=q*p;longs+=d==1;shorts+=d==-1
            exposure.append(float(np.sum(abs(qty)*op))/max(equity(op),1e-8))
            for u in range(i,min(i+4,len(o))):
                for k in range(M):
                    if not qty[k]:continue
                    d=np.sign(qty[k]);cost=abs(qty[k])*o[u,k]*funding/8;cash-=cost;paid[k]+=cost
                    bad=lo[u,k] if d==1 else hi[u,k];trigger=rawent[k]*(1-d*stop)
                    # 1x isolated notional collateral, 5% maintenance proxy.
                    if abs(qty[k])*ent[k]+qty[k]*(bad-ent[k])<=.05*abs(qty[k])*bad:
                        close(k,bad,t);liq+=1
                    elif (d==1 and bad<=trigger) or (d==-1 and bad>=trigger):
                        close(k,min(o[u,k],trigger) if d==1 else max(o[u,k],trigger),t)
                val=equity(c[u]);peak=max(peak,val);dd=max(dd,1-val/max(peak,1e-8))
            if (t-a+1)%6==0:daily.append(equity(c[min(i+3,len(c)-1)]))
        for k in range(M):
            if qty[k]:close(k,c[min(ii[b-1]+3,len(c)-1),k],b)
        daily[-1]=cash;dr=np.diff(daily)/np.maximum(np.array(daily[:-1]),1e-8);sd=np.std(dr)
        gain=sum(max(x,0) for x in trades);loss=sum(max(-x,0) for x in trades)
        return {"ret":r((cash/capital-1)*100),"dd":r(dd*100),"sharpe":r(np.mean(dr)/sd*np.sqrt(365)) if sd>0 else None,"n":len(trades),"wins":sum(x>0 for x in trades),"pf":r(gain/loss) if loss else None,"long":longs,"short":shorts,"exposure":r(np.mean(exposure)*100),"skipped":skipped,"liquidations_proxy":liq}
    modes=["short","long","adaptive","transition","ai","dynamic","full","neutral"]
    grid={mode:{w:shared(w,mode) for w in windows} for mode in modes}
    emit("V57_F",grid)
    sizing={str(a):{w:shared(w,"full",alloc=a) for w in mainwins} for a in [.1,.25,.5,1.]}
    costs={mode:{str(f):{w:shared(w,mode,fee=f) for w in ["older_holdout","validation","test"]} for f in [.001,.009]} for mode in ["short","adaptive","full"]}
    exchange={mode:{v:{str(cap):{w:shared(w,mode,venue=v,capital=cap) for w in ["older_holdout","validation","test"]} for cap in [1000,3000]} for v in ["coinbase","kraken"]} for mode in ["short","adaptive","full"]}
    benchmarks={}
    for w in windows:
        a,b=bounds(w);hold=np.mean(c[ii[b-1]+3]/o[ii[a]]*(1-.001)*(1-.004)/((1+.001)*(1+.004))-1)
        benchmarks[w]={"cash":0,"buy_hold":r(hold*100),"half_hold":r(hold*50)}
    emit("V57_E",{"sizing":sizing,"costs":costs,"exchange_proxy":exchange,"benchmarks":benchmarks})
if __name__=="__main__":main()
