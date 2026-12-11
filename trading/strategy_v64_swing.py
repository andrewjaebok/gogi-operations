"""V6.4-S market regime routing; no real orders."""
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
    F=features
    # Different low-turnover bull/short/combined portfolios. Daily decision from
    # last completed candle; shares held between signals, not daily rebalanced.
    close=c[ii-1];m20=F[:,:,5];m50=F[:,:,6];btc=F[:,:,7];v=F[:,:,8]
    high20=np.array([hi[max(0,i-480):i].max(axis=0) for i in ii]);low20=np.array([lo[max(0,i-480):i].min(axis=0) for i in ii])
    ma100=np.array([c[max(0,i-2400):i].mean(axis=0) for i in ii])
    above100=close>ma100
    def simulate(w,mode,fee=.001,slip=.001,carry=.0001,alloc=.5,cooldown=0,execution="market",pair=None,universe=None,dynamic=False,corrected=False,hold=0,entry_rule="immediate",exit_rule="trend",asset_rules=False,seed=None,trail=.08,btc_min=.01,eth_confirm=True,regime_filter="none",offset=0,quiet_cut=.009,quantile=None,confirm=1,exit_offset=None,direction=0,long_gate="none",short_gate="none",long_exit="base",short_exit="base",risk_size=False,side_vol=False,router="none",route_exit=False,regime_state=None):
        allowed=np.ones(M,bool) if universe is None else np.isin(np.arange(M),universe)
        sleeves=int(allowed.sum())
        a,b=bounds(w);pu,pd,sq,cr=models[w];cash=1000.;q=np.zeros(M);entry=np.zeros(M);peakprice=np.zeros(M);entrycost=np.zeros(M);carrypaid=np.zeros(M);last=np.full(M,-10000);peak=cash;dd=0.;daily=[cash];trades=[];details=[];opened=np.zeros(M,int);fees=0.;attempts=fills=0;longs=shorts=0;realized=np.zeros(M);partial=np.zeros(M,bool);reason_counts={};entryvol=np.zeros(M);why="trend";rng=np.random.default_rng(seed);perm=rng.permutation(b-a) if seed is not None else None
        def equity(px):return cash+np.sum(q*(px-entry))
        def exit(k,px,t):
            nonlocal cash,fees
            comm=abs(q[k])*px*(.001 if corrected and execution=="limit" else fee); pnl=q[k]*(px-entry[k])-comm;cash+=pnl;fees+=comm;trades.append(pnl-entrycost[k]-carrypaid[k]);trades[-1]+=realized[k];details.append((k,int(np.sign(q[k])),float(trades[-1]),int((t-opened[k])*4),int(opened[k]),why));reason_counts[why]=reason_counts.get(why,0)+1;q[k]=0;last[k]=t
        for t in range(a,b):
            i=ii[t];op=o[i];d=np.zeros(M,int)
            if mode=="hold50":d[:]=1
            elif mode in ["trend","trend_trail","crash_guard"]:d=np.where(above100[t],1,0)
            elif mode=="breakout":d=np.where((close[t]>=high20[t]*.995)&above100[t],1,0)
            elif mode=="pullback":d=np.where(above100[t]&(m20[t]<0)&(F[t,:,0]>0),1,0)
            elif mode=="bear":d=np.where(bear[t],-1,0)
            elif mode=="specialized":d=np.where(above100[t]&(m50[t]>0),1,np.where(bear[t]&~above100[t],-1,0))
            elif mode=="vol_specialized":d=np.where(above100[t]&(m50[t]>0)&(cr[t]<.2),1,np.where(bear[t]&~above100[t]&(sq[t]<.2),-1,0))
            else:d=np.where(bull[t],1,np.where(bear[t],-1,0))
            if pair is not None:
                valid,up,dn=pair;d=np.where(valid[t]&(((d==1)&(up[t]>dn[t]))|((d==-1)&(dn[t]>up[t]))),d,0)
            if seed is not None:
                z=a+perm[t-a];d=np.where(above100[z]&(m50[z]>0),1,np.where(bear[z]&~above100[z],-1,0))
            if asset_rules:
                d[0]=d[0] if abs(F[t,0,3])>btc_min else 0
                d[1]=d[1] if (not eth_confirm or F[t,1,0]*d[1]>0) else 0
            if entry_rule=="pullback":d=np.where((F[t,:,1]*d<0)&(F[t,:,0]*d>0),d,0)
            elif entry_rule=="breakout":d=np.where(((d==1)&(close[t]>=high20[t]*.995))|((d==-1)&(close[t]<=low20[t]*1.005)),d,0)
            elif entry_rule=="retest":d=np.where((F[t,:,3]*d>0)&(F[t,:,1]*d<0)&(F[t,:,0]*d>0),d,0)
            elif entry_rule=="ai":d=np.where(((d==1)&(cr[t]<.2))|((d==-1)&(sq[t]<.2)),d,0)
            if regime_filter=="btc100":d=np.where((d==1)&above100[t,0] | (d==-1)&~above100[t,0],d,0)
            elif regime_filter=="strength":d=np.where(np.abs(F[t,:,3])>=.02,d,0)
            elif regime_filter=="quiet":d=np.where(v[t]<quiet_cut,d,0)
            elif regime_filter=="relative_quiet":d=np.where(v[t]<quantile[t],d,0)
            if confirm>1:
                for lag in range(1,confirm):
                    z=t-lag*6
                    if z<0:d[:]=0;break
                    prev=np.where(above100[z]&(m50[z]>0),1,np.where(bear[z]&~above100[z],-1,0))
                    d=np.where(d==prev,d,0)
            elif regime_filter=="bear_strict":d=np.where((d>=0)|((m20[t]<-.02)&(btc[t]<-.02)),d,0)
            if direction:d=np.where(d==direction,d,0)
            if long_gate=="trend":d=np.where((d!=1)|((m20[t]>0)&(btc[t]>0)),d,0)
            elif long_gate=="momentum":d=np.where((d!=1)|(F[t,:,3]>.02),d,0)
            elif long_gate=="risk":d=np.where((d!=1)|(cr[t]<.20),d,0)
            if short_gate=="strength":d=np.where((d!=-1)|((m20[t]<-.02)&(btc[t]<-.02)),d,0)
            elif short_gate=="rebound":d=np.where((d!=-1)|(F[t,:,0]<0),d,0)
            elif short_gate=="risk":d=np.where((d!=-1)|(sq[t]<.20),d,0)
            if side_vol:d=np.where(((d==1)&(v[t]<.009))|((d==-1)&(v[t]<.006)),d,0)
            if router!="none":
                state=regime_state[t]
                d=np.where((d==1)&(state==1)|(d==-1)&(state==-1),d,0)
            d=np.where(allowed,d,0)
            if dynamic and np.any(d):
                score=np.where(d!=0,np.abs(F[t,:,3])/np.maximum(v[t],1e-8),-np.inf)
                best=int(np.argmax(score));d=np.where(np.arange(M)==best,d,0)
            # Daily decisions for low-turnover strategies. No same-day reentry after exit.
            if (t-a)%6==offset:
                for k in range(M):
                    if not q[k]:continue
                    side=np.sign(q[k]);peakprice[k]=max(peakprice[k],close[t,k]) if side==1 else min(peakprice[k],close[t,k])
                    if mode=="hold50":go=False
                    elif side==1:
                        go=(m50[t,k]<0) if mode in ["trend","breakout","pullback","specialized","vol_specialized","trend_trail","crash_guard"] else d[k]!=1
                        if mode=="trend_trail":go|=close[t,k]<peakprice[k]*.85
                        if mode in ["crash_guard","vol_specialized"]:go|=cr[t,k]>.25
                    else:go=not bear[t,k] or (mode=="vol_specialized" and sq[t,k]>.25)
                    if pair is not None:go|=d[k]!=side
                    why="trend"
                    if route_exit and regime_state[t,k]!=side:go=True
                    if side==1 and long_exit=="fast":go=go or m20[t,k]<0
                    if side==-1 and short_exit=="slow":go=m50[t,k]>0 or F[t,k,3]>.04
                    if side==-1 and short_exit=="risk":go=go or sq[t,k]>.25
                    if exit_rule=="risk" and (sq[t,k] if side<0 else cr[t,k])>.25:go=True;why="risk"
                    if go:exit(k,op[k]*(1-side*slip),t)
                eq=equity(op);gross=np.sum(abs(q)*op);budget=max(0,eq*alloc-gross)
                for k in range(M):
                    side=int(d[k])
                    if q[k] or not side or t-last[k]<=max(0,cooldown)*6:continue
                    if mode=="crash_guard" and cr[t,k]>.2:continue
                    target=min(eq*alloc/(1 if dynamic else sleeves),budget)
                    if risk_size:target*=float(np.clip(.004/max(v[t,k],1e-8),.25,1.))
                    if target<=0:continue
                    attempts+=1
                    px=op[k]*(1+side*slip)
                    if execution=="limit":
                        # One-hour passive order, strict penetration not mere touch.
                        px=op[k]*(1-side*.001)
                        if not ((side==1 and lo[i,k]<px*.9995) or (side==-1 and hi[i,k]>px*1.0005)):continue
                    q[k]=side*target/px;opened[k]=t;entry[k]=px;realized[k]=0;partial[k]=False;entryvol[k]=v[t,k];peakprice[k]=px;entrycost[k]=target*fee;carrypaid[k]=0;cash-=entrycost[k];fees+=entrycost[k];budget-=target;fills+=1;longs+=side==1;shorts+=side==-1
            for u in range(i,min(i+4,len(o))):
                for k in range(M):
                    if not q[k]:continue
                    side=np.sign(q[k])
                    # Long positions are spot proxies; short financing modeled, not venue funding history.
                    if side==-1:
                        cost=abs(q[k])*o[u,k]*carry/8;cash-=cost;carrypaid[k]+=cost
                    stop=.08 if side==-1 else 0.
                    if exit_rule=="fixed":stop=.05
                    if exit_rule=="volatility":stop=float(np.clip(entryvol[k]*np.sqrt(24)*3,.025,.12))
                    if exit_rule=="trailing":stop=trail
                    if stop:
                        trigger=entry[k]*(1-side*stop)
                        if exit_rule=="trailing":trigger=max(trigger,peakprice[k]*(1-stop)) if side==1 else min(trigger,peakprice[k]*(1+stop))
                        if (side==1 and lo[u,k]<=trigger) or (side==-1 and hi[u,k]>=trigger):
                            why="stop";exit(k,(min(o[u,k],trigger) if side==1 else max(o[u,k],trigger))*(1-side*slip),t);continue
                    if hold and (u-ii[opened[k]])>=hold*24:
                        why="duration";exit(k,o[u,k]*(1-side*slip),t);continue
                    if exit_rule=="partial" and not partial[k] and (hi[u,k]>=entry[k]*1.05 if side==1 else lo[u,k]<=entry[k]*.95):
                        px=entry[k]*(1+side*.05)*(1-side*slip);half=q[k]*.5;comm=abs(half)*px*fee;pnl=half*(px-entry[k])-comm;cash+=pnl;fees+=comm;realized[k]+=pnl;q[k]-=half;partial[k]=True
                    peakprice[k]=max(peakprice[k],c[u,k]) if side==1 else min(peakprice[k],c[u,k])
                val=equity(c[u]);peak=max(peak,val);dd=max(dd,1-val/max(peak,1e-9))
            if (t-a+1)%6==0:daily.append(equity(c[min(i+3,len(c)-1)]))
        for k in range(M):
            if q[k]:
                why="end";exit(k,c[min(ii[b-1]+3,len(c)-1),k]*(1-np.sign(q[k])*slip),b)
        daily[-1]=cash;dr=np.diff(daily)/np.maximum(daily[:-1],1e-9);sd=np.std(dr);gain=sum(max(x,0) for x in trades);loss=sum(max(-x,0) for x in trades)
        return {"ret":r((cash/1000-1)*100),"dd":r(dd*100),"n":len(trades),"wins":sum(x>0 for x in trades),"losses":sum(x<0 for x in trades),"breakeven":sum(x==0 for x in trades),"win_rate":r(100*np.mean(np.array(trades)>0)) if trades else None,"mean_win":r(np.mean([x for x in trades if x>0])) if gain else None,"mean_loss":r(np.mean([x for x in trades if x<0])) if loss else None,"median_hours":r(np.median([x[3] for x in details])) if details else None,"by_asset":{ASSETS[k]:{"n":sum(x[0]==k for x in details),"wins":sum(x[0]==k and x[2]>0 for x in details),"pnl":r(sum(x[2] for x in details if x[0]==k))} for k in range(M)},"daily_equity":daily,"trade_log":[{"asset":ASSETS[x[0]],"side":x[1],"pnl":r(x[2]),"hours":x[3],"entry_utc":iso(int(times[x[4]])),"vol":r(v[x[4],x[0]]),"ret72":r(F[x[4],x[0],3]),"exit":x[5]} for x in details],"reasons":reason_counts,"reconcile":r(cash-1000-sum(trades)),"long":longs,"short":shorts,"pf":r(gain/loss) if loss else None,"sharpe":r(np.mean(dr)/sd*np.sqrt(365)) if sd else None,"fees":r(fees),"attempts":attempts,"fills":fills}






    mainwins=["older_holdout","development","validation","test","rising90","recent90"]
    # Regime labels are determined only from completed candles, not future returns.
    strict=np.where(bull&above100,1,np.where(bear&~above100,-1,0))
    broad=np.where((m50>0)&above100,1,np.where((m50<0)&~above100,-1,0))
    strong=np.where(bull&above100&(m20>.02)&(btc>.02),1,np.where(bear&~above100&(m20<-.02)&(btc<-.02),-1,0))
    persist=strict.copy()
    for lag in [6,12]:
        prev=np.zeros_like(strict);prev[lag:]=strict[:-lag];persist=np.where(persist==prev,persist,0)
    # Adaptive quiet threshold based on preceding 90 days, no current/future observations.
    qt=np.full_like(v,np.nan)
    for t in range(540,N):qt[t]=np.quantile(v[t-540:t:6],.60,axis=0)
    calm=np.where(v<qt,strict,0)
    states={"strict":strict,"broad":broad,"strong":strong,"persistent":persist,"adaptive_calm":calm}
    btcbase={"universe":[0],"exit_rule":"trailing","regime_filter":"quiet","quiet_cut":.006}
    pairbase={"universe":[0,1],"asset_rules":True,"regime_filter":"quiet"}
    variants={"BTC_control":btcbase,"pair_control":pairbase,"BTC_long":dict(btcbase,direction=1),"BTC_short":dict(btcbase,direction=-1)}
    for prefix,base in [("BTC",btcbase),("pair",pairbase)]:
        for tag,state in states.items():
            variants[prefix+"_"+tag]=dict(base,router=tag,regime_state=state)
        variants[prefix+"_strict_exit"]=dict(base,router="strict",regime_state=strict,route_exit=True)
        variants[prefix+"_strict_risk_size"]=dict(base,router="strict",regime_state=strict,risk_size=True)
    def run(w,n,**kw):return simulate(w,"specialized",**dict(variants[n],**kw))
    def slim(p):
        z={k:v for k,v in p.items() if k not in ["daily_equity","trade_log"]}
        z["payoff"]=r(z["mean_win"]/abs(z["mean_loss"])) if z["mean_win"] is not None and z["mean_loss"] else None
        z["expectancy"]=r(sum(x["pnl"] for x in p["trade_log"])/z["n"]) if z["n"] else None
        return z
    def blend(p):
        path=np.mean([x["daily_equity"] for x in p],axis=0);dr=np.diff(path)/np.maximum(path[:-1],1e-9)
        return {"ret":r((path[-1]/1000-1)*100),"daily_dd":r((1-path/np.maximum.accumulate(path)).max()*100),"sharpe":r(dr.mean()/dr.std()*np.sqrt(365)) if dr.std() else None,"positive_offsets":sum(x["ret"]>0 for x in p),"offset_returns":[x["ret"] for x in p],"mean_trades":r(np.mean([x["n"] for x in p]))}
    grid={};cache={}
    for n in variants:
        p=[run("validation",n,offset=o) for o in range(6)];cache[n]=p;grid[n]=blend(p)
    emit("V64S_GRID",grid)
    chosen=["BTC_control","pair_control","BTC_long","BTC_short"]
    for prefix in ["BTC","pair"]:
        eligible=[n for n in variants if n.startswith(prefix) and n not in chosen and grid[n]["mean_trades"]>=15]
        if eligible:chosen.append(max(eligible,key=lambda n:grid[n]["ret"]-.25*grid[n]["daily_dd"]))
    emit("V64S_SELECTED",chosen)
    # Market regime availability and directional forward outcome diagnostic;
    # overlapping 7-day labels are descriptive, not independent observations.
    regimes={}
    for w in mainwins[:4]:
        a,b=bounds(w);regimes[w]={}
        for name,state in states.items():
            regimes[w][name]={str(d):{"decision_pct":r(100*np.mean(state[a:b:6,0]==d)),"mean_future7d_pct":r(100*np.mean(future[a:b-42:6,0][state[a:b-42:6,0]==d])) if np.any(state[a:b-42:6,0]==d) else None} for d in [-1,0,1]}
    emit("V64S_REGIMES",regimes)
    for n in chosen:
        results={}
        for w in windows:
            p=cache[n] if w=="validation" else [run(w,n,offset=o) for o in range(6)]
            results[w]={"blend":blend(p),"midnight":slim(p[0])}
        stress={}
        for label,kw in [("fee05",{"fee":.0005}),("fee20",{"fee":.002}),("fee40",{"fee":.004}),("size25",{"alloc":.25}),("funding_stress",{"carry":.0005,"slip":.002})]:
            stress[label]={w:blend([run(w,n,offset=o,**kw) for o in range(6)]) for w in ["validation","test"]}
        emit("V64S_RESULT",{"name":n,"results":results,"stress":stress})
if __name__=="__main__":main()
