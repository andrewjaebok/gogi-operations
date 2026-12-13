import numpy as np,pandas as pd,glob
from sklearn.metrics import average_precision_score
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
M=60000
def tm(t):return pd.Timestamp(t).value//10**6
D=pd.read_csv('audit7.csv')
L=pd.concat([pd.read_csv(f) for f in glob.glob('l8/*.gz')])
m=pd.read_csv('minutes/market.csv.gz')
idx=np.arange(tm('2026-01-01'),tm('2026-11-18'),M)
a={k:v.set_index('t').reindex(idx) for k,v in m.groupby('coin') if k in ['BTC','ETH']}
sets=[]
for coin,b in a.items():
 c=b.c
 mid=(b.h+b.l+c)/3
 atr=pd.concat([b.h-b.l,(b.h-c.shift()).abs(),(b.l-c.shift()).abs()],axis=1).max(axis=1).rolling(14).mean()
 for sign in [1,-1]:
  d=D[(D.asset==coin)&(D.side==sign)]
  liq=L[(L.coin==coin)&(L.side==('sell' if sign==1 else 'buy'))]
  lv=liq.groupby(liq.t//M*M).usd.sum().reindex(idx,fill_value=0)
  z=pd.DataFrame(index=idx)
  for n in [1,5,15,60]:z['r'+str(n)]=-sign*np.log(c/c.shift(n))*10000
  z['ema']=-sign*np.log(c/c.ewm(span=60).mean())*10000
  z['band']=-sign*(c-c.rolling(20).mean())/c.rolling(20).std().clip(lower=.00001)
  z['atr']=-sign*(c-c.rolling(60).mean())/atr.clip(lower=.0001)
  z['vwap']=-sign*np.log(c/((mid*b.v).rolling(60).sum()/b.v.rolling(60).sum()))*10000
  z['vol']=np.log1p(b.v/b.v.rolling(60).mean())
  z['liq']=np.log1p(lv.rolling(5).sum())
  peer=a['ETH' if coin=='BTC' else 'BTC'].c
  z['peer']=-sign*np.log(peer/peer.shift(15))*10000
  z=z.shift(1)
  z['y']=z.index.isin(d.first_ms//M*M).astype(int);z['coin']=coin;z['sign']=sign
  sets.append(z.dropna())
x=pd.concat(sets,axis=0).sort_index()
train=(x.index>=tm('2026-05-01'))&(x.index<tm('2026-09-01'))&~((x.index>=tm('2026-08-15'))&(x.index<tm('2026-08-20')))
test=x.index>=tm('2026-09-01')
core=['r1','r5','r15','r60','vol']
scores={k:x[k].to_numpy() for k in ['r60','r15','band','atr','ema','vwap','liq']}
fit=train&((x.y==1)|(np.random.default_rng(701).random(len(x))<.05))
for tag,cols in [('shock',core),('peer_plus',core+['peer']),('liq_plus',core+['peer','liq'])]:
 model=make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',max_iter=500))
 model.fit(x.loc[fit,cols],x.y[fit])
 scores[tag]=model.decision_function(x[cols])
 print(tag,model[1].coef_.round(3))
out=[]
for tag,s in scores.items():
 threshold=np.quantile(s[train],.999)
 for label,mask in [('fit',train),('test',test)]:
  y=x.y.to_numpy()[mask];ss=s[mask];hit=(ss>=threshold)
  out.append([tag,label,len(y),y.sum(),average_precision_score(y,ss),hit.sum(),y[hit].sum(),y[hit].mean(),threshold])
r=pd.DataFrame(out,columns='model split rows positive AP signals hits precision threshold'.split())
r.to_csv('rank8.csv',index=False)
print(r.round(6).to_string(index=False))
trades=[]
for tag in [r[(r.split=='fit')&~r.model.str.contains('liq')].nlargest(1,'AP').model.iloc[0],r[r.split=='fit'].nlargest(1,'AP').model.iloc[0]]:
 if tag in [v[0] for v in trades]:continue
 s=scores[tag];q=np.quantile(s[train],.999)
 for label,mask in [('sep_nov',test),('jan_apr',x.index<tm('2026-05-01'))]:
  if 'liq' in tag and label=='jan_apr':continue
  end=0
  for i in np.flatnonzero(mask&(s>=q)):
   j=x.index[i]+M
   if j<=end or j//86400000!=(j+120*M)//86400000:continue
   row=x.iloc[i]
   v=a[row.coin].loc[j:j+120*M,['o','h','l','c']].to_numpy()
   if len(v)!=121 or not np.isfinite(v).all():continue
   v=row.sign*(v/v[0,0]-1)
   for k,(o,h,l,c) in enumerate(v):
    if k==120:ret=o;break
    if o>=.019:ret=.019;break
    if o<=-.005:ret=o;break
    if k==15 and v[14,3]<0:ret=o;break
    if min(h,l)<=-.005:ret=-.005;break
    if max(h,l)>=.019:ret=.019;break
   end=j+k*M
   trades.append([tag,label,j,row.coin,row.sign,k,ret])
t=pd.DataFrame(trades,columns='model period ms asset side minutes gross'.split())
t.to_csv('replay8.csv',index=False)
for key,g in t.groupby(['model','period']):
 for bp in [10,25]:
  q=600*(g.gross-bp/1e4)
  print(key,bp,len(q),sum(q>0),q.sum(),-q[q>0].mean()/q[q<0].mean())
