import pandas as pd,numpy as np,glob,os
from pathlib import Path
codes=pd.read_csv('codes',index_col='w',dtype={'w':'uint64'})
keys=['w','coin','ep']
def process(f):
 x=pd.read_csv(f,dtype={'w':'uint64','order_id':'uint64'})
 if x.empty:return pd.DataFrame()
 x=x[x.groupby('w').w.transform('size')<=2000].sort_values(['w','coin','t','order_id'],kind='stable').reset_index(drop=True)
 x['end']=(x.s+x.sign_*x.q).round(8)
 x['ep']=x.s.eq(0).groupby([x.w,x.coin]).cumsum()
 g=x.groupby(keys,sort=False)
 o=x.direction.isin(['Open Long','Open Short']);c=x.direction.isin(['Close Long','Close Short'])
 x['bad']=~(o|c)|((g.end.shift().fillna(0)-x.s).abs()>1e-7)|x.net.isna()
 x['usd']=x.p*x.q
 x['passive']=x.usd*(~x.crossed)
 x['buyin']=x.usd.where(o,0)
 x['out']=x.usd.where(c,0)
 x['sizein']=x.q.where(o,0)
 x['szout']=x.q.where(c,0)
 a=g.agg(t=('t','first'),finish=('t','last'),bad=('bad','max'),end=('end','last'),side=('sign_','first'),net=('net','sum'),turn=('usd','sum'),maker=('passive','sum'),entry=('buyin','sum'),exit=('out','sum'),qty=('sizein','sum'),price=('p','first'),last=('p','last'))
 a=a[(a.index.get_level_values('ep')>0)&(~a.bad)&(a.end==0)&(a.entry>0)&(a.exit>0)].copy()
 for name,sel in [('in',o),('out',c)]:
  z=x[sel].groupby(keys+['order_id'],sort=False).agg(ts=('t','min'),qty=('q','sum'),value=('usd','sum')).reset_index()
  z['price']=z.value/z.qty
  k=z.groupby(keys,sort=False)
  a[name+'N']=k.size()
  if name=='out':
   first=k.first()
   a['frac']=first.qty/a.qty
   a['close1']=first.ts
   a['exit1']=first.price
  else:
   second=z[k.cumcount()==1].set_index(keys)
   a['addtime']=second.ts
   a['addpx']=second.price
   a['initial']=k.first().qty/a.qty
 a['day']=pd.to_datetime(a.t,unit='ms').dt.strftime('%Y-%m-%d')
 a['mins']=(a.finish-a.t)/60000
 a['add']=(a.inN>1)
 a['multi']=(a.outN>1)
 a['staged']=a.multi&((a.finish-a.close1)>=60000)
 a['delay']=(a.close1-a.t)/60000
 a['waitadd']=(a.addtime-a.t)/60000
 a['adverse']=((a.addpx/a.price-1)*a.side<0).where(a['add'])
 a['fav']=((a.exit1/a.price-1)*a.side>0).where(a.staged)
 a['win']=a.net>0
 a['gain']=a.net.where(a.win)
 a['loss']=-a.net.where(a.net<0)
 a['fast']=a.mins<5
 a['maker']=a.maker/a.turn
 a['deltaLast']=a.side*(a.exit-a['last']*a.qty)
 a['deltaFirst']=a.side*(a.exit-a.exit1*a.qty)
 a['clean']=a.staged&(a.inN==1)
 a['exitBP']=1e4*a.side*(a.exit1/a.price-1)
 a['addBP']=1e4*a.side*(a.addpx/a.price-1)
 return a.reset_index()
if __name__=='__main__':
 for name,files in [('nov',glob.glob('nov*.csv.gz')),('before',glob.glob('prior/*.csv.gz'))]:
  if files:
   z=pd.concat([process(f) for f in sorted(files)],ignore_index=True)
   print(name,len(files),len(z),z.w.nunique())
   z.to_pickle(name+'.pkl')
