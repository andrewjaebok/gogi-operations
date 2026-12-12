import numpy as np,pandas as pd
from functools import lru_cache
@lru_cache(None)
def px(date,coin):
 x=pd.read_csv('iv/p'+date+'.csv.gz')
 x=x[x.coin==coin].sort_values('sec')
 return x.sec.values,x.mid.values
def at(t,s,v):
 k=s.searchsorted(int(np.ceil(t/1000)))
 return v[k] if k<len(s) and s[k]-t/1000<=4 else np.nan
ledger=pd.read_csv('ledger4.csv')
x=pd.read_csv('positions4.csv').sort_values('start')
rows=[]
for n,r in x.iterrows():
 s,v=px(r.date,r.symbol)
 a=ledger[(ledger.id==r.id)&(ledger.action=='entry')]
 second=a[a.price!=r['first']]
 tr=[(r.start,r['first'])]
 if len(second) and second.iloc[0].time_ms-r.start<660000:
  tr.append((second.iloc[0].time_ms,second.iloc[0].price))
 for count in (1,2):
  for how,times in [('clock',[660]),('ladder',range(35,636,60))]:
   for lag in [0,1,5]:
    gross=0.;valid=True;end=0
    for t,p in tr[:count]:
     start=p if lag==0 else at(t+lag*1000,s,v)
     exit=np.mean([at(t+sec*1000,s,v) for sec in times])
     gross+=250*r.side*(exit/start-1)
     end=t+max(times)*1000
    rows.append([r.period,r.id,r.start,end,r.side,how,count,lag,gross,250*min(count,len(tr)),r.date])
df=pd.DataFrame(rows,columns='period id t end side how n lag gross exposure date'.split())
out=[]
for key,b in df.groupby(['period','how','n','lag']):
 for subgroup,h in [('both',b),('long',b[b.side>0]),('short',b[b.side<0])]:
  active=[];results=[];skip=0
  for q in h.itertuples(index=False):
   active=[t for t in active if t>q.t]
   if len(active)>=2:skip+=1;continue
   active.append(q.end)
   if pd.notna(q.gross):results.append(q)
  j=pd.DataFrame(results,columns=h.columns)
  v=j.gross-.001*j.exposure
  days=v.groupby(j.date).sum()
  out.append([*key,subgroup,len(h),skip,len(v),j.gross.sum(),v.sum(),(j.gross-.0025*j.exposure).sum(),(v>0).mean(),-v[v>0].mean()/v[v<0].mean(),v.sum()-days.max(),v.min(),sum(v< -5)])
d=pd.DataFrame(out,columns='period exit maxEntries lag side attempts overlapSkip n gross net10 net25 win payoff nobestday worst beyond5'.split())
d.round(5).to_csv('signals4.csv',index=False)
print(d[(d.side=='both')].round(3).to_string(index=False))
