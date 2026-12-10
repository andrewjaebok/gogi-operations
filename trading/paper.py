"""Seven-day BTC spot paper experiment; no private API or real orders."""
import json, sys, time, math, urllib.request, pathlib, datetime, os
P=pathlib.Path(sys.argv[1])
INTERVAL=900
START=1000.0
FEE=.009
SLIP=.0005
def fetch(path):
    req=urllib.request.Request("https://api.exchange.coinbase.com/products/BTC-USD/"+path,headers={"User-Agent":"PaperResearchHQ/1.0","Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=25) as r: return json.load(r)
def iso(t): return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat()
def ema(xs,n):
    v=xs[0]
    for x in xs[1:]: v+=(x-v)*2/(n+1)
    return v
def rsi(xs,n=14):
    ds=[b-a for a,b in zip(xs[-n-1:-1],xs[-n:])]
    g=sum(max(d,0) for d in ds); l=sum(max(-d,0) for d in ds)
    return 100*g/(g+l) if g+l else 50
def fresh():
    return {"cash":START,"qty":0,"entry":0,"fees":0,"trades":[],"history":[],"peak":START,"drawdown":0,"realized":0,"entry_cost":0}
def equity(p,bid): return p["cash"]+p["qty"]*bid*(1-SLIP)*(1-FEE)
def trade(p,side,bid,ask,t,why,alloc=1):
    if side=="buy":
        price=ask*(1+SLIP)
        budget=p["cash"]*alloc
        if budget<10: return
        q=budget/(price*(1+FEE)); fee=q*price*FEE
        p["cash"]-=budget; p["qty"]=q; p["entry"]=price; p["entry_cost"]=budget
        pnl=None
    else:
        q=p["qty"]
        if q<=0: return
        price=bid*(1-SLIP); fee=q*price*FEE; proceeds=q*price-fee
        p["cash"]+=proceeds; pnl=proceeds-p["entry_cost"]; p["realized"]+=pnl; p["qty"]=0; p["entry"]=0; p["entry_cost"]=0
    p["fees"]+=fee
    p["trades"].append({"time":iso(t),"side":side,"price":round(price,2),"qty":q,"fee":round(fee,4),"pnl":None if pnl is None else round(pnl,4),"reason":why})
def decide(name,p,x,bid,ask,t,first):
    fast=ema(x,12); slow=ema(x,36); r=rsi(x)
    if name=="Benchmark":
        if first: trade(p,"buy",bid,ask,t,"Initial buy-and-hold",1)
        return
    if name=="Conservative":
        enter=fast>slow*1.003 and 48<r<68; exit=fast<slow or r>78; alloc=.25; stop=.025; profit=.04
    elif name=="Balanced":
        enter=fast>slow and 45<r<75; exit=fast<slow or r>80; alloc=.50; stop=.035; profit=.05
    else:
        enter=x[-1]>max(x[-21:-1]) and r<88; exit=x[-1]<ema(x,12); alloc=.80; stop=.045; profit=.07
    if p["qty"]:
        change=bid/p["entry"]-1
        if change<=-stop: trade(p,"sell",bid,ask,t,"Sampled stop threshold")
        elif change>=profit: trade(p,"sell",bid,ask,t,"Profit threshold")
        elif exit: trade(p,"sell",bid,ask,t,"Signal reversal")
    elif enter:
        # All decisions use completed candles, fills use the currently observed bid/ask.
        trade(p,"buy",bid,ask,t,"Completed-candle entry signal",alloc)
def run():
    s=json.loads(P.read_text()) if P.exists() else None
    if s and s.get("status")=="complete": return
    candles=fetch("candles?granularity=900")
    ticker=fetch("ticker")
    now=int(time.time()); cutoff=now//INTERVAL*INTERVAL
    rows=sorted([a for a in candles if int(a[0])+INTERVAL<=now],key=lambda a:a[0])
    if len(rows)<50 or rows[-1][0]!=cutoff-INTERVAL: raise RuntimeError("Stale or insufficient completed candles")
    rows=rows[-100:]
    if any(b[0]-a[0]!=INTERVAL for a,b in zip(rows,rows[1:])): raise RuntimeError("Missing candles")
    x=[float(a[4]) for a in rows]
    bid=float(ticker["bid"]); ask=float(ticker["ask"])
    tt=datetime.datetime.fromisoformat(ticker["time"].replace("Z","+00:00")).timestamp()
    if not all(math.isfinite(v) and v>0 for v in [*x,bid,ask]) or ask<bid or abs(now-tt)>120: raise RuntimeError("Invalid or stale quote")
    first=s is None
    if first:
        s={"version":1,"status":"running","start":iso(now),"end":iso(now+7*86400),"end_epoch":now+7*86400,"last_bar":0,"checks":0,"missed_bars":0,"portfolios":{n:fresh() for n in ["Conservative","Balanced","Aggressive","Benchmark"]}}
    ending=now>=s["end_epoch"]
    bar=int(rows[-1][0])
    if not ending and bar<=s["last_bar"]: return
    if s["last_bar"]: s["missed_bars"]+=max(0,(bar-s["last_bar"])//INTERVAL-1)
    for name,p in s["portfolios"].items():
        if ending:
            if p["qty"]: trade(p,"sell",bid,ask,now,"Trial ended; simulated liquidation")
        else: decide(name,p,x,bid,ask,now,first)
        val=equity(p,bid); p["peak"]=max(p["peak"],val); p["drawdown"]=max(p["drawdown"],1-val/p["peak"])
        p["equity"]=round(val,4); p["history"].append([iso(now),round(val,4)])
    s.update({"status":"complete" if ending else "running","updated":iso(now),"last_bar":bar,"checks":s["checks"]+1,"market":{"pair":"BTC-USD","last":float(ticker["price"]),"rsi":round(rsi(x),2),"ema12":round(ema(x,12),2),"ema36":round(ema(x,36),2)},"assumptions":{"fee_per_side":FEE,"slippage_per_side":SLIP,"interval_minutes":15}})
    P.parent.mkdir(parents=True,exist_ok=True)
    temp=P.with_suffix(".tmp"); temp.write_text(json.dumps(s,separators=(",",":"),allow_nan=False)+"\n"); os.replace(temp,P)
if __name__=="__main__": run()
