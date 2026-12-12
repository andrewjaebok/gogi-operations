"""V8.4 observable trader behavior, matched controls, frozen LTC transfer.
Public read-only research. No order or account credentials."""
import argparse,hashlib,json,math,os,re,time,urllib.request,urllib.error
from collections import defaultdict
import numpy as np
import pandas as pd
from strategy_v619_sol import clean
END=pd.Timestamp("2026-12-11",tz="UTC")
START=END-pd.Timedelta(days=56)
COHORT_END=END-pd.Timedelta(days=14)
LEARN_END=END-pd.Timedelta(days=7)
COINS=["BTC","ETH","SOL","LTC","XRP","DOGE","AVAX","LINK"]
MS=60000; DAY=1440*MS
CAP=360
def ms(t):return int(pd.Timestamp(t).timestamp()*1000)
def ts(t):return pd.Timestamp(int(t),unit="ms",tz="UTC")
def save(n,x):
    with open("v84_"+n+".json","w") as f:json.dump(clean(x),f,allow_nan=False)
    print("V84_"+n.upper()+"="+json.dumps(clean(x),allow_nan=False)[:2200],flush=True)
def ident(a):return hashlib.sha256(("v84:"+a.lower()).encode()).hexdigest()[:16]
class API:
    def __init__(self):self.next=0.;self.audit=[]
    def call(self,payload=None,url="https://api.hyperliquid.xyz/info"):
        data=json.dumps(payload).encode() if payload is not None else None
        for attempt in range(4):
            delay=self.next-time.monotonic()
            if delay>0:time.sleep(delay)
            try:
                req=urllib.request.Request(url,data=data,headers={"Content-Type":"application/json","User-Agent":"V84 public research"})
                with urllib.request.urlopen(req,timeout=45) as r:raw=r.read()
                x=json.loads(raw)
                # Conservative weighted budget (< 800/min), including response size.
                weight=20+math.ceil(len(x)/20) if isinstance(x,list) else 20
                self.next=time.monotonic()+weight/12.
                self.audit.append(dict(kind=payload.get("type") if payload else "leaderboard",sha256=hashlib.sha256(raw).hexdigest(),rows=len(x) if isinstance(x,(list,dict)) else None))
                return x
            except (urllib.error.URLError,TimeoutError,ValueError) as e:
                self.next=time.monotonic()+min(60,4*2**attempt)
                if attempt==3:raise
    def fills(self,a):
        # Recursively split saturated intervals, no pagination boundary drops.
        # Recent-10k cap cannot establish full history; exclude accounts at cap.
        def part(lo,hi):
            x=self.call(dict(type="userFillsByTime",user=a,startTime=lo,endTime=hi,aggregateByTime=False))
            if not isinstance(x,list):raise ValueError("unexpected fill schema")
            if len(x)<2000:return x
            if hi==lo:raise ValueError("saturated single timestamp")
            mid=(lo+hi)//2
            return part(lo,mid)+part(mid+1,hi)
        # First check current most recent history to detect capped coverage.
        recent=self.call(dict(type="userFills",user=a,aggregateByTime=False))
        if not isinstance(recent,list):raise ValueError("unexpected latest fill schema")
        if not recent:return []
        x=part(ms(START),ms(END)-1)
        if len(x)>=10000:raise ValueError("recent history cap reached")
        if len(recent)>=2000 and len(x)>=9500:raise ValueError("near recent-history cap")
        # Check truncated early window: if history first fill newer than start
        # while 2000 recent fills and no older anchor, label uncertain, not pass.
        if len(recent)>=2000 and x and min(int(v["time"]) for v in x)>ms(START)+DAY:
            raise ValueError("early fill coverage not established")
        ids=set();out=[]
        for v in sorted(x,key=lambda v:(int(v["time"]),int(v["tid"]))):
            k=(v["coin"],v["tid"])
            if k in ids:raise ValueError("duplicate fill")
            ids.add(k);out.append(v)
        return out
