import numpy as np,pandas as pd,glob
x=pd.read_pickle('labels14.pkl')
x['r1']=np.nan
for c in x.symbol.unique():
 b=pd.concat([pd.read_csv(f,names='t o h l c v n'.split()) for f in glob.glob('check/2026*'+c+'.csv')])
 p=b.set_index(b.t*1000).sort_index().c
 mask=x.symbol==c
 t=x.entry[mask]-360000
 x.loc[mask,'r1']=100*(p.reindex(t).values/p.reindex(t-60000).values-1)
x['dollars']=np.expm1(x.vol);x['forced']=x.sell3>0
print(len(x),x.hit2.sum(),x.reach2.sum())
print(x.groupby('phase').hit2.agg(['size','mean']))
print(x.groupby('hit2')[['r1','r5','r15','r30','r60','rng60','dollars']].median().round(4).to_string())
print(x.groupby('hit2')[['forced','w05']].mean())
print(x.groupby('symbol').hit2.agg(['size','sum']))
print(x[(x.symbol!='SOL')&~pd.to_datetime(x.entry,unit='ms').between('2026-08-15','2026-08-20')].groupby('w05').hit2.agg(['size','sum','mean']))
x['bucket']=pd.qcut(x.rng60,10,labels=False)
x['month']=pd.to_datetime(x.entry,unit='ms').dt.month
x['slot']=x.hour//4
cols=['r1','r5','r15','r30','r60','rng60','dollars','forced','btcr15','w05']
g=x.groupby(['symbol','bucket','month','slot','hit2'])[cols].mean().unstack()
counts=x.groupby(['symbol','bucket','month','slot']).hit2.sum()
rows=[]
for col in cols:
 m=g[col].dropna();n=counts.loc[m.index]
 rows.append([col,n.sum(),np.average(m[True],weights=n),np.average(m[False],weights=n)])
z=pd.DataFrame(rows,columns='variable positives hit_mean matched_other_mean'.split())
print(z.round(4));z.to_csv('context14.csv',index=False)
