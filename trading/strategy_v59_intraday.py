"""V5.9 intraday research, public futures candles as proxy, no exchange orders."""
import concurrent.futures as cf,csv,datetime as dt,io,json,urllib.request,zipfile
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from strategy_v57_research import END,START,OLD,H,D,ASSETS
BAR=900
def r(x):return round(float(x),6)
def emit(k,x):print(k+"="+json.dumps(x,default=lambda v:v.item() if isinstance(v,np.generic) else str(v),separators=(",",":")),flush=True)
def archive(a,m,interval):
    sym=a+"USDT";url=f"https://data.binance.vision/data/futures/um/monthly/klines/{sym}/{interval}/{sym}-{interval}-{m}.zip"
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"research/1"}),timeout=30) as f:data=f.read()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            records=[]
            for row in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                try:
                    ts=int(row[0]);ts=ts//1000 if ts<10**14 else ts//1000000
                    records.append((ts,*map(float,row[1:6]),float(row[9])))
                except (ValueError,IndexError):continue
        return a,m,records,None
    except Exception as e:return a,m,[],type(e).__name__
def main():
    begin=dt.datetime.fromtimestamp(OLD-100*D,dt.timezone.utc);last=dt.datetime.fromtimestamp(END,dt.timezone.utc)
    months=[];y,m=begin.year,begin.month
    while (y,m)<(last.year,last.month):
        months.append(f"{y:04d}-{m:02d}");m+=1
        if m==13:y+=1;m=1
    data={a:{} for a in ASSETS};errors=[]
    with cf.ThreadPoolExecutor(max_workers=10) as pool:
        for a,m,rr,e in pool.map(lambda q:archive(*q),[(a,m,"15m") for a in ASSETS for m in months]):
            data[a].update({int(x[0]):x[1:] for x in rr})
            if e:errors.append((a,m,e))
    common=np.array(sorted(set.intersection(*(set(v) for v in data.values()))),dtype=np.int64)
    if len(common)<365*96:raise RuntimeError("Insufficient common 15-minute history")
    # Keep observed common bars, invalidate any feature/trade window crossing a gap.
    breaks=np.r_[0,np.flatnonzero(np.diff(common)!=BAR)+1,len(common)]
    T=common
    raw=np.stack([np.array([data[a][int(t)] for t in T]) for a in ASSETS],axis=1)
    o,hi,lo,c,v,buy=raw.transpose(2,0,1);N,M=o.shape
    emit("V59_DATA",{"venue":"Binance USD-M perpetual futures public archive, external research proxy","bar_minutes":15,"start":int(T[0]),"end_exclusive":int(T[-1]+BAR),"common_bars":len(common),"longest_continuous_bars":int(np.diff(breaks).max()),"gaps":len(breaks)-2,"errors":errors})
    history_ok=np.zeros(N,bool)
    history_ok[50*96:]=(T[50*96:]-T[:-50*96]==50*96*BAR)
    j=np.arange(N)-1;j[0]=0
    def shift(a,k):return a[np.maximum(0,np.arange(N)-k)]
    def mean(x,k):
        cs=np.vstack([np.zeros((1,M)),np.cumsum(x,axis=0)])
        return (cs[j+1]-cs[np.maximum(0,j+1-k)])/np.minimum(j+1,k)[:,None]
    def ret(k):return c[j]/c[np.maximum(0,j-k)]-1
    lr=np.log(c/shift(c,1));sigma=np.sqrt(np.maximum(0,mean(lr**2,96)-mean(lr,96)**2))
    m20=c[j]/mean(c,20*96)-1;m50=c[j]/mean(c,50*96)-1
    btc=np.broadcast_to(ret(288)[:,0,None],(N,M))
    f4=ret(16);f1=ret(4);f15=ret(1);d1=ret(96)
    flow=2*mean(buy,16)/np.maximum(mean(v,16),1e-12)-1
    bull=(m20>0)&(m50>0)&(btc>0);bear=(m20<0)&(m50<0)&(btc<0)
    regime=np.where(bull,1,np.where(bear,-1,0))
    multi=np.where(bull&(f4>0)&(f1>0)&(f15>0),1,np.where(bear&(f4<0)&(f1<0)&(f15<0),-1,0))
    pull=np.where(bull&(f4<0)&(f1>0)&(f15>0),1,np.where(bear&(f4>0)&(f1<0)&(f15<0),-1,0))
    pressure=np.where((multi==1)&(flow>.05),1,np.where((multi==-1)&(flow<-.05),-1,0))
    features=np.stack([f15,f1,f4,d1,ret(288),m20,m50,btc,sigma,flow,mean(v,16)/np.maximum(mean(v,96),1e-12),np.broadcast_to(np.arange(M)[None,:],(N,M))],axis=2)
    windows={"older_holdout":(OLD+365*D,START),"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,END)}
    def bounds(w):
        a,b=windows[w];return max(50*96,int(np.searchsorted(T,a))),int(np.searchsorted(T,b))
    main=list(windows);uni={"BTC":[0],"ETH":[1],"SOL":[2],"BTC_ETH":[0,1],"BTC_SOL":[0,2],"ETH_SOL":[1,2],"ALL":[0,1,2],"DYNAMIC":[0,1,2]}
    # Actual single shared open position, identical 50% maximum initial notional.
    # No overlapping positions; entry at next candle open after past-only features.
    # Exit conservative adverse-first when stop and target in same bar.
    def outcome(h,d,stop,target,fee=.001,slip=.0005,limit=False):
        n=N-h;ent=o[:n].copy();valid=np.broadcast_to((T[h:]-T[:n]==h*BAR)[:,None],ent.shape).copy();delay=0
        if limit:
            ent*=1-d*.0005
            valid&=(lo[:n]<ent*.9998) if d==1 else (hi[:n]>ent*1.0002)
            # Fill during first candle; stop checks begin on that candle, no
            # favorable target on fill candle to avoid ambiguous sequencing.
        else:ent*=1+d*slip
        px=o[h:].copy();duration=np.full(px.shape,h,int);live=valid.copy()
        bad=np.zeros(px.shape);good=np.zeros(px.shape)
        for k in range(h):
            if not live.any():break
            op=o[k:k+n];l=lo[k:k+n];u=hi[k:k+n]
            adverse=l if d==1 else u;favorable=u if d==1 else l
            bad=np.where(live,np.maximum(bad,-d*(adverse/ent-1)),bad)
            good=np.where(live,np.maximum(good,d*(favorable/ent-1)),good)
            if stop:
                trigger=ent*(1-d*stop);hit=live&((l<=trigger) if d==1 else (u>=trigger))
                px[hit]=(np.minimum(op,trigger) if d==1 else np.maximum(op,trigger))[hit];duration[hit]=k+1;live[hit]=False
            if target and not(limit and k==0):
                trigger=ent*(1+d*target);hit=live&((u>=trigger) if d==1 else (l<=trigger))
                px[hit]=trigger[hit];duration[hit]=k+1;live[hit]=False
        px*=1-d*slip;ratio=px/ent
        # Short carry proxy; no actual venue funding or liquidation promise.
        net=d*(ratio-1)-fee-(.001 if limit else fee)*ratio-(.0001*duration*BAR/(8*H) if d==-1 else 0)
        return net,duration,bad,valid
    def replay(w,h,sig,outs,universe,rank=None,seed=None,fee=.001,alloc=.5,details=False):
        a,b=bounds(w);eq=1000.;peak=eq;dd=0.;trades=[];nexti=a;longs=shorts=0;durations=[];by=np.zeros(M);entry_counts=np.zeros(M,int);entry_wins=np.zeros(M,int);sessions={};weekdays={};attempts=0
        local=sig[a:max(a,b-h),universe]
        if seed is not None:
            local=local.copy();rng=np.random.default_rng(seed)
            for k in range(len(universe)):rng.shuffle(local[:,k])
        ids=np.flatnonzero(np.any(local!=0,axis=1))+a
        for i in ids:
            if i<nexti:continue
            row=local[i-a];cand=np.flatnonzero(row!=0)
            if not len(cand):continue
            # ALL uses rotating time-based tie break; DYNAMIC uses past-only strength score.
            if rank is None:k=universe[cand[(i//4)%len(cand)]]
            else:k=universe[cand[np.argmax(rank[i,np.array(universe)[cand]])]]
            d=int(row[universe.index(k)]);p,age,adv,filled=outs[d];attempts+=1
            if not filled[i,k]:continue
            risk=eq*alloc;pnl=risk*p[i,k];dd=max(dd,1-(eq-risk*(adv[i,k]+2*fee))/max(peak,1e-9));eq=max(0,eq+pnl);peak=max(peak,eq);dd=max(dd,1-eq/max(peak,1e-9));trades.append(pnl);longs+=d==1;shorts+=d==-1;durations.append(int(age[i,k])*15);by[k]+=pnl;entry_counts[k]+=1;entry_wins[k]+=pnl>0;nexti=i+int(age[i,k])+1
            if details:
                date=dt.datetime.fromtimestamp(int(T[i]),dt.timezone.utc);key=str(date.hour//6*6);wk=str(date.weekday())
                for table,k2 in [(sessions,key),(weekdays,wk)]:
                    s=table.setdefault(k2,[0,0,0.]);s[0]+=1;s[1]+=pnl>0;s[2]+=pnl
        gains=sum(max(0,x) for x in trades);losses=sum(max(0,-x) for x in trades)
        n=len(trades);wins=sum(x>0 for x in trades)
        return {"ret":r((eq/1000-1)*100),"adverse_dd":r(dd*100),"n":n,"wins":wins,"win_rate":r(100*wins/n) if n else None,"pf":r(gains/losses) if losses else None,"long":longs,"short":shorts,"median_minutes":r(np.median(durations)) if n else None,"attempts":attempts,"by_asset":{a:{"n":int(entry_counts[k]),"wins":int(entry_wins[k]),"pnl":r(by[k])} for k,a in enumerate(ASSETS)},"sessions":sessions,"weekdays":weekdays}
    horizons=[4,8,16,32,48,96]
    grid=[];configs={};score=np.abs(f4)/np.maximum(sigma,1e-8)
    # Predeclared short and long rules and 2% stop/3% target.
    # ML target is positive net PnL, trained only on older data and purged 24h.
    tr=(T>=OLD)&(T+96*BAR<END-455*D)&history_ok&(np.arange(N)%4==0)
    tr[:-96]&=(T[96:]-T[:-96]==96*BAR)
    tr[-96:]=False
    if tr.sum()<500:raise RuntimeError("Insufficient gap-free training history")
    for h in horizons:
        outs={d:outcome(h,d,.02,.03) for d in [-1,1]}
        signals={"regime":regime,"multi":multi,"pullback":pull,"flow":pressure}
        if h in [16,48,96]:
            ps=[]
            for d in [1,-1]:
                y=np.zeros((N,M),bool);y[:N-h]=outs[d][0]>0
                xx=features[tr].reshape(-1,features.shape[-1]);yy=y[tr].ravel()
                model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=500)).fit(xx,yy)
                ps.append(model.predict_proba(features.reshape(-1,features.shape[-1]))[:,1].reshape(N,M))
            up,dn=ps;signals["ml_net"]=np.where((up>=.60)&(up>dn)&bull,1,np.where((dn>=.60)&(dn>up)&bear,-1,0))
        for name,sig in signals.items():
            sig=np.where(history_ok[:,None],sig,0)
            configs[h,name]=sig
            for un,assets in uni.items():
                rank=score if un=="DYNAMIC" else None
                validation=replay("validation",h,sig,outs,assets,rank)
                grid.append({"h":h/4,"name":name,"universe":un,"validation":{k:validation[k] for k in ["ret","adverse_dd","n","wins","pf"]}})
    # Select one configuration per universe on earlier validation only.
    selected=[]
    for un in uni:
        eligible=[x for x in grid if x["universe"]==un and x["validation"]["n"]>=30]
        if eligible:
            x=max(eligible,key=lambda z:z["validation"]["ret"]-.25*z["validation"]["adverse_dd"])
            selected.append(x)
    emit("V59_GRID",{"candidates":grid,"selected":selected})
    cache={}
    for x in selected:
        h=int(x["h"]*4);name=x["name"];un=x["universe"];sig=configs[h,name];assets=uni[un];rank=score if un=="DYNAMIC" else None
        out={d:outcome(h,d,.02,.03) for d in [-1,1]}
        base={w:replay(w,h,sig,out,assets,rank,details=True) for w in main}
        ctrl=[replay("test",h,sig,out,assets,rank,seed=i)["ret"] for i in range(50)]
        sensitivity={}
        for lab,stop,target,fee,slip,limit in [("fixed",0,0,.001,.0005,False),("tight",.01,.02,.001,.0005,False),("wide",.03,.05,.001,.0005,False),("standard_fee",.02,.03,.004,.001,False),("stress",.02,.03,.009,.002,False),("limit_proxy",.02,.03,.0005,.0005,True)]:
            key=(h,lab)
            if key not in cache:cache[key]={d:outcome(h,d,stop,target,fee,slip,limit) for d in [-1,1]}
            q=cache[key]
            sensitivity[lab]={w:replay(w,h,sig,q,assets,rank,fee=fee) for w in ["validation","test"]}
        emit("V59_INTRADAY",{"selection":x,"qualified":x["validation"]["ret"]>0,"results":base,"random_median":r(np.median(ctrl)),"random_beaten":r(100*np.mean(np.array(ctrl)<base["test"]["ret"])),"sensitivity":sensitivity})
    # A small finer-resolution availability check, not a historical order-book test.
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        rr=list(pool.map(lambda a:archive(a,months[-1],"1m"),ASSETS))
    emit("V59_MINUTE",{"month":months[-1],"rows":{a:len(v) for a,m,v,e in rr},"errors":{a:e for a,m,v,e in rr if e},"note":"Availability check only; main replay uses 15-minute bars, no order-book queue data."})
if __name__=="__main__":main()
