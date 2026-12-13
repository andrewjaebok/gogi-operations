import pandas as pd,numpy as np,glob
rows=[]
for f in sorted(glob.glob('iv/w*.gz')+glob.glob('late/w*.gz')):
 w=pd.read_csv(f,dtype={'order_id':'uint64'}).sort_values(['coin','t','order_id'],kind='stable')
 if w.empty:continue
 tape=pd.read_csv(f.replace('/w','/p'))
 for coin,a in w.groupby('coin'):
  if coin not in ('BTC','ETH'):continue
  p=tape[tape.coin==coin].sort_values('sec')
  ticks=np.r_[p.sec.to_numpy()*1000,10**16]
  for k,g in a.groupby(a.s.eq(0).cumsum()):
   if k==0:continue
   r=g.iloc[0];z=g.iloc[-1]
   if abs(z.s+z.sign_*z.q)>1e-7:continue
   t=g.t.to_numpy(dtype=np.int64)
   pos=np.maximum(0,(g.s+g.sign_*g.q).to_numpy()*r.sign_)
   pos[-1]=0
   for lag in [1,5,15]:
    ids=ticks.searchsorted(t+1000*lag)
    valid=ticks[ids]<t+1000*lag+5000
    for scale in [10000,1667]:
     for style in ['mid','adverse']:
      if style=='adverse' and lag!=1:continue
      buy=np.r_[p['mid' if style=='mid' else 'hi'].to_numpy(),np.nan]
      sell=np.r_[p['mid' if style=='mid' else 'lo'].to_numpy(),np.nan]
      if r.sign_<0:buy,sell=sell,buy
      held=spent=gross=turn=n=dust=0;first=0;close=0
      for i in np.flatnonzero(np.r_[ids[1:]!=ids[:-1],True]):
       j=ids[i]
       if not valid[i]:continue
       change=pos[i]/scale-held
       price=buy[j] if change>0 else sell[j]
       if change>0:change=min(change,max(0,600-spent)/price)
       if abs(change*price)<10:
        if pos[i]>0 or not held:continue
        dust=1
       if not first:first=ticks[j]
       held+=change;spent+=max(0,change*price)
       turn+=abs(change*price);gross-=r.sign_*change*price;n+=1;close=ticks[j]
      rows.append([t[0],coin,r.sign_,lag,scale,style,first,close,n,spent,gross,turn,dust,held])
d=pd.DataFrame(rows,columns='ms asset side lag scale style first close orders spent gross turnover dust unresolved'.split())
d['used']=False
for key,g in d.groupby(['scale','lag','style']):
 end=0
 for a in g[g.orders>0].sort_values(['first','ms']).itertuples():
  if a.first<=end:continue
  d.at[a.Index,'used']=True;end=a.close
 a=d.loc[g.index].query('used')
 print(key,len(g[g.orders>0]),len(a),a.dust.sum(),sum(a.unresolved.abs()>1e-7),a.spent.mean(),a.spent.max(),a.gross.sum(),a.turnover.sum(),2e4*a.gross.sum()/a.turnover.sum())
 for bp in [9,10,12,25]:
  v=a.gross-a.turnover*bp/2e4
  print(bp,round(v.sum(),3),round(v.gt(0).mean(),3),round(-v[v>0].mean()/v[v<0].mean(),3),round(v.min(),3), round(v.sum()-v.groupby(a.ms//86400000).sum().max(),3))
d.to_csv('forward10.csv',index=False)
