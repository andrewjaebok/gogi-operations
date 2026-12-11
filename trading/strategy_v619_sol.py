"""V6.19 precision entry and path research. Research only; no orders or credentials."""
import concurrent.futures as cf, datetime as dt, json, csv, sys
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, log_loss
from strategy_v616_sol import get_day
from strategy_v615_sol import variable_out
from numba import njit
from strategy_v68_intraday import get_month, START, END, D, ext, metrics, emit

HORIZONS=[1,5,15,30,60,120]
LEVELS=[.001,.0025,.005,.0075,.01,.015,.02,.03]
def clean(v):
    if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [clean(x) for x in v]
    if isinstance(v,np.generic):return clean(v.item())
    if isinstance(v,float) and not np.isfinite(v):return None
    return v
def report(k,v):emit(k,clean(v))
def save(name,rows):
    with open("v619_"+name+".json","w") as f:json.dump(clean(rows),f,allow_nan=False)
def binary(y,p):
    n=len(y)
    if not n:return dict(n=0,rate=None,auc=None,ap=None,brier=None)
    return dict(n=n,rate=float(y.mean()),auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,ap=float(average_precision_score(y,p)) if y.sum()>0 else None,brier=float(brier_score_loss(y,p)))
def model(X,y,tr):
    m=HistGradientBoostingClassifier(max_iter=70,max_leaf_nodes=15,min_samples_leaf=120,l2_regularization=8,random_state=619)
    m.fit(X[tr],y[tr]);return m
# Scenario fields: percent fee per side, flat fee per lot, lot, spread half-width,
# adverse impact per taker side, funding per 8h, opening fee, passive entry flag.
# US deci fee-unit assumption and 5 SOL contract scenario separate.
SCENARIOS={
 "deci_taker":(.0,.0113,.1,.00018,.00032,.0001,0.,0),
 "deci_passive":(.0,.0113,.1,.00018,.00032,.0001,0.,1),
 "standard5_taker":(.0,.0113,5.,.00018,.00032,.0001,0.,0),
 "standard5_passive":(.0,.0113,5.,.00018,.00032,.0001,0.,1),
 "spot_margin_taker":(.008,0.,.001,.00018,.00032,0.,.0004,0),
 "hypothetical_low":(.0001,0.,.001,.00010,.00005,.0001,0.,0)}
