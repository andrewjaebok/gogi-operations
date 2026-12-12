# After running top_percentile.py in parent directory
import pandas as pd
t=pd.read_pickle('episodes.pkl')
def eligible(z):
 a=z.groupby('w').agg(n=('net','size'),net=('net','sum'),days=('day','nunique'),mins=('min','median'))
 a=a[(a.n>=10)&(a.days>=3)]
 return a.nlargest(len(a)//100,'net')
a=eligible(t[t.day<=10])
b=eligible(t[t.day>10])
both=a[a.index.isin(b.index)]
fast=a[a.mins<5]
ids=both.index.union(fast.index,sort=False)
assert len(ids)==31
pd.DataFrame({'code':['W%02d'%(i+1) for i in range(31)],'repeat':ids.isin(both.index),'fast':ids.isin(fast.index)},index=ids).to_csv('codes')
