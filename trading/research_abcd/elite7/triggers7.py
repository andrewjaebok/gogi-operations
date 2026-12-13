import pandas as pd,numpy as np,glob
M=60000
files=sorted(glob.glob('iv/w*.csv.gz')+glob.glob('late/w*.csv.gz'))
days={f.split('/w')[1][:10] for f in files}
rows=[]
for f in files:
 x=pd.read_csv(f,dtype={'order_id':'uint64'}).sort_values(['coin','t','order_id'],kind='stable')
 for coin,w in x.groupby('coin'):
  for k,g in w.groupby(w.s.eq(0).cumsum()):
   if k==0:continue
   r=g.iloc[0]
   buys=g[g.sign_==r.sign_]
   cum=(buys.q*buys.p).cumsum()
   rows.append([coin,r.t,r.sign_,r.crossed,cum.iloc[-1],buys[cum>=1e6].t.min()])
d=pd.DataFrame(rows,columns='asset first_ms side crossed amount cross_ms'.split()).sort_values('first_ms')
print(d.groupby(['asset','side']).size().head(15))
d=d[d.asset.isin(['BTC','ETH'])].copy()
d['et']=pd.to_datetime(d.first_ms,unit='ms',utc=True).dt.tz_convert('America/New_York')
d['big']=d.amount>=1e6
d['minute']=d.first_ms//M*M
m=pd.read_csv('minutes/market.csv.gz')
p=m.pivot(index='t',columns='coin',values='c').sort_index().ffill(limit=3)
p=p.reindex(np.arange(p.index.min(),p.index.max()+M,M))
for n in [1,5,15,60]:
 r=100*(p.shift(1)/p.shift(n+1)-1)
 for c in ['BTC','ETH','LTC']:
  d[c+str(n)]=r[c].reindex(d.minute).values
 d['own'+str(n)]=np.where(d.asset=='BTC',d['BTC'+str(n)],d['ETH'+str(n)])
 if n==15:market=r.copy()
u=d[d.side==1].copy()
for c in ['BTC','ETH']:
 v=u[u.asset==c]
 u.loc[v.index,'other_sec']=[(u[u.asset!=c].first_ms-t).abs().min()/1000 for t in v.first_ms]
for tag,v in [('all',u),('small',u[~u.big]),('large',u[u.big]),('ETH',u[u.asset=='ETH']),('largeETH',u[(u.asset=='ETH')&u.big]),('short',d[d.side==-1])]:
 print(tag,len(v),'cross',v.crossed.sum(),'med',v[['own1','own5','own15','own60','BTC15','BTC60']].median().round(3).values,'neg', (v[['own15','own60','BTC15','BTC60']]<0).sum().values,'both',((v.BTC15<0)&(v.ETH15<0)).sum(),'below -.5',(v.own15<=-.5).sum())
print(u[u.big & (u.asset=='ETH')][['et','other_sec','BTC5','ETH5','BTC15','ETH15']].round(3).to_string(index=False))
print('big',len(u[u.big]),'midnight omissions',u[u.big&u.cross_ms.isin(pd.read_csv('features6.csv').event)].shape)
print('first date',u.et.min(),u.et.max())
cal=[]
for kind,dates in {'jobs':'0508 0605 0702 0807 0904 1002 1106','CPI':'0512 0610 0714 0812 0911 1014 1110','PPI':'0513 0611 0715 0813 0910 1015 1113','Fed':'0617 0729 0916 1028'}.items():
 for date in dates.split():
  t=pd.Timestamp('2026-'+date[:2]+'-'+date[2:]+(' 14:00' if kind=='Fed' else ' 08:30'),tz='America/New_York')
  cal.append((kind,t))
def covered(t):return str(t.date()) in days
out=[]
for kind,t in cal:
 if not covered(t):continue
 for offset in [0,-7,7,-14,14]:
  z=t+pd.DateOffset(days=offset)
  if not covered(z) or (offset and any(z.date()==c.date() for _,c in cal)):continue
  s=(u.et-z).dt.total_seconds()/60
  out.append([kind,t,z,offset]+[int(((s>=0)&(s<n)&mask).sum()) for mask in [u.side==1,u.big] for n in [15,60,120]])
news=pd.DataFrame(out,columns='kind release window offset all15 all60 all120 big15 big60 big120'.split())
print(news.groupby(news.offset==0)[news.columns[4:]].agg(['sum','mean','count']).T.round(3))
print(news[(news.offset==0)&(news.all120>0)].to_string(index=False))
news.to_csv('calendar7.csv',index=False)
d.to_csv("directions7.csv",index=False)
u.to_csv('starts7.csv',index=False)
# Match ETH on its own preceding 15-minute return to same UTC hour on other covered days.
market=market[pd.to_datetime(market.index,unit='ms',utc=True).strftime('%Y-%m-%d').isin(days)].dropna(subset=['BTC','ETH'])
print('negative base', (market.BTC<0).mean(),((market.BTC<0)&(market.ETH<0)).mean())
matches=[]
for a in u[u.asset=='ETH'].itertuples():
 b=market[(market.index//3600000%24==a.minute//3600000%24)&(market.index//86400000!=a.minute//86400000)]
 gap=(b.ETH-a.ETH15).abs()
 idx=gap[gap<=.05].groupby(gap[gap<=.05].index//86400000).idxmin()
 b=b.loc[gap.loc[idx].nsmallest(10).index]
 if len(b)>=3:matches.append([a.first_ms,a.big,a.ETH15,a.BTC15,b.ETH.mean(),b.BTC.mean(),len(b)])
z=pd.DataFrame(matches,columns='first_ms big eth btc controlETH controlBTC count'.split())
z.to_csv('btc_match7.csv',index=False)
print(z.groupby('big').agg({'btc':['mean','size'],'controlBTC':'mean','eth':'mean','controlETH':'mean'}))
print('relative', (z.btc<z.controlBTC).sum(),len(z),(z.btc-z.controlBTC).median())
