"""V6.16 SOL validation extension of pinned V6.15. Research only.
Research only, no orders or account access. Historical periods reused.
Models fitted on first year, thresholds calibrated on next 90 days.
"""
import numpy as np,csv,sys,concurrent.futures as cf,datetime as dt,json
from zoneinfo import ZoneInfo
import urllib.request,zipfile,io,math
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import log_loss
def get_day(a,day):
    sym=a+"USDT";url=f"https://data.binance.vision/data/futures/um/daily/klines/{sym}/1m/{sym}-1m-{day}.zip"
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"V616-research"}),timeout=25) as f: blob=f.read()
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            rows=[]
            for row in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                try:
                    t=int(row[0]);t=t//1000 if t<10**14 else t//1000000
                    rows.append((t,*map(float,row[1:6]),float(row[9])))
                except (ValueError,IndexError):continue
        ar=np.asarray(rows,dtype=float).reshape(-1,7)
        start=int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp())
        if len(ar)!=1440 or not np.array_equal(ar[:,0],np.arange(start,start+86400,60)):raise ValueError("incomplete daily archive")
        return ar,None
    except Exception as e:return None,type(e).__name__
def independent(ks,ds,ix,T,op,hi,lo,h,a,b,cap,tgarr,starr,strict=False,fee=.0,flat=.0113,slip=.001,carry=.0001):
    # Scalar replay directly from candles; no use of precomputed outcomes or sim_fee.
    equity=100.;hist=[];records=[];nexti=a
    for k,d in zip(ks,ds):
        i=int(ix[k]);d=int(d)
        if i<a or i<nexti:continue
        if i+h>=b:break
        if strict and T[i]//86400!=T[i+h]//86400:continue
        if cap>0 and len(hist)>=cap and T[i]-hist[-cap]<86400:continue
        if cap==-1 and hist and T[i]-hist[-1]<7*86400:continue
        if equity<=0:break
        p=op[i];entry=p*(1+d*slip);q=math.floor(equity*.5/entry/.1+1e-10)*.1
        flatfee=q/.1*flat if flat>=0 else -flat
        f0=q*entry*fee+flatfee
        if q<.1 or q*entry+f0>equity:continue
        target=p*(1+d*tgarr[k]);stop=p*(1-d*starr[k])
        tp=target*(1-d*slip);sp=stop*(1-d*slip);maxfin=q*entry*carry*h/480
        reward=d*q*(tp-entry)-f0-q*tp*fee-flatfee-maxfin
        risk=-d*q*(sp-entry)+f0+q*sp*fee+flatfee+maxfin
        planned=reward/max(risk,1e-12)
        if planned<2:continue
        ex=i+h;price=op[ex];reason=0;mf=ma=0.
        for u in range(i,i+h):
            adverse=lo[u] if d==1 else hi[u];fav=hi[u] if d==1 else lo[u]
            ma=max(ma,-d*(adverse/p-1));mf=max(mf,d*(fav/p-1))
            if d*(adverse-stop)<=0:
                price=min(op[u],stop) if d==1 else max(op[u],stop);ex=u+1;reason=-1;break
            if d*(fav-target)>=0:
                price=target;ex=u+1;reason=1;break
        exitpx=price*(1-d*slip);f1=q*exitpx*fee+flatfee;fin=q*entry*carry*(ex-i)/480
        pnl=d*q*(exitpx-entry)-f0-f1-fin
        records.append(dict(entry=int(T[i]),exit=int(T[ex]),side=d,pnl=float(pnl),equity_before=float(equity),net_pct=float(100*pnl/equity),planned=float(planned),mfe=float(mf),mae=float(ma),reason=reason,minutes=ex-i,cross_day=bool(T[i]//86400!=T[ex]//86400)))
        equity+=pnl;hist.append(T[i]);nexti=ex+1
    w=[x["pnl"] for x in records if x["pnl"]>0];loss=[-x["pnl"] for x in records if x["pnl"]<0]
    summary=dict(ret=equity-100,n=len(records),payoff=float(np.mean(w)/np.mean(loss)) if w and loss else None,pf=sum(w)/sum(loss) if loss else None,cross_day=sum(x["cross_day"] for x in records),target=sum(x["reason"]==1 for x in records),stop=sum(x["reason"]==-1 for x in records),timeout=sum(x["reason"]==0 for x in records))
    # Weekly block resampling including zero-trade weeks. Descriptive, post-selection.
    weeks=max(1,int((T[b-1]-T[a])//(7*86400)+1));blocks=np.zeros(weeks)
    for x in records:blocks[min(weeks-1,int((x["exit"]-T[a])//(7*86400)))]+=np.log1p(x["net_pct"]/100)
    rng=np.random.default_rng(616);draw=100*np.expm1(blocks[rng.integers(0,weeks,size=(1000,weeks))].sum(axis=1))
    summary["weekly_bootstrap_95"]=[float(x) for x in np.quantile(draw,[.025,.975])]
    return summary,records

from numba import njit
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score,brier_score_loss
from strategy_v68_intraday import get_month,START,END,D,ext,metrics,emit
from strategy_v610_research import ema
from strategy_v611_sol import outcomes
@njit
def sim_fee(ks,ds,ix,T,op,out,h,a,b,cap,capital,alloc,fee,flat,slip,carry,tgarr,starr,rr_gate):
    rr_reject=0;rr_sum=0.;eq=capital;peak=eq;dd=0.;n=wins=losses=attempts=reject=0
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
        f0=q*px*fee+(q/lot*flat if flat>=0 else -flat)
        if q<lot or q*px+f0>eq:reject+=1;continue
        # Planned barrier return uses reference, actual rounded quantity, fee on each
        # side, adverse slippage and conservative full-horizon funding allowance.
        tg=tgarr[k];st=starr[k]
        if tg>0 and st>0:
            tp=ref*(1+d*tg)*(1-d*slip);sp=ref*(1-d*st)*(1-d*slip)
            flat_exit=(q/lot*flat if flat>=0 else -flat)
            maxfin=q*px*carry*h/480
            reward=d*q*(tp-px)-f0-q*tp*fee-flat_exit-maxfin
            risk=-d*q*(sp-px)+f0+q*sp*fee+flat_exit+maxfin
            planrr=reward/max(risk,1e-12)
            if rr_gate and planrr<2:
                rr_reject+=1;continue
            rr_sum+=planrr
        f1=q*xp*fee+(q/lot*flat if flat>=0 else -flat);fin=q*px*carry*(ex-i)/480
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
    return np.array([100*(eq/capital-1),eq-capital,100*dd,n,wins,losses,gain,loss,gw,gl,fees,slippage,funding,turnover,attempts,reject,0.,days,n/days,100*(max(eq/capital,1e-12)**(1/days)-1),eq-capital-6*days/30.4375,pos,neg,100*worstday]),np.array([age/max(n,1),targets,stops,timeouts,rr_reject,rr_sum/max(n,1)])
@njit
def touch_grid(ids,dirs,op,hi,lo,targets,stops,maxh):
    n=len(ids);tt=np.full((n,len(targets)),maxh+1,np.int32);ss=np.full((n,len(stops)),maxh+1,np.int32)
    for k in range(n):
        i=ids[k];d=dirs[k];p=op[i];t=0;s=0
        for u in range(i,min(i+maxh,len(op))):
            f=(hi[u]/p-1) if d==1 else (1-lo[u]/p)
            a=(1-lo[u]/p) if d==1 else (hi[u]/p-1)
            while t<len(targets) and f>=targets[t]:
                tt[k,t]=u-i+1;t+=1
            while s<len(stops) and a>=stops[s]:
                ss[k,s]=u-i+1;s+=1
            if t==len(targets) and s==len(stops):break
    return tt,ss
@njit
def variable_out(ix,op,hi,lo,h,tg,st):
    out=np.zeros((len(ix),2,5))
    for k in range(len(ix)):
        i=ix[k]
        if i+h>=len(op):continue
        p=op[i]
        for ss in range(2):
            d=2*ss-1;ex=i+h;price=op[ex];worst=p;reason=0
            stoppx=p*(1-d*st[k]);targetpx=p*(1+d*tg[k])
            for u in range(i,i+h):
                bad=lo[u] if d==1 else hi[u];good=hi[u] if d==1 else lo[u]
                worst=min(worst,bad) if d==1 else max(worst,bad)
                if (d==1 and bad<=stoppx) or (d==-1 and bad>=stoppx):
                    price=min(op[u],stoppx) if d==1 else max(op[u],stoppx);ex=u+1;reason=-1;break
                if (d==1 and good>=targetpx) or (d==-1 and good<=targetpx):
                    price=targetpx;ex=u+1;reason=1;break
            out[k,ss]=np.array([ex,price,worst,reason,1.])
    return out
def main(asset):
    months=[f"{y:04d}-{m:02d}" for y in range(2023,2027) for m in range(1,13) if "2023-09"<=f"{y:04d}-{m:02d}"<"2026-12"]
    names=list(dict.fromkeys([asset,"BTC"]));chunks={k:[] for k in names};errors=[]
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for a,m,arr,e in pool.map(lambda x:get_month(*x),[(a,m) for a in names for m in months]):
            if e:errors.append([a,m,e])
            chunks[a].append(arr)
    if errors:raise RuntimeError(str(errors))
    data={k:np.concatenate(v) for k,v in chunks.items()};del chunks
    old_end=int(data[asset][-1,0])+60
    fresh_days=[];fresh_errors=[]
    for day in [f"2026-12-{i:02d}" for i in range(1,11)]:
        batch={a:get_day(a,day) for a in names}
        if any(e for _,e in batch.values()):
            fresh_errors.append([day,{a:e for a,(_,e) in batch.items()}]);break
        if any(int(ar[0,0])!=int(data[a][-1,0])+60 for a,(ar,_) in batch.items()):
            fresh_errors.append([day,"noncontiguous"]);break
        for a,(ar,_) in batch.items():data[a]=np.concatenate([data[a],ar])
        fresh_days.append(day)
    emit("V616_FRESH",{"old_end":old_end,"days":fresh_days,"errors":fresh_errors,"untouched_by_v615_only":True})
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


    s["mean_revert15"]=at(signals["mean_revert15"])
    s["mean_revert60"]=at(signals["mean_revert60"])
    chosen=["01_mtf_pullback","05_donchian","08_sweep_reclaim","11_failed_breakout","18_prevday_reject","20_volume_impulse","mean_revert15","mean_revert60","02_vwap_pullback","09_vwap_reversion"]
    train_end=START+365*D;cal_end=train_end+90*D;val_start=END-455*D;test_start=END-180*D
    windows={"development_oos":(cal_end,val_start),"validation":(val_start,test_start),"test":(test_start,old_end)}
    if int(T[-1]+60)>old_end:windows["fresh"]=(old_end,int(T[-1]+60))
    for a in range(cal_end,old_end-90*D+1,90*D):
        windows["fold_"+dt.datetime.fromtimestamp(a,dt.timezone.utc).strftime("%Y-%m-%d")]=(a,a+90*D)
    bounds={w:tuple(int(np.searchsorted(T,t)) for t in ab) for w,ab in windows.items()}
    hr=(ts//3600)%24;rg=at(regime);sigma=at(sv);train=(ts>=START)&(ts<train_end)
    volcut=np.quantile(sigma[train],[.25,.5,.75]);vnorm=sigma/np.maximum(mean(sv,1440)[ix],1e-9)
    # Candle anatomy: last completed 5m bar, 15m range, position within ranges.
    oo=op[ix-5];cc=c[ix-1];rrange=np.maximum(recenthi-recentlo,1e-9)
    body=(cc-oo)/rrange;uw=(recenthi-np.maximum(oo,cc))/rrange;lw=(np.minimum(oo,cc)-recentlo)/rrange
    closepos=(cc-recentlo)/rrange
    # Volume-weighted closing-price proxy; not a true volume-at-price profile.
    vw240=mean(c*vol,240)[ix]/np.maximum(mean(vol,240)[ix],1e-12)
    fbase=np.column_stack([r5,r15,r60,r240,at(z5),at(z15),at(z60),sigma,vnorm,volrel,at(flow),cvd,
      (p-vwap)/p,(p-vw240)/p,(p-e60)/p,(p-e240)/p,(H60-p)/p,(p-L60)/p,(H240-p)/p,(p-L240)/p,
      atr/p,body,uw,lw,closepos,rrange/p,rr(5,bc)[ix],rr(15,bc)[ix],rr(60,bc)[ix],cross,
      at(m20),at(m50),at(btc),rg,np.sin(2*np.pi*hr/24),np.cos(2*np.pi*hr/24),vwap_valid]).astype(np.float32)
    if not np.isfinite(fbase).all():raise RuntimeError("nonfinite features")
    # Pooled signal observations. Multiple families may trigger on the same bar.
    # Purged temporal boundaries, not independent observations or random split.
    evk=[];evd=[];evf=[]
    for jn,name in enumerate(chosen):
        kk=np.flatnonzero(s[name]!=0);evk.append(kk);evd.append(s[name][kk].astype(np.int8));evf.append(np.full(len(kk),jn,np.int16))
    ek=np.concatenate(evk);ed=np.concatenate(evd);ef=np.concatenate(evf)
    order=np.argsort(ek,kind="stable");ek=ek[order];ed=ed[order];ef=ef[order]
    exi=ix[ek];et=ts[ek]
    X=np.column_stack([fbase[ek],ed,ed*fbase[ek,0],ed*fbase[ek,10],ed*fbase[ek,21],np.eye(len(chosen),dtype=np.float32)[ef]]).astype(np.float32)
    # Primary fee per minimum increment; per-order rate is deliberately hypothetical.
    scenarios={"flat":(0.,.0113,.001,.0001),"zero":(0.,0.,0.,0.),"pct25":(.0025,0.,.001,.0001),"low_slip":(0.,.0113,.00025,.0001),"hypothetical_per_order":(0.,-.0113,.001,.0001),"stress":(.004,0.,.003,.0005)}
    contexts={"all":np.ones(len(ix),bool),"us_window":(hr>=13)&(hr<17),"utc12_18":(hr>=12)&(hr<18),"high_vol":sigma>=volcut[2],"low_vol":sigma<=volcut[0],"neutral":rg==0,"bull":rg==1,"bear":rg==-1,"btc_up":rr(60,bc)[ix]>0,"btc_down":rr(60,bc)[ix]<0}
    screen=[];details=[];diagnostics=[];feature_rows=[]
    emit("V615_DATA",{"asset":"SOL","minutes":N,"gaps":int(np.sum(np.diff(T)!=60)),"decisions":len(ix),"events":len(ek),"feature_count":X.shape[1],"train":[START,train_end],"calibration":[train_end,cal_end],"windows":windows,"fee_verified":False,"btc_context_only":True})
    def score(z):return z["ret"]-.5*z["dd_proxy"]
    def pack(z):
        ks=["ret","net","n","dd_proxy","pf","payoff","win_rate","trades_day","geometric_daily_pct","fees","slippage","funding","gross_wins","gross_losses","cost_share","min_rejections","after_host"]
        return {k:round(z[k],5) if z[k] is not None else None for k in ks}


    # Exact V6.14 feature construction, for matched controls.
    fl5=2*mean(buy,5)/np.maximum(mean(vol,5),1e-12)-1
    fl60=2*mean(buy,60)/np.maximum(mean(vol,60),1e-12)-1
    fl240=2*mean(buy,240)/np.maximum(mean(vol,240),1e-12)-1
    flowacc=fl5-fl60
    xmore=np.column_stack([at(fl5),at(fl60),at(fl240),at(flowacc),at(mean(np.sign(lr),15)),at(mean(np.sign(lr),60)),at(mean(abs(lr),15))/np.maximum(at(sv),1e-9),np.zeros(len(ix))]).astype(np.float32)
    X=np.column_stack([X,xmore[ek],ed*xmore[ek,0],ed*xmore[ek,3],ed*xmore[ek,4]]).astype(np.float32)
    # Narrow family search; all-family model retained as V6.14 control.
    focus=["mean_revert15","mean_revert60","18_prevday_reject","11_failed_breakout"]
    modes=[("fixed",0.,0.),("t02_s01",.02,.01),("t04_s01",.04,.01),("t06_s01",.06,.01),("t08_s01",.08,.01),("t10_s01",.10,.01),
           ("t06_s02",.06,.02),("t08_s02",.08,.02),("t10_s02",.10,.02),("t06_s03",.06,.03),("t08_s03",.08,.03),("t10_s03",.10,.03),
           ("dynamic_vol2R",0.,0.),("dynamic_vol2_5R",0.,0.)]
    screen=[];details=[];modelrows=[];review=[];trade_rows=[];pathrows=[]
    def pack2(z):
        return pack(z)|{k:round(z[k],5) for k in ["mean_minutes","target_exits","stop_exits","time_exits","rr_rejections","planned_rr_mean"]}
    for h in [30,60,120,240,480,720]:
        valid=exi+h<N;endix=np.minimum(exi+h,N-1);gross=ed*(op[endix]/op[exi]-1)
        hh=ext(hi,h,True)[exi];ll=ext(lo,h,False)[exi]
        favorable=np.where(ed==1,hh/op[exi]-1,1-ll/op[exi]);adverse=np.where(ed==1,1-ll/op[exi],hh/op[exi]-1)
        cost=2*.0113/(.1*p[ek])+.002+.0001*h/480
        tr=(et>=START)&(et+h*60<train_end)&valid;ca=(et>=train_end)&(et+h*60<cal_end)&valid
        move=(np.maximum(favorable,adverse)>=np.maximum(.01,2*cost)).astype(np.int8);direct=(gross>0).astype(np.int8)
        def fit(x,y,mask=tr):
            m=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=300));m.fit(x[mask],y[mask]);return m
        pm=fit(X,move).predict_proba(X)[:,1];pd=fit(X,direct).predict_proba(X)[:,1]
        combined=(pm>np.quantile(pm[ca],.75))&(pd>np.quantile(pd[ca],.75))
        rev=np.isin(ef,[chosen.index("mean_revert15"),chosen.index("mean_revert60")])
        revtr=tr&rev;revca=ca&rev
        # Specialist directional model trained only on reversal events.
        pdr=fit(X,direct,revtr).predict_proba(X)[:,1]
        pmr=fit(X,move,revtr).predict_proba(X)[:,1]
        revgate=(pmr>np.quantile(pmr[revca],.75))&(pdr>np.quantile(pdr[revca],.75))
        diag={"h":h}
        for w,(a,b) in windows.items():
            if w.startswith("fold"):continue
            m=(et>=a)&(et+h*60<b)&valid&rev
            # AUC is undefined for empty or single-class samples; preserve as JSON null.
            def safe_auc(y,prob):
                yy=y[m]
                return float(roc_auc_score(yy,prob[m])) if len(np.unique(yy))==2 else None
            diag[w]={"n":int(m.sum()),"direction_classes":int(len(np.unique(direct[m]))),"movement_classes":int(len(np.unique(move[m]))),"direction_pooled_auc":safe_auc(direct,pd),"direction_specialist_auc":safe_auc(direct,pdr),"movement_pooled_auc":safe_auc(move,pm),"movement_specialist_auc":safe_auc(move,pmr)}
        emit("V615_MODEL",diag);modelrows.append(diag)
        # Nonlinear direction and movement ablations: fit only on training; no trading use.
        for label,y in [("direction",direct),("movement",move)]:
            model=HistGradientBoostingClassifier(max_iter=80,max_leaf_nodes=15,l2_regularization=5.,random_state=616)
            model.fit(X[revtr],y[revtr]);prob=model.predict_proba(X)[:,1]
            for w,(a,b) in windows.items():
                if w.startswith("fold"):continue
                m=(et>=a)&(et+h*60<b)&valid&rev
                if m.sum() and len(np.unique(y[m]))==2:
                    emit("V616_DIRECTION",{"h":h,"label":label,"period":w,"n":int(m.sum()),"auc":float(roc_auc_score(y[m],prob[m])),"brier":float(brier_score_loss(y[m],prob[m])),"base_brier":float(brier_score_loss(y[m],np.full(m.sum(),y[revtr].mean())))})
        if h<120:continue
        for mode,tg,st in modes:
            tgarr=np.full(len(ix),tg);starr=np.full(len(ix),st)
            if mode.startswith("dynamic"):
                # Volatility-scaled stop, clipped 0.5–3%; target accounts for
                # full horizon funding and current modeled cost, plus 10bps buffer.
                starr=np.clip(sigma*np.sqrt(h),.005,.03)
                rr=2.5 if mode.endswith("5R") else 2.
                allcost=2*.0113/(.1*p)+.002+.0001*h/480
                tgarr=rr*starr+(rr+1)*allcost+.001
                out=variable_out(ix,op,hi,lo,h,tgarr,starr)
            else:
                out=outcomes(ix,op,hi,lo,h,int(mode!="fixed"),tg,st,np.zeros(len(ix)),np.zeros(len(ix)))
            ev=out[ek,(ed+1)//2];pg=ed*(ev[:,1]/op[exi]-1)
            if mode!="fixed":
                lab=ev[:,3].astype(np.int8)
                if len(np.unique(lab[revtr]))==3:
                    cl=fit(X,lab,revtr);pr=cl.predict_proba(X);classes=list(cl.classes_)
                    expected=sum(pr[:,classes.index(i)]*float(pg[revtr&(lab==i)].mean()) for i in [-1,0,1])-cost
                else:expected=np.full(len(ek),-1.)
                if mode in ["dynamic_vol2_5R","t10_s03"] and len(np.unique(lab[revtr]))==3:
                    # Evaluate path probabilities against training class frequencies, not hindsight.
                    pri=np.array([np.mean(lab[revtr]==i) for i in classes])
                    for w,(a,b) in windows.items():
                        if w.startswith("fold"):continue
                        m=(et>=a)&(et+h*60<b)&valid&rev
                        if not m.sum():continue
                        row=dict(h=h,mode=mode,period=w,n=int(m.sum()),target_rate=float(np.mean(lab[m]==1)),stop_rate=float(np.mean(lab[m]==-1)),timeout_rate=float(np.mean(lab[m]==0)),logloss=float(log_loss(lab[m],pr[m],labels=classes)),baseline_logloss=float(log_loss(lab[m],np.tile(pri,(m.sum(),1)),labels=classes)),mfe_p50=float(np.median(favorable[m])),mae_p50=float(np.median(adverse[m])))
                        pathrows.append(row);emit("V616_PATH",row)
            else:
                rm=make_pipeline(StandardScaler(),Ridge(alpha=2000));rm.fit(X[revtr],gross[revtr]);pred=rm.predict(X)
                shrink=float(np.clip(np.dot(pred[revca],gross[revca])/max(np.dot(pred[revca],pred[revca]),1e-12),0,2))
                expected=pred*shrink-cost
            gates={"none":np.ones(len(ek),bool),"combined":combined,"specialist":revgate,"net_positive":expected>0}
            groups={}
            for name in focus:
                jn=chosen.index(name)
                for direction in ["both","long","short"]:
                    m=ef==jn
                    if direction=="long":m&=ed==1
                    elif direction=="short":m&=ed==-1
                    for cx in ["all","utc12_18","neutral","high_vol"]:
                        for gate,gm in gates.items():
                            if gate in ["specialist","net_positive"] and not name.startswith("mean_revert"):continue
                            sel=m&contexts[cx][ek]&gm&valid&(et>=cal_end)
                            groups[(name,cx,direction,gate)]=(ek[sel],ed[sel])
            def run(key,cap,w,gate_rr,sc="flat",bal=100):
                a,b=bounds[w];ks,ds=groups[key];fee,flat,slip,carry=scenarios[sc]
                v,y=sim_fee(ks,ds,ix,T,op,out,h,a,b,cap,float(bal),.5,fee,flat,slip,carry,tgarr,starr,gate_rr)
                z=metrics(v);z.update(dict(zip(["mean_minutes","target_exits","stop_exits","time_exits","rr_rejections","planned_rr_mean"],map(float,y))));return z
            local=[]
            # Same entry rules and stops, gated vs ungated. Fixed exit is a comparison
            # only and cannot qualify the planned barrier ratio requirement.
            for key in groups:
                for cap in [-1,1,3,0]:
                    for gate_rr in ([False] if mode=="fixed" else [False,True]):
                        z=run(key,cap,"validation",gate_rr)
                        local.append(dict(h=h,mode=mode,name=key[0],context=key[1],direction=key[2],gate=key[3],cap=cap,rr_gate=gate_rr,**z))
            screen+=local
            selected={}
            def add(z,label):selected.setdefault((z["name"],z["context"],z["direction"],z["gate"],z["cap"],z["rr_gate"]),[]).append(label)
            for rrfilter in [False,True]:
                pool=[z for z in local if z["rr_gate"]==rrfilter and z["n"]>=30]
                for name in focus:
                    sub=[z for z in pool if z["name"]==name]
                    if sub:add(max(sub,key=score),"family")
                for label,sub in [("active",[z for z in pool if z["trades_day"]>=1]),("moderate",[z for z in pool if .25<=z["trades_day"]<1]),("selective",[z for z in pool if z["trades_day"]<.25]),("realized2R",[z for z in pool if z["payoff"] is not None and z["payoff"]>=2])]:
                    if sub:add(max(sub,key=score),label)
            # Exact V6.14 two candidates and matched target/stop ablations.
            if h==480 and mode in ["fixed","t06_s03","t08_s03","t10_s03","t08_s02","t10_s02","t08_s01","t10_s01"]:
                for gate_rr in ([False] if mode=="fixed" else [False,True]):
                    selected.setdefault(("mean_revert15","all","both","combined",0,gate_rr),[]).append("V614_matched")
            # Preserve all 93 qualifying validation configurations, without test-based ranking.
            for z in local:
                if z["rr_gate"] and z["n"]>=30 and z["ret"]>0 and z["payoff"] is not None and z["payoff"]>=2:
                    add(z,"V616_all93")
            if h==480 and mode=="dynamic_vol2_5R":
                selected.setdefault(("mean_revert15","high_vol","both","combined",0,True),[]).append("V616_frozen_leader")
            emit("V615_PROGRESS",{"h":h,"mode":mode,"rows":len(local),"gated_positive30":sum(z["rr_gate"] and z["n"]>=30 and z["ret"]>0 for z in local),"gated_active_positive30":sum(z["rr_gate"] and z["n"]>=30 and z["ret"]>0 and z["trades_day"]>=1 for z in local),"gated_realized2R_positive30":sum(z["rr_gate"] and z["n"]>=30 and z["ret"]>0 and z["payoff"] is not None and z["payoff"]>=2 for z in local),"selected":len(selected)})
            for (name,cx,direction,gate,cap,gate_rr),labels in selected.items():
                key=(name,cx,direction,gate)
                def save(w,sc="flat",bal=100):
                    z=run(key,cap,w,gate_rr,sc,bal);details.append(dict(h=h,mode=mode,name=name,context=cx,direction=direction,gate=gate,cap=cap,rr_gate=gate_rr,scenario=sc,period=w,capital=bal,labels=";".join(labels),**z));return pack2(z)
                primary={w:save(w) for w in windows}
                if any(x.startswith("V616_") for x in labels):
                    audit={}
                    ks,ds=groups[key]
                    for w in ["development_oos","validation","test","fresh"]:
                        if w not in bounds:continue
                        a,b=bounds[w]
                        ind,recs=independent(ks,ds,ix,T,op,hi,lo,h,a,b,cap,tgarr,starr)
                        strict,_=independent(ks,ds,ix,T,op,hi,lo,h,a,b,cap,tgarr,starr,strict=True)
                        match=abs(ind["ret"]-primary[w]["ret"])<.00002 and ind["n"]==primary[w]["n"]
                        audit[w]={"original":primary[w],"independent":ind,"same_utc_day":strict,"match":match}
                        if not match:emit("V616_PARITY_FAIL",{"h":h,"mode":mode,"key":key,"period":w,"independent":ind,"original":primary[w]})
                        if "V616_frozen_leader" in labels:
                            for rec in recs:trade_rows.append(dict(period=w,**rec))
                    record={"h":h,"mode":mode,"name":name,"context":cx,"direction":direction,"gate":gate,"cap":cap,"labels":labels,"audit":audit}
                    review.append(record);emit("V616_REVIEW",record)
                sensitivity={sc:{w:save(w,sc) for w in ["development_oos","validation","test"]} for sc in ["zero","low_slip","pct25","hypothetical_per_order","stress"]}
                balances={str(b):save("test",bal=b) for b in [50,250,500]}
                emit("V615_RESULT",{"h":h,"mode":mode,"name":name,"context":cx,"direction":direction,"gate":gate,"cap":cap,"rr_gate":gate_rr,"labels":labels,"periods":primary,"sensitivity":sensitivity,"balances":balances,"fold_positive":sum(v["ret"]>0 for w,v in primary.items() if w.startswith("fold")),"fold_count":sum(w.startswith("fold") for w in primary)})
            del out
        for name,rows in [("screen",screen),("details",details)]:
            with open(f"v616_SOL_{name}.csv","w",newline="") as f:
                wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
        with open("v616_SOL_models.json","w") as f:json.dump(modelrows,f,allow_nan=False)
    with open("v616_review.json","w") as f:json.dump(review,f,allow_nan=False)
    with open("v616_path.json","w") as f:json.dump(pathrows,f,allow_nan=False)
    with open("v616_frozen_trades.json","w") as f:json.dump(trade_rows,f,allow_nan=False)
    audited=[z for z in review if "V616_all93" in z["labels"]]
    def qualifies(z,w):
        x=z["audit"].get(w,{}).get("original",{})
        return x.get("n",0)>=30 and x.get("ret",0)>0 and (x.get("payoff") or 0)>=2
    emit("V616_DONE",{"reviewed":len(audited),"test_qualified":sum(qualifies(z,"test") for z in audited),"all_three_qualified":sum(all(qualifies(z,w) for w in ["development_oos","validation","test"]) for z in audited),"parity_failures":sum(not a["match"] for z in review for a in z["audit"].values()),"fresh_days":fresh_days,"no_orders":True})
    emit("V615_DONE",{"screen_rows":len(screen),"detail_rows":len(details),"no_orders":True,"limitations":["historical data reused","planned ratio not realized payoff","gap risk can exceed planned stop","fee unit unverified","no historical venue L2","taker proxy; low slippage not maker fills","no actual margin","new venue observations separate"]})
if __name__=="__main__":main("SOL")
