"""V6.8 intraday-only duration/frequency screen. Public minute price proxies.
No orders, no keys. Selection on validation only; all historical periods reused."""
import numpy as np, csv, sys, concurrent.futures as cf, datetime as dt, json
from numba import njit
from strategy_v64_intraday import get_month,START,END,D
DURATIONS=[1,3,5,10,15,30,45,60,120,180,240,360,480,720]
CAPS=[1,2,3,5,10,20,0,-1] # 0 unrestricted, -1 one per rolling 7 days
BALANCES=[50,100,250,500,1000,2000,3000,5000]
def emit(k,v):print(k+"="+json.dumps(v,allow_nan=False,separators=(",",":")),flush=True)
@njit
def ext(x,h,high):
    # forward window [i,i+h), NaN-free input, monotone deque
    n=len(x);out=np.zeros(n);q=np.empty(n,np.int64);head=tail=0
    for i in range(n-1,-1,-1):
        while head<tail and q[head]>=i+h:head+=1
        while head<tail and ((x[q[tail-1]]<=x[i]) if high else (x[q[tail-1]]>=x[i])):tail-=1
        q[tail]=i;tail+=1;out[i]=x[q[head]]
    return out
@njit
def passive_entries(op,hi,lo,cl,h):
    n=len(op);ent=np.zeros((n,2));fill=np.full((n,2),-1,np.int64)
    for i in range(1,n-h):
        for s in range(2):
            d=2*s-1;p=cl[i-1]*(1-d*.0005)
            for u in range(i,min(i+5,i+h)):
                if (d==1 and lo[u]<p*.9998) or (d==-1 and hi[u]>p*1.0002):
                    ent[i,s]=p;fill[i,s]=u;break
    return ent,fill
