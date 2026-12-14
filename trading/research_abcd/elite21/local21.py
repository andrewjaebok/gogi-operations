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
def day(v):
 return pd.to_datetime(v,unit='ms',utc=True).dt.tz_convert('America/Los_Angeles').dt.date
eligible=day(x.entry)==day(x.entry+48*B)
rows=[]
for name,ok in [('adaptive',x.entry>0),('15m',t.map((2*btc.buy-btc.usd).rolling(3).sum())>0)]:
 for k in [False,True]:
  y=replay(x[ok&eligible] if k else x[ok]).query("rule=='adaptive'")
  mins=(y.exit-y.entry)/60000
  rows.append([name,k,sum(day(y.entry)!=day(y.exit)),mins.median(),mins.max(),*stats(y)])
z=pd.DataFrame(rows,columns='rule requirePacific crossings median max n days wins net stress exbest stressExBest payoff pf'.split())
print(z.round(3).to_string(index=False))
z.round(6).to_csv('local21.csv',index=False)
