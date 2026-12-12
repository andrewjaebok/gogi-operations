from rebuild import *
x=pd.read_pickle('nov.pkl').drop(columns='fast').join(codes,on='w')
y=pd.read_pickle('episodes.pkl')
y=y[y.w.isin(codes.index)]
assert len(x)==len(y) and np.allclose(x.groupby('w').net.sum(),y.groupby('w').net.sum())
px=pd.concat([pd.read_pickle('px%d.pkl'%i) for i in range(4,18)])
def query(ts):
 return px.reindex(pd.MultiIndex.from_arrays([x.coin,ts])).values
for j in (1,5,15,30,60):
 x['pre%d'%j]=1e4*x.side*(query(x.t//60000-1)/query(x.t//60000-1-j)-1)
 x['post%d'%j]=1e4*x.side*(query(x.finish//60000+j)/x['last']-1)
x['busy']=x.pre15.abs()>=30
x['aligned']=(x.pre15>0).where(x.pre15.notna()&(x.pre15!=0))
x['entry_time']=pd.to_datetime(x.t,unit='ms')
x['exit_time']=pd.to_datetime(x.finish,unit='ms')
x['early']=x.entry_time.dt.hour//8
for label,a in [('repeat',x[x['repeat']]),('fast',x[x.fast]),('union',x)]:
 print(label,len(a),'aligned',a.groupby('code').aligned.mean().median(),'path',a.pre15.count(),'add',a['add'].sum(),'stage',a.staged.sum())
 print('adds med',a[a['add']][['initial','addBP','waitadd','adverse']].median(numeric_only=False).to_dict())
 print('stage med',a[a.staged][['frac','delay','exitBP','fav']].median(numeric_only=False).to_dict())
 print('fav share',a.fav.mean(),'against',a.adverse.mean())
 q=a[a.clean]; print('clean',len(q),'compared last first',q.deltaLast.sum(),q.deltaFirst.sum(),(q.deltaLast>0).mean(),(q.deltaFirst>0).mean())
 print(a.groupby('early').net.agg(['size','mean','sum']))
 print(a[a.pre15.notna()].groupby('busy').net.agg(['size','sum']))
x.to_pickle('paths.pkl')
