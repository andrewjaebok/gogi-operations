import pandas as pd,numpy as np,glob
from scipy.spatial import cKDTree
m=pd.read_csv('minutes/market.csv.gz')
d=pd.read_csv('audit7.csv')
l=pd.concat([pd.read_csv(f) for f in glob.glob('l8/*.gz')])
M=60000;rows=[]
for asset in ['BTC','ETH']:
 a=m[m.coin==asset].set_index('t').sort_index()
 a=a.reindex(np.arange(a.index.min(),a.index.max()+M,M))
 f=pd.DataFrame({str(i):np.log(a.c/a.c.shift(i)) for i in [1,5,15,60]})
 f['vol']=f['1'].rolling(15).std()
 f=f.shift().dropna()
 dates=pd.to_datetime(f.index,unit='ms')
 f=f[(dates>='2026-05-01')&~((dates>='2026-08-15')&(dates<'2026-08-20'))]
 f=f/f.std()
 tree=cKDTree(f.to_numpy())
 for side in [-1,1]:
  times=np.sort(l[(l.coin==asset)&(l.side==('sell' if side==1 else 'buy'))].t.values)
  def count(t):return times.searchsorted(t)-times.searchsorted(t-M)
  for r in d[(d.asset==asset)&(d.side==side)].itertuples():
   t=r.first_ms
   if t//M*M not in f.index:continue
   dist,j=tree.query(f.loc[t//M*M].values,k=100)
   controls=[]
   for v,k in zip(dist,j):
    z=f.index[k]+t%M
    if z//86400000!=t//86400000 and v<=1:controls.append(z)
    if len(controls)==5:break
   if len(controls)==5:rows.append([t,asset,side,count(t)>0,(count(np.array(controls))>0).mean()])
g=pd.DataFrame(rows,columns='ms asset side prior60 control'.split())
g.to_csv('matches8.csv',index=False)
print(len(g),g.prior60.mean(),g.control.mean())
