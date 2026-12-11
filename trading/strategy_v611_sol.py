"""V6.11 SOL-only market behavior and executable barrier replay.
BTC context only. Public historical candle proxies; no orders, keys or account access.
All historical windows reused. V7 not launched."""
import numpy as np,csv,sys,concurrent.futures as cf,datetime as dt,json
from zoneinfo import ZoneInfo
from numba import njit
from strategy_v68_intraday import get_month,START,END,D,ext,metrics,emit
from strategy_v610_research import ema,barrier
@njit
def outcomes(ix,op,hi,lo,h,mode,target,stop,distlo,disthi):
    # All exit rules anchored to next-open reference, no future information in distances.
    # mode 0 fixed time, 1 fixed barriers, 2 prior-structure distance, 3 trailing.
    n=len(ix);out=np.zeros((n,2,5))
    for k in range(n):
        i=ix[k]
        if i+h>=len(op):continue
        p=op[i]
        for ss in range(2):
            d=2*ss-1;st=stop;tg=target
            if mode==2:
                st=distlo[k] if d==1 else disthi[k]
                if st<.0025 or st>.02:continue
                tg=target*st
            ex=i+h;price=op[ex];worst=p;reason=0;best=p
            stoppx=p*(1-d*st);targetpx=p*(1+d*tg)
            for u in range(i,i+h):
                bad=lo[u] if d==1 else hi[u];good=hi[u] if d==1 else lo[u]
                worst=min(worst,bad) if d==1 else max(worst,bad)
                if mode!=0:
                    # Adverse first on ambiguous bars; stop gaps receive worse opening price.
                    if (d==1 and bad<=stoppx) or (d==-1 and bad>=stoppx):
                        price=min(op[u],stoppx) if d==1 else max(op[u],stoppx);ex=u+1;reason=-1;break
                    if (d==1 and good>=targetpx) or (d==-1 and good<=targetpx):
                        price=targetpx;ex=u+1;reason=1;break
                    if mode==3:
                        best=max(best,good) if d==1 else min(best,good)
                        if d*(best/p-1)>=st:
                            trail=best*(1-d*st)
                            stoppx=max(stoppx,trail) if d==1 else min(stoppx,trail)
            out[k,ss,0]=ex;out[k,ss,1]=price;out[k,ss,2]=worst;out[k,ss,3]=reason;out[k,ss,4]=1
    return out
