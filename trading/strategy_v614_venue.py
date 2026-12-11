"""Public read-only SOL US futures audit. No authentication or order endpoints.
Capture a short sample, not a representative liquidity estimate.
Native book quantities preserved; conversion to SOL is not asserted."""
import asyncio,json,time,statistics as st,datetime as dt,urllib.request,urllib.parse
import websockets
BASE="https://bitnomial.com/exchange/api/"
ATTEMPTS=[]
SYMBOL="PSOLUI"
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
            entry={"url":url,"error":str(e),"body":body};ATTEMPTS.append(entry);errors.append(entry);emit("V614_VENUE_HTTP_ERROR",entry)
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
        specs=[x for x in data(raw) if isinstance(x,dict) and (x.get("base_symbol")==SYMBOL or str(x.get("symbol","")).startswith(SYMBOL))]
        if specs:break
    except Exception as e:report["errors"].append("specs attempt: "+str(e))
report["specs"]=specs
emit("V614_VENUE_SPECS",specs)
try:
    raw=get("web/market/stats/trailing/all-products")
    ids={x.get("product_id") for x in specs}
    report["stats"]=[x for x in data(raw) if x.get("productId") in ids]
    emit("V614_VENUE_STATS",report["stats"])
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
    emit("V614_VENUE_FUNDING",{"rates_bps":report["funding_bps"],"signed_mean_bps":report["funding_signed_mean_bps"],"estimated":report["funding_estimate"],"first":min((r["interval_start"] for r in rows),default=None),"last":max((r["interval_end"] for r in rows),default=None)})
except Exception as e:report["errors"].append("funding: "+str(e))
async def sample(symbols):
    books={};samples=[];counts={};trades=[];raw=[]
    start=time.monotonic();last=-1
    async with websockets.connect("wss://bitnomial.com/exchange/ws",open_timeout=20,close_timeout=5,max_size=8_000_000) as ws:
        await ws.send(json.dumps({"type":"subscribe","product_codes":symbols,"channels":[]}))
        end=time.monotonic()+180
        while time.monotonic()<end:
            try:msg=json.loads(await asyncio.wait_for(ws.recv(),timeout=min(3,max(.01,end-time.monotonic()))))
            except asyncio.TimeoutError:msg=None
            if isinstance(msg,dict):
                typ=msg.get("type","unknown");counts[typ]=counts.get(typ,0)+1
                sym=msg.get("symbol","")
                if len(raw)<20000:raw.append({"received_at":dt.datetime.now(dt.timezone.utc).isoformat(),"message":msg})
                if typ=="book" and (sym in symbols or sym.startswith(SYMBOL)):
                    ack=int(msg["ack_id"])
                    if ack>0:books[sym]={"ack":ack,"bid":{float(p):float(q) for p,q in msg["bids"] if q>0},"ask":{float(p):float(q) for p,q in msg["asks"] if q>0},"updated":time.monotonic()}
                    else:books.pop(sym,None)
                elif typ=="level" and sym in books:
                    b=books[sym];ack=int(msg["ack_id"]);side=msg["side"].lower()
                    if ack>b["ack"] and side in ["bid","ask"]:
                        price=float(msg["price"]);q=float(msg["quantity"])
                        if q>0:b[side][price]=q
                        else:b[side].pop(price,None)
                        b["ack"]=ack;b["updated"]=time.monotonic()
                elif typ=="trade" and (sym in symbols or sym.startswith(SYMBOL)):trades.append(msg)
                elif typ=="disconnect":
                    report["errors"].append("websocket disconnect: "+str(msg.get("reason","unspecified")));emit("V614_VENUE_DISCONNECT",msg);break
                elif typ=="status":
                    # Any market-status transition invalidates local book until fresh snapshot.
                    books.pop(sym,None)
            now=time.monotonic()
            if now-last<1:continue
            last=now
            for sym,b in books.items():
                if not b["bid"] or not b["ask"] or now-b["updated"]>10:continue
                bid=max(b["bid"]);ask=min(b["ask"]);mid=(ask+bid)/2
                if mid<=0 or ask<bid:continue
                row={"symbol":sym,"at":dt.datetime.now(dt.timezone.utc).isoformat(),"bid":bid,"ask":ask,"spread_bps":(ask-bid)/mid*10000,"bid_qty_native":b["bid"][bid],"ask_qty_native":b["ask"][ask],"bid_depth_native_10bps":sum(q for p,q in b["bid"].items() if p>=mid*.999),"ask_depth_native_10bps":sum(q for p,q in b["ask"].items() if p<=mid*1.001)}
                bd=row["bid_depth_native_10bps"];ad=row["ask_depth_native_10bps"]
                row["imbalance_10bps"]=(bd-ad)/(bd+ad) if bd+ad>0 else None
                for size in [1,10,50,100]:
                    for side in ["bid","ask"]:
                        left=size;total=0.
                        for price,q in sorted(b[side].items(),reverse=side=="bid"):
                            fill=min(left,q);total+=price*fill;left-=fill
                            if left<=0:break
                        row[f"{side}_impact_bps_native_{size}"]=abs(total/size-mid)/mid*10000 if left<=0 else None
                samples.append(row)
    report["book_samples"]=samples;report["trade_messages"]=trades;report["message_counts"]=counts;report["raw_messages_sample"]=raw
    summary={}
    for sym in sorted({r["symbol"] for r in samples}):
        rr=[r for r in samples if r["symbol"]==sym]
        summary[sym]={k:quant([r[k] for r in rr if r.get(k) is not None]) for k in rr[0] if k not in ["symbol","at"]}
    report["book_summary"]=summary
    emit("V614_VENUE_BOOK",{"elapsed_seconds":time.monotonic()-start,"sample_count":len(samples),"counts":counts,"summary":summary,"native_quantity_units_unverified":True})
for symbols in [[x["symbol"] for x in specs if x.get("symbol") and x.get("product_status")!="expired"] or [SYMBOL+"Z50"],[SYMBOL]]:
    try:
        asyncio.run(sample(symbols))
        if report.get("book_samples"):break
    except Exception as e:report["errors"].append("websocket: "+str(e));emit("V614_VENUE_WS_ERROR",{"symbols":symbols,"error":str(e)})
report["http_attempts"]=ATTEMPTS
with open("v614_venue_audit.json","w") as f:json.dump(report,f,allow_nan=False)
emit("V614_VENUE_DONE",{"errors":report["errors"],"spec_count":len(specs),"funding_n":len(report.get("funding_history",[])),"book_sample_count":len(report.get("book_samples",[])),"fee_verified":False,"no_orders":True})
