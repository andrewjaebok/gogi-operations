import numpy as np,pandas as pd
B=300000;D=288*B
def ts(s):return pd.Timestamp(s).value//1000000
start=ts('2025-12-01');end=ts('2026-12-14')
coins='BTC ETH SOL XRP LINK DOGE'.split()
def read(path):
 return pd.read_csv(path+'.csv.gz',names='t o h l c v usd n buy'.split()).drop_duplicates().set_index('t')
idx=np.arange(ts('2024-09-30'),end,B)
bars={};bad=set()
for k in coins:
 a=pd.concat([read('test32/'+k),read('daily24/'+k),read('multi28/'+k)]+([read(('flow20/' if k=='BTC' else 'flow21/')+k)] if k in coins[:4] else [])).reindex(idx)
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
   if j<ts('2024-10-01') or j>=end or j//D in bad or j//D!=(j+48*B)//D or j-last<12*B:continue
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
def sim(g,cost):
 bal=1000;out=[]
 for r in g.itertuples():
  p=min(600,bal/(1+cost/2))*(r.gross-cost*(1+r.gross/2))
  out.append(p);bal+=p
 return np.array(out)
from phase18 import score,replay
from asset21 import asset_events
import json
first=ts('2024-10-01')
periods={'separate':(first,ts('2025-04-01')),'spring':(ts('2025-04-01'),start),'original':(start,end),'Dec':(ts('2026-12-01'),end),'week':(ts('2026-12-07'),end)}
days=idx//D
op=pd.DataFrame({k:a.o.groupby(days).first() for k,a in bars.items()})
cl=closes.groupby(days).last()
up=(cl>op).sum(axis=1)
a=bars['BTC']
rng=a.h.groupby(days).max()/a.l.groupby(days).min()-1
reg=pd.DataFrame(dict(bull=(cl.BTC>op.BTC)&(up>=4),wild=rng>=.03,rng=rng,breadth=up)).shift()
reg.loc[reg.rng.isna(),:]=np.nan
x['day']=x.entry//D
pool=x[x.rule.isin(['momentum','pullback'])].copy()
pool['flow30']=False
for k,a in bars.items():
 sel=pool.coin==k
 pool.loc[sel,'flow30']=(pool.entry[sel]-2*B).map((2*a.buy-a.usd).rolling(6).sum())>0
both=admit(pool)
allow=[]
for day,row in reg.dropna().iterrows():
 past=reg.loc[day-180:day-1]
 ids=past.index[(past.bull==row.bull)&(past.wild==row.wild)]
 h=both[both.day.isin(ids)]
 if len(h)>=30 and h.unit.mean()>0:allow.append(day)
models={'all6':admit(x),'momentum':solo['momentum'],'pullback':solo['pullback'],'pair':both,'broadUp':admit(pool[pool.day.map(reg.bull).eq(True)]),'volatile':admit(pool[pool.day.map(reg.wild).eq(True)]),'positiveFlow':admit(pool[pool.flow30]),'dayModel':admit(pool[pool.day.isin(allow)])}
def lag(g):
 out=[]
 for z in g.itertuples():
  j=z.entry+B
  if (j+48*B)//D!=j//D:continue
  b=bars[z.coin];p=b.o[j]
  if pd.isna(p):continue
  tape=b.loc[j:(j//D+1)*D-1,['o','h','l']].dropna()
  for stamp,(o,hi,lo) in zip(tape.index,tape.values/p-1):
   if stamp>=j+48*B:r=o;break
   if o>=.02:r=.02;break
   if lo<=-.005:r=min(o,-.005);break
   if hi>=.02:r=.02;break
  else:r=-.005;stamp=(j//D+1)*D-1
  out.append([j,stamp,r])
 return admit(pd.DataFrame(out,columns=['entry','exit','gross']))
models['lagPair']=lag(pool)
q=asset_events({k:bars[k] for k in coins[:3]},first,end)
score(q,json.load(open('model18.json')))
btc=bars['BTC']
ok=(q.entry-2*B).map((2*btc.buy-btc.usd).rolling(6).sum())>0
for key,u in [('adaptive',q),('30m',q[ok])]:
 y=replay(u).query("rule=='adaptive'")
 models[key]=y
 print(key,'July onward',y[y.entry>=ts('2026-07-01')].net.agg(['size','sum']))
rows=[]
for key,y in models.items():
 assert (y.entry//D==y.exit//D).all()
 for period,(s,e) in periods.items():
  g=y[y.entry.between(s,e-1)]
  n=(e-s)//D-sum(s//D<=v<e//D for v in bad)
  p=pd.Series(sim(g,.001),index=g.index)
  daily=p.groupby(g.entry//D)
  f=daily.size();loss=p[p<0];win=p[p>0]
  rows.append([key,period,n,len(g),len(f),sum(f>=2),len(win),sum(p),sum(sim(g,0)),sum(sim(g,.0004)),sum(sim(g,.0025)),sum(p)-daily.sum().max(),-win.mean()/loss.mean(),-win.sum()/loss.sum() if len(loss) else np.nan,sum(g.reason=='unpriced') if 'reason' in g else np.nan])
z=pd.DataFrame(rows,columns='model period days trades active multi wins net free fees stress exbest payoff pf unknown'.split())
print(z[z.period.isin(['original','separate'])].round(2).to_string(index=False))
print(z.pivot(index='model',columns='period',values='net').round(2))
z.round(6).to_csv('results32.csv',index=False)
g=models['all6'].query('entry>=@start').copy()
g['pnl']=sim(g,.001);g['month']=pd.to_datetime(g.entry,unit='ms').dt.strftime('%Y-%m')
g['priorRange']=g.day.map(reg.rng);g['priorBreadth']=g.day.map(reg.breadth)
g['hit']=g.reason=='target';g['stop']=g.reason=='stop'
g['profitable']=g.groupby('month').pnl.transform('sum')>0
print(g.groupby('profitable').agg({'month':'nunique','hit':'mean','stop':'mean','priorRange':'median','priorBreadth':'mean','pnl':'sum'}).to_string())
g.groupby('month').agg({'pnl':['size','sum'],'hit':'mean','stop':'mean','priorRange':'median','priorBreadth':'mean'}).to_csv('months32.csv')
audit=[]
for z in models['30m'].itertuples():
 if z.entry>=ts('2025-04-01'):continue
 b=bars[z.coin].loc[z.entry:z.exit].dropna(subset=['o'])
 p=b.o.iloc[0]
 assert b.index[0]==z.entry and b.index[-1]==z.exit
 assert (b.iloc[:-1].l>p*.995).all() and (b.iloc[:-1].h<p*1.02).all()
 if z.reason=='stop':
  assert b.l.iloc[-1]<=p*.995 and np.isclose(z.gross,min(-.005,b.o.iloc[-1]/p-1))
 else:assert z.reason=='time' and np.isclose(z.gross,b.o.iloc[-1]/p-1)
 audit.append([z.utc,z.coin,z.reason,z.net,b.h.iloc[-1]>=p*1.02])
print(audit)
pd.DataFrame(audit,columns='utc coin reason net targetInExitBar'.split()).to_csv('audit32.csv',index=False)
for key in ['momentum','pullback','pair','all6']:
 a=models[key];q=a[a.entry>=start]
 print(key,10000*q.gross.sum()/(1+q.gross/2).sum(),sum(sim(q[q.reason!='unpriced'],.001)))