PAIRS=[(.0025,.001),(.005,.0015),(.0075,.002),(.01,.0025),(.015,.004),(.02,.005),(.03,.0075)]
LEV=[1,2,3,5,10]
@njit
def replay(ks,dirs,ix,T,op,hi,lo,prev,h,a,b,tgs,sts,capital,lev,risk_mode,fee,flat,lot,half,impact,carry,opening,passive,maint,cooldown):
    eq=capital;peak=eq;dd=0.;n=win=lossn=nl=ns=target=stop=timeout=liq=unfilled=rrrej=minrej=marginrej=0
    gain=loss=fees=spread=slip=funding=liquidfees=turn=rrsum=pnls_l=pnls_s=0.
    lg=ll=sg=sl=lf=sf=lspr=sspr=limp=simp=lfin=sfin=0.;lw=sw=lln=sln=0
    nexti=a;days=(T[b-1]-T[a]+60)/86400
    for z in range(len(ks)):
        k=ks[z];i=ix[k];d=dirs[z];tg=tgs[k];st=sts[k]
        if i<a or i<nexti or i+h>=b:continue
        if T[i]//86400!=T[i+h]//86400:continue
        if eq<=0:break
        u=i;ref=op[i]
        if passive:
            # Limit submitted using last completed close; strict penetration, no touch-only fills.
            # Only entry is passive; exit is always modeled taker. No actual queue reconstruction.
            ref=prev[i]*(1-d*half);u=-1
            for m in range(i,min(i+2,i+h)):
                if (d==1 and lo[m]<ref*(1-.0001)) or (d==-1 and hi[m]>ref*(1+.0001)):
                    u=m;break
            if u<0:unfilled+=1;nexti=min(i+2,i+h);continue
        entry=ref if passive else ref*(1+d*(half+impact))
        targetpx=ref*(1+d*tg);stoppx=ref*(1-d*st)
        tx=targetpx*(1-d*(half+impact));sx=stoppx*(1-d*(half+impact))
        perflat=flat/lot
        entrycost=entry*(fee+opening)+perflat
        risk=-d*(sx-entry)+entrycost+sx*fee+perflat+entry*carry*h/480
        reward=d*(tx-entry)-entrycost-tx*fee-perflat-entry*carry*h/480
        if risk<=0 or reward<2*risk:rrrej+=1;nexti=max(i+1,u+1);continue
        # 50% collateral allocation versus constant 0.5% planned account risk.
        qty=eq*.5*lev/entry
        if risk_mode:qty=min(qty,eq*.005/risk)
        qty=np.floor(qty/lot+1e-10)*lot
        if qty<lot:minrej+=1;nexti=max(i+1,u+1);continue
        f0=qty*entrycost
        # Hypothetical margin, not an exchange or broker-approved leverage schedule.
        if qty*entry/lev+f0>eq or qty*entry*maint+f0>=eq:marginrej+=1;nexti=max(i+1,u+1);continue
        ex=i+h;px=op[ex];reason=0;worst=entry
        # adverse first in same bar; maker target not allowed during fill bar.
        for m in range(u,i+h):
            bad=lo[m] if d==1 else hi[m];good=hi[m] if d==1 else lo[m]
            worst=min(worst,bad) if d==1 else max(worst,bad)
            # liquidation stress against whole account equity; assume worse of bar extreme
            # and opening before ordinary stop on ambiguous bars, plus $10 liquidation fee.
            if eq-f0+d*qty*(bad-entry)-qty*entry*carry*h/480 <= qty*bad*maint:
                px=min(op[m],bad) if d==1 else max(op[m],bad);ex=m+1;reason=-2;break
            if d*(bad-stoppx)<=0:
                px=min(op[m],stoppx) if d==1 else max(op[m],stoppx);ex=m+1;reason=-1;break
            if (not passive or m>u) and d*(good-targetpx)>=0:
                px=targetpx;ex=m+1;reason=1;break
        exitpx=px*(1-d*(half+impact));f1=qty*(exitpx*fee+perflat);fin=qty*entry*carry*(ex-u)/480
        lfee=10. if reason==-2 else 0.
        pnl=d*qty*(exitpx-entry)-f0-f1-fin-lfee
        f=f0+f1;sp=qty*half*(px+(0. if passive else ref));imp=qty*impact*(px+(0. if passive else ref))
        dd=max(dd,1-(eq-f0-fin+d*qty*(worst-entry))/max(peak,1e-9))
        eq+=pnl;peak=max(peak,eq);dd=max(dd,1-eq/max(peak,1e-9))
        n+=1;win+=pnl>0;lossn+=pnl<0;gain+=max(pnl,0.);loss+=max(-pnl,0.)
        fees+=f;spread+=sp;slip+=imp;funding+=fin;liquidfees+=lfee;turn+=qty*(entry+exitpx);rrsum+=reward/risk
        if d==1:
            nl+=1;pnls_l+=pnl;lg+=max(pnl,0.);ll+=max(-pnl,0.);lw+=pnl>0;lln+=pnl<0;lf+=f;lspr+=sp;limp+=imp;lfin+=fin+lfee
        else:
            ns+=1;pnls_s+=pnl;sg+=max(pnl,0.);sl+=max(-pnl,0.);sw+=pnl>0;sln+=pnl<0;sf+=f;sspr+=sp;simp+=imp;sfin+=fin+lfee
        target+=reason==1;stop+=reason==-1;timeout+=reason==0;liq+=reason==-2;nexti=ex+1+cooldown
    return np.array([100*(eq/capital-1),eq-capital,dd*100,n,win,lossn,gain,loss,nl,ns,pnls_l,pnls_s,fees,spread,slip,funding,liquidfees,turn,rrsum,target,stop,timeout,liq,unfilled,rrrej,minrej,marginrej,days,lg,ll,sg,sl,lw,sw,lln,sln,lf,sf,lspr,sspr,limp,simp,lfin,sfin])
