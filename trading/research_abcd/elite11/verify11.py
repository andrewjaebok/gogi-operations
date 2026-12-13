import pandas as pd,numpy as np,glob,json,os
w=pd.read_csv('audit7.csv').query('side==1 and cross_ms==cross_ms').sort_values('cross_ms')
h=pd.read_csv('minutes/market.csv.gz')
H={c:v.set_index('t') for c,v in h.groupby('coin')}
K={}
for c in ['BTC','ETH']:
 a=pd.concat([pd.read_csv(f,names='t o h l c v n'.split()) for f in glob.glob('check/2026*'+c+'.csv')])
 K[c]=a.set_index(a.t*1000)
M=60000
rows=[]
for venue in ['Kraken','HL','US']:
 for delay in [0,1,2]:
  for deep in [False,True]:
   end=0
   for r in w.itertuples():
    t=int(r.cross_ms)
    if deep and r.BTC60> -1:continue
    j=(t//M+2+delay)*M
    if j<=end or (j+240*M)//86400000!=t//86400000:continue
    if venue=='US':
     path=glob.glob('us11/'+str(t)+'.json')
     if not path:continue
     a=pd.DataFrame(json.load(open(path[0])))
     if len(a)==0:continue
     a=a.set_index(0)[[1,2,3,5,8]].astype(float)
     a.columns=['o','h','l','v','n']
     a=a[a.n>0]
    else:a=(H if venue=='HL' else K)[r.asset]
    if j not in a.index:continue
    p=a.loc[j,'o'];b=a.loc[j:j+245*M,['o','h','l']].sort_index()/p-1
    for stamp,(o,high,low) in zip(b.index,b.to_numpy()):
     if stamp>=j+240*M:ret=o;reason='time';break
     if o>=.02:ret=.02;reason='target';break
     if low<=-.005:ret=min(o,-.005);reason='stop';break
     if high>=.02:ret=.02;reason='target';break
    else:continue
    end=stamp
    rows.append([venue,delay,deep,t,r.asset,j,stamp,p,ret,reason])
d=pd.DataFrame(rows,columns='venue delay deep signal asset entry exit price ret reason'.split())
d.to_csv('trades11.csv',index=False)
stats=[]
for key,g in d.groupby(['venue','delay','deep']):
 for period,a in [('all',g),('toSep',g[g.signal<1790812800000]),('OctNov',g[g.signal>=1790812800000])]:
  if len(a)==0:continue
  for bp in [4,10,12,15,25,80,160]:
   f=bp/1e4
   q=min(600,5/(.005+f*1.003))*(a.ret-f*(1+a.ret/2))
   stats.append([*key,period,bp,len(a),q.sum(),q.gt(0).mean(),-q[q>0].mean()/q[q<0].mean(),-q[q>0].sum()/q[q<0].sum() if min(q)<0 else np.nan,q.sum()-q.groupby(a.entry//86400000).sum().max(),q.min()])
s=pd.DataFrame(stats,columns='venue delay deep period bp n net win payoff PF exbest worst'.split())
s.round(6).to_csv('verify11.csv',index=False)
print(s.query('bp==10 and (period=="all" or delay==0 and period=="OctNov")').round(3).to_string(index=False))
