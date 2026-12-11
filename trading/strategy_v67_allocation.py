"""V6.7 intelligent capital allocation: frozen signals, common-window controls.
Research only. Spot/futures proxy candles; no exchange orders or account access."""
import numpy as np, csv, json, os, concurrent.futures as cf
from numba import njit
from strategy_v64_swing import fetch,OLD,WARM,END,START,H,D,ASSETS,iso
from strategy_v64_intraday import get_month
BALANCES=[50,100,250,500,1000,2000,3000,5000]
STRATEGIES=["original","confirmation"]
POLICIES=["swing_only","s90_i10","s75_i25","s60_i40","s50_i50","intraday_only","first_come","swing_reserve","adaptive","adaptive_cost_gate"]
def emit(k,v):print(k+"="+json.dumps(v,separators=(",",":"),allow_nan=False),flush=True)
@njit
def swing_candidates(raw,ii,side,m50,bear,a,b,offset,trail):
    # Events: direction, entry reference price, exit reference price, exit timestamp
    # (in hours from WARM), cumulative adverse financing notional-hours per unit,
    # and worst adverse movement. Entry choices use completed candles.
    n=len(ii);events=np.zeros((n,2,6))
    for t in range(a,b):
        if (t-a)%6!=offset:continue
        i=ii[t];end=ii[b-1]+4
        for k in range(2):
            d=side[t,k]
            if d==0:continue
            ent=raw[i,k,0];peak=ent;fin=0.;bad=0.;px=raw[end-1,k,3];ex=end
            for u in range(i,end):
                if u>i and (u-i)%24==0:
                    z=t+(u-i)//4
                    if (d==1 and m50[z,k]<0) or (d==-1 and not bear[z,k]):
                        px=raw[u,k,0];ex=u;break
                op,hi,lo,close=raw[u,k,:4]
                fin+=op;bad=max(bad,1-lo/ent if d==1 else hi/ent-1)
                stop=trail if trail>0 else (.08 if d==-1 else 0.)
                if stop:
                    tr=ent*(1-d*stop)
                    if trail>0:tr=max(tr,peak*(1-stop)) if d==1 else min(tr,peak*(1+stop))
                    if (d==1 and lo<=tr) or (d==-1 and hi>=tr):
                        px=min(op,tr) if d==1 else max(op,tr);ex=u+1;break
                peak=max(peak,close) if d==1 else min(peak,close)
            events[t,k,0]=d;events[t,k,1]=ent;events[t,k,2]=px;events[t,k,3]=ex;events[t,k,4]=fin;events[t,k,5]=bad
    return events
@njit
def sol_candidates(raw,idx,valid,side,wide):
    n=len(idx);ev=np.zeros((n,6));h=720
    for t in range(n):
        i=idx[t];d=side[t]
        if not valid[t] or d==0 or i+h>=len(raw):continue
        ent=raw[i,0];ex=i+h;px=raw[ex,0];fin=0.;bad=0.
        for u in range(i,i+h):
            op,hi,lo=raw[u,:3]
            fin+=op/60;bad=max(bad,1-lo/ent if d==1 else hi/ent-1)
            if wide:
                tr=ent*(1-d*.03)
                if (d==1 and lo<=tr) or (d==-1 and hi>=tr):
                    px=min(op,tr) if d==1 else max(op,tr);ex=u+1;break
                tr=ent*(1+d*.05)
                if (d==1 and hi>=tr) or (d==-1 and lo<=tr):
                    px=tr;ex=u+1;break
        ev[t,0]=d;ev[t,1]=ent;ev[t,2]=px;ev[t,3]=ex;ev[t,4]=fin;ev[t,5]=bad
    return ev
