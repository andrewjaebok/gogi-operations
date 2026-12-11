"""V6.5-I: trade-level profitability and execution sensitivity, minute execution, 15-minute decisions, public Binance futures data only."""
import concurrent.futures as cf,csv,datetime as dt,io,json,urllib.request,zipfile
import numpy as np
from numba import njit
from sklearn.linear_model import Ridge
from strategy_v65_models import fit_predict,evaluate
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
def outcomes(raw,valid,idx,h,stop,target,fee,slip,limit,scale):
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
                    stop0=min(.06,max(.005,stop*scale[t,k])) if stop>0 else 0.
                    tr=ent*(1-d*stop0)
                    if stop>0 and ((d==1 and lo<=tr) or (d==-1 and hi>=tr)):
                        px=min(op,tr) if d==1 else max(op,tr);duration=u-i+1;break
                    target0=min(.10,max(.0075,target*scale[t,k])) if target>0 else 0.
                    tr=ent*(1+d*target0)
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
        z["mean_win"]=r(gain/wins) if wins else None
        z["mean_loss"]=r(-loss/int((rec[:,3]<0).sum())) if loss else None
        z["payoff"]=r(z["mean_win"]/abs(z["mean_loss"])) if z["mean_win"] is not None and z["mean_loss"] else None
        z["expectancy"]=r((eq-1000)/n) if n else None
        if details:
            z["directions"]={str(i):{"n":int(m.sum()),"wins":int((rec[m,3]>0).sum()),"pnl":r(rec[m,3].sum())} for i in [-1,1] for m in [rec[:,2]==i]}
            z["sessions"]={str(i):{"n":int(m.sum()),"pnl":r(rec[m,3].sum())} for i in range(4) for m in [(rec[:,0].astype(np.int64)//3600%24)//6==i]}
            z["weekday"]={str(i):{"n":int(m.sum()),"pnl":r(rec[m,3].sum())} for i in range(7) for m in [(rec[:,0].astype(np.int64)//86400+3)%7==i]}
        return z
    emit("V65I_DATA",{"start":int(common[0]),"end":int(common[-1]+60),"minute_bars":len(common),"decision_bars":N,"history_coverage_pct":r(history.mean()*100),"gaps":int(np.sum(np.diff(common)!=60)),"errors":errors,"venue":"Binance USD-M futures public archive; not execution venue"})





    h=720;k=2;valid=valid_for(h);sig=np.where(valid[:,None],sigs["mean_revert"],0).astype(np.int8)
    ones=np.ones_like(sigvol)
    # V6.3 short fixed and neutral wide controls, V6.4 persistent router.
    prev=np.full_like(regime,2);prev[96:]=regime[:-96]
    state=np.where(regime==prev,regime,2)
    route=np.where(((state==-1)&(sig==-1))|((state==0)&(sig!=0)),sig,0).astype(np.int8)
    def build(fee,slip,limit=False):
        return {"fixed":outcomes(raw,valid,idx,h,0,0,fee,slip,limit,ones),"wide":outcomes(raw,valid,idx,h,.03,.05,fee,slip,limit,ones)}
    base=build(.001,.0005)
    families={"short":(np.where(sig==-1,sig,0).astype(np.int8),"fixed"),"neutral":(np.where(regime==0,sig,0).astype(np.int8),"wide"),"route":(route,"route")}
    def getout(mode,oo):
        if mode=="route":return np.where((state==0)[:,:,None,None],oo["wide"],oo["fixed"])
        return oo[mode]
    X=np.column_stack([features[:,k],sig[:,k],regime[:,k],state[:,k],np.sin(2*np.pi*(T%86400)/86400),np.cos(2*np.pi*(T%86400)/86400)])
    session=(T//3600%24)//6==2
    predictions={};metrics={}
    for family,(ss,mode) in families.items():
        out=getout(mode,base);sides=(ss[:,k]>0).astype(int);ix=np.arange(N)
        y=out[ix,k,sides,0];adverse=out[ix,k,sides,2]
        eligible=valid&session&(ss[:,k]!=0)&(out[ix,k,sides,3]>0)
        predictions[family]={};metrics[family]={}
        for w,(a,b) in windows.items():
            cutoff=windows["test"][0] if w in ["rising90","recent90"] else a
            p,net,risk,info=fit_predict(X,y,adverse,T,eligible,cutoff,h*60,.03)
            predictions[family][w]=(p,net,risk)
            metrics[family][w]={"training":info,"evaluation":evaluate(p,net,risk,y,adverse,eligible&(T>=a)&(T+h*60<b),.03)}
    emit("V65I_PREDICTION",metrics)
    variants={"control":("control",0),"confirm":("confirm",0)}
    for q in [.4,.5,.6,.7,.8]:variants["prob"+str(q)]=("prob",q)
    for q in [0,.0025,.005]:variants["net"+str(q)]=("net",q)
    for q in [.15,.25,.35]:variants["risk"+str(q)]=("risk",q)
    variants["combined"]=("combined",0)
    def signal(w,family,name):
        ss=families[family][0].copy();p,net,risk=predictions[family][w];typ,cut=variants[name];gate=np.ones(N,bool)
        if typ=="prob":gate=p>=cut
        elif typ=="net":gate=net>cut
        elif typ=="risk":gate=risk<cut
        elif typ=="combined":gate=(p>=.5)&(net>0)&(risk<.25)
        elif typ=="confirm":gate=(f15[:,k]*ss[:,k]>0)
        ss[:,k]=np.where(gate,ss[:,k],0)
        return ss
    def rr(w,family,n,oo=base,alloc=.5):
        return result(w,h,signal(w,family,n),base_score,getout(families[family][1],oo),"SOL",(1,1),2,alloc=alloc,details=True)
    grid={family:{n:rr("validation",family,n) for n in variants} for family in families}
    emit("V65I_GRID",grid)
    chosen=[]
    for family in families:
        chosen.extend([(family,"control"),(family,"confirm")])
        eligible_names=[n for n in variants if n not in ["control","confirm"] and grid[family][n]["n"]>=15]
        if eligible_names:chosen.append((family,max(eligible_names,key=lambda n:grid[family][n]["ret"]-.25*grid[family][n]["dd_proxy"])))
        for typ in ["prob","net","risk"]:
            elig=[n for n in eligible_names if n.startswith(typ)]
            if elig:
                pair=(family,max(elig,key=lambda n:grid[family][n]["ret"]-.25*grid[family][n]["dd_proxy"]))
                if pair not in chosen:chosen.append(pair)
    emit("V65I_SELECTED",chosen)
    costs={str(f):build(f,.0005) for f in [0,.0005,.002,.004]}
    costs["stress"]=build(.004,.001)
    costs["passive_proxy"]=build(.0005,.0005,True)
    for family,n in chosen:
        res={w:rr(w,family,n) for w in windows}
        stress={lab:{w:rr(w,family,n,oo) for w in ["validation","test"]} for lab,oo in costs.items()}
        stress["size25"]={w:rr(w,family,n,alloc=.25) for w in ["validation","test"]}
        rng=np.random.default_rng(65);a,b=bounds("test");ss=signal("test",family,n);oo=getout(families[family][1],base)
        # Same candidate family, random rejection with equivalent signal count per side.
        orig=families[family][0];random=[]
        for _ in range(50):
            z=np.zeros_like(ss)
            for d in [-1,1]:
                ids=np.flatnonzero((orig[a:b,k]==d)&session[a:b])+a
                count=int(np.sum((ss[a:b,k]==d)&session[a:b]))
                if count:z[rng.choice(ids,size=count,replace=False),k]=d
            random.append(result("test",h,z,base_score,oo,"SOL",(1,1),2)["ret"])
        emit("V65I_RESULT",{"family":family,"name":n,"results":res,"stress":stress,"random_median":r(np.median(random)),"random_beaten_pct":r(100*np.mean(np.array(random)<res["test"]["ret"]))})
if __name__=="__main__":main()
