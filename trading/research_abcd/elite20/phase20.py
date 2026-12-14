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
assert np.allclose(t.map(btc.usd),t.map(bars['BTC'].usd))
delta=2*btc.buy-btc.usd
share=delta.rolling(3).sum()/btc.usd.rolling(3).sum()
top=btc.h.rolling(3).max();bottom=btc.l.rolling(3).min()
x['share']=t.map(share)
x['previous']=t.map(share.shift(3))
print('missing',x[['share','previous']].isna().sum())
filters={'original':x.entry>0,'easing':x.share>x.previous,'buy15':x.share>0,'buy5':t.map(delta)>0,'absorption':(x.share<0)&(t.map(btc.c)>t.map((top+bottom)/2))}
fund=pd.read_csv('flow20/fund.csv.gz',names=['t','funding','premium']).set_index('t').sort_index()
for name in fund:
 x[name]=fund[name].reindex(t,method='ffill',tolerance=3600000+1000).values
 assert x[name].notna().all()
 filters[name]=x[name]<=0 if name=='funding' else x[name]<0
L=pd.concat([pd.read_csv(f) for f in glob.glob('r16658099436/liq*gz')+glob.glob('raw14/liq*gz')]).query("coin=='BTC' and side=='sell'").groupby('t').usd.sum().sort_index()
filters['covered']=t+B<=L.index.max()
filters['liq']=filters['covered']&t.map(lambda j:L.loc[j-2*B:j+B-1].max()>=500000)
rows=[];ledger=[]
for name,ok in filters.items():
 y=replay(x[ok])
 for kind in ['adaptive','baseline']:
  a=y[y.rule==kind].copy()
  for p,g in [('all',a),('Q3',a[a.entry<date('10-01')]),('late',a[a.entry>=date('10-01')]),('week',a[a.entry>=date('12-07')]),('Dec',a[a.entry>=date('12-01')])]:
   if len(g):rows.append([name,kind,p,*stats(g)])
  if name in ['original','buy15'] and kind=='adaptive' or name=='original':
   w=a[a.entry>=date('12-07')].copy()
   w['filter']=name;w['pm']=w.utc.dt.tz_localize('UTC').dt.tz_convert('America/Los_Angeles')
   w['end']=pd.to_datetime(w.exit,unit='ms',utc=True).dt.tz_convert('America/Los_Angeles')
   w['balance']=1000+w.net.cumsum()
   ledger.append(w)
d=pd.DataFrame(rows,columns='filter model period n days wins net stress exbest stressExBest payoff pf'.split())
d.round(6).to_csv('results20.csv',index=False)
z=pd.concat(ledger)
z.to_csv('week20.csv',index=False)
print(z[z.rule=='adaptive'][['filter','utc','reason','net','balance']].to_string(index=False))
for kind in ['adaptive','baseline']:
 a=d[d.model==kind]
 print(a.pivot(index='filter',columns='period',values='net').round(2))
 print(a[a.period=='all'][['filter','n','wins','stress','exbest','payoff']].round(2))
