from study36 import *
from sklearn.ensemble import HistGradientBoostingRegressor
# Every half hour, rank liquid assets by estimated after-cost return.
samples=[]
for coin,a in bars.items():
 c=a.c
 f=pd.DataFrame(index=idx)
 for n in [3,12,48,288]:
  f['rel'+str(n)]=c/c.shift(n)-closes.BTC/closes.BTC.shift(n)
  f['change'+str(n)]=c/c.shift(n)-1
  low=a.l.rolling(n).min();high=a.h.rolling(n).max()
  f['range'+str(n)]=high/low-1
  f['position'+str(n)]=(c-low)/(high-low)
  vol=a.usd.rolling(n).sum()
  f['vol'+str(n)]=np.log1p(vol)
  f['flow'+str(n)]=2*a.buy.rolling(n).sum()/vol-1
 f['breadth']=(r>0).sum(axis=1)
 f['hour']=idx%D//3600000
 f['coin']=coins.index(coin)
 f['dollar']=a.usd.rolling(6).sum()
 features=f.columns.tolist()
 ids=np.where((idx>=A-2*B)&(idx<Z-2*B)&((idx+2*B)%(6*B)==0)&((idx+2*B)%D<237*B)&(f.dollar>=30000)&c.notna())[0]
 u=f.iloc[ids].copy()
 u['entry']=idx[ids]+2*B
 u['asset']=coin
 samples.append(u)
samp=pd.concat(samples,ignore_index=True).sort_values(['entry','asset'])
raw=[]
for coin,g in samp.groupby('asset'):
 a=tapes[coin]
 for i,j in zip(g.index,g.entry):
  pos=(j-idx[0])//B
  p=a[pos,0]
  if not np.isfinite(p):continue
  for u in range(pos,pos+288-j%D//B):
   o,h,l=a[u,:3]
   if np.isnan(o):continue
   if u>=pos+48:q=o;why='time';break
   if o>=p*1.02:q=p*1.02;why='target';break
   if l<=p*.995:q=min(o,p*.995);why='stop';break
   if h>=p*1.02:q=p*1.02;why='target';break
  else:q=p*.995;why='unpriced'
  raw.append((i,idx[u],q/p-1,why,a[pos,4]))
samp=samp.join(pd.DataFrame(raw,columns=['id','exit','gross','reason','turnover']).set_index('id'))
train=samp[(samp.entry<V)&samp.gross.notna()]
model=HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=10,min_samples_leaf=200,l2_regularization=10,random_state=36,early_stopping=False)
model.fit(train[features],600*(train.gross-.001*(1+train.gross/2)))
test=samp[samp.entry>=V].copy()
test['estimate']=model.predict(test[features])
best=test.sort_values(['entry','estimate'],ascending=[True,False]).drop_duplicates('entry')
rows=[]
for threshold in [-100,0,.5,1]:
 busy=day=-1;sel=[]
 for z in best.itertuples():
  if z.entry//D!=day:day=z.entry//D;n=0
  if n>=5 or z.entry<=busy or z.estimate<=threshold or not np.isfinite(z.gross):continue
  sel.append(z.Index);busy=z.exit;n+=1
 out=best.loc[sel]
 for lab,s,e in [('test',V,N),('Nov',N,Z)]:
  g,a=calc(out,s,e);rows.append([threshold,lab,*a])
  if lab=='Nov' and threshold==0:
   g['utc']=pd.to_datetime(g.entry,unit='ms')
   g[['utc','asset','estimate','reason','net','stress']].to_csv('ScannerNov.csv',index=False)
z=pd.DataFrame(rows,columns=['threshold','period',*cols])
print(z.round(2).to_string(index=False));z.round(6).to_csv('scannerResults.csv',index=False)
