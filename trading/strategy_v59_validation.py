"""V5.9 standardized replay and frozen forward-paper candidates; no real orders."""
import json,datetime as dt,concurrent.futures as cf
import numpy as np
from numba import njit
from strategy_v58_external import archive
def r(x):return round(float(x),5)
def emit(k,x):print(k+"="+json.dumps(x,default=lambda v:v.item() if isinstance(v,np.generic) else str(v),separators=(",",":")),flush=True)
@njit
def commission(q,p,fee,venue,size):
    if venue==1:return abs(q)/size*max(.15,.0002*p*size)
    if venue==2:return abs(q)/size*.0113
    return abs(q)*p*fee
@njit
def replay(raw,ii,F,bull,bear,pred,above100,a,b,mode,fee,slip,carry,alloc,capital,venue,sizes,fund,actual_fund,offset):
    M=raw.shape[1];cash=capital;qty=np.zeros(M);ent=np.zeros(M);ref=np.zeros(M);start=np.zeros(M,np.int64);last=np.full(M,-10000,np.int64)
    basisfee=np.zeros(M);paid=np.zeros(M);daily=np.empty((b-a)//6+1);daily[0]=capital;di=1
    peak=capital;dd=0.;gain=0.;loss=0.;fees=0.;financing=0.;n=0;wins=0;longs=0;shorts=0;skipped=0;turnover=0.;liq=0;exposure=0.
    # mode 0: V5.7 full; mode 1: V5.8 specialized; mode 2: specialized risk; mode 3: passive 50%.
    for t in range(a,b):
        i=ii[t];op=raw[i,:,0];pu,pd,sq,cr=pred[:,t,:]
        # Pay funding on positions held before the settlement hour's decisions.
        if actual_fund:
            for k in range(M):
                rate=fund[i,k]
                if np.isfinite(rate):
                    cost=qty[k]*op[k]*rate;cash-=cost;paid[k]+=cost;financing+=cost
        for k in range(M):
            if qty[k]==0:continue
            d=np.sign(qty[k]);age=t-start[k];exitnow=False
            if mode==0:
                reverse=(d==1 and bear[t,k]) or (d==-1 and bull[t,k])
                risk=sq[k] if d==-1 else cr[k]
                contrary=(d==-1 and pu[k]>pd[k]) or (d==1 and pd[k]>pu[k])
                exitnow=age>=42 or (age>=3 and ((risk>.15 and contrary) or reverse))
            elif mode!=3 and (t-a-offset)%6==0:
                exitnow=(F[t,k,6]<0 if d==1 else not bear[t,k])
                if mode==2:exitnow=exitnow or (cr[k]>.25 if d==1 else sq[k]>.25)
            if exitnow:
                px=op[k]*(1-d*slip);comm=commission(qty[k],px,fee,venue,sizes[k]);pnl=qty[k]*(px-ent[k])-comm
                cash+=pnl;net=pnl-basisfee[k]-paid[k];gain+=max(net,0);loss+=max(-net,0);n+=1;wins+=net>0;fees+=comm;turnover+=abs(qty[k])*px;qty[k]=0;last[k]=t
        eq=cash+np.sum(qty*(op-ent));gross=np.sum(np.abs(qty)*op);budget=max(0.,eq*alloc-gross)
        if eq>0:
            for k in range(M):
                if qty[k]!=0 or t==last[k]:continue
                if mode!=0 and (t-a-offset)%6!=0:continue
                if mode==3 and t!=a+offset:continue
                d=0
                if mode==0:
                    d=1 if bull[t,k] else (-1 if bear[t,k] else 0)
                    if d!=0 and (sq[k] if d==-1 else cr[k])>.25:d=0
                elif mode==3:d=1
                else:
                    d=1 if above100[t,k] and F[t,k,6]>0 else (-1 if bear[t,k] and not above100[t,k] else 0)
                    if mode==2 and d!=0 and (sq[k] if d==-1 else cr[k])>=.2:d=0
                if d==0:continue
                target=min(budget,eq*alloc/M)
                if mode==0:target*=min(1.,max(.25,.005/max(F[t,k,8],1e-8)))
                px=op[k]*(1+d*slip);q=target/px
                if venue!=0:q=np.floor(q/sizes[k])*sizes[k]
                if q<=1e-12:
                    skipped+=1;continue
                comm=commission(q,px,fee,venue,sizes[k]);cash-=comm;qty[k]=d*q;ent[k]=px;ref[k]=op[k];start[k]=t;basisfee[k]=comm;paid[k]=0;budget-=q*px;fees+=comm;turnover+=q*px;longs+=d==1;shorts+=d==-1
        exposure+=np.sum(np.abs(qty)*op)/max(cash+np.sum(qty*(op-ent)),1e-8)
        for u in range(i,i+4):
            for k in range(M):
                if qty[k]==0:continue
                d=np.sign(qty[k]);cost=0.
                if actual_fund:
                    if u!=i and np.isfinite(fund[u,k]):cost=qty[k]*raw[u,k,0]*fund[u,k]
                else:cost=abs(qty[k])*raw[u,k,0]*carry/8.
                cash-=cost;paid[k]+=cost;financing+=cost
                bad=raw[u,k,2] if d==1 else raw[u,k,1];trig=ref[k]*(1-d*(.05 if mode==0 else .08))
                liquidation=abs(qty[k])*ent[k]+qty[k]*(bad-ent[k])<=.05*abs(qty[k])*bad
                hit=(mode==0 or (mode!=3 and d==-1)) and ((d==1 and bad<=trig) or (d==-1 and bad>=trig))
                if liquidation or hit:
                    px=(bad if liquidation else (min(raw[u,k,0],trig) if d==1 else max(raw[u,k,0],trig)))*(1-d*slip)
                    comm=commission(qty[k],px,fee,venue,sizes[k]);pnl=qty[k]*(px-ent[k])-comm;cash+=pnl;net=pnl-basisfee[k]-paid[k];gain+=max(net,0);loss+=max(-net,0);n+=1;wins+=net>0;fees+=comm;turnover+=abs(qty[k])*px;qty[k]=0;last[k]=t;liq+=liquidation
            val=cash+np.sum(qty*(raw[u,:,3]-ent));peak=max(peak,val);dd=max(dd,1-val/max(peak,1e-8))
        if (t-a+1)%6==0:daily[di]=cash+np.sum(qty*(raw[i+3,:,3]-ent));di+=1
    for k in range(M):
        if qty[k]!=0:
            d=np.sign(qty[k]);px=raw[ii[b-1]+3,k,3]*(1-d*slip);comm=commission(qty[k],px,fee,venue,sizes[k]);pnl=qty[k]*(px-ent[k])-comm;cash+=pnl;net=pnl-basisfee[k]-paid[k];gain+=max(net,0);loss+=max(-net,0);n+=1;wins+=net>0;fees+=comm;turnover+=abs(qty[k])*px
    daily[di-1]=cash;dd=max(dd,1-cash/max(peak,1e-8))
    return daily[:di],np.array([dd,gain,loss,n,wins,longs,shorts,fees,financing,turnover,skipped,liq,exposure/(b-a)])
def summarize(path,z,capital):
    dr=np.diff(path)/np.maximum(path[:-1],1e-8);sd=np.std(dr);dd=1-path/np.maximum.accumulate(path)
    return {"ret":r((path[-1]/capital-1)*100),"hourly_dd":r(z[0]*100),"daily_dd":r(dd.max()*100),"sharpe":r(np.mean(dr)/sd*np.sqrt(365)) if sd else None,"pf":r(z[1]/z[2]) if z[2]>0 else None,"n":int(z[3]),"wins":int(z[4]),"longs":int(z[5]),"shorts":int(z[6]),"fees":r(z[7]),"funding":r(z[8]),"turnover":r(z[9]/capital),"skipped":int(z[10]),"liquidation_proxy":int(z[11]),"exposure":r(z[12]*100)}
def validate(raw,ii,times,windows,F,bull,bear,models,ASSETS,OLD,END,H,D):
    # Prior completed candles only.
    c=raw[:,:,3];ma100=np.array([c[i-2400:i].mean(axis=0) for i in ii]);above100=c[ii-1]>ma100
    main=["older_holdout","development","validation","test","rising90","recent90"];folds=[k for k in windows if k.startswith("fold")]
    fund=np.full(raw.shape[:2],np.nan);warm=int(times[0]-ii[0]*H)
    # Public Binance archive is an external signed funding proxy, not US venue settlement history.
    months=[];a=dt.datetime.fromtimestamp(OLD,dt.timezone.utc);b=dt.datetime.fromtimestamp(END,dt.timezone.utc);y,m=a.year,a.month
    while (y,m)<=(b.year,b.month):
        months.append(f"{y:04d}-{m:02d}");m+=1
        if m==13:y+=1;m=1
    errors=0
    with cf.ThreadPoolExecutor(max_workers=12) as pool:
        for asset,kind,month,rows,err in pool.map(lambda q:archive(*q),[(a,m,"fundingRate") for a in ASSETS for m in months]):
            errors+=err is not None;k=list(ASSETS).index(asset)
            for t,v in rows:
                i=(t-warm)//H
                if 0<=i<len(fund):fund[i,k]=v
    emit("V59_FUNDING",{"rows":{a:int(np.isfinite(fund[:,k]).sum()) for k,a in enumerate(ASSETS)},"archive_errors":errors,"missing_not_imputed":True,"note":"Binance funding proxy only; omitted unavailable funding events in signed replay"})
    names={"adaptive":0,"specialized":1,"specialized_risk":2,"passive":3}
    def run(w,k,fee=.001,slip=.001,carry=.0001,alloc=.5,capital=1000,venue=0,actual=False,offset=0):
        a,b=windows[w];aa=(a-OLD)//(4*H);bb=(b-OLD)//(4*H);sizes=np.array([.01,.1,5.] if venue==1 else [.01,.5,5.])
        path,z=replay(raw,ii,F,bull,bear,np.stack(models[w]),above100,aa,bb,names[k],fee,slip,carry,alloc,capital,venue,sizes,fund,actual,offset)
        return summarize(path,z,capital),path,z
    base={};paths={}
    for k in names:
        base[k]={}
        for w in windows:
            v,p,z=run(w,k);base[k][w]=v;paths[k,w]=p
    emit("V59_A",base)
    # Fixed strategy rules; fee grid and approximate break-even crossing on same windows.
    grid={}
    for k in ["adaptive","specialized","specialized_risk"]:
        grid[k]={}
        for f in [0,.0002,.0005,.001,.002,.003,.004,.006,.009]:
            grid[k][str(f)]={w:run(w,k,fee=f)[0]["ret"] for w in main+folds}
    def breakeven(vals,w):
        pairs=sorted((float(f),v[w]) for f,v in vals.items());positive=[(f,x) for f,x in pairs if x>=0]
        if not positive:return None
        f,x=positive[-1]
        for g,y in pairs:
            if g>f and y<0:return r((f+(g-f)*x/(x-y))*100)
        return ">=0.9%"
    emit("V59_B",{"grid":grid,"break_even_fee_pct_per_side":{k:{w:breakeven(v,w) for w in main} for k,v in grid.items()}})
    # Daily P&L attribution by lagged BTC trend (not causal attribution).
    diag={}
    for k in ["adaptive","specialized","specialized_risk"]:
        diag[k]={}
        for w in main:
            p=paths[k,w];a,b=windows[w];aa=(a-OLD)//(4*H);reg=F[aa:aa+6*(len(p)-1):6,0,6];dr=np.diff(p)/np.maximum(p[:-1],1e-8)
            diag[k][w]={label:{"days":int(m.sum()),"mean_daily_pct":r(dr[m].mean()*100) if m.any() else None,"sum_daily_pct":r(dr[m].sum()*100)} for label,m in [("btc_above50",reg>0),("btc_below50",reg<=0)]}
    emit("V59_C",diag)
    # 50/50 capital sleeve split, no netting/rebalancing. Daily combined equity.
    blends={}
    for weight in [.25,.5,.75]:
        blends[str(weight)]={}
        for w in windows:
            p=paths["adaptive",w]*weight+paths["specialized",w]*(1-weight);dr=np.diff(p)/p[:-1];sd=dr.std()
            blends[str(weight)][w]={"ret":r((p[-1]/1000-1)*100),"daily_dd":r((1-p/np.maximum.accumulate(p)).max()*100),"sharpe":r(dr.mean()/sd*np.sqrt(365)) if sd else None}
    emit("V59_D",blends)
    venues={}
    for k in ["adaptive","specialized"]:
        venues[k]={}
        for venue,label in [(1,"coinbase_assumed"),(2,"kraken_published")]:
            venues[k][label]={str(cap):{w:run(w,k,venue=venue,capital=cap)[0] for w in main[:4]} for cap in [1000,3000,10000]}
    emit("V59_E",venues)
    stresses={}
    for k in ["adaptive","specialized","specialized_risk"]:
        stresses[k]={}
        for name,kwargs in [("base",{}),("double_slippage",{"slip":.002}),("high_funding",{"carry":.0005}),("combined_stress",{"fee":.004,"slip":.003,"carry":.0005}),("signed_external_funding",{"actual":True}),("entry_shift_4h",{"offset":1}),("entry_shift_12h",{"offset":3})]:
            stresses[k][name]={w:run(w,k,**kwargs)[0] for w in main[:4]}
    emit("V59_F",stresses)
    # Paired 30-day block bootstrap on eight nonoverlapping 180-day folds;
    # descriptive, not a confidence guarantee under nonstationarity.
    rng=np.random.default_rng(59);boot={}
    for k in ["adaptive","specialized","specialized_risk"]:
        blocks=[]
        for w in folds:
            p=paths[k,w];d=np.diff(np.log(np.maximum(p,1e-8)))
            blocks.extend([d[j:j+30].sum() for j in range(0,len(d)-29,30)])
        arr=np.array(blocks);x=np.expm1(rng.choice(arr,size=(2000,6),replace=True).sum(axis=1))*100
        boot[k]={"blocks":len(arr),"p05":r(np.quantile(x,.05)),"median":r(np.median(x)),"p95":r(np.quantile(x,.95)),"positive_pct":r(np.mean(x>0)*100)}
    emit("V59_BOOT",boot)
    manifest={"version":"5.9","frozen_before_forward_data":True,"research_cutoff_utc":dt.datetime.fromtimestamp(END,dt.timezone.utc).isoformat(),"candidates":["adaptive","specialized"],"control":"passive","capital":3000,"allocation_cap_at_entry":.5,"fee_per_side":.001,"slippage_per_side":.001,"funding_stress_per_8h":.0001,"decision_frequency":{"adaptive":"4h","specialized":"24h"},"no_real_orders":True,"forward_status":"not_started","minimum_forward_days":90,"note":"Freeze both predeclared candidates; no parameter selection from forward results; shared replay is harmonized not exact replication."}
    with open("v59_forward_manifest.json","w") as f:json.dump(manifest,f,indent=2)
    emit("V59_G",manifest)
