"""V8.3 Kraken-first intraday research. Spot-native price history; US futures proxy only.
Public read-only sources. Never places orders."""
import argparse, hashlib, io, json, os, re, tempfile, urllib.request, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from numba import njit
from sklearn.ensemble import HistGradientBoostingRegressor
from strategy_v619_sol import clean
CODES=dict(BTC="PBTCUC",AAVE="PAVEUS",AVAX="PAVXUD",BCH="PBCHUS",ADA="PADAUK",LINK="PLNKUD",DOGE="PDOGUK",ETH="PETHUI",HBAR="PHBRUK",LTC="PLTCUS",DOT="PDOTUH",SHIB="PSHBUN",SOL="PSOLUS",XLM="PXLMUK",XTZ="PXTZUK",XRP="PXRPUH")
QUARTERS=["2026Q1","2026Q2","2026Q3"]
PERIODS={"train":("2026-01-01","2026-04-01"),"calibration":("2026-04-01","2026-07-01"),"validation":("2026-07-01","2026-09-01"),"test_reused":("2026-09-01","2026-10-01")}
PAIRS=[(.005,.00125,5),(.008,.002,15),(.012,.003,30),(.02,.005,60),(.03,.0075,240),(.08,.01,360),(.04,.01,720)]
SEEDS=[83,183,283,383,483]
START="2026-01-01";END="2026-10-01"
def save(name,x):
    with open("v83_"+name+".json","w") as f:json.dump(clean(x),f,allow_nan=False)
    print("V83_"+name.upper()+"="+json.dumps(clean(x),allow_nan=False)[:1800],flush=True)
def request(url,timeout=45):
    return urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"AI-Crypt V83 public research"}),timeout=timeout)
def get_json(url):
    with request(url) as f:return json.load(f)
def venue():
    out={};audit={}
    url="https://bitnomial.com/exchange/rulebook/product/crypto/"
    # Exact product codes from Kraken launch list. No guessed quantities.
    try:
        with request(url) as f:raw=f.read()
        tables=pd.read_html(io.BytesIO(raw))
        for tab in tables:
            if tab.shape[1]!=2:continue
            d={str(a).strip():str(b).strip() for a,b in tab.itertuples(index=False,name=None)}
            code=d.get("Product Code","")
            if code not in CODES.values():continue
            asset=next(k for k,v in CODES.items() if v==code)
            lot=d.get("Minimum Contract Size",d.get("Contract Size"))
            tick=d.get("Tick Size")
            if not lot or not tick:continue
            qty=float(re.search(r"[0-9][0-9,.]*",lot)[0].replace(",",""))
            inc=float(re.search(r"[0-9][0-9,.]*",tick)[0].replace(",",""))
            if qty>0 and inc>0:out[asset]=dict(code=code,lot=qty,tick=inc,source=url,raw=lot)
        audit["rulebook"]=dict(sha256=hashlib.sha256(raw).hexdigest(),parsed=len(out))
    except Exception as e:audit["rulebook"]=dict(error=str(e))
    # Independent confirmed specs, only if parsing unavailable.
    for s,lot,tick in [("BTC",.01,5.),("ETH",.5,.2),("SOL",5.,.01)]:
        if s not in out:out[s]=dict(code=CODES[s],lot=lot,tick=tick,source="Kraken published size; Bitnomial tick assumption",raw="fallback; tick unverified")
    for key,url in {
        "bitnomial_active_specs":"https://bitnomial.com/exchange/api/v1/prod/product/specs/?active=true",
        "bitnomial_active_data":"https://bitnomial.com/exchange/api/v1/prod/product/data/?active=true",
        "kraken_spot_pairs":"https://api.kraken.com/0/public/AssetPairs",
        "kraken_spot_tickers":"https://api.kraken.com/0/public/Ticker"
    }.items():
        try:
            x=get_json(url)
            if isinstance(x,dict) and x.get("error"):raise ValueError(str(x["error"]))
            audit[key]=dict(url=url,success=True,count=len(x.get("result",x)) if isinstance(x,dict) else len(x))
            save(key,x)
        except Exception as e:audit[key]=dict(url=url,error=str(e));x={}
        if key=="kraken_spot_pairs":pairs=x.get("result",{}) if isinstance(x,dict) else {}
    spot={}
    for s in CODES:
        wanted="XBTUSD" if s=="BTC" else s+"USD"
        for k,v in pairs.items():
            if v.get("altname")==wanted:
                try:
                    lot=10.**(-int(v["lot_decimals"]));minimum=float(v["ordermin"]);costmin=float(v["costmin"])
                    if min(lot,minimum,costmin)<=0 or v.get("status") not in [None,"online"]:continue
                    spot[s]=dict(pair=k,lot=lot,minimum=minimum,costmin=costmin,status=v.get("status"),tick=float(v.get("tick_size",0)))
                except (KeyError,ValueError,TypeError):pass
    save("A_venue",dict(launch_codes=CODES,perp_specs=out,spot_specs=spot,public_audit=audit,
        retail_us_order_api="not verified",native_perp_intraday_history="not verified; documented daily charts only"))
    return out,spot
