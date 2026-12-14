import pandas as pd,numpy as np,glob
load=lambda path:pd.concat([pd.read_pickle(f) for f in sorted(glob.glob(path+'/*.pkl'))],ignore_index=True)
def stats(p):
 w=p[p>0];l=-p[p<0]
 return dict(n=len(p),net=p.sum(),win=len(w)/len(p),pay=w.mean()/l.mean(),pf=w.sum()/l.sum() if len(l) else np.nan)
a=load('parts44')
assert (pd.to_datetime(a.t,unit='ms').dt.strftime('%Y-%m-%d')==a.day).all()
rows=[]
for name,x in a.groupby('wallet'):
 for side,k in [('both',0),('long',1),('short',-1)]:
  y=x if not k else x[x.side==k]
  z=y[y.done]
  if not len(z):continue
  d=z.groupby('day').net
  eq=z.net/z.entry
  rows.append(dict(wallet=name,side=side,starts=len(y),days=d.ngroups,multi=(d.size()>=2).sum(),**stats(z.net),fixed=stats(eq)['pay'],bp=eq.mean()*1e4,exDay=z.net.sum()-d.sum().max(),early=z[z.day<'2026-08-18'].net.sum(),late=z[z.day>='2026-08-18'].net.sum(),seconds=(z.finish-z.t).median()/1000,maker=z.maker.sum()/z.turn.sum(),adds=(z['adds']>2).mean(),split=(z.splits>2).mean()))
r=pd.DataFrame(rows);r.round(5).to_csv('screen44.csv',index=False)
print(r.query('side=="both"').round(3).to_string(index=False))
print('total',len(a),a.done.sum(),a.day.nunique())
print('3 assets',a[a.coin.isin(['BTC','ETH','SOL'])].shape)
print('fast',a[a.done].coin.value_counts().head(5))
before=a[(a.day<'2026-11-04')&a.done]
for name,v in before.groupby('wallet'):
 print(name,len(v),v.day.nunique(),round(v.net.sum()),round(stats(v.net)['pay'],2))
