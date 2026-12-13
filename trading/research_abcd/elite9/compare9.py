import pandas as pd,numpy as np,glob
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score as ap
x=pd.read_csv('events9.csv.gz').sort_values('t').reset_index(drop=True)
x['btc']=x.coin.eq('BTC').astype(int)
x['hour']=x.t//3600000%24
split=pd.Timestamp('2026-09-01').value//10**6
train=x.eligible&(x.t<split)
test=x.eligible&(x.t>=split)
a=['usd','parts','range_bp','btc','direction']
b=[k+str(n) for n in [1,3,5,10] for k in ['n','usd']]
c=['r1','r5','r15','r60']
scores={'size':x.usd.to_numpy(),'count':x.parts.to_numpy()}
for name,cols in [('print',a),('cluster',a+b),('price',a+c),('full',a+b+c)]:
 h=HistGradientBoostingClassifier(max_iter=60,max_leaf_nodes=7,min_samples_leaf=100,l2_regularization=2,early_stopping=False,random_state=9)
 h.fit(x.loc[train,cols],x.target[train])
 scores[name]=h.predict_proba(x[cols])[:,1]
def alerts(mask,s,q):
 end={};ix=[]
 for i in np.flatnonzero(mask&(s>=q)):
  r=x.iloc[i];key=(r.coin,r.direction)
  if r.t>=end.get(key,0):
   end[key]=r.t+10000;ix.append(i)
 return x.loc[ix]
out=[]
for name,s in scores.items():
 q=np.quantile(s[train],.99)
 for tag,mask in [('train',train),('test',test)]:
  g=alerts(mask,s,q);v=g[g.target]
  out.append([name,tag,mask.sum(),x.target[mask].sum(),ap(x.target[mask],s[mask]),q,len(g),len(v),v[['coin','t']].assign(start=v.t+v.lag).drop_duplicates(['coin','start']).shape[0],g.target.mean()])
z=pd.DataFrame(out,columns='model period n targets AP threshold alerts hits unique_hits precision'.split())
print(z.round(5).to_string(index=False));z.to_csv('scores9.csv',index=False)
best=z[z.period=='train'].nlargest(1,'AP').iloc[0]
g=alerts(x.t>=split,scores[best.model],best.threshold)
print('all signals',len(g))
m=pd.read_csv('minutes/market.csv.gz')
markets={k:v.set_index('t').sort_index() for k,v in m.groupby('coin')}
end=0;trades=[]
for r in g.itertuples():
 j=r.t//60000*60000+120000
 if j<=end or j//86400000!=(j+7200000)//86400000:continue
 v=markets[r.coin].loc[j:j+7200000,['o','h','l','c']].to_numpy()
 if len(v)!=121 or not np.isfinite(v).all():continue
 v=r.direction*(v/v[0,0]-1)
 for i,(o,h,l,c0) in enumerate(v):
  if i==120:ret=o;break
  if o>=.019:ret=.019;break
  if o<=-.005:ret=o;break
  if i==15 and v[14,3]<0:ret=o;break
  if min(h,l)<=-.005:ret=-.005;break
  if max(h,l)>=.019:ret=.019;break
 end=j+i*60000
 trades.append([r.t,j,r.coin,r.direction,i,ret])
d=pd.DataFrame(trades,columns='t entry asset direction minutes ret'.split())
d.to_csv('replay9.csv',index=False)
for bp in [10,25]:
 q=600*(d.ret-bp/1e4)
 print(best.model,bp,len(q),sum(q>0),q.sum(),-q[q>0].mean()/q[q<0].mean())