def sample_microstructure(perp,spot):
    # Bounded public live observations, never historical backtest inputs.
    from datetime import datetime,timezone
    import time
    from websockets.sync.client import connect
    snapshots=[];errors=[];codes=[]
    try:
        specs=get_json("https://bitnomial.com/exchange/api/v1/prod/product/specs/?active=true")
        if not isinstance(specs,list):raise ValueError("unexpected active specs schema")
        for v in specs:
            code=str(v.get("symbol",""))
            if v.get("product_status")=="active" and any(code==x+"Z50" or code==x for x in CODES.values()):codes.append(code)
        if not codes:raise ValueError("no exact active symbols returned")
        with connect("wss://bitnomial.com/exchange/ws",open_timeout=15,close_timeout=3) as ws:
            ws.send(json.dumps(dict(type="subscribe",product_codes=[],channels=[dict(name="book",product_codes=codes),dict(name="trade",product_codes=codes)])))
            end=time.monotonic()+30
            while time.monotonic()<end and len(snapshots)<10000:
                try:
                    msg=json.loads(ws.recv(timeout=min(2,max(.01,end-time.monotonic()))))
                    snapshots.append(dict(received=datetime.now(timezone.utc).isoformat(),message=msg))
                except TimeoutError:continue
    except Exception as e:errors.append(dict(venue="Bitnomial",error=str(e)))
    save("E_live_bitnomial_messages",snapshots)
    depth=[]
    for s,p in spot.items():
        try:
            x=get_json("https://api.kraken.com/0/public/Depth?pair="+p["pair"]+"&count=10")
            if x.get("error"):raise ValueError(str(x["error"]))
            depth.append(dict(asset=s,received=datetime.now(timezone.utc).isoformat(),result=x["result"]))
        except Exception as e:errors.append(dict(venue="Kraken spot",asset=s,error=str(e)))
    save("E_live_spot_depth",depth)
    save("E_microstructure_audit",dict(symbols=codes,bitnomial_messages=len(snapshots),spot_snapshots=len(depth),errors=errors,
        status="short public live sample; not historical absorption or liquidation evidence"))
def archive_member(names,s):
    aliases={"BTC":["XBTUSD","XXBTZUSD","BTCUSD"],"ETH":["ETHUSD","XETHZUSD"],"LTC":["LTCUSD","XLTCZUSD"],"XRP":["XRPUSD","XXRPZUSD"],"DOGE":["DOGEUSD","XDGUSD","XXDGZUSD"],"XLM":["XLMUSD","XXLMZUSD"]}.get(s,[s+"USD"])
    found=[]
    for n in names:
        stem=Path(n).name.upper()
        if any(re.fullmatch(re.escape(a)+r"[_-]1(?:[_-]2026Q[123])?\.CSV",stem) for a in aliases):found.append(n)
    if len(found)!=1:raise ValueError("missing/ambiguous one-minute member "+s+" "+str(found[:5]))
    return found[0]
