import pandas as pd,numpy as np
x=pd.read_csv('ledger21.csv').query("method=='30m'")
def load(f):
 return pd.read_csv(f,names='t o h l c v usd n buy'.split()).set_index('t').query('n>0')
btc=load('flow21/BTC.csv.gz')
M=60000
rows=[]
for r in x.itertuples():
 a=btc if r.coin=='BTC' else load('daily24/'+str(r.entry)+'.csv.gz')
 pre=btc.loc[r.entry-65*M:r.entry-5*M-1]
 for offset,tgt in [(-4,2),(0,2),(1,2),(3,2),(0,1.5),(0,2.5),(0,'dynamic')]:
  j=r.entry+offset*M;day=j//86400000
  if j not in a.index or day!=(j+240*M)//86400000:continue
  g=((2.5 if pre.h.max()/pre.l.min()>=1.02 else 1.5) if tgt=='dynamic' else tgt)/100
  p=a.o[j];z=a.loc[j:j+245*M]
  for i,(o,h,l) in zip(z.index,z[['o','h','l']].values/p-1):
   if i>=j+240*M:ret=o;break
   if o>=g:ret=g;break
   if l<=-.005:ret=min(-.005,o);break
   if h>=g:ret=g;break
  else:continue
  rows.append([offset,str(tgt),r.entry,r.coin,600*(ret-.001*(1+ret/2)),600*(ret-.0025*(1+ret/2))])
y=pd.DataFrame(rows,columns='offset target entry coin net stress'.split())
print(y.groupby(['offset','target']).agg(n=('net','size'),net=('net','sum'),stress=('stress','sum'),payoff=('net',lambda q:-q[q>0].mean()/q[q<0].mean())))
y.to_csv('minute22.csv',index=False)
