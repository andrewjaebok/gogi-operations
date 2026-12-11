"""V5 market intelligence. Historical analysis only; no authenticated exchange or orders."""
import concurrent.futures as cf, datetime as dt, json, math, statistics as st
import numpy as np
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score, brier_score_loss, mean_absolute_error
from strategy_v4_research import fetch, START, END, H, D, ASSETS, WARM

NAMES=["return_1h","return_4h","return_12h","return_24h","return_48h","return_72h","return_7d","volatility_12h","volatility_72h","volatility_compression","volume_ratio_12h","volume_ratio_24h","signed_volume_24h","distance_72h_high","distance_72h_low","higher_lows","daily_20d_distance","daily_50d_distance","relative_72h","btc_24h","btc_72h","hour_sin","hour_cos","is_btc","is_eth"]
HORIZONS=[4,12,24,72]
EVENT=.05
COST=.009; IMP=.001
def iso(t):return dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def build(rows):
    times=np.arange(WARM,END,H,dtype=np.int64); px={};raw={}
    for a in ASSETS:
        arr=np.array([rows[a][int(t)] for t in times]);raw[a]=arr;px[a]=arr[:,3]
    xx=[]; yy=[]; tt=[]; aa=[]
    for a in ASSETS:
        o,hi,lo,c,v=raw[a].T
        r=np.diff(np.log(c),prepend=np.log(c[0]))
        for i in range(50*24,len(times)-72,4):
            t=int(times[i]);j=i-1
            if t<START:continue
            re=lambda h:c[j]/c[j-h]-1
            vv=lambda h:float(np.std(r[j-h+1:j+1]))
            vol12=vv(12);vol72=vv(72)
            vs=float(np.mean(v[j-71:j+1]));vbase=max(vs,1e-12)
            signed=float(np.sum(v[j-23:j+1]*np.sign(r[j-23:j+1]))/max(np.sum(v[j-23:j+1]),1e-12))
            # All features use candles closed before the next-open decision timestamp.
            x=[re(h) for h in [1,4,12,24,48,72,168]]+[vol12,vol72,vol12/max(vol72,1e-12),float(np.mean(v[j-11:j+1]))/vbase,float(np.mean(v[j-23:j+1]))/vbase,signed,c[j]/max(hi[j-71:j+1])-1,c[j]/min(lo[j-71:j+1])-1,float(min(lo[j-23:j+1])>min(lo[j-47:j-23])),c[j]/float(np.mean(c[j-479:j+1]))-1,c[j]/float(np.mean(c[j-1199:j+1]))-1,re(72)-(px["BTC"][j]/px["BTC"][j-72]-1),px["BTC"][j]/px["BTC"][j-24]-1,px["BTC"][j]/px["BTC"][j-72]-1,math.sin(2*math.pi*(t//H%24)/24),math.cos(2*math.pi*(t//H%24)/24),float(a=="BTC"),float(a=="ETH")]
            # Next open to future open, no intrabar peak labels.
            y=[o[i+h]/o[i]-1 for h in HORIZONS]
            xx.append(x);yy.append(y);tt.append(t);aa.append(a)
    return np.array(xx),np.array(yy),np.array(tt),np.array(aa)
def rounded(x):return round(float(x),5)
def event_stats(y):
    return {str(h):{"n":len(y),"up2":rounded(np.mean(y[:,i]>=.02)),"up5":rounded(np.mean(y[:,i]>=.05)),"up10":rounded(np.mean(y[:,i]>=.1)),"up20":rounded(np.mean(y[:,i]>=.2)),"down5":rounded(np.mean(y[:,i]<=-.05)),"median":rounded(np.median(y[:,i]))} for i,h in enumerate(HORIZONS)}
def portfolio(y,mask,fee=COST,impact=IMP,alloc=.5):
    # Each input contains independent 72-hour slots for one asset.
    mult=(1-impact)*(1-fee)/((1+impact)*(1+fee))
    net=(1+y)*mult-1; r=np.where(mask,net*alloc,0.)
    path=np.r_[1.,np.cumprod(1+r)]; dd=1-path/np.maximum.accumulate(path)
    n=int(mask.sum());win=int(np.sum(net[mask]>0))
    return {"ret":rounded((path[-1]-1)*100),"dd":rounded(max(dd)*100),"n":n,"wins":win,"mean_trade":rounded(np.mean(net[mask])*100) if n else None,"sum_gain":float(np.sum(np.maximum(net[mask],0))),"sum_loss":float(np.sum(np.maximum(-net[mask],0)))}
def run_strategy(y,t,a,score,threshold,start,end,fee=COST,imp=IMP,random=False,seed=1,reference=None):
    out=[];rng=np.random.default_rng(seed)
    for asset in ASSETS:
        ix=np.flatnonzero((a==asset)&(t>=start)&(t+72*H<end)&((t-start)%(72*H)==0))
        ix=ix[np.argsort(t[ix])]; mask=score[ix]>=threshold
        if random:
            n=int(np.sum(reference[ix]));mask=np.zeros(len(ix),dtype=bool)
            if n:mask[rng.choice(len(ix),n,replace=False)]=True
        p=portfolio(y[ix,-1],mask,fee,imp);p["slots"]=len(ix);out.append(p)
    total=sum(p["n"] for p in out);gain=sum(p["sum_gain"] for p in out);loss=sum(p["sum_loss"] for p in out)
    return {"ret":rounded(np.mean([p["ret"] for p in out])),"dd":rounded(np.mean([p["dd"] for p in out])),"n":total,"wins":sum(p["wins"] for p in out),"pf":rounded(gain/loss) if loss else None,"slots":sum(p["slots"] for p in out),"assets":[p["ret"] for p in out]}
def hold(rows,start,end,alloc):
    mult=(1-IMP)*(1-COST)/((1+IMP)*(1+COST))
    return rounded(np.mean([(rows[a][end-H][3]/rows[a][start][0]*mult-1)*alloc*100 for a in ASSETS]))
def predict_metrics(score,y,base,prob):
    z=(y>=EVENT).astype(int)
    out={"auc":rounded(roc_auc_score(z,score)) if len(set(z))>1 else None,"spearman":rounded(st.correlation(score.tolist(),y.tolist(),method="ranked")) if np.std(score)>0 else None}
    if prob:out.update(brier=rounded(brier_score_loss(z,score)),baseline_brier=rounded(brier_score_loss(z,np.full(len(z),base))),mean_probability=rounded(np.mean(score)),observed_rate=rounded(np.mean(z)))
    else:out.update(mae=rounded(mean_absolute_error(y,score)),baseline_mae=rounded(mean_absolute_error(y,np.full(len(z),0.))))
    return out
def main():
    with cf.ThreadPoolExecutor(max_workers=3) as pool:rows=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    X,Y,T,A=build(rows)
    windows={"train":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,END)}
    masks={k:(T>=a)&(T+72*H<b) for k,(a,b) in windows.items()}
    tr=masks["train"];va=masks["validation"];te=masks["test"];z=Y[:,-1]>=EVENT;base=float(np.mean(z[tr]))
    models={"logistic":(make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000)),True),"tree":(DecisionTreeClassifier(max_depth=3,min_samples_leaf=200,random_state=42),True),"ridge":(make_pipeline(StandardScaler(),Ridge(alpha=100)),False),"boosted":(HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=7,min_samples_leaf=100,l2_regularization=10,random_state=42),False)}
    preds={};metrics={}
    for name,(m,prob) in models.items():
        m.fit(X[tr],z[tr] if prob else Y[tr,-1])
        s=m.predict_proba(X)[:,1] if prob else m.predict(X)
        preds[name]=s;metrics[name]={k:predict_metrics(s[mask],Y[mask,-1],base,prob) for k,mask in masks.items()}
    # Discover univariate rules from the training sample only. Top quartile vs bottom
    # quartile; compare lift and actual future mean return in subsequent samples.
    patterns=[]
    for j,name in enumerate(NAMES[:23]):
        lo,hi=np.quantile(X[tr,j],[.25,.75])
        for op,thr in [("low",lo),("high",hi)]:
            if lo==hi:continue
            match=X[:,j]<=thr if op=="low" else X[:,j]>=thr
            p={"feature":name,"direction":op,"threshold":rounded(thr)}
            for k,mask in masks.items():
                ix=mask&match
                p[k]={"n":int(ix.sum()),"event_rate":rounded(np.mean(z[ix])) if ix.any() else None,"mean_return":rounded(np.mean(Y[ix,-1])) if ix.any() else None,"lift":rounded(np.mean(z[ix])-np.mean(z[mask])) if ix.any() else None}
            patterns.append(p)
    patterns.sort(key=lambda p:p["train"]["lift"],reverse=True)
    # Predetermined score quantiles; select ONE candidate using validation only,
    # no retuning on the 180-day test. Include zero-cost & stress fixed signals.
    candidates=[]
    for name,s in preds.items():
        for q in [.5,.7,.85,.95]:
            threshold=float(np.quantile(s[tr],q))
            r=run_strategy(Y,T,A,s,threshold,*windows["validation"])
            candidates.append({"model":name,"q":q,"threshold":threshold,"validation":r})
    eligible=[c for c in candidates if c["validation"]["n"]>=12]
    best=max(eligible,key=lambda c:c["validation"]["ret"]-.25*c["validation"]["dd"]) if eligible else None
    print("V5_STUDY="+json.dumps({"windows":{k:[iso(a),iso(b)] for k,(a,b) in windows.items()},"events":{k:event_stats(Y[m]) for k,m in masks.items()},"metrics":metrics,"patterns":patterns[:8],"tree":export_text(models["tree"][0],feature_names=NAMES,decimals=4),"candidates":candidates,"selected":best},separators=(",",":")),flush=True)
    if best:
        s=preds[best["model"]];threshold=best["threshold"];ref=s>=threshold
        results={}
        for k in ["validation","test","rising90","recent90"]:
            a,b=windows[k]
            r=run_strategy(Y,T,A,s,threshold,a,b)
            random=[run_strategy(Y,T,A,s,threshold,a,b,random=True,seed=i,reference=ref)["ret"] for i in range(200)]
            allslots=run_strategy(Y,T,A,np.ones(len(T)),.5,a,b)
            ix=masks[k]&ref
            results[k]={"net":r,"zero_cost":run_strategy(Y,T,A,s,threshold,a,b,0,0),"lower_fee":run_strategy(Y,T,A,s,threshold,a,b,.004,.001),"stress":run_strategy(Y,T,A,s,threshold,a,b,.012,.002),"random":{"median":rounded(np.median(random)),"p05":rounded(np.quantile(random,.05)),"p95":rounded(np.quantile(random,.95)),"pct_beaten":rounded(np.mean(np.array(random)<r["ret"])*100)},"all_slots":allslots,"half_hold":hold(rows,a,b,.5),"hold":hold(rows,a,b,1),"cash":0,"selected_events":{"n":int(ix.sum()),"event_rate":rounded(np.mean(z[ix])) if ix.any() else None,"mean_return":rounded(np.mean(Y[ix,-1])) if ix.any() else None}}
        print("V5_TRADING="+json.dumps(results,separators=(",",":")),flush=True)
if __name__=="__main__":main()
