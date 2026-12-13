import numpy as np,pandas as pd,glob
M=60000;D=1440
start=pd.Timestamp('2026-01-01').value//10**6
end=pd.Timestamp('2026-10-01').value//10**6
idx=np.arange(start,end,M)
assets=['BTC','ETH','SOL']
market={}
for c in assets:
 b=pd.concat([pd.read_csv(f,names='t o h l c v n'.split()) for f in glob.glob('check/2026*'+c+'.csv')])
 market[c]=b.set_index(b.t*1000).reindex(idx)[['o','h','l','c']].to_numpy()
l=pd.concat([pd.read_csv(f) for f in glob.glob('r16658099436/liq*.gz')]).sort_values('t')
w=pd.read_csv('audit7.csv')
signals=[]
for size in [100000,500000,1000000]:
 last={}
 for r in l[l.usd>=size].itertuples():
  key=r.coin,r.side
  if r.t-last.get(key,0)<60*M:continue
  signals.append(('L'+str(size//1000),r.coin,1 if r.side=='sell' else -1,r.t))
  last[key]=r.t
for r in w.itertuples():
 signals.append(('first',r.asset,r.side,r.first_ms))
 if pd.notna(r.cross_ms):
  signals.append(('million',r.asset,r.side,int(r.cross_ms)))
  if -r.side*r.BTC60>=1:signals.append(('deep',r.asset,r.side,int(r.cross_ms)))
paths=[];trades=[]
for rule,c,s,t in sorted(signals,key=lambda x:x[3]):
 i=(t-start)//M
 if i<0 or i>=len(idx):continue
 phase='early' if i<120*D else 'train' if i<243*D else 'sep'
 b=market[c]
 for mode in ['reverse','confirm','trend']:
  j=i+2
  if mode=='confirm':
   found=False
   for k in range(i+1,min(i+6,len(idx))):
    if s*(b[k,3]-b[k-1,1 if s==1 else 2])>0:
     j=k+2;found=True;break
   if not found:continue
  if (j+240)//D!=i//D or not np.isfinite(b[j,0]):continue
  sign=-s if mode=='trend' else s
  v=sign*(b[j:j+241,:3]/b[j,0]-1)
  if mode=='reverse':
   high=np.fmax.accumulate(np.fmax(v[:,1],v[:,2]))
   paths.append([rule,c,s,t,phase,*high[[4,14,29,59,119,239]]])
  stop=np.flatnonzero(np.minimum(v[:240,1],v[:240,2])<=-.005)
  tp=np.flatnonzero(np.maximum(v[:240,1],v[:240,2])>=.02)
  k=min(stop[0] if len(stop) else 240,tp[0] if len(tp) else 240)
  if k==240:
   z=np.flatnonzero(np.isfinite(b[j+240:min((i//D+1)*D,j+246),0]))
   if not len(z):continue
   k+=z[0];ret=sign*(b[j+k,0]/b[j,0]-1);reason='time'
  elif v[k,0]>=.02 or v[k].min()>-.005:ret=.02;reason='target'
  else:ret=min(v[k,0],-.005);reason='stop'
  trades.append([rule,c,sign,t,phase,mode,j,j+k,ret,reason])
p=pd.DataFrame(paths,columns='rule asset side t phase m5 m15 m30 m60 m120 m240'.split())
out=[]
for key,g in p.groupby(['rule','asset','side','phase']):
 for col in p.columns[5:]:
  out.append([*key,col,len(g),*[(g[col]>=x).mean() for x in [.01,.02,.03,.05]]])
pd.DataFrame(out,columns='rule asset side phase horizon n reach1 reach2 reach3 reach5'.split()).to_csv('reach11.csv',index=False)
x=pd.DataFrame(trades,columns='rule asset side t phase mode j end ret reason'.split()).sort_values(['j','t'])
x.to_csv('all11.csv',index=False)
def admit(g):
 end=-1;sel=[]
 for r in g.itertuples():
  if r.j>end:sel.append(r.Index);end=r.end
 return g.loc[sel]
def score(g,bp):
 fee=bp/1e4
 q=min(600,5/(.005+fee*1.003))*(g.ret-fee*(1+g.side*g.ret/2))
 day=q.groupby(g.j//D).sum()
 return [len(g),len(day),q.sum(),q.gt(0).mean(),-q[q>0].mean()/q[q<0].mean(),(-q[q>0].sum()/q[q<0].sum() if min(q)<0 else np.nan),q.sum()-day.max(),q.min(),sum(q< -5),sum(g.reason=='target')]
out=[]
for key,g in x.groupby(['rule','side','mode']):
 for c in ['all',*assets]:
  a=admit(g if c=='all' else g[g.asset==c])
  if a.empty:continue
  for period in ['total',*a.phase.unique()]:
   h=a if period=='total' else a[a.phase==period]
   for bp in [4,10,25,80,160]:out.append([*key,c,period,bp,*score(h,bp)])
z=pd.DataFrame(out,columns='rule side mode asset period bp n days net win payoff PF exbest worst over5 targets'.split())
z.round(6).to_csv('scores11.csv',index=False)
print(z.query('side==1 and asset=="all" and period=="total" and bp==10').round(3).to_string(index=False))
print(z.query('period=="total" and bp==10 and net>0 and payoff>=2 and n>=20').round(3).to_string(index=False))
print(p.query('rule=="L1000" and side==1').groupby('asset').m240.agg(['size',lambda x:sum(x>=.02)]))
