import pandas as pd,numpy as np
x=pd.read_csv('breakdown.csv');l=pd.read_csv('ledger4.csv')
rows=[]
for r in x[x.big & x.period.eq('base')].itertuples():
 a=l[(l.id==r.id)&(l.action=='entry')]
 v=(a.price*a['size']).cumsum()
 first=a.iloc[0];cross=a[v>=1e6].iloc[0]
 p=pd.read_csv('iv/p'+r.date+'.csv.gz')
 p=p[p.coin==r.symbol].sort_values('sec')
 def mark(t):
  q=p[(p.sec*1000>=t)&(p.sec*1000<t+5000)]
  return q.mid.iloc[0] if len(q) else np.nan
 b=mark(cross.time_ms+1000);end=mark(cross.time_ms+660000)
 rows.append([r.id,r.date,r.symbol,r.net,r.entry,v.iloc[0],v[a.time_ms==r.start].max(),(cross.time_ms-r.start)/1000,(cross.price/r.first-1)*100,r.first660-.25,250*(end/b-1-.001),r.scaled10,r.hold])
d=pd.DataFrame(rows,columns='id date asset net total initial first_ms seconds move_pct initial11 after1M11 normalized hold'.split())
d.round(5).to_csv('large_positions.csv',index=False)
print(d.describe().T.round(3).to_string())
print(d[['initial11','after1M11','normalized']].sum(),d[['initial11','after1M11','normalized']].gt(0).sum())
print(d.seconds.to_list())
