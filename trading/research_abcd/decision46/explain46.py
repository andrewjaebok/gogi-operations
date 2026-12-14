import pandas as pd,numpy as np
x=pd.read_csv('frequency45.csv')
x['month']=x.date.str[:7]
x['order']=x.groupby('date').cumcount()+1
x['mins']=(x.exit-x.entry)/60000
x['reason']=np.select([x.mins>=240,x.gross<=-.004999,x.gross>=.019999],['time','stop','target'],'other')
x['won']=x.net>0
x['fees']=x.free-x.net
x['week']=(x.date.str[-2:].astype(int)-1)//7+1
x['hour']=x.entry//3600000%24//6*6
n=x[x.month=='2026-11'].copy()
for tag in ['src','asset','reason','order','week','hour','date']:
 print(n.groupby(tag).agg({'won':['size','sum'],'free':'sum','net':'sum','mins':'median'}).round(2).to_string())
print(n.groupby('src').reason.value_counts().unstack())
print(n.groupby('won').net.agg(['mean','sum']))
print(x.groupby(['month','src']).net.agg(['sum','size']))
print(n.groupby(['src','asset']).net.sum().unstack().round(2))
print(n.groupby('reason').mins.value_counts().head(10))
rows=[]
for label,z in [('five',x),('three',x[x.order<=3]),('two',x[x.order<=2]),('twoLoss',x[((~x.won).groupby(x.date).cumsum()-(~x.won).astype(int))<2]),('late',x[x.order>=4])]:
 for month,y in list(z.groupby('month'))+[('total',z),('other',z[z.month!='2026-11']),('week',z[z.date>='2026-12-07'])]:
  v=y.net;d=y.groupby('date').net;w=v[v>0];l=-v[v<0]
  rows.append([label,month,len(v),d.ngroups,(d.size()>=2).sum(),len(w),len(w)/len(v),w.mean()/l.mean(),w.sum()/l.sum(),v.sum(),y.stress.sum(),v.sum()-d.sum().max()])
r=pd.DataFrame(rows,columns='rule period trades days multi wins win payoff pf net stress exbest'.split());r.round(6).to_csv('caps46.csv',index=False)
print(r.round(3).to_string(index=False))
n.round(8).to_csv('november46.csv',index=False)