def unpack(v):
    keys="ret net dd n wins losses gain loss long_n short_n long_pnl short_pnl fees spread slippage funding liquidation_fees turnover rr_sum target stop timeout liquidations unfilled rr_rejected min_rejected margin_rejected days long_gain long_loss short_gain short_loss long_wins short_wins long_losses short_losses long_fees short_fees long_spread short_spread long_slippage short_slippage long_fin_liq short_fin_liq".split()
    z=dict(zip(keys,map(float,v)))
    z.update(payoff=(z["gain"]/z["wins"])/(z["loss"]/z["losses"]) if z["wins"] and z["losses"] else None,pf=z["gain"]/z["loss"] if z["loss"] else None,win_rate=100*z["wins"]/z["n"] if z["n"] else None,planned_rr=z["rr_sum"]/z["n"] if z["n"] else None,trades_day=z["n"]/z["days"] if z["days"] else 0.,costs=sum(z[k] for k in ["fees","spread","slippage","funding","liquidation_fees"]),after_host=z["net"]-6*z["days"]/30.4375)
    for side in ["long","short"]:
        n=z[side+"_n"];w=z[side+"_wins"];l=z[side+"_losses"];g=z[side+"_gain"];b=z[side+"_loss"]
        z[side+"_win_rate"]=100*w/n if n else None;z[side+"_payoff"]=(g/w)/(b/l) if w and l else None;z[side+"_pf"]=g/b if b else None;z[side+"_trades_day"]=n/z["days"] if z["days"] else 0.
        z[side+"_costs"]=sum(z[side+"_"+k] for k in ["fees","spread","slippage","fin_liq"])
    return z

