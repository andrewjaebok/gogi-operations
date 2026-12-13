import pandas as pd,numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.metrics import average_precision_score
x=pd.read_pickle('labels14.pkl').reset_index(drop=True)
fit=x.phase.eq('fit')&x.ret.notna()
core=list(x.columns[:x.columns.get_loc('btc'+'r5')])
ctx=core+[k for k in x if k.startswith('btc')]
full=ctx+[k for k in x if k.startswith(('buy','sell'))]
print(full)
opts=dict(max_iter=60,max_leaf_nodes=7,max_depth=3,min_samples_leaf=200,early_stopping=False,l2_regularization=5,random_state=14)
h=HistGradientBoostingClassifier(**opts).fit(x.loc[fit,full],x.exit[fit])
p=pd.DataFrame(h.predict_proba(x[full]),columns=h.classes_)
scores={'avoid':p.target.to_numpy().copy(),'barrier':(p.target/(p.target+p.stop)).to_numpy(),'expected':(1.9*p.target-.6*p.stop-.1*p.time).to_numpy()}
rows=[];out=[]
for name,s in scores.items():
 cutoff=np.nanquantile(s[fit],.99)
 for phase in ['Q3','check']:
  test=x.phase.eq(phase);sel=x[test&(s>=cutoff)].copy();sel['score']=s[sel.index]
  end=0;ids=[];unknown=0
  for r in sel.sort_values(['entry','score','symbol'],ascending=[True,False,True]).itertuples():
   if r.entry<=end:continue
   if not np.isfinite(r.ret):unknown+=1;end=(r.day+1)*86400000-1;continue
   end=r.end;ids.append(r.Index)
  a=sel.loc[ids].copy();a['model']=name
  out.append(a[['model','phase','entry','symbol','end','exit','ret','score','day']])
  ap=average_precision_score(x.hit2[test],np.nan_to_num(s[test],nan=-1e6))
  for bp in [0,4,10,25]:
   bal=1000;peak=1000;dd=0;pl=[]
   for r in a.itertuples():
    v=min(600,bal/(1+bp/20000))*(r.ret-bp/10000*(1+r.ret/2))
    bal+=v;peak=max(bal,peak);dd=max(dd,peak-bal);pl.append(v)
   q=pd.Series(pl,index=a.index,dtype=float);d=q.groupby(a.day).sum()
   rows.append([name,phase,bp,cutoff,ap,len(sel),len(q),unknown,len(d),a.hit2.sum(),q.gt(0).mean(),q.sum(),-q[q>0].mean()/q[q<0].mean(),-q[q>0].sum()/q[q<0].sum() if min(q,default=0)<0 else np.nan,q.sum()-d.max(),dd,q.min()])
z=pd.DataFrame(rows,columns='model phase bp cutoff AP alerts n unknown days targets win net payoff PF exbest drawdown worst'.split())
print(z.query('bp==10').round(3).to_string(index=False))
z.to_csv('extra14.csv',index=False)
pd.concat(out).to_csv('extratrades14.csv',index=False)
