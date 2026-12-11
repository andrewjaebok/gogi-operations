"""V3 research only: fixed hourly signals, prior-candle features, next-open fills."""
import concurrent.futures as cf, datetime as dt, json, math, statistics as st, time
from historical_research import get
H=3600; D=24*H
END=int(time.time())//D*D
START=END-455*D; WARM=START-80*D
ASSETS=["BTC","ETH","SOL"]
NAMES=["Early reversal","Volume accumulation","Support bounce","Compression breakout","Relative strength","Weighted score","Adaptive regime","Breakout retest","V2 strict pullback","V2 without daily filter","V2 without 4h filter","Daily regime","Half hold","Buy and hold","Cash"]
def iso(t):return dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def fetch(asset):
    def one(ab):
        a,b=ab
        return get(f"https://api.exchange.coinbase.com/products/{asset}-USD/candles?granularity=3600&start={iso(a)}&end={iso(b)}")
    rows={}
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for rr in pool.map(one,[(a,min(a+280*H,END)) for a in range(WARM,END,280*H)]):
            for t,l,h,o,c,v in rr:
                t=int(t)
                if WARM<=t<END:rows[t]=tuple(map(float,(o,h,l,c,v)))
    if any(t not in rows for t in range(WARM,END,H)):raise ValueError(asset+" missing hourly data")
    return rows
def ema(xs,n):
    out=[];v=xs[0]
    for x in xs:v+=(x-v)*2/(n+1);out.append(v)
    return out
def features(rows):
    ts=sorted(rows);x=[rows[t][3] for t in ts];hi=[rows[t][1] for t in ts];lo=[rows[t][2] for t in ts];vol=[rows[t][4] for t in ts]
    e12=ema(x,12);e36=ema(x,36);e96=ema(x,96)
    tr=[hi[0]-lo[0]]+[max(hi[i]-lo[i],abs(hi[i]-x[i-1]),abs(lo[i]-x[i-1])) for i in range(1,len(x))]
    atr=ema(tr,24)
    dv=[(i,x[i]) for i,t in enumerate(ts) if (t+H)%D==0];dx=[v for i,v in dv];a=ema(dx,20);b=ema(dx,50)
    daily={i:(dx[j],a[j],b[j],a[max(0,j-5)]) for j,(i,v) in enumerate(dv)}
    fv=[(i,x[i]) for i,t in enumerate(ts) if (t+H)%(4*H)==0];fx=[v for i,v in fv];a=ema(fx,20);b=ema(fx,50);four={i:(a[j],b[j]) for j,(i,v) in enumerate(fv)}
    out={};dd=ff=None
    for i,t in enumerate(ts):
        if i in daily:dd=daily[i]
        if i in four:ff=four[i]
        if i<168 or not dd or not ff:continue
        c=x[i];A=atr[i];d=[x[j]-x[j-1] for j in range(i-13,i+1)];g=sum(max(z,0) for z in d);l=sum(max(-z,0) for z in d);rsi=100*g/(g+l) if g+l else 50
        top=max(hi[i-24:i]);bottom=min(lo[i-24:i]);support=min(lo[i-72:i]);vmean=st.mean(vol[i-24:i]);vr=vol[i]/vmean if vmean else 0
        dailyup=dd[0]>dd[1]>dd[2] and dd[1]>dd[3];fourup=ff[0]>ff[1]
        reversal=c>max(hi[i-6:i]) and e12[i]>e12[i-3] and e12[i-6]<=e36[i-6] and c-e12[i]<1.5*A
        accumulation=sum(vol[j]*(1 if x[j]>x[j-1] else -1) for j in range(i-11,i+1))>3*vmean and vr>1.1 and c>max(hi[i-8:i]) and c-top<1.5*A
        bounce=lo[i]<=support+.5*A and c>lo[i]+.6*A and c>x[i-1] and 30<rsi<60
        compression=st.mean(tr[i-12:i])<.75*st.mean(tr[i-72:i]) and c>top and vr>1.2 and c-top<A
        prior_top=max(hi[i-30:i-6]);broke=any(x[j]>prior_top for j in range(i-6,i));retest=broke and lo[i]<=prior_top+.4*A and c>prior_top and c>x[i-1] and c-prior_top<A
        pull=any(lo[j]<=e12[j] for j in range(i-8,i)) and c>e12[i] and x[i-1]<=e12[i-1] and 45<=rsi<=65
        regime="bull" if dailyup and fourup else "bear" if dd[0]<dd[2] and ff[0]<ff[1] and e12[i]<e36[i] else "transition" if e12[i]>e36[i] and e12[i]>e12[i-6] else "sideways"
        out[t+H]={"c":c,"atr":A,"fast":e12[i],"slow":e36[i],"rsi":rsi,"volume":vr,"daily":dailyup,"four":fourup,"daily_exit":dd[0]<dd[1] or dd[1]<dd[2],"four_exit":not fourup,"regime":regime,"reversal":reversal,"accum":accumulation,"bounce":bounce,"compression":compression,"retest":retest,"pull":pull,"r24":c/x[i-24]-1,"r72":c/x[i-72]-1,"structure":c>max(hi[i-6:i]),"near":min(abs(c-top),abs(c-support))<1.5*A,"volok":A/c>.004,"notextended":c-e12[i]<1.5*A}
    return out
