"""Historical paper research, never submits real orders. UTC aligned completed candles."""
import concurrent.futures as cf, datetime as dt, json, math, sys, time, urllib.request, threading
ASSETS=["BTC","ETH","SOL"]
FEES={"Coinbase":(.005,.009),"Kraken":(.004,.008)}
STRATS={"Conservative":(.25,.025,.04),"Balanced":(.5,.035,.05),"Aggressive":(.8,.045,.07)}
END=int(time.time())//900*900
ISO=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
lock=threading.Lock(); last_req=0
def get(u):
    global last_req
    for a in range(4):
        try:
            with lock:
                time.sleep(max(0,.14-(time.monotonic()-last_req))); last_req=time.monotonic()
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"PaperResearchHQ/4.0"}),timeout=20) as r:return json.load(r)
        except Exception:
            if a==3:raise
            time.sleep(1+a)
def cb(asset,step,start,end):
    def one(ab):
        a,b=ab
        u=f"https://api.exchange.coinbase.com/products/{asset}-USD/candles?granularity={step}&start={ISO(a)}&end={ISO(b)}"
        return get(u)
    chunks=[(a,min(a+280*step,end)) for a in range(start,end,280*step)]
    rows={}
    with cf.ThreadPoolExecutor(max_workers=5) as pool:
        for rr in pool.map(one,chunks):
            for t,lo,hi,o,c,v in rr:
                t=int(t)
                if start<=t<end:rows[t]=(float(o),float(hi),float(lo),float(c))
    return rows
