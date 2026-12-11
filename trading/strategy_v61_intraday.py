"""V6.1-I: targeted failed-breakout and mean-reversion, minute execution, 15-minute decisions, public Binance futures data only."""
import concurrent.futures as cf,csv,datetime as dt,io,json,urllib.request,zipfile
import numpy as np
from numba import njit
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from strategy_v57_research import END,START,H,D,ASSETS
def stamp(s):return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp())
def r(x):return round(float(x),5)
def emit(k,x):print(k+"="+json.dumps(x,default=lambda v:v.item() if isinstance(v,np.generic) else str(v),separators=(",",":")),flush=True)
def get_month(a,m):
    sym=a+"USDT";url=f"https://data.binance.vision/data/futures/um/monthly/klines/{sym}/1m/{sym}-1m-{m}.zip"
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"V60-research"}),timeout=40) as f:blob=f.read()
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            rr=[]
            for row in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                try:
                    t=int(row[0]);t=t//1000 if t<10**14 else t//1000000
                    rr.append((t,*map(float,row[1:6]),float(row[9])))
                except (ValueError,IndexError):continue
        return a,m,np.asarray(rr,dtype=np.float64).reshape(-1,7),None
    except Exception as e:return a,m,np.empty((0,7)),type(e).__name__
@njit
def outcomes(raw,valid,idx,h,stop,target,fee,slip,limit):
    N=len(idx);M=raw.shape[1];out=np.zeros((N,M,2,4))
    for t in range(N):
        i=idx[t]
        if i+h>=len(raw) or not valid[t]:continue
        for k in range(M):
            for s in range(2):
                d=2*s-1;ent=raw[i,k,0]*(1+d*slip);start=i
                if limit:
                    ent=raw[i,k,0]*(1-d*.0005);hit=False
                    for u in range(i,min(i+5,i+h)):
                        if (d==1 and raw[u,k,2]<ent*.9998) or (d==-1 and raw[u,k,1]>ent*1.0002):start=u;hit=True;break
                    if not hit:continue
                px=raw[i+h,k,0];duration=h;adverse=0.
                for u in range(start,i+h):
                    op,hi,lo=raw[u,k,0],raw[u,k,1],raw[u,k,2]
                    bad=lo if d==1 else hi;adverse=max(adverse,-d*(bad/ent-1))
                    tr=ent*(1-d*stop)
                    if stop>0 and ((d==1 and lo<=tr) or (d==-1 and hi>=tr)):
                        px=min(op,tr) if d==1 else max(op,tr);duration=u-i+1;break
                    tr=ent*(1+d*target)
                    if target>0 and not(limit and u==start) and ((d==1 and hi>=tr) or (d==-1 and lo<=tr)):
                        px=tr;duration=u-i+1;break
                ratio=px*(1-d*slip)/ent
                net=d*(ratio-1)-fee-(.001 if limit else fee)*ratio-(.0001*duration/480 if d<0 else 0)
                out[t,k,s,0]=net;out[t,k,s,1]=duration;out[t,k,s,2]=adverse;out[t,k,s,3]=1
    return out
@njit
def replay(T,sig,score,out,a,b,h,allowed,daycap,weekcap,session,alloc,rolling):
    eq=1000.;peak=eq;dd=0.;n=0;wins=0;gain=0.;loss=0.;nexttime=-1;lastday=-1;lastweek=-1;dc=wc=0
    records=np.zeros((b-a,6));attempts=0
    for i in range(a,b):
        t=T[i]
        if t<nexttime or t+h*60>=T[b-1]+900:continue
        day=t//86400;week=(day+3)//7
        if day!=lastday:lastday=day;dc=0
        if week!=lastweek:lastweek=week;wc=0
        if rolling:
            if n>=daycap and t-records[n-daycap,0]<86400:continue
            if n>=weekcap and t-records[n-weekcap,0]<7*86400:continue
        elif dc>=daycap or wc>=weekcap:continue
        if session>=0 and (t//3600%24)//6!=session:continue
        k=-1;best=-1e99
        for j in range(len(allowed)):
            z=allowed[j]
            if sig[i,z]!=0 and score[i,z]>best:k=z;best=score[i,z]
        if k<0:continue
        d=sig[i,k];s=1 if d==1 else 0;attempts+=1
        if out[i,k,s,3]==0:continue
        net,age,adverse,_=out[i,k,s];pnl=eq*alloc*net
        dd=max(dd,1-(eq-eq*alloc*adverse)/max(peak,1e-9));eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/max(peak,1e-9))
        records[n]=np.array([t,k,d,pnl,age,eq]);n+=1;wins+=pnl>0;gain+=max(0,pnl);loss+=max(0,-pnl)
        nexttime=t+int(age)*60+60;dc+=1;wc+=1
    return eq,dd,n,wins,gain,loss,attempts,records[:n]