@njit
def replay(ids,dirs,T,op,hi,lo,cl,high,low,h,a,b,cap,capital,alloc,lot,fee,flat,slip,carry,limit,ent,fill,details):
    eq=capital;peak=capital;dd=0.;n=wins=losses=attempts=reject=unfilled=0
    gw=gl=gain=loss=fees=slippage=funding=turnover=0.;nexti=a
    # Entries only, rolling frequency. No forced end-of-window exit.
    hist=np.empty(len(ids),np.int64)
    ndays=(T[b-1]//86400-T[a]//86400)+1 if b>a else 1
    daily=np.zeros(ndays);day0=T[a]//86400 if b>a else 0
    start=np.searchsorted(ids,a);end=np.searchsorted(ids,b)
    for z in range(start,end):
        i=ids[z];d=dirs[z]
        if i<nexti or i+h>=b:continue
        if cap>0 and n>=cap and T[i]-hist[n-cap]<86400:continue
        if cap==-1 and n>0 and T[i]-hist[n-1]<7*86400:continue
        if eq<=0:break
        attempts+=1
        ref=op[i];px=ref*(1+d*slip);u=i
        if limit:
            si=(d+1)//2;u=fill[i,si]
            if u<0:unfilled+=1;nexti=min(i+5,i+h);continue
            px=ent[i,si]
        q=np.floor((eq*alloc/px)/lot+1e-10)*lot
        if q<lot:reject+=1;continue
        f0=q*px*fee+q/lot*flat
        if q*px+f0>eq:reject+=1;continue
        ex=i+h;xr=op[ex];xp=xr*(1-d*slip);f1=q*xp*fee+q/lot*flat
        # conservative financing proxy both directions; short durations charged pro rata
        fin=q*px*carry*(ex-u)/480
        # P&L benchmark at signal open, so passive price improvement may be negative slippage.
        gp=d*q*(xr-ref);sl=d*q*(px-ref)+d*q*(xr-xp)
        pnl=gp-sl-f0-f1-fin
        bad=low[i] if d==1 else high[i]
        # full horizon extremes includes pre-fill candles; conservative adverse proxy.
        worst=eq-f0-fin+d*q*(bad-px)
        dd=max(dd,1-worst/max(peak,1e-9))
        eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/max(peak,1e-9))
        gw+=max(gp,0.);gl+=max(-gp,0.);gain+=max(pnl,0.);loss+=max(-pnl,0.)
        fees+=f0+f1;slippage+=sl;funding+=fin;turnover+=q*(px+xp)
        hist[n]=T[i];n+=1;wins+=pnl>0;losses+=pnl<0
        if details:daily[T[ex]//86400-day0]+=pnl
        nexti=ex+1
    days=(T[b-1]-T[a]+60)/86400 if b>a else 1.
    pos=neg=0;worstday=0.;dayeq=capital
    if details:
        for p in daily:
            pos+=p>0;neg+=p<0;worstday=min(worstday,p/max(dayeq,1e-9));dayeq+=p
    return np.array([100*(eq/capital-1),eq-capital,100*dd,n,wins,losses,gain,loss,gw,gl,fees,slippage,funding,turnover,attempts,reject,unfilled,days,n/max(days,1e-9),100*(max(eq/capital,1e-12)**(1/max(days,1e-9))-1),eq-capital-6*days/30.4375,pos,neg,100*worstday])
KEYS=["ret","net","dd_proxy","n","wins","losses","gain","loss","gross_wins","gross_losses","fees","slippage","funding","turnover","attempts","min_rejections","unfilled","days","trades_day","geometric_daily_pct","after_host","positive_exit_days","negative_exit_days","worst_realized_day_pct"]
def metrics(v):
    z=dict(zip(KEYS,map(float,v)));z.update(pf=z["gain"]/z["loss"] if z["loss"] else None,payoff=(z["gain"]/z["wins"])/(z["loss"]/z["losses"]) if z["wins"] and z["losses"] and z["loss"] else None,win_rate=100*z["wins"]/z["n"] if z["n"] else None)
    gross=z["gross_wins"]-z["gross_losses"];cost=z["fees"]+z["funding"]+z["slippage"];z["cost_share"]=100*cost/gross if gross>0 else None
    if abs(gross-cost-z["net"])>1e-5:raise RuntimeError("P&L reconciliation")
    return z
def main(asset):
    months=[f"{y:04d}-{m:02d}" for y in range(2023,2027) for m in range(1,13) if "2023-09"<=f"{y:04d}-{m:02d}"<"2026-12"]
    names=list(dict.fromkeys([asset,"BTC"]));chunks={k:[] for k in names};errors=[]
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for a,m,arr,e in pool.map(lambda x:get_month(*x),[(a,m) for a in names for m in months]):
            if e:errors.append([a,m,e])
            chunks[a].append(arr)
    if errors:raise RuntimeError(str(errors))
    data={k:np.concatenate(v) for k,v in chunks.items()};del chunks
    raw=data[asset];T=raw[:,0].astype(np.int64)
    if np.any(np.diff(T)!=60) or not np.array_equal(T,data["BTC"][:,0].astype(np.int64)):raise RuntimeError("minute archive gap")
    op,hi,lo,c,vol,buy=raw[:,1:].T;bc=data["BTC"][:,4];N=len(T);j=np.maximum(0,np.arange(N)-1)
    def rr(k,x=c):return x[j]/x[np.maximum(0,j-k)]-1
    def mean(x,k):
        cs=np.r_[0.,np.cumsum(x)];return (cs[j+1]-cs[np.maximum(0,j+1-k)])/np.minimum(j+1,k)
    f1,f5,f15,f60,f240=map(rr,[1,5,15,60,240])
    lr=np.diff(np.log(c),prepend=np.log(c[0]));sv=np.sqrt(np.maximum(1e-12,mean(lr**2,240)-mean(lr,240)**2))
    z5=f5/(sv*np.sqrt(5));z15=f15/(sv*np.sqrt(15));z60=f60/(sv*np.sqrt(60))
    m20=c[j]/mean(c,20*1440)-1;m50=c[j]/mean(c,50*1440)-1;btc=rr(4320,bc)
    regime=np.where((m20>0)&(m50>0)&(btc>0),1,np.where((m20<0)&(m50<0)&(btc<0),-1,0))
    flow=2*mean(buy,15)/np.maximum(mean(vol,15),1e-10)-1;vr=mean(vol,5)/np.maximum(mean(vol,240),1e-10)
    prevhi=ext(hi[::-1].copy(),60,True)[::-1];prevlo=ext(lo[::-1].copy(),60,False)[::-1]
    bh=prevhi[np.maximum(0,j-5)];bl=prevlo[np.maximum(0,j-5)]
    past=c[np.maximum(0,j-5)];cur=c[j]
    fh=prevhi[np.maximum(0,j-6)];fl=prevlo[np.maximum(0,j-6)]
    signals={
      "micro_momentum":np.where((abs(z5)>1.5)&(f1*z5>0)&(f15*z5>0),np.sign(z5),0),
      "micro_reversal":np.where((abs(z5)>2)&(f1*z5<0),-np.sign(z5),0),
      "medium_momentum":np.where((abs(z15)>1.5)&(f5*z15>0)&(f60*z15>0),np.sign(z15),0),
      "mean_revert15":np.where((abs(z15)>2)&(f1*z15<0),-np.sign(z15),0),
      "mean_revert60":np.where((abs(z60)>2)&(f5*z60<0),-np.sign(z60),0),
      "breakout":np.where((cur>bh)&(vr>1.3),1,np.where((cur<bl)&(vr>1.3),-1,0)),
      "failed_breakout":np.where((past>fh)&(cur<fh)&(f1<0),-1,np.where((past<fl)&(cur>fl)&(f1>0),1,0)),
      "flow_reversal":np.where((abs(flow)>.2)&(flow*f15<0)&(flow*f1>0),np.sign(flow),0)}
    warm=np.arange(N)>=50*1440
    # Decisions use prior completed candles, including prior-close limit price.
    groups={}
    for name,sig in signals.items():
        for direction in ["long","short","both","aligned"]:
            mask=(sig!=0)&warm
            if direction=="long":mask&=sig==1
            elif direction=="short":mask&=sig==-1
            elif direction=="aligned":mask&=sig==regime
            for step in [1,5,15]:
                ix=np.flatnonzero(mask&((T//60)%step==0))
                groups[(name,direction,step)]=(ix,sig[ix].astype(np.int8))
    control=signals["mean_revert60"];ix=np.flatnonzero(warm&(control==-1)&((T//60)%15==0)&((T//3600%24)//6==2))
    groups[("v63_control","short",15)]=(ix,control[ix].astype(np.int8))
    windows={"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,int(T[-1]+60))}
    for a in range(START,END-180*D,180*D):
        if a+180*D<=T[-1]+60:windows["fold_"+dt.datetime.fromtimestamp(a,dt.timezone.utc).strftime("%Y-%m-%d")]=(a,a+180*D)
    bounds={w:tuple(int(np.searchsorted(T,t)) for t in ab) for w,ab in windows.items()}
    kr={"BTC":.0001,"ETH":.001,"SOL":.1}[asset];cb={"BTC":.01,"ETH":.1,"SOL":5.}[asset]
    venues={"kraken_flat":(kr,0.,.0113,.001,.0001,500),"coinbase_flat_0.5":(cb,0.,.5,.001,.0001,3000)}
    stress={"kraken_pct25":(kr,.0025,0.,.001,.0001),"kraken_stress":(kr,.004,0.,.003,.0005),"coinbase_flat_0.1":(cb,0.,.1,.001,.0001),"coinbase_flat_1":(cb,0.,1.,.001,.0001),"coinbase_stress":(cb,.004,0.,.003,.0005)}
    emptyent=np.zeros((1,2));emptyfill=np.zeros((1,2),np.int64)
    screen=[];detail=[]
    emit("V68_DATA",{"asset":asset,"minutes":N,"start":int(T[0]),"end":int(T[-1]+60),"gaps":0,"groups":len(groups),"windows":windows})
    def run(key,h,cap,w,lot,fee,flat,slip,carry,capital,alloc,hh,ll,limit=False,ent=emptyent,fill=emptyfill,details=False):
        ids,ds=groups[key];a,b=bounds[w]
        return metrics(replay(ids,ds,T,op,hi,lo,c,hh,ll,h,a,b,cap,float(capital),alloc,lot,fee,flat,slip,carry,limit,ent,fill,details))
    for h in DURATIONS:
        hh=ext(hi,h,True);ll=ext(lo,h,False)
        for venue,(lot,fee,flat,slip,carry,capital) in venues.items():
            for key in groups:
                if key[0]=="v63_control" and h!=720:continue
                for cap in ([-1] if key[0]=="v63_control" else CAPS):
                    z=run(key,h,cap,"validation",lot,fee,flat,slip,carry,capital,.5,hh,ll)
                    screen.append(dict(asset=asset,venue=venue,signal=key[0],direction=key[1],step=key[2],h=h,cap=cap,capital=capital,allocation=.5,period="validation",execution="market",**z))
        emit("V68_PROGRESS",{"asset":asset,"h":h,"screen_rows":len(screen)})
    # Validation-only shortlist: one best per duration/venue, plus top active and
    # top low-frequency per venue. At least 30 trades, prefer positive risk-adjusted.
    selected={}
    def add(row,label):
        key=(row["venue"],row["signal"],row["direction"],row["step"],row["h"],row["cap"])
        selected.setdefault(key,[]).append(label)
    def score(z):return z["ret"]-.5*z["dd_proxy"]
    for venue in venues:
        rows=[z for z in screen if z["venue"]==venue and z["n"]>=30 and z["signal"]!="v63_control"]
        for h in DURATIONS:
            pool=[z for z in rows if z["h"]==h]
            if pool:add(max(pool,key=score),"duration_best")
        for label,pool in [("active",[z for z in rows if z["trades_day"]>=1]),("low_frequency",[z for z in rows if z["trades_day"]<1])]:
            for z in sorted(pool,key=score,reverse=True)[:3]:add(z,label)
        for z in screen:
            if z["venue"]==venue and z["signal"]=="v63_control":add(z,"control")
    emit("V68_SCREEN",{"asset":asset,"rows":len(screen),"positive_30":sum(z["ret"]>0 and z["n"]>=30 for z in screen),"active_positive_30":sum(z["ret"]>0 and z["n"]>=30 and z["trades_day"]>=1 for z in screen),"shortlisted":len(selected)})
    for h in DURATIONS:
        hh=ext(hi,h,True);ll=ext(lo,h,False);ent,fill=passive_entries(op,hi,lo,c,h)
        for (venue,signal,direction,step,hold,cap),labels in selected.items():
            if hold!=h:continue
            key=(signal,direction,step);lot,fee,flat,slip,carry,capital=venues[venue]
            def save(w,vname,params,bal,alloc,limit=False):
                l,f,fl,sl,car=params
                z=run(key,h,cap,w,l,f,fl,sl,car,bal,alloc,hh,ll,limit,ent,fill,True)
                detail.append(dict(asset=asset,venue=vname,selection_venue=venue,signal=signal,direction=direction,step=step,h=h,cap=cap,capital=bal,allocation=alloc,period=w,execution="passive_proxy" if limit else "market",labels=";".join(labels),**z))
                return z
            base={w:save(w,venue,(lot,fee,flat,slip,carry),capital,.5) for w in windows}
            # Account/fee sensitivity only after validation selection; no re-selection on test.
            for w in ["development","validation","test"]:
                for bal in BALANCES:
                    if bal!=capital:save(w,venue,(lot,fee,flat,slip,carry),bal,.5)
                for alloc in [.25,.75]:save(w,venue,(lot,fee,flat,slip,carry),capital,alloc)
                save(w,venue,(lot,fee,flat,slip,carry),capital,.5,True)
                for name,params in stress.items():
                    if name.startswith(venue.split("_")[0]):save(w,name,params,capital,.5)
            def compact(z):
                ks=["ret","net","dd_proxy","n","trades_day","geometric_daily_pct","pf","payoff","win_rate","fees","funding","slippage","cost_share","min_rejections","unfilled","after_host"]
                return {k:round(z[k],5) if z[k] is not None else None for k in ks}
            emit("V68_RESULT",{"asset":asset,"venue":venue,"signal":signal,"direction":direction,"step":step,"h":h,"cap":cap,"labels":labels,"periods":{w:compact(z) for w,z in base.items()},"fold_positive":sum(z["ret"]>0 for w,z in base.items() if w.startswith("fold_")),"fold_count":sum(w.startswith("fold_") for w in base)})
    for name,rows in [("screen",screen),("detail",detail)]:
        if rows:
            with open(f"v68_{asset}_{name}.csv","w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    emit("V68_DONE",{"asset":asset,"screen_rows":len(screen),"detail_rows":len(detail),"no_real_orders":True,"limitations":["fixed time exits; no stop/target optimization","minute candles not order book","passive penetration proxy, same flat commission, no queue model","single position per asset experiment; no cross-asset shared capital","adverse intratrade drawdown estimate; daily realized not marked","all historical windows reused","funding proxy; unverified fees and margin","no forced fills or real orders"]})
if __name__=="__main__":main(sys.argv[1])
