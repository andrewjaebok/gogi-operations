"""V6.6 fee audit: frozen signal rules, full chronological cash and position replay.
Research only. Spot/futures proxy candles; no exchange orders or account access."""
import numpy as np, csv, json, os, concurrent.futures as cf
from numba import njit
from strategy_v64_swing import fetch,OLD,WARM,END,START,H,D,ASSETS,iso
from strategy_v64_intraday import get_month
BALANCES=[50,100,250,500,1000,2000,3000,5000]
STRATEGIES=["BTC_V62","BTC_V65_confirm","BTC_ETH_V61_relaxed","SOL_V63_short","SOL_V65_confirm","SOL_V63_neutral","SHARED_BTC_SOL","SHARED_confirm"]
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
def replay(ev,marks,capital,alloc,lots,minqty,minusd,fee,slip,carry,flat,spot,shared,per_engine,days):
    # ev indexed by 15min UTC. Exits settle before new entries. No borrowed
    # notional. Reserve budget across simultaneous engines; reject shorts on spot.
    cash=capital;peak=capital;dd=0.;qty=np.zeros(3);entry=np.zeros(3);entryref=np.zeros(3);exat=np.full(3,-1);exitref=np.zeros(3);fin=np.zeros(3);entryfee=np.zeros(3);last_exit=np.full(3,-99999);last_sol=-99999
    n=wins=losses=attempts=skips_min=skips_budget=skips_short=skips_cap=0
    gain=loss=grosswin=grossloss=fees=slippage=funding=turnover=util=0.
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
                n+=1;wins+=pnl>0;losses+=pnl<0;qty[k]=0.;last_exit[k]=t
        eq=cash+np.sum(qty*(marks[t]-entry));gross=np.sum(np.abs(qty)*marks[t])
        if t<length-1 and eq>0:
            for k in range(3):
                d,ep,xp,xt,fh,bad=ev[t,k]
                if d==0 or qty[k]!=0:continue
                # Same daily swing decision cannot re-enter after a trend exit.
                if k<2 and last_exit[k]==t:continue
                if k==2 and t-last_sol<7*96:skips_cap+=1;continue
                attempts+=1
                if spot and d<0:skips_short+=1;continue
                budget=max(0.,eq*alloc-gross)
                target=min(eq*per_engine[k],budget)
                if target<=0:skips_budget+=1;continue
                px=ep*(1+d*slip);q=target/px
                if lots[k]>0:q=np.floor(q/lots[k]+1e-10)*lots[k]
                if q<=0 or q+1e-12<minqty[k] or q*px+1e-9<minusd:
                    skips_min+=1;continue
                # Reserve a fee buffer inside account cash (no leverage).
                comm=q*px*fee+(q/lots[k]*flat if flat>0 and lots[k]>0 else 0.)
                if gross+q*px+comm>eq:skips_budget+=1;continue
                qty[k]=d*q;entry[k]=px;entryref[k]=ep;exitref[k]=xp;exat[k]=int(xt)
                fin[k]=q*fh*carry/8 if not spot else 0.
                entryfee[k]=comm;cash-=comm;fees+=comm;slippage+=q*abs(px-ep);turnover+=q*px
                gross+=q*px
                if k==2:last_sol=t
                eq=cash+np.sum(qty*(marks[t]-entry))
        eq=cash+np.sum(qty*(marks[t]-entry));peak=max(peak,eq);dd=max(dd,1-eq/max(peak,1e-9))
        util+=np.sum(np.abs(qty)*marks[t])/max(eq,1e-9)
    net=cash-capital
    return np.array([net,100*net/capital,100*dd,n,wins,losses,gain,loss,grosswin,grossloss,fees,slippage,funding,turnover,attempts,skips_min,skips_budget,skips_short,skips_cap,100*util/length,net-6*days/30.4375])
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
    # Main fee scenarios: Kraken fractional published size + 0.25% fee;
    # Coinbase whole contracts with unverified fee scenarios; no exact account preview.
    # Spot is a separate long-only adaptation and rejects every short.
    scenarios=[]
    kr=np.array([.0001,.001,.1]);cb=np.array([.01,.1,5.]);tiny=np.array([1e-8,1e-8,1e-6]);zero=np.zeros(3)
    scenarios.append(("kraken_flat_per_minimum_unit",0.,kr,kr,0.,.001,.0001,.0113,False))
    # Published Kraken US all-in fee, conservatively charged per minimum increment.
    # Coinbase CDE exchange-only rate and all-in hypothetical sensitivities.
    for flat_fee in [.10,.25,.50,1.]:
        scenarios.append(("coinbase_flat_"+str(flat_fee),0.,cb,cb,0.,.001,.0001,flat_fee,False))
    for venue,lots in [("kraken_fractional",kr),("coinbase_whole",cb)]:
        for f in [.001,.0025]:
            scenarios.append((venue,f,lots,lots,0.,.001,.0001,0.,False))
        scenarios.append((venue+"_stress",.004,lots,lots,0.,.003,.0005,0.,False))
    scenarios.append(("research_fractional",.001,tiny,zero,0.,.001,.0001,0.,False))
    scenarios.append(("kraken_spot_taker",.008,tiny,np.array([.0001,.01,.05]),.5,.001,0.,0.,True))
    scenarios.append(("coinbase_spot_taker_assumed",.009,tiny,zero,1.,.001,0.,0.,True))
    # Fee-only maker-rate lower bounds, NOT passive-fill simulations.
    scenarios.append(("kraken_spot_maker_fee_proxy",.004,tiny,np.array([.0001,.01,.05]),.5,.001,0.,0.,True))
    scenarios.append(("coinbase_spot_maker_fee_proxy",.005,tiny,zero,1.,.001,0.,0.,True))
    windows={"older_holdout":(OLD+365*D,START),"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END)}
    keys=["net","ret","dd_proxy","n","wins","losses","winning_pnl","losing_pnl","gross_wins","gross_losses","fees","slippage","funding","turnover","attempts","skips_min","skips_budget","skips_short","skips_cap","util_pct","net_after_host"]
    fields=["strategy","period","scenario","fee_per_side","flat_fee_per_increment","capital","allocation","days","offset"]+keys+["pf","payoff","win_rate","cost_share_gross_wins","cost_share_gross_net"]
    output=[];summary=[]
    for w,(a0,b0) in windows.items():
        for group in ["swing","intraday","shared"]:
            a,b=a0,b0
            if group!="swing":a=max(a,int(st[0]+50*D));b=min(b,int(st[-1]+60))
            if b<=a:continue
            # UTC-aligned 15-minute grid, with final boundary for settlements.
            a=((a+899)//900)*900;b=(b//900)*900
            grid=np.arange(a,b+1,900);nh=len(grid)
            hindex=np.clip((grid-WARM)//H-1,0,len(raw)-1)
            marks=np.zeros((nh,3));marks[:,:2]=c[hindex,:2]
            if group!="swing":marks[:,2]=sc[np.clip(np.searchsorted(st,grid)-1,0,len(st)-1)]
            else:marks[:,2]=1.
            aa=int(np.searchsorted(times,a));bb=int(np.searchsorted(times,b))
            # Swing entry grid aligned to original UTC window; do not shift for shared start.
            for sn in (range(3) if group=="swing" else range(3,6) if group=="intraday" else range(6,8)):
                ev=np.zeros((nh,3,6))
                if sn<3 or sn>=6:
                    which=sn if sn<3 else sn-6
                    ss=[btcside,conf,pair][which];sw=swing_candidates(raw,ii,ss,m50,bear,aa,bb,0,.08 if which!=2 else 0.)
                    ids=np.flatnonzero((times>=a)&(times<b)&np.any(sw[:,:,0]!=0,axis=1))
                    for t in ids:
                        q=(times[t]-a)//900
                        for k in range(2):
                            if sw[t,k,0]==0:continue
                            item=sw[t,k].copy();item[3]=min(nh-1,(WARM+int(item[3])*H-a)//900)
                            ev[q,k]=item
                if sn>=3:
                    which=sn-3 if sn<6 else sn-6
                    ids=np.flatnonzero((T>=a)&(T+720*60<b)&(se[which][:,0]!=0))
                    for t in ids:
                        q=(T[t]-a)//900;item=se[which][t].copy()
                        item[3]=min(nh-1,int(np.ceil((st[0]+int(item[3])*60-a)/900)))
                        ev[q,2]=item
                for venue,f,lots,mq,usd,sl,car,flat,spot in scenarios:
                    # No spot-only SOL short strategy; skip unsupported entirely.
                    if spot and sn in [3,4]:continue
                    for cap in BALANCES:
                        for alloc in [.5]:
                            weights=np.zeros(3)
                            if sn==2:weights[:2]=alloc/2
                            elif sn<2:weights[0]=alloc
                            elif sn<6:weights[2]=alloc
                            else:weights[0]=weights[2]=alloc # competing engines, common cap
                            vals=replay(ev,marks,float(cap),alloc,lots,mq,usd,f,sl,car,flat,spot,sn>=6,weights,(b-a)/D)
                            z=dict(zip(keys,map(float,vals)));n=z["n"];loss=z["losing_pnl"];nw=z["wins"];nl=z["losses"]
                            z.update(strategy=STRATEGIES[sn],period=w,scenario=venue,fee_per_side=f,flat_fee_per_increment=flat,capital=cap,allocation=alloc,days=(b-a)/D,offset=0,
                              pf=z["winning_pnl"]/loss if loss else None,payoff=(z["winning_pnl"]/nw)/(loss/nl) if nw and nl and loss else None,
                              win_rate=100*nw/n if n else None,cost_share_gross_wins=100*(z["fees"]+z["slippage"]+z["funding"])/z["gross_wins"] if z["gross_wins"] else None,
                              cost_share_gross_net=100*(z["fees"]+z["slippage"]+z["funding"])/(z["gross_wins"]-z["gross_losses"]) if z["gross_wins"]>z["gross_losses"] else None)
                            # Reconciliation to gross market P&L less all modeled costs.
                            if abs(z["net"]-(z["gross_wins"]-z["gross_losses"]-z["fees"]-z["slippage"]-z["funding"]))>1e-5:raise RuntimeError("P&L reconciliation")
                            output.append(z)
                emit("V66_PROGRESS",{"period":w,"strategy":STRATEGIES[sn],"rows":len(output),"days":(b-a)/D})
    with open("v66_fee_audit.csv","w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(output)
    # All full rows in artifact. Compact main comparison and fee sensitivity in log.
    def pack(z):
        return [z["capital"],round(z["ret"],4),round(z["net"],3),int(z["n"]),int(z["skips_min"]),int(z["skips_budget"]),round(z["fees"],3),round(z["funding"],3),round(z["slippage"],3),round(z["dd_proxy"],3),round(z["net_after_host"],3),round(z["pf"],3) if z["pf"] is not None else None,round(z["payoff"],3) if z["payoff"] is not None else None,round(z["gross_wins"],3),round(z["gross_losses"],3),round(z["cost_share_gross_net"],3) if z["cost_share_gross_net"] is not None else None,round(z["cost_share_gross_wins"],3) if z["cost_share_gross_wins"] is not None else None]
    emit("V66_SCHEMA",["capital","ret_pct","net_usd","trades","minimum_rejections","budget_rejections","fees_usd","funding_usd","slippage_usd","drawdown_proxy_pct","net_after_host_usd","pf","payoff","gross_wins","gross_losses","cost_share_gross_net","cost_share_gross_wins"])
    for sn in STRATEGIES:
        for venue,fee in [("kraken_flat_per_minimum_unit",0.),("coinbase_flat_0.1",0.),("coinbase_flat_0.25",0.),("coinbase_flat_0.5",0.),("coinbase_flat_1.0",0.),("kraken_fractional",.0025),("coinbase_whole",.001),("kraken_spot_taker",.008),("coinbase_spot_taker_assumed",.009),("research_fractional",.001)]:
            rows=[z for z in output if z["strategy"]==sn and z["scenario"]==venue and z["fee_per_side"]==fee and z["allocation"]==.5]
            if rows:emit("V66_MAIN",{"strategy":sn,"scenario":venue,"fee":fee,"flat_fee":rows[0]["flat_fee_per_increment"],"periods":{w:[pack(z) for z in rows if z["period"]==w] for w in windows}})
        rows=[z for z in output if z["strategy"]==sn and z["capital"]==1000 and z["allocation"]==.5 and z["scenario"] in ["kraken_fractional","coinbase_whole"]]
        emit("V66_FEES",{"strategy":sn,"rows":[[z["scenario"],z["fee_per_side"],z["period"],round(z["ret"],4),int(z["n"])] for z in rows]})
        rows=[z for z in output if z["strategy"]==sn and z["scenario"]=="kraken_fractional" and z["fee_per_side"]==.0025 and z["capital"] in [100,250,500,1000] and z["period"] in ["validation","test"]]
        emit("V66_ALLOC",{"strategy":sn,"rows":[[z["capital"],z["allocation"],z["period"],round(z["ret"],4),int(z["n"]),round(z["dd_proxy"],3)] for z in rows]})
    emit("V66_DONE",{"rows":len(output),"strategies":len(STRATEGIES),"balances":BALANCES,"no_real_orders":True,"limitations":["historical price proxies, not venue-native contract candles","current lots applied retrospectively","funding adverse proxy on both sides","market slippage proxies","spot maker fee proxy not actual passive fills","15-minute marked drawdown","no exchange margin/liquidation simulation","shared replay uses common cap and chronological entry decisions","no private account eligibility or exact Coinbase futures fee verified"]})
if __name__=="__main__":main()
