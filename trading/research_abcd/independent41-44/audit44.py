import glob,pandas as pd,numpy as np
files=sorted(glob.glob('history44/*.gz'))
assert len(files)==184
x=pd.concat([pd.read_csv(f,dtype={'w':'uint64','order_id':'uint64'}) for f in files],ignore_index=True)
codes=pd.read_csv('codes44',dtype={'w':'uint64'}).set_index('w').code
x['wallet']=x.w.map(codes)
x=x.sort_values(['wallet','coin','t','order_id'],kind='stable')
x['ep']=x.s.eq(0).groupby([x.wallet,x.coin]).cumsum()
x['end']=(x.s+x.sign_*x.q).round(8)
g=x.groupby(['wallet','coin','ep'])
x['bad']=(g.end.shift().fillna(0)-x.s).abs().gt(.0000001)|~x.direction.isin(['Open Long','Open Short','Close Long','Close Short'])
a=g.agg(t=('t','first'),finish=('t','last'),net=('net','sum'),end=('end','last'),bad=('bad','max')).reset_index()
a=a[(a.ep>0)&~a.bad&(a.end==0)]
a['overnight']=a.t//86400000!=a.finish//86400000
out=[]
for w,y in a.groupby('wallet'):
 p=y.net;z=y[y.overnight]
 out.append(dict(wallet=w,allFills=x[x.wallet==w].net.sum(),overnights=len(z),overnightNet=z.net.sum(),allClean=len(y),net=p.sum(),pay=-p[p>0].mean()/p[p<0].mean(),win=(p>0).mean()))
r=pd.DataFrame(out).round(5);r.to_csv('audit44.csv',index=False);print(r.to_string(index=False))
