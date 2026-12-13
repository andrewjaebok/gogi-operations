import pandas as pd,numpy as np,glob
l=pd.concat([pd.read_csv(f) for f in glob.glob('l8/*.gz')])
d=pd.read_csv('clock8.csv')
ts=pd.to_datetime(l.t,unit='ms')
l=l[(ts>='2026-05-01')&~((ts>='2026-08-15')&(ts<'2026-08-20'))]
rows=[];hits=[]
for (coin,side),g in d.groupby(['coin','side']):
 for same in [True,False]:
  b=l[(l.coin==coin)&((l.side==('sell' if side==1 else 'buy'))==same)].sort_values('t')
  a=b.t.to_numpy()
  j=a.searchsorted(g.ms)-1
  for t,i in zip(g.ms,j):
   rows.append([t,same,t-a[i] if i>=0 else np.nan])
  if same:
   starts=np.sort(g.ms.to_numpy())
   for v in b.itertuples():
    j=starts.searchsorted(v.t,side='right')
    hits.append([v.t,coin,side,v.usd,starts[j]-v.t if j<len(starts) else np.nan])
x=pd.DataFrame(rows,columns='ms same delay_ms'.split())
x.to_csv('timing8.csv',index=False)
for t in [1000,3500,5000,60000]:print(t,x.delay_ms.le(t).groupby(x.same).sum().tolist())
z=pd.DataFrame(hits,columns='ms coin side usd delay'.split())
print(z.groupby(pd.cut(z.usd,[0,1e4,1e5,1e6,np.inf])).delay.agg(['size',lambda v:sum(v<=5000)]))
print(len(z),sum(z.delay<=5000),sum(z.delay<=60000))
