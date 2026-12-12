"""Public intraday signal audit. Extract both workflow output zips into data/."""
import pandas as pd,numpy as np,glob,os
idx=pd.date_range('2026-01-01','2026-10-01',freq='min',inclusive='left',tz='UTC')
def load(s):
 if s=='coin':
  x=pd.read_json('data/coin.json');x.columns=['t','l','h','o','c','v'];x=x.drop_duplicates()
 else:
  fs=sorted(glob.glob('data/'+s+'*.csv'));assert len(fs)==(9 if s.startswith('B') else 3)
  x=pd.concat([pd.read_csv(f,header=None) for f in fs])
  x.columns=('t o h l c v end quote n buy bq ignore' if s.startswith('B') else 't o h l c v n').split()
 x.index=pd.to_datetime(x.t,unit='us' if s.startswith('B') else 's',utc=True)
 assert x.index.is_unique and x.index.isin(idx).all() and (x.h>=x.l).all()
 print(s,len(x),sum(x.v>0))
 return x.where(x.v>0).reindex(idx)
rows=[]
def check(name,signal,k):
 # t labels the last closed minute. Wait one minute, then use next opening trade.
 for lag in [1,3]:
  entry=k.o.shift(-lag-1);exit_=k.o.shift(-lag-16)
  mask=(idx.minute%15==14)&(idx.hour*60+idx.minute<1440-16-lag)
  ret=(exit_/entry-1)*10000*signal.where(signal!=0)
  u=ret[mask].dropna()
  for label,b in [('H1',u[u.index.month<=6]),('Q3',u[u.index.month>6])]:
   if b.empty:continue
   net=b-10;d=net.groupby(net.index.date).sum()
   se=np.linalg.norm((b-b.mean()).groupby(b.index.date).sum())/len(b)
   rows.append(dict(test=name,delay=lag,period=label,n=len(b),days=len(d),gross=b.mean(),se_day=se,net10=net.mean(),net25=b.mean()-25,win10=(net>0).mean(),payoff10=-net[net>0].mean()/net[net<0].mean(),without_best=(net.sum()-d.max())/(len(net)-sum(net.index.date==d.idxmax())) if len(d)>1 else None))
def move(x,m):return x.c/x.c.shift(m)-1
btc=load('BBTC')
for sym in ['LTC','SOL']:
 b=load('B'+sym)
 k=load('K'+sym)
 r=move(b,15);direction=np.sign(r)
 vol=b.v.rolling(15).sum()
 hot=(vol>2*b.v.shift(15).rolling(120).mean()*15)&(r.abs()>=.003)
 aligned=direction==np.sign(move(btc,15))
 check(sym+' A active',direction.where(hot),k)
 check(sym+' A aligned',direction.where(hot&aligned),k)
 check(sym+' A opposite',direction.where(hot&~aligned&move(btc,15).notna()),k)
 flow=2*b.buy.rolling(5).sum()/b.v.rolling(5).sum()-1
 heavy=(flow.abs()>=.4)&(b.v.rolling(5).mean()>b.v.shift(5).rolling(60).mean())
 impact=np.sign(flow)*move(b,5)
 check(sym+' B stalled',-np.sign(flow).where(heavy&(impact<=.0005)),k)
 check(sym+' B moving',-np.sign(flow).where(heavy&(impact>.0005)),k)
 gap=move(b,5)-move(k,5)
 check(sym+' C gap',np.sign(gap).where(gap.abs()>=.001),k)
 lead=move(btc,5)
 check(sym+' C BTC',np.sign(lead).where((lead.abs()>=.002)&(move(k,5).abs()<.001)),k)
 if sym=='LTC' and os.path.exists('data/coin.json'):
  gap=move(load('coin'),5)-move(k,5)
  check(sym+' C coin',np.sign(gap).where(gap.abs()>=.001),k)
 # D: first hot signal determines participation for entire day, includes first signal
 h=hot&(idx.minute%15==14)
 first=aligned.where(h&move(btc,15).notna()).groupby(idx.date).transform('first')
 for v in [True,False]:
  check(sym+' D first '+str(v),direction.where(h&(first==v)&move(btc,15).notna()),k)
df=pd.DataFrame(rows)
df.to_csv('results.csv',index=False)
print(df[df.delay==1].round(2).to_string(index=False))