def download():
    audit=[];pieces={s:[] for s in CODES}
    for q in QUARTERS:
        url=f"https://assets.kraken.com/marketing/institutions/Kraken_OHLCVT_{q}.zip"
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"quarter.zip";sha=hashlib.sha256()
            try:
                with request(url,120) as r,open(path,"wb") as f:
                    while True:
                        b=r.read(1024*1024)
                        if not b:break
                        f.write(b);sha.update(b)
                with zipfile.ZipFile(path) as z:
                    for s in CODES:
                        try:
                            member=archive_member(z.namelist(),s)
                            with z.open(member) as f:a=pd.read_csv(f,header=None,names=["t","o","h","l","c","v","n"])
                            a=a.apply(pd.to_numeric,errors="raise")
                            a.index=pd.to_datetime(a.pop("t"),unit="s",utc=True)
                            start=pd.Timestamp(pd.Period(q,freq="Q").start_time,tz="UTC");end=pd.Timestamp((pd.Period(q,freq="Q")+1).start_time,tz="UTC")
                            if not len(a) or a.index.has_duplicates or not a.index.is_monotonic_increasing or not ((a.index>=start)&(a.index<end)&(a.index==a.index.floor("min"))).all():raise ValueError("invalid timestamps")
                            if not (np.isfinite(a.to_numpy()).all() and ((a[["o","h","l","c"]]>0).all(axis=1)&(a.h>=a[["o","c","l"]].max(axis=1))&(a.l<=a[["o","c","h"]].min(axis=1))&(a.v>0)&(a.n>0)).all()):raise ValueError("invalid candles")
                            pieces[s].append(a);audit.append(dict(quarter=q,asset=s,rows=len(a),member=member,archive_sha256=sha.hexdigest(),archive_bytes=path.stat().st_size))
                        except Exception as e:audit.append(dict(quarter=q,asset=s,error=str(e)))
            except Exception as e:audit.append(dict(quarter=q,error=str(e)))
            save("B_coverage",audit)
    idx=pd.date_range(START,END,freq="min",inclusive="left",tz="UTC")
    out={s:pd.concat(p).reindex(idx) for s,p in pieces.items() if len(p)==len(QUARTERS)}
    if not out:raise RuntimeError("no asset has complete quarterly archive coverage; no substitute data")
    return out
def msk(ts,period,h):
    s,e=PERIODS[period];return np.asarray((ts>=pd.Timestamp(s,tz="UTC"))&(ts+pd.Timedelta(minutes=h+6)<pd.Timestamp(e,tz="UTC")))
