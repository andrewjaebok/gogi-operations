from study36 import idx,ts,B,D,tapes,np,pd,bad,bars,coins
from phase18 import events,score,replay
import json
# use prior fixed model
a=events({k:bars[k] for k in coins[:3]},ts('2026-01-02'),ts('2026-12-14'))
score(a,json.load(open('model18.json')))
a=replay(a).query('rule=="adaptive"').rename(columns={'coin':'asset'})
a['src']='adaptive'
c=pd.read_csv('ledger44.csv').query("strategy=='confirm'").copy();c['src']='reversal'
pre=pd.read_csv('ledger18.csv').query("rule=='adaptive'")
assert np.allclose(pre.net,a[a.entry.between(ts('2026-10-01'),ts('2026-12-13')-1)].net)
base=['src','entry','exit','asset','gross']
a=a[base];c=c[base]
def pick(*frames):
 busy=day=-1;sel=[]
 z=pd.concat(frames,ignore_index=True).sort_values('entry',kind='stable')
 for r in z.itertuples():
  if day!=r.entry//D:day=r.entry//D;n=0
  if n>=5 or r.entry<=busy:continue
  sel.append(r.Index);busy=r.exit;n+=1
 return z.loc[sel]
def breakout():
 # trend pullback to rolling volume weighted price, or failed breakdown
 z=[];btc=bars['BTC'].c
 for k,b in bars.items():
  v=b.usd.rolling(6).sum();w=b.usd.rolling(12).sum()/b.v.rolling(12).sum()
  floor=b.l.shift().rolling(12,min_periods=10).min()
  good=(v>=30000)&(b.buy*2>b.usd)&(b.c>b.o)&((idx+2*B)%D<235*B)&(idx>=ts('2024-10-01'))&(idx+2*B<ts('2026-12-14'))
  trend=(btc>btc.shift(48))&(b.c>b.c.shift(48)*1.005)&(b.c.shift()<=w.shift())&(b.c>w)
  reclaim=(b.l<floor*.998)&(b.c>floor)
  for i in np.flatnonzero(good&(trend|reclaim)):
   z.append((i+2,-v.iloc[i],k,'trend' if trend.iloc[i] else 'reclaim',b.c.iloc[i]))
 return sorted(z)
def trade(z,limit):
 rows=[];free=-1
 for j,_,k,rule,close in z:
  if j<=free:continue
  t=tapes[k];p=t[j,0]
  if not np.isfinite(p):continue
  if limit:
   if p<=close*.998 or t[j,2]>=close*.998:continue
   p=close*.998
  for u in range(j,j+288-j%288):
   o,h,l=t[u,:3]
   if not np.isfinite(o):continue
   if u>=j+48:end=o;break
   if o>=p*1.02 and u>j:end=p*1.02;break
   if l<=p*.995:end=min(o,p*.995);break
   if (not limit or u>j) and h>=p*1.02:end=p*1.02;break
  else:end=p*.995
  free=u;rows.append([rule,idx[j],idx[u],k,end/p-1])
 return pd.DataFrame(rows,columns=base)
z=breakout()
p=trade(z,True);m=trade(z,False)
systems={'adaptive':a,'reversal':c,'pair':pick(a,c),'pullback':pick(p),'market':pick(m),'three':pick(a,c,p),'frequency':pick(a,c,m)}
rows=[];led=[]
for label,y in systems.items():
 for period,start,end in [('recent','2026-10-01','2026-12-14'),('Nov','2026-11-01','2026-12-01'),('week','2026-12-07','2026-12-14'),('prior','2024-10-01','2026-10-01')]:
  if period=='prior' and label not in ['market','pullback']:continue
  q=y[y.entry.between(ts(start),ts(end)-1)].copy()
  for name,fee in [('net',.001),('stress',.0025),('free',0),('maker',.008)]:
   bal=1000;arr=[]
   for g in q.gross:
    v=min(600,bal/(1+fee/2))*(g-fee*(1+g/2));arr.append(v);bal+=v
   q[name]=arr
  q['date']=pd.to_datetime(q.entry,unit='ms').dt.strftime('%Y-%m-%d')
  if period=='recent':led.append(q.assign(system=label))
  d=q.groupby('date');n=d.size();v=q.net;w=v[v>0];l=-v[v<0]
  assert (q.entry.values[1:]>q.exit.values[:-1]).all() and (n<=5).all() and (q.entry//D==q.exit//D).all()
  rows.append(dict(system=label,period=period,days=(ts(end)-ts(start))//D-sum(ts(start)//D<=dd<ts(end)//D for dd in bad),trades=len(q),active=len(n),multi=sum(n>=2),wins=len(w),win=(v>0).mean(),pay=w.mean()/l.mean(),pf=w.sum()/l.sum(),net=v.sum(),stress=q.stress.sum(),free=q.free.sum(),maker=q.maker.sum(),exbest=v.sum()-d.net.sum().max()))
r=pd.DataFrame(rows);r.round(6).to_csv('decision45.csv',index=False)
pd.concat(led).round(8).to_csv('ledger45.csv',index=False)
print(r.round(3).to_string(index=False))
