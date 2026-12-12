import pandas as pd,numpy as np,glob
x=pd.read_pickle('event3.pkl')
x=x[x.code=='W05'].copy()
b=pd.concat([pd.read_csv(f) for f in glob.glob('evidence/b*.csv.gz')]).sort_values('t')
for i,a in x.iterrows():
 z=b[b.coin==a.coin]
 for j in [1,5,10]:
  tm=a.t+j*60000
  k=z.t.searchsorted(tm)
  if k<len(z) and z.t.iloc[k]-tm<60000:
   x.loc[i,'bp'+str(j)]=a.side*((z.bid if a.side==1 else z.ask).iloc[k]/a.price-1)*1e4
x=x.dropna(subset=['bp1','bp5','bp10'])
x['adaptive']=np.where(x.bp5>0,(x.bp5+x.bp10)/2,x.bp10)
rows=[]
for period,z in x.groupby('period'):
 for k in ['bp1','bp5','bp10','adaptive']:
  v=z[k]-10
  rows.append([period,k,len(v),v.mean()+10,v.mean(),v.median(),(v>0).mean(),-v[v>0].mean()/v[v<0].mean()])
d=pd.DataFrame(rows,columns='period exit n gross net median win payoff'.split())
print(d.round(3));d.round(6).to_csv('exitcheck.csv',index=False)
