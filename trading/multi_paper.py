"""Isolated multi-venue paper experiment. Public market data only; never places orders."""
import datetime, json, math, os, pathlib, sys, time, urllib.request
import paper as base
P=pathlib.Path(sys.argv[1])
FEES={"Coinbase": {"maker":.005,"taker":.009},"Kraken":{"maker":.004,"taker":.008}}
ASSETS=("BTC","ETH","SOL")
NAMES=("Conservative","Balanced","Aggressive","Benchmark")
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"PaperResearchHQ/2.0","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=10) as r: return json.load(r)
def kr(path):
    a=get("https://api.kraken.com/0/public/"+path)
    if a["error"]: raise ValueError(str(a["error"]))
    return next(v for k,v in a["result"].items() if k!="last")
def snapshot(venue,asset):
    if venue=="Coinbase":
        u="https://api.exchange.coinbase.com/products/"+asset+"-USD/"
        bars=get(u+"candles?granularity=900"); q=get(u+"ticker")
        bid,ask,last=map(float,(q["bid"],q["ask"],q["price"]))
        now=int(time.time())
        if abs(now-datetime.datetime.fromisoformat(q["time"].replace("Z","+00:00")).timestamp())>120: raise ValueError("Stale trade timestamp")
    else:
        pair=("XBT" if asset=="BTC" else asset)+"USD"
        raw=kr("OHLC?pair="+pair+"&interval=15")
        bars=[[int(r[0]),float(r[3]),float(r[2]),float(r[1]),float(r[4]),float(r[6])] for r in raw]
        q=kr("Ticker?pair="+pair); bid,ask,last=map(float,(q["b"][0],q["a"][0],q["c"][0])); now=int(time.time())
    rows=sorted([list(map(float,r)) for r in bars if float(r[0])+900<=now],key=lambda r:r[0])[-100:]
    if len(rows)<50 or rows[-1][0]!=now//900*900-900 or any(b[0]-a[0]!=900 for a,b in zip(rows,rows[1:])): raise ValueError("Missing/stale completed candles")
    if ask<bid or not all(math.isfinite(z) and z>0 for z in [bid,ask,last]+[z for r in rows for z in r[1:5]]): raise ValueError("Invalid market data")
    return rows,bid,ask,last,now
def fresh():
    return dict(base.fresh(),pending=None,submitted=0,expired=0,maker_fills=0,taker_fills=0,equity=1000)
def fill(p,side,price,fee,t,reason,alloc,mode):
    # Reuse original arithmetic and journal schema, supplying exact simulated fill.
    base.FEE=fee; base.SLIP=0
    before=len(p["trades"]); base.trade(p,side,price,price,t,reason,alloc)
    if len(p["trades"])>before:
        p["trades"][-1]["execution"]=mode
        p["trades"][-1]["price"]=price
        p[mode+"_fills"]+=1
def market(p,side,bid,ask,fees,t,why,alloc=1):
    fill(p,side,ask*1.0005 if side=="buy" else bid*.9995,fees["taker"],t,why,alloc,"taker")
def signal(name,p,x,bid):
    f=base.ema(x,12); s=base.ema(x,36); r=base.rsi(x)
    if name=="Benchmark": return ("buy",1,"Benchmark entry",False) if not p["qty"] else None
    if name=="Conservative": enter=f>s*1.003 and 48<r<68; exit=f<s or r>78; alloc=.25; stop=.025; profit=.04
    elif name=="Balanced": enter=f>s and 45<r<75; exit=f<s or r>80; alloc=.5; stop=.035; profit=.05
    else: enter=x[-1]>max(x[-21:-1]) and r<88; exit=x[-1]<f; alloc=.8; stop=.045; profit=.07
    if p["qty"]:
        change=bid/p["entry"]-1
        if change<=-stop: return ("sell",1,"Sampled stop threshold",True)
        if change>=profit: return ("sell",1,"Profit threshold",False)
        if exit: return ("sell",1,"Signal reversal",False)
    elif enter: return ("buy",alloc,"Completed-candle entry",False)
    return None
