import pandas as pd,numpy as np
e=pd.read_pickle('event3.pkl')
s=pd.read_csv('sim3.csv')
a=pd.read_csv('audit3.csv')
a['period']=a.date.str[5:7]
print(a.groupby(['period','code'])[['allfills','allnet','complete','pnl']].sum())
v=pd.read_csv('wallet3.csv')
print(v[v.group=='all'].round(3).to_string(index=False))
s['period']=s.date.str[5:7]
s['adapt']=np.where(s.half>0,(s.half+s.full)/2,s.full)
rows=[]
for (period,kind,rule),z in s.groupby(['period','kind','rule']):
 for coin,b in [('all',z)]+(list(z.groupby('coin')) if kind=='passive' else []):
  u=b[b.filled].dropna(subset=['full','half'])
  for method in ['full','adapt']:
   m=u[method]-10
   rows.append([period,kind,rule,coin,method,len(b),sum(b.touch),sum(b.filled),len(u),m.mean()+10,m.mean(),m.mean()-15,(m>0).mean(),-m[m>0].mean()/m[m<0].mean(),(m.groupby(u.date).mean()>0).sum(),m.sum()/len(b)])
r=pd.DataFrame(rows,columns='period kind rule coin exit attempts touches filled usable gross net stress wins payoff positiveDays perAttempt'.split())
r.round(5).to_csv('outcomes.csv',index=False)
print(r[r.coin=='all'].round(3).to_string(index=False))
stats=[]
for (period,code),x in e.groupby(['period','code']):
 x=x.copy()
 x['aligned']=(x.pre*x.side>0).where(x.pre.notna()&x.pre.ne(0))
 x['prior5']=x.mark0-x['mark-5']
 x['late1']=x.mark3-x.mark1
 x['late3']=x.mark5-x.mark3
 x['lagged']=x.mark1-x.mark0
 x['after']=x.mark3-x.mark0
 x['sameflow']=(x.flow>0).where(x.flow.notna())
 x['topdecile']=(x.moveRank>.9).where(x.moveRank.notna())
 x['voldecile']=(x.volRank>.9).where(x.volRank.notna())
 for field in ['aligned','moveRank','volRank','topdecile','voldecile','prior5','flow','sameflow','mark0','mark1','mark3','mark5','late1','late3','lagged','after','age','bookbp','imb','same','refill']:
  t=x[field].dropna().astype(float)
  stats.append([period,code,field,len(t),t.mean(),t.median(),(t>0).mean()])
z=pd.DataFrame(stats,columns='period code metric n mean median sharePositive'.split())
z.round(6).to_csv('context3.csv',index=False)
print(z.pivot(index='metric',columns=['period','code'],values='mean').round(3))
print(z[z.code.eq('W27')&z.period.eq('Nov')].round(3).to_string(index=False))
