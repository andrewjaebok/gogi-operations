import pandas as pd,numpy as np,glob
files=sorted(glob.glob('prior/*.gz')+glob.glob('evidence/f2026-11*.gz'))
h=pd.read_csv('minutes/market.csv.gz')
b={c:x.set_index('t') for c,x in h.groupby('coin') if c in ['BTC','ETH']}
p=b['BTC'].c
m=60000;day=1440*m
codes=pd.read_csv('codes',dtype={'w':'uint64'}).set_index('w').code
out=[];seen=set()
for f in files:
 a=pd.read_csv(f,dtype={'w':'uint64','order_id':'uint64'},usecols='w coin t p q s sign_ order_id'.split())
 seen.update(a.w.unique())
 a=a[a.coin.isin(b)].sort_values(['t','order_id'],kind='stable')
 for (w,c),g in a.groupby(['w','coin']):
  if w not in codes.index:continue
  j=g.t//m*m-m
  valid=(g.s==0)&(g.sign_==1)&(j.map(p)<=.99*(j-60*m).map(p))
  if not valid.any():continue
  k=g.s.eq(0).cumsum()
  buys=g[(g.sign_==1)&k.isin(k[valid])]
  hits=buys[(buys.p*buys.q).groupby(k).cumsum()>=500000]
  for t in hits.groupby(k).t.min():
   e=(t//m+2)*m
   if e//day!=(e+240*m)//day:continue
   z=b[c].loc[e:e+240*m]
   if len(z)!=241:continue
   for end,(o,hi,lo) in zip(z.index,z[['o','h','l']].values/z.o.iloc[0]-1):
    if end==e+240*m:r=o;break
    if o>=.02:r=.02;break
    if lo<=-.005:r=min(-.005,o);break
    if hi>=.02:r=.02;break
   out.append([codes[w],c,e,end,600*(r-.001*(1+r/2))])
x=pd.DataFrame(out,columns='wallet coin entry exit net'.split()).sort_values('entry')
print(len(files),len(seen.intersection(codes.index)),len(x))
rows=[]
for w,g in x.groupby('wallet'):
 end=0
 for r in g.itertuples():
  if r.entry>end:rows.append(r);end=r.exit
y=pd.DataFrame(rows)
y.to_csv('peers16.csv',index=False)
print(y.groupby('wallet').net.agg(['size','sum',lambda q:(q>0).mean()]))
