"""V5.9 frozen candidate validation. Research only."""
import concurrent.futures as cf,datetime as dt,json,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score,brier_score_loss
from strategy_v4_research import END,START,H,D,ASSETS,iso
from historical_research import get
OLD=END-5*365*D; WARM=OLD-100*D; STEP=4*H
def r(x):return round(float(x),5)
def emit(k,x):print(k+"="+json.dumps(x,default=lambda v:v.item() if isinstance(v,np.generic) else str(v),separators=(",",":")),flush=True)
def fetch(a):
    def one(ab):
        l,u=ab
        return get(f"https://api.exchange.coinbase.com/products/{a}-USD/candles?granularity=3600&start={iso(l)}&end={iso(u)}")
    raw={}
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        for rr in pool.map(one,[(t,min(t+280*H,END)) for t in range(WARM,END,280*H)]):
            for t,l,h,o,c,v in rr:
                if WARM<=int(t)<END:raw[int(t)]=[o,h,l,c,v]
    # Missing candles fail closed; no invented prices.
    if len(raw)!=(END-WARM)//H:raise ValueError(f"{a}: missing {((END-WARM)//H)-len(raw)} hours")
    return np.array([raw[t] for t in range(WARM,END,H)],float)
def main():
    with cf.ThreadPoolExecutor(max_workers=3) as pool: data=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    times=np.arange(OLD,END,STEP); ii=((times-WARM)//H).astype(int);N=len(times);M=len(ASSETS)
    raw=np.stack([data[a] for a in ASSETS],axis=1)
    o,hi,lo,c,v=raw.transpose(2,0,1);j=ii-1
    def ret(k):return c[j]/c[j-k]-1
    def rollmean(x,k):
        cs=np.vstack([np.zeros((1,M)),np.cumsum(x,axis=0)])
        return (cs[j+1]-cs[j+1-k])/k
    lr=np.diff(np.log(c),axis=0,prepend=np.log(c[:1]))
    vol=np.sqrt(np.maximum(0,rollmean(lr**2,72)-rollmean(lr,72)**2))
    m20=c[j]/rollmean(c,480)-1;m50=c[j]/rollmean(c,1200)-1
    btc=ret(72)[:,0,None]+np.zeros((N,M))
    bull=(m20>0)&(m50>0)&(btc>0);bear=(m20<0)&(m50<0)&(btc<0)
    features=np.stack([ret(4),ret(12),ret(24),ret(72),ret(168),m20,m50,btc,vol,ret(72)-btc,rollmean(v,24)/np.maximum(rollmean(v,168),1e-9),np.broadcast_to(np.arange(M)[None,:],(N,M))],axis=2)
    # Daily future directional labels and adverse 12h barrier labels, with strict purge.
    safe=np.minimum(ii+168,len(o)-1);future=o[safe]/o[ii]-1
    ups=np.max(np.stack([hi[np.minimum(ii+k,len(o)-1)] for k in range(12)]),axis=0)/o[ii]-1
    dns=1-np.min(np.stack([lo[np.minimum(ii+k,len(o)-1)] for k in range(12)]),axis=0)/o[ii]
    windows={"older_holdout":(OLD+365*D,START),"development":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,END)}
    # 180-day chronological folds with one year minimum preceding history.
    for a in range(OLD+365*D,END-180*D,180*D):
        if a+180*D<=END:windows["fold_"+iso(a)[:10]]=(a,a+180*D)
    def bounds(w):
        a,b=windows[w];return int((a-OLD)//STEP),int((b-OLD)//STEP)
    def train(w):
        a,b=windows[w];m=times+168*H<a
        xx=features[m].reshape(-1,features.shape[-1]);xx2=features.reshape(-1,features.shape[-1])
        out=[]
        for y in [future>=.03,future<=-.03,ups>=.05,dns>=.05]:
            yy=y[m].ravel()
            if len(np.unique(yy))<2:pr=np.full(N*M,yy.mean())
            else:pr=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000)).fit(xx,yy).predict_proba(xx2)[:,1]
            out.append(pr.reshape(N,M))
        return out
    models={w:train(w) for w in windows}
    from strategy_v59_validation import validate
    validate(raw,ii,times,windows,features,bull,bear,models,ASSETS,OLD,END,H,D)
if __name__=="__main__":main()