@njit
def replay(ev,marks,capital,alloc,lots,minqty,minusd,fee,slip,carry,flat,spot,shared,per_engine,days,policy):
    # ev indexed by 15min UTC. Exits settle before new entries. No borrowed
    # notional. Reserve budget across simultaneous engines; reject shorts on spot.
    cash=capital;peak=capital;dd=0.;qty=np.zeros(3);entry=np.zeros(3);entryref=np.zeros(3);exat=np.full(3,-1);exitref=np.zeros(3);fin=np.zeros(3);entryfee=np.zeros(3);last_exit=np.full(3,-99999);last_sol=-99999
    n=wins=losses=attempts=skips_min=skips_budget=skips_short=skips_cap=0
    gain=loss=grosswin=grossloss=fees=slippage=funding=turnover=util=0.
    engine_n=np.zeros(3);engine_pnl=np.zeros(3);engine_fees=np.zeros(3);engine_min=np.zeros(3);engine_budget=np.zeros(3);engine_reject=np.zeros(3);ewma=np.zeros(3);gross_ewma=np.zeros(3);gate_reject=0
    length=len(marks)
    for t in range(length):
        for k in range(3):
            if qty[k]!=0 and t>=exat[k]:
                d=np.sign(qty[k]);q=abs(qty[k]);ref=exitref[k];px=ref*(1-d*slip)
                comm=q*px*fee+(q/lots[k]*flat if flat>0 and lots[k]>0 else 0.)
                f=fin[k];gp=qty[k]*(ref-entryref[k]);sl=q*abs(entry[k]-entryref[k])+q*abs(px-ref)
                pnl=gp-sl-entryfee[k]-comm-f
                cash+=qty[k]*(px-entry[k])-comm-f
                fees+=comm;slippage+=q*abs(px-ref);funding+=f;turnover+=q*px
                grosswin+=max(0.,gp);grossloss+=max(0.,-gp);gain+=max(0.,pnl);loss+=max(0.,-pnl)
                # Only settled trades update adaptive history. Never inspect future candidate outcomes for priority.
                engine_n[k]+=1;engine_pnl[k]+=pnl;engine_fees[k]+=comm
                denom=max(q*entry[k],1e-9)
                ewma[k]=.8*ewma[k]+.2*pnl/denom
                gross_ewma[k]=.8*gross_ewma[k]+.2*gp/denom
                n+=1;wins+=pnl>0;losses+=pnl<0;qty[k]=0.;last_exit[k]=t
        eq=cash+np.sum(qty*(marks[t]-entry));gross=np.sum(np.abs(qty)*marks[t])
        if t<length-1 and eq>0:
            for k in range(3):
                d,ep,xp,xt,fh,bad=ev[t,k]
                if d==0 or qty[k]!=0 or per_engine[k]<=0:continue
                # Same daily swing decision cannot re-enter after a trend exit.
                if k<2 and last_exit[k]==t:continue
                if k==2 and t-last_sol<7*96:skips_cap+=1;continue
                attempts+=1
                if spot and d<0:skips_short+=1;continue
                budget=max(0.,eq*alloc-gross)
                weight=per_engine[k]
                # Fixed splits cap each engine at entry; no forced rebalancing.
                # Reserve 75% of the exposure budget for swing, even while flat.
                if policy==7:
                    if k==2:weight=alloc*.25
                    else:weight=alloc
                # Adaptive policy uses shrinkage toward zero on settled trade returns,
                # with a swing-priority prior. Cap intraday share at 10%-40%.
                if policy>=8:
                    sw=ewma[0]*engine_n[0]/(engine_n[0]+5.)
                    it=ewma[2]*engine_n[2]/(engine_n[2]+5.)
                    share=min(.4,max(.1,.25+3.*(it-sw)))
                    weight=alloc*(share if k==2 else 1.)
                    if k==2 and policy==9 and engine_n[k]>=5:
                        # Fee gate uses prior gross outcomes, not the candidate exit.
                        est=2*fee+2*slip+(2*flat/(max(lots[k]*ep,1e-9)) if flat>0 else 0.)+carry*1.5
                        if gross_ewma[k]<=est:
                            gate_reject+=1;engine_reject[k]+=1;continue
                target=min(eq*weight,budget)
                if target<=0:skips_budget+=1;engine_budget[k]+=1;continue
                px=ep*(1+d*slip);q=target/px
                if lots[k]>0:q=np.floor(q/lots[k]+1e-10)*lots[k]
                if q<=0 or q+1e-12<minqty[k] or q*px+1e-9<minusd:
                    skips_min+=1;engine_min[k]+=1;continue
                # Reserve a fee buffer inside account cash (no leverage).
                comm=q*px*fee+(q/lots[k]*flat if flat>0 and lots[k]>0 else 0.)
                if gross+q*px+comm>eq:skips_budget+=1;engine_budget[k]+=1;continue
                qty[k]=d*q;entry[k]=px;entryref[k]=ep;exitref[k]=xp;exat[k]=int(xt)
                fin[k]=q*fh*carry/8 if not spot else 0.
                entryfee[k]=comm;cash-=comm;fees+=comm;engine_fees[k]+=comm;slippage+=q*abs(px-ep);turnover+=q*px
                gross+=q*px
                if k==2:last_sol=t
                eq=cash+np.sum(qty*(marks[t]-entry))
        eq=cash+np.sum(qty*(marks[t]-entry));peak=max(peak,eq);dd=max(dd,1-eq/max(peak,1e-9))
        util+=np.sum(np.abs(qty)*marks[t])/max(eq,1e-9)
    net=cash-capital
    return np.array([net,100*net/capital,100*dd,n,wins,losses,gain,loss,grosswin,grossloss,fees,slippage,funding,turnover,attempts,skips_min,skips_budget,skips_short,skips_cap,100*util/length,net-6*days/30.4375,engine_n[0],engine_n[2],engine_pnl[0],engine_pnl[2],engine_fees[0],engine_fees[2],engine_min[0],engine_min[2],engine_budget[0],engine_budget[2],gate_reject])
