import pandas as pd,numpy as np,json,glob
M=60000;D=1440*M
w=pd.read_csv('trades12.csv').query("venue=='US' and code=='W05' and threshold==500 and delay==0").sort_values('entry')
h=pd.read_csv('minutes/market.csv.gz').query("coin=='BTC'").set_index("t")
liq=pd.concat([pd.read_csv(f) for f in glob.glob("r16658099436/liq*gz")+glob.glob("raw14/liq*gz")]).query("side=='sell' and coin=='BTC'").groupby('t').usd.sum().sort_index()
rows=[];ends={};features=[]
for r in w.itertuples():
 b=pd.DataFrame(json.load(open('us12/'+str(r.first_ms)+'.json'))).set_index(0)
 b=b[b[8]>0][[1,2,3,4,7]].astype(float)
 b.columns=['o','h','l','c','usd']
 j=r.entry
 z=h.loc[j-60*M:j-M]
 features.append([r.month==6,r.ret>.001,100*(z.h.max()/z.l.min()-1),100*(z.c.iloc[-1]/z.c.iloc[-6]-1),z.v.sum(),liq.loc[j-60*M:j-1].sum()])
 for mode in ['base','green','break','volume','btc','liq']:
  for t in range(j,j+6*M,M):
   k=t-M
   if t<=ends.get(mode,0) or t not in b.index or t//D!=(t+240*M)//D:continue
   if mode=='base' and t!=j:break
   if mode in ['green','break','volume']:
    if k not in b.index:continue
    if mode=='break':
     if k-M not in b.index or b.c[k]<=b.h[k-M]:continue
    elif b.c[k]<=b.o[k]:continue
    if mode=='volume' and b.usd[k]<=b.usd.loc[k-5*M:k-M].mean():continue
   if mode=='btc' and h.c[k]<=h.c[k-5*M]:continue
   if mode=='liq' and liq.loc[t-5*M:t-1].sum()>=liq.loc[t-10*M:t-5*M-1].sum():continue
   for i,(o,hi,lo) in zip(b.loc[t:].index,b.loc[t:,['o','h','l']].values/b.o[t]-1):
    if i>=t+240*M:ret=o;break
    if o>=.02:ret=.02;break
    if lo<=-.005:ret=min(-.005,o);break
    if hi>=.02:ret=.02;break
   else:raise ValueError
   if mode=='base':assert abs(ret-r.ret)<1e-7
   ends[mode]=i
   rows.append([mode,r.month,t,ret])
   break
x=pd.DataFrame(rows,columns=['rule','month','entry','ret'])
def summary(x):
 q=600*(x.ret-.001*(1+x.ret/2))
 return [len(q),sum(q>0),q.sum(),-q[q>0].mean()/q[q<0].mean(),q[x.month!=6].sum(),q[x.month>=9].sum(),q.sum()-q.groupby(x.entry//D).sum().max()]
for name,g in x.groupby('rule'):print(name,np.round(summary(g),3))
x.to_csv('confirm16.csv',index=False)
a=pd.DataFrame(features,columns='June win range60 ret5 volume sell'.split())
for c in ['June','win']:print(a.groupby(c).median())
y=pd.read_csv('tailtrades14.csv').query('entry>=1796515200000').assign(month=12)
for name,g in y.groupby('model'):print(name,np.round(summary(g),3))
