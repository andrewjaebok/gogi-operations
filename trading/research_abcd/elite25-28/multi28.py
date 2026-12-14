import numpy as np,pandas as pd
B=300000;D=288*B
def ts(s):return pd.Timestamp(s).value//1000000
start=ts('2025-12-01');end=ts('2026-12-14')
coins='BTC ETH SOL XRP LINK DOGE'.split()
def read(path):
 return pd.read_csv(path+'.csv.gz',names='t o h l c v usd n buy'.split()).drop_duplicates().set_index('t')
idx=np.arange(ts('2025-03-31'),end,B)
bars={};bad=set()
for k in coins:
 a=pd.concat([read('daily24/'+k),read('multi28/'+k)]+([read(('flow20/' if k=='BTC' else 'flow21/')+k)] if k in coins[:4] else [])).reindex(idx)
 bad.update(idx[a.n.isna()]//D)
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 bars[k]=a
print('bad days',len(bad),pd.to_datetime(sorted(bad),unit='D')[:8])
valid=~np.isin(idx//D,list(bad))
for a in bars.values():a.loc[~valid,:]=np.nan
closes=pd.DataFrame({k:a.c for k,a in bars.items()})
r=closes.pct_change(12,fill_method=None)
market=closes.BTC.pct_change(48,fill_method=None)
regime=np.select([market>.005,market<-.005],['up','down'],'flat')
records=[]
for k,a in bars.items():
 c=a.c;v=a.usd.rolling(6).sum()
 f=(2*a.buy-a.usd).rolling(3).sum()
 trend=c/c.shift(48)-1
 mid=c.rolling(20,min_periods=18).mean()
 lower=mid-2*c.rolling(20,min_periods=18).std()
 hi=a.h.shift().rolling(12,min_periods=10).max()
 lo=a.l.shift().rolling(12,min_periods=10).min()
 width=hi/lo-1
 rules={'momentum':(trend>.01)&(r[k]>.005)&(c>hi)&(f>0),
 'reversion':(trend.abs()<.005)&(c.shift()<lower.shift())&(c>=lower)&(c>a.o),
 'pullback':(trend>.01)&(c.shift()<=mid.shift())&(c>mid)&(c>a.o),
 'expansion':(width<width.shift().rolling(288,min_periods=230).quantile(.25))&(c>hi)&(a.usd>a.usd.shift().rolling(12).median()*2),
 'strength':(r[k]==r.max(axis=1))&(r[k]-r.median(axis=1)>.005)&(r[k]>.005)&(r.count(axis=1)>=4)&(f>0),
 'flow':(r[k]<-.005)&(f>0)&(f.shift(3)<0)&(c>c.shift())}
 tape=a[['o','h','l']].values
 for rule,flag in rules.items():
  last=0
  for i in np.flatnonzero(flag&(v>=30000)&market.notna()):
   j=idx[i]+2*B
   if j<ts('2025-04-01') or j>=end or j//D in bad or j//D!=(j+48*B)//D or j-last<12*B:continue
   last=j
   if not np.isfinite(tape[i+2,0]):continue
   price=tape[i+2,0]
   for h,(o,high,low) in enumerate(tape[i+2:i+2+288-j%D//B]/price-1):
    if not np.isfinite(o):continue
    if h>=48:g=o;why='time';break
    if o>=.02:g=.02;why='target';break
    if low<=-.005:g=min(o,-.005);why='stop';break
    if high>=.02:g=.02;why='target';break
   else:g=-.005;h=287-j%D//B;why='unpriced'
   records.append([rule,k,j,j+h*B,regime[i],v.iat[i],g,why])
x=pd.DataFrame(records,columns='rule coin entry exit regime volume gross reason'.split())
x['unit']=x.gross-.001*(1+x.gross/2)
x=x.sort_values(['entry','volume','coin','rule'],ascending=[True,False,True,True])
def admit(a):
 day=busy=-1;ids=[]
 for z in a.itertuples():
  if z.entry//D!=day:day=z.entry//D;n=0
  if n==5 or z.entry<=busy:continue
  ids.append(z.Index);busy=z.exit;n+=1
 return a.loc[ids].copy()
solo={k:admit(g) for k,g in x.groupby('rule')}
history=pd.concat(solo.values())
chosen=[];scores=[]
for month in pd.date_range('2025-12-01','2026-12-01',freq='MS'):
 t=ts(month);nxt=ts(month+pd.offsets.MonthBegin())
 h=history[(history.entry>=t-180*D)&(history.exit<t)]
 w=h.groupby(['rule','regime']).unit.agg(['size','sum']).reset_index()
 w['edge']=w['sum']/(w['size']+30)
 scores.append(w.assign(month=month))
 w=w[(w['size']>=30)&(w.edge>0)]
 z=x[(x.entry>=t)&(x.entry<nxt)].merge(w,on=['rule','regime'])
 chosen.append(admit(z.sort_values(['entry','edge','volume','coin','rule'],ascending=[True,False,False,True,True])))
pd.concat(scores).to_csv('selection28.csv',index=False)
systems={**solo,'combined':admit(x),'selector':pd.concat(chosen,ignore_index=True)}
def sim(g,cost):
 bal=1000;out=[]
 for r in g.itertuples():
  p=min(600,bal/(1+cost/2))*(r.gross-cost*(1+r.gross/2))
  out.append(p);bal+=p
 return np.array(out)
rows=[];led=[]
for name,a in systems.items():
 a=a[a.entry>=start].sort_values('entry').copy()
 assert (a.entry//D==a.exit//D).all() and (a.entry.iloc[1:].values>a.exit.iloc[:-1].values).all()
 a['utc']=pd.to_datetime(a.entry,unit='ms')
 a['net']=sim(a,.001);a['stress']=sim(a,.0025)
 if name in ['combined','selector']:led.append(a.assign(portfolio=name))
 for period,t in [('full',start),('dec',ts('2026-12-01')),('week',ts('2026-12-07'))]:
  g=a[a.entry>=t].copy()
  days=(end-t)//D-sum(t//D<=b<end//D for b in bad)
  g["net"]=sim(g,.001);g["stress"]=sim(g,.0025)
  q=g.net;d=q.groupby(g.entry//D);freq=d.size()
  wins=q[q>0];loss=q[q<0]
  eq=np.r_[1000,1000+q.cumsum().values]
  rows.append([name,period,days,len(g),days-len(freq),sum(freq==1),sum(freq>=2),len(wins),sum(q),g.stress.sum(),sum(sim(g,0)),sum(q)-d.sum().max() if len(q) else 0,-wins.mean()/loss.mean(),-wins.sum()/loss.sum() if len(loss) else np.nan,(np.maximum.accumulate(eq)-eq).max(),sum(g.reason=='unpriced'),sum(g.exit-g.entry>48*B)])
z=pd.DataFrame(rows,columns='system period days trades zero one multi wins net stress noCost exbest payoff pf drawdown unpriced late'.split())
z.round(5).to_csv('results28.csv',index=False)
print(z[(z.period=='full')|z.system.isin(['combined','selector'])].round(2).to_string(index=False))
l=pd.concat(led)
l[l.utc>='2026-12-01'].round(7).to_csv('dec28.csv',index=False)
m=l.groupby(['portfolio',l.utc.dt.strftime('%Y-%m')]).net.agg(['size','sum'])
print(m.round(2));m.to_csv('months28.csv')
idxday=pd.date_range('2025-12-01','2026-12-13',freq='D')
idxday=idxday[~np.isin(idxday.astype('datetime64[ns]').astype('int64')//1000000//D,list(bad))]
daily=pd.DataFrame(index=idxday)
for n,g in l.groupby('portfolio'):
 ag=g.groupby(g.utc.dt.floor('D')).net.agg(['size','sum']).reindex(idxday,fill_value=0)
 daily[n+'_count']=ag['size'];daily[n+'_net']=ag['sum']
 print(n,'positive days',sum(ag['sum']>0),'worst',ag['sum'].min(),'last week',g[g.utc>='2026-12-07'].gross.sum()*600)
 assert np.isclose(ag['sum'].sum(),g.net.sum())
 print(g.groupby('rule').net.agg(['size','sum']).round(2))
daily.round(4).to_csv('daily28.csv')
for n,g in l.groupby('portfolio'):
 print(n,'4bp',sum(sim(g,.0004)),'drop unresolved',sum(sim(g[g.reason!='unpriced'],.001)))
 q=g[g.entry>=ts('2026-12-01')].copy()
 q['fresh']=sim(q,.001)
 print(q.groupby(q.utc.dt.date).fresh.agg(['size','sum']).round(2))
 print('week',sim(q[q.entry>=ts('2026-12-07')],.001).sum())
print('max',((l.exit-l.entry)/60000).max())
dec=l[l.entry>=ts('2026-12-01')].copy()
for n,g in dec.groupby('portfolio'):
 dec.loc[dec.portfolio==n,'net']=sim(g,.001)
 dec.loc[dec.portfolio==n,'stress']=sim(g,.0025)
dec.round(7).to_csv('dec28.csv',index=False)