@njit
def sim(ks,ds,ix,T,op,out,h,a,b,cap,capital,alloc,fee,flat,slip,carry):
    eq=capital;peak=eq;dd=0.;n=wins=losses=attempts=reject=0
    gw=gl=gain=loss=fees=slippage=funding=turnover=0.;nexti=a
    hist=np.empty(len(ks),np.int64);ndays=T[b-1]//86400-T[a]//86400+1;daily=np.zeros(ndays)
    day0=T[a]//86400;lot=.1;age=targets=stops=timeouts=0.
    for z in range(len(ks)):
        k=ks[z];i=ix[k];d=ds[z]
        if i<a or i<nexti:continue
        if i+h>=b:break
        if cap>0 and n>=cap and T[i]-hist[n-cap]<86400:continue
        if cap==-1 and n>0 and T[i]-hist[n-1]<7*86400:continue
        if eq<=0:break
        ss=(d+1)//2
        if out[k,ss,4]==0:continue
        attempts+=1;ex=int(out[k,ss,0]);xr=out[k,ss,1];worst=out[k,ss,2];reason=out[k,ss,3]
        ref=op[i];px=ref*(1+d*slip);xp=xr*(1-d*slip)
        q=np.floor(eq*alloc/px/lot+1e-10)*lot
        f0=q*px*fee+q/lot*flat
        if q<lot or q*px+f0>eq:reject+=1;continue
        f1=q*xp*fee+q/lot*flat;fin=q*px*carry*(ex-i)/480
        gp=d*q*(xr-ref);sl=d*q*(px-ref)+d*q*(xr-xp);pnl=gp-sl-f0-f1-fin
        dd=max(dd,1-(eq-f0-fin+d*q*(worst-px))/max(peak,1e-9))
        eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/max(peak,1e-9))
        gw+=max(gp,0.);gl+=max(-gp,0.);gain+=max(pnl,0.);loss+=max(-pnl,0.)
        fees+=f0+f1;slippage+=sl;funding+=fin;turnover+=q*(px+xp)
        hist[n]=T[i];n+=1;wins+=pnl>0;losses+=pnl<0;age+=ex-i
        targets+=reason==1;stops+=reason==-1;timeouts+=reason==0
        daily[T[ex]//86400-day0]+=pnl;nexti=ex+1
    days=(T[b-1]-T[a]+60)/86400;pos=neg=0;worstday=0.;dayeq=capital
    for v in daily:
        pos+=v>0;neg+=v<0;worstday=min(worstday,v/max(dayeq,1e-9));dayeq+=v
    return np.array([100*(eq/capital-1),eq-capital,100*dd,n,wins,losses,gain,loss,gw,gl,fees,slippage,funding,turnover,attempts,reject,0.,days,n/days,100*(max(eq/capital,1e-12)**(1/days)-1),eq-capital-6*days/30.4375,pos,neg,100*worstday]),np.array([age/max(n,1),targets,stops,timeouts])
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

    # All 21 playbooks get descriptive price-path analysis. Executable shortlist
    # predetermined from V6.9/6.10, not selected from final V6.11 returns.
    s["control_mean_revert15"]=at(signals["mean_revert15"])
    windows={"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,int(T[-1]+60))}
    for a in range(START,int(T[-1]+60)-180*D+1,180*D):windows["fold_"+dt.datetime.fromtimestamp(a,dt.timezone.utc).strftime("%Y-%m-%d")]=(a,a+180*D)
    bounds={w:tuple(int(np.searchsorted(T,t)) for t in ab) for w,ab in windows.items()}
    # One context at a time; volatility threshold frozen on development.
    hour=(ts//3600)%24;rg=at(regime);sigma=at(sv)
    dev=(ts>=START)&(ts<END-455*D)
    cut=float(np.quantile(sigma[dev],.75))
    contexts={"all":np.ones(len(ix),bool),"us_window":(hour>=13)&(hour<17),"utc12_18":(hour>=12)&(hour<18),"high_vol":sigma>=cut,"aligned":None,"range":rg==0}
    chosen=["01_mtf_pullback","05_donchian","08_sweep_reclaim","11_failed_breakout","18_prevday_reject","20_volume_impulse","control_mean_revert60","control_mean_revert15"]
    groups={}
    for name in chosen:
        side=s[name]
        for cx,mask0 in contexts.items():
            mask0=(side==rg)&(rg!=0) if cx=="aligned" else mask0
            for direction in ["both","long","short"]:
                mask=(side!=0)&mask0
                if direction=="long":mask&=side==1
                elif direction=="short":mask&=side==-1
                groups[(name,cx,direction)]=(np.flatnonzero(mask),side[mask].astype(np.int8))
    control=at(signals["mean_revert60"]);m=(control==-1)&((ts//3600%24)//6==2)&((ts//60)%15==0)
    groups[("V63_control","utc12_18","short")]=(np.flatnonzero(m),control[m].astype(np.int8))
    ctrl=at(signals["mean_revert15"]);m=(ctrl!=0)&((ts//60)%15==0)
    groups[("V68_control","all","both")]=(np.flatnonzero(m),ctrl[m].astype(np.int8))
    # Prior 15-minute extremes with quarter ATR buffer; risk distance frozen at
    # decision close and applied to entry reference. Not exact absolute structural levels.
    l15=ext(lo[::-1].copy(),15,False)[::-1][j[ix]];h15=ext(hi[::-1].copy(),15,True)[::-1][j[ix]]
    distlo=np.maximum(0,(p-l15+.25*atr)/p);disthi=np.maximum(0,(h15-p+.25*atr)/p)
    modes={"fixed":(0,0.,0.),"t05_s05":(1,.005,.005),"t10_s05":(1,.01,.005),"t15_s075":(1,.015,.0075),"t20_s10":(1,.02,.01),"structure_R2":(2,2.,0.),"structure_R3":(2,3.,0.),"trail075_target20":(3,.02,.0075)}
    scenarios={"flat":(0.,.0113,.001,.0001),"zero":(0.,0.,0.,0.),"low_slip":(0.,.0113,.00025,.0001),"pct25":(.0025,0.,.001,.0001),"stress":(.004,0.,.003,.0005)}
    screen=[];details=[];paths=[]
    emit("V611_DATA",{"asset":asset,"minutes":N,"decisions":len(ix),"gaps":int(np.sum(np.diff(T)!=60)),"windows":windows,"groups":len(groups),"vol75_train":cut,"btc_context_only":True,"research_only":True})
    def pack(z):
        ks=["ret","net","n","dd_proxy","pf","payoff","win_rate","trades_day","geometric_daily_pct","fees","slippage","funding","gross_wins","gross_losses","cost_share","min_rejections","after_host","mean_minutes","target_exits","stop_exits","time_exits"]
        return {k:round(z[k],5) if z[k] is not None else None for k in ks}
    def score(z):return z["ret"]-.5*z["dd_proxy"]
    for h in [15,30,60,120,240,480,720]:
        # All-signal path diagnostics, overlapping observations; gross, not fills.
        fh=ext(hi,h,True)[ix];fl=ext(lo,h,False)[ix];ref=op[ix]
        for name,side in s.items():
            for direction in ["both","long","short"]:
                mask=side!=0
                if direction=="long":mask&=side==1
                elif direction=="short":mask&=side==-1
                ids=ix[mask];ds=side[mask].astype(np.int8)
                for w in ["development","validation","test"]:
                    a,b=bounds[w];m=mask&(ix>=a)&(ix+h<b)
                    fav=np.where(side[m]==1,fh[m]/ref[m]-1,1-fl[m]/ref[m])
                    adv=np.where(side[m]==1,1-fl[m]/ref[m],fh[m]/ref[m]-1)
                    for target,stop in [(.005,.005),(.01,.005),(.015,.0075)]:
                        v=barrier(ids,ds,op,hi,lo,h,a,b,target,stop)
                        row=dict(name=name,direction=direction,h=h,period=w,target=target,stop=stop,**dict(zip(["signals","target_first","stop_first","timeout","mean_mfe_pct","mean_mae_pct","mean_minutes"],map(float,v))))
                        row.update(mfe_p50_pct=float(np.median(fav)*100) if len(fav) else None,mfe_p90_pct=float(np.quantile(fav,.9)*100) if len(fav) else None,mae_p50_pct=float(np.median(adv)*100) if len(adv) else None)
                        paths.append(row)
                        if name in chosen and direction=="both" and w in ["validation","test"] and h in [30,120,240] and target==.01:emit("V611_PATH",row)
        local=[]
        # Evaluate all exit styles with the same signals/constraints.
        for mode,(kind,tg,st) in modes.items():
            out=outcomes(ix,op,hi,lo,h,kind,tg,st,distlo,disthi)
            def run(key,cap,w,sc="flat",bal=100,alloc=.5):
                a,b=bounds[w];ks,ds=groups[key];fee,flat,slip,carry=scenarios[sc]
                x,y=sim(ks,ds,ix,T,op,out,h,a,b,cap,float(bal),alloc,fee,flat,slip,carry)
                z=metrics(x);z.update(dict(zip(["mean_minutes","target_exits","stop_exits","time_exits"],map(float,y))));return z
            for key in groups:
                control=key[0].startswith("V")
                if control and (mode!="fixed" or h!=(720 if key[0]=="V63_control" else 120)):continue
                for cap in ([-1] if control else [-1,1,3,0]):
                    for sc in ["flat","zero"]:
                        z=run(key,cap,"validation",sc)
                        local.append(dict(name=key[0],context=key[1],direction=key[2],h=h,mode=mode,cap=cap,scenario=sc,period="validation",capital=100,allocation=.5,**z))
            del out
        screen+=local
        # Select across exit designs on validation, separately by trade frequency
        # and cost scenario, plus best per family. No test-based selection.
        selected={}
        def add(z,label):selected.setdefault((z["name"],z["context"],z["direction"],z["mode"],z["cap"]),[]).append(label)
        for sc in ["flat","zero"]:
            pool=[z for z in local if z["scenario"]==sc and z["n"]>=30 and not z["name"].startswith("V")]
            for label,sub in [("active",[z for z in pool if z["trades_day"]>=1]),("moderate",[z for z in pool if .25<=z["trades_day"]<1]),("selective",[z for z in pool if z["trades_day"]<.25])]:
                seen=set()
                for z in sorted(sub,key=score,reverse=True):
                    if z["name"] in seen:continue
                    seen.add(z["name"]);add(z,sc+"_"+label)
                    if len(seen)>=2:break
            for name in chosen:
                sub=[z for z in pool if z["name"]==name]
                if sub:add(max(sub,key=score),sc+"_family")
        for z in local:
            if z["name"].startswith("V") and z["scenario"]=="flat":add(z,"control")
        emit("V611_PROGRESS",{"h":h,"rows":len(local),"flat_positive30":sum(z["scenario"]=="flat" and z["ret"]>0 and z["n"]>=30 for z in local),"flat_active_positive30":sum(z["scenario"]=="flat" and z["ret"]>0 and z["n"]>=30 and z["trades_day"]>=1 for z in local),"zero_active_positive30":sum(z["scenario"]=="zero" and z["ret"]>0 and z["n"]>=30 and z["trades_day"]>=1 for z in local),"selected":len(selected)})
        for mode,(kind,tg,st) in modes.items():
            subset=[(key,labels) for key,labels in selected.items() if key[3]==mode]
            if not subset:continue
            out=outcomes(ix,op,hi,lo,h,kind,tg,st,distlo,disthi)
            for (name,cx,direction,_,cap),labels in subset:
                def save(w,sc="flat",bal=100,alloc=.5):
                    z=run((name,cx,direction),cap,w,sc,bal,alloc)
                    details.append(dict(name=name,context=cx,direction=direction,h=h,mode=mode,cap=cap,scenario=sc,period=w,capital=bal,allocation=alloc,labels=";".join(labels),**z));return pack(z)
                main={w:save(w) for w in windows}
                stress={sc:{w:save(w,sc) for w in ["development","validation","test"]} for sc in scenarios if sc!="flat"}
                balances={str(b):save("test",bal=b) for b in [50,250,500]}
                sizes={str(a):save("test",alloc=a) for a in [.25,.75]}
                emit("V611_RESULT",{"name":name,"context":cx,"direction":direction,"h":h,"mode":mode,"cap":cap,"labels":labels,"periods":main,"stress":stress,"balances":balances,"sizes":sizes,"fold_positive":sum(v["ret"]>0 for w,v in main.items() if w.startswith("fold_")),"fold_count":sum(w.startswith("fold_") for w in main)})
            del out
    for name,rows in [("screen",screen),("details",details),("paths",paths)]:
        with open(f"v611_SOL_{name}.csv","w",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    emit("V611_DONE",{"screen_rows":len(screen),"detail_rows":len(details),"path_rows":len(paths),"no_real_orders":True,"limitations":["reused historical windows, selection bias","Binance candle proxy, not Kraken execution","flat fee application unverified","market fills modeled, no book or queue","adverse-first ambiguous minute","structural distance anchored to entry reference, not exact price-level stops","drawdown proxy uses full adverse exit candle","overlapping path diagnostics not executable returns","no live data collection or margin model"]})
if __name__=="__main__":main("SOL")
