import pandas as pd,numpy as np
a=pd.read_pickle('episodes.pkl')
def filt(x):
 g=x.groupby('w')
 d=g.net.agg(['sum','size'])
 d['days']=g.day.nunique()
 d['ex']=d['sum']-x.groupby(['w','day']).net.sum().groupby(level=0).max()
 p=x[x.net>0].groupby('w').net;l=x[x.net<0].groupby('w').net
 d['pay']=p.mean()/-l.mean();d['pf']=p.sum()/-l.sum();d['win']=p.size()/d['size']
 active=d[(d.days>=6)&(d['size']>=35)]
 b=active[(active.ex>0)&(active.pay>=2)&(active.pf>=1.3)&(active.win>=.4)]
 print(len(d),len(active),len(b))
 return d,b
print(len(a),a.w.nunique())
_,b=filt(a[a.day<=10]);d,c=filt(a[a.day>10])
print(len(c.index.intersection(b.index)),(d.reindex(b.index)['sum']>0).sum(),d.reindex(b.index)['sum'].notna().sum())
print(pd.read_csv('codes',dtype={'w':'uint64'}).set_index('w').reindex(c.index.intersection(b.index)).code.value_counts())
pd.DataFrame({'w':sorted(c.index.intersection(b.index)),'code':['R%02d'%i for i in range(1,21)]}).to_csv('codes44',index=False)
