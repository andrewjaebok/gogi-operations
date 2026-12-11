"""V5.8 external-data research, public unauthenticated sources only."""
import concurrent.futures as cf,csv,datetime as dt,io,json,urllib.request,zipfile,time
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score,brier_score_loss
def r(x):return round(float(x),5)
def emit(k,x):print(k+"="+json.dumps(x,default=lambda v:v.item() if isinstance(v,np.generic) else str(v),separators=(",",":")),flush=True)
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"V58-research/1.0"})
    with urllib.request.urlopen(req,timeout=18) as f:return f.read()
def archive(a,month,kind):
    sym=a+"USDT";sub=kind+"/"+sym+("/4h" if kind=="klines" else "")
    name=sym+"-"+("4h" if kind=="klines" else kind)+"-"+month+".zip"
    url="https://data.binance.vision/data/futures/um/monthly/"+sub+"/"+name
    try:
        with zipfile.ZipFile(io.BytesIO(get(url))) as z:
            rows=list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]),encoding="utf-8")))
        out=[]
        for row in rows:
            try:
                stamp=int(row[0]);stamp=stamp//1000 if stamp<10**14 else stamp//1000000
                if kind=="fundingRate":out.append((stamp,float(row[2])))
                elif float(row[5])>0:out.append((stamp+4*3600,2*float(row[9])/float(row[5])-1))
            except (ValueError,IndexError):continue
        return a,kind,month,out,None
    except Exception as e:return a,kind,month,[],type(e).__name__
def fred(series,start,end):
    try:
        url=f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start}&coed={end}"
        rows=list(csv.reader(io.StringIO(get(url).decode())))
        out=[]
        for d,v,*rest in rows[1:]:
            try:out.append((int(dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp())+3*86400,float(v)))
            except ValueError:continue
        return series,out,None
    except Exception as e:return series,[],type(e).__name__
def align(rows,times,maxage):
    if not rows:return np.full(len(times),np.nan)
    rows=sorted(dict(rows).items());t=np.array([x[0] for x in rows]);v=np.array([x[1] for x in rows]);i=np.searchsorted(t,times,side="left")-1
    ix=np.maximum(i,0);return np.where((i>=0)&(times-t[ix]<=maxage),v[ix],np.nan)
