from phase18 import *
import glob
bars={k:read(k) for k in ['BTC','ETH','SOL']}
a=bars['BTC'];c=a.c
x=events(bars,date('01-02'),date('12-13'))
score(x,json.load(open('model18.json')))
delayed=events(bars,date('01-02'),date('12-13'),1)
late={r.entry-B:r for r in delayed.itertuples()}
t=x.entry-2*B
f=pd.DataFrame({str(k):t.map(c/c.shift(k)-1) for k in [1,3,6,12,48,144,288]})
f[['support','bounce']]=x[['support','bounce']]
x['state']=np.select([x.support<0,t.map(a.l.rolling(12).min()<a.l.shift(12).rolling(72).min())],['broken','reclaimed'],'held')
x['trendState']=np.select([f['288']>.01,f['288']<-.01],['up','down'],'sideways')
x['green']=(t+B).map(c)>t.map(c)
liq=pd.concat([pd.read_csv(k) for k in glob.glob('r16658099436/liq*gz')+glob.glob('raw14/liq*gz')]).query("coin=='BTC' and side=='sell'")
l=liq.groupby('t').usd.sum().sort_index()
x['liq']=['unknown' if i+B>l.index.max() else 'large' if l.loc[i-2*B:i+B-1].max()>=500000 else 'other' for i in t]
x['target']=x.reason=='target'
mask=x.entry>=date('07-01')
for i in x.index[mask]:
 past=x.entry//D<x.entry[i]//D
 u=f[past]
 mu=u.mean();dist=(((u.fillna(mu)-f.loc[i].fillna(mu))/u.std())**2).sum(axis=1)
 near=x.loc[dist.sort_values().index].drop_duplicates(subset=['entry']) 
 near=near[~(near.entry//D).duplicated()]
 for n in [15,25,40]:x.loc[i,'match'+str(n)]=near.head(n).net.mean()
 x.loc[i,'forecast']=near.head(25).target.mean()
 x.loc[i,'prior']=x.target[past].mean()
x=x[mask].copy()
out=[]
for rule in ['baseline','adaptive','held','reclaimed','broken','confirm','match15','match25','match40','switch']:
 busy=0;day=-1
 for r in x.itertuples():
  if r.entry//D!=day:day=r.entry//D;n=0
  if n>=2:continue
  adapt=r.prob>=(.45 if n else .35)
  if rule=='adaptive' and not adapt:continue
  if rule in ['held','reclaimed','broken'] and r.state!=rule:continue
  if rule.startswith('match') and getattr(r,rule)<=0:continue
  if rule=='switch' and (r.match25<=0 or (r.state=='broken' and not adapt)):continue
  wait=rule=='confirm' or (rule=='switch' and r.state=='reclaimed')
  z=late.get(r.entry) if wait else r
  if z is None or (wait and not r.green) or r.entry<=busy:continue
  n+=1;busy=z.exit
  out.append([rule,z.entry,z.coin,z.reason,z.net,z.stress,r.state,r.forecast,r.match25])
y=pd.DataFrame(out,columns='rule entry coin reason net stress state forecast match25'.split())
y['utc']=pd.to_datetime(y.entry,unit='ms')
m=y.utc.dt.month
rows=[]
for p,cut in [('all',m>0),('Q3',m<10),('late',m>=10),('Dec',m==12),('week',y.entry>=date('12-06')),('Dec7to12',y.entry>=date('12-07'))]:
 for k,g in y[cut].groupby('rule'):rows.append([p,k,*stats(g)])
d=pd.DataFrame(rows,columns='period rule n days wins net stress exbest stressExBest payoff pf'.split())
print(d[d.period.eq('all')].round(2).to_string(index=False))
print(d.pivot(index='rule',columns='period',values='net').round(2))
for h in ['state','trendState','liq']:
 print(x.groupby(h).agg({'target':['sum','mean','size'],'net':'mean'}))
for k in ['forecast','prior']:print(k,brier_score_loss(x.target,x[k]),roc_auc_score(x.target,x[k]))
print('na',f[mask].isna().sum().sum())
print(x.groupby(x.match25>0).agg({'net':['mean','size'],'target':'mean'}))
d.round(6).to_csv('results19.csv',index=False)
x.round(7).to_csv('signals19.csv',index=False)
y[y.rule.isin(['match25','switch','confirm'])].round(7).to_csv('ledger19.csv',index=False)
