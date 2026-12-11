"""V5.2-5.4 shared-data research only, no credentials or orders."""
import concurrent.futures as cf, json, numpy as np
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score, brier_score_loss, mean_absolute_error
from strategy_v5_research import fetch,build,START,END,H,D,ASSETS,WARM,HORIZONS,hold,run_strategy
def f(x):return round(float(x),6)
def corr(x,y):
    return f(np.corrcoef(x,y)[0,1]) if np.std(x)>0 and np.std(y)>0 else None
def main():
    with cf.ThreadPoolExecutor(max_workers=3) as pool:rows=dict(zip(ASSETS,pool.map(fetch,ASSETS)))
    X,Y,T,A=build(rows)
    windows={"train":(START,END-455*D),"validation":(END-455*D,END-180*D),"test":(END-180*D,END),"rising90":(END-180*D,END-90*D),"recent90":(END-90*D,END)}
    masks={k:(T>=a)&(T+72*H<b) for k,(a,b) in windows.items()}
    tr=masks["train"]; rv=np.zeros_like(Y)
    for asset in ASSETS:
        ix=np.flatnonzero(A==asset)
        opens=np.array([rows[asset][t][0] for t in range(WARM,END,H)])
        r2=np.r_[0.,np.diff(np.log(opens))**2];cs=np.r_[0.,np.cumsum(r2)]
        j=((T[ix]-WARM)//H).astype(int)
        for i,h in enumerate(HORIZONS):rv[ix,i]=np.sqrt(np.maximum(0,cs[j+h+1]-cs[j+1]))
    volout={};riskout={};returnout={};predrisk={};predreturn={};predvol={}
    for i,h in enumerate(HORIZONS):
        # Realized volatility is sqrt(sum of future hourly log returns squared).
        actual=rv[:,i];target=np.log(np.maximum(actual,1e-8))
        m=make_pipeline(StandardScaler(),Ridge(alpha=200)).fit(X[tr],target[tr])
        v=np.exp(m.predict(X));predvol[h]=v
        naive=X[:,8]*np.sqrt(h)
        # Both predictions calibrated by multiplicative factor on train only.
        v*=np.mean(actual[tr])/max(np.mean(v[tr]),1e-12);naive*=np.mean(actual[tr])/max(np.mean(naive[tr]),1e-12)
        volout[str(h)]={k:{"n":int(mask.sum()),"mae":f(mean_absolute_error(actual[mask],v[mask])),"past_vol_mae":f(mean_absolute_error(actual[mask],naive[mask])),"constant_mae":f(mean_absolute_error(actual[mask],np.full(mask.sum(),np.mean(actual[tr])))),"corr":corr(v[mask],actual[mask]),"past_corr":corr(naive[mask],actual[mask])} for k,mask in masks.items()}
        for threshold in [.02,.05,.10]:
            for side in ["down","up"]:
                z=(Y[:,i]<=-threshold) if side=="down" else (Y[:,i]>=threshold)
                base=float(np.mean(z[tr]));key=f"{h}/{side}/{threshold}"
                if base==0 or base==1:continue
                m=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000)).fit(X[tr],z[tr])
                p=m.predict_proba(X)[:,1];predrisk[key]=p
                riskout[key]={k:{"auc":f(roc_auc_score(z[mask],p[mask])) if len(set(z[mask]))>1 else None,"brier":f(brier_score_loss(z[mask],p[mask])),"constant_brier":f(brier_score_loss(z[mask],np.full(mask.sum(),base))),"observed":f(np.mean(z[mask])),"predicted":f(np.mean(p[mask]))} for k,mask in masks.items()}
        m=make_pipeline(StandardScaler(),Ridge(alpha=200)).fit(X[tr],Y[tr,i]);p=m.predict(X);predreturn[h]=p
        returnout[str(h)]={k:{"mae":f(mean_absolute_error(Y[mask,i],p[mask])),"zero_mae":f(mean_absolute_error(Y[mask,i],np.zeros(mask.sum()))),"mean_mae":f(mean_absolute_error(Y[mask,i],np.full(mask.sum(),np.mean(Y[tr,i])))),"corr":corr(p[mask],Y[mask,i]),"mean_pred":f(np.mean(p[mask])),"mean_actual":f(np.mean(Y[mask,i]))} for k,mask in masks.items()}
    print("V52="+json.dumps(volout,separators=(",",":")),flush=True)
    print("V53="+json.dumps(riskout,separators=(",",":")),flush=True)
    print("V54="+json.dumps(returnout,separators=(",",":")),flush=True)
    # Fixed gross forecasts converted into expected return after cost.
    fee=.009;imp=.001;mult=(1-fee)*(1-imp)/((1+fee)*(1+imp))
    er=(1+predreturn[72])*mult-1;down=predrisk["72/down/0.05"];vol=predvol[72]
    # Compare return-only and risk-aware rules. Cutoffs from training only;
    # select on validation only, retain cash as explicit comparator.
    candidates=[];scores={}
    for nm,maxrisk,maxvol in [("return only",None,None),("downside filter",float(np.quantile(down[tr],.5)),None),("volatility filter",None,float(np.quantile(vol[tr],.5))),("combined",float(np.quantile(down[tr],.5)),float(np.quantile(vol[tr],.5)))]:
        for margin in [0.,.005]:
            eligible=np.ones(len(T),dtype=bool)
            if maxrisk is not None:eligible&=down<=maxrisk
            if maxvol is not None:eligible&=vol<=maxvol
            score=np.where(eligible,er,-1.)
            key=f"{nm}/{margin}";scores[key]=(score,margin)
            results={k:run_strategy(Y,T,A,score,margin,*windows[k]) for k in ["validation","test","rising90","recent90"]}
            candidates.append({"rule":key,"maxrisk":maxrisk,"maxvol":maxvol,"results":results})
    eligible=[c for c in candidates if c["results"]["validation"]["n"]>=12 and c["results"]["validation"]["ret"]>0]
    best=max(eligible,key=lambda c:c["results"]["validation"]["ret"]-.25*c["results"]["validation"]["dd"]) if eligible else None
    out={"candidates":candidates,"selected":best,"benchmarks":{k:{"cash":0,"hold":hold(rows,*windows[k],1),"half_hold":hold(rows,*windows[k],.5)} for k in ["validation","test","rising90","recent90"]}}
    if best:
        score,margin=scores[best["rule"]];ref=score>=margin;out["selected_sensitivity"]={}
        for k in ["validation","test"]:
            a,b=windows[k];random=[run_strategy(Y,T,A,score,margin,a,b,random=True,seed=i,reference=ref)["ret"] for i in range(200)]
            out["selected_sensitivity"][k]={"zero_cost":run_strategy(Y,T,A,score,margin,a,b,0,0),"lower_fee":run_strategy(Y,T,A,score,margin,a,b,.004,.001),"random_median":f(np.median(random)),"random_pct_beaten":f(np.mean(np.array(random)<best["results"][k]["ret"])*100)}
    print("V5_COMBINED="+json.dumps(out,separators=(",",":")),flush=True)
if __name__=="__main__":main()