def leaderboard(api):
    raw=api.call(url="https://stats-data.hyperliquid.xyz/Mainnet/leaderboard")
    rows=raw["leaderboardRows"] if isinstance(raw,dict) else raw
    candidates=[];seen=set()
    for v in rows:
        try:
            a=v["ethAddress"].lower()
            if not re.fullmatch(r"0x[0-9a-f]{40}",a) or a in seen:continue
            w=dict(v["windowPerformances"]);eq=float(v["accountValue"]);vol=float(w["month"]["vlm"])
            if not (1000<=eq<=1e7 and 10000<=vol<=1e8):continue
            seen.add(a)
            # Stratify on activity/equity, not leaderboard PnL rank.
            b=(int(np.log10(eq)),int(np.log10(vol)))
            candidates.append((a,b))
        except (KeyError,ValueError,TypeError):continue
    groups=defaultdict(list)
    for a,b in candidates:groups[b].append(a)
    for b in groups:groups[b].sort(key=lambda a:ident(a))
    sample=[]
    while len(sample)<CAP and any(groups.values()):
        for b in sorted(groups):
            if groups[b] and len(sample)<CAP:sample.append(groups[b].pop(0))
    save("A_sampling",dict(leaderboard_rows=len(rows),eligible=len(candidates),sampled=len(sample),ids=[ident(a) for a in sample],
        selection="current opt-in leaderboard; deterministic activity/equity strata; retrospective survivor bias remains"))
    return sample
def equity_history(p):
    d=dict(p);eq={}
    for k in ["perpAllTime","perpMonth","perpWeek","perpDay"]:
        for t,v in d.get(k,{}).get("accountValueHistory",[]):eq[int(t)]=float(v)
    pnl={}
    for t,v in d.get("perpAllTime",{}).get("pnlHistory",[]):pnl[int(t)]=float(v)
    return sorted(eq.items()),sorted(pnl.items())
def prior(hist,t,maxage=8*DAY):
    # Last strictly earlier public observation, no forward interpolation.
    ix=np.searchsorted([v[0] for v in hist],t,side="left")-1
    if ix<0 or t-hist[ix][0]>maxage:return None
    return hist[ix][1]
def classify_fill(p,q):
    if abs(p)<1e-9:return "entry"
    if abs(q)<1e-9:return "exit"
    if p*q<0:return "flip"
    return "add" if abs(q)>abs(p) else "reduce"
def reconstruct(fills,eq):
    """Flat-to-flat episodes; boundary positions censored; flips split fee pro rata."""
    active={};last={};episodes=[];bad=0;boundary=0;unsupported=0
    for f in fills:
        coin=f["coin"]
        if coin not in COINS:unsupported+=1;continue
        try:
            t=int(f["time"]);p=float(f["startPosition"]);sz=float(f["sz"]);px=float(f["px"])
            side=1 if f["side"]=="B" else -1 if f["side"]=="A" else 0
            fee=float(f["fee"]);gross=float(f["closedPnl"])
            if not side or sz<=0 or px<=0 or not np.isfinite([p,sz,px,fee,gross]).all() or f.get("feeToken","").strip()!="USDC":raise ValueError("unsupported fill")
            q=p+side*sz
            if abs(q)<max(1e-9,sz*1e-9):q=0.
            if coin in last and abs(last[coin]-p)>max(1e-8,abs(p)*1e-7):
                bad+=1;active.pop(coin,None)
            last[coin]=q;typ=classify_fill(p,q)
            ev=prior(eq,t)
            if abs(p)>1e-9 and coin not in active:
                boundary+=1
                if typ!="flip":continue
            def new(q,fee):
                return dict(coin=coin,side=int(np.sign(q)),entry=t,entry_px=px,actions=[dict(t=t,px=px,action="entry",qty=abs(q),position=q,fee=fee,aggressive=bool(f["crossed"]))],gross=0.,fees=fee,entry_notional=abs(q)*px,
                    open_notional=abs(q)*px,peak_ratio=abs(q)*px/ev if ev and ev>0 else None,missing_equity=not(ev and ev>0))
            def append(ep,kind,qty,post,fee,gross):
                ep["actions"].append(dict(t=t,px=px,action=kind,qty=qty,position=post,fee=fee,aggressive=bool(f["crossed"])))
                ep["fees"]+=fee;ep["gross"]+=gross
                if kind=="add":ep["open_notional"]+=qty*px
                if ev and ev>0:ep["peak_ratio"]=max(ep["peak_ratio"] or 0,abs(post)*px/ev)
                else:ep["missing_equity"]=True
            def close(ep):
                ep.update(exit=t,exit_px=px,minutes=(t-ep["entry"])/MS,net=ep["gross"]-ep["fees"])
                ep["net_bps"]=10000*ep["net"]/ep["open_notional"]
                episodes.append(ep)
            if typ=="entry":active[coin]=new(q,fee)
            elif typ=="flip":
                closefee=fee*abs(p)/sz
                if coin in active:
                    ep=active.pop(coin);append(ep,"exit",abs(p),0.,closefee,gross);close(ep)
                active[coin]=new(q,fee-closefee)
            elif coin in active:
                ep=active[coin];append(ep,typ,sz,q,fee,gross)
                if typ=="exit":close(ep);active.pop(coin)
        except (ValueError,KeyError,TypeError,OverflowError):
            bad+=1;active.pop(coin,None);last.pop(coin,None)
    return episodes,dict(discontinuities=bad,boundary_fills=boundary,unsupported_fills=unsupported,open_at_end=len(active))
