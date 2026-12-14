import numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
B=300000;D=288*B
def ts(s):return pd.Timestamp(s).value//1000000
cut=ts('2026-10-01');gap=ts('2026-08-31')
coins='BTC ETH SOL XRP LINK DOGE'.split()
def read(path):
 return pd.read_csv(path+'.csv.gz',names='t o h l c v usd n buy'.split()).drop_duplicates().set_index('t')
rows=[];missing=[]
for k in coins:
 a=read('daily24/'+k)
 if k in coins[:4]:a=pd.concat([a,read(('flow20/' if k=='BTC' else 'flow21/')+k)])
 idx=np.r_[np.arange(ts('2025-03-31'),ts('2025-07-01'),B),np.arange(ts('2026-06-30'),ts('2026-12-14'),B)]
 a=a.reindex(idx)
 assert set(idx[a.n.isna()]//D)=={gap//D}
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 c=a.c;ret=c/c.shift(12)-1;usd=a.usd.rolling(6).sum()
 flow=(2*a.buy-a.usd).rolling(6).sum()/usd
 high=a.h.shift().rolling(12,min_periods=8).max()
 feats=pd.DataFrame(dict(r=ret,fast=c/c.shift(3)-1,trend=c/c.shift(48)-1,flow=flow,volume=np.log1p(usd),bounce=c/a.l.rolling(12,min_periods=6).min()-1,noise=c.pct_change(fill_method=None).rolling(12,min_periods=6).std())).fillna(0).values
 flags={}
 for bp in [100,50,25]:
  down=ret<=-bp/10000
  flags[str(bp)]=down&~down.shift(fill_value=False)&(flow>0)
 flags['break']=(c>high)&(flow>0)
 flags['clock']=(idx+2*B)%(72*B)==0
 tape=a[['o','h','l']].values
 for key,flag in flags.items():
  last=0
  for s in np.flatnonzero(flag&(usd>=30000)):
   j=idx[s]+2*B
   if j<ts('2025-04-01') or ts('2025-07-01')<=j<ts('2026-07-01') or j//D==gap//D or j//D!=(j+48*B)//D or j-last<12*B:continue
   if j>=ts('2026-12-14'):continue
   last=j;pos=s+2;p=tape[pos,0]
   if not np.isfinite(p):continue
   for h,(o,hi,lo) in enumerate(tape[pos:pos+288-j%D//B]/p-1):
    if not np.isfinite(o):continue
    if h>=48:r=o;break
    if o>=.02:r=.02;break
    if lo<=-.005:r=min(-.005,o);break
    if hi>=.02:r=.02;break
   else:missing.append((k,key,j));continue
   rows.append([k,key,j,j+h*B,usd.iloc[s],r,600*(r-.001*(1+r/2)),600*(r-.0025*(1+r/2)),*feats[s]])
x=pd.DataFrame(rows,columns='coin rule entry exit turnover gross net stress r fast trend flow volume bounce noise'.split())
print('unresolved',len(missing))
a=x[x.rule=='50'].copy();a['score']=np.nan
for coin,g in a.groupby('coin'):
 train=g.entry.between(ts('2026-07-01'),cut-1)
 print(coin,train.sum())
 if train.sum()<20 or g.net[train].gt(0).nunique()<2:continue
 X=g.loc[:,'r':'noise']
 model=make_pipeline(StandardScaler(),LogisticRegression(C=.1)).fit(X[train],g.net[train]>0)
 a.loc[g.index,'score']=model.predict_proba(X)[:,1]
sets={**dict(tuple(x.groupby('rule'))),'model':a[a.score>=.4],'SOLmodel':a[(a.score>=.4)&(a.coin=='SOL')],'SOL':a[a.coin=='SOL']}
stats=[];led=[]
for key,g in sets.items():
 busy=day=-1;ids=[]
 for r in g.sort_values(['entry','turnover','coin'],ascending=[True,False,True]).itertuples():
  if day!=r.entry//D:day=r.entry//D;n=0
  if n>=4 or r.entry<=busy:continue
  ids.append(r.Index);busy=r.exit;n+=1
 y=g.loc[ids].copy();y['method']=key
 led.append(y)
 for label,start,end in [('prior','2025-04-01','2025-07-01'),('recent','2026-10-01','2026-12-14'),('month','2026-12-01','2026-12-14'),('week','2026-12-07','2026-12-14')]:
  b=y[y.entry.between(ts(start),ts(end)-1)]
  q=b.net;days=(ts(end)-ts(start))//D;by=q.groupby(b.entry//D);freq=by.size()
  loss=q[q<0];win=q[q>0]
  stats.append([key,label,days,len(q),days-len(freq),sum(freq==1),sum(freq>=2),len(win),q.sum(),b.stress.sum(),q.sum()-by.sum().max(),-win.mean()/loss.mean(),-win.sum()/loss.sum() if len(loss) else None,sum(b.exit-b.entry>48*B)])
z=pd.DataFrame(stats,columns='method period days n zero one multi wins net stress exbest payoff pf lateExits'.split())
z.round(6).to_csv('daily24.csv',index=False)
print(z[z.period.isin(['prior','recent'])].round(2).to_string(index=False))
print(z.pivot(index='method',columns='period',values='net').round(2))
l=pd.concat(led)
assert (l.entry//D==l.exit//D).all()
l[l.entry>=ts('2026-12-01')][['method','entry','exit','coin','net','stress']].round(6).to_csv('month24.csv',index=False)
for method in ['50','break']:
 a=l[(l.method==method)&(l.entry>=ts('2026-12-01'))].copy()
 print(method,a.gross.sum()*600)
 print(a.groupby(pd.to_datetime(a.entry,unit='ms').dt.day).net.agg(['size','sum']).round(2))
print('max minutes',((l.exit-l.entry)/60000).max())
