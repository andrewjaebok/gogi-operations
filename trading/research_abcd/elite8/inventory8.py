import glob,pandas as pd,numpy as np
rows=[];spaces=[]
for f in sorted(glob.glob('iv/w*.csv.gz')+glob.glob('late/w*.csv.gz')):
 x=pd.read_csv(f,dtype={'order_id':'uint64'}).sort_values(['coin','t','order_id'],kind='stable')
 for coin,w in x.groupby('coin'):
  if coin not in ['BTC','ETH']:continue
  for k,g in w.groupby(w.s.eq(0).cumsum()):
   if k==0:continue
   r=g.iloc[0];side=r.sign_
   op=g[g.sign_==side].drop_duplicates('order_id')
   ex=g[g.sign_!=side]
   v=-side*op.p.pct_change()*10000
   spaces.extend(v.dropna())
   z=g.iloc[-1]
   last=op.t.max(); tail=(z.t-last)/1000; intervals=ex.drop_duplicates('order_id').t.diff().median()/1000
   rows.append([r.t,coin,r.p,side,len(op),ex.order_id.nunique(),(ex.t.min()-r.t)/1000,(z.t-r.t)/1000,abs(z.s+z.q*z.sign_)<1e-7,g.crossed.any(),ex.crossed.any(),v.iloc[1] if len(v)>1 else None,side*(ex.p.iloc[0]/r.p-1)*1e4 if len(ex) else None,g.realized.sum(),g.fee.sum(),tail,intervals,ex.q.iloc[-1]/g[g.sign_==side].q.sum() if len(ex) else None,ex.t.nunique()])
a=pd.DataFrame(rows,columns='first_ms asset price side entries exits first_exit duration flat aggressive takes_exit gap exit_bp gross fees tail intervals final_fraction times'.split())
a.to_csv('inventory8.csv',index=False)
print(a.shape,a.flat.sum(),a.aggressive.sum(),a.takes_exit.sum(),(a.entries>1).sum(),(a.exits>1).sum(),(a.fees<0).sum())
print(a[a.flat].groupby('asset')[['entries','exits','first_exit','duration','gap','exit_bp']].median())
print(a[a.flat][['gross','fees']].sum())
print(a.gap.describe(),pd.Series(spaces).describe())
print(a[a.flat].duration.quantile([.1,.5,.9]),(a.gap>0).sum())
