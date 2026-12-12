"""Kraken USD minute-bar approximation. Dollar P&L. Each quarter-hour assigned in advance to one of BTC ETH LTC."""
import numpy as np,pandas as pd,glob
lots={'BTC':.01,'ETH':.5,'LTC':5}
rows=[]
for f in sorted(glob.glob('check/*.csv')):
 sym=f[-7:-4]
 if sym not in lots:continue
 a=pd.read_csv(f,header=None,names=['t','o','h','l','c','v','n'])
 a.index=pd.to_datetime(a.t,unit='s',utc=True)
 assert a.index.is_monotonic_increasing and a.index.is_unique
 x=a.reindex(pd.date_range(a.index[0].floor('D'),a.index[-1].ceil('D'),freq='min',tz='UTC'))
 s=-np.sign(x.c-x.c.shift(15))
 p=x.c*(1-s*.002)
 ok=(x.index.minute%15==14)&(x.index.hour*60+x.index.minute<1427)&((x.o.shift(-2)-p)*s>0)&(np.where(s>0,x.l.shift(-2)<p,x.h.shift(-2)>p))
 bars=x[['o','h','l']].to_numpy()
 for j in np.flatnonzero(ok):
  d=s.iat[j];price=p.iat[j];second=price*(1-.001*d)
  path=bars[j+2:j+14]
  for bps in (10,25):
   for scale in (0,1):
    for staged in (0,1):
     cost=bps/10000
     q=250/price; avg=price;total=250;real=0.;added=stop=False;reason='missing';pl=np.nan
     for m,(o,h,l) in enumerate(path):
      if not np.isfinite([o,h,l]).all():break
      worst=l if d==1 else h
      if m==1 and scale and (worst-second)*d<0:
       q+=250/second;total+=250;avg=total/q;added=True
      barrier=avg+d*(-5-real+cost*total)/q
      if m and (o-barrier)*d<=0:
       pl=real+q*d*(o-avg)-cost*total;stop=True;reason='gap';break
      if m==11:
       pl=real+q*d*(o-avg)-cost*total;reason='timed';break
      if (worst-barrier)*d<=0:
       stop=True;pl=-5.;reason='stop';break
      if staged and m>=2:
       sell=q/(12-m);real+=sell*d*(o-avg);q-=sell
     rows.append([x.index[j],sym,int(d),price,bps,scale,staged,added,stop,pl,reason,price*lots[sym]])
t=pd.DataFrame(rows,columns='time symbol side price bps scale staged added stopped pl reason lotUSD'.split()).sort_values(['time','symbol'])
out=[]
for idx,a in t.groupby([t.time.dt.year,t.bps,t.scale,t.staged]):
 for sym in ['BTC','ETH','LTC','combined']:
  # Rotate by quarter-hour index in UTC before seeing prices
  b=a[((a.time.dt.hour*4+a.time.dt.minute//15)%3)==a.symbol.map({'BTC':0,'ETH':1,'LTC':2})] if sym=='combined' else a[a.symbol==sym]
  equity=1000.;count=0
  for v in b.itertuples():
   if equity<(500 if scale else 250)+5:break
   if np.isfinite(v.pl):equity+=v.pl;count+=1
  z=b.pl.dropna();day=z.groupby(b.loc[z.index].time.dt.date).sum()
  out.append([*idx,sym,len(b),len(z),b.added.sum(),b.stopped.sum(),(z< -5.00001).sum(),z.sum(),z.sum()-day.max(),(z>0).mean(),-z[z>0].mean()/z[z<0].mean(),(b.lotUSD<=250).sum(),(b.lotUSD<=1000).sum(),(b.lotUSD*10<=1000).sum(),z[z>0].sum()/-z[z<0].sum(),count,equity])
r=pd.DataFrame(out,columns='year bps scale staged symbol touched complete added stops beyond5 pnl exbestday wins payoff fits250 fits1000 tenLots profitFactor acctN equity'.split())
r.round(5).to_csv('kraken4.csv',index=False)
print(r[r.symbol=='combined'].round(3).to_string(index=False));print(r.pnl.max())
