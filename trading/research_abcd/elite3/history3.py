import pandas as pd,numpy as np,glob
from rebuild import codes
target=codes[codes.code.isin(['W04','W05','W27'])].code
def history(a):
 a=a.sort_values('t').copy()
 a['label']=np.select([a.waitadd.isna(),a.waitadd<1/60,a.waitadd<1,a.adverse.fillna(False).astype(bool)],['single','rapid','seconds','delayed adverse'],'delayed other')
 a['other']=False
 a['pair']=False
 a['interval']=a.t.diff()/1000
 for k,r in a.iterrows():
  other=a[(a.t<=r.t)&(a.finish>r.t)&(a.coin!=r.coin)]
  a.loc[k,'other']=len(other)>0
  a.loc[k,'pair']=(other.side!=r.side).any()
 return a
def describe(x):
 rows=[]
 for (period,code),a in x.groupby(['period','code']):
  a=history(a.reset_index(drop=True))
  print(period,code,'overlap',a.other.sum(),a.pair.sum(),'of',len(a),'top1 day',a.groupby('day').net.sum().max())
  for key,z in [('all',a),('long',a[a.side>0]),('short',a[a.side<0]),*a.groupby('label')]:
   rows.append([period,code,key,len(z),z.net.sum(),z.win.mean(),z.mins.median()*60,z.maker.mul(z.turn).sum()/z.turn.sum(),z.net.sum()/z.turn.sum()*10000,z.pair.mean(),z.staged.mean(),z.gain.mean()/z.loss.mean(),z.net.sum()-z.groupby('day').net.sum().max()])
 return pd.DataFrame(rows,columns='period wallet group n net wins seconds maker bp opposing staged payoff exbestday'.split())
if __name__=='__main__':
 x=pd.concat([pd.read_pickle(n+'.pkl') for n in ['before','nov']])
 x=x[x.w.isin(target.index)].copy();x['code']=x.w.map(target);x['period']='90d'
 y=describe(x);print(y.round(3).to_string(index=False));y.to_csv('history.csv',index=False)
