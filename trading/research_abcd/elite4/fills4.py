"""Run with .github/workflows/w05iv.yml outputs extracted under iv/."""
import pandas as pd,numpy as np,glob
from pathlib import Path
reports=[];ledger=[];audit=[]
def replay(x,b,date,idx):
 x=x.copy()
 v=x.iloc[0];side=v.sign_;t=v.t;finish=x.iloc[-1].t
 oid=x.order_id
 price=x.p.values;sign=x.sign_.values;q=x.q.values;ts=x.t.values
 opening=sign==side
 closed=~opening
 assert opening[0] and closed[-1]
 qty=sum(q[opening]);entry=sum(price[opening]*q[opening]);out=sum(price[closed]*q[closed])
 avg=entry/qty;gross=side*(out-entry);fees=x.fee.sum();net=x.realized.sum()-fees
 pos=0.;cost=0.;book=0.;delta=0.;peak=0.;dd=0.;up=0.;hours=0;impact=0.;held=0;seen=0
 b=b.sort_values('sec')
 secs=b.sec.to_numpy();lo=b.lo.to_numpy();hi=b.hi.to_numpy();mid=b.mid.to_numpy()
 def mark(ms):
  j=secs.searchsorted(ms//1000)
  return mid[j] if j<len(mid) and secs[j]-ms//1000<=4 else np.nan
 ep=f'{date}-{v.coin}-{idx}'
 for k,row in enumerate(x.itertuples()):
  if opening[k]:
   cost=(cost*pos+row.q*row.p)/(pos+row.q);pos+=row.q
  else:
   book+=side*row.q*(row.p-cost);pos-=row.q
  delta+=row.fee
  assert abs(pos-abs(row.s+row.sign_*row.q))<1e-6
  pos=max(0,pos)
  peak=max(peak,pos*cost)
  end=ts[k+1] if k+1<len(ts) else finish
  i,j=secs.searchsorted([row.t//1000+1,end//1000])
  held+=max(0,end//1000-row.t//1000-1);seen+=max(0,j-i)
  if j>i and pos:
   for px in [lo[i:j].min(),hi[i:j].max()]:
    equity=book-delta+side*pos*(px-cost)
    dd=min(dd,equity);up=max(up,equity)
  for px in [row.p,price[min(k+1,len(ts)-1)]]:
   equity=book-delta+side*pos*(px-cost)
   dd=min(dd,equity);up=max(up,equity)
  crossings=end//3600000-row.t//3600000
  hours+=crossings;impact+=crossings*pos*cost
  ledger.append([ep,row.t,'entry' if opening[k] else 'exit',row.p,row.q,pos,cost if pos>1e-8 else 0,book,delta,book-delta,not row.crossed])
 assert pos<1e-6 and abs(gross-book)<.01
 # Give each entry fill its own fixed clock, with no knowledge of later fills.
 def alt(seconds):
  return side*sum(q[k]*(np.mean([mark(ts[k]+sec*1000) for sec in seconds])-price[k]) for k in np.flatnonzero(opening))
 first=ts[closed].min()
 offs=price[closed][0]
 return dict(id=ep,period='check' if date<'2026-08-20' else 'base',date=date,symbol=v.coin,side=side,start=t,finish=finish,n=len(x),entry=entry,qty=qty,peak=peak,first=v.p,vwap=avg,exit=out/qty,gross=gross,realized=x.realized.sum(),fees=fees,net=net,mae=dd,mfe=up,held=held,seen=seen,crossings=hours,stressFunding=impact*.0001,firstexit=(first-t)/1000,hold=(finish-t)/1000,ordersIn=oid[opening].nunique(),ordersOut=oid[closed].nunique(),lateadd=bool((ts[opening]>first).any()),firstOnly=side*qty*(out/qty-v.p),entryEffect=side*qty*(v.p-avg),lastOnly=side*qty*(price[-1]-avg),exitEffect=side*qty*(out/qty-price[-1]),timed=alt([660]),ladder=alt(range(35,636,60)),fixed250=250*net/entry,first35=side*250*(mark(t+35000)/v.p-1),first660=side*250*(mark(t+660000)/v.p-1),taker=x.crossed.sum())
files=sorted(glob.glob('iv/w*.csv.gz'))
for fn in files:
 date=Path(fn).name[1:11];x=pd.read_csv(fn,dtype={'order_id':'uint64','trade_id':'uint64'})
 if x.empty:continue
 b=pd.read_csv('iv/p'+date+'.csv.gz')
 assert x.fee.notna().all() and (x.fee_token=='USDC').all()
 x=x.sort_values(['coin','t','order_id'],kind='stable')
 x['ep']=x.s.eq(0).groupby(x.coin).cumsum()
 for (coin,idx),g in x.groupby(['coin','ep']):
  end=g.s+g.sign_*g.q
  good=idx>0 and abs(end.iloc[-1])<1e-7 and (end.shift().fillna(0)-g.s).abs().max()<1e-7 and g.direction.isin(['Open Long','Open Short','Close Long','Close Short']).all()
  audit.append([date,coin,len(g),good,g.realized.sum()-g.fee.sum()])
  if good:reports.append(replay(g,b[b.coin==coin],date,idx))
print('files',len(files))
p=pd.DataFrame(reports)
p.to_csv('episodes4.csv',index=False)
pd.DataFrame(ledger,columns='id time_ms action price size position open_vwap realized_gross fees_to_date realized_net maker'.split()).to_csv('ledger4.csv',index=False)
pd.DataFrame(audit,columns='day asset fills counted pnl'.split()).to_csv('audit4.csv',index=False)
print(p.groupby('period')[['net','gross','fees','realized','timed','ladder','entryEffect','exitEffect','stressFunding','seen','held']].sum().round(3).to_string())
