import glob,pandas as pd,numpy as np
rows=[]
for f in sorted(glob.glob('iv/w*.csv.gz')+glob.glob('late/w*.csv.gz')):
 x=pd.read_csv(f,dtype={'order_id':'uint64'}).sort_values(['coin','t','order_id'],kind='stable')
 for coin,w in x.groupby('coin'):
  if coin not in ('BTC','ETH'):continue
  for k,g in w.groupby(w.s.eq(0).cumsum()):
   if not k:continue
   r=g.iloc[0];last=g.iloc[-1]
   if abs(last.s+last.q*last.sign_)>1e-7:continue
   op=g[g.sign_==r.sign_];ex=g[g.sign_!=r.sign_]
   b=ex.groupby('order_id',sort=False).agg({'q':'sum','t':'min'})
   frac=b.q.to_numpy()/op.q.sum()
   at=(b.t.to_numpy()-r.t)/1000
   curve=ex.q.cumsum().to_numpy()/op.q.sum()
   tm=(ex.t.to_numpy()-r.t)/1000
   vals=[curve[tm<=i][-1] if (tm<=i).any() else 0 for i in [65,180,600]]
   rows.append([r.t,coin,op.order_id.nunique(),len(b),*list(np.pad(frac[:3],(0,max(0,3-len(frac))),constant_values=np.nan)),*list(np.pad(at[:3],(0,max(0,3-len(at))),constant_values=np.nan)),*vals,(last.t-op.t.max())/1000,op.q.sum(),(op.p*op.q).sum()])
x=pd.DataFrame(rows,columns='ms coin adds exits f1 f2 f3 t1 t2 t3 at65 at180 at600 tail qty value'.split())
x.to_csv('slices8.csv',index=False)
for g in [x,x[x['adds']==1],x[(x['adds']==1)&(x.exits==3)],x[x.value>=1e6]]:
 print(len(g),'near 33/33/34',((g[['f1','f2','f3']]-[.33,.33,.34]).abs().max(axis=1)<.002).sum(),'33 then 66',((abs(g.at65-.33)<.002)&(abs(g.at180-.66)<.002)).sum(),'66', (abs(g.at600-.66)<.002).sum())
 print(g[['t1','t2','t3','at65','at180','at600','tail']].median().round(3).to_list())
