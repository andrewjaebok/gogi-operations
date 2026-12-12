import numpy as np,pandas as pd,glob,os
rows=[]
for period in ['2025','2026']:
 for coin in ['BTC','ETH','SOL','LTC']:
  fs=sorted(glob.glob(f'check/{period}Q?{coin}.csv'))
  if not fs:continue
  raw=pd.concat([pd.read_csv(f,header=None,names=['t','o','h','l','c','v','n']) for f in fs])
  raw.index=pd.to_datetime(raw.t,unit='s',utc=True)
  assert raw.index.is_unique and raw.index.is_monotonic_increasing and (raw.index.year==int(period)).all()
  x=raw.reindex(pd.date_range(raw.index.min().floor('D'),raw.index.max().ceil('D'),freq='min',tz='UTC'))
  c=x.c; r=c/c.shift(15)-1
  op=x.o.shift(-2);hi=x.h.shift(-2);lo=x.l.shift(-2);out=x.o.shift(-13)
  valid=(x.index.minute%15==14)&(x.index.hour*60+x.index.minute<1440-13)&r.notna()&r.ne(0)&op.notna()&hi.notna()&lo.notna()
  for rule,sg in [('fade',-np.sign(r)),('follow',np.sign(r))]:
   limit=c*(1-sg*.002)
   for mode in ['next','passive']:
    if mode=='passive':
     price=limit
     fill=valid&((op-limit)*sg>0)&((sg.gt(0)&lo.lt(limit))|(sg.lt(0)&hi.gt(limit)))
    else:price=op;fill=valid
    gross=(sg*(out/price-1)*10000)[fill].dropna()
    net=gross-10;days=net.groupby(net.index.date).sum()
    rows.append([period,coin,rule,mode,len(fs),valid.sum(),fill.sum(),len(net),gross.mean(),net.mean(),net.mean()-15,net.gt(0).mean(),-net[net>0].mean()/net[net<0].mean(),net.sum()/valid.sum(),(net.sum()-days.max())/(len(net)-sum(net.index.date==days.idxmax())) if len(days)>1 else None])
d=pd.DataFrame(rows,columns='year asset signal entry quarters opportunities fills usable gross net stress win payoff perAttempt exBestDay'.split())
d.round(5).to_csv('replication.csv',index=False)
print(d[d.signal=='fade'].round(3).to_string(index=False))
