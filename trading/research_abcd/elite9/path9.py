import pandas as pd,numpy as np,glob
x=pd.read_csv('events9.csv.gz').query('eligible').copy()
results=[]
for f in sorted(glob.glob('raw9/sec*.gz')):
 for coin,v in pd.read_csv(f).groupby('coin'):
  a=x[(x.coin==coin)&(x.day==v.sec.iloc[0]//86400)].copy()
  t=a.t.to_numpy()//1000
  z=v.set_index('sec').lastpx.sort_index()
  def get(ts):return z.reindex(ts,method='ffill',tolerance=3).values
  before=get(t-1)
  for n in [1,3,5,10,60]:a['pre'+str(n)]=a.direction*1e4*(get(t-1-n)/before-1)
  for n in [1,3,5,10,30,60]:a['post'+str(n)]=a.direction*1e4*(get(t+n)/before-1)
  results.append(a)
g=pd.concat(results)
cols=[k for k in g if k.startswith('pre') or k.startswith('post')]
print(g.groupby('target')[cols].median().T.round(2))
print(g.groupby('target').size())
print(g.groupby('target')[cols].count().T)
print(g.groupby(pd.cut(g.pre10,[-np.inf,0,5,10,20,np.inf]),observed=True).target.agg(['size','sum','mean']))
g[['coin','t','direction','target','lag']+cols].to_csv('paths9.csv',index=False)
