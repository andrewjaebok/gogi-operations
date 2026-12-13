import pandas as pd,numpy as np,glob
out=[];scaled=[]
for f in sorted(glob.glob('iv/w*.gz')+glob.glob('late/w*.gz')):
 w=pd.read_csv(f,dtype={'order_id':'uint64'}).sort_values(['coin','t','order_id'],kind='stable')
 if w.empty:continue
 tape=pd.read_csv(f.replace('/w','/p'))
 for coin,a in w.groupby('coin'):
  if coin not in ['BTC','ETH']:continue
  p=tape[tape.coin==coin].sort_values('sec')
  tick=np.r_[p.sec.to_numpy()*1000,10**16];px=np.r_[p.mid.to_numpy(),np.nan]
  for k,g in a.groupby(a.s.eq(0).cumsum()):
   if k==0:continue
   r=g.iloc[0];z=g.iloc[-1]
   if abs(z.s+z.sign_*z.q)>1e-7:continue
   t=g.t.to_numpy(dtype=np.int64);q=(g.q*g.sign_).to_numpy();enter=g.sign_.to_numpy()==r.sign_
   price=g.p.to_numpy()
   cost=q[enter]@price[enter]*r.sign_
   row=dict(ms=t[0],end=t[-1],asset=coin,side=r.sign_,fills=len(t),cost=cost,fee=g.fee.sum()/cost,record=g.realized.sum()/cost)
   for lag in [0,1,5,15,30]:
    if lag:
     j=tick.searchsorted(t+1000*lag)
     v=np.where(tick[j]<t+lag*1000+5000,px[j],np.nan)
    else:v=price
    row['gross'+str(lag)]=-q@v/cost
    row['turn'+str(lag)]=abs(q)@v/cost
    if lag==1:
     row['entry_drag']=q[enter]@(v-price)[enter]/cost
     row['exit_drag']=q[~enter]@(v-price)[~enter]/cost
     row['max_delay']=(tick[j]-t).max()/1000
     row['last_mark']=tick[j].max()
     row['noadd']=r.sign_*(v[-1]/v[0]-1)
     row['min_order']=g.assign(val=price*abs(q)).groupby('order_id').val.sum().min()/cost*600
     row['first_usd']=abs(q[t==t[0]])@price[t==t[0]]/10000
   out.append(row)
d=pd.DataFrame(out).sort_values('ms')
d['pick']=False;end=0
for r in d.itertuples():
 if r.ms>end:
  d.at[r.Index,'pick']=True;end=r.end+6000
d.to_csv('copy10.csv',index=False)
print('coverage',d.count().to_dict(),'maxdiff',abs(d.record-d.gross0).max())
print('sub10',sum(d.min_order<10),sum(d.first_usd<10))
summary=[]
def stats(name,pnl,turn,bp):
 v=pnl-bp/2e4*turn
 summary.append([name,bp,len(v),v.sum(),v.mean(),v.gt(0).mean(),-v[v>0].mean()/v[v<0].mean(),-v[v>0].sum()/v[v<0].sum(),v.min(),(v<-5).sum()])
for label,a in [('all',d),('common',d.dropna()),('long',d[d.side==1]),('one',d[d.pick])]:
 for lag in [0,1,5,15,30]:
  g=a.dropna(subset=['gross'+str(lag)])
  for bp in [0,3,9,10,25,80,160]:
   stats(label+str(lag),600*g['gross'+str(lag)],600*g['turn'+str(lag)],bp)
  if lag==0:stats(label+'rebate',600*(g.gross0-g.fee),600*g.turn0,0)
  if label=='one':
   for bp in [0,9,10]:
    stats('scaled'+str(lag),g.cost*g['gross'+str(lag)]/10000,g.cost*g['turn'+str(lag)]/10000,bp)
a=d.dropna(subset=['gross1'])
print('matched',len(a),a[['gross0','gross1','entry_drag','exit_drag','fee','noadd']].mean()*10000)
print('excluded',d[d.gross1.isna()].gross0.sum()*600)
print('by side',a.groupby('side')[['gross0','gross1','entry_drag','exit_drag']].mean()*10000)
print('scaled max',d[d.pick].cost.max()/1e4)
b=pd.DataFrame(summary,columns='strategy bp n net mean win payoff PF worst beyond5'.split());b.to_csv('costs10.csv',index=False)
print(b[((b.strategy.str.startswith('common'))&(b.bp.isin([0,9,10])))|((b.strategy.isin(['allrebate','all0','all1','scaled1','scaled0','onerebate','one1']))&b.bp.isin([0,9,10]))].round(4).to_string(index=False))