def cohort(ep,eq,pnl,audit):
    pre=[e for e in ep if ms(START)<=e["entry"] and e["exit"]<ms(COHORT_END)]
    if audit["discontinuities"] or len(pre)<20:return "excluded",dict(reason="continuity or sample",n=len(pre))
    if any(e["missing_equity"] for e in pre):return "excluded",dict(reason="equity coverage",n=len(pre))
    peak=max(e["peak_ratio"] or 0 for e in pre)
    if peak>3:return "excluded",dict(reason="observed per-position exposure >3x",n=len(pre),peak_ratio=peak)
    weeks=np.zeros(6);net=np.array([e["net"] for e in pre])
    for e in pre:weeks[min(5,(e["exit"]-ms(START))//(7*DAY))]+=e["net"]
    active=sum(weeks!=0);intraday=float(np.mean([e["minutes"]<=720 for e in pre]))
    total=float(net.sum());wins=net[net>0];loss=-net[net<0]
    top=float(wins.max()/wins.sum()) if len(wins) else 0.
    worst=float(loss.max()/loss.sum()) if len(loss) else 0.
    p0=prior(pnl,ms(START)+1);p1=prior(pnl,ms(COHORT_END))
    v=prior(eq,ms(START)+1)
    if p0 is None or p1 is None or not v or v<=0:return "excluded",dict(reason="portfolio discovery coverage",n=len(pre))
    change=p1-p0
    d=dict(n=len(pre),net=total,weekly=weeks.tolist(),active_weeks=int(active),positive_weeks=int(sum(weeks>0)),negative_weeks=int(sum(weeks<0)),intraday_share=intraday,peak_ratio=peak,portfolio_pnl_change=change,equity=v,median_minutes=float(np.median([e["minutes"] for e in pre])),median_notional=float(np.median([e["entry_notional"] for e in pre])),largest_win_share=top,largest_loss_share=worst)
    if active<4 or intraday<.6:return "excluded",dict(**d,reason="activity/duration")
    if total>0 and change>0 and sum(weeks>0)>=4 and top<=.5:return "profitable",d
    if total<0 and change<0 and sum(weeks<0)>=4 and worst<=.5:return "losing",d
    return "mixed",d
def collect(api,addresses):
    records=[];episodes=[]
    for ix,a in enumerate(addresses):
        id=ident(a)
        try:
            f=api.fills(a)
            eq,pnl=equity_history(api.call(dict(type="portfolio",user=a)))
            ep,aud=reconstruct(f,eq)
            group,stats=cohort(ep,eq,pnl,aud)
            if f and aud["unsupported_fills"]/len(f)>.1:
                group="excluded";stats["reason"]="more than 10% of fills outside supported markets"
            records.append(dict(id=id,group=group,fill_count=len(f),**aud,**stats))
            if group!="excluded":
                for e in ep:e.update(id=id,group=group);episodes.append(e)
        except Exception as e:records.append(dict(id=id,group="excluded",reason=str(e)[:160]))
        if ix%20==19:
            save("B_accounts",records);save("C_episodes",episodes)
            print("V84_ACCOUNT_PROGRESS",ix+1,flush=True)
    save("B_accounts",records);save("C_episodes",episodes)
    return records,episodes
def candles(api,coin,minutes):
    end=ms(END);lo=end-(14*DAY+2*60*MS if minutes==5 else 2*DAY+2*60*MS)
    x=api.call(dict(type="candleSnapshot",req=dict(coin=coin,interval=str(minutes)+"m",startTime=lo,endTime=end-1)))
    if not isinstance(x,list) or not x:raise ValueError("empty candles")
    a=pd.DataFrame(x);a.index=pd.to_datetime(a.t,unit="ms",utc=True)
    a=a[["o","h","l","c","v"]].astype(float)
    if a.index.has_duplicates or not a.index.is_monotonic_increasing or not np.isfinite(a).all().all() or not ((a[["o","h","l","c"]]>0).all(axis=1)&(a.h>=a[["o","l","c"]].max(axis=1))&(a.l<=a[["o","h","c"]].min(axis=1))).all():raise ValueError("invalid candles")
    idx=pd.date_range(a.index[0],END-pd.Timedelta(minutes=minutes),freq=f"{minutes}min")
    return a.reindex(idx)
def feature_frame(a,minutes=5):
    # Bar indexed by open; decisions use only bars whose interval has completed.
    c=a.c;lp=np.log(c);r=lp.diff()
    step=lambda m:max(1,m//minutes)
    vol=np.sqrt(r.pow(2).rolling(step(60)).sum()).clip(lower=.0001)
    f=pd.DataFrame(index=a.index+pd.Timedelta(minutes=minutes))
    for m in [1,5,15,30,60]:
        if m>=minutes:f["r"+str(m)]=lp.diff(step(m)).to_numpy()
    f["vol"]=vol.to_numpy()
    hi=a.h.shift(1).rolling(step(60)).max();lo=a.l.shift(1).rolling(step(60)).min()
    f["range_pos"]=((c-lo)/(hi-lo).clip(lower=1e-10)).to_numpy()
    f["price"]=c.to_numpy()
    f["volume_ratio"]=(a.v/a.v.rolling(step(240)).median().clip(lower=1e-10)).to_numpy()
    f["regime"]=np.where(f.r60>f.vol,1,np.where(f.r60< -f.vol,-1,0))
    f["session"]=f.index.hour//8
    return f
def ctx(f,t):
    i=f.index.searchsorted(ts(t),side="right")-1
    if i<0 or ts(t)-f.index[i]>=pd.Timedelta(minutes=5):return None
    v=f.iloc[i]
    if not np.isfinite(v[["r5","r15","r30","r60","vol","range_pos","price","volume_ratio"]]).all():return None
    return v
def pattern(v,d):
    # Observable pattern, not intent. Same causal rule for transfer.
    if d*(v.range_pos-.5)>.5:return "breakout"
    if d*v.r60>v.vol and d*v.r5<0:return "trend_pullback"
    if d*v.r15< -v.vol:return "countertrend_reversal"
    if d*v.r15>v.vol*.5:return "momentum"
    return "other"
def position_state(pnl,peak,v,d):
    # Fixed bins in percent returns normalized by recent realized volatility.
    return ("winner" if pnl>0 else "loser",
        "giveback" if peak-pnl>=.5*v.vol else "stable",
        "opposing" if d*v.r5<-.25*v.vol else "supportive",
        "trend" if d*v.r60>v.vol else "nontrend")
def analyze(episodes,markets,minute):
    frames={s:feature_frame(a) for s,a in markets.items()}
    f1={s:feature_frame(a,1) for s,a in minute.items()}
    entries=[];actions=[];decisions=[];profiles=[];eligible=[]
    for e in episodes:
        s=e["coin"];d=e["side"]
        if s not in frames or not 0<e["minutes"]<=720 or e["entry"]<ms(COHORT_END) or e["exit"]>=ms(END):continue
        # Purge episodes crossing behavior split, do not learn from later exits.
        period="learn" if e["exit"]<ms(LEARN_END) else "holdout" if e["entry"]>=ms(LEARN_END) else "boundary"
        if period=="boundary":continue
        f=frames[s];v=ctx(f,e["entry"])
        if v is None:continue
        base=dict(id=e["id"],group=e["group"],coin=s,side=d,period=period,entry=e["entry"],exit=e["exit"],minutes=e["minutes"],net=e["net"],net_bps=e["net_bps"],notional=e["entry_notional"],pattern=pattern(v,d),regime=int(v.regime),session=int(v.session),win=e["net"]>0,vol=float(v.vol))
        for m in [5,15,30,60]:base["r"+str(m)]=float(v["r"+str(m)])
        base["r1"]=None
        if s in f1:
            g=f1[s];j=g.index.searchsorted(ts(e["entry"]),side="right")-1
            if j>=0 and ts(e["entry"])-g.index[j]<pd.Timedelta(minutes=1):
                x=g.iloc[j];base["r1"]=float(x.r1) if np.isfinite(x.r1) else None
        entries.append(base);eligible.append(e)
        p=e["entry_px"];peak=0.;trough=0.
        # Checkpoints start only after entry and use completed bars. First-entry
        # reference is comparable across adds, not reconstructed average cost.
        sub=f.loc[(f.index>ts(e["entry"]))&(f.index<ts(e["exit"]))]
        for t,x in sub.iterrows():
            if not np.isfinite(x[["price","r5","r60","vol"]]).all():continue
            ret=d*(x.price/p-1);peak=max(peak,ret);trough=min(trough,ret)
            next_actions=[a for a in e["actions"] if ms(t)<a["t"]<=ms(t)+5*MS]
            kinds={a["action"] for a in next_actions}
            act="exit" if "exit" in kinds else "reduce" if "reduce" in kinds else "add" if "add" in kinds else "hold"
            decisions.append(dict(**{k:base[k] for k in ["id","group","coin","side","period","pattern","regime","session","win"]},t=ms(t),pnl=float(ret),peak=float(peak),giveback=float(peak-ret),state="|".join(position_state(ret,peak,x,d)),action=act))
        for a in e["actions"]:
            x=ctx(f,a["t"])
            actions.append(dict(**{k:base[k] for k in ["id","group","coin","side","period","win","entry"]},**a,
                return_from_entry=d*(a["px"]/p-1),r5=float(x.r5) if x is not None else None,r15=float(x.r15) if x is not None else None))
        # Chart path before entry and through exit, full bars only for causality.
        g=f.loc[(f.index>=ts(e["entry"])-pd.Timedelta(minutes=60))&(f.index<=ts(e["exit"])+pd.Timedelta(minutes=30))]
        profiles.append(dict(id=e["id"],coin=s,entry=e["entry"],exit=e["exit"],side=d,period=period,group=e["group"],win=e["net"]>0,points=[[ms(t),float(d*(x/p-1))] for t,x in g.price.items() if np.isfinite(x)]))
    behavior=[]
    for e in eligible:
        acts=e["actions"];reduces=[x for x in acts if x["action"]=="reduce"];adds=[x for x in acts if x["action"]=="add"]
        first=reduces[0] if reduces else None
        behavior.append(dict(id=e["id"],group=e["group"],coin=e["coin"],period="learn" if e["exit"]<ms(LEARN_END) else "holdout",
            win=e["net"]>0,minutes=e["minutes"],net_bps=e["net_bps"],add_count=len(adds),reduce_count=len(reduces),
            first_reduce_minutes=(first["t"]-e["entry"])/MS if first else None,
            first_reduce_return=e["side"]*(first["px"]/e["entry_px"]-1) if first else None,
            final_return=e["side"]*(e["exit_px"]/e["entry_px"]-1),aggressive_fill_share=float(np.mean([x["aggressive"] for x in acts]))))
    save("EF_episode_behavior",behavior)
    save("D_entry_context",entries);save("D_chart_paths",profiles);save("EF_actions",actions);save("F_checkpoints",decisions)
    return pd.DataFrame(entries),pd.DataFrame(decisions),eligible,frames
def match_accounts(accounts):
    # Nearest losing control in discovery-only activity, equity, exposure,
    # duration, notional; without replacement, fixed deterministic tie-break.
    a=[x for x in accounts if x["group"]=="profitable"];b=[x for x in accounts if x["group"]=="losing"]
    cols=["n","equity","peak_ratio","median_minutes","median_notional"]
    def vec(x):return np.log1p([max(0,x[k]) for k in cols])
    if not a or not b:return []
    scale=np.std(np.array([vec(x) for x in a+b]),axis=0).clip(.1)
    out=[]
    for p in sorted(a,key=lambda x:x["id"])[:50]:
        if not b:break
        j=min(range(len(b)),key=lambda j:(np.linalg.norm((vec(p)-vec(b[j]))/scale),b[j]["id"]))
        q=b.pop(j);dist=float(np.linalg.norm((vec(p)-vec(q))/scale))
        if dist<=3:out.append(dict(profitable=p["id"],losing=q["id"],distance=dist))
    return out
def summary(entries,dec,matched,episodes,frames):
    if entries.empty or dec.empty or not matched:
        save("GH_comparison",dict(status="insufficient matched chart observations"));return None
    ids={x[k] for x in matched for k in ["profitable","losing"]}
    en=entries[entries.id.isin(ids)].copy();de=dec[dec.id.isin(ids)].copy()
    if en.empty or de.empty or not {"profitable","losing"}.issubset(set(en.group)):
        save("GH_comparison",dict(status="insufficient matched chart observations",matched_pairs=matched));return None
    # Compare like coin, side, UTC session, prior regime. Account-weighted
    # summary avoids high-frequency account dominance.
    strata=["period","coin","side","session","regime"]
    counts=en.groupby(strata+["group"]).size().unstack(fill_value=0)
    comparable=counts[(counts.get("profitable",0)>=3)&(counts.get("losing",0)>=3)].reset_index()[strata]
    en=en.merge(comparable,on=strata)
    de=de.merge(comparable,on=strata)
    if en.empty or de.empty:
        save("GH_comparison",dict(status="no sufficiently populated comparable strata",matched_pairs=matched));return None
    def aggregate(df,keys,values):
        if df.empty:return []
        return df.groupby(keys,dropna=False)[values].mean().reset_index().to_dict("records")
    en["r1"]=pd.to_numeric(en["r1"],errors="coerce")
    en["one"]=1;en["entry_win"]=en.win.astype(int);de["close_or_reduce"]=de.action.isin(["exit","reduce"]).astype(int)
    de["add_rate"]=(de.action=="add").astype(int)
    def account_weighted(df,keys,values):
        if df.empty:return []
        per=df.groupby(keys+["id"],dropna=False)[values].mean().reset_index()
        return aggregate(per,keys,values)
    entries_summary=account_weighted(en,["period","group","pattern","win"],["r1","r5","r15","r30","r60","net_bps","minutes"])
    action_summary=account_weighted(de,["period","group","state"],["close_or_reduce","add_rate","pnl","giveback"])
    # Trade-level matched pairs, same market/direction/session/regime,
    # comparable notional and volatility. Greedy one-to-one within each
    # discovery-matched wallet pair; never match on realized outcome.
    trade_matches=[]
    for match in matched:
        pp=en[en.id==match["profitable"]];ll=en[en.id==match["losing"]]
        for key,pgroup in pp.groupby(strata):
            lg=ll
            for col,val in zip(strata,key):lg=lg[lg[col]==val]
            remaining=list(lg.index)
            for _,p in pgroup.sort_values("entry").iterrows():
                if not remaining:break
                def dist(i):
                    q=lg.loc[i]
                    return abs(np.log(p.notional/q.notional))+abs(np.log(p.vol/q.vol))
                i=min(remaining,key=lambda i:(dist(i),i))
                if dist(i)>1.5:continue
                q=lg.loc[i];remaining.remove(i)
                trade_matches.append(dict(period=p.period,coin=p.coin,side=int(p.side),session=int(p.session),regime=int(p.regime),
                    profitable_id=p.id,losing_id=q.id,profit_entry=int(p.entry),loss_entry=int(q.entry),
                    profit_pattern=p.pattern,loss_pattern=q.pattern,distance=float(abs(np.log(p.notional/q.notional))+abs(np.log(p.vol/q.vol))),
                    profit_net_bps=float(p.net_bps),loss_net_bps=float(q.net_bps),profit_minutes=float(p.minutes),loss_minutes=float(q.minutes)))
    save("H_matched_trades",trade_matches)
    # Inactivity: compare intervals with no reconstructed complete position
    # versus entry intervals for covered coins on active days. Censored/open
    # positions and unseen orders mean this is not verified flatness or intent.
    inactive=[]
    epmap=defaultdict(list)
    for e in episodes:epmap[e["id"],e["coin"]].append(e)
    for (id,s),eps in epmap.items():
        if id not in ids or s not in frames:continue
        f=frames[s];g=eps[0]["group"]
        for day in sorted({ts(e["entry"]).floor("D") for e in eps}):
            sub=f.loc[(f.index>=day)&(f.index<day+pd.Timedelta(days=1))]
            if day<COHORT_END or day>=END:continue
            for t,x in sub.iterrows():
                if not np.isfinite(x[["vol","r60"]]).all():continue
                tm=ms(t)
                if any(e["entry"]<=tm<e["exit"] for e in eps):continue
                entering=any(tm<=e["entry"]<tm+5*MS for e in eps)
                inactive.append(dict(id=id,group=g,period="learn" if t<LEARN_END else "holdout",regime=int(x.regime),session=int(x.session),entry=int(entering),vol=float(x.vol)))
    ia=pd.DataFrame(inactive)
    save("GH_comparison",dict(matched_pairs=matched,comparable_strata=len(comparable),matched_entries=len(en),matched_checkpoints=len(de),
        entry_profiles=entries_summary,action_profiles=action_summary,
        matched_trade_pairs=len(trade_matches),inactivity=account_weighted(ia,["period","group","regime","session"],["entry","vol"]),
        inactivity_caveat="no reconstructed complete position is not verified flatness or deliberate inactivity"))
    # Rules frozen only from learning period, never use later behavior.
    tr=en[en.period=="learn"];td=de[de.period=="learn"];candidates=[]
    for pat in sorted(tr.pattern.unique()):
        a=tr[(tr.group=="profitable")&(tr.pattern==pat)];b=tr[(tr.group=="losing")&(tr.pattern==pat)]
        # Require actual trade-level comparable observations as well.
        mp=[x for x in trade_matches if x["period"]=="learn" and x["profit_pattern"]==pat and x["loss_pattern"]==pat]
        if len(mp)<10:continue
        if min(len(a),len(b))<20 or min(a.id.nunique(),b.id.nunique())<3:continue
        aa=a.groupby("id").net_bps.mean().mean();bb=b.groupby("id").net_bps.mean().mean()
        if aa>0 and aa>bb:candidates.append(dict(pattern=pat,profit_bps=float(aa),loss_bps=float(bb),n_profit=len(a),n_loss=len(b)))
    states=[]
    for state in sorted(td.state.unique()):
        a=td[(td.group=="profitable")&(td.state==state)];b=td[(td.group=="losing")&(td.state==state)]
        if min(len(a),len(b))<50 or min(a.id.nunique(),b.id.nunique())<3:continue
        aa=a.groupby("id").close_or_reduce.mean().mean();bb=b.groupby("id").close_or_reduce.mean().mean()
        if aa>=.15 and aa-bb>=.10:states.append(dict(state=state,profit_exit_rate=float(aa),loss_exit_rate=float(bb),n_profit=len(a),n_loss=len(b)))
    rule=dict(entry=max(candidates,key=lambda x:x["profit_bps"]-x["loss_bps"]) if candidates else None,exit_states=states,entry_candidates=candidates,
        source="learning period matched cohorts; association, not causal proof or optimal exit")
    # Later descriptive check of frozen decisions.
    held=en[en.period=="holdout"];hd=de[de.period=="holdout"]
    rule["heldout_entry"]=account_weighted(held[held.pattern==rule["entry"]["pattern"]] if rule["entry"] else held.iloc[:0],["group"],["net_bps","entry_win"])
    rule["heldout_exit"]=account_weighted(hd[hd.state.isin([x["state"] for x in states])],["group","state"],["close_or_reduce","pnl"])
    save("I_frozen_rules",rule)
    return rule
def transfer(rule):
    import strategy_v83_kraken_intraday as v83
    if not rule or not rule["entry"]:
        save("J_transfer",dict(status="blocked: no learning-period entry rule",qualified=0));return
    # Only LTC; no broadened asset search. Kraken native spot, US futures proxy.
    v83.CODES={"LTC":"PLTCUS"}
    perp,spot=v83.venue()
    if "LTC" not in perp:
        save("J_transfer",dict(status="blocked: exact LTC contract specs unavailable",qualified=0));return
    df=v83.download()["LTC"]
    b=df.resample("5min",closed="left",label="left").agg(dict(o="first",h="max",l="min",c="last",v="sum"))
    f=feature_frame(b);a=df[["o","h","l","c"]].to_numpy(float)
    rows=[];controls=[];paired=[];rules=rule["exit_states"];exitset={x["state"] for x in rules}
    anchors=df.index.get_indexer(f.index);valid=np.isfinite(f[["r5","r15","r60","vol","range_pos","price","volume_ratio"]]).all(axis=1).to_numpy()
    sg=np.zeros(len(f),np.int8)
    for j,v in enumerate(f.itertuples()):
        if not valid[j] or anchors[j]<1:continue
        up=pattern(v,1)==rule["entry"]["pattern"];dn=pattern(v,-1)==rule["entry"]["pattern"]
        if up!=dn:sg[j]=1 if up else -1
    # Two predeclared brackets, no optimization on Kraken outcomes.
    for tg,st,h in [(.02,.005,60),(.03,.0075,240),(.04,.01,360)]:
        out=v83.paths(a,anchors,tg,st,h)
        adapt=out.copy()
        for j in np.flatnonzero(sg):
            i=anchors[j];s=0 if sg[j]>0 else 1;d=sg[j];v=out[j,s]
            if i<1 or not np.isfinite(v[0]):continue
            p=a[i,0];peak=0.;worst=0.
            # Compare same fixed barrier path; adapt only before terminal event.
            for k in range(j+1,min(len(f),j+h//5+1)):
                z=anchors[k]
                if z<=i or z>=int(v[1]):break
                x=f.iloc[k]
                if not np.isfinite(x[["price","vol","r5","r60"]]).all():continue
                ret=d*(x.price/p-1);peak=max(peak,ret)
                if "|".join(position_state(ret,peak,x,d)) not in exitset:continue
                # Execution at following minute open only if observed, no fill
                # assumption on missing candle. Hard target/stop still apply.
                if not np.isfinite(a[z,0]):continue
                segment=a[i:z+1,2 if d==1 else 1]
                adverse=-d*(segment/p-1)
                worst=max(0.,float(np.nanmax(adverse))) if np.isfinite(adverse).any() else 0.
                adapt[j,s]=[d*(a[z,0]/p-1),z,0,worst,p];break
        # Same-signal path comparison is descriptive: overlapping signals are not
        # independent trades. Chronological replays below enforce one position.
        for period in ["calibration","validation","test_reused"]:
            m=v83.msk(f.index,period,h);ids=np.flatnonzero(m&(sg!=0));side=(sg[ids]<0).astype(int)
            fx=out[ids,side,0];ax=adapt[ids,side,0];ok=np.isfinite(fx)&np.isfinite(ax)
            paired.append(dict(period=period,horizon=h,signals=int(ok.sum()),changed=int(np.sum(ok&(np.abs(ax-fx)>1e-10))),
                mean_gross_difference_bps=float(np.mean(ax[ok]-fx[ok])*10000) if ok.any() else None))
            for seed in [84,184,284,384,484]:
                random=v83.placebo(sg,f.index,m,seed,"anchor")
                for sc,econ in v83.configs(perp,spot,"LTC").items():
                    rr=v83.replay(a,anchors,random,m,out,tg,st,h,econ)
                    controls.append(dict(period=period,horizon=h,scenario=sc,seed=seed,**rr))
        for name,o in [("fixed",out),("adaptive_exit",adapt)]:
            for period in ["calibration","validation","test_reused"]:
                m=v83.msk(f.index,period,h)
                for sc,econ in v83.configs(perp,spot,"LTC").items():
                    r=v83.replay(a,anchors,sg,m,o,tg,st,h,econ)
                    rows.append(dict(policy=name,target=tg,stop=st,horizon=h,period=period,scenario=sc,**r))
    save("J_transfer",dict(status="retrospective transfer only; US futures price proxy; no prospective qualification",rows=rows,random_fixed_controls=controls,matched_signal_path_diagnostics=paired,qualified=0,
        limitations="full-exit imitation only; partial fills/adds not transferred; no optimal-exit or native US futures claim"))
def smoke():
    start=ms(START)+DAY;eq=[(start-1000,1000.)]
    def fill(t,side,p,sz,px,pnl,tid):
        return dict(time=t,coin="LTC",side=side,startPosition=str(p),sz=str(sz),px=str(px),closedPnl=str(pnl),fee=".1",feeToken="USDC",crossed=True,tid=tid)
    f=[fill(start,"B",0,2,100,0,1),fill(start+MS,"B",2,1,101,0,2),fill(start+2*MS,"A",3,1,102,1.5,3),fill(start+3*MS,"A",2,3,103,5,4),fill(start+4*MS,"B",-1,1,100,3,5)]
    ep,a=reconstruct(f,eq)
    assert len(ep)==2 and a["discontinuities"]==0 and [x["action"] for x in ep[0]["actions"]]==["entry","add","reduce","exit"]
    assert abs(sum(x["fees"] for x in ep)-.5)<1e-8 and abs(sum(x["net"] for x in ep)-9.)<1e-8
    idx=pd.date_range(END-pd.Timedelta(days=2),periods=200,freq="5min")
    p=100+np.arange(200)*.02
    a=pd.DataFrame(dict(o=p,h=p+.1,l=p-.1,c=p,v=1.),index=idx)
    ff=feature_frame(a);assert ctx(ff,ms(idx[100]))["price"]==p[99]
    assert ctx(ff,ms(idx[100])+MS)["price"]==p[99]
    assert classify_fill(1.,2.)=="add" and classify_fill(-2.,-1.)=="reduce"
    assert classify_fill(1.,-1.)=="flip"
    # No qualifying cohort/rule must not silently become a trading strategy.
    import tempfile
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        try:
            os.chdir(d)
            assert summary(pd.DataFrame(),pd.DataFrame(),[],[],{}) is None
            transfer(None)
        finally:os.chdir(cwd)
    print("V84_SMOKE_PASSED",flush=True)
def main():
    api=API()
    try:
        accounts,ep=collect(api,leaderboard(api))
        markets={};minute={};audit=[]
        for s in COINS:
            for m,d in [(5,markets),(1,minute)]:
                try:
                    a=candles(api,s,m);d[s]=a
                    audit.append(dict(coin=s,interval=m,rows=int(a.c.notna().sum()),missing=int(a.c.isna().sum()),start=str(a.index[0]),end=str(a.index[-1])))
                except Exception as e:audit.append(dict(coin=s,interval=m,error=str(e)))
        save("D_coverage",audit)
        en,de,eligible,frames=analyze(ep,markets,minute)
        pairs=match_accounts(accounts);rule=summary(en,de,pairs,ep,frames)
        transfer(rule)
        save("gate",dict(qualified=0,accounts=len(accounts),groups=dict(pd.Series([a["group"] for a in accounts]).value_counts()),matched_pairs=len(pairs),entry_contexts=len(en),checkpoints=len(de),rule_discovered=bool(rule and rule["entry"]),
            prospective=False,reason="observational retrospective research; native Kraken US futures validation unavailable"))
    finally:save("source_audit",api.audit)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");args=p.parse_args()
    if args.smoke:smoke()
    else:main()
