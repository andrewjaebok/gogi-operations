"""Research only: hourly price replay, fixed strategies, no orders or credentials."""
import datetime as dt, json, math, statistics as st, sys, time
from historical_research import cb
H=3600
END=int(time.time())//(24*H)*(24*H)
DAY=24*H
ASSET=sys.argv[1]
ISO=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%d")
NAMES=["Momentum baseline","Fresh signal","Cooldown","Trend pullback","Early range breakout","Uptrend mean reversion","Daily regime","Buy and hold","Half hold","Cash"]
def ema_seq(xs,n):
    v=xs[0];out=[]
    for x in xs:v+=2/(n+1)*(x-v);out.append(v)
    return out
def features(rows):
    ts=sorted(rows); x=[rows[t][3] for t in ts];hi=[rows[t][1] for t in ts];lo=[rows[t][2] for t in ts]
    e12=ema_seq(x,12);e36=ema_seq(x,36);e96=ema_seq(x,96)
    tr=[hi[0]-lo[0]]+[max(hi[i]-lo[i],abs(hi[i]-x[i-1]),abs(lo[i]-x[i-1])) for i in range(1,len(x))]
    atr=ema_seq(tr,24)
    daily=[(i,x[i]) for i,t in enumerate(ts) if (t+H)%DAY==0]
    dx=[v for i,v in daily];de20=ema_seq(dx,20);de50=ema_seq(dx,50)
    d={i:(dx[j],de20[j],de50[j],de20[max(0,j-5)]) for j,(i,v) in enumerate(daily)}
    four=[(i,x[i]) for i,t in enumerate(ts) if (t+H)%(4*H)==0]
    fx=[v for i,v in four];f20=ema_seq(fx,20);f50=ema_seq(fx,50)
    fd={i:(f20[j],f50[j]) for j,(i,v) in enumerate(four)}
    result={};dd=None;ff=None;last_mom=False
    for i,t in enumerate(ts):
        if i in d:dd=d[i]
        if i in fd:ff=fd[i]
        if i<96 or not dd or not ff:continue
        rdiff=[x[j]-x[j-1] for j in range(i-13,i+1)]
        g=sum(max(a,0) for a in rdiff);l=sum(max(-a,0) for a in rdiff);rsi=100*g/(g+l) if g+l else 50
        mom=e12[i]>e36[i] and 45<rsi<75
        daily_up=dd[0]>dd[1]>dd[2] and dd[1]>dd[3]
        trend=daily_up and ff[0]>ff[1]
        # Prior range excludes current signal candle. No future data.
        top=max(hi[i-24:i]);bot=min(lo[i-24:i]);range_pct=(top-bot)/x[i]
        pullback=any(lo[j]<=e12[j] for j in range(i-8,i)) and x[i]>e12[i] and x[i-1]<=e12[i-1]
        result[t+H]={"c":x[i],"fast":e12[i],"slow":e36[i],"atr":atr[i],"rsi":rsi,"mom":mom,"fresh":mom and not last_mom,"trend":trend,"daily":daily_up,"pullback":pullback,"breakout":x[i]>top and x[i-1]<=max(hi[i-25:i-1]) and range_pct>=.025 and x[i]-top<=.7*atr[i],"meanrev":trend and rsi<38 and x[i]<e12[i] and x[i]>e96[i],"recovery":x[i]>x[i-1] and x[i-1]<x[i-2],"daily_exit":dd[0]<dd[1] or dd[1]<dd[2],"trend_exit":ff[0]<ff[1]}
        last_mom=mom
    return result
