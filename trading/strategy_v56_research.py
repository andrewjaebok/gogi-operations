"""V5.6 A-G. Research-only spot proxy. No orders or exchange credentials."""
import concurrent.futures as cf, json, math, numpy as np
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score,mean_absolute_error,brier_score_loss
from strategy_v5_research import fetch,build,START,END,H,D,ASSETS,WARM,NAMES
def r(x):return round(float(x),6)
def emit(k,x):print(k+"="+json.dumps(x,default=lambda v:v.item() if isinstance(v,np.generic) else str(v),separators=(",",":")),flush=True)
def fit(X,y,m,cls=True):
    if cls and len(np.unique(y[m]))<2:return np.full(len(X),float(np.mean(y[m])))
    est=LogisticRegression(C=.1,max_iter=1000) if cls else Ridge(alpha=200)
    p=make_pipeline(StandardScaler(),est).fit(X[m],y[m])
    return p.predict_proba(X)[:,1] if cls else p.predict(X)
def auc(y,p,m):
    return r(roc_auc_score(y[m],p[m])) if len(np.unique(y[m]))>1 else None
def main():
    with cf.ThreadPoolExecutor(max_workers=3) as pool:rows=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    X,Y,T,A=build(rows)
    arr={a:np.array([rows[a][t] for t in range(WARM,END,H)]) for a in ASSETS}
    ix={a:np.flatnonzero(A==a) for a in ASSETS}
    js={a:((T[ix[a]]-WARM)//H).astype(int) for a in ASSETS}
    windows={"validation":(END-455*D,END-180*D),"test":(END-180*D,END),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,END)}
    # Training labels purged by maximum 28-day horizon for every model.
    tr=(T>=START)&(T+672*H<windows["validation"][0])
    expanded=(T>=START)&(T+672*H<windows["test"][0])
    def mask(w,h):a,b=windows[w];return (T>=a)&(T+h*H<b)
    horizons=[1,2,4,6,12,24,48,72,168,336,672]
    def outcome(h,kind="fixed",side=-1):
        result=np.zeros((len(T),5));result[:]=np.nan
        for a in ASSETS:
            allj=js[a];valid=allj+h<len(arr[a]);j=allj[valid];dest=ix[a][valid];o,hi,lo,c,v=arr[a].T;entry=o[j]
            px=o[j+h].copy();duration=np.full(len(j),float(h));live=np.ones(len(j),bool)
            extreme=entry.copy();adverse=np.zeros(len(j));half=np.zeros(len(j),bool);half_h=np.zeros(len(j));half_px=np.zeros(len(j))
            for k in range(h):
                op=o[j+k];high=hi[j+k];low=lo[j+k]
                # Reversal is known from previous closed candles, exit at open.
                if kind=="reversal" and k>=4:
                    hit=live&(c[j+k-1]/c[j+k-4]-1>.015)
                    px[hit]=op[hit];duration[hit]=k;live[hit]=False
                trigger=entry*(1-.05*side)
                if kind=="trailing" and side==-1:
                    trigger=np.minimum(trigger,np.where(extreme<=entry*.98,extreme*1.02,trigger))
                bad=high if side==-1 else low
                adverse=np.where(live,np.maximum(adverse,-side*(bad/entry-1)),adverse)
                stop=live&((high>=trigger) if side==-1 else (low<=trigger))
                px[stop]=(np.maximum(op,trigger) if side==-1 else np.minimum(op,trigger))[stop];duration[stop]=k+1;live[stop]=False
                target=entry*(.97 if side==-1 else 1.03)
                hit=live&((low<=target) if side==-1 else (high>=target))
                if kind=="target":
                    px[hit]=target[hit];duration[hit]=k+1;live[hit]=False
                if kind=="partial":
                    hit=hit&~half;half[hit]=True;half_h[hit]=k+1;half_px[hit]=target[hit]
                extreme=np.where(live,np.minimum(extreme,low),extreme)
            px=np.where(half,(px+half_px)/2,px);duration=np.where(half,(duration+half_h)/2,duration)
            result[dest]=np.column_stack([side*(px/entry-1),duration,adverse,entry,px/entry])
        return result
    fixed={h:outcome(h) for h in horizons}
    exits={k:outcome(12,k) for k in ["target","trailing","reversal","partial"]}
    # Costs use adverse execution on entry and exit, proportional to notional.
    def net(z,fee=.004,slip=.001,carry=.0001):
        return 1-z[:,4]*(1+slip)/(1-slip)-fee*(1+z[:,4]*(1+slip)/(1-slip))-carry*z[:,1]/8
    def calc(w,h,z,signal,fee=.004,slip=.001,carry=.0001,offset=0,venue=None,capital=1000,alloc=.5,seed=None):
        a,b=windows[w];out=[];rng=np.random.default_rng(seed)
        for asset in ASSETS:
            j=np.flatnonzero((A==asset)&mask(w,h)&np.isfinite(z[:,0])&((T-a-offset*H)%(max(h,4)*H)==0)) if h%4==0 or h<4 else np.flatnonzero((A==asset)&mask(w,h)&np.isfinite(z[:,0])&((T-a-offset*H)%(math.ceil(h/4)*4*H)==0))
            j=j[np.argsort(T[j])];s=signal[j].copy()
            if seed is not None:rng.shuffle(s)
            eq=capital;peak=eq;dd=0;n=win=skip=0;gain=loss=0.;paid=0.
            for i in j[s]:
                gross,hrs,adv,price,ratio=z[i];budget=eq*alloc
                if venue:
                    sizes={"coinbase":[.01,.1,5],"kraken":[.01,.5,5]}[venue];size=sizes[list(ASSETS).index(asset)]
                    contracts=int(budget/(price*size*(1-slip)));notional=contracts*price*size*(1-slip)
                    if contracts<1:skip+=1;continue
                    commission=(max(.15,.0002*price*size)+max(.15,.0002*price*size*ratio))*contracts if venue=="coinbase" else .0226*contracts
                else:notional=budget;commission=fee*notional*(1+ratio*(1+slip)/(1-slip))
                funding=notional*carry*hrs/8
                pnl=notional*(1-ratio*(1+slip)/(1-slip))-commission-funding
                # Hourly adverse bound, deliberately conservative if stop filled earlier.
                dd=max(dd,1-max(0,eq-notional*(adv+2*slip)-commission-funding)/peak)
                eq=max(0,eq+pnl);peak=max(peak,eq);dd=max(dd,1-eq/peak);n+=1;win+=pnl>0;gain+=max(0,pnl);loss+=max(0,-pnl);paid+=commission
            out.append(dict(ret=100*(eq/capital-1),dd=100*dd,n=n,wins=win,skip=skip,gain=gain,loss=loss,fee=paid))
        s=lambda k:sum(v[k] for v in out)
        return dict(ret=r(s("ret")/3),dd=r(s("dd")/3),n=s("n"),wins=s("wins"),skipped=s("skip"),pf=r(s("gain")/s("loss")) if s("loss") else None,assets=[r(v["ret"]) for v in out],fees=r(s("fee")/3))
    # A: shared vs asset-specific with same label and training-only quantile.
    down=Y[:,1]<=-.02; up=Y[:,1]>=.02
    squeeze=np.zeros(len(T),bool)
    for a in ASSETS:
        j=js[a];p=arr[a][j,0];squeeze[ix[a]]=np.max(np.stack([arr[a][j+k,1]/p for k in range(12)],axis=1),axis=1)>=1.05
    def models(train):
        p=fit(X,down,train);u=fit(X,up,train);sq=fit(X,squeeze,train)
        separate=np.zeros(len(T));sig_sep=np.zeros(len(T),bool);sig_thresh=np.zeros(len(T),bool)
        for a in ASSETS:
            ma=train&(A==a);ia=A==a;v=fit(X,down,ma);separate[ia]=v[ia]
            sig_sep[ia]=v[ia]>=np.quantile(v[ma],.95)
            sig_thresh[ia]=p[ia]>=np.quantile(p[ma],.95)
        signal=(p>=np.quantile(p[train],.95))&(p>u)
        return p,u,sq,separate,signal,sig_thresh&(p>u),sig_sep
    p,u,sq,sep,base,threshold,individual=models(tr);p2,u2,sq2,sep2,base2,threshold2,individual2=models(expanded)
    stats={}
    for a in ASSETS:
        stats[a]={w:{"n":int((mask(w,12)&(A==a)).sum()),"events":int((mask(w,12)&(A==a)&down).sum()),"shared_auc":auc(down,p,mask(w,12)&(A==a)),"individual_auc":auc(down,sep,mask(w,12)&(A==a)),"squeeze_auc":auc(squeeze,sq,mask(w,12)&(A==a))} for w in ["validation","test"]}
    emit("V56_A_D",stats)
    # B: descriptive event lifecycle; overlapping rows are not independent.
    life={}
    for w in ["train","validation","test"]:
        m=tr if w=="train" else mask(w,72)
        event=m&(Y[:,1]<=-.05);normal=m&~(Y[:,1]<=-.05)
        life[w]={"events":int(event.sum()),"other":int(normal.sum()),"features":{NAMES[j]:[r(np.median(X[event,j])),r(np.median(X[normal,j]))] for j in [1,2,3,5,7,9,10,12,14,17,18,20]},"forward":{str(h):[r(np.median(Y[event,i])),r(np.median(Y[normal,i]))] for i,h in enumerate([4,12,24,72])}}
    emit("V56_B",life)
    candidates=[]
    def add(name,family,h,z,s,s2=None):
        if s2 is None:s2=s
        offsets=[0,4,8] if h>=12 else [0]
        vals=[calc("validation",h,z,s,offset=o) for o in offsets]
        tests=[calc("test",h,z,s,offset=o) for o in offsets]
        walk=[calc("test",h,z,s2,offset=o) for o in offsets]
        candidates.append(dict(name=name,family=family,h=h,validation=vals,test=tests,walk=walk,offsets=offsets))
        return (name,h,z,s,s2,offsets)
    specs=[]
    for name,s,s2 in [("shared",base,base2),("asset thresholds",threshold,threshold2),("individual",individual,individual2)]:
        specs.append(add(name,"A",12,fixed[12],s,s2))
    for h in horizons[:8]:specs.append(add("hold "+str(h),"C",h,fixed[h],base,base2))
    for k,z in exits.items():specs.append(add(k,"C",12,z,base,base2))
    for q in [.5,.75]:
        specs.append(add("squeeze filter "+str(q),"D",12,fixed[12],base&(sq<=np.quantile(sq[tr],q)),base2&(sq2<=np.quantile(sq2[expanded],q))))
    # F: learn net trade PnL including the exact stop and proxy execution costs.
    fmetrics={}
    for h in [12,24,72,168]:
        z=fixed[h];y=net(z);m=tr&np.isfinite(y);m2=expanded&np.isfinite(y)
        pr=fit(X,y,m,False);pr2=fit(X,y,m2,False)
        pc=fit(X,y>0,m);pc2=fit(X,y>0,m2)
        for label,s,s2 in [("positive net",pr>0,pr2>0),("positive net + 0.5%",pr>.005,pr2>.005),("profitable top 5%",pc>=np.quantile(pc[m],.95),pc2>=np.quantile(pc2[m2],.95))]:
            specs.append(add(label+" "+str(h),"F",h,z,s,s2))
        fmetrics[str(h)]={w:{"mae":r(mean_absolute_error(y[mask(w,h)],pr[mask(w,h)])),"zero_mae":r(mean_absolute_error(y[mask(w,h)],np.zeros(mask(w,h).sum()))),"profit_auc":auc(y>0,pc,mask(w,h))} for w in ["validation","test"]}
    emit("V56_F",fmetrics)
    # G: simple bearish trend controls, no ML.
    bear=(X[:,17]<0)&(X[:,16]<0)&(X[:,20]<0)
    for h in [72,168,336,672]:
        specs.append(add("bear trend "+str(h),"G",h,fixed[h],bear))
        specs.append(add("always short "+str(h),"G control",h,fixed[h],np.ones(len(T),bool)))
    # Market-neutral equal dollar long/short with fixed gross 50% of one account.
    pair={}
    for h in [72,168]:
        longz=outcome(h,side=1);shortz=fixed[h]
        for w in ["validation","test"]:
            aa,bb=windows[w];eq=1000.;peak=eq;dd=0;n=0
            for t in range(aa,bb-h*H,h*H):
                ids=np.flatnonzero(T==t)
                if len(ids)!=3:continue
                top=ids[np.argmax(X[ids,5])];bottom=ids[np.argmin(X[ids,5])]
                if top==bottom:continue
                lg=longz[top];sh=shortz[bottom]
                ln=lg[4]*(1-.001)/(1+.001)-1-.004*(1+lg[4]*(1-.001)/(1+.001))-.0001*lg[1]/8
                sn=net(sh.reshape(1,-1))[0]
                eq*=1+.25*(ln+sn);peak=max(peak,eq);dd=max(dd,1-eq/peak);n+=1
            pair[str(h)+"/"+w]={"ret":r((eq/1000-1)*100),"slot_dd":r(dd*100),"pairs":n}
    emit("V56_G_PAIR",pair)
    # Select only by earlier validation mean across predeclared offsets.
    def avg(c,k,field):return float(np.mean([v[field] for v in c[k]]))
    selected=[];probes=[]
    for family in ["A","C","D","F","G"]:
        group=[c for c in candidates if c["family"]==family and avg(c,"validation","n")>=15]
        if group:
            best=max(group,key=lambda c:avg(c,"validation","ret")-.25*avg(c,"validation","dd"));probes.append(best["name"])
            if avg(best,"validation","ret")>0:selected.append(best["name"])
    emit("V56_GRID",{"candidates":[{"name":c["name"],"family":c["family"],"h":c["h"],**{k:{"ret":r(avg(c,k,"ret")),"dd":r(avg(c,k,"dd")),"n":r(avg(c,k,"n")),"offsets":[v["ret"] for v in c[k]]} for k in ["validation","test","walk"]}} for c in candidates],"selected":selected,"probes":probes})
    # E: known contract multipliers / published fee scenarios, not real futures tape.
    # Current schedules applied hypothetically across old history; test affordability at $333/$1000 per sleeve.
    for name,h,z,s,s2,offsets in specs:
        if name not in probes and name!="shared":continue
        out={}
        for w in ["validation","test","rising90","recent90"]:
            v=calc(w,h,z,s);random=[calc(w,h,z,s,seed=i)["ret"] for i in range(100)]
            out[w]={"base":v,"zero":calc(w,h,z,s,fee=0,slip=0,carry=0),"high_cost":calc(w,h,z,s,fee=.009),"random_median":r(np.median(random)),"random_beaten":r(np.mean(np.array(random)<v["ret"])*100)}
        ex={}
        for venue in ["coinbase","kraken"]:
            ex[venue]={str(cap):{w:calc(w,h,z,s,venue=venue,capital=cap) for w in ["validation","test"]} for cap in [1000,1000/3]}
        emit("V56_DETAIL",{"name":name,"h":h,"results":out,"exchange_proxy":ex,"funding_stress":{"test":calc("test",h,z,s,carry=.0005)}})
if __name__=="__main__":main()