def main():
    # Exact same historical feeds and strategy features as earlier versions.
    with cf.ThreadPoolExecutor(max_workers=3) as pool:data=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    raw=np.stack([data[a] for a in ASSETS],axis=1);del data
    times=np.arange(OLD,END,4*H);ii=((times-WARM)//H).astype(int);j=ii-1
    o,hi,lo,c,vol=raw.transpose(2,0,1)
    def ret(k):return c[j]/c[j-k]-1
    def mean(x,k):
        cs=np.vstack([np.zeros((1,3)),np.cumsum(x,axis=0)])
        return (cs[j+1]-cs[j+1-k])/k
    lr=np.diff(np.log(c),axis=0,prepend=np.log(c[:1]));v=np.sqrt(np.maximum(0,mean(lr**2,72)-mean(lr,72)**2))
    m20=c[j]/mean(c,480)-1;m50=c[j]/mean(c,1200)-1;btc=ret(72)[:,0,None]+np.zeros_like(m20)
    bear=(m20<0)&(m50<0)&(btc<0);above=c[j]>mean(c,2400)
    base=np.where(above&(m50>0),1,np.where(bear&~above,-1,0))
    btcside=np.where(v<.006,base,0);btcside[:,1:]=0
    conf=np.where(ret(4)*btcside>0,btcside,0)
    pair=base.copy();pair[:,0]=np.where(abs(ret(72)[:,0])>.01,pair[:,0],0);pair[:,2]=0
    months=[f"{y:04d}-{m:02d}" for y in range(2023,2027) for m in range(1,13) if "2023-09"<=f"{y:04d}-{m:02d}"<"2026-12"]
    with cf.ThreadPoolExecutor(max_workers=6) as pool:parts=list(pool.map(lambda x:get_month(*x),[(a,m) for a in ASSETS for m in months]))
    errors=[(a,m,e) for a,m,arr,e in parts if e]
    if errors:raise RuntimeError(str(errors))
    btcmin=np.concatenate([arr for a,m,arr,e in parts if a=="BTC"]);sol=np.concatenate([arr for a,m,arr,e in parts if a=="SOL"]);del parts
    st=sol[:,0].astype(np.int64)
    if np.any(np.diff(st)!=60) or not np.array_equal(st,btcmin[:,0].astype(np.int64)):raise RuntimeError("Minute feed gap or mismatch")
    rr=sol[:,1:];sc=rr[:,3];bc=btcmin[:,4];del btcmin
    idx=np.flatnonzero(st%900==0);T=st[idx];sj=np.maximum(idx-1,0)
    def sm(x,k):
        cs=np.r_[0.,np.cumsum(x)];return (cs[sj+1]-cs[np.maximum(0,sj+1-k)])/np.minimum(sj+1,k)
    def sr(x,k):return x[sj]/x[np.maximum(0,sj-k)]-1
    m20s=sc[sj]/sm(sc,20*1440)-1;m50s=sc[sj]/sm(sc,50*1440)-1;bs=sr(bc,4320)
    regime=np.where((m20s>0)&(m50s>0)&(bs>0),1,np.where((m20s<0)&(m50s<0)&(bs<0),-1,0))
    lr=np.diff(np.log(sc),prepend=np.log(sc[0]));sv=np.sqrt(np.maximum(1e-12,sm(lr**2,240)-sm(lr,240)**2))
    z=sr(sc,60)/(sv*np.sqrt(60));sig=np.where((abs(z)>2)&(sr(sc,5)*z<0),-np.sign(z),0)
    valid=(idx>=50*1440)&(idx+720<len(st))&((T//3600%24)//6==2)
    short=np.where(sig==-1,sig,0);shortconf=np.where(sr(sc,15)*short>0,short,0);neutral=np.where(regime==0,sig,0)
    se=[sol_candidates(rr,idx,valid,s,wide) for s,wide in [(short,False),(shortconf,False),(neutral,True)]]
    emit("V66_DATA",{"swing_hours":len(raw),"sol_minutes":len(st),"minute_start":int(st[0]),"minute_end":int(st[-1]+60),"gap_count":0,"research_only":True})

    # Same V6.6 fee and lot assumptions, restricted to futures (spot cannot short).
    kr=np.array([.0001,.001,.1]);cb=np.array([.01,.1,5.])
    scenarios=[("kraken_flat",0.,kr,.001,.0001,.0113),("kraken_pct25",.0025,kr,.001,.0001,0.),
               ("kraken_pct10",.001,kr,.001,.0001,0.),("kraken_stress",.004,kr,.003,.0005,0.)]
    for f in [.1,.25,.5,1.]:scenarios.append(("coinbase_flat_"+str(f),0.,cb,.001,.0001,f))
    scenarios.extend([("coinbase_pct10",.001,cb,.001,.0001,0.),("coinbase_pct25",.0025,cb,.001,.0001,0.),("coinbase_stress",.004,cb,.003,.0005,0.)])
    windows={"older_overlap":(OLD+365*D,START),"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END)}
    # Also test non-overlapping 180-day windows on common BTC/SOL data.
    for a in range(START,END-180*D,180*D):
        if a+180*D<=int(st[-1]+60):windows["fold_"+iso(a)[:10]]=(a,a+180*D)
    keys=["net","ret","dd_proxy","n","wins","losses","winning_pnl","losing_pnl","gross_wins","gross_losses","fees","slippage","funding","turnover","attempts","skips_min","skips_budget","skips_short","skips_cap","util_pct","net_after_host","btc_n","sol_n","btc_pnl","sol_pnl","btc_fees","sol_fees","btc_min","sol_min","btc_budget","sol_budget","gate_reject"]
    fields=["family","policy","period","scenario","fee_per_side","flat_fee_per_increment","capital","allocation","days"]+keys+["pf","payoff","win_rate","cost_share_gross_net"]
    output=[]
    for w,(a0,b0) in windows.items():
        a=max(a0,int(st[0]+50*D));b=min(b0,int(st[-1]+60))
        if b<=a:continue
        a=((a+899)//900)*900;b=(b//900)*900
        grid=np.arange(a,b+1,900);nh=len(grid)
        hindex=np.clip((grid-WARM)//H-1,0,len(raw)-1)
        marks=np.zeros((nh,3));marks[:,:2]=c[hindex,:2];marks[:,2]=sc[np.clip(np.searchsorted(st,grid)-1,0,len(st)-1)]
        aa=int(np.searchsorted(times,a));bb=int(np.searchsorted(times,b))
        for family,ss,so in [("original",btcside,se[0]),("confirmation",conf,se[1])]:
            ev=np.zeros((nh,3,6))
            sw=swing_candidates(raw,ii,ss,m50,bear,aa,bb,0,.08)
            for t in np.flatnonzero((times>=a)&(times<b)&(sw[:,0,0]!=0)):
                q=(times[t]-a)//900;item=sw[t,0].copy();item[3]=min(nh-1,(WARM+int(item[3])*H-a)//900);ev[q,0]=item
            for t in np.flatnonzero((T>=a)&(T+720*60<b)&(so[:,0]!=0)):
                q=(T[t]-a)//900;item=so[t].copy();item[3]=min(nh-1,int(np.ceil((st[0]+int(item[3])*60-a)/900)));ev[q,2]=item
            for venue,f,lots,sl,car,flat in scenarios:
                # Main periods: all balances/allocations/scenarios; folds: primary venues,
                # representative balances and 50% exposure to keep workload bounded.
                if w.startswith("fold_") and venue not in ["kraken_flat","coinbase_flat_0.5"]:continue
                for cap in ([250,500,3000] if w.startswith("fold_") else BALANCES):
                    for alloc in ([.5] if w.startswith("fold_") else [.25,.5,.75]):
                        for pi,policy in enumerate(POLICIES):
                            weights=np.zeros(3)
                            shares=[1.,.9,.75,.6,.5,0.]
                            if pi<6:weights[0]=alloc*shares[pi];weights[2]=alloc*(1-shares[pi])
                            else:weights[0]=weights[2]=alloc
                            vals=replay(ev,marks,float(cap),alloc,lots,lots,0.,f,sl,car,flat,False,True,weights,(b-a)/D,pi)
                            z=dict(zip(keys,map(float,vals)));n=z["n"];loss=z["losing_pnl"];nw=z["wins"];nl=z["losses"]
                            z.update(family=family,policy=policy,period=w,scenario=venue,fee_per_side=f,flat_fee_per_increment=flat,capital=cap,allocation=alloc,days=(b-a)/D,
                                pf=z["winning_pnl"]/loss if loss else None,payoff=(z["winning_pnl"]/nw)/(loss/nl) if nw and nl and loss else None,
                                win_rate=100*nw/n if n else None,cost_share_gross_net=100*(z["fees"]+z["slippage"]+z["funding"])/(z["gross_wins"]-z["gross_losses"]) if z["gross_wins"]>z["gross_losses"] else None)
                            if abs(z["net"]-(z["gross_wins"]-z["gross_losses"]-z["fees"]-z["slippage"]-z["funding"]))>1e-5:raise RuntimeError("P&L reconciliation")
                            if abs(z["net"]-z["btc_pnl"]-z["sol_pnl"])>1e-5:raise RuntimeError("Engine P&L reconciliation")
                            output.append(z)
            emit("V67_PROGRESS",{"period":w,"family":family,"days":(b-a)/D,"rows":len(output)})
    with open("v67_results.csv","w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(output)
    # Validation-only selection per venue/family at representative balances, no final
    # test use for selection. Require both engines to execute to qualify as shared.
    def pack(z):
        ks=["ret","net","dd_proxy","n","btc_n","sol_n","btc_pnl","sol_pnl","fees","funding","slippage","skips_min","skips_budget","gate_reject","net_after_host","pf","payoff","cost_share_gross_net"]
        return [round(z[k],5) if z[k] is not None else None for k in ks]
    emit("V67_SCHEMA",["ret","net","dd_proxy","n","btc_n","sol_n","btc_pnl","sol_pnl","fees","funding","slippage","skips_min","skips_budget","gate_reject","net_after_host","pf","payoff","cost_share_gross_net"])
    for family in STRATEGIES:
        for venue,cap in [("kraken_flat",250),("kraken_flat",500),("kraken_flat",1000),("kraken_pct25",500),("coinbase_flat_0.5",2000),("coinbase_flat_0.5",3000),("coinbase_flat_1.0",3000)]:
            rows=[z for z in output if z["family"]==family and z["scenario"]==venue and z["capital"]==cap and z["allocation"]==.5]
            if not rows:continue
            val=[z for z in rows if z["period"]=="validation" and z["btc_n"]>=5 and z["sol_n"]>=5]
            winner=max(val,key=lambda z:z["ret"]-.25*z["dd_proxy"])["policy"] if val else None
            emit("V67_MAIN",{"family":family,"scenario":venue,"capital":cap,"selected_shared":winner,"policies":{p:{z["period"]:pack(z) for z in rows if z["policy"]==p and not z["period"].startswith("fold_")} for p in POLICIES},"folds":{p:[round(z["ret"],5) for z in rows if z["policy"]==p and z["period"].startswith("fold_")] for p in POLICIES}})
    emit("V67_DONE",{"rows":len(output),"policies":POLICIES,"families":STRATEGIES,"balances":BALANCES,"no_real_orders":True,"limitations":["shared/common windows only; older overlap short","frozen V6.6 counterfactual exit proxies","prior settled returns only for adaptive sizing; no proven AI forecast","fee gate may cease taking trades indefinitely within a window","15-minute marked drawdown with hourly BTC marks, not intrabar worst case","entry exposure cap only; price moves may exceed it","no forced preemption or actual venue fills","unverified all-in fees, funding proxy, contract eligibility and margin","historical periods reused"]})
if __name__=="__main__":main()
