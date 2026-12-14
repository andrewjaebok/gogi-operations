from study36 import bars,idx,B,D,ts,pd,np,valid
import glob
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
def load(folder):
 return pd.concat([pd.read_pickle(f) for f in sorted(glob.glob(folder+'/*.pkl'))],ignore_index=True)
def features():
 market=bars['BTC'].c
 arr=[]
 for k in ['BTC','ETH','SOL']:
  a=bars[k];c=a.c
  v=a.usd.rolling(6).sum()
  f=pd.DataFrame(dict(btc60=market/market.shift(12)-1,ret15=c/c.shift(3)-1,ret60=c/c.shift(12)-1,trend=c/c.shift(48)-1,
    bounce=c/a.l.rolling(12,min_periods=10).min()-1,range60=a.h.rolling(12,min_periods=10).max()/a.l.rolling(12,min_periods=10).min()-1,
    flow15=2*a.buy.rolling(3).sum()/a.usd.rolling(3).sum()-1,
    volume=np.log(v.clip(lower=1)/v.shift(6).rolling(288,min_periods=50).median().clip(lower=1)),
    breadth=sum((bars[j].c>bars[j].c.shift()).astype(int) for j in ['BTC','ETH','SOL'])),index=idx)
  cols=list(f)
  f['coin']=k;f['t']=idx+B;f['liq']=v;f['close']=c
  arr.append(f[(v>=30000)&valid].dropna())
 return pd.concat(arr,ignore_index=True),cols
if __name__=='__main__':
 x=load('parts44');x['wallet']=np.where(x.wallet.isin(['R04','R08']),'W05','W14');f,cols=features()
 train=(f.t>=ts('2026-05-18'))&(f.t<ts('2026-10-01'))
 test=(f.t>=ts('2026-10-01'))&(f.t<ts('2026-11-18'))
 X=f[cols];lo=X[train].quantile(.005);hi=X[train].quantile(.995)
 X=X.clip(lo,hi,axis=1);z=(X-X[train].mean())/X[train].std()
 out=[]
 for w in ['W05','W14']:
  q=x[(x.wallet==w)&(x.side==1)]
  y=pd.MultiIndex.from_frame(f[['coin','t']]).isin(pd.MultiIndex.from_arrays([q.coin,q.t//B*B]))
  model=LogisticRegression(class_weight='balanced',C=.1,max_iter=500).fit(z[train],y[train])
  pred=model.decision_function(z)
  f[w]=(pred-pred[train].mean())/pred[train].std()
  print(w,y[train].sum(),y[test].sum(),roc_auc_score(y[test],pred[test]))
  for mask,name in [(train,'train'),(test,'check')]:
   for label,m in [('starts',mask&y),('reference',mask)]:
    out.append(dict(wallet=w,period=name,kind=label,n=m.sum(),**f.loc[m,cols].median().to_dict()))
 pd.DataFrame(out).to_csv('conditionsR44.csv',index=False)
 f['score']=(f.W05+f.W14)/2
 f.to_pickle('statesR44.pkl')
 print(pd.DataFrame(out).round(5).to_string(index=False))
