import pandas as pd,numpy as np,glob
B=300000;D=86400000;idx=np.arange(1767225600000,1797120000000,B)
w=pd.concat([pd.read_csv(f+'counts12.csv') for f in ['early','main']]).query("code=='W05'")
L=pd.concat([pd.read_csv(f) for f in glob.glob('r16658099436/liq*gz')+glob.glob('raw14/liq*gz')])

sets=[]
for i,c in enumerate(['BTC','ETH','SOL']):
 a=pd.concat([pd.read_csv(f+'/'+c+'.csv.gz',names='t o h l c v usd n'.split()) for f in ['us13','raw14','tail14']]).set_index('t').sort_index()
 print(c,len(a),a.index.max(),a.index.duplicated().sum())
 a=a.reindex(idx)
 gaps=np.unique(idx[a.n.isna()]//D)
 print('gap days',pd.to_datetime(gaps,unit='D'))
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 p=a.c.ffill(limit=2)
 f=pd.DataFrame(index=idx)
 for n in [1,3,6,12]:
  f['r'+str(n*5)]=100*(p/p.shift(n)-1)
  f['rng'+str(n*5)]=100*(a.h.rolling(n,min_periods=1).max()/a.l.rolling(n,min_periods=1).min()-1)
 f['vol']=np.log1p(a.usd.rolling(3).sum());f['surge']=f.vol-np.log1p(a.usd.shift(3).rolling(12).sum()/4)
 f['noise']=f.r5.rolling(12,min_periods=8).std()
 f['asset']=i;f['hour']=idx%D//3600000
 if i==0:btc=f[['r5','r15','r60','rng60']].add_prefix('btc')
 f=f.join(btc)
 for side in ['buy','sell']:
  q=L[(L.coin==c)&(L.side==side)]
  u=q.groupby(q.t//B*B).usd.sum().reindex(idx,fill_value=0)
  for k in [1,3,12]:f[side+str(k)]=np.log1p(u.rolling(k).sum())
 t=w[w.asset==c].t.values
 f['w05']=pd.Series(np.isin(idx,t//B*B),index=idx).rolling(3).max()
 f=f.shift(2)
 f['day']=idx//D
 f['entry']=idx
 f['symbol']=c
 ids=np.flatnonzero((idx%D>=2*B)&(idx%D<240*B)&~np.isin(idx//D,gaps)&a.o.notna().values)
 f=f.iloc[ids].copy()
 n=len(ids);base=a.o.values[ids];stop=np.full(n,48);sr=np.full(n,-.005)
 first={k:np.full(n,48) for k in [1,2,3,5]}
 for j in range(48):
  o,h,l=(a[col].values[ids+j]/base-1 for col in ['o','h','l'])
  for k in first:
   m=(first[k]==48)&(h>=k/100)
   first[k][m]=j
  hit=(stop==48)&(l<=-.005)
  sr[hit]=np.minimum(-.005,o[hit]);stop[hit]=j
 for k,tp in first.items():
  f['reach'+str(k)]=tp<48
  gap=a.o.values[ids+np.minimum(tp,47)]/base-1
  f['hit'+str(k)]=(tp<stop)|((tp==stop)&(tp<48)&(gap>=k/100))
 j=np.minimum(first[2],stop)
 timeout=a.o.groupby(a.index//D).bfill()
 ext=pd.Series(np.where(a.o.notna(),idx,np.nan),index=idx).groupby(idx//D).bfill()
 f['ret']=np.where(f.hit2,.02,np.where(stop<48,sr,timeout.values[ids+48]/base-1))
 f['end']=np.where(j<48,idx[ids+j],ext.values[ids+48])
 f['exit']=np.select([f.hit2,stop<48],['target','stop'],default='time')
 sets.append(f)
x=pd.concat(sets).sort_index()
x['phase']=np.where(x.entry<1782864000000,'fit',np.where(x.entry<1790812800000,'Q3','check'))
print('missing exits',x.ret.isna().sum())
x.loc[x.entry>=1794960000000,'phase']='tail'
x.to_pickle('tail14.pkl')
fields=['reach1','hit1','reach2','hit2','reach3','hit3','reach5','hit5']
print(x.groupby('symbol')[fields].mean().round(4))
x.groupby(['phase','symbol'])[fields].agg(['size','sum','mean']).to_csv('tailfreq14.csv')
