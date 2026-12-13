import glob,pandas as pd,numpy as np
M=60000
l=pd.concat([pd.read_csv(f) for f in glob.glob('raw9/liq*.gz')],ignore_index=True)
l=l[~pd.to_datetime(l.t,unit='ms').between('2026-08-15','2026-08-20',inclusive='left')].copy()
l['usd']=l.p*l.q
l['direction']=np.where(l.side=='sell',1,-1)
files=glob.glob('iv/w*.gz')+glob.glob('late/w*.gz')
w=pd.concat([pd.read_csv(f,dtype={'order_id':'uint64','trade_id':'uint64'}) for f in files],ignore_index=True).sort_values(['t','order_id'],kind='stable')
w=w.astype({'t':'int64','sign_':'int64'});w=w[w.coin.isin(['BTC','ETH'])].copy()
w['day']=w.t//86400000
w['end']=w.s+w.sign_*w.q
w['is_liq']=w.trade_id.isin(l.trade_id)
links=w.merge(l,on=['coin','trade_id','t'])
assert (links.sign_==links.direction_y).all() and len(links)==w.is_liq.sum()
op=w[w.s.eq(0)].copy()
assert len(op)==563
op['direct']=op.set_index(['coin','t']).index.isin(links.set_index(['coin','t']).index)
print('liq method',l.method.value_counts(),'links',len(links),'direct',op.direct.sum(),'exact first',op.is_liq.sum())
print(op.groupby('coin').direct.agg(['size','sum']))
op[['coin','t','sign_','p','is_liq','direct']].to_csv('links9.csv',index=False)
g=l.groupby(['coin','direction','t'],as_index=False).agg(usd=('usd','sum'),parts=('q','size'),low=('p','min'),high=('p','max'))
g['day']=g.t//86400000
g['flat']=True
for (coin,day),b in w.groupby(['coin','day']):
 ix=g.index[(g.coin==coin)&(g.day==day)]
 j=np.searchsorted(b.t.to_numpy(),g.loc[ix,'t'],side='right')
 g.loc[ix,'flat']=abs(np.r_[b.s.iloc[0],b.end.to_numpy()][j])<1e-7
a=pd.read_csv('minutes/market.csv.gz')
rows=[]
for (coin,side),d in g.groupby(['coin','direction']):
 d=d.copy().sort_values('t');t=d.t.to_numpy()
 starts=op[(op.coin==coin)&(op.sign_==side)].t.to_numpy()
 j=starts.searchsorted(t,side='right')
 lag=np.r_[starts,10**15][j]-t
 d['lag']=np.where(lag<=60000,lag,np.nan)
 d['target']=(lag<=5000)&(t//86400000==(lag+t)//86400000)
 d['same']=np.isin(t,starts)
 d['range_bp']=1e4*(d.high/d.low-1)
 for sec in [1,3,5,10]:
  i=t.searchsorted(t-sec*1000,side='right')
  d['n'+str(sec)]=np.arange(len(d))+1-i
  v=np.r_[0,d.usd.cumsum()]
  d['usd'+str(sec)]=v[1:]-v[i]
 price=a[a.coin==coin].set_index('t').c
 for k in [1,5,15,60]:
  d['r'+str(k)]=-side*1e4*np.log(price.reindex(t//M*M-M).values/price.reindex(t//M*M-(k+1)*M).values)
 rows.append(d)
x=pd.concat(rows).sort_values('t')
x['eligible']=x.flat&~x.same
print(len(x),x.target.sum(),x.same.sum(),x.eligible.sum())
z=x[x.eligible];print(z.groupby('target')[['usd','parts','range_bp','n1','n3','n5','n10','usd10','r1','r5','r15','r60']].median().T.round(3))
print(z.groupby(pd.cut(z.n10,[0,1,2,4,9,10000]),observed=True).target.agg(['size','sum','mean']))
print('unique', (z[z.target].t+z[z.target].lag).nunique())
x.to_csv('events9.csv.gz',index=False)