def replay(asset,rows,features,allf,start,end,name,fee,impact):
    cash=1000.;qty=0.;entry=cost=fees=0.;trades=[];peak=1000.;dd=0.;last_exit=-10**12;entry_t=0;entry_atr=0.;highest=0.;invested=0;reasons={};signals=0
    def buy(o,t,alloc,A):
        nonlocal cash,qty,entry,cost,fees,entry_t,entry_atr,highest
        entry=o*(1+impact);cost=cash*alloc;qty=cost/(entry*(1+fee));cash-=cost;fees+=qty*entry*fee;entry_t=t;entry_atr=A;highest=o
    def sell(o,t,why):
        nonlocal cash,qty,fees,last_exit
        p=o*(1-impact);value=qty*p*(1-fee);fees+=qty*p*fee;cash+=value
        trades.append((value-cost,(value/cost-1)*100,t-entry_t));qty=0.;last_exit=t;reasons[why]=reasons.get(why,0)+1
    if name in ("Half hold","Buy and hold"):buy(rows[start][0],start,.5 if name=="Half hold" else 1,0)
    previous=False
    for t in range(start,end,H):
        o,hi,lo,c,v=rows[t];f=features[t];A=f["atr"];rel=f["r72"]>=max(allf[a][t]["r72"] for a in ASSETS)
        score=(25*f["structure"]+20*(f["volume"]>1.2)+15*(f["fast"]>f["slow"] and 40<f["rsi"]<70)+15*f["near"]+10*rel+10*f["volok"]+5*f["daily"])
        entries={"Early reversal":f["reversal"],"Volume accumulation":f["accum"],"Support bounce":f["bounce"] and f["regime"]!="bear","Compression breakout":f["compression"],"Relative strength":rel and f["r24"]>0 and f["fast"]>f["slow"] and f["notextended"],"Weighted score":score>=65 and f["notextended"],"Adaptive regime":(f["pull"] or f["retest"]) if f["regime"]=="bull" else (f["reversal"] or f["compression"]) if f["regime"]=="transition" else f["bounce"] if f["regime"]=="sideways" else False,"Breakout retest":f["retest"],"V2 strict pullback":f["daily"] and f["four"] and f["pull"],"V2 without daily filter":f["four"] and f["pull"],"V2 without 4h filter":f["daily"] and f["pull"],"Daily regime":f["daily"]}
        signal=bool(entries.get(name,False));fresh=signal and not previous;previous=signal
        if name not in ("Half hold","Buy and hold","Cash"):
            old=name.startswith("V2");daily=name=="Daily regime"
            if qty:
                if daily:
                    if f["daily_exit"]:sell(o,t,"daily exit")
                elif old:
                    if o<=entry-max(2.5*entry_atr,.025*entry) or o<=highest-max(3*entry_atr,.035*entry) or f["four_exit"]:sell(o,t,"V2 exit")
                else:
                    # Same exit logic across V3 active candidates; stops sampled at opens.
                    if o<=entry-max(2.5*entry_atr,.025*entry):sell(o,t,"stop")
                    elif t-entry_t>=12*H and o<=highest-max(3*entry_atr,.035*entry):sell(o,t,"trail")
                    elif t-entry_t>=96*H and o<entry*(1+2*(fee+impact)):sell(o,t,"stale")
            elif (signal if old or daily else fresh) and t-last_exit>= (48 if old or daily else 24)*H:
                signals+=1
                if daily or 3*A/o>2*(fee+impact)+.005:
                    buy(o,t,.5,A)
        if qty:invested+=1;highest=max(highest,hi)
        val=cash+qty*c*(1-impact)*(1-fee);peak=max(peak,val);dd=max(dd,1-val/peak)
    if qty:sell(rows[end-H][3],end,"window end")
    gains=sum(max(p[0],0) for p in trades);loss=sum(max(-p[0],0) for p in trades)
    return {"ret":round((cash/1000-1)*100,4),"dd":round(dd*100,3),"n":len(trades),"wins":sum(p[0]>0 for p in trades),"fees":round(fees,3),"gain":round(gains,3),"loss":round(loss,3),"exposure":round(invested/((end-start)/H)*100,2),"signals":signals}
def main():
    with cf.ThreadPoolExecutor(max_workers=3) as pool:rows=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    ff={a:features(rows[a]) for a in ASSETS}
    windows=[("older 90d",START,END-365*D),("earlier 185d",END-365*D,END-180*D),("rising 90d",END-180*D,END-90*D),("recent 90d",END-90*D,END),("recent 30d",END-30*D,END),("recent 7d",END-7*D,END)]
    for label,s,e in windows:
        for fee in (.009,.008):
            # Hypothetical taker rates on identical Coinbase candles; no maker fills.
            result={}
            for n in NAMES:
                a=[replay(asset,rows[asset],ff[asset],ff,s,e,n,fee,.001) for asset in ASSETS]
                avg=lambda k:round(st.mean(v[k] for v in a),4)
                gain=sum(v["gain"] for v in a);loss=sum(v["loss"] for v in a)
                result[n]={"ret":avg("ret"),"dd":avg("dd"),"fees":avg("fees"),"n":sum(v["n"] for v in a),"wins":sum(v["wins"] for v in a),"pf":round(gain/loss,3) if loss else None,"exposure":avg("exposure"),"asset_returns":[v["ret"] for v in a]}
            print("V3_RESULT="+json.dumps({"window":label,"start":iso(s),"end":iso(e),"fee":fee,"result":result},separators=(",",":")),flush=True)
if __name__=="__main__":main()