def replay(rows,feat,start,end,name,fee,impact=.001):
    cash=1000.;qty=0.;entry=0.;cost=0.;fees=0.;trades=[];peak=1000.;maxdd=0.;last_exit=-10**12;entry_t=0;entry_atr=0.;highest=0.;invested=0;gross_gain=0.;gross_loss=0.
    def buy(o,t,alloc,atr):
        nonlocal cash,qty,entry,cost,fees,entry_t,entry_atr,highest
        entry=o*(1+impact);cost=cash*alloc;qty=cost/(entry*(1+fee));cash-=cost;fees+=qty*entry*fee;entry_t=t;entry_atr=atr;highest=o
    def sell(o,t,why):
        nonlocal cash,qty,fees,last_exit,gross_gain,gross_loss
        p=o*(1-impact);value=qty*p*(1-fee);fees+=qty*p*fee;cash+=value
        pnl=value-cost;trades.append((pnl,pnl/cost*100,t-entry_t,why))
        gross_gain+=max(0,pnl);gross_loss+=max(0,-pnl);qty=0.;last_exit=t
    if name in ("Buy and hold","Half hold"):buy(rows[start][0],start,1 if name=="Buy and hold" else .5,0)
    for t in range(start,end,H):
        o,hi,lo,c=rows[t];f=feat[t]
        if name not in ("Buy and hold","Half hold","Cash"):
            exit_reason=None;enter=False
            if name in ("Momentum baseline","Fresh signal","Cooldown"):
                enter=f["mom"] if name=="Momentum baseline" else f["fresh"] if name=="Fresh signal" else f["mom"] and t-last_exit>=24*H
                if qty and (o/entry-1<=-.035 or o/entry-1>=.05 or f["fast"]<f["slow"] or f["rsi"]>80):exit_reason="old exit"
            elif name=="Trend pullback":
                enter=f["trend"] and f["pullback"] and 45<=f["rsi"]<=65
                if qty and (o<=entry-max(2.5*entry_atr,.025*entry) or o<=highest-max(3*entry_atr,.035*entry) or f["trend_exit"]):exit_reason="trend or trail"
            elif name=="Early range breakout":
                enter=f["trend"] and f["breakout"]
                if qty and (o<=entry-max(2.5*entry_atr,.025*entry) or o<=highest-max(3*entry_atr,.035*entry) or f["trend_exit"]):exit_reason="trend or trail"
            elif name=="Uptrend mean reversion":
                enter=f["meanrev"] and f["recovery"]
                if qty and (o<=entry-max(2.5*entry_atr,.025*entry) or o/entry-1>=.045 or not f["daily"] or t-entry_t>=72*H):exit_reason="target, stop or time"
            elif name=="Daily regime":
                enter=f["daily"]
                if qty and f["daily_exit"]:exit_reason="daily trend exit"
            if qty and exit_reason:sell(o,t,exit_reason)
            elif not qty and enter and (name in ("Momentum baseline","Fresh signal","Cooldown") or t-last_exit>=48*H):
                # Equal 50% exposure; no shorting/leverage. Require ATR-based
                # potential movement > modeled friction for active V2 entries.
                if name in ("Momentum baseline","Fresh signal","Cooldown","Daily regime") or 3*f["atr"]/o>2*(fee+impact)+.005:
                    buy(o,t,.5,f["atr"])
        if qty:invested+=1;highest=max(highest,hi)
        val=cash+qty*c*(1-impact)*(1-fee);peak=max(peak,val);maxdd=max(maxdd,1-val/peak)
    if qty:sell(rows[end-H][3],end,"window end")
    n=len(trades);wins=sum(p[0]>0 for p in trades)
    return {"ret":round((cash/1000-1)*100,4),"fees":round(fees,3),"n":n,"wins":wins,"dd":round(maxdd*100,3),"exposure":round(invested/((end-start)/H)*100,2),"pf":round(gross_gain/gross_loss,3) if gross_loss else None,"winavg":round(st.mean(p[1] for p in trades if p[0]>0),3) if wins else None,"lossavg":round(st.mean(p[1] for p in trades if p[0]<0),3) if any(p[0]<0 for p in trades) else None}
def main():
    start=END-365*DAY;warm=start-80*DAY
    rows=cb(ASSET,H,warm,END)
    missing=[t for t in range(warm,END,H) if t not in rows]
    if missing:raise ValueError(f"{len(missing)} missing hourly candles")
    feat=features(rows)
    windows=[("earlier 185d",start,END-180*DAY),("independent 90d",END-180*DAY,END-90*DAY),("recent 90d",END-90*DAY,END),("recent 30d",END-30*DAY,END),("recent 7d",END-7*DAY,END)]
    out=[]
    for label,a,b in windows:
        res={}
        for fee in [.009,.008,0]:
            for name in NAMES:
                res[str(fee)+"/"+name]=replay(rows,feat,a,b,name,fee,0 if fee==0 else .001)
        out.append({"label":label,"start":ISO(a),"end":ISO(b),"market":round((rows[b-H][3]/rows[a][0]-1)*100,3),"results":res})
    print("V2_RESULT="+json.dumps({"asset":ASSET,"windows":out},separators=(",",":")),flush=True)
if __name__=="__main__":main()
