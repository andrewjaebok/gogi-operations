import pandas as pd,numpy as np,glob,sys
mode=sys.argv[1]
h=pd.read_csv('minutes/market.csv.gz')
btc=h[h.coin=='BTC'].set_index('t').c
M=60000
files={'main':glob.glob('iv/w*.gz')+glob.glob('late/w*.gz'),'peer':glob.glob('prior/*.gz')+glob.glob('evidence/f2026-11*.gz'),'early':glob.glob('early12/e*.gz')}[mode]
rows=[];counts=[]
for f in sorted(files):
 a=pd.read_csv(f,dtype={'w':'uint64','order_id':'uint64'})
 if mode=='main':a['code']='W05'
 if mode=='peer':
  a=a[a.w==7371337733583119900].copy();a['code']='W14'
 a=a[a.coin.isin(['BTC','ETH'])].sort_values(['t','order_id'],kind='stable')
 for (code,c),b in a.groupby(['code','coin']):
  for k,g in b.groupby(b.s.eq(0).cumsum()):
   if k==0 or g.sign_.iloc[0]!=1:continue
   t=int(g.t.iloc[0]);j=t//M*M-M
   prior=btc.get(j,np.nan)/btc.get(j-60*M,np.nan)-1
   v=g[g.sign_==1];cum=(v.p*v.q).cumsum()
   counts.append([code,c,t,prior,cum.max()])
   if not prior<=-.01:continue
   for n in [100,250,500,750,1000,2000]:
    if cum.max()>=n*1000:rows.append([code,c,t,prior,n,int(v.t[cum>=n*1000].iloc[0])])
z=pd.DataFrame(rows,columns='code asset first_ms prior threshold signal'.split())
z.to_csv(mode+'12.csv',index=False)
a=pd.DataFrame(counts,columns='code asset t prior value'.split())
a.to_csv(mode+'counts12.csv',index=False)
print(len(files),a.groupby('code').size(),a[a.prior<=-.01].groupby('code').value.describe(),z.groupby(['code','threshold']).size())
