"""V6.9 Kraken small-account intraday strategy discovery.
Research only: train/calibrate before validation; reused historical test.
No account access, orders, or keys."""
import numpy as np, csv, sys, concurrent.futures as cf, datetime as dt, json
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from strategy_v68_intraday import get_month,START,END,D,ext,replay,metrics,passive_entries,emit
DURATIONS=[15,30,60,120,240,480,720]
CAPS=[-1,1,3,0]
BALANCES=[50,100,250,500]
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

    # Five-minute feature grid. Features end at the last completed minute.
    ix=np.flatnonzero(warm&((T//60)%5==0))
    ts=T[ix];p=c[j[ix]]
    hr=(ts//3600)%24;session=hr//6
    relvol=sv[ix]/np.maximum(mean(sv,1440)[ix],1e-9)
    shortvol=np.sqrt(np.maximum(1e-12,mean(lr**2,15)-mean(lr,15)**2))[ix]
    rng=(prevhi[j[ix]]-prevlo[j[ix]])/p
    gap=(c[j[ix]]-bh[ix])/p;gaplo=(c[j[ix]]-bl[ix])/p
    # Prior BTC return and relative strength, range, taker flow, volatility, time.
    X=np.column_stack([f1[ix],f5[ix],f15[ix],f60[ix],f240[ix],rr(1440)[ix],
        z5[ix],z15[ix],z60[ix],sv[ix],shortvol,relvol,flow[ix],vr[ix],m20[ix],m50[ix],btc[ix],
        rr(5,bc)[ix],rr(15,bc)[ix],rr(60,bc)[ix],f15[ix]-rr(15,bc)[ix],rng,gap,gaplo,
        np.sin(2*np.pi*hr/24),np.cos(2*np.pi*hr/24),regime[ix]]).astype(np.float32)
    if not np.isfinite(X).all():raise RuntimeError("nonfinite features")
    train_end=START+365*D;cal_end=train_end+90*D;val_start=END-455*D;test_start=END-180*D
    windows={"development_oos":(cal_end,val_start),"validation":(val_start,test_start),"test":(test_start,int(T[-1]+60))}
    # Only folds strictly after calibration; earlier archive cannot be an OOS model test.
    for a in range(cal_end,int(T[-1]+60)-90*D+1,90*D):
        windows["fold_"+dt.datetime.fromtimestamp(a,dt.timezone.utc).strftime("%Y-%m-%d")]=(a,a+90*D)
    bounds={w:tuple(int(np.searchsorted(T,t)) for t in ab) for w,ab in windows.items()}
    lot={"BTC":.0001,"SOL":.1}[asset]
    base=(0.,.0113,.001,.0001)
    scenarios={"flat":base,"zero_cost":(0.,0.,0.,0.),"fee_only":(0.,.0113,0.,0.),"slippage_only":(0.,0.,.001,0.),"low_slippage":(0.,.0113,.00025,.0001),"pct25":(.0025,0.,.001,.0001),"stress":(.004,0.,.003,.0005)}
    emptyent=np.zeros((1,2));emptyfill=np.zeros((1,2),np.int64)
    screen=[];details=[];diagnostics=[]
    emit("V69_DATA",{"asset":asset,"minutes":N,"decisions":len(ix),"train":[START,train_end],"calibration":[train_end,cal_end],"windows":windows,"feature_count":X.shape[1],"research_only":True})
    def score(z):return z["ret"]-.5*z["dd_proxy"]
    def pack(z):
        return {k:round(z[k],5) if z[k] is not None else None for k in ["ret","net","dd_proxy","n","trades_day","geometric_daily_pct","pf","payoff","win_rate","fees","funding","slippage","gross_wins","gross_losses","cost_share","min_rejections","unfilled","after_host"]}
    for h in DURATIONS:
        hh=ext(hi,h,True);ll=ext(lo,h,False)
        valid=ix+h<N
        # Purge labels crossing each chronological boundary.
        y=op[np.minimum(ix+h,N-1)]/op[ix]-1
        tr=(ts>=START)&(ts+h*60<train_end)&valid
        ca=(ts>=train_end)&(ts+h*60<cal_end)&valid
        sigma=np.maximum(sv[ix]*np.sqrt(h),.0002)
        # Prices known at decision time determine estimated costs.
        cost=2*.0113/(lot*p)+.002+.0001*h/480
        models={
          "ridge":(make_pipeline(StandardScaler(),Ridge(alpha=1000)),False),
          "ridge_scaled":(make_pipeline(StandardScaler(),Ridge(alpha=1000)),True),
          "tree":(HistGradientBoostingRegressor(max_iter=120,max_leaf_nodes=15,min_samples_leaf=300,l2_regularization=10,learning_rate=.06,random_state=69),False)}
        groups={}
        def add(name,side,mask):
            mask=mask&valid&(ts>=cal_end)&(side!=0)
            groups[name]=(ix[mask],side[mask].astype(np.int8))
        for name,(model,scaled) in models.items():
            target=y/sigma if scaled else y
            model.fit(X[tr],target[tr])
            pred=model.predict(X)*(sigma if scaled else 1.)
            # Calibration learns only a single multiplicative shrinkage per model.
            denom=float(np.dot(pred[ca],pred[ca]))
            shrink=float(np.clip(np.dot(pred[ca],y[ca])/max(denom,1e-12),0.,2.))
            pred=pred*shrink
            side=np.sign(pred)
            rawscore=np.abs(pred)
            diag={"model":name,"h":h,"train_n":int(tr.sum()),"cal_n":int(ca.sum()),"shrink":shrink}
            for w,(aa,bb) in {"calibration":(train_end,cal_end),**windows}.items():
                if w.startswith("fold_"):continue
                m=(ts>=aa)&(ts+h*60<bb)&valid
                if m.sum():
                    cor=float(np.corrcoef(pred[m],y[m])[0,1]) if np.std(pred[m])>0 else 0.
                    diag[w]={"correlation":cor,"signed_gross_bps":float(np.mean(side[m]*y[m])*10000),"above_cost_n":int((m&(rawscore>cost)).sum())}
            diagnostics.append(diag);emit("V69_MODEL",dict(asset=asset,**diag))
            # Calibrated net expectancy gate plus relaxed research diagnostics.
            for mult in [.5,1.,1.5]:
                for direction in ["both","long","short"]:
                    dm=np.ones(len(ix),bool) if direction=="both" else side==(1 if direction=="long" else -1)
                    add(f"{name}_cost{mult}_{direction}",side,dm&(rawscore>cost*mult))
            # Quantile thresholds frozen on calibration, never recalculated from final test.
            for q in [.95,.99]:
                threshold=np.quantile(rawscore[ca],q)
                for ss in [-1,0,1,2,3]:
                    add(f"{name}_q{q}_session{ss}",side,(rawscore>threshold)&((session==ss) if ss>=0 else True))
        # New rules: volatility-aware flow continuation and cross-asset divergence.
        cross=f15[ix]-rr(15,bc)[ix]
        local=signals["mean_revert15"][ix]
        rule={
          "flow_impulse":np.where((np.abs(flow[ix])>.25)&(vr[ix]>1.5)&(flow[ix]*f5[ix]>0),np.sign(flow[ix]),0),
          "liquidity_reversal":np.where((np.abs(z15[ix])>2)&(f1[ix]*z15[ix]<0)&(vr[ix]>1.5)&(flow[ix]*z15[ix]<0),-np.sign(z15[ix]),0),
          "compression_break":np.where((relvol<.85)&(vr[ix]>1.5),signals["breakout"][ix],0),
          "relative_reversal":np.where((np.abs(cross)>sigma)&(cross*f1[ix]<0),-np.sign(cross),0),
          "trend_pullback":np.where((regime[ix]*f60[ix]>0)&(regime[ix]*f15[ix]<0)&(regime[ix]*f1[ix]>0),regime[ix],0),
          "mean_revert15":local,"mean_revert60":signals["mean_revert60"][ix]}
        for name,side in rule.items():
            for vcut in [0.,1.5,2.5]:
                for ss in [-1,0,1,2,3]:
                    for direction in ["both","long","short"]:
                        dm=np.ones(len(ix),bool) if direction=="both" else side==(1 if direction=="long" else -1)
                        add(f"{name}_vol{vcut}_session{ss}_{direction}",side,dm&(sigma>=vcut*cost)&((session==ss) if ss>=0 else True))
        if h==720:
            add("V63_control",signals["mean_revert60"][ix],(signals["mean_revert60"][ix]==-1)&(session==2)&((ts//60)%15==0))
        if h==120:
            add("V68_SOL_2h_control",local,(ts//60)%15==0)
        def run(name,cap,w,sc="flat",bal=100,alloc=.5,limit=False,ent=emptyent,fill=emptyfill,record=False):
            ids,ds=groups[name];a,b=bounds[w];fee,flat,slip,carry=scenarios[sc]
            return metrics(replay(ids,ds,T,op,hi,lo,c,hh,ll,h,a,b,cap,float(bal),alloc,lot,fee,flat,slip,carry,limit,ent,fill,record))
        # Screen primary $100 account in both modeled actual-cost and frictionless cases.
        # Match execution signals/caps exactly; zero-cost equity trajectories can diverge.
        localrows=[]
        for name in groups:
            for cap in ([-1] if name.startswith(("V63","V68")) else CAPS):
                for sc in ["flat","zero_cost"]:
                    z=run(name,cap,"validation",sc)
                    localrows.append(dict(asset=asset,h=h,name=name,cap=cap,scenario=sc,period="validation",capital=100,allocation=.5,execution="market",**z))
        screen+=localrows
        selected={}
        def select(z,label):
            selected.setdefault((z["name"],z["cap"]),[]).append(label)
        # Select only on validation; rank each frequency bucket separately, minimum 30 trades.
        # Include best gross candidates even if fee-negative; never use test to choose.
        for sc in ["flat","zero_cost"]:
            rows=[z for z in localrows if z["scenario"]==sc and z["n"]>=30]
            for label,pool in [("active",[z for z in rows if z["trades_day"]>=1]),("moderate",[z for z in rows if .25<=z["trades_day"]<1]),("selective",[z for z in rows if z["trades_day"]<.25])]:
                seen=set()
                for z in sorted(pool,key=score,reverse=True):
                    if z["name"] in seen:continue
                    seen.add(z["name"]);select(z,sc+"_"+label)
                    if len(seen)>=2:break
        for name in groups:
            if name.startswith(("V63","V68")):selected[(name,-1)]=["control"]
        emit("V69_PROGRESS",{"asset":asset,"h":h,"groups":len(groups),"rows":len(localrows),"flat_positive_30":sum(z["scenario"]=="flat" and z["ret"]>0 and z["n"]>=30 for z in localrows),"flat_active_positive_30":sum(z["scenario"]=="flat" and z["ret"]>0 and z["n"]>=30 and z["trades_day"]>=1 for z in localrows),"zero_active_positive_30":sum(z["scenario"]=="zero_cost" and z["ret"]>0 and z["n"]>=30 and z["trades_day"]>=1 for z in localrows),"selected":len(selected)})
        ent,fill=passive_entries(op,hi,lo,c,h)
        for (name,cap),labels in selected.items():
            def save(w,sc="flat",bal=100,alloc=.5,limit=False):
                z=run(name,cap,w,sc,bal,alloc,limit,ent,fill,True)
                details.append(dict(asset=asset,h=h,name=name,cap=cap,scenario=sc,period=w,capital=bal,allocation=alloc,execution="passive_proxy" if limit else "market",labels=";".join(labels),**z))
                return z
            primary={w:save(w) for w in windows}
            for w in ["development_oos","validation","test"]:
                for sc in scenarios:
                    if sc!="flat":save(w,sc)
                for bal in BALANCES:
                    if bal!=100:save(w,bal=bal)
                save(w,alloc=.25);save(w,alloc=.75);save(w,limit=True)
            emit("V69_RESULT",{"asset":asset,"h":h,"name":name,"cap":cap,"labels":labels,"periods":{w:pack(z) for w,z in primary.items()},"fold_positive":sum(z["ret"]>0 for w,z in primary.items() if w.startswith("fold_")),"fold_count":sum(w.startswith("fold_") for w in primary),"test_costs":{z["scenario"]:pack(z) for z in details if z["h"]==h and z["name"]==name and z["cap"]==cap and z["period"]=="test" and z["capital"]==100 and z["allocation"]==.5 and z["execution"]=="market"},"test_balances":{str(z["capital"]):pack(z) for z in details if z["h"]==h and z["name"]==name and z["cap"]==cap and z["period"]=="test" and z["scenario"]=="flat" and z["allocation"]==.5 and z["execution"]=="market"}})
    for name,rows in [("screen",screen),("details",details)]:
        if rows:
            with open(f"v69_{asset}_{name}.csv","w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    with open(f"v69_{asset}_models.json","w") as f:json.dump(diagnostics,f,allow_nan=False)
    emit("V69_DONE",{"asset":asset,"screen_rows":len(screen),"detail_rows":len(details),"no_orders":True,"limitations":["historical periods reused","minute Binance futures price proxies","frozen model train/calibration before replay; validation selection not fresh evidence","flat fee per increment unverified","fixed-duration exits","passive fill proxy, no queue model","no leverage or actual margin simulation","zero-cost path changes equity and size","90-day folds overlap major periods"]})
if __name__=="__main__":main(sys.argv[1])
