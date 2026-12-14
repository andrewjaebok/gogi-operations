from phase18 import *
def asset_events(bars,start,end,delay=0):
 a=bars['BTC'];c=a.c;drop=c/c.shift(12)<=.99
 v=c.pct_change(fill_method=None)
 low=a.l.rolling(12).min()
 f=pd.DataFrame(dict(trend=c.shift(12)/c.shift(300)-1,
  volatility=v.rolling(12).std()/v.shift(12).rolling(288,min_periods=230).std(),
  volume=a.usd/a.usd.shift().rolling(24).median(),
  slowing=c/c.shift(3)-c.shift(3)/c.shift(6),
  bounce=c/low-1,support=c/a.l.shift(12).rolling(72,min_periods=65).min()-1,
  breadth=sum((b.c>b.c.shift()).astype(int) for b in bars.values()),
  hour=c/c.shift(12)-1),index=c.index).replace([np.inf,-np.inf],np.nan)
 last=0;rows=[];tape=a[['o','h','l']].to_numpy()
 for t in c.index[drop&~drop.shift(fill_value=False)]:
  j=t+(2+delay)*B
  if j<start or j>=end or j//D==(date('08-31')//D) or j//D!=(j+48*B)//D or t-last<12*B:continue
  last=t
  for coin in sorted(bars,key=lambda k:(-bars[k].usd.loc[t-5*B:t].sum(),k)):
   b=bars[coin];p=b.o[j]
   if pd.isna(p):continue
   pos=b.index.get_loc(j);z=tape[pos:pos+288-j%D//B]
   for offset,(o,h,l) in enumerate(z/p-1):
    i=j+offset*B
    if np.isnan(o):continue
    if i>=j+48*B:r=o;why='time';break
    if o>=.02:r=.02;why='target';break
    if l<=-.005:r=min(o,-.005);why='stop';break
    if h>=.02:r=.02;why='target';break
   else:i=(j//D+1)*D-1;r=-.005;why='unpriced';print('unpriced',j)
   rows.append([j,i,coin,why,r,600*(r-.001*(1+r/2)),600*(r-.0025*(1+r/2)),*f.loc[t]])
   break
 return pd.DataFrame(rows,columns=['entry','exit','coin','reason','gross','net','stress',*f.columns])
