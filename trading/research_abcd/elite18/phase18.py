import numpy as np,pandas as pd,json,sys
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,brier_score_loss
B=300000;D=288*B
def date(s):return pd.Timestamp('2026-'+s).value//1000000
def read(k):
 a=pd.concat([pd.read_csv(f+'/'+k+'.csv.gz',names='t o h l c v usd n'.split()) for f in ['us13','raw14','tail14']]).set_index('t').sort_index().reindex(np.arange(date('01-01'),date('12-13'),B))
 assert set(a.index[a.n.isna()]//D)=={date('08-31')//D}
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 return a
def events(bars,start,end,delay=0):
 a=bars['BTC'];c=a.c;drop=c/c.shift(12)<=.99
 v=c.pct_change(fill_method=None)
 low=a.l.rolling(12).min()
 f=pd.DataFrame(dict(trend=c.shift(12)/c.shift(300)-1,
  volatility=v.rolling(12).std()/v.shift(12).rolling(288,min_periods=230).std(),
  volume=a.usd/a.usd.shift().rolling(24).median(),
  slowing=c/c.shift(3)-c.shift(3)/c.shift(6),
  bounce=c/low-1,support=c/a.l.shift(12).rolling(72,min_periods=65).min()-1,
  breadth=sum((b.c>b.c.shift()).astype(int) for b in bars.values()),
  hour=c/c.shift(12)-1),index=c.index).replace([np.inf,-np.inf],np.nan)
 last=0;rows=[]
 for t in c.index[drop&~drop.shift(fill_value=False)]:
  j=t+(2+delay)*B
  if j<start or j>=end or j//D==(date('08-31')//D) or j//D!=(j+48*B)//D or t-last<12*B:continue
  last=t
  for coin in sorted(bars,key=lambda k:(-bars[k].usd.loc[t-5*B:t].sum(),k)):
   b=bars[coin];p=b.o[j]
   if pd.isna(p):continue
   z=b.loc[j:(j//D+1)*D-1,['o','h','l']].dropna()
   for i,(o,h,l) in zip(z.index,z.values/p-1):
    if i>=j+48*B:r=o;why='time';break
    if o>=.02:r=.02;why='target';break
    if l<=-.005:r=min(o,-.005);why='stop';break
    if h>=.02:r=.02;why='target';break
   else:raise ValueError('unresolved')
   rows.append([j,i,coin,why,r,600*(r-.001*(1+r/2)),600*(r-.0025*(1+r/2)),*f.loc[t]])
   break
 return pd.DataFrame(rows,columns=['entry','exit','coin','reason','gross','net','stress',*f.columns])
def score(x,model=None):
 X=x.loc[:,'trend':'hour']
 if model is None:
  fit=x.entry<date('07-01')
  lo=X[fit].quantile(.01);hi=X[fit].quantile(.99)
  z=X[fit].clip(lo,hi,axis=1)
  mu=z.mean();sd=z.std()
  clf=LogisticRegression(C=.1).fit(((z-mu)/sd).fillna(0),x.net[fit]>0)
  model=[a.tolist() for a in [lo,hi,mu,sd,clf.coef_[0],clf.intercept_]]
 lo,hi,mu,sd,w,b=model
 x['prob']=1/(1+np.exp(-(((X.clip(lo,hi,axis=1)-mu)/sd).fillna(0).values@w+b[0])))
 return model
def replay(x):
 rules={'baseline':x.entry>0,'trend':x.trend>0,'volatility':x.volatility>1,'volume':x.volume>=2,'slowing':x.slowing>0,'bounce':x.bounce>=.003,'support':x.support.abs()<=.005,'breadth':x.breadth>=2,'prob40':x.prob>=.4,'adaptive':x.prob>=.35,'first':x.entry>0,'stopLoss':x.entry>0}
 out=[]
 for rule,ok in rules.items():
  busy=day=-1
  for r in x[ok].itertuples():
   if r.entry//D!=day:day=r.entry//D;n=0
   if r.entry<=busy or n>=2 or (rule=='adaptive' and n and r.prob<.45):continue
   busy=r.exit;n+=1
   if rule=='first' or (rule=='stopLoss' and r.net<=0):n=2
   out.append([rule,r.Index])
 y=pd.DataFrame(out,columns=['rule','id']).join(x,on='id')
 y['utc']=pd.to_datetime(y.entry,unit='ms')
 return y
def stats(y):
 q=y.net;d=q.groupby(y.entry//D).sum();s=y.stress.groupby(y.entry//D).sum()
 return [len(q),len(d),sum(q>0),q.sum(),s.sum(),q.sum()-d.max(),s.sum()-s.max(),-q[q>0].mean()/q[q<0].mean(),-q[q>0].sum()/q[q<0].sum() if (q<0).any() else np.nan]
def report(y):
 m=y.utc.dt.month
 rows=[]
 for period,test in [('fit',m<=6),('Q3',m.between(7,9)),('Oct',m==10),('Nov',m==11),('Dec',m==12),('week',y.entry>=date('12-06')),('late',m>=10)]:
  for rule,g in y[test].groupby('rule'):rows.append([period,rule,*stats(g)])
 return pd.DataFrame(rows,columns='period rule n days wins net stress exbest stressExBest payoff pf'.split())
if __name__=='__main__':
 bars={k:read(k) for k in ['BTC','ETH','SOL']}
 x=events(bars,date('01-02'),date('12-13'))
 model=score(x)
 json.dump(model,open('model18.json','w'))
 y=replay(x);d=report(y)
 pick=d.query("period=='Q3' and n>=15").sort_values('stressExBest',ascending=False).iloc[0].rule
 print('pick',pick)
 for m in ['Q3','late']:
  print(d[d.period==m].round(2).to_string(index=False))
 print(d[d.rule.isin(['baseline',pick,'adaptive'])&~d.period.isin(['Q3','late'])].round(2).to_string(index=False))
 for part in [x.entry.between(date('07-01'),date('10-01')-1),x.entry>=date('10-01')]:
  a=x[part];print(len(a),roc_auc_score(a.net>0,a.prob),brier_score_loss(a.net>0,a.prob),brier_score_loss(a.net>0,np.repeat((x.net[x.entry<date('07-01')]>0).mean(),len(a))))
 b=y[(y.rule=='baseline')&(y.entry>=date('12-01'))]
 assert np.allclose(b.net,pd.read_csv('december_capped.csv').net)
 y[y.rule.isin(['baseline',pick,'adaptive'])&(y.entry>=date('10-01'))].round(7).to_csv('ledger18.csv',index=False)
 d.round(6).to_csv('results18.csv',index=False)
