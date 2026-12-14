from asset21 import asset_events
from phase18 import *
import glob
end=date('12-14')
bars={}
for k in ['BTC','ETH','SOL']:
 a=read(k)
 b=pd.read_csv('flow20/'+k+'.csv.gz',names='t o h l c v usd n buy'.split()).set_index('t').sort_index()
 b=b.drop_duplicates()
 assert b.index.is_unique and len(b.loc[date('12-13'):])==288
 b.loc[b.n==0,['o','h','l','c']]=np.nan
 bars[k]=pd.concat([a,b.loc[date('12-13'):]])
 if k=='BTC':btc=b.reindex(np.arange(date('06-30'),end,B))
x=events(bars,date('07-01'),end)
score(x,json.load(open('model18.json')))
t=x.entry-2*B
M=60000
def load21(c):
 b=pd.read_csv('flow21/'+c+'.csv.gz',names='t o h l c v usd n buy'.split()).set_index('t').sort_index()
 assert b.index.is_unique
 b=b.reindex(np.arange(date('06-30'),end,M if c=='BTC' else B))
 print(c,'missing days',pd.to_datetime(b.index[b.n.isna()]//D,unit='D').unique())
 b.loc[b.n==0,['o','h','l','c']]=np.nan
 return b
one=load21('BTC')
sig=t+4*M
d=2*one.buy-one.usd
s=(2*btc.buy-btc.usd).rolling(3).sum()
buy=btc.buy.rolling(3).sum();sell=btc.usd.rolling(3).sum()-buy
fall=btc.c<btc.c.shift(3)
low=btc.l.rolling(3,min_periods=1).min()
rules={'adaptive':x.entry>0}
for k in [1,3,5,10,15,30,60]:
 v=sig.map(d.rolling(k).sum())
 assert v.notna().all()
 rules[str(k)+'m']=v>0
assert (rules['15m']==(t.map(s)>0)).all()
for name,cond in [('risingBuys',fall&(buy>buy.shift(3))),('fadingSells',fall&(sell<sell.shift(3))),('divergence',(low<low.shift(3))&(s>s.shift(3))),('flip',(s>0)&(s.shift(3)<0))]:
 rules[name]=t.map(cond)
res={}
for name,ok in rules.items():
 res[name]=replay(x[ok]).query("rule=='adaptive'").copy()
assert abs(res['15m'].net.sum()-26.548464)<.0001
for mode in ['negativeExit','protect']:
 y=res['15m'].copy()
 for i,r in y.iterrows():
  a=bars[r.coin];p=a.o[r.entry];raised=False
  for j in range(r.entry,r.exit+B,B):
   if pd.isna(a.o[j]):continue
   if raised and j<r.entry+48*B and a.o[j]<p*1.02 and a.l[j]/p-1<=.001:
    ret=min(a.o[j]/p-1,.001);break
   if j<r.exit and mode=="negativeExit" and j>=r.entry+2*B and s.get(j-2*B,0)<0:
    ret=a.o[j]/p-1;break
   if mode=='protect' and a.c[j]/p>=1.01 and s.get(j,0)<0:raised=True
  else:continue
  y.loc[i,['exit','reason','gross','net','stress']]=[j,mode,ret,600*(ret-.001*(1+ret/2)),600*(ret-.0025*(1+ret/2))]
 res[mode]=y
sets=[]
for c in ['BTC','ETH','SOL','XRP']:
 a=btc.copy() if c=='BTC' else load21(c)
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 u=asset_events({'BTC':a},date('07-01'),end)
 u['coin']=c
 j=u.entry-2*B
 u['turnover']=j.map(a.usd.rolling(6).sum())
 u=u[j.map((2*a.buy-a.usd).rolling(3).sum())>0].copy()
 u['prob']=.5
 sets.append(u)
 res[c]=replay(u).query("rule=='baseline'")
pool=pd.concat(sets).sort_values(['entry','turnover','coin'],ascending=[True,False,True]).reset_index(drop=True)
res['pooled']=replay(pool).query("rule=='baseline'")
rows=[]
for name,y in res.items():
 assert (y.entry//D==y.exit//D).all()
 for period,g in [('all',y),('Q3',y[y.entry<date('10-01')]),('later',y[y.entry>=date('10-01')]),('Dec',y[y.entry>=date('12-01')]),('week',y[y.entry>=date('12-07')])]:
  if len(g):rows.append([name,period,*stats(g),((g.exit-g.entry)/M).median(),((g.exit-g.entry)/M).max()])
z=pd.DataFrame(rows,columns='rule period n days wins net stress exbest stressExBest payoff pf medianMinutes maxMinutes'.split())
z.round(6).to_csv('results21.csv',index=False)
print(z[z.period=='all'].round(2).to_string(index=False))
print(z.pivot(index='rule',columns='period',values='net').round(2))
pd.concat([v.assign(method=k) for k,v in res.items() if k in ['adaptive','15m','30m','3m','SOL','pooled']])[['method','utc','entry','exit','coin','reason','net','stress']].round(6).to_csv('ledger21.csv',index=False)
def pt(v):return pd.to_datetime(v,unit='ms',utc=True).dt.tz_convert('America/Los_Angeles').dt.date
y=res['30m']
print('PT',sum(pt(y.entry)!=pt(y.exit)),y.groupby(y.utc.dt.month).net.sum())
print('unpriced admitted',sum((v.reason=='unpriced').sum() for v in res.values()))
for lag in [1,2]:
 u=events(bars,date('07-01'),end,lag)
 score(u,json.load(open('model18.json')))
 y=replay(u[(u.entry-(2+lag)*B+4*M).map(d.rolling(30).sum())>0]).query("rule=='adaptive'")
 print('lag',5*lag,stats(y))