def main(h):
    months=[f"{y:04d}-{m:02d}" for y in range(2023,2027) for m in range(1,13) if "2023-09"<=f"{y:04d}-{m:02d}"<"2026-12"]
    chunks={"SOL":[],"BTC":[]}
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for a,m,ar,e in pool.map(lambda q:get_month(*q),[(a,m) for a in chunks for m in months]):
            if e:raise RuntimeError(str((a,m,e)))
            chunks[a].append(ar)
    data={a:np.concatenate(v) for a,v in chunks.items()};del chunks
    old_end=int(data["SOL"][-1,0])+60;days=[];errors=[]
    # December 1–10 already inspected; reused recent diagnostic, not blind holdout.
    for day in [f"2026-12-{i:02d}" for i in range(1,11)]:
        batch={a:get_day(a,day) for a in data}
        if any(e for _,e in batch.values()):errors.append([day,{a:e for a,(_,e) in batch.items()}]);break
        if any(int(ar[0,0])!=int(data[a][-1,0])+60 for a,(ar,_) in batch.items()):errors.append([day,"gap"]);break
        for a,(ar,_) in batch.items():data[a]=np.concatenate([data[a],ar])
        days.append(day)
    raw=data["SOL"];T=raw[:,0].astype(np.int64)
    assert np.all(np.diff(T)==60) and np.array_equal(T,data["BTC"][:,0].astype(np.int64))
    op,hi,lo,c,vol,buy=raw[:,1:].T;bc=data["BTC"][:,4];N=len(T)
    ix=np.flatnonzero((np.arange(N)>=50*1440)&((T//60)%1==0));ts=T[ix];j=ix-1;p=c[j]
    def ret(k,x=c):return x[j]/x[j-k]-1
    def avg(x,k):
        cs=np.r_[0.,np.cumsum(x,dtype=np.float64)];return (cs[ix]-cs[ix-k])/k
    def prior_range(k):
        return ext(hi[::-1].copy(),k,True)[::-1][j],ext(lo[::-1].copy(),k,False)[::-1][j]
    lr=np.diff(np.log(c),prepend=np.log(c[0]));sig=np.sqrt(np.maximum(1e-12,avg(lr*lr,240)-avg(lr,240)**2))
    feat={}
    for k in [1,2,3,5,15,30,60,120,240]:
        u,l=prior_range(k);r=ret(k)
        feat.update({f"return_{k}":r,f"btc_return_{k}":ret(k,bc),f"relative_{k}":r-ret(k,bc),f"range_{k}":(u-l)/p,f"position_{k}":(p-l)/np.maximum(u-l,1e-10),f"flow_{k}":2*avg(buy,k)/np.maximum(avg(vol,k),1e-12)-1,f"volume_ratio_{k}":avg(vol,k)/np.maximum(avg(vol,1440),1e-12),f"normalized_return_{k}":r/(sig*np.sqrt(k))})
    feat["acceleration_1_5"]=ret(1)-ret(5)/5;feat["acceleration_3_15"]=ret(3)-ret(15)/5
    feat["volatility"]=sig;feat["volatility_ratio"]=sig/np.sqrt(np.maximum(1e-12,avg(lr*lr,1440)-avg(lr,1440)**2))
    feat["compression"]=feat["range_60"]/np.maximum(feat["range_240"],1e-10)
    feat["flow_acceleration"]=feat["flow_5"]-feat["flow_60"]
    feat["hour_sin"]=np.sin(2*np.pi*(ts%86400)/86400);feat["hour_cos"]=np.cos(2*np.pi*(ts%86400)/86400)
    X=np.column_stack(list(feat.values())).astype(np.float32);assert np.isfinite(X).all()
    train_end=START+365*D;cal_end=train_end+90*D;val_start=END-455*D;test_start=END-180*D
    windows={"train":(START,train_end),"calibration":(train_end,cal_end),"development":(cal_end,val_start),"validation":(val_start,test_start),"test":(test_start,old_end)}
    if int(T[-1]+60)>old_end:windows["recent_reused"]=(old_end,int(T[-1]+60))
    train0=(ts>=START)&(ts<train_end);volcuts=np.quantile(sig[train0],[.25,.75])
    trend=ret(240)/(sig*np.sqrt(240))
    regimes={"all":np.ones(len(ix),bool),"high_vol":sig>=volcuts[1],"low_vol":sig<=volcuts[0],"uptrend":trend>1,"downtrend":trend<-1,"range":abs(trend)<=1}
    report("V619_DATA",dict(minutes=N,decisions=len(ix),features=len(feat),days=days,errors=errors,windows=windows,price_proxy="Binance USD-M futures",fee_verified=False,no_orders=True))
    prev=c[np.maximum(0,np.arange(N)-1)]
    # One horizon per worker. Every feature is available at the prior completed close.
    valid=(ix+h<N)&(ts//86400==(ts+h*60)//86400)
    msk={w:valid&(ts>=a)&(ts+h*60<b) for w,(a,b) in windows.items()}
    tr=msk["train"]&(ts//60%5==0);ca=msk["calibration"]&(ts//60%5==0)
    r1,r3,r5=ret(1),ret(3),ret(5)
    screens=[];details=[];path=[];econ=[];entrydiag=[]
    # Small movements plus larger controls from V6.18; no optimized test selection.
    configs=[("fixed025",.0025,.001),("fixed050",.005,.0015),("fixed075",.0075,.002),("fixed100",.01,.0025),("control150",.015,.004),("control200",.02,.005),("adaptive2",0.,2.),("adaptive25",0.,2.5)]
    scenarios={k:SCENARIOS[k] for k in ["deci_taker","standard5_taker","standard5_passive","hypothetical_low"]}
    # Adverse spread and impact stress, not a confirmed actual venue rate.
    scenarios["standard5_stress"]=(0.,.0113,5.,.00036,.00064,.0001,0.,0)
    # Full decision grid but five-minute training reduces runtime.
    for name,tg0,st0 in configs:
        if name.startswith("adaptive"):
            st=np.clip(sig*np.sqrt(h)*.7,.001,.006)
            # Fixed pre-entry cost budget (0.10%); venue-specific gate still applied.
            tg=st0*st+(st0+1)*.001+.0001
        else:
            tg=np.full(len(ix),tg0);st=np.full(len(ix),st0)
        out=variable_out(ix,op,hi,lo,h,tg,st)
        scores=[];targetprob=[]
        for d in [-1,1]:
            oo=out[:,(d+1)//2];y=oo[:,3].astype(np.int8)
            gross=d*(oo[:,1]/op[ix]-1)
            if len(np.unique(y[tr]))<3 or min(np.unique(y[tr],return_counts=True)[1])<15:
                scores.append(np.full(len(ix),-1.));targetprob.append(np.zeros(len(ix)));continue
            mdl=model(X,y,tr);prob=mdl.predict_proba(X);classes=list(mdl.classes_)
            # Normalize to gross stop distance; then translate predicted R to price return.
            # Learn timeout and barrier outcomes in training only.
            mu=np.array([(gross[tr&(y==k)]/st[tr&(y==k)]).mean() for k in classes])
            scores.append((prob@mu)*st);targetprob.append(prob[:,classes.index(1)])
            pri=np.array([np.mean(y[tr]==k) for k in classes])
            for w,m in msk.items():
                if w=="train" or not m.any():continue
                row=dict(h=h,config=name,side=d,period=w,n=int(m.sum()),target=float(np.mean(y[m]==1)),stop=float(np.mean(y[m]==-1)),timeout=float(np.mean(y[m]==0)),target_prediction=binary((y[m]==1).astype(np.int8),prob[m,classes.index(1)]),logloss=float(log_loss(y[m],prob[m],labels=classes)),baseline=float(log_loss(y[m],np.tile(pri,(m.sum(),1)),labels=classes)))
                path.append(row)
        del out
        # Pre-entry signals use only predictions available on that minute or earlier.
        for scenario,pars in scenarios.items():
            fee,flat,lot,half,impact,carry,opening,passive=pars
            cost=2*fee+2*flat/(lot*p)+(1 if passive else 2)*(half+impact)+carry*h/480+opening
            eligible=(tg-cost)>=1.98*(st+cost)
            econ.append(dict(h=h,config=name,scenario=scenario,median_test_cost=float(np.median(cost[msk["test"]])),test_eligible=int((eligible&msk["test"]).sum())))
            net=[s-cost for s in scores]
            for side in ["long","short","combined"]:
                if side=="long":score=net[1];direction=np.ones(len(ix),np.int8);tp=targetprob[1]
                elif side=="short":score=net[0];direction=-np.ones(len(ix),np.int8);tp=targetprob[0]
                else:
                    direction=np.where(net[1]>=net[0],1,-1).astype(np.int8);score=np.maximum(net[1],net[0]);tp=np.where(direction==1,targetprob[1],targetprob[0])
                local=[]
                for quant in [.90,.99]:
                    cutoff=max(0.,float(np.quantile(score[ca],quant)))
                    base=(score>cutoff)&eligible&valid
                    # Clustering is based only on previous signal, never hindsight.
                    prevbase=np.r_[False,base[:-1]]
                    prevdir=np.r_[0,direction[:-1]]
                    start=base&(~prevbase|(prevdir!=direction))
                    for rule in ["immediate","cluster","momentum_confirm","pullback_confirm","delayed_recheck"]:
                        if rule=="immediate":mask=base;cool=0
                        elif rule=="cluster":mask=start;cool=3
                        elif rule=="momentum_confirm":
                            mask=base&prevbase&(prevdir==direction)&(direction*r1>0)&(direction*r3>0);cool=3
                        elif rule=="pullback_confirm":
                            mask=base&prevbase&(prevdir==direction)&(direction*r5<0)&(direction*r1>0);cool=3
                        else:
                            prior=np.r_[np.zeros(3,bool),start[:-3]]
                            prior_dir=np.r_[np.zeros(3,np.int8),direction[:-3]]
                            mask=base&prior&(prior_dir==direction);cool=3
                        def run(w,capital=100.,lv=1,risk=1,maint=.15):
                            a,b=windows[w];aa,bb=map(int,np.searchsorted(T,[a,b]))
                            ks=np.flatnonzero(mask&(ts>=a)&(ts+h*60<b))
                            return unpack(replay(ks,direction[ks],ix,T,op,hi,lo,prev,h,aa,bb,tg,st,capital,lv,risk,*pars,maint,cool))
                        # Baseline: $1000, 3x hypothetical max, 0.5% planned account risk.
                        v=run("validation",1000.,3)
                        row=dict(h=h,config=name,scenario=scenario,side=side,quantile=quant,rule=rule,cutoff=cutoff,cooldown=cool,validation=v,signal_count=int((mask&msk["validation"]).sum()))
                        screens.append(row);local.append((row,mask))
                def qualifies(v):return v["n"]>=30 and v["ret"]>0 and (v["payoff"] or 0)>=2
                chosen=[(r,m) for r,m in local if qualifies(r["validation"])]
                # Matched controls for every entry rule, choose cutoff exclusively on validation.
                for rule in ["immediate","cluster","momentum_confirm","pullback_confirm","delayed_recheck"]:
                    pool=[(r,m) for r,m in local if r["rule"]==rule]
                    active=[(r,m) for r,m in pool if r["validation"]["n"]>=30]
                    lead=max(active or pool,key=lambda x:x[0]["validation"]["ret"]-.5*x[0]["validation"]["dd"] if x[0]["validation"]["n"] else -1e9)
                    if not any(r is lead[0] for r,m in chosen):chosen.append(lead)
                for row,mask in chosen:
                    cool=row["cooldown"];periods=[w for w in windows if w not in ["train","calibration"]]
                    base={w:run(w,1000.,3) for w in periods}
                    leverage=[]
                    if qualifies(base["validation"]):
                        for capital in [100.,1000.]:
                            for lv in [1,2,3,5]:
                                for risk in [0,1]:
                                    leverage.append(dict(capital=capital,leverage=lv,sizing="equal_risk" if risk else "equal_collateral",periods={w:run(w,capital,lv,risk) for w in periods}))
                    item=dict(row,qualifies_validation=bool(qualifies(base["validation"])),periods=base,leverage=leverage)
                    details.append(item)
                    if item["qualifies_validation"]:
                        report("V619_QUALIFIED",dict(row,periods=base))
        report("V619_PROGRESS",dict(h=h,config=name,screen=len(screens),detailed=len(details),qualified=sum(x["qualifies_validation"] for x in details)))
        for n,rows in [("screen",screens),("details",details),("path",path),("economics",econ)]:save(str(h)+"_"+n,rows)
    def passes(v):return v["n"]>=30 and v["ret"]>0 and (v["payoff"] or 0)>=2
    summary={}
    for side in ["long","short","combined"]:
        a=[r for r in screens if r["side"]==side];q=[r for r in details if r["side"]==side and r["qualifies_validation"]]
        summary[side]=dict(screened=len(a),positive=sum(r["validation"]["ret"]>0 for r in a),qualified=len(q),test_qualified=sum(passes(r["periods"]["test"]) for r in q),all_three=sum(all(passes(r["periods"][w]) for w in ["development","validation","test"]) for r in q),daily_qualified=sum(passes(r["periods"]["test"]) and r["periods"]["test"]["trades_day"]>=1 for r in q))
    report("V619_DONE",dict(h=h,screen=len(screens),details=len(details),side_summary=summary,novel_holdout=False,no_orders=True))
if __name__=="__main__":main(int(sys.argv[1]))
