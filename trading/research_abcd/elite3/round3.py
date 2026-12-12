from history3 import *
from rebuild import process
from pathlib import Path
import warnings
warnings.filterwarnings('ignore',category=FutureWarning)
folder=Path('evidence')
orders=[];events=[];fills=[];audit=[]
def read(key):
 f=folder/(key+date+'.csv.gz')
 return pd.read_csv(f,dtype={'w':'uint64','order_id':'uint64'})
def candles(c,e):
 start=pd.Timestamp(date,tz='UTC').value//1000000
 c['m']=(c.t-start)//60000
 p=c.pivot(index='m',columns='coin',values='p').reindex(range(1440))
 v=c.pivot(index='m',columns='coin',values='v').reindex(range(1440))
 ret=p/p.shift(15)-1
 usd=(p*v).rolling(15,min_periods=10).sum()
 for col,r in [('volRank',usd.rank(axis=1,pct=True)),('moveRank',ret.abs().rank(axis=1,pct=True)),('pre',ret),('usd',usd)]:
  e[col]=[r.at[(t-start)//60000-1,s] if t-start>=60000 and s in r else np.nan for t,s in zip(e.t,e.coin)]
 for m in range(14,1427,15):
  cand=ret.iloc[m].where(usd.iloc[m]>=100000).dropna()
  if not len(cand):continue
  s=cand.abs().idxmax();side=np.sign(cand[s])
  if not side:continue
  # completed closes one full minute after signal and 5/10 minutes later
  a,b,d=p.loc[[m+1,m+6,m+11],s]
  for tag,sign in [('follow',side),('fade',-side)]:
   orders.append([date,'cross',tag,s,m,True,True,sign*(b/a-1)*1e4,sign*(d/a-1)*1e4,0])
def book(b,u,e):
 for s in ('BTC','ETH'):
  z=b[b.coin==s].sort_values('t').copy()
  if z.empty:continue
  z['time']=np.maximum(z.t,z.blockms)
  z['imbal']=(z.bq-z.aq)/(z.bq+z.aq)
  z['mid']=(z.bid+z.ask)/2
  z['spread']=(z.ask-z.bid)/z.mid*10000
  z['bidrefill']=(z.bid==z.bid.shift())&(z.bq>z.bq.shift())
  z['askrefill']=(z.ask==z.ask.shift())&(z.aq>z.aq.shift())
  z=z.sort_values('time').reset_index(drop=True)
  for i,r in e[e.coin==s].iterrows():
   j=z.time.searchsorted(r.t)-1
   if j<0 or r.t-z.time.iloc[j]>60000:continue
   v=z.iloc[j];sg=r.side
   e.loc[i,'age']=(r.t-v.time)/1000
   e.loc[i,'bookbp']=sg*(r.price/v.mid-1)*1e4
   e.loc[i,'imb']=sg*v.imbal
   e.loc[i,'same']=float(r.price==(v.bid if sg==1 else v.ask))
   e.loc[i,'refill']=float(v.bidrefill if sg==1 else v.askrefill)
  tape=u[u.coin==s].sort_values('t')
  for j,v in z[(z.t//60000%15==0)&(z.imbal.abs()>=.2)].iterrows():
   if j+10>=len(z) or abs(z.time[j+10]-v.time-600000)>5000 or abs(z.time[j+5]-v.time-300000)>5000:continue
   a=tape.iloc[tape.t.searchsorted(v.time+1000):tape.t.searchsorted(v.time+61000)]
   for tag,sg in [('strong',np.sign(v.imbal)),('weak',-np.sign(v.imbal))]:
    price,depth=(v.bid,v.bq) if sg>0 else (v.ask,v.aq)
    against=a[a.q*sg<0];cross=(against.p-price)*sg<0
    touch=cross.any() or (against.p==price).any()
    good=cross.any() or against.loc[against.p==price,'q'].abs().sum()>=depth+1000/price
    exitp=z.bid if sg>0 else z.ask
    orders.append([date,'passive',tag,s,int(v.t//60000%1440),touch,good,sg*(exitp[j+5]/price-1)*1e4,sg*(exitp[j+10]/price-1)*1e4,v.spread])
def micro(u,e):
 for coin,a in e.groupby('coin'):
  tape=u[u.coin==coin].sort_values('t')
  for i,r in a.iterrows():
   seg=tape.iloc[tape.t.searchsorted(r.t-15000):tape.t.searchsorted(r.t+15000)]
   seg=seg[seg.w!=r.w]
   for sec in [-10,-5,-1,0,1,3,5,10]:
    tm=r.t+sec*1000
    k=seg.t.searchsorted(tm)-1
    if k>=0 and tm-seg.t.iloc[k]<=2000:
     e.loc[i,'mark'+str(sec)]=r.side*(seg.p.iloc[k]/r.price-1)*1e4
   before=seg[(seg.t<r.t)&(seg.t>=r.t-5000)]
   if len(before):e.loc[i,'flow']=r.side*before.q.sum()/before.q.abs().sum()
for fname in sorted(folder.glob('f*.csv.gz')):
 date=fname.name[1:11]
 e=process(fname)
 if not len(e):e=pd.DataFrame(columns=['coin','w','t','side','price'])
 e['code']=e.w.map(target)
 f=read('f');f['code']=f.w.map(target)
 for k,a in f.groupby('code'):
  sub=e[e.code==k]
  audit.append([date,k,len(a),a.net.sum(),len(sub),sub.net.sum() if len(sub) else 0])
 if (folder/('c'+date+'.csv.gz')).exists():candles(read('c'),e)
 if (folder/('t'+date+'.csv.gz')).exists():
  u=read('t')
  if (folder/('b'+date+'.csv.gz')).exists():book(read('b'),u,e)
  micro(u,e)
 events.append(e)
 print(date,len(e),flush=True)
e=pd.concat(events,ignore_index=True)
e['period']=np.where(e.day.str.startswith('2026-07'),'July','Nov')
e.to_pickle('event3.pkl')
describe(e).to_csv('wallet3.csv',index=False)
pd.DataFrame(audit,columns='date code allfills allnet complete pnl'.split()).to_csv('audit3.csv',index=False)
pd.DataFrame(orders,columns='date kind rule coin minute touch filled half full spread'.split()).to_csv('sim3.csv',index=False)
