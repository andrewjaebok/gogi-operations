import pandas as pd,numpy as np,glob,sys
V=sys.argv[1]
M=60000;B=5*M;D=1440*M;start=1767225600000;end=1790812800000
idx=np.arange(start,end,B)
assets=['BTC','ETH','SOL']
liq=pd.concat([pd.read_csv(f) for f in glob.glob('r16658099436/liq*.gz')])
wallet=pd.concat([pd.read_csv(f+'counts12.csv') for f in ['early','main','peer']]).sort_values('t')
tapes={};bars={}
for c in assets:
 if V=='K':
  a=pd.concat([pd.read_csv(f,names='t o h l c v n'.split()) for f in glob.glob('check/2026*'+c+'.csv')])
  a=a.set_index(a.t*1000).sort_index();a['usd']=a.c*a.v
  b=a.groupby(a.index//B*B).agg(dict(o='first',h='max',l='min',c='last',usd='sum'))
 else:
  a=pd.read_csv('us13/'+c+'.csv.gz',names='t o h l c v usd n'.split()).set_index('t').sort_index()
  assert a.index.is_unique and len(a)==78516
  a=a[a.n>0];b=a
 tapes[c]=a[['o','h','l']].reindex(np.arange(start,end,M if V=='K' else B)).to_numpy()
 bars[c]=b.reindex(idx)
 print(c,len(a),len(b))
btc=bars['BTC'].c.ffill(limit=2)
signals=[];step=M if V=='K' else B
for coin,a in bars.items():
 c=a.c.ffill(limit=2);ma=c.ewm(span=20,adjust=False).mean();slow=c.ewm(span=50,adjust=False).mean()
 low=a.l.rolling(24,min_periods=20).min().shift()
 high=a.h.rolling(12,min_periods=10).max().shift()
 width=high/a.l.rolling(12,min_periods=10).min().shift()-1
 rules={}
 rules['breakout']=(width<=width.shift().rolling(2016,min_periods=1800).quantile(.25))&(c>high)
 rules['reclaim']=(a.l<low)&(c>low)&(c>a.o)
 rules['pullback']=(c/c.shift(48)>=1.01)&(ma>slow)&(c>ma)&(c.shift()<=ma.shift())
 if coin!='BTC':
  r=btc.shift()/btc.shift(13)-1
  rules['lag']=(r<=-.01)&(btc>btc.shift())&(c.shift()/c.shift(13)-1<=r-.005)
 x=liq[(liq.coin==coin)&(liq.side=='sell')&(liq.usd>=500000)].t
 hit=pd.Series(np.isin(idx,x//B*B),index=idx)
 rules['exhaustion']=hit.shift(fill_value=False)&~hit&(c>a.o)
 w=wallet[wallet.asset==coin]
 both=[]
 for code,other in [('W05','W14'),('W14','W05')]:
  t=w[w.code==code].t.values;u=w[w.code==other].t.values
  both.extend(t[t-np.r_[-10**14,u][u.searchsorted(t,side='right')]<=B])
 rules['pair']=pd.Series(np.isin(idx,np.array(both,dtype='int64')//B*B),index=idx)
 for name,cond in rules.items():
  last=0
  for t in idx[cond.fillna(False)]:
   if t-last<12*B:continue
   last=t
   signals.append((name,t+2*B,coin,a.usd.loc[t-B*5:t].sum()))
out=[];logged=[]
for rule in sorted(set(k[0] for k in signals)):
 busy=0
 for name,t,c,vol in sorted(signals):
  if name!=rule:continue
  if t//D==pd.Timestamp('2026-08-31').value//1000000//D:reason='gapday'
  elif t<=busy:reason='overlap'
  elif (t-2*B)//D!=(t+48*B)//D:reason='late'
  else:
   j=(t-start)//step;v=tapes[c][j:j+48*B//step+1]
   if not np.isfinite(v[0,0]) :reason='missing'
   else:
    v=v/v[0,0]-1
    for k,(o,h,l) in enumerate(v):
     if k==len(v)-1:
      ret=o;reason='time'
      if not np.isfinite(ret):
       future=tapes[c][j+k:j+k+min(B//step+1,(D-t%D)//step-k),0]
       ok=np.flatnonzero(np.isfinite(future))
       if len(ok):k+=ok[0];ret=future[ok[0]]/tapes[c][j,0]-1
       else:reason='unresolved'
      break
     if o>=.02:ret=.02;reason='target';break
     if l<=-.005:ret=min(o,-.005);reason='stop';break
     if h>=.02:ret=.02;reason='target';break
    busy=t+k*step
    if np.isfinite(ret):out.append([V,rule,c,t,busy,ret,reason,vol])
  logged.append([rule,reason])
print(pd.crosstab(*zip(*logged)))
d=pd.DataFrame(out,columns='venue rule asset entry exit ret reason prior_usd'.split())
d.to_csv(V+'13.csv',index=False)
