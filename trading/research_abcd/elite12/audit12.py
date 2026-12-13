import pandas as pd,numpy as np,json
d=pd.read_csv('trades12.csv').query('venue=="US" and delay==0 and code=="W05"').copy()
d['net']=600*(d.ret-.001*(1+d.ret/2))
base=set(d[d.threshold==1000].first_ms)
rows=[]
for size,g in d.groupby('threshold'):
 days=g.net.groupby(g.entry//86400000).sum().values
 low,high=np.percentile(np.random.default_rng(12).choice(days,(20000,len(days))).sum(axis=1),[2.5,97.5])
 m=g[~g.first_ms.isin(base)]
 p=g[g.month>=5]
 thin=[]
 for r in g.itertuples():
  b=pd.DataFrame(json.load(open('us12/'+str(r.first_ms)+'.json'))).set_index(0)
  thin.append(float(b.loc[r.entry,7])<600)
 rows.append([size,len(g),len(days),g.net.sum(),low,high,len(m),m.net.sum(),g[g.asset=='BTC'].net.sum(),sum(thin),p[p.month==6].net.sum(),p[~p.first_ms.isin(base)].net.sum()])
z=pd.DataFrame(rows,columns='size n days net low high new_count added_net BTC_net thin June_net added_May_Nov'.split())
print(z.round(2).to_string(index=False));z.to_csv('audit12.csv',index=False)
