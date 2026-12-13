import pandas as pd,numpy as np,json
d=pd.read_csv('trades12.csv').query('venue=="US" and delay==0 and code=="W05"')
rows=[]
for r in d.itertuples():
 b=pd.DataFrame(json.load(open('us12/'+str(r.first_ms)+'.json'))).set_index(0)
 now=float(b.loc[r.entry,7]);prior=b.loc[r.entry-300000:r.entry-60000,7].astype(float).sum()
 stopvol=float(b.loc[r.exit,7])
 for mode,size in [('past5',min(600,.02*prior)),('hindsight',min(600,.10*now,.10*stopvol)),('base',600)]:
  if size<10:continue
  for cost in [.001,.0015,.0025]:
   rows.append([r.threshold,mode,cost,size,size*(r.ret-cost*(1+r.ret/2))])
v=pd.DataFrame(rows,columns='threshold mode fee size net'.split())
s=v.groupby(['threshold','mode','fee']).agg(n=('size','size'),avg=('size','mean'),net=('net','sum'),payoff=('net',lambda q:-q[q>0].mean()/q[q<0].mean()))
s.round(5).to_csv('liquidity12.csv')
print(s.loc[500])
