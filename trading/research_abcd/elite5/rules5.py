import numpy as np,pandas as pd,glob
from pathlib import Path
market=pd.read_csv('minutes/market.csv.gz')
x=pd.read_csv('breakdown.csv')
out=[]
for coin in ['BTC','ETH','LTC']:
 for venue in ['HL','Kraken']:
  if venue=='HL':
   a=market[market.coin==coin].copy();a.index=pd.to_datetime(a.t,unit='ms',utc=True)
  else:
   a=pd.concat([pd.read_csv(f,names='t o h l c v n'.split()) for f in sorted(glob.glob('check/*'+coin+'.csv'))]);a.index=pd.to_datetime(a.t,unit='s',utc=True)
  assert a.index.is_unique
  a=a.reindex(pd.date_range(a.index.min().floor('D'),a.index.max().ceil('D'),freq='min',tz='UTC'))
  if venue=='HL':
   mask=x.symbol==coin
   idx=pd.DatetimeIndex(pd.to_datetime(x.loc[mask,'start'],unit='ms',utc=True)).floor('min')-pd.Timedelta(minutes=1)
   for n in [1,5,15,30,60]:
    x.loc[mask,'move'+str(n)]=(100*(a.c/a.c.shift(n)-1)).reindex(idx).values
   x.loc[mask,'vol']=(a.v.rolling(15).mean()/a.v.shift(15).rolling(60).mean()).reindex(idx).values
  r=a.c/a.c.shift(15)-1
  last=a.c-a.c.shift(1)
  for tag,sg,cond in [('drop',1,r<=-.005),('turn',1,(r<=-.005)&(last>0)),('short',-1,(r>=.005)&(last<0))]:
   pool=a[['o','h','l']].to_numpy()
   end=-1
   for i in np.flatnonzero(cond & (a.index.hour*60+a.index.minute<=1317)):
    j=i+2
    if j<=end or j+120>=len(a) or not np.isfinite(pool[j,0]):continue
    price=pool[j,0];res='timeout';end=j+120;ret=(pool[end,0]/price-1)*sg
    path=(pool[j:end]/price-1)*sg
    bad=np.flatnonzero((path.min(axis=1)<=-.005)|(path.max(axis=1)>=.019)|~np.isfinite(path).all(axis=1))
    if len(bad):
     k=bad[0];v=path[k]
     if not np.isfinite(v).all():res='unknown';ret=np.nan
     else:
      end=j+k
      if v[0]>=.019:res='target';ret=.019
      elif v.min()<=-.005:res='stop';ret=min(v[0],-.005)
      else:res='target';ret=.019
    if not np.isfinite(ret):res='unknown'
    out.append((venue,coin,tag,a.index[j],res,ret))
d=pd.DataFrame(out,columns='venue asset rule time reason ret'.split())
d['window']=np.where(d.time.dt.year==2025,'25Q3',np.where(d.time.dt.month<=6,'26H1','26late'))
summ=[]
for k,a in d.groupby(['venue','asset','rule','window']):
 for cost in [10,25]:
  v=600*(a.ret.dropna()-cost/1e4);days=v.groupby(a.loc[v.index,'time'].dt.date).sum()
  summ.append([*k,cost,len(a),len(v),v.sum(),v.gt(0).mean(),-v[v>0].mean()/v[v<0].mean(),v.sum()-days.max(),sum(v<-5),sum(a.reason=='timeout')])
s=pd.DataFrame(summ,columns='venue asset rule window cost attempts n pnl win payoff exbest beyond5 timeout'.split())
s.round(5).to_csv('brackets.csv',index=False)
print(s[(s.cost==10)&((s.rule=='turn')|(s.pnl>0)|(s.payoff>=2))].round(3).to_string(index=False))
x['abs15']=x.move15.abs()
base=x[x.period=='base']
print(base.groupby('big')[['move1','move5','move15','move30','move60','vol','abs15']].median())
x['phase']=np.where(x.period=='check','early',np.where(x.date<'2026-10-16','train','test'))
q=x[x.phase=='train'].abs15.quantile(.75);print('cutoff',q)
x['filter']=x.abs15>=q
x['net11']=x.first660-.25
print(x.groupby(['phase','filter']).agg(n=('id','size'),big=('big','sum'),net11=('net11','sum'),long=('side',lambda v:sum(v==1))))
print(x[x.side==1].groupby(['phase','filter']).agg(n=('id','size'),big=('big','sum'),net11=('net11','sum')))
x[['id','phase','big','side','move1','move5','move15','move30','move60','vol','filter','net11']].round(6).to_csv('contexts.csv',index=False)
