"""V4 historical research only. No authenticated API or real orders."""
import concurrent.futures as cf, datetime as dt, itertools as it, json, math, statistics as st
from strategy_v3_research import H,D,END,ASSETS,features
from historical_research import get
START=END-3*365*D; WARM=START-100*D
FEE=.009; IMP=.001
ENT=["support","reversal","daily","compression","pullback","retest"]
EXITS=["fixed","atr","trailing","time4","time12","time24","time72","trend"]
def iso(t):return dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def fetch(asset):
    def one(ab):
        a,b=ab
        return get(f"https://api.exchange.coinbase.com/products/{asset}-USD/candles?granularity=3600&start={iso(a)}&end={iso(b)}")
    rows={}
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for rr in pool.map(one,[(a,min(a+280*H,END)) for a in range(WARM,END,280*H)]):
            for t,l,h,o,c,v in rr:
                t=int(t)
                if WARM<=t<END:rows[t]=tuple(map(float,(o,h,l,c,v)))
    missing=[t for t in range(WARM,END,H) if t not in rows]
    if missing:raise ValueError(f"{asset}: {len(missing)} missing hours")
    return rows
def signal(f,e):
    return {"support":f["bounce"] and f["regime"]!="bear","reversal":f["reversal"],"daily":f["daily"],"compression":f["compression"],"pullback":f["daily"] and f["four"] and f["pull"],"retest":f["retest"]}[e]
def replay(rows,ff,a,b,entry_rule,exit_rule,alloc=.5,fee=FEE,impact=IMP,staged=False,partial=False,diagnostic=False):
    cash=1000.;qty=0.;basis=0.;entry=0.;entry_time=0;entry_atr=0.;high=low=0.;fees=0.;trades=[];peak=1000.;dd=0.;prev=False;last_exit=-10**12;invested=0;stage=0;taken=False;realized=0.;total_basis=0.;entry_ref=0.;entry_regime="";diag=[]
    def buy(o,t,budget):
        nonlocal cash,qty,basis,fees,total_basis
        budget=min(cash,budget);p=o*(1+impact);q=budget/(p*(1+fee));cash-=budget;qty+=q;basis+=budget;total_basis+=budget;fees+=q*p*fee
    def sell(o,t,portion,why):
        nonlocal cash,qty,basis,fees,last_exit,realized
        q=qty*portion;cost=basis*portion;p=o*(1-impact);value=q*p*(1-fee);cash+=value;fees+=q*p*fee;qty-=q;basis-=cost;realized+=value-cost
        if portion==1:
            qty=0.;basis=0.;last_exit=t;trades.append(realized)
            if diagnostic:
                d={"why":why,"pnl":realized,"mfe":(max(high,o)/entry_ref-1)*100,"mae":(min(low,o)/entry_ref-1)*100,"regime":entry_regime,"duration":(t-entry_time)/H,"entry":{},"exit":{}}
                for k in [1,4,12,24,72]:
                    # Observations after trade, diagnostic only; must remain in test window.
                    for field,base,tt in [("entry",entry_ref,entry_time),("exit",o,t)]:
                        if tt+k*H<b:d[field][str(k)]=(rows[tt+k*H][0]/base-1)*100
                diag.append(d)
    for t in range(a,b,H):
        o,hi,lo,c,v=rows[t];f=ff[t];s=bool(signal(f,entry_rule));fresh=s and not prev;prev=s
        if qty:
            age=(t-entry_time)/H;why=None
            if exit_rule=="fixed":
                if o<=entry*.97:why="stop"
                elif o>=entry*1.06:why="target"
            elif exit_rule=="atr":
                if o<=entry-max(2*entry_atr,.02*entry):why="stop"
                elif o>=entry+max(4*entry_atr,.045*entry):why="target"
            elif exit_rule=="trailing":
                if o<=entry-max(2.5*entry_atr,.025*entry):why="stop"
                elif age>=12 and o<=high-max(3*entry_atr,.035*entry):why="trail"
                elif age>=96 and o<entry*(1+2*(fee+impact)):why="stale"
            elif exit_rule.startswith("time"):
                if o<=entry*.95:why="stop"
                elif age>=int(exit_rule[4:]):why="time"
            else:
                if o<=entry*.94:why="stop"
                elif f["daily_exit"] if entry_rule=="daily" else f["fast"]<f["slow"]:why="trend"
            # Prevent indefinite holding except trend exit.
            if why is None and exit_rule!="trend" and age>=14*24:why="max age"
            if why:sell(o,t,1,why)
            elif partial and not taken and o>=entry_ref*1.04:
                sell(o,t,.5,"partial");taken=True
            elif staged and not taken and stage<3 and o>=entry_ref*(1+.015*stage) and f["fast"]>f["slow"]:
                buy(o,t,initial_budget*(.3 if stage==1 else .5));stage+=1;entry=basis/qty/(1+fee)
        elif (s if entry_rule=="daily" else fresh) and t-last_exit>=24*H:
            if entry_rule=="daily" or 3*f["atr"]/o>2*(fee+impact)+.005:
                initial_budget=cash*alloc;entry_time=t;entry_ref=o;entry_atr=f["atr"];entry_regime=f["regime"];high=low=o;stage=1;taken=False;realized=total_basis=0.
                buy(o,t,initial_budget*(.2 if staged else 1));entry=basis/qty/(1+fee)
        if qty:invested+=1;high=max(high,hi);low=min(low,lo)
        val=cash+qty*c*(1-impact)*(1-fee);peak=max(peak,val);dd=max(dd,1-val/peak)
    if qty:sell(rows[b-H][3],b,1,"window end")
    return {"ret":(cash/1000-1)*100,"dd":dd*100,"fees":fees,"trades":len(trades),"wins":sum(x>0 for x in trades),"gain":sum(max(x,0) for x in trades),"loss":sum(max(-x,0) for x in trades),"exposure":invested/((b-a)/H)*100,"diag":diag}
