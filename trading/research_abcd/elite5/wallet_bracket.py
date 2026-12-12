import pandas as pd,numpy as np
m=pd.read_csv('minutes/market.csv.gz')
e=pd.read_csv('late_events.csv').query('threshold==1000000 and lag==1')
rows=[]
for asset,a in m.groupby('coin'):
 a=a.set_index('t').sort_index()
 end=0
 for r in e[e.asset==asset].sort_values('event_ms').itertuples():
  t=r.event_ms//60000*60000+120000
  reason='timeout';ret=np.nan
  if t<=end:reason='overlap'
  elif t//86400000!=(t+7200000)//86400000:reason='day'
  else:
   end=t+7200000
   v=a.reindex(range(t,end+1,60000))[['o','h','l']].to_numpy()
   v=v/v[0,0]-1
   for i,(o,h,l) in enumerate(v[:-1]):
    if not np.isfinite(o+h+l):reason='missing';break
    if o>=.019 or l<=-.005 or h>=.019:
     end=t+i*60000
     if o<.019 and l<=-.005:reason='stop';ret=min(o,-.005)
     else:reason='target';ret=.019
     break
   else:
    ret=v[-1,0]
    if not np.isfinite(ret):reason='missing'
  rows.append([r.block,r.day,asset,t,reason,ret])
d=pd.DataFrame(rows,columns='block day asset scheduled_ms reason gross_ret'.split())
d.to_csv('wallet_bracket.csv',index=False)
print(pd.crosstab(d.block,d.reason))
for b,g in d.groupby('block'):
 for cost in [.001,.0025]:
  q=600*(g.gross_ret.dropna()-cost)
  print(b,cost,len(q),sum(q>0),q.sum(),-q[q>0].mean()/q[q<0].mean(),q.min())
