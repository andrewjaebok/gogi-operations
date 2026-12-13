"""Manual replay of completed dates in December 2026. Reads public prices only."""
from phase18 import *
from pathlib import Path
import urllib.request,urllib.parse
def download(coin,start,end):
 rows=[]
 for t in range(start-2*D,end,1000*B):
  url="https://api.binance.us/api/v3/klines?"+urllib.parse.urlencode(dict(symbol=coin+'USDT',interval='5m',startTime=t,endTime=end-1,limit=1000))
  with urllib.request.urlopen(url,timeout=30) as r:rows.extend(json.load(r))
 a=pd.DataFrame(rows)[[0,1,2,3,4,5,7,8]]
 a.columns='t o h l c v usd n'.split()
 a=a.set_index('t').astype(float).reindex(np.arange(start-2*D,end,B))
 if a.n.isna().any():raise ValueError('Missing '+coin+' prices')
 a.loc[a.n==0,['o','h','l','c']]=np.nan
 return a
def run(start,end,fetch=download):
 bars={k:fetch(k,start,end) for k in ['BTC','ETH','SOL']}
 x=events(bars,start,end)
 if x.empty:return pd.DataFrame(columns=['rule','entry','net','stress'])
 score(x,json.loads(Path(__file__).with_name('model18.json').read_text()))
 return replay(x).query("rule in ['baseline','adaptive','volume']")
if __name__=='__main__':
 start=date('12-13')
 end=min(pd.Timestamp.now(tz='UTC').floor('D').value//1000000,date('12-31')+D)
 if end<=start:sys.exit('No completed UTC dates yet.')
 y=run(start,end)
 y.to_csv('forward18.csv',index=False)
 print('Through',pd.Timestamp(end-D,unit='ms').date())
 for k in ['baseline','adaptive','volume']:
  a=y[y.rule==k]
  print(k,len(a),a.net.sum(),a.stress.sum())
