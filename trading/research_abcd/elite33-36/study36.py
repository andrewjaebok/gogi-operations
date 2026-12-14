import numpy as np,pandas as pd
B=300000;D=288*B
def ts(s):return pd.Timestamp(s).value//1000000
start=ts('2025-12-01');end=ts('2026-12-14')
coins='BTC ETH SOL XRP LINK DOGE'.split()
def read(path):
 return pd.read_csv(path+'.csv.gz',names='t o h l c v usd n buy'.split()).drop_duplicates().set_index('t')
idx=np.arange(ts('2024-09-30'),end,B)
bars={};bad=set()
for k in coins:
 a=pd.concat([read('test32/'+k),read('daily24/'+k),read('multi28/'+k)]+([read(('flow20/' if k=='BTC' else 'flow21/')+k)] if k in coins[:4] else [])).reindex(idx)
 bad.update(idx[a.n.isna()]//D)
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 bars[k]=a
print('bad days',len(bad),pd.to_datetime(sorted(bad),unit='D')[:8])
valid=~np.isin(idx//D,list(bad))
for a in bars.values():a.loc[~valid,:]=np.nan
closes=pd.DataFrame({k:a.c for k,a in bars.items()})
r=closes.pct_change(12,fill_method=None)
Z=ts('2026-12-01');A=ts('2024-10-01');V=ts('2025-10-01');N=ts('2026-11-01')
sets={};fr=r.median(axis=1)
for k,a in bars.items():
 c=a.c;turn=a.usd.rolling(6).sum()
 flow=(2*a.buy-a.usd).rolling(3).sum()
 ret15=c/c.shift(3)-1
 elig=(turn>=30000)&(r.count(axis=1)>=4)&c.notna()&(idx>=A-2*B)&(idx<Z-2*B)&((idx+2*B)%D<237*B)
 cond={'lag':(r[k]<fr-.005)&(ret15>0)&(fr>-.01),
 'pullback':(c>c.shift(48)*1.005)&(ret15<-.002)&(flow>0),
 'reversal':(flow>0)&(flow.shift(3)<0)&(ret15<0),
 'clock':((idx+2*B)%(6*B)==0)}
 if k in coins[:3]:
  ref=pd.read_csv('flow17/'+k+'cb.csv.gz',names=['t','ref']).set_index('t').ref.reindex(idx)
  ratio=ref/c
  cond['lead']=(ratio>1.002*ratio.shift().rolling(12).median())&(ref>ref.shift()*1.001)
 for rule,mask in cond.items():
  eligible=mask&elig
  if rule!='clock':eligible=eligible&~mask.shift(fill_value=False)
  s=np.flatnonzero(eligible)
  sets.setdefault(rule,[]).extend(zip(s,(-turn.values[s]),[k]*len(s)))
for key in sets:sets[key].sort()
sets['mix']=sorted(set(sets['lag']+sets['pullback']+sets['reversal']))
tapes={k:a[['o','h','l','c','usd']].values for k,a in bars.items()}
def run(key,dist,strict=False):
 out=[];busy=day=-1
 for i,negvol,k in sets[key]:
  j=i+2;d=idx[j]//D
  if d in bad or j<=busy:continue
  if d!=day:day=d;n=0
  if n>=5:continue
  a=tapes[k];p=a[i,3]*(1-dist)
  if dist:
   busy=j+2
   for u in range(j,j+3):
    o,h,l,_,amount=a[u]
    if np.isnan(o):continue
    if o<=p:break
    if l<p*(.999 if strict else 1) and (not strict or amount>=6000):
     j=u;break
   else:continue
   if o<=p or np.isnan(o):continue
  else:
   p=a[j,0]
   if np.isnan(p):continue
  for u in range(j,j+288-idx[j]%D//B):
   o,h,l,_,amount=a[u]
   if np.isnan(o):continue
   if u>=j+48:exitp=o;why='timeout';break
   if o>=p*1.02:exitp=p*1.02;why='target';break
   if l<=p*.995:exitp=min(p*.995,o);why='stop';break
   if (not dist or u>j) and h>=p*1.02:exitp=p*1.02;why='target';break
  else:exitp=p*.995;why='unpriced'
  busy=u;n+=1
  out.append([idx[j],idx[u],k,p,exitp,why,exitp/p-1,a[j,4]])
 return pd.DataFrame(out,columns='entry exit coin price exitprice reason gross turnover'.split())
def calc(y,s,e):
 g=y[y.entry.between(s,e-1)].copy()
 days=(e-s)//D-sum(s//D<=d<e//D for d in bad)
 for name,fee in [('net',.001),('stress',.0025),('low',.0004),('free',0)]:
  bal=1000;arr=[]
  for v in g.gross:
   pnl=min(bal/(1+fee/2),600)*(v-fee*(1+v/2))
   arr.append(pnl);bal+=pnl
  g[name]=arr
 agg=g.groupby(g.entry//D);cnt=agg.size();q=g.net;w=q[q>0];l=q[q<0]
 eq=np.r_[1000,1000+q.cumsum()]
 assert (g.entry//D==g.exit//D).all() and (g.entry.values[1:]>g.exit.values[:-1]).all() and (cnt<=5).all()
 return g,[days,len(g),len(cnt),sum(cnt>=2),len(w),q.sum(),g.stress.sum(),g.low.sum(),g.free.sum(),q.sum()-agg.net.sum().max(),g.stress.sum()-agg.stress.sum().max(),-w.mean()/l.mean(),-w.sum()/l.sum() if len(l) else np.nan,(np.maximum.accumulate(eq)-eq).max(),sum(g.reason=='unpriced'),sum(g.turnover<600)]
cols='days trades active multi wins net stress low free exbest stressExBest payoff pf drawdown unknown thin'.split()
def evaluate():
 rows=[];trades={}
 for key in sets:
  for bp in [0,20,45]:
   y=run(key,bp/10000);trades[key,bp]=y
   for period,s,e in [('fit',A,V),('test',V,N),('Nov',N,Z),('Oct',ts('2026-10-01'),N)]:
    if key=='lead' and period not in ['Nov','Oct']:continue
    rows.append([key,bp,period,*calc(y,s,e)[1]])
 z=pd.DataFrame(rows,columns=['rule','bp','period']+cols)
 fit=z[z.period=='fit']
 ok=fit[(fit.active>=.9*fit.days)&(fit.trades>=2*fit.days)]
 pick=(ok.sort_values('stressExBest',ascending=False) if len(ok) else fit.sort_values(['active','trades'],ascending=False)).iloc[0]
 print('pick',pick.rule,pick.bp)
 print(z[(z.rule==pick.rule)&(z.bp==pick.bp)].round(2).to_string(index=False))
 print(z[z.period=='test'][['rule','bp','trades','active','net','stress','payoff']].round(2).to_string(index=False))
 print(z[z.rule=='lead'][['period','bp','trades','net']])
 y=trades[pick.rule,pick.bp]
 g,_=calc(y,N,Z)
 g['inUTC']=pd.to_datetime(g.entry,unit='ms');g['outUTC']=pd.to_datetime(g.exit,unit='ms')
 g['balance']=1000+g.net.cumsum()
 g.round(7).to_csv('NovemberTrades.csv',index=False)
 a=g.groupby(g.inUTC.dt.day).net.agg(['size','sum']).reindex(range(1,31),fill_value=0)
 a['balance']=1000+a['sum'].cumsum()
 a.round(4).to_csv('NovemberDaily.csv')
 print(a.round(2).to_string(),sum(a['sum']>0))
 z.round(6).to_csv('results36.csv',index=False)
 if pick.bp:
  m=run(pick.rule,pick.bp/10000,True)
  for s,e in [(V,N),(N,Z)]:print('strict',calc(m,s,e)[1][:8])
if __name__=='__main__':evaluate()
