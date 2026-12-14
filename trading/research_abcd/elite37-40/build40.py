import pandas as pd,numpy as np,glob,os,sys
from multiprocessing import Pool
codes=pd.read_csv('codes',dtype={'w':'uint64'}).set_index('w').code
def proc(f):
 day=f'2026-11-{int(f[3:-7]):02}' if f.startswith('nov') else f[-17:-7]
 name=('new40/' if f.startswith('new40') else 'parts40/')+day+'.pkl'
 if os.path.exists(name):return
 x=pd.read_csv(f,dtype={'w':'uint64','order_id':'uint64'})
 x=x[x.w.isin(codes.index)].sort_values(['w','coin','t','order_id'],kind='stable').reset_index(drop=True)
 x['wallet']=x.w.map(codes)
 x['ep']=x.s.eq(0).groupby([x.w,x.coin]).cumsum()
 x=x[x.ep>0].copy()
 x['end']=(x.s+x.sign_*x.q).round(8)
 g=x.groupby(['wallet','coin','ep'],sort=False)
 o=x.direction.isin(['Open Long','Open Short']);c=x.direction.isin(['Close Long','Close Short'])
 x['bad']=~(o|c)|((g.end.shift().fillna(0)-x.s).abs()>1e-7)|x.net.isna()
 x['usd']=x.p*x.q;x['passive']=x.usd*(~x.crossed)
 x['buyin']=x.usd.where(o,0);x['out']=x.usd.where(c,0)
 x['sizein']=x.q.where(o,0);x['ent']=x.order_id.where(o,0);x['ext']=x.order_id.where(c,0)
 x['close1']=x.t.where(c)
 a=g.agg(t=('t','first'),finish=('t','last'),bad=('bad','max'),end=('end','last'),side=('sign_','first'),net=('net','sum'),turn=('usd','sum'),maker=('passive','sum'),entry=('buyin','sum'),exit=('out','sum'),qty=('sizein','sum'),price=('p','first'),last=('p','last'),adds=('ent','nunique'),splits=('ext','nunique'),firstExit=('close1','min')).reset_index()
 a['done']=(~a.bad)&(a.end==0)&(a.entry>0)&(a.exit>0)
 a['day']=day
 a.to_pickle(name)
if __name__=='__main__':
 files=glob.glob('history40/*.gz')+glob.glob('prior/*.csv.gz')+glob.glob('nov*.csv.gz')
 print(len(files),files[0][-17:-7])
 with Pool(4) as pool:pool.map(proc,files)
