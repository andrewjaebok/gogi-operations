"""Public read-only SOL US futures audit. No authentication or order endpoints.
Capture a short sample, not a representative liquidity estimate.
Native book quantities preserved; conversion to SOL is not asserted."""
import asyncio,json,time,statistics as st,datetime as dt,urllib.request,urllib.parse
import websockets
BASE="https://bitnomial.com/exchange/api/"
ATTEMPTS=[]
SYMBOL="SOLUI"
CONTRACT="PSOLUIZ50"
report={"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"venue":"Bitnomial","base_symbol":SYMBOL,"fee_documented_per_contract_side":.0113,"fee_application_verified":False,"errors":[]}
def emit(k,v):print(k+"="+json.dumps(v,allow_nan=False),flush=True)
def get(path,params=None):
    errors=[]
    prefixes=[""] if path.startswith("web/") else ["v1/prod/","v1/"]
    for prefix in prefixes:
        url=BASE+prefix+path+("?" +urllib.parse.urlencode(params) if params else "")
        req=urllib.request.Request(url,headers={"User-Agent":"SOL-public-research/1.0","Accept":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=15) as r:
                obj=json.load(r);ATTEMPTS.append({"url":url,"status":r.status,"shape":list(obj.keys()) if isinstance(obj,dict) else "list"});return obj
        except Exception as e:
            body=""
            if hasattr(e,"read"):
                try:body=e.read(1200).decode(errors="replace")
                except Exception:pass
            entry={"url":url,"error":str(e),"body":body};ATTEMPTS.append(entry);errors.append(entry);emit("V620_VENUE_HTTP_ERROR",entry)
    raise RuntimeError(str(errors))
def quant(a):
    if not a:return None
    a=sorted(a)
    return {"n":len(a),"min":a[0],"median":st.median(a),"p90":a[int(.9*(len(a)-1))],"max":a[-1]}
def data(x):return x if isinstance(x,list) else x.get("data",[])
specs=[]
for params in [{"base_symbol":SYMBOL},{"active":"true"},None]:
    try:
        raw=get("product/specs/",params)
        specs=[x for x in data(raw) if isinstance(x,dict) and (x.get("base_symbol")==SYMBOL or str(x.get("symbol","")).startswith("P"+SYMBOL))]
        if specs:break
    except Exception as e:report["errors"].append("specs attempt: "+str(e))
report["specs"]=specs
emit("V620_VENUE_SPECS",specs)
try:
    raw=get("web/market/stats/trailing/all-products")
    ids={x.get("product_id") for x in specs}
    report["stats"]=[x for x in data(raw) if x.get("productId") in ids]
    emit("V620_VENUE_STATS",report["stats"])
except Exception as e:report["errors"].append("stats: "+str(e))
try:
    start=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    params={"base_symbol":SYMBOL,"begin_time":start,"limit":100,"order":"desc"};rows=[];seen=set()
    for page in range(10):
        x=get("funding-rates/",params);rows.extend(data(x))
        cursor=x.get("pagination",{}).get("cursor") if isinstance(x,dict) else None
        if not cursor or cursor in seen:break
        seen.add(cursor);params["cursor"]=cursor
    allowed={x.get("product_id") for x in specs if x.get("product_id") is not None}
    if allowed:rows=[r for r in rows if r.get("product_id") in allowed]
    rates=[float(r["funding_rate"])*10000 for r in rows if r.get("funding_rate") is not None]
    report["funding_history"]=rows
    report["funding_bps"]=quant(rates)
    report["funding_signed_mean_bps"]=st.mean(rates) if rates else None
    try:report["funding_estimate"]=get("funding-rates/estimated/"+SYMBOL)
    except Exception as e:report["errors"].append("estimated funding: "+str(e));report["funding_estimate"]=None
    emit("V620_VENUE_FUNDING",{"rates_bps":report["funding_bps"],"signed_mean_bps":report["funding_signed_mean_bps"],"estimated":report["funding_estimate"],"first":min((r["interval_start"] for r in rows),default=None),"last":max((r["interval_end"] for r in rows),default=None)})
except Exception as e:report["errors"].append("funding: "+str(e))
async def sample(symbols):
    books={};states={};snapshots=[];incremental=[];checks=[];counts={};trades=[];raw=[]
    async with websockets.connect("wss://bitnomial.com/exchange/ws",open_timeout=20,close_timeout=5,max_size=8_000_000) as ws:
        await ws.send(json.dumps({"type":"subscribe","product_codes":symbols,"channels":[]}))
        end=time.monotonic()+900;last=0.
        def observation(sym,bid,ask,kind):
            if states.get(sym)!="Open" or not bid or not ask:return None
            b=max(bid);a=min(ask);mid=(a+b)/2
            if mid<=0 or a<b:return None
            bd=sum(q for p,q in bid.items() if p>=mid*.999);ad=sum(q for p,q in ask.items() if p<=mid*1.001)
            r={"symbol":sym,"at":dt.datetime.now(dt.timezone.utc).isoformat(),"kind":kind,"bid_native":b,"ask_native":a,"spread_bps":10000*(a-b)/mid,"bid_depth_native_10bps":bd,"ask_depth_native_10bps":ad,"imbalance_10bps":(bd-ad)/(bd+ad) if bd+ad else None}
            for size in [1,10,50,100]:
                for side,levels in [("bid",bid),("ask",ask)]:
                    left=size;total=0.
                    for p,q in sorted(levels.items(),reverse=side=="bid")[:10]:
                        take=min(left,q);total+=p*take;left-=take
                        if left<=0:break
                    r[f"{side}_impact_native_{size}_bps"]=10000*abs(total/size-mid)/mid if left<=0 else None
            return r
        while time.monotonic()<end:
            try:m=json.loads(await asyncio.wait_for(ws.recv(),timeout=min(3,max(.01,end-time.monotonic()))))
            except asyncio.TimeoutError:m=None
            if isinstance(m,dict):
                typ=m.get("type","unknown");counts[typ]=counts.get(typ,0)+1;sym=m.get("symbol","")
                if len(raw)<50000:raw.append({"received_at":dt.datetime.now(dt.timezone.utc).isoformat(),"message":m})
                if typ=="disconnect":
                    report["errors"].append("disconnect: "+str(m.get("reason")));break
                if sym not in symbols:continue
                if typ=="status":
                    states[sym]=m.get("state")
                    if states[sym]=="Close":books.pop(sym,None)
                elif typ=="book":
                    ack=int(m["ack_id"])
                    if ack<=0:books.pop(sym,None);continue
                    bid={float(p):float(q) for p,q in m["bids"] if q>0};ask={float(p):float(q) for p,q in m["asks"] if q>0}
                    old=books.get(sym)
                    if old and ack>=old["snapshot_ack"]:
                        checks.append({"symbol":sym,"snapshot_ack":ack,"previous_max_ack":old["max_ack"],"comparable":ack==old["max_ack"],"best_bid_match":bool(bid and old["bid"] and max(bid)==max(old["bid"])),"best_ask_match":bool(ask and old["ask"] and min(ask)==min(old["ask"]))})
                    if old and ack<old["max_ack"]:continue
                    books[sym]={"snapshot_ack":ack,"max_ack":ack,"bid":bid,"ask":ask,"per_level":{},"updated":time.monotonic()}
                    r=observation(sym,bid,ask,"snapshot")
                    if r:snapshots.append(r)
                elif typ=="level" and sym in books:
                    b=books[sym];ack=int(m["ack_id"]);side=m["side"].lower();p=float(m["price"]);q=float(m["quantity"])
                    if side not in ["bid","ask"] or ack<=b["snapshot_ack"]:continue
                    # Ack IDs can repeat across levels and arrive out of order.
                    # Never discard an update merely because another level has a newer ack.
                    key=(side,p)
                    if ack<b["per_level"].get(key,b["snapshot_ack"]):continue
                    b["per_level"][key]=ack;b["max_ack"]=max(b["max_ack"],ack)
                    if q>0:b[side][p]=q
                    else:b[side].pop(p,None)
                    # Feed is top 10, and off-scope deletions need not be sent.
                    b[side]=dict(sorted(b[side].items(),reverse=side=="bid")[:10])
                    b["updated"]=time.monotonic()
                elif typ=="trade":trades.append(m)
            now=time.monotonic()
            if now-last<1:continue
            last=now
            for sym,b in books.items():
                if now-b["updated"]>10:continue
                r=observation(sym,b["bid"],b["ask"],"incremental_provisional")
                if r:incremental.append(r)
    def summarize(rows):
        if not rows:return {}
        return {k:quant([r[k] for r in rows if r.get(k) is not None]) for k in rows[0] if k not in ["symbol","at","kind"]}
    report.update(book_samples=snapshots,incremental_samples=incremental,trade_messages=trades,raw_messages_sample=raw,message_counts=counts,book_checks=checks,market_states=states)
    comparable=[r for r in checks if r["comparable"]]
    result={"snapshot_samples":len(snapshots),"provisional_incremental_samples":len(incremental),"counts":counts,"snapshot_summary":summarize(snapshots),"incremental_summary":summarize(incremental),"comparable_snapshot_checks":len(comparable),"matching_best_quotes":sum(r["best_bid_match"] and r["best_ask_match"] for r in comparable),"native_quantity_units_unverified":True}
    report["book_summary"]=result
    emit("V620_VENUE_BOOK",result)
symbols=[x["symbol"] for x in specs if x.get("symbol") and x.get("product_status")=="active"] or [CONTRACT]
try:asyncio.run(sample(symbols))
except Exception as e:report["errors"].append("websocket: "+str(e));emit("V620_VENUE_WS_ERROR",str(e))
report["http_attempts"]=ATTEMPTS
with open("v620_venue_audit.json","w") as f:json.dump(report,f,allow_nan=False)
emit("V620_VENUE_DONE",{"errors":report["errors"],"spec_count":len(specs),"funding_n":len(report.get("funding_history",[])),"snapshot_count":len(report.get("book_samples",[])),"incremental_count":len(report.get("incremental_samples",[])),"fee_verified":False,"no_orders":True})

# Prospective rule fixed in source before collection; snapshot-only indicative markouts.
# No actual order or fill, no assumption of continuous stop coverage.
rows=report.get("book_samples",[]);paper=[]
for sym in sorted({r["symbol"] for r in rows}):
    rr=sorted([r for r in rows if r["symbol"]==sym],key=lambda r:r["at"]);next_allowed=0.
    for i,r in enumerate(rr):
        t=dt.datetime.fromisoformat(r["at"]).timestamp()
        if t<next_allowed or r.get("imbalance_10bps") is None or abs(r["imbalance_10bps"])<.6:continue
        d=1 if r["imbalance_10bps"]>0 else -1
        # Quote ratio only; do not convert native prices or units without verified mapping.
        for horizon in [60,180]:
            future=next((x for x in rr[i+1:] if dt.datetime.fromisoformat(x["at"]).timestamp()>=t+horizon),None)
            if future is None:continue
            age=dt.datetime.fromisoformat(future["at"]).timestamp()-t
            if age>horizon+30:continue
            entry=r["ask_native"] if d==1 else r["bid_native"];exit=future["bid_native"] if d==1 else future["ask_native"]
            paper.append(dict(symbol=sym,signal_at=r["at"],outcome_at=future["at"],side=d,horizon=horizon,elapsed=age,imbalance=r["imbalance_10bps"],quote_markout_bps=10000*d*(exit/entry-1),entry_quote=entry,exit_quote=exit,fee_verified=False,fill_assumed=False))
        next_allowed=t+180
with open("v620_prospective_quote_markouts.json","w") as f:json.dump(paper,f,allow_nan=False)
emit("V620_PROSPECTIVE",{"observations":len(paper),"positive_before_fees":sum(x["quote_markout_bps"]>0 for x in paper),"no_orders":True,"not_paper_fills":True})
