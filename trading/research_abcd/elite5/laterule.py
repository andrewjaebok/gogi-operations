import pandas as pd,numpy as np,glob
from pathlib import Path
rows=[];scope=[]
for folder in ['iv','late']:
 files=sorted(glob.glob(folder+'/w*.csv.gz'))
 print(folder,len(files))
 for f in files:
  date=Path(f).name[1:11]
  block='discovery' if date>='2026-08-20' else ('Aug' if date>='2026-08-01' else ('reviewed' if '2026-07-01'<=date<='2026-07-14' else 'new'))
  x=pd.read_csv(f,dtype={'order_id':'uint64'})
  if x.empty:continue
  x=x.sort_values(['coin','t','order_id'],kind='stable')
  x['ep']=x.s.eq(0).groupby(x.coin).cumsum()
  p=pd.read_csv(folder+'/p'+date+'.csv.gz')
  for (coin,k),a in x.groupby(['coin','ep']):
   if k==0 or coin not in ('BTC','ETH') or a.iloc[0].sign_!=1:continue
   scope.append([block,date,coin])
   total=(a.p*a.q*a.sign_.eq(1)).cumsum()
   tape=p[p.coin==coin].sort_values('sec')
   def get(tm):
    b=tape[(tape.sec*1000>=tm)&(tape.sec*1000<tm+5000)]
    return b.mid.iloc[0] if len(b) else np.nan
   for amount in [100000,250000,500000,1000000]:
    if total.max()<amount:continue
    b=a.loc[total.ge(amount)].iloc[0]
    if pd.to_datetime(b.t+660000,unit='ms').strftime('%Y-%m-%d')!=date:continue
    exitp=get(b.t+660000)
    for delay in [1,5,15,30]:
     ent=get(b.t+1000*delay)
     rows.append([block,date,coin,k,amount,delay,b.t,ent,exitp,250*(exitp/ent-1)])
s=pd.DataFrame(rows,columns='block day asset episode threshold lag event_ms price exit gross'.split())
s.round(7).to_csv('late_events.csv',index=False)
print(pd.DataFrame(scope).groupby(0).size())
stats=[]
for (block,amount,lag),a in s.groupby(['block','threshold','lag']):
 for cost in [10,25]:
  q=a.gross.dropna()-250*cost/10000;d=q.groupby(a.loc[q.index,'day']).sum()
  stats.append([block,amount,lag,cost,len(a),len(q),len(d),q.sum(),q.gt(0).sum(),q.gt(0).mean(),-q[q>0].mean()/q[q<0].mean(),q.sum()-d.max(),q.min(),sum(q<-5)])
z=pd.DataFrame(stats,columns='period threshold lag bps signals usable days net winners win payoff exbest worst over5'.split())
print(z[(z.threshold==1000000)&((z.bps==10)|(z.lag==1))].round(3).to_string(index=False))
print(z[(z.threshold!=1000000)&(z.lag==1)&(z.bps==10)].round(3).to_string(index=False))
z.round(6).to_csv('late_results.csv',index=False)
