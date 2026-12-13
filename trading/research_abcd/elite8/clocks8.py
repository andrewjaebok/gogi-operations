import glob,pandas as pd,numpy as np
L=pd.concat([pd.read_csv(f) for f in glob.glob('l8/*.gz')])
rows=[]
for f in sorted(glob.glob('iv/w*.csv.gz')+glob.glob('late/w*.csv.gz')):
 x=pd.read_csv(f,dtype={'order_id':'uint64'}).sort_values(['coin','t','order_id'],kind='stable')
 if not len(x):continue
 tape=pd.read_csv(f.replace('/w','/p'))
 for coin,w in x.groupby('coin'):
  if coin not in ('BTC','ETH'):continue
  p=tape[tape.coin==coin].sort_values('sec')
  ticks=p.sec.to_numpy()*1000;px=p.mid.to_numpy()
  for k,g in w.groupby(w.s.eq(0).cumsum()):
   if k==0:continue
   r=g.iloc[0];side=r.sign_;t=r.t
   def mark(sec):
    j=ticks.searchsorted(t+sec*1000)
    return px[j] if j<len(px) and ticks[j]<t+sec*1000+5000 else np.nan
   match=L[(L.coin==coin)&(L.side==('sell' if side==1 else 'buy'))]
   delta=t-match.t
   op=g[g.sign_==side];ex=g[g.sign_!=side]
   last=g.iloc[-1];flat=abs(last.s+last.q*last.sign_)<1e-7
   end=last.t
   fractions=[]
   for sec in [60,120,600,720]:
    age=t+sec*1000-op.t
    target=op.q@((age>=32000)*.33+(age>=70000)*.33+(age>=610000)*.34)
    fractions.append((ex.q[ex.t<=t+sec*1000].sum()-target)/op.q.sum())
   exitp=.33*mark(36)+.33*mark(77)+.34*mark(621)
   rows.append([t,coin,side,flat,op.order_id.nunique(),(delta==0).any(),delta.between(1,60000).any(),delta.between(1,300000).any(),*fractions,side*(exitp/r.p-1),side*(exitp/mark(1)-1),side*(mark(621)/mark(1)-1),g.realized.sum()/(op.q*op.p).sum(),g.fee.sum()/(op.q*op.p).sum()])
d=pd.DataFrame(rows,columns='ms coin side flat orders simultaneous last60 last300 diff60 diff120 diff600 diff720 ladder lagged single actual fee'.split())
d.to_csv('clock8.csv',index=False)
print(d[['simultaneous','last60','last300']].sum())
a=d[d.flat]
print(a.groupby(a.orders>1)[['diff60','diff120','diff600','diff720']].agg(lambda x:sum(abs(x)<.02)))
for col in ['ladder','lagged','single','actual','fee']:
 q=a[col].dropna()
 print(col,len(q),q.mean()*1e4,q.median()*1e4)
 for bp in [10,25]:
  v=600*(q-bp/1e4)
  if col!='fee':print(bp,v.sum(),v.gt(0).mean(),-v[v>0].mean()/v[v<0].mean())
