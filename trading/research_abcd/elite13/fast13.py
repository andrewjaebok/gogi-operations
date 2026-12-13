import pandas as pd,numpy as np,glob
w=pd.concat([pd.read_csv(f+'counts12.csv') for f in ['early','main','peer']]).sort_values('t')
M=60000;D=1440*M
signals=[];markets={}
for c in ['BTC','ETH']:
 a=pd.concat([pd.read_csv(f,names='t o h l c v n'.split()) for f in glob.glob('check/2026*'+c+'.csv')])
 markets[c]=a.set_index(a.t*1000).sort_index()[['o','h','l']]
 g=w[w.asset==c]
 for code,other in [('W05','W14'),('W14','W05')]:
  t=g[g.code==code].t.values;u=g[g.code==other].t.values
  for v in t[t-np.r_[-10**14,u][u.searchsorted(t,side='right')]<=5*M]:signals.append((v,c))
out=[]
for delay in [0,1,2]:
 end=0;last={}
 for t,c in sorted(signals):
  if t-last.get(c,0)<60*M:continue
  last[c]=t;j=(t//M+2+delay)*M
  if j<=end or t//D!=(j+240*M)//D or j not in markets[c].index or t//D==pd.Timestamp('2026-08-31').value//1000000//D:continue
  a=markets[c].loc[j:j+245*M]
  for stamp,(o,h,l) in zip(a.index,a.to_numpy()/a.o.iloc[0]-1):
   if stamp>=j+240*M:ret=o;break
   if o>=.02:ret=.02;break
   if l<=-.005:ret=min(o,-.005);break
   if h>=.02:ret=.02;break
  else:continue
  end=stamp;out.append([delay,t,c,ret,600*(ret-.001*(1+ret/2))])
d=pd.DataFrame(out,columns='delay t coin ret net'.split())
print(d.groupby('delay').net.agg(['size','sum',lambda q:q.gt(0).mean(),lambda q:-q[q>0].mean()/q[q<0].mean()]))
d.to_csv('fast13.csv',index=False)
