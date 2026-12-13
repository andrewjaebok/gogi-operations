import pandas as pd,numpy as np,glob
s=pd.concat([pd.read_csv(f) for f in ['K13.csv','US13.csv'] if glob.glob(f)])
w=pd.read_csv('trades12.csv').query("venue=='US' and delay==0 and code=='W05' and threshold in [500,1000]")
D=86400000
off=set(w.entry//D)
out=[]
for (venue,rule),a in s.groupby(['venue','rule']):
 for period,g in [('all',a),('H1',a[a.entry<1782864000000]),('Q3',a[a.entry>=1782864000000])]:
  if not len(g):continue
  for bp in [0,4,10,25]:
   q=600*(g.ret-bp/1e4*(1+g.ret/2))
   d=q.groupby(g.entry//D).sum()
   ext=d[~d.index.isin(off)]
   out.append([venue,rule,period,bp,len(g),len(d),sum(q>0),q.sum(),q.mean(),q.gt(0).mean(),-q[q>0].mean()/q[q<0].mean(),-q[q>0].sum()/q[q<0].sum() if min(q)<0 else np.nan,q.sum()-d.max(),q.min(),sum(q< -5),len(ext),sum(ext>0),ext.sum(),sum(g.prior_usd<30000)])
z=pd.DataFrame(out,columns='venue rule period bp n days wins net mean win payoff PF exbest worst over5 extra_days positive_days extra_net thin'.split())
z.round(6).to_csv('results13.csv',index=False)
print(z.query('period=="all" and bp in [0,10]')[['venue','rule','bp','n','net','win','payoff','PF','extra_net']].round(3).to_string(index=False))
