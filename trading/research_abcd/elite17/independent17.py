import pandas as pd,numpy as np
B=300000;D=B*288;end=1797120000000;start=end-73*D
idx=np.arange(start-D,end,B)
C=['BTC','ETH','SOL']
bars={};signals=[]
for coin in C:
 a=pd.concat([pd.read_csv(f+'/'+coin+'.csv.gz',names='t o h l c v usd n'.split()) for f in ['raw14','tail14','us13']]).set_index('t').sort_index().reindex(idx)
 assert a.n.notna().all()
 u=pd.read_csv('flow17/'+coin+'.csv.gz',names=['t','total','buy']).set_index('t').reindex(idx)
 cb=pd.read_csv('flow17/'+coin+'cb.csv.gz',names=['t','ref']).set_index('t').reindex(idx)
 print(coin,'missing',u.total.isna().sum(),cb.ref.isna().sum(),'dec',u.total.tail(3456).isna().sum(),cb.ref.tail(3456).isna().sum())
 assert np.isclose(u.total,a.usd).sum()>=u.total.count()*.99
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 bars[coin]=a
 c=a.c
 if coin=='BTC':btc=c
 drop=btc/btc.shift(12)<=.99
 low=a.l.shift().rolling(24,min_periods=22).min()
 wick=(c-a.l)/(a.h-a.l)
 surge=(a.usd>=2*a.usd.shift().rolling(24).median())&(a.usd>=10000)
 shock=(c/c.shift(12)<=.99)&surge&(c<a.o)
 sweep=(a.l<low*.999)&(c>low)&(wick>=.65)
 absorption=(u.buy<=.30*u.total)&surge&(wick>=.65)&(c/c.shift(12)<=.995)
 basis=cb.ref/c
 gap=basis/basis.shift().rolling(12).median()-1
 lead=(gap>=.0025)&(cb.ref/cb.ref.shift()>=1.0025)
 rules={'drop':drop&~drop.shift(fill_value=False),'sweep':sweep&drop,'exhaust':shock.shift(fill_value=False)&(c>a.h.shift()),'absorb':absorption,'lead':lead,'reclaim':sweep&surge&(c/c.shift(12)<.995)}
 for name,cond in rules.items():
  last=0
  for t in idx[cond.fillna(False)]:
   j=t+2*B
   if j<start or j>=end or j//D!=(j+48*B)//D or t-last<12*B:continue
   last=t
   signals.append([name,j,coin,a.usd.loc[t-5*B:t].sum()])
cols='rule entry coin volume'.split()
s=pd.DataFrame(signals,columns=cols).sort_values(['entry','volume','coin'],ascending=[True,False,True])
out=[]
for name,g in s.groupby('rule'):
 last=0
 for r in g.itertuples():
  j=r.entry;coin=r.coin
  if j<=last:continue
  a=bars[coin]
  p=a.o[j]
  if pd.isna(p):continue
  z=a.loc[j:(j//D+1)*D-1,['o','h','l']].dropna()
  for i,(o,h,l) in zip(z.index,z.values/p-1):
   if i>=j+48*B:ret=o;why='time';break
   if o>=.02:ret=.02;why='target';break
   if l<=-.005:ret=min(o,-.005);why='stop';break
   if h>=.02:ret=.02;why='target';break
  else:print("unresolved",coin,j);last=(j//D+1)*D-1;continue
  last=i
  out.append([name,pd.Timestamp(j,unit='ms'),coin,p,pd.Timestamp(i,unit='ms'),why,ret,600*(ret-.001*(1+ret/2)),600*(ret-.0025*(1+ret/2)),a.usd[j]])
x=pd.DataFrame(out,columns='rule entry coin price exit reason gross net stress entry_volume'.split())
x.to_csv('trades17.csv',index=False)
rows=[]
for name,g in x.groupby('rule'):
 for part,b in [('OctNov',g.entry.dt.month<12),('Dec',g.entry.dt.month==12),('week',g.entry>='2026-12-06'),('all',g.entry.notna())]:
  y=g[b];q=y.net;daily=q.groupby(y.entry.dt.date).sum()
  rows.append([name,part,len(q),len(daily),sum(q>0),q.sum(),y.stress.sum(),q.sum()-daily.max(),-q[q>0].mean()/q[q<0].mean() if (q<0).any() else None,(y.entry_volume<600).sum()])
d=pd.DataFrame(rows,columns='rule period n days wins net stress exbest payoff thin'.split())
d.round(4).to_csv('results17.csv',index=False)
print(d.round(2).to_string(index=False))
