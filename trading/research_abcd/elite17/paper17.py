"""Read-only Binance.US public candle replay. No wallet, API key or orders."""
import pandas as pd,numpy as np,sys,os
B=300000;D=288*B
def load(coin,start,end,local):
 if local:
  a=pd.concat([pd.read_csv(f+'/'+coin+'.csv.gz',names='t o h l c v usd n'.split()) for f in ['us13','raw14','tail14']]).set_index('t').sort_index()
 else:
  import requests
  rows=[]
  for t in range(start-D,end,1000*B):
   r=requests.get('https://api.binance.us/api/v3/klines',params=dict(symbol=coin+'USDT',interval='5m',startTime=t,endTime=end-1,limit=1000),timeout=30)
   r.raise_for_status()
   rows.extend(r.json())
  a=pd.DataFrame(rows)[[0,1,2,3,4,5,7,8]]
  a.columns='t o h l c v usd n'.split()
  a=a.set_index('t').astype(float)
 a=a.reindex(np.arange(start-D,end,B))
 if a.n.isna().any():raise ValueError('Missing bars '+coin)
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 return a
def replay(bars,start,end,delay=0,limit=999):
 c=bars['BTC'].c
 drop=c/c.shift(12)<=.99
 last=busy=0;out=[];n={}
 for t in c.index[drop&~drop.shift(fill_value=False)]:
  j=t+(2+delay)*B
  if j<start or j>=end or j//D!=(j+48*B)//D or t-last<12*B:continue
  last=t
  day=j//D
  if j<=busy or n.get(day,0)>=limit:continue
  for coin in sorted(bars,key=lambda k:(-bars[k].usd.loc[t-5*B:t].sum(),k)):
   a=bars[coin];p=a.o[j]
   if pd.isna(p):continue
   z=a.loc[j:(day+1)*D-1,['o','h','l']].dropna()
   for i,(o,h,l) in zip(z.index,z.values/p-1):
    if i>=j+48*B:ret=o;why='time';break
    if o>=.02:ret=.02;why='target';break
    if l<=-.005:ret=min(o,-.005);why='stop';break
    if h>=.02:ret=.02;why='target';break
   else:raise ValueError('Unresolved exit '+str(j))
   n[day]=n.get(day,0)+1;busy=i
   out.append([pd.Timestamp(j,unit='ms'),coin,p,pd.Timestamp(i,unit='ms'),why,ret,600*(ret-.001*(1+ret/2)),600*(ret-.0025*(1+ret/2))])
   break
 return pd.DataFrame(out,columns='entry coin price exit reason gross net stress'.split())
if __name__=='__main__':
 start=1796083200000
 now=pd.Timestamp.now(tz='UTC').floor('D').value//1000000
 end=min(1798761600000,now)
 if len(sys.argv)>1:end=min(end,pd.Timestamp(sys.argv[1],tz='UTC').value//1000000+D)
 if end<=start:raise ValueError('No completed December 2026 dates')
 bars={k:load(k,start,end,False) for k in ['BTC','ETH','SOL']}
 x=replay(bars,start,end)
 x.to_csv('december_paper.csv',index=False)
 print('Through',pd.Timestamp(end-D,unit='ms'),'UTC',len(x),'trades',round(x.net.sum(),2),'net',round(x.stress.sum(),2),'stress')
 capped=replay(bars,start,end,limit=2)
 capped.to_csv("december_capped.csv",index=False)
 print("Exploratory two per day",len(capped),"trades",round(capped.net.sum(),2),"net",round(capped.stress.sum(),2),"stress")
