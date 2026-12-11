"""Chronological, purged predictive models for V6.5. No trading connectivity."""
import numpy as np
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score,brier_score_loss
def fit_predict(X,y,adverse,T,eligible,cutoff,purge,adverse_cut):
    # All labels mature before the evaluation window. Calibration is chronological
    # and separately purged; overlapping candidate labels are not independent trades.
    ix=np.flatnonzero(eligible&(T+purge<cutoff)&np.isfinite(y)&np.isfinite(adverse))
    shape=len(T);p=np.full(shape,np.nan);net=p.copy();risk=p.copy()
    if len(ix)<150:return p,net,risk,{"n":len(ix),"status":"insufficient"}
    split=T[ix[int(.8*len(ix))]]
    tr=ix[T[ix]+purge<split];cal=ix[T[ix]>=split]
    if len(tr)<80:return p,net,risk,{"n":len(ix),"status":"insufficient_after_purge"}
    def classify(target):
        yy=target[tr].astype(int)
        if len(np.unique(yy))<2:return np.full(shape,yy.mean())
        m=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000)).fit(X[tr],yy)
        pred=m.predict_proba(X)[:,1]
        if len(cal)>=30 and len(np.unique(target[cal]))==2:
            z=np.log(np.clip(pred,1e-6,1-1e-6)/np.clip(1-pred,1e-6,1))
            calibrator=LogisticRegression(C=.1,max_iter=1000).fit(z[cal,None],target[cal].astype(int))
            pred=calibrator.predict_proba(z[:,None])[:,1]
        return pred
    p=classify(y>0);risk=classify(adverse>=adverse_cut)
    net=make_pipeline(StandardScaler(),Ridge(alpha=300)).fit(X[tr],y[tr]).predict(X)
    return p,net,risk,{"n":len(ix),"fit":len(tr),"calibration":len(cal),"train_win":float(np.mean(y[tr]>0)),"train_mean":float(np.mean(y[tr]))}
def evaluate(p,net,risk,y,adverse,mask,adverse_cut):
    ids=np.flatnonzero(mask&np.isfinite(p)&np.isfinite(net)&np.isfinite(risk)&np.isfinite(y))
    if not len(ids):return {"n":0}
    a=p[ids];b=y[ids]>0;c=risk[ids];d=adverse[ids]>=adverse_cut
    def auc(x,z):return float(roc_auc_score(z,x)) if len(np.unique(z))==2 else None
    bins=[]
    for lo,hi in zip([0,.4,.5,.6,.7,.8],[.4,.5,.6,.7,.8,1.00001]):
        m=(a>=lo)&(a<hi)
        if np.any(m):bins.append({"lo":lo,"hi":hi,"n":int(m.sum()),"pred":float(a[m].mean()),"actual":float(b[m].mean()),"mean_net":float(y[ids][m].mean())})
    return {"n":len(ids),"win_rate":float(b.mean()),"auc":auc(a,b),"brier":float(brier_score_loss(b,a)),"constant_brier":float(np.mean((b-b.mean())**2)),"risk_auc":auc(c,d),"risk_brier":float(brier_score_loss(d,c)),"net_mae":float(np.mean(abs(net[ids]-y[ids]))),"zero_mae":float(np.mean(abs(y[ids]))),"bins":bins}