def update(p,name,mode,rows,bid,ask,fees,t,ending):
    x=[r[4] for r in rows]; pending=p["pending"]
    if ending:
        if pending: p["expired"]+=1; p["pending"]=None
        if p["qty"]: market(p,"sell",bid,ask,fees,t,"Trial ended; simulated liquidation")
    else:
        sig=signal(name,p,x,bid)
        # Risk exits override outstanding orders. Passive fills require a fully completed
        # post-placement candle trading through the limit by 5 bps, before expiry.
        if sig and sig[3]:
            if pending: p["expired"]+=1; p["pending"]=None
            market(p,"sell",bid,ask,fees,t,sig[2])
        else:
            filled=False
            if pending:
                side=pending["side"]; price=pending["price"]
                eligible=[r for r in rows if r[0]>=pending["placed"] and r[0]+900<=pending["expires"]]
                crossed=any(r[1]<price*.9995 if side=="buy" else r[2]>price*1.0005 for r in eligible)
                if crossed:
                    fill(p,side,price,fees["maker"],t,pending["reason"]+" / modeled trade-through",pending["alloc"],"maker")
                    p["pending"]=None; filled=True
                elif t>=pending["expires"]:
                    p["expired"]+=1; p["pending"]=None
            if not filled and not p["pending"] and sig:
                side,alloc,why,_=sig
                if mode=="taker": market(p,side,bid,ask,fees,t,why,alloc)
                else:
                    p["submitted"]+=1
                    p["pending"]={"side":side,"price":bid*.9999 if side=="buy" else ask*1.0001,"placed":t,"expires":t+2700,"alloc":alloc,"reason":why}
    # Mark all portfolios to a conservative immediate taker liquidation value.
    val=p["cash"]+p["qty"]*bid*.9995*(1-fees["taker"])
    p["peak"]=max(p["peak"],val);p["drawdown"]=max(p["drawdown"],1-val/p["peak"])
    p["equity"]=round(val,4);p["history"].append([base.iso(t),p["equity"]])
def main():
    s=json.loads(P.read_text()) if P.exists() else {"version":2,"groups":{},"errors":{}}
    for venue,fees in FEES.items():
        for asset in ASSETS:
            key=venue+" / "+asset
            g=s["groups"].get(key)
            if g and g["status"]=="complete": continue
            try:
                rows,bid,ask,last,t=snapshot(venue,asset)
                bar=int(rows[-1][0])
                if not g:
                    g={"venue":venue,"asset":asset,"start":base.iso(t),"end":base.iso(t+604800),"end_epoch":t+604800,"status":"running","last_bar":0,"checks":0,"missed_bars":0,"fees":fees,"portfolios":{mode:{n:fresh() for n in NAMES} for mode in ("taker","maker")}}
                end=t>=g["end_epoch"]
                if not end and bar<=g["last_bar"]: s["errors"].pop(key,None); continue
                if g["last_bar"]: g["missed_bars"]+=max(0,(bar-g["last_bar"])//900-1)
                for mode,ps in g["portfolios"].items():
                    for n,p in ps.items(): update(p,n,mode,rows,bid,ask,fees,t,end)
                x=[r[4] for r in rows]
                g.update(status="complete" if end else "running",updated=base.iso(t),last_bar=bar,checks=g["checks"]+1,market={"last":last,"bid":bid,"ask":ask,"rsi":round(base.rsi(x),2),"ema12":base.ema(x,12),"ema36":base.ema(x,36)})
                s["groups"][key]=g;s["errors"].pop(key,None)
            except Exception as exc:
                s["errors"][key]={"time":base.iso(time.time()),"message":str(exc)[:200]}
    s["updated"]=base.iso(time.time())
    P.parent.mkdir(parents=True,exist_ok=True)
    temp=P.with_suffix(".tmp");temp.write_text(json.dumps(s,separators=(",",":"),allow_nan=False)+"\n");os.replace(temp,P)
if __name__=="__main__":main()
