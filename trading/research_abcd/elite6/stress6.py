import numpy as np,pandas as pd
m=pd.read_csv('minutes/market.csv.gz')
d=pd.read_csv('trades6.csv').query('venue=="HL" and entry=="pause" and style=="early"').sort_values('start')
M=60000
frames={}
for coin,g in m.groupby('coin'):
 if coin=='LTC':continue
 a=g.set_index('t').sort_index()
 a=a.reindex(np.arange(a.index.min(),a.index.max()+M,M))
 for z in [5,15,60]:a[str(z)]=a.c.pct_change(z,fill_method=None).shift(1)
 a['vol']=a.c.pct_change(fill_method=None).rolling(15).std().shift(1)
 frames[coin]=a
def test(a,j,lag):
 v=a.loc[j:j+120*M,['o','h','l','c']].to_numpy()
 if len(v)!=121 or not np.isfinite(v).all() or j//86400000!=(j+120*M)//86400000:return None
 v=v/v[0,0]-1
 for i,(o,h,l,c) in enumerate(v):
  if i==120:return o,i
  if o>=.019:return .019,i
  if o<=-.005:return o,i
  if i==15+lag and v[14,3]<0:return o,i
  if l<=-.005:return -.005,i
  if h>=.019:return .019,i
rows=[]
for delay,lag in [(0,0),(0,1),(1,0),(1,1),(2,1)]:
 end=0
 for r in d.itertuples():
  j=r.start+delay*M
  if j<=end:continue
  a=frames[r.asset]
  res=test(a,j,lag)
  if res is None:continue
  ret,i=res;end=j+i*M
  rows.append([delay,lag,r.day,r.asset,r.event,j,ret])
  if delay==lag==0:assert r.use and abs(ret-r.gross)<1e-9
x=pd.DataFrame(rows,columns='delay lag day asset event start ret'.split())
x.to_csv('stress6.csv',index=False)
for key,g in x.groupby(['delay','lag']):
 for cost in [.001,.0025]:
  q=600*(g.ret-cost)
  print(key,cost,len(q),q.sum(),-q[q>0].mean()/q[q<0].mean(),q.sum()-q.groupby(g.day).sum().max())
# Prior 90 days, same asset, all minutes. One comparison per day.
events=pd.read_csv("features6.csv").event.to_numpy()
rows=[]
for r in d[d.use].itertuples():
 a=frames[r.asset];j=r.start
 cols=['5','15','60','vol']
 b=a.loc[max(1777593600000,j-90*86400000):j//86400000*86400000-1,cols].dropna()
 b=b[(b.index%86400000<1320*M)&((b.index<pd.Timestamp('2026-08-15',tz='UTC').timestamp()*1000)|(b.index>=pd.Timestamp('2026-08-20',tz='UTC').timestamp()*1000))]
 for ev in events:b=b[abs(b.index-ev)>120*M] if j-92*86400000<ev<j else b
 delta=(b-a.loc[j,cols].astype(float))/b.std()
 score=(delta**2).sum(axis=1)
 score=score[delta.abs().max(axis=1)<=1]
 best=score.groupby(score.index//86400000).idxmin()
 for k in score.loc[best].nsmallest(5).index:
  res=test(a,k,0)
  if res:rows.append([r.event,r.asset,k,score[k],600*(r.gross-.001),600*(res[0]-.001)])
z=pd.DataFrame(rows,columns='event asset comparison distance actual control'.split())
z.to_csv('matched6.csv',index=False)
print(z.groupby('event')[['actual','control']].mean().describe())