def research(raw,ii,times,windows,F,bull,bear,models,ASSETS,OLD,END,H,D):
    N,M=bull.shape;o,hi,lo,c,vol=raw.transpose(2,0,1)
    begin=dt.datetime.fromtimestamp(OLD,dt.timezone.utc);last=dt.datetime.fromtimestamp(END,dt.timezone.utc)
    months=[];y,m=begin.year,begin.month
    while (y,m)<=(last.year,last.month):
        months.append(f"{y:04d}-{m:02d}");m+=1
        if m==13:y+=1;m=1
    jobs=[(a,m,k) for a in ASSETS for m in months for k in ["fundingRate","klines"]]
    by={};errors={}
    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        for a,k,m,rows,err in ex.map(lambda q:archive(*q),jobs):
            by.setdefault((a,k),[]).extend(rows)
            if err:errors[k]=errors.get(k,0)+1
    funding=np.column_stack([align(by.get((a,"fundingRate"),[]),times,24*H) for a in ASSETS])
    flow=np.column_stack([align(by.get((a,"klines"),[]),times,8*H) for a in ASSETS])
    # FRED daily market proxies, 3-day release lag and at most 10 days stale.
    series=["SP500","NASDAQCOM","VIXCLS","DGS10","DTWEXBGS"];macro=[];fred_meta={}
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        for name,rows,err in ex.map(lambda s:fred(s,begin.date(),last.date()),series):
            a=align(rows,times,10*D);fred_meta[name]={"rows":len(rows),"error":err}
            # Use 7-day change, absolute yield change for Treasury yields.
            past=np.r_[np.full(42,np.nan),a[:-42]]
            x=a-past if name=="DGS10" else a/past-1
            macro.append(np.broadcast_to(x[:,None],(N,M)))
    ext={"funding":funding[:,:,None],"aggressive_flow":flow[:,:,None],"derivatives":np.stack([funding,flow],axis=2),"macro":np.stack(macro,axis=2)}
    ext["combined"]=np.concatenate([ext["derivatives"],ext["macro"]],axis=2)
    emit("V58_DATA",{"funding_rows":{a:len(by.get((a,"fundingRate"),[])) for a in ASSETS},"futures_flow_rows":{a:len(by.get((a,"klines"),[])) for a in ASSETS},"archive_errors":errors,"fred":fred_meta,"coverage":{k:r(np.isfinite(v).all(axis=2).mean()*100) for k,v in ext.items()},"historical_l2":False,"open_interest":False,"liquidations":False})
    def bounds(w):
        a,b=windows[w];return int((a-OLD)//(4*H)),int((b-OLD)//(4*H))
    main=["older_holdout","development","validation","test","rising90","recent90"]
    safe=np.minimum(ii+168,len(o)-1);fwd=o[safe]/o[ii]-1
    # Paired forecasts on identical valid observations, same training labels and dates.
    paired={};scores={}
    for name,xx in ext.items():
        valid=np.isfinite(xx).all(axis=2);new=np.concatenate([F,xx],axis=2)
        for w in main:
            a,b=bounds(w);tr=(times+168*H<windows[w][0])[:,None]&valid
            te=np.zeros((N,M),bool);te[a:max(a,b-42)]=True;te&=valid
            if tr.sum()<500 or te.sum()<100:continue
            q={};pred=[]
            for direction,y in [("up",fwd>=.03),("down",fwd<=-.03)]:
                if len(np.unique(y[tr]))<2 or len(np.unique(y[te]))<2:continue
                pp=[]
                for z in [F,new]:
                    model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000)).fit(z[tr],y[tr])
                    p=np.full((N,M),np.nan);p[valid]=model.predict_proba(z[valid])[:,1];pp.append(p)
                q[direction]={"price_auc":r(roc_auc_score(y[te],pp[0][te])),"external_auc":r(roc_auc_score(y[te],pp[1][te])),"price_brier":r(brier_score_loss(y[te],pp[0][te])),"external_brier":r(brier_score_loss(y[te],pp[1][te]))}
                pred.append(pp)
            if len(pred)==2:
                paired[name+"/"+w]={"train":int(tr.sum()),"test":int(te.sum()),"scores":q}
                scores[name,w]=(valid,pred[0][0],pred[1][0],pred[0][1],pred[1][1])
    emit("V58_EXTERNAL",paired)
    # Different low-turnover bull/short/combined portfolios. Daily decision from
    # last completed candle; shares held between signals, not daily rebalanced.
    close=c[ii-1];m20=F[:,:,5];m50=F[:,:,6];btc=F[:,:,7];v=F[:,:,8]
    high20=np.array([hi[max(0,i-480):i].max(axis=0) for i in ii]);low20=np.array([lo[max(0,i-480):i].min(axis=0) for i in ii])
    ma100=np.array([c[max(0,i-2400):i].mean(axis=0) for i in ii])
    above100=close>ma100
    def simulate(w,mode,fee=.001,slip=.001,carry=.0001,alloc=.5,cooldown=0,execution="market",pair=None):
        a,b=bounds(w);pu,pd,sq,cr=models[w];cash=1000.;q=np.zeros(M);entry=np.zeros(M);peakprice=np.zeros(M);entrycost=np.zeros(M);carrypaid=np.zeros(M);last=np.full(M,-10000);peak=cash;dd=0.;daily=[cash];trades=[];fees=0.;attempts=fills=0;longs=shorts=0
        def equity(px):return cash+np.sum(q*(px-entry))
        def exit(k,px,t):
            nonlocal cash,fees
            comm=abs(q[k])*px*fee; pnl=q[k]*(px-entry[k])-comm;cash+=pnl;fees+=comm;trades.append(pnl-entrycost[k]-carrypaid[k]);q[k]=0;last[k]=t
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
            # Daily decisions for low-turnover strategies. No same-day reentry after exit.
            if (t-a)%6==0:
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
                    if go:exit(k,op[k]*(1-side*slip),t)
                eq=equity(op);gross=np.sum(abs(q)*op);budget=max(0,eq*alloc-gross)
                for k in range(M):
                    side=int(d[k])
                    if q[k] or not side or t-last[k]<=max(0,cooldown)*6:continue
                    if mode=="crash_guard" and cr[t,k]>.2:continue
                    target=min(eq*alloc/M,budget)
                    if target<=0:continue
                    attempts+=1
                    px=op[k]*(1+side*slip)
                    if execution=="limit":
                        # One-hour passive order, strict penetration not mere touch.
                        px=op[k]*(1-side*.001)
                        if not ((side==1 and lo[i,k]<px*.9995) or (side==-1 and hi[i,k]>px*1.0005)):continue
                    q[k]=side*target/px;entry[k]=px;peakprice[k]=px;entrycost[k]=target*fee;carrypaid[k]=0;cash-=entrycost[k];fees+=entrycost[k];budget-=target;fills+=1;longs+=side==1;shorts+=side==-1
            for u in range(i,min(i+4,len(o))):
                for k in range(M):
                    if not q[k]:continue
                    side=np.sign(q[k])
                    # Long positions are spot proxies; short financing modeled, not venue funding history.
                    if side==-1:
                        cost=abs(q[k])*o[u,k]*carry/8;cash-=cost;carrypaid[k]+=cost
                        trigger=entry[k]*1.08
                        if hi[u,k]>=trigger:
                            exit(k,max(o[u,k],trigger)*(1+slip),t)
                val=equity(c[u]);peak=max(peak,val);dd=max(dd,1-val/max(peak,1e-9))
            if (t-a+1)%6==0:daily.append(equity(c[min(i+3,len(c)-1)]))
        for k in range(M):
            if q[k]:exit(k,c[min(ii[b-1]+3,len(c)-1),k]*(1-np.sign(q[k])*slip),b)
        daily[-1]=cash;dr=np.diff(daily)/np.maximum(daily[:-1],1e-9);sd=np.std(dr);gain=sum(max(x,0) for x in trades);loss=sum(max(-x,0) for x in trades)
        return {"ret":r((cash/1000-1)*100),"dd":r(dd*100),"n":len(trades),"long":longs,"short":shorts,"pf":r(gain/loss) if loss else None,"sharpe":r(np.mean(dr)/sd*np.sqrt(365)) if sd else None,"fees":r(fees),"attempts":attempts,"fills":fills}
    modes=["hold50","trend","trend_trail","breakout","pullback","crash_guard","bear","specialized","vol_specialized","basic"]
    grid={k:{w:simulate(w,k) for w in windows} for k in modes}
    emit("V58_EF",grid)
    # Cost/turnover experiments; limit entry only, market exits; no queue guarantee.
    execution={}
    for k in ["trend","specialized","vol_specialized"]:
        for label,kwargs in [("standard",{"fee":.004}),("low",{"fee":.001}),("stress",{"fee":.009,"slip":.002}),("cooldown7",{"cooldown":7}),("limit_proxy",{"execution":"limit","fee":.0005})]:
            execution[k+"/"+label]={w:simulate(w,k,**kwargs) for w in main}
    emit("V58_D",execution)
    # Compare added information against price-only model on common available decisions.
    comparison={}
    for (name,w),(valid,pup,pdn,eup,edn) in scores.items():
        comparison[name+"/"+w]={"price":simulate(w,"specialized",pair=(valid,pup,pdn)),"external":simulate(w,"specialized",pair=(valid,eup,edn))}
    emit("V58_EXTERNAL_TRADING",comparison)
    # One-time public order-book sample. No historical inference or continuous deployment.
    snapshots=[]
    for a in ASSETS:
        for venue in ["coinbase","kraken"]:
            try:
                url=f"https://api.exchange.coinbase.com/products/{a}-USD/book?level=2" if venue=="coinbase" else f"https://api.kraken.com/0/public/Depth?pair={'XBT' if a=='BTC' else a}USD&count=25"
                x=json.loads(get(url));x=x if venue=="coinbase" else next(iter(x["result"].values()))
                bids=np.array([[float(v[0]),float(v[1])] for v in x["bids"][:25]]);asks=np.array([[float(v[0]),float(v[1])] for v in x["asks"][:25]])
                mid=(bids[0,0]+asks[0,0])/2;bv=np.sum(bids[:,1]);av=np.sum(asks[:,1])
                snapshots.append({"asset":a,"venue":venue,"timestamp":dt.datetime.now(dt.timezone.utc).isoformat(),"spread_bps":r((asks[0,0]-bids[0,0])/mid*10000),"depth_imbalance":r((bv-av)/(bv+av)),"bids":bids.tolist(),"asks":asks.tolist()})
            except Exception as e:snapshots.append({"asset":a,"venue":venue,"error":type(e).__name__})
    with open("v58_orderbook_sample.json","w") as f:json.dump(snapshots,f)
    emit("V58_BOOK",[{k:v for k,v in x.items() if k not in ["bids","asks"]} for x in snapshots])
