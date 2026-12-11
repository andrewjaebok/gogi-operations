"""V6.13 SOL-only movement, direction and price-path prediction.
Research only, no orders or account access. Historical periods reused.
Models fitted on first year, thresholds calibrated on next 90 days.
"""
import numpy as np,csv,sys,concurrent.futures as cf,datetime as dt,json
from zoneinfo import ZoneInfo
from numba import njit
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score,brier_score_loss
from strategy_v68_intraday import get_month,START,END,D,ext,metrics,emit
from strategy_v610_research import ema
from strategy_v611_sol import outcomes
@njit
def sim_fee(ks,ds,ix,T,op,out,h,a,b,cap,capital,alloc,fee,flat,slip,carry):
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
        f0=q*px*fee+(q/lot*flat if flat>=0 else -flat)
        if q<lot or q*px+f0>eq:reject+=1;continue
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


    s["mean_revert15"]=at(signals["mean_revert15"])
    s["mean_revert60"]=at(signals["mean_revert60"])
    chosen=["01_mtf_pullback","05_donchian","08_sweep_reclaim","11_failed_breakout","18_prevday_reject","20_volume_impulse","mean_revert15","mean_revert60","02_vwap_pullback","09_vwap_reversion"]
    train_end=START+365*D;cal_end=train_end+90*D;val_start=END-455*D;test_start=END-180*D
    windows={"development_oos":(cal_end,val_start),"validation":(val_start,test_start),"test":(test_start,int(T[-1]+60))}
    for a in range(cal_end,int(T[-1]+60)-90*D+1,90*D):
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
    emit("V613_DATA",{"asset":"SOL","minutes":N,"gaps":int(np.sum(np.diff(T)!=60)),"decisions":len(ix),"events":len(ek),"feature_count":X.shape[1],"train":[START,train_end],"calibration":[train_end,cal_end],"windows":windows,"fee_verified":False,"btc_context_only":True})
    def score(z):return z["ret"]-.5*z["dd_proxy"]
    def pack(z):
        ks=["ret","net","n","dd_proxy","pf","payoff","win_rate","trades_day","geometric_daily_pct","fees","slippage","funding","gross_wins","gross_losses","cost_share","min_rejections","after_host"]
        return {k:round(z[k],5) if z[k] is not None else None for k in ks}
    # Separate unsigned movement, directional follow-through and barrier outcomes.
    # Select thresholds only in calibration; rank configurations only on validation.
    small=np.column_stack([sigma[ek],vnorm[ek],rrange[ek]/p[ek],volrel[ek]]).astype(np.float32)
    models=[]
    for h in [30,60,120,240,480,720]:
        valid=exi+h<N;endix=np.minimum(exi+h,N-1)
        gross=ed*(op[endix]/op[exi]-1)
        hh=ext(hi,h,True)[exi];ll=ext(lo,h,False)[exi]
        favorable=np.where(ed==1,hh/op[exi]-1,1-ll/op[exi])
        adverse=np.where(ed==1,1-ll/op[exi],hh/op[exi]-1)
        cost=2*.0113/(.1*p[ek])+.002+.0001*h/480
        move=(np.maximum(favorable,adverse)>=np.maximum(.01,2*cost)).astype(np.int8)
        direct=(gross>0).astype(np.int8)
        tr=(et>=START)&(et+h*60<train_end)&valid;ca=(et>=train_end)&(et+h*60<cal_end)&valid
        def fit(x,y):
            m=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=300))
            m.fit(x[tr],y[tr]);return m
        pm=fit(X,move).predict_proba(X)[:,1];pb=fit(small,move).predict_proba(small)[:,1]
        pd=fit(X,direct).predict_proba(X)[:,1]
        # Also test the raw trailing-volatility score (no training).
        diag={"h":h,"train_n":int(tr.sum()),"cal_n":int(ca.sum())}
        for w,(a,b) in {"calibration":(train_end,cal_end),**windows}.items():
            if w.startswith("fold"):continue
            m=(et>=a)&(et+h*60<b)&valid
            diag[w]={"n":int(m.sum()),"movement_auc":float(roc_auc_score(move[m],pm[m])),"volatility_baseline_auc":float(roc_auc_score(move[m],pb[m])),"raw_volatility_auc":float(roc_auc_score(move[m],sigma[ek[m]])),"direction_auc":float(roc_auc_score(direct[m],pd[m])),"movement_brier":float(brier_score_loss(move[m],pm[m])),"direction_brier":float(brier_score_loss(direct[m],pd[m]))}
        emit("V613_MODEL",diag);models.append(diag)
        local=[];outs={};allgroups={}
        for mode,target,stop in [("fixed",0.,0.),("t10_s05",.01,.005),("t15_s075",.015,.0075),("t20_s10",.02,.01)]:
            empty=np.zeros(len(ix));out=outcomes(ix,op,hi,lo,h,int(mode!="fixed"),target,stop,empty,empty)
            outs[mode]=out
            ss=(ed+1)//2
            ev=out[ek,ss]
            pathgross=ed*(ev[:,1]/op[exi]-1)
            # V6.11 outcome labels: stop, timeout, target. Fixed uses direction only.
            if mode!="fixed":
                lab=ev[:,3].astype(np.int8)
                classifier=fit(X,lab);probs=classifier.predict_proba(X)
                pt=probs[:,list(classifier.classes_).index(1)]
                ps=probs[:,list(classifier.classes_).index(-1)]
                ptime=probs[:,list(classifier.classes_).index(0)]
                # Timeout payoff estimated on train only, not assumed zero.
                timeout_mean=float(pathgross[tr&(lab==0)].mean()) if (tr&(lab==0)).any() else 0.
                expected=pt*target-ps*stop+ptime*timeout_mean-cost
                pathdiag={"h":h,"mode":mode,"timeout_mean":timeout_mean}
                for w,(a,b) in {"calibration":(train_end,cal_end),**windows}.items():
                    if w.startswith("fold"):continue
                    m=(et>=a)&(et+h*60<b)&valid
                    yy=lab[m]==1
                    pathdiag[w]={"n":int(m.sum()),"target_auc":float(roc_auc_score(yy,pt[m])) if len(np.unique(yy))==2 else None,"target_rate":float(yy.mean()),"stop_rate":float((lab[m]==-1).mean()),"above_cost":int((expected[m]>0).sum()),"brier":float(brier_score_loss(yy,pt[m]))}
                emit("V613_PATH_MODEL",pathdiag);models.append(pathdiag)
            else:
                # Gross-return estimate, separate from movement classifier.
                rrmodel=make_pipeline(StandardScaler(),Ridge(alpha=2000));rrmodel.fit(X[tr],gross[tr]);pred=rrmodel.predict(X)
                shrink=float(np.clip(np.dot(pred[ca],gross[ca])/max(np.dot(pred[ca],pred[ca]),1e-12),0,2));expected=pred*shrink-cost;pt=pd
            mq=float(np.quantile(pm[ca],.75));dq=float(np.quantile(pd[ca],.75));tq=float(np.quantile(pt[ca],.9));eq=float(np.quantile(expected[ca],.95))
            gates={"none":np.ones(len(ek),bool),"movement":pm>mq,"direction":pd>dq,"combined":(pm>mq)&(pd>dq),"path90":pt>tq,"net95":expected>eq,"net_positive":expected>0,"all_confirm":(pm>mq)&(pd>dq)&(expected>0)}
            groups={}
            for jn,name in enumerate(chosen):
                for direction in ["both","long","short"]:
                    m=ef==jn
                    if direction=="long":m&=ed==1
                    elif direction=="short":m&=ed==-1
                    for cx in ["all","utc12_18","high_vol","neutral","bull","bear"]:
                        for gate in (gates if cx=="all" else ["none","combined","net_positive"]):
                            sel=m&contexts[cx][ek]&gates[gate]&valid&(et>=cal_end)
                            groups[(name,cx,direction,gate)]=(ek[sel],ed[sel])
            for gate in ["combined","net95","net_positive","all_confirm"]:
                m=np.flatnonzero(gates[gate]&valid&(et>=cal_end))
                if len(m):
                    oo=np.lexsort((ef[m],-expected[m],ek[m]));m=m[oo];m=m[np.r_[True,np.diff(ek[m])!=0]]
                groups[("ensemble","all","both",gate)]=(ek[m],ed[m])
            if mode=="fixed" and h in [120,720]:
                name="V68_control" if h==120 else "V63_control"
                side=s["mean_revert15"] if h==120 else s["mean_revert60"]
                m=(side!=0)&((ts//60)%15==0)
                if h==720:m&=(side==-1)&(hr>=12)&(hr<18)
                groups[(name,"all","both" if h==120 else "short","none")]=(np.flatnonzero(m),side[m].astype(np.int8))
            allgroups[mode]=groups
            def run(mode,key,cap,w,sc="flat",bal=100,alloc=.5):
                a,b=bounds[w];ks,ds=allgroups[mode][key];fee,flat,slip,carry=scenarios[sc]
                v,y=sim_fee(ks,ds,ix,T,op,outs[mode],h,a,b,cap,float(bal),alloc,fee,flat,slip,carry)
                z=metrics(v);z.update(dict(zip(["mean_minutes","target_exits","stop_exits","time_exits"],map(float,y))));return z
            for key in groups:
                for cap in ([-1] if key[0].startswith("V") else [-1,1,3,0]):
                    for sc in ["flat","zero"]:
                        z=run(mode,key,cap,"validation",sc)
                        local.append(dict(h=h,mode=mode,name=key[0],context=key[1],direction=key[2],gate=key[3],cap=cap,scenario=sc,period="validation",capital=100,allocation=.5,**z))
        screen+=local
        selected={}
        def addsel(z,label):selected.setdefault((z["mode"],z["name"],z["context"],z["direction"],z["gate"],z["cap"]),[]).append(label)
        for sc in ["flat","zero"]:
            pool=[z for z in local if z["scenario"]==sc and z["n"]>=30 and not z["name"].startswith("V")]
            for label,sub in [("active",[z for z in pool if z["trades_day"]>=1]),("moderate",[z for z in pool if .25<=z["trades_day"]<1]),("selective",[z for z in pool if z["trades_day"]<.25])]:
                seen=set()
                for z in sorted(sub,key=score,reverse=True):
                    if z["name"] in seen:continue
                    seen.add(z["name"]);addsel(z,sc+"_"+label)
                    if len(seen)>=2:break
            for name in chosen+["ensemble"]:
                sub=[z for z in pool if z["name"]==name]
                if sub:addsel(max(sub,key=score),sc+"_family")
            for mode in outs:
                sub=[z for z in pool if z["mode"]==mode]
                if sub:addsel(max(sub,key=score),sc+"_exit")
            for gate in gates:
                sub=[z for z in pool if z["gate"]==gate]
                if sub:addsel(max(sub,key=score),sc+"_gate")
        for z in local:
            if z["name"].startswith("V") and z["scenario"]=="flat":addsel(z,"control")
        emit("V613_PROGRESS",{"h":h,"rows":len(local),"flat_positive30":sum(z["scenario"]=="flat" and z["ret"]>0 and z["n"]>=30 for z in local),"flat_active_positive30":sum(z["scenario"]=="flat" and z["ret"]>0 and z["n"]>=30 and z["trades_day"]>=1 for z in local),"selected":len(selected)})
        for (mode,name,cx,direction,gate,cap),labels in selected.items():
            key=(name,cx,direction,gate)
            def save(w,sc="flat",bal=100,alloc=.5):
                z=run(mode,key,cap,w,sc,bal,alloc);details.append(dict(h=h,mode=mode,name=name,context=cx,direction=direction,gate=gate,cap=cap,scenario=sc,period=w,capital=bal,allocation=alloc,labels=";".join(labels),**z));return pack(z)|{k:z[k] for k in ["mean_minutes","target_exits","stop_exits","time_exits"]}
            primary={w:save(w) for w in windows}
            sensitivity={sc:{w:save(w,sc) for w in ["development_oos","validation","test"]} for sc in scenarios if sc!="flat"}
            balances={str(b):save("test",bal=b) for b in [50,250,500]}
            emit("V613_RESULT",{"h":h,"mode":mode,"name":name,"context":cx,"direction":direction,"gate":gate,"cap":cap,"labels":labels,"periods":primary,"sensitivity":sensitivity,"balances":balances,"fold_positive":sum(v["ret"]>0 for w,v in primary.items() if w.startswith("fold")),"fold_count":sum(w.startswith("fold") for w in primary)})
        del outs,allgroups
        # Persist per-horizon results to retain partial evidence if job interrupted.
        for n,rows in [("screen",screen),("details",details)]:
            with open(f"v613_SOL_{n}.csv","w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        with open("v613_SOL_models.json","w") as f:json.dump(models,f,allow_nan=False)
    emit("V613_DONE",{"screen_rows":len(screen),"detail_rows":len(details),"no_orders":True,"limitations":["reused Binance proxy history","overlapping observations","unverified fee unit","direction is sign of setup return, not unconstrained market forecast","path probabilities use adverse-first OHLC proxy","timeout payoff pooled training mean","no actual margin or fill model","execution audit separate; not backfilled into history"]})
if __name__=="__main__":main("SOL")
