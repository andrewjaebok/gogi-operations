import glob,numpy as np,pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score
l=pd.read_csv('events9.csv.gz')
S=[];marks={}
for f in sorted(glob.glob('raw9/sec*.gz')):
 for coin,g in pd.read_csv(f).groupby('coin'):
  day=g.sec.iloc[0]//86400
  start=day*86400
  b=g.set_index('sec').reindex(np.arange(start,start+86400))
  p=b.lastpx.ffill(limit=3)
  marks[coin,day]=g.set_index('sec').lastpx
  times=np.arange(start+65,start+86400-5,5)
  for s in [1,-1]:
   v=l[(l.coin==coin)&(l.direction==s)&(l.day==day)].sort_values('t')
   ev=v.loc[v.usd>=1e5,'t'].values
   t=times*1000
   delta=np.r_[ev,10**15][ev.searchsorted(t)]-t
   ix=v.t.values.searchsorted(t);prev=v.t.values.searchsorted(t-60000)
   dollars=np.r_[0,v.usd.cumsum().values]
   z=pd.DataFrame(dict(t=t,coin=coin,side=s,y=delta<5000,prior=ix-prev,usd=np.log1p(dollars[ix]-dollars[prev]),btc=int(coin=='BTC')))
   for n in [10,60]:
    z['move'+str(n)]=-s*1e4*np.log(p.loc[times-1].values/p.loc[times-n-1].values)
    z['vol'+str(n)]=np.log1p(b.usd.fillna(0).rolling(n).sum().loc[times-1].values)
   S.append(z.dropna())
d=pd.concat(S).sort_values('t').reset_index(drop=True)
features=d.columns[4:].tolist()
cut=pd.Timestamp('2026-09-01').value//10**6
train=d.t<cut
model=HistGradientBoostingClassifier(max_iter=50,max_leaf_nodes=9,min_samples_leaf=150,l2_regularization=1,early_stopping=False,random_state=10)
model.fit(d.loc[train,features],d.y[train])
d['score']=model.predict_proba(d[features])[:,1]
q=d.score[train].quantile(.999)
test=d[~train]
print('training',sum(train),'test',len(test),'positive',sum(test.y),'base',test.y.mean(),'AP',average_precision_score(test.y,test.score),'threshold',q)
alerts=test[test.score>=q].sort_values(['t','score'],ascending=[True,False])
react=l[(l.t>=cut)&(l.usd>=1e5)&l.day.isin(test.t//86400000)].rename(columns={'direction':'side'}).sort_values('t')
out=[]
for name,g in [('predict',alerts),('react',react)]:
 cooldown={};end=0;count=hit=0
 for r in g.itertuples():
  k=r.coin,r.side
  if r.t<cooldown.get(k,0):continue
  cooldown[k]=r.t+60000;count+=1;hit+=int(getattr(r,'y',False))
  j=(int(r.t)+999)//1000+1
  if j<=end or j//86400!=(j+621)//86400:continue
  tape=marks[r.coin,j//86400]
  v=tape.reindex([j,j+36,j+77,j+621],method='bfill',tolerance=4).values
  if not np.isfinite(v).all():continue
  end=j+625
  ret=r.side*(np.dot(v[1:],[.33,.33,.34])/v[0]-1)
  out.append([name,r.t,r.coin,r.side,ret])
 print(name,count,hit)
z=pd.DataFrame(out,columns='rule t coin side gross'.split());z.to_csv('predict10.csv',index=False)
for name,g in z.groupby('rule'):
 for bp in [0,9,10,25]:
  q=600*(g.gross-bp/1e4)
  print(name,len(q),bp,sum(q>0),q.sum(),-q[q>0].mean()/q[q<0].mean())
