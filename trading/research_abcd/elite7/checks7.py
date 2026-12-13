import pandas as pd,numpy as np
d=pd.read_csv('directions7.csv')
u=d[d.side==1]
z=pd.read_csv('calendar7.csv')
z['utc']=pd.to_datetime(z.window,utc=True).astype('int64')//10**6
for label,g in [('long',u),('short',d[d.side<0])]:
 for n in [15,60,120]:
  z[label+str(n)]=[sum((g.first_ms>=t)&(g.first_ms<t+60000*n)) for t in z.utc]
z=z.drop_duplicates('utc')
print(z.groupby(z.offset==0)[['long15','short15','long60','short60']].agg(['sum','size',lambda x:sum(x>0)]).T)
for t in z[z.offset==0].utc:
 printrows=d[(d.first_ms>=t)&(d.first_ms<t+900000)]
 if len(printrows):print(printrows[['et','asset','side','amount','own15','own60']].round(3).to_string(index=False))
z.to_csv('distinct7.csv',index=False)
t=pd.read_csv('trades6.csv').query('venue=="HL" and entry=="pause" and style=="early" and use').merge(u,left_on='event',right_on='cross_ms')
t['net']=600*(t.gross-.001)
for col in ['BTC60','own60']:
 print(t.groupby(t[col]<=-1).net.agg(['count','sum','mean']))
print('eth neg 15 vs 60',((u.asset=='ETH')&(u.BTC15<0)).sum())
print('first 60 short, long',d.groupby('side').own60.median())
for n in [15,60]:
 print(n,(z['long'+str(n)]+z['short'+str(n)]).gt(0).groupby(z.offset==0).sum())
print('by month', (d.side*d.own60<0).groupby(d.et.str[:7]).mean())
rows=[]
for mode in ['first','crossing']:
 if mode=='crossing':
  m=pd.read_csv('minutes/market.csv.gz')
  a=m[m.coin=='BTC'].set_index('t').c
  t['BTC60']=100*((a.shift(1)/a.shift(61)-1).reindex(t.event//60000*60000).values)
 for flag,g in t.groupby(t.BTC60<=-1):
  for bp in [10,25]:
   q=600*(g.gross-bp/1e4)
   rows.append([mode,flag,bp,len(q),sum(q>0),q.sum(),q.sum()-q.groupby(g.day).sum().max(),q[~g.day.str.startswith('2026-06')].sum(),-q[q>0].mean()/q[q<0].mean(),g.day.nunique()])
r=pd.DataFrame(rows,columns='signal down1 bp n wins net exbest exJune payoff days'.split())
print(r.round(3))
r.to_csv('filter7.csv',index=False)
x=pd.read_csv('trades6.csv').query('venue=="HL" and entry=="pause" and style=="early"').merge(u,left_on='event',right_on='cross_ms').sort_values('start')
end=0;sel=[]
for a in x.itertuples():
 if a.BTC60<=-1 and a.start>end:
  sel.append(a.event);end=a.end
g=x[x.event.isin(sel)].copy()
print('fresh',len(g),g.asset_x.value_counts(),g.use.value_counts())
g['net25']=600*(g.gross-.0025)
print(g.groupby(g.day.str[:7]).net25.agg(['size','sum']))
g[['day','asset_x','event','first_ms','BTC60','gross','net25']].to_csv('selected7.csv',index=False)
for bp in [10,25]:
 q=600*(g.gross-bp/1e4)
 print(bp,len(q),sum(q>0),q.sum(),q.sum()-q.groupby(g.day).sum().max(),q[~g.day.str.startswith('2026-06')].sum(),-q[q>0].mean()/q[q<0].mean(),g.day.nunique(),-q[q>0].sum()/q[q<0].sum())
d[['asset','first_ms','side','crossed','amount','cross_ms','et','own60','own15','BTC60','BTC15','ETH15']].round(6).to_csv('audit7.csv',index=False)