def features(df,peer):
    # Empty intervals are no-trade minutes, not invented execution prices.
    # Last observed close is used only to derive causal features.
    b=df.resample("5min",label="right",closed="left").agg(dict(o="first",h="max",l="min",c="last",v="sum",n="sum"))
    c=b.c.ffill(limit=12);lp=np.log(c);r=lp.diff()
    r15=lp.diff(3);r60=lp.diff(12);r240=lp.diff(48)
    vol=np.sqrt(r.pow(2).rolling(12).sum()).clip(lower=.0001)
    prevhi=b.h.shift(1).rolling(12,min_periods=9).max();prevlo=b.l.shift(1).rolling(12,min_periods=9).min()
    pos=(c-b.l)/(b.h-b.l).clip(lower=1e-12)
    vz=b.v/b.v.rolling(48).median().clip(lower=1e-12)
    typ=(b.h+b.l+b.c)/3
    vwap=(typ*b.v).groupby(b.index.shift(-1,freq="min").floor("D")).cumsum()/b.v.groupby(b.index.shift(-1,freq="min").floor("D")).cumsum().clip(lower=1e-12)
    dist=np.log(c/vwap)
    peer15=peer.reindex(b.index).diff(3);resid=r15-peer15
    sd=resid.rolling(48).std().clip(lower=.0001)
    good=b.c.notna()&(b.c.notna().rolling(48).sum()>=44)&vol.notna()
    def sig(x):return pd.Series(x,index=b.index).where(good,0).fillna(0).astype(np.int8).to_numpy()
    trend=np.sign(r240)
    d={
      "momentum":sig(np.where(r60.abs()>1.5*vol,np.sign(r60),0)),
      "reversal":sig(np.where(r15.abs()>vol,-np.sign(r15),0)),
      "breakout":sig(np.where(c>prevhi,1,np.where(c<prevlo,-1,0))),
      "failed_breakout":sig(np.where((b.l<prevlo)&(c>prevlo)&(pos>.6),1,np.where((b.h>prevhi)&(c<prevhi)&(pos<.4),-1,0))),
      "volume_rejection_proxy":sig(np.where((vz>3)&(pos>.75)&(r15<0),1,np.where((vz>3)&(pos<.25)&(r15>0),-1,0))),
      "jump_exhaustion_proxy":sig(np.where((r15.abs()>2*vol)&(np.sign(r)!=np.sign(r15)),-np.sign(r15),0)),
      "vwap_reversion":sig(np.where(dist>2*vol,-1,np.where(dist< -2*vol,1,0))),
      "compression_breakout":sig(np.where((vol.shift(1)<vol.rolling(72).quantile(.25))&(r.abs()>.5*vol),np.sign(r),0)),
      "trend_pullback":sig(np.where((r240.abs()>2*vol)&(trend*r15<-.5*vol)&(trend*r>0),trend,0)),
      "cross_asset_divergence":sig(np.where((peer15.abs()>vol)&(np.sign(peer15)*resid< -sd),np.sign(peer15),0)),
      "prior_style_reversal":sig(np.where((r15.abs()>1.5*vol)&(np.sign(r)!=np.sign(r15)),-np.sign(r15),0)),
      "session_range_breakout":sig(np.where((c>b.h.shift(1).rolling(48,min_periods=44).max()),1,np.where(c<b.l.shift(1).rolling(48,min_periods=44).min(),-1,0)))
    }
    # UTC session bins and market regime from past-only features. Thresholds fit Q1.
    X=np.column_stack([r,r15,r60,r240,vol,pos,np.log1p(vz.clip(0,1e5)),dist,resid,np.sin(b.index.hour*2*np.pi/24),np.cos(b.index.hour*2*np.pi/24)])
    valid=good.to_numpy()&np.isfinite(X).all(axis=1)
    session=(b.index.hour.to_numpy()//8).astype(int)
    regime=np.where(r240>vol,2,np.where(r240< -vol,0,1))
    return b,d,X,valid,session,regime
@njit
def paths(a,anchors,tg,st,h):
    out=np.full((len(anchors),2,5),np.nan)
    for z in range(len(anchors)):
        i=anchors[z];end=i+h
        if i<1 or end+5>=len(a) or not np.isfinite(a[i,0]):continue
        p=a[i,0]
        for s in range(2):
            d=1 if s==0 else -1;px=0.;ex=end;why=0;worst=0.
            for j in range(i,end):
                if not np.isfinite(a[j,0]):continue # documented no-trade interval
                bad=a[j,2] if d==1 else a[j,1];good=a[j,1] if d==1 else a[j,2]
                worst=max(worst,-d*(bad/p-1))
                if d*(bad-p*(1-d*st))<=0:
                    px=min(a[j,0],p*(1-d*st)) if d==1 else max(a[j,0],p*(1-d*st));ex=j;why=-1;break
                if d*(good-p*(1+d*tg))>=0:px=p*(1+d*tg);ex=j;why=1;break
            if why==0:
                while ex<=end+5 and not np.isfinite(a[ex,0]):ex+=1
                if ex>end+5:continue
                px=a[ex,0]
            out[z,s,0]=d*(px/p-1);out[z,s,1]=ex;out[z,s,2]=why;out[z,s,3]=worst;out[z,s,4]=p
    return out
@njit
def sim(a,anchors,sg,m,o,tg,st,h,lot,minimum,mincash,tick,spot,stress):
    eq=1000.;peak=eq;dd=0.;nexti=-1;n=0;cnt=np.zeros(8,np.int64);rr=0.;costsum=0.
    pnl=np.empty(len(sg));entries=np.empty(len(sg),np.int64)
    spread=.00036*(2 if stress else 1);impact=.00032*(2 if stress else 1)
    spotfee=.008
    # Reserve up to all potential eight-hour settlements; not native funding.
    reserve=(np.ceil(h/480.)+1)*.0001*(2 if stress else 1)
    for z in range(len(sg)):
        if not m[z] or sg[z]==0 or (spot and sg[z]<0) or eq<=0:continue
        i=anchors[z]
        if i<nexti:cnt[7]+=1;continue
        cnt[0]+=1
        if i<1 or i>=len(a) or not np.isfinite(a[i,0]):cnt[3]+=1;continue
        p=a[i,0];v=o[z,0 if sg[z]>0 else 1]
        if not np.isfinite(v[0]):cnt[3]+=1;nexti=i+h+6;continue
        # Conservative roundtrip cost at planned target (spot); futures proxy
        # includes two tick increments as execution allowance, not native fills.
        fee=spotfee*(2+tg) if spot else 2*.0113/(lot*p)+reserve
        cost=fee+spread+2*impact+2*tick/p
        # Check at last traded price from completed signal interval as well.
        j=i-1
        while j>=max(0,i-5) and not np.isfinite(a[j,3]):j-=1
        if j<max(0,i-5):cnt[3]+=1;continue
        sp=a[j,3]
        scost=(spotfee*(2+tg) if spot else 2*.0113/(lot*sp)+reserve)+spread+2*impact+2*tick/sp
        risk=st+cost;reward=tg-cost
        if reward<2*risk or tg-scost<2*(st+scost):cnt[1]+=1;continue
        qty=np.floor(min(eq/(p*(1+cost)),eq*.005/(p*risk))/lot)*lot
        if qty<minimum or qty*p<mincash:cnt[2]+=1;continue
        ex=int(v[1]);why=int(v[2]);gross=v[0]
        if spot:actual=spotfee*(2+gross)+spread+2*impact+2*tick/p
        else:actual=2*.0113/(lot*p)+reserve+spread+2*impact+2*tick/p
        cash=qty*p*(gross-actual);pnl[n]=cash;entries[n]=i;n+=1;rr+=reward/risk;costsum+=qty*p*actual
        dd=max(dd,1-(eq-qty*p*(v[3]+actual))/peak);eq+=cash;peak=max(peak,eq);dd=max(dd,1-eq/peak)
        cnt[4 if why==1 else 5 if why==-1 else 6]+=1;nexti=ex+1
    return eq,dd,cnt,pnl[:n],entries[:n],rr,costsum
def replay(a,an,sg,m,o,tg,st,h,sc):
    e,dd,c,p,entries,rr,cost=sim(a,an,sg,m,o,tg,st,h,*sc)
    w=p[p>0];l=-p[p<0];n=len(p)
    return dict(n=n,ret=100*(e/1000-1),net=e-1000,dd=100*dd,win_rate=len(w)/n if n else None,payoff=w.mean()/l.mean() if len(w) and len(l) else None,pf=w.sum()/l.sum() if len(l) else None,planned_rr=rr/n if n else None,cost=cost,**dict(zip(["signals","rr_rejected","size_rejected","unresolved","target_hits","stop_hits","timeout_hits","blocked"],map(int,c))))
def configs(perp,spot,s):
    out={}
    if s in perp:
        p=perp[s];out["us_perp_proxy"]=(p["lot"],p["lot"],0.,p["tick"],False,False)
        out["us_perp_proxy_stress"]=(*out["us_perp_proxy"][:-1],True)
    if s in spot:
        p=spot[s];out["kraken_spot_native"]=(p["lot"],p["minimum"],p["costmin"],p["tick"],True,False)
        out["kraken_spot_native_stress"]=(*out["kraken_spot_native"][:-1],True)
    return out
def placebo(sg,ts,m,seed,mode):
    rng=np.random.default_rng(seed);out=np.zeros(len(sg),np.int8)
    # Match calendar week and UTC session; preserve direction counts.
    week=ts.strftime("%G-W%V").to_numpy();session=ts.hour.to_numpy()//8
    for w in np.unique(week[m]):
        for k in range(3):
            ids=np.flatnonzero(m&(week==w)&(session==k));act=ids[sg[ids]!=0];d=sg[act]
            if len(act):
                dest=act if mode=="direction" else rng.choice(ids,len(act),replace=False)
                out[dest]=rng.permutation(d)
    return out
def run(data,perp,spot,smoke=False):
    rows=[];screen=[];regimes=[];gates=[];control=[];modelaudit=[]
    peers={s:np.log(d.c.resample("5min",label="right",closed="left").last().ffill(limit=12)) for s,d in data.items()}
    for s,df in data.items():
        others=[v.diff() for k,v in peers.items() if k!=s and k in ["BTC","ETH","SOL"]]
        peer=pd.concat(others,axis=1).mean(axis=1).cumsum() if others else peers[s]*np.nan
        b,ss,X,valid,session,regime=features(df,peer)
        ts=b.index;an=df.index.get_indexer(ts);an[an<0]=len(df)
        a=np.ascontiguousarray(df[["o","h","l","c"]].to_numpy(np.float64))
        scs=configs(perp,spot,s)
        screen.append(dict(asset=s,minute_rows=int(df.c.notna().sum()),calendar_minutes=len(df),five_minute_anchors=int(valid.sum()),median_hourly_range=float((b.h.resample("h").max()/b.l.resample("h").min()-1).median()),median_daily_notional=float((df.c*df.v).resample("D").sum().median()),scenarios=list(scs)))
        if not scs:continue
        for tg,st,h in PAIRS:
            o=paths(a,an,tg,st,h);tr=msk(ts,"train",h)
            for base,sc in scs.items():
                if base.endswith("stress"):continue
                stress=scs[base+"_stress"];spotmode=sc[4]
                # Training-only outcome model. Select among rule signals; no test labels.
                cost=(.008*(2+tg) if spotmode else 2*.0113/(sc[0]*o[:,0,4])+(np.ceil(h/480)+1)*.0001)+.001+2*sc[3]/o[:,0,4]
                y=o[:,:,0]-cost[:,None] if isinstance(cost,np.ndarray) else o[:,:,0]-cost
                preds=np.full((len(ts),2),np.nan)
                for j in range(1 if spotmode else 2):
                    ok=tr&valid&np.isfinite(y[:,j])
                    if ok.sum()>=500:
                        model=HistGradientBoostingRegressor(max_iter=40,max_leaf_nodes=9,min_samples_leaf=100,l2_regularization=15,random_state=83)
                        model.fit(X[ok],y[ok,j]);preds[valid,j]=model.predict(X[valid])
                        modelaudit.append(dict(asset=s,horizon=h,scenario=base,side=j,n=int(ok.sum())))
                variants={}
                for name,raw in ss.items():
                    sig=raw.copy()
                    if spotmode:sig[sig<0]=0
                    variants[(name,"raw")]=sig
                    # Session/regime specialization chosen using training only,
                    # minimum 30 completed trades and positive return.
                    best=None
                    for se in range(3):
                        for rg in range(3):
                            sg=np.where((session==se)&(regime==rg),sig,0).astype(np.int8)
                            r=replay(a,an,sg,tr,o,tg,st,h,sc)
                            regimes.append(dict(asset=s,family=name,horizon=h,scenario=base,session=se,regime=rg,**r))
                            if r["n"]>=30 and r["unresolved"]==0 and r["net"]>0 and (best is None or r["net"]>best[0]):best=(r["net"],se,rg,sg)
                    if best:variants[(name,"train_specialized_"+str(best[1])+"_"+str(best[2]))]=best[3]
                    pp=np.where(sig>0,preds[:,0],preds[:,1])
                    variants[(name,"ai_positive_ev")]=np.where(pp>0,sig,0).astype(np.int8)
                # Freeze one calibration-selected candidate per asset/horizon/execution
                # setting. No default no-trade candidate and no test ranking.
                leader=None
                for (name,variant),sg in variants.items():
                    rec=dict(asset=s,family=name,variant=variant,target=tg,stop=st,horizon=h,scenario=base)
                    for period in PERIODS:
                        if period=="train":continue
                        m=msk(ts,period,h)
                        for scenario,econ in [(base,sc),(base+"_stress",stress)]:
                            r=replay(a,an,sg,m,o,tg,st,h,econ)
                            rows.append(dict(**{**rec,"scenario":scenario},period=period,**r))
                            if period=="calibration" and scenario==base and r["n"]>=30 and r["unresolved"]==0 and r["net"]>0 and (leader is None or r["net"]>leader[0]):leader=(r["net"],name,variant,sg.copy())
                if leader is None:
                    gates.append(dict(asset=s,horizon=h,scenario=base,leader=None,historical_pass=False,qualified=False));continue
                _,name,var,sg=leader
                sel=[r for r in rows if r["asset"]==s and r["horizon"]==h and r["family"]==name and r["variant"]==var and r["scenario"] in [base,base+"_stress"]]
                for period in ["validation","test_reused"]:
                    m=msk(ts,period,h)
                    for seed in SEEDS:
                        for mode in ["anchor","direction"]:
                            r=replay(a,an,placebo(sg,ts,m,seed,mode),m,o,tg,st,h,sc)
                            control.append(dict(asset=s,horizon=h,scenario=base,family=name,variant=var,period=period,seed=seed,control=mode,**r))
                req=[r for r in sel if r["period"]!="calibration"]
                test=[r for r in req if r["period"]=="test_reused" and r["scenario"]==base]
                ctrl=[r["ret"] for r in control if r["asset"]==s and r["horizon"]==h and r["scenario"]==base and r["period"]=="test_reused" and r["control"]=="anchor"]
                passes=len(req)==4 and all(r["n"]>=30 and r["net"]>0 and r["unresolved"]==0 and (r["payoff"] or 0)>=2 for r in req) and len(test)==1 and len(ctrl)==5 and test[0]["ret"]>np.median(ctrl)
                gates.append(dict(asset=s,horizon=h,scenario=base,leader=dict(family=name,variant=var),evaluations=sel,control_median=float(np.median(ctrl)) if ctrl else None,historical_pass=bool(passes),qualified=False))
        save("C_screen",screen);save("DFH_replays",rows);save("F_train_regimes",regimes);save("H_model_audit",modelaudit);save("I_controls",control);save("I_gate",dict(gates=gates,qualified=0,historical_passes=sum(g["historical_pass"] for g in gates),reason="no independent prospective validation; derivatives native execution unavailable"))
    if smoke:
        assert rows and gates and all(r["n"]==r["target_hits"]+r["stop_hits"]+r["timeout_hits"] for r in rows)
        print("V83_SMOKE_PASSED",flush=True)
def smoke():
    a=np.full((100,4),100.);a[10,1]=105.;a[10,2]=98.
    o=paths(a,np.array([10]),.04,.01,15);assert o[0,0,2]==-1
    a[10,:]=np.nan;assert np.isnan(paths(a,np.array([10]),.04,.01,15)[0,0,0])
    assert archive_member(["folder/XBTUSD_1.csv","folder/XBTUSD_5.csv"],"BTC").endswith("_1.csv")
    rng=np.random.default_rng(83);idx=pd.date_range(START,END,freq="min",inclusive="left",tz="UTC")
    data={}
    for s in ["BTC","SOL"]:
        p=100*np.exp(np.cumsum(rng.normal(0,.001,len(idx))));op=np.r_[p[0],p[:-1]]
        data[s]=pd.DataFrame(dict(o=op,h=np.maximum(op,p)*1.0001,l=np.minimum(op,p)*.9999,c=p,v=1.,n=1.),index=idx)
    # Reduce preflight grid, but exercise all 12 strategy families, both modes,
    # regime, AI and gates with all date partitions.
    old=PAIRS[:];PAIRS[:]=[(.02,.005,60)]
    cwd=os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        try:
            os.chdir(d);run(data,{"SOL":dict(lot=1.,tick=.01)},{"SOL":dict(lot=.001,minimum=.001,costmin=1.,tick=.01)},True)
        finally:os.chdir(cwd);PAIRS[:]=old
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");args=p.parse_args()
    if args.smoke:smoke()
    else:
        perp,spot=venue();sample_microstructure(perp,spot);run(download(),perp,spot)