def main():
    months=[f"{y:04d}-{m:02d}" for y in range(2023,2027) for m in range(1,13) if "2023-09"<=f"{y:04d}-{m:02d}"<"2026-12"]
    chunks={a:[] for a in ASSETS};errors=[]
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for a,m,arr,e in pool.map(lambda q:get_month(*q),[(a,m) for a in ASSETS for m in months]):
            chunks[a].append(arr)
            if e:errors.append((a,m,e))
    data={a:np.concatenate(chunks[a]) for a in ASSETS};del chunks
    common=np.asarray(data[ASSETS[0]][:,0],np.int64)
    for a in ASSETS[1:]:common=np.intersect1d(common,data[a][:,0].astype(np.int64))
    if len(common)<365*1440:raise RuntimeError("Insufficient minute coverage")
    raw=np.stack([data[a][np.searchsorted(data[a][:,0],common),1:] for a in ASSETS],axis=1);del data
    idx=np.flatnonzero(common%900==0);T=common[idx];N=len(T);M=len(ASSETS);c=raw[:,:,3];vol=raw[:,:,4];buy=raw[:,:,5]
    j=idx-1;j=np.maximum(j,0)
    def rr(k):return c[j]/c[np.maximum(0,j-k)]-1
    def mean(x,k):
        cs=np.vstack([np.zeros((1,M)),np.cumsum(x,axis=0)])
        return (cs[j+1]-cs[np.maximum(0,j+1-k)])/np.minimum(j+1,k)[:,None]
    warm=50*1440
    history=(idx>=warm)&(common[idx]-common[np.maximum(0,idx-warm)]==warm*60)
    m20=c[j]/mean(c,20*1440)-1;m50=c[j]/mean(c,warm)-1;btc=np.broadcast_to(rr(4320)[:,0,None],(N,M))
    regime=np.where((m20>0)&(m50>0)&(btc>0),1,np.where((m20<0)&(m50<0)&(btc<0),-1,0))
    f1=rr(1);f5=rr(5);f15=rr(15);f60=rr(60);f240=rr(240);fday=rr(1440)
    lr=np.diff(np.log(c),axis=0,prepend=np.log(c[:1]));sigvol=np.sqrt(np.maximum(1e-12,mean(lr**2,240)-mean(lr,240)**2));del lr
    z=f60/(sigvol*np.sqrt(60));flow=2*mean(buy,60)/np.maximum(mean(vol,60),1e-10)-1;vr=mean(vol,60)/np.maximum(mean(vol,1440),1e-10)
    # Prior rolling 4h range excluding most recent 15m; sampled decisions only.
    priorhi=np.zeros((N,M));priorlo=np.zeros((N,M));failhi=np.zeros((N,M));faillo=np.zeros((N,M))
    for i in range(N):
        p=idx[i]
        if p>=270:
            priorhi[i]=raw[p-255:p-15,:,1].max(axis=0);priorlo[i]=raw[p-255:p-15,:,2].min(axis=0)
            failhi[i]=raw[p-270:p-30,:,1].max(axis=0);faillo[i]=raw[p-270:p-30,:,2].min(axis=0)
    current=c[j];past=c[np.maximum(0,j-15)]
    sigs={"momentum":np.where((abs(z)>1.5)&(f5*z>0)&(f240*z>0),np.sign(z),0),
          "mean_revert":np.where((abs(z)>2)&(f5*z<0),-np.sign(z),0),
          "breakout":np.where((current>priorhi)&(vr>1.3),1,np.where((current<priorlo)&(vr>1.3),-1,0)),
          "failed_breakout":np.where((past>failhi)&(current<failhi)&(f5<0),-1,np.where((past<faillo)&(current>faillo)&(f5>0),1,0)),
          "pullback":np.where((regime*f240<0)&(regime*f60>0)&(regime*f5>0),regime,0),
          "flow_reversal":np.where((abs(flow)>.2)&(flow*f60<0)&(flow*f5>0),np.sign(flow),0),
          "multi":np.where((regime*f240>0)&(regime*f60>0)&(regime*f15>0)&(regime*f5>0),regime,0),
          "v59_flow_control":np.where((regime*f240>0)&(regime*f60>0)&(regime*f15>0)&(regime*flow>.05),regime,0)}
    # Data cutoff is completed archive months only. Historical test remains reused.
    windows={"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,int(common[-1]+60)),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,int(common[-1]+60))}
    for a in range(START,END-180*D,180*D):
        if a+180*D<=common[-1]+60:windows["fold_"+dt.datetime.fromtimestamp(a,dt.timezone.utc).strftime("%Y-%m-%d")]=(a,a+180*D)
    def bounds(w):
        a,b=windows[w];return int(np.searchsorted(T,a)),int(np.searchsorted(T,b))
    features=np.stack([f1,f5,f15,f60,f240,fday,m20,m50,btc,sigvol,z,flow,vr,np.broadcast_to(np.arange(M)[None,:],(N,M))],axis=2)
    base_score=np.abs(z)+np.abs(flow);uni={"BTC":np.array([0]),"ETH":np.array([1]),"SOL":np.array([2]),"BTC_ETH":np.array([0,1]),"ALL":np.array([0,1,2])}
    def valid_for(h):
        x=np.minimum(idx+h,len(common)-1);return history&(common[x]-common[idx]==h*60)
    def result(w,h,sig,score,out,u,cap,session=-1,alloc=.5,details=False,rolling=True):
        a,b=bounds(w);dc,wc=cap
        if b<=a:return {"ret":0,"n":0,"dd":0,"wins":0,"pf":None}
        eq,dd,n,wins,gain,loss,attempts,rec=replay(T,sig,score,out,a,b,h,uni[u],dc,wc,session,alloc,rolling)
        z={"ret":r((eq/1000-1)*100),"dd_proxy":r(dd*100),"n":n,"wins":wins,"win_rate":r(wins/n*100) if n else None,"pf":r(gain/loss) if loss else None,"attempts":attempts,"median_minutes":r(np.median(rec[:,4])) if n else None}
        if details:
            z["sessions"]={str(i):{"n":int(m.sum()),"pnl":r(rec[m,3].sum())} for i in range(4) for m in [(rec[:,0].astype(np.int64)//3600%24)//6==i]}
            z["weekday"]={str(i):{"n":int(m.sum()),"pnl":r(rec[m,3].sum())} for i in range(7) for m in [(rec[:,0].astype(np.int64)//86400+3)%7==i]}
        return z
    emit("V61I_DATA",{"start":int(common[0]),"end":int(common[-1]+60),"minute_bars":len(common),"decision_bars":N,"history_coverage_pct":r(history.mean()*100),"gaps":int(np.sum(np.diff(common)!=60)),"errors":errors,"venue":"Binance USD-M futures public archive; not execution venue"})

    # Fixed families, bounded one-factor variants, no exhaustive parameter search.
    # Reproduce legacy weekly-reset controls, then use rolling 24h/7d caps.
    main=["development","validation","test","rising90","recent90"]
    families={"BTC":{"h":1440,"sig":sigs["failed_breakout"],"cap":(1,3)},"SOL":{"h":720,"sig":sigs["mean_revert"],"cap":(1,1)}}
    grid=[];chosen={};all_results={}
    for u,fam in families.items():
        h=fam["h"];valid=valid_for(h);out=outcomes(raw,valid,idx,h,.02,.03,.001,.0005,False);sig=np.where(valid[:,None],fam["sig"],0).astype(np.int8);cap=fam["cap"];k=int(uni[u][0])
        variants={"legacy":(sig,base_score,cap,-1,False),"rolling":(sig,base_score,cap,-1,True)}
        for freq in [1,2,3,5]:variants["rolling"+str(freq)]=(sig,base_score,(1,freq),-1,True)
        gates={"trend_align":(regime*sig>0),"countertrend":(regime*sig<0),"quiet":(sigvol<np.quantile(sigvol[(T>=START)&(T<START+365*D),k],.5)),"high_vol":(sigvol>=np.quantile(sigvol[(T>=START)&(T<START+365*D),k],.5)),"flow_confirm":(flow*sig>0),"volume_confirm":(vr>1.3),"strong_reversal":(f5*sig>sigvol*np.sqrt(5))}
        for name,gate in gates.items():variants[name]=(np.where(gate,sig,0).astype(np.int8),base_score,cap,-1,True)
        for sess in range(4):variants["session"+str(sess)]=(sig,base_score,cap,sess,True)
        # Train candidate-conditional return model on the first development year.
        tr=valid&(T>=START)&(T+h*60<START+365*D)&(sig[:,k]!=0)
        if tr.sum()>=100:
            ss=(sig[tr,k]>0).astype(int);xx=np.column_stack([features[tr,k],sig[tr,k]]);yy=out[np.flatnonzero(tr),k,ss,0]
            model=make_pipeline(StandardScaler(),Ridge(alpha=300)).fit(xx,yy)
            pred=model.predict(np.column_stack([features[:,k],sig[:,k]]))
            score=base_score.copy();score[:,k]=pred
            for threshold in [0,.0025,.005]:
                z=sig.copy();z[:,k]=np.where(pred>threshold,z[:,k],0)
                variants["net"+str(threshold)]=(z,score,cap,-1,True)
        def rr(w,name,oo=out,alloc=.5):
            z,sc,cp,se,rolling=variants[name]
            return result(w,h,z,sc,oo,u,cp,se,alloc=alloc,details=True,rolling=rolling)
        for name in variants:
            p=rr("validation",name)
            grid.append({"asset":u,"name":name,"validation":p})
        eligible=[x for x in grid if x["asset"]==u and x["name"]!="legacy" and x["validation"]["n"]>=30]
        best=max(eligible,key=lambda x:x["validation"]["ret"]-.25*x["validation"]["dd_proxy"])["name"] if eligible else "rolling"
        chosen[u]=best
        for name in dict.fromkeys(["legacy","rolling",best]):
            res={w:rr(w,name) for w in windows}
            emit("V61I_RESULT",{"asset":u,"variant":name,"results":res})
        # Alternate exits evaluated on rolling control and selected rule, not used
        # to re-select based on the final test.
        sensitivity={}
        for lab,stop,target,fee,slip,lim in [("fixed",0,0,.001,.0005,False),("tight",.01,.02,.001,.0005,False),("wide",.03,.05,.001,.0005,False),("zero_fee",.02,.03,0,.0005,False),("fee005",.02,.03,.0005,.0005,False),("fee02",.02,.03,.002,.0005,False),("fee04",.02,.03,.004,.001,False),("limit",.02,.03,.0005,.0005,True)]:
            oo=outcomes(raw,valid,idx,h,stop,target,fee,slip,lim)
            sensitivity[lab]={name:{w:rr(w,name,oo) for w in ["validation","test"]} for name in dict.fromkeys(["rolling",best])}
        # Rolling frequency and time-of-day attribution, independent of selected gate.
        diagnostics={name:{w:rr(w,name) for w in ["validation","test"]} for name in variants if name.startswith("rolling") or name.startswith("session")}
        emit("V61I_SENS",{"asset":u,"selected":best,"sensitivity":sensitivity,"frequency_session":diagnostics})
        rng=np.random.default_rng(61);a,b=bounds("test");z,sc,cp,se,rolling=variants[best];random=[]
        for _ in range(50):
            p=z.copy();p[a:b]=p[a:b][rng.permutation(b-a)]
            random.append(result("test",h,p,sc,out,u,cp,se,rolling=rolling)["ret"])
        emit("V61I_RANDOM",{"asset":u,"selected":best,"median":r(np.median(random)),"beaten_pct":r(np.mean(np.array(random)<rr("test",best)["ret"])*100)})
    emit("V61I_GRID",grid);emit("V61I_SELECTED",chosen)
if __name__=="__main__":main()
