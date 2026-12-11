"""V6.10 research screen: 21 predeclared candle/flow playbooks and session diagnostics.
No V7 training, no account access, no trading. Fixed exits for comparable screen;
barrier path diagnostics are not executable returns. All windows reused."""
import numpy as np,csv,sys,concurrent.futures as cf,datetime as dt,json
from zoneinfo import ZoneInfo
from numba import njit
from strategy_v68_intraday import get_month,START,END,D,ext,replay,metrics,emit
@njit
def ema(x,n):
    z=x.copy();a=2/(n+1)
    for i in range(1,len(x)):z[i]=a*x[i]+(1-a)*z[i-1]
    return z
@njit
def barrier(ids,dirs,op,hi,lo,h,a,b,target,stop):
    win=loss=timeout=0;fav=adv=0.;n=0;elapsed=0.
    for k in range(np.searchsorted(ids,a),np.searchsorted(ids,b)):
        i=ids[k];d=dirs[k]
        if i+h>=b:continue
        p=op[i];best=worst=0.;result=0;age=h
        for u in range(i,i+h):
            f=(hi[u]/p-1) if d==1 else (1-lo[u]/p)
            v=(1-lo[u]/p) if d==1 else (hi[u]/p-1)
            best=max(best,f);worst=max(worst,v)
            if result==0:
                if v>=stop:result=-1;age=u-i+1
                elif f>=target:result=1;age=u-i+1
        win+=result==1;loss+=result==-1;timeout+=result==0;n+=1;fav+=best;adv+=worst;elapsed+=age
    return np.array([n,win,loss,timeout,100*fav/max(n,1),100*adv/max(n,1),elapsed/max(n,1)])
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

    # Every feature uses completed minute bars; evaluate on 5-minute boundaries.
    ix=np.flatnonzero(warm&((T//60)%5==0));p=c[j[ix]];ts=T[ix]
    def lag(x,k):return x[np.maximum(0,ix-k)]
    def at(x):return x[ix]
    def prev_range(k,offset=0):
        a=ext(hi[::-1].copy(),k,True)[::-1];b=ext(lo[::-1].copy(),k,False)[::-1]
        q=np.maximum(0,ix-1-offset);return a[q],b[q]
    H60,L60=prev_range(60,5);H240,L240=prev_range(240,5)
    H15,L15=prev_range(15,5);Hprev,Lprev=prev_range(60,15)
    # Approximate session VWAP from minute typical price times base volume;
    # not exact quote-volume VWAP. Reset at UTC midnight.
    day=(T//86400).astype(np.int64);starts=np.searchsorted(day,day)
    cv=np.r_[0.,np.cumsum(vol)];cp=np.r_[0.,np.cumsum(vol*(hi+lo+c)/3)]
    vwap=(cp[ix]-cp[starts[ix]])/np.maximum(cv[ix]-cv[starts[ix]],1e-12)
    # At exact midnight there is no completed current-session candle.
    vwap_valid=ix>starts[ix];vwap=np.where(vwap_valid,vwap,p)
    e60=ema(c,60)[j[ix]];e240=ema(c,240)[j[ix]]
    atr=mean(np.maximum(hi-lo,np.maximum(abs(hi-c[j]),abs(lo-c[j]))),60)[ix]
    volrel=at(vr);r5=at(f5);r15=at(f15);r60=at(f60);r240=at(f240)
    up=(r240>0)&(p>e240);dn=(r240<0)&(p<e240)
    trend=np.where(up,1,np.where(dn,-1,0));reversal=np.sign(r5);near=lambda x:abs(p-x)<=atr*2
    def both(a,b):return np.where(a,1,np.where(b,-1,0))
    s={}
    s["01_mtf_pullback"]=np.where((trend*r15<0)&(trend*r5>0),trend,0)
    s["02_vwap_pullback"]=both(vwap_valid&up&near(vwap)&(p>vwap)&(r5>0),vwap_valid&dn&near(vwap)&(p<vwap)&(r5<0))
    s["03_ema_pullback"]=both(up&near(e60)&(p>e60)&(r5>0),dn&near(e60)&(p<e60)&(r5<0))
    # Break above pre-break 60m level 10m ago, retest in last five minutes.
    brh,brl=prev_range(60,15);p10=c[np.maximum(0,ix-11)]
    recenthi,recentlo=prev_range(5,0)
    s["04_break_retest"]=both((p10>brh)&(recentlo<=brh+atr)&(p>brh)&(r5>0),(p10<brl)&(recenthi>=brl-atr)&(p<brl)&(r5<0))
    s["05_donchian"]=both((p>H240)&(volrel>1.3),(p<L240)&(volrel>1.3))
    s["06_acceleration"]=both(up&(at(z5)>1.5)&(r15>0)&(volrel>1.5),dn&(at(z5)<-1.5)&(r15<0)&(volrel>1.5))
    ranged=abs(r240)<2*at(sv)*np.sqrt(240)
    s["07_range_bounce"]=both(ranged&(abs(p-L60)<2*atr)&(r5>0),ranged&(abs(p-H60)<2*atr)&(r5<0))
    s["08_sweep_reclaim"]=both((recentlo<L60)&(p>L60)&(r5>0),(recenthi>H60)&(p<H60)&(r5<0))
    s["09_vwap_reversion"]=both(vwap_valid&ranged&(p<vwap-4*atr)&(r5>0),vwap_valid&ranged&(p>vwap+4*atr)&(r5<0))
    mid=mean(c,120)[ix];sd=np.sqrt(np.maximum(0,mean(c*c,120)[ix]-mid*mid))
    s["10_bollinger_reversal"]=both((p<mid-2*sd)&(r5>0),(p>mid+2*sd)&(r5<0))
    s["11_failed_breakout"]=both((p10<Lprev)&(p>Lprev)&(r5>0),(p10>Hprev)&(p<Hprev)&(r5<0))
    s["12_exhaustion"]=both((at(z60)<-3)&(r5>0)&(volrel>1.5),(at(z60)>3)&(r5<0)&(volrel>1.5))
    # Opening-range references: 00 UTC, London 08 local, NY 09:30 local.
    # Actual timezone offsets, weekday only for equity-session references.
    for sid,zone,hh,mm in [("13_utc_orb","UTC",0,0),("14_london_orb","Europe/London",8,0),("15_ny_orb","America/New_York",9,30)]:
        side=np.zeros(len(ix),np.int8)
        for daynum in np.unique(day):
            date=dt.datetime.fromtimestamp(int(daynum)*86400,dt.timezone.utc).date()
            if zone!="UTC" and date.weekday()>=5:continue
            start=int(dt.datetime(date.year,date.month,date.day,hh,mm,tzinfo=ZoneInfo(zone)).timestamp())
            a,b=np.searchsorted(T,[start,start+30*60])
            if b-a!=30:continue
            u,v=np.searchsorted(ts,[start+30*60,start+180*60])
            if v<=u:continue
            top=hi[a:b].max();bot=lo[a:b].min()
            side[u:v]=both((p[u:v]>top)&(r5[u:v]>0)&(volrel[u:v]>1.3),(p[u:v]<bot)&(r5[u:v]<0)&(volrel[u:v]>1.3))
        s[sid]=side
    # Prior 60-minute range vs prior 240-minute range, excluding signal five minutes.
    compressed=(H60-L60)<.35*(H240-L240)
    s["16_compression_break"]=both(compressed&(p>H60)&(volrel>1.5),compressed&(p<L60)&(volrel>1.5))
    pdh=np.zeros(len(ix));pdl=np.zeros(len(ix));prevvalid=np.zeros(len(ix),bool)
    for daynum in np.unique(day[ix]):
        a,b=np.searchsorted(T,[(int(daynum)-1)*86400,int(daynum)*86400])
        if b-a!=1440:continue
        u,v=np.searchsorted(ts,[int(daynum)*86400,(int(daynum)+1)*86400])
        pdh[u:v]=hi[a:b].max();pdl[u:v]=lo[a:b].min();prevvalid[u:v]=True
    s["17_prevday_break"]=both(prevvalid&(p>pdh)&(r5>0)&(volrel>1.3),prevvalid&(p<pdl)&(r5<0)&(volrel>1.3))
    s["18_prevday_reject"]=both(prevvalid&(recentlo<pdl)&(p>pdl)&(r5>0),prevvalid&(recenthi>pdh)&(p<pdh)&(r5<0))
    # Signed taker base-volume proxy, not actual L2 order-flow imbalance.
    cvd=mean(2*buy-vol,60)[ix]/np.maximum(mean(vol,60)[ix],1e-12)
    s["19_cvd_divergence"]=both((r60<0)&(cvd>.1)&(r5>0),(r60>0)&(cvd<-.1)&(r5<0))
    s["20_volume_impulse"]=both((at(flow)>.25)&(volrel>1.5)&(r5>0),(at(flow)<-.25)&(volrel>1.5)&(r5<0))
    cross=r15-rr(15,bc)[ix]
    s["21_relative_strength"]=both((cross>at(sv)*np.sqrt(15))&(r5>0),(cross<-at(sv)*np.sqrt(15))&(r5<0))
    s["control_mean_revert60"]=at(signals["mean_revert60"])
    groups={}
    for name,side in s.items():
        for direction in ["both","long","short"]:
            mask=side!=0
            if direction=="long":mask&=side==1
            elif direction=="short":mask&=side==-1
            groups[(name,direction)]=(ix[mask],side[mask].astype(np.int8))
    control=at(signals["mean_revert60"]);mask=(control==-1)&((ts//3600%24)//6==2)&((ts//60)%15==0)
    groups[("control_v63","short")]=(ix[mask],control[mask].astype(np.int8))
    windows={"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,int(T[-1]+60))}
    for a in range(START,int(T[-1]+60)-180*D+1,180*D):windows["fold_"+dt.datetime.fromtimestamp(a,dt.timezone.utc).strftime("%Y-%m-%d")]=(a,a+180*D)
    bounds={w:tuple(int(np.searchsorted(T,t)) for t in ab) for w,ab in windows.items()}
    lot={"BTC":.0001,"SOL":.1}[asset];empty=np.zeros((1,2));emptyi=np.zeros((1,2),np.int64)
    # Session diagnostics on each historical period, observed 5-minute ranges, absolute close returns and volume.
    session=[]
    for w in ["development","validation","test"]:
        a,b=bounds[w]
        for hour in range(24):
            m=(ix>=a)&(ix<b)&((ts//3600)%24==hour)
            session.append(dict(period=w,hour_utc=hour,n=int(m.sum()),mean_abs_5m_bps=float(np.mean(abs(r5[m]))*10000),mean_5m_range_bps=float(np.mean((recenthi[m]-recentlo[m])/p[m])*10000),mean_relative_volume=float(np.mean(volrel[m]))))
    emit("V610_DATA",{"asset":asset,"minutes":N,"gaps":int(np.sum(np.diff(T)!=60)),"groups":len(groups),"windows":windows,"sessions":session,"limitations":["VWAP typical-price approximation","no historical L2, OI or event labels","BTC relative strength is zero by definition for BTC","fixed exit P&L; barriers diagnostic only","all historical periods reused"]})
    screen=[];detail=[];paths=[]
    for h in [15,30,60,120,240,480,720]:
        hh=ext(hi,h,True);ll=ext(lo,h,False)
        def run(key,cap,w,scenario,bal=100):
            a,b=bounds[w];ids,ds=groups[key]
            fee,flat,slip,carry={"zero":(0.,0.,0.,0.),"flat":(0.,.0113,.001,.0001),"pct25":(.0025,0.,.001,.0001)}[scenario]
            return metrics(replay(ids,ds,T,op,hi,lo,c,hh,ll,h,a,b,cap,float(bal),.5,lot,fee,flat,slip,carry,False,empty,emptyi,True))
        local=[]
        for key in groups:
            if key[0]=="control_v63" and h!=720:continue
            for cap in ([-1] if key[0]=="control_v63" else [-1,1,3,0]):
                for sc in ["zero","flat"]:
                    z=run(key,cap,"validation",sc)
                    local.append(dict(asset=asset,h=h,name=key[0],direction=key[1],cap=cap,scenario=sc,period="validation",capital=100,**z))
            # All-signal path analysis is descriptive, overlapping signals, not a trading simulation.
            ids,ds=groups[key];a,b=bounds["validation"]
            for target,stop in [(.005,.005),(.01,.005),(.015,.0075)]:
                z=barrier(ids,ds,op,hi,lo,h,a,b,target,stop)
                paths.append(dict(asset=asset,h=h,name=key[0],direction=key[1],target=target,stop=stop,**dict(zip(["signals","target_first","stop_first","timeout","mean_mfe_pct","mean_mae_pct","mean_minutes"],map(float,z)))))
        screen+=local
        selected={}
        for sc in ["zero","flat"]:
            for name in s:
                pool=[z for z in local if z["name"]==name and z["scenario"]==sc and z["n"]>=30]
                if pool:
                    z=max(pool,key=lambda z:z["ret"]-.5*z["dd_proxy"])
                    selected.setdefault((z["name"],z["direction"],z["cap"]),[]).append(sc)
        if h==720:selected[("control_v63","short",-1)]=["control"]
        emit("V610_PROGRESS",{"asset":asset,"h":h,"rows":len(local),"positive_flat":sum(z["scenario"]=="flat" and z["ret"]>0 and z["n"]>=30 for z in local),"active_flat":sum(z["scenario"]=="flat" and z["ret"]>0 and z["trades_day"]>=1 for z in local),"active_zero":sum(z["scenario"]=="zero" and z["ret"]>0 and z["trades_day"]>=1 for z in local),"shortlist":len(selected)})
        for (name,direction,cap),labels in selected.items():
            key=(name,direction);res={}
            for w in windows:
                for sc in (["zero","flat","pct25"] if not w.startswith("fold_") else ["flat"]):
                    z=run(key,cap,w,sc);detail.append(dict(asset=asset,h=h,name=name,direction=direction,cap=cap,scenario=sc,period=w,capital=100,labels=";".join(labels),**z))
                    res[w+"_"+sc]=[round(z[k],5) if z[k] is not None else None for k in ["ret","n","dd_proxy","pf","payoff","trades_day","cost_share","after_host"]]
            for bal in [50,250,500]:
                z=run(key,cap,"test","flat",bal);detail.append(dict(asset=asset,h=h,name=name,direction=direction,cap=cap,scenario="flat",period="test",capital=bal,labels=";".join(labels),**z))
            emit("V610_RESULT",{"asset":asset,"h":h,"name":name,"direction":direction,"cap":cap,"labels":labels,"results":res})
    for name,rows in [("screen",screen),("detail",detail),("paths",paths),("sessions",session)]:
        with open(f"v610_{asset}_{name}.csv","w",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    emit("V610_DONE",{"asset":asset,"screen_rows":len(screen),"detail_rows":len(detail),"path_rows":len(paths),"no_real_orders":True})
if __name__=="__main__":main(sys.argv[1])