def kr(asset,step):
    pair=("XBT" if asset=="BTC" else asset)+"USD"
    j=get(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval={step//60}")
    if j["error"]:raise ValueError(str(j["error"]))
    rr=next(v for k,v in j["result"].items() if k!="last")
    return {int(r[0]):tuple(map(float,r[1:5])) for r in rr if int(r[0])+step<=END}
def ema(xs,n):
    v=xs[0]
    for x in xs[1:]:v+=(x-v)*2/(n+1)
    return v
def indicators(bars,start,end):
    out={}
    for t in range(start//900*900,end+1,900):
        x=[bars.get(t-i*900) for i in range(40,0,-1)]
        if any(v is None for v in x):continue
        x=[v[3] for v in x]
        d=[b-a for a,b in zip(x[-15:-1],x[-14:])]
        g=sum(max(z,0) for z in d);l=sum(max(-z,0) for z in d)
        out[t]=(ema(x,12),ema(x,36),100*g/(g+l) if g+l else 50,x[-1],max(x[-21:-1]))
    return out
def replay(bars,step,ind,start,end,venue,name,cadence,mode):
    mk,tk=FEES[venue];cash=1000.;qty=0.;entry=0.;cost=0.;fees=0.;fills=0;maker=0;expired=0;wins=0;closed=0;peak=1000.;dd=0.;pending=None
    def fill(side,price,fee,alloc):
        nonlocal cash,qty,entry,cost,fees,fills,maker,wins,closed
        if side=="buy":
            cost=cash*alloc
            if cost<10:return
            qty=cost/(price*(1+fee));cash-=cost;entry=price;fees+=qty*price*fee
        else:
            if qty<=0:return
            value=qty*price*(1-fee);fees+=qty*price*fee;cash+=value;qty=0;closed+=1;wins+=value>cost
        fills+=1;maker+=fee==mk
    def market(side,price,alloc):fill(side,price*(1.001 if side=="buy" else .999),tk,alloc)
    if name=="Benchmark":
        market("buy",bars[start][0],1)
    for t in range(start,end,step):
        o,h,l,c=bars[t]
        # Candle t opens at t; only earlier completed data is available for decisions.
        f,s,r,x,high=ind[t//900*900]
        if name!="Benchmark":
            alloc,stop,target=STRATS[name]
            if name=="Conservative":ent=f>s*1.003 and 48<r<68;ex=f<s or r>78
            elif name=="Balanced":ent=f>s and 45<r<75;ex=f<s or r>80
            else:ent=x>high and r<88;ex=x<f
            decision=(t-start)%(cadence*60)==0
            risk=(decision or mode=="hybrid") and qty and o/entry-1<=-stop
            if risk:
                if pending:expired+=1;pending=None
                market("sell",o,1)
            elif decision and pending is None:
                side="sell" if qty and (ex or o/entry-1>=target) else "buy" if not qty and ent else None
                if side:
                    a=alloc if side=="buy" else 1
                    if mode=="maker":
                        pending=(side,o*(.9995 if side=="buy" else 1.0005),a,t+2700)
                    else:market(side,o,a)
            if pending:
                side,p,a,expiry=pending
                if t+step<=expiry and (l<p*.9995 if side=="buy" else h>p*1.0005):
                    fill(side,p,mk,a);pending=None
                elif t+step>=expiry:expired+=1;pending=None
        val=cash+qty*c*.999*(1-tk)
        peak=max(peak,val);dd=max(dd,1-val/peak)
    if qty:market("sell",bars[end-step][3],1)
    return [round((cash/1000-1)*100,4),round(fees,3),fills,round(dd*100,4),maker,expired,wins,closed]
def run(venue,asset,days,step,bars,trend,end=END):
    start=end-int(days*86400)
    if any(t not in bars for t in range(start,end,step)):raise ValueError("missing execution candles")
    ind=indicators(trend,start,end)
    if any(t//900*900 not in ind for t in range(start,end,step)):raise ValueError("missing indicator candles")
    hold=replay(bars,step,ind,start,end,venue,"Benchmark",15,"taker")
    result={}
    for cadence in [1,5,15]:
        if cadence*60<step:continue
        for mode in ["taker","maker"]+(["hybrid"] if cadence==15 and step==60 else []):
            result[str(cadence)+"/"+mode]={name:replay(bars,step,ind,start,end,venue,name,cadence,mode) for name in STRATS}
    return {"venue":venue,"asset":asset,"days":days,"step":step,"start":ISO(start),"end":ISO(end),"market_move":round((bars[end-step][3]/bars[start][0]-1)*100,3),"benchmark":hold,"results":result}
def main():
    task=sys.argv[1];asset=sys.argv[2]
    result=[];errors=[]
    def attempt(label,fn):
        try:result.append(fn())
        except Exception as e:errors.append([label,str(e)])
    if task=="coinbase":
        # Independent 7/30/90 day windows. Long windows deliberately coarser to bound retrieval.
        trend=cb(asset,900,END-90*86400-40*900,END)
        for days,step in [(90,900),(30,300),(7,60)]:
            def job(days=days,step=step):
                bars=trend if step==900 else cb(asset,step,END-days*86400,END)
                return run("Coinbase",asset,days,step,bars,trend)
            attempt(str(days),job)
        # Non-overlapping 7-day slices at 15m, classify by actual asset return.
        for i in range(12):
            e=END-i*7*86400
            attempt("regime "+str(i),lambda e=e:dict(run("Coinbase",asset,7,900,trend,trend,e),regime_sample=True))
    else:
        trend=kr(asset,900)
        for days,step in [(7,900),(2,300),(.375,60)]:
            def job(days=days,step=step):
                bars=trend if step==900 else kr(asset,step)
                return run("Kraken",asset,days,step,bars,trend)
            attempt(str(days),job)
        # Matched Coinbase dates on each Kraken window for a venue comparison.
        for days,step in [(7,900),(2,300),(.375,60)]:
            def job(days=days,step=step):
                start=END-int(days*86400)
                tr=cb(asset,900,start-40*900,END)
                bars=tr if step==900 else cb(asset,step,start,END)
                return dict(run("Coinbase",asset,days,step,bars,tr),matched=True)
            attempt("matched "+str(days),job)
    print("RESEARCH_RESULT="+json.dumps({"task":task,"asset":asset,"rows":result,"errors":errors},separators=(",",":")),flush=True)
    if not result:sys.exit(1)
if __name__=="__main__":main()