def summary(v):
    avg=lambda k:round(st.mean(x[k] for x in v),3)
    gain=sum(x["gain"] for x in v);loss=sum(x["loss"] for x in v)
    return {"ret":avg("ret"),"dd":avg("dd"),"fees":avg("fees"),"n":sum(x["trades"] for x in v),"wins":sum(x["wins"] for x in v),"pf":round(gain/loss,3) if loss else None,"exposure":avg("exposure"),"assets":[round(x["ret"],3) for x in v]}
def diagnostics(ds):
    def group(d):
        out={"n":len(d)}
        if not d:return out
        for k in ["mfe","mae","duration"]:out[k]=round(st.median(x[k] for x in d),3)
        for k in ["entry","exit"]:
            out[k]={}
            for h in ["1","4","12","24","72"]:
                v=[x[k][h] for x in d if h in x[k]]
                if v:out[k][h]={"n":len(v),"median":round(st.median(v),3),"positive_pct":round(sum(x>0 for x in v)/len(v)*100,2)}
        return out
    return {"all":group(ds),"losses":group([x for x in ds if x["pnl"]<0]),"wins":group([x for x in ds if x["pnl"]>0]),"reasons":{k:sum(x["why"]==k for x in ds) for k in set(x["why"] for x in ds)}}
def main():
    with cf.ThreadPoolExecutor(max_workers=3) as pool:rows=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    ff={a:features(rows[a]) for a in ASSETS}
    # Chronological development, validation, and final comparison. Earlier data
    # used exclusively for selection. Last 455d overlaps former research.
    windows={"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,END)}
    def run(w,e,x,alloc=.5,fee=FEE,impact=IMP,stage=False,partial=False,diagnostic=False):
        a,b=windows[w];v=[replay(rows[s],ff[s],a,b,e,x,alloc,fee,impact,stage,partial,diagnostic) for s in ASSETS];r=summary(v)
        if diagnostic:r["diag"]=diagnostics([d for z in v for d in z["diag"]])
        return r
    dev=[]
    for e,x in it.product(ENT,EXITS):
        r=run("development",e,x);dev.append({"entry":e,"exit":x,**r})
    # Select one exit per entry on development only, avoid tiny samples.
    selected=[]
    for e in ENT:
        cand=[r for r in dev if r["entry"]==e and r["n"]>=15]
        if cand:selected.append(max(cand,key=lambda r:r["ret"]-.25*r["dd"]))
    print("V4_SELECTION="+json.dumps({"windows":{k:[iso(a),iso(b)] for k,(a,b) in windows.items()},"grid":dev,"selected":selected},separators=(",",":")),flush=True)
    for w in ["validation","test","rising90","recent90"]:
        result=[]
        for p in selected:
            e,x=p["entry"],p["exit"]
            r=run(w,e,x,diagnostic=w=="test");result.append({"entry":e,"exit":x,**r})
        baseline=run(w,"daily","trend")
        a,b=windows[w]
        holds=[]
        for s in ASSETS:
            r=rows[s][b-H][3]/rows[s][a][0]*(1-IMP)*(1-FEE)/((1+IMP)*(1+FEE))-1;holds.append(r*100)
        print("V4_WINDOW="+json.dumps({"window":w,"candidates":result,"daily_trend_control":baseline,"hold":round(st.mean(holds),3),"half_hold":round(st.mean(holds)/2,3),"cash":0},separators=(",",":")),flush=True)
    # Fixed follow-up variants for top two development selections only.
    top=sorted(selected,key=lambda r:r["ret"]-.25*r["dd"],reverse=True)[:2]
    for p in top:
        e,x=p["entry"],p["exit"];variants=[]
        for w in ["validation","test"]:
            for label,alloc,fee,imp,stage,part in [("base",.5,.009,.001,False,False),("size25",.25,.009,.001,False,False),("size10",.1,.009,.001,False,False),("staged",.5,.009,.001,True,False),("partial",.5,.009,.001,False,True),("lower fee",.5,.004,.001,False,False),("stress",.5,.012,.002,False,False)]:
                variants.append({"window":w,"variant":label,**run(w,e,x,alloc,fee,imp,stage,part)})
        print("V4_VARIANTS="+json.dumps({"entry":e,"exit":x,"variants":variants},separators=(",",":")),flush=True)
if __name__=="__main__":main()
