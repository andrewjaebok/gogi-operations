"""V47.2 paper replay. Reads signal histories only. No execution interface."""
from pathlib import Path
import numpy as np,pandas as pd
root=Path(__file__).resolve().parent
def replay(signals,mode='adaptive',fee=.001):
 allowed={'adaptive':['adaptive'],'pair':['adaptive','reversal'],'reversal':['reversal']}[mode]
 capital=1000;last=-1;day=None;records=[]
 for r in signals[signals.src.isin(allowed)].sort_values('entry',kind='stable').itertuples():
  session=r.entry//86400000
  if day!=session:day=session;n=losses=0
  if r.entry<=last or losses>=2 or n>=5:continue
  size=min(600,capital/(1+fee/2));net=size*(r.gross-fee*(1+r.gross/2))
  capital+=net;losses+=int(net<0);last=r.exit;n+=1
  assert last//86400000==day and last>=r.entry
  records.append([r.src,r.asset,r.entry,r.exit,r.date,net,capital])
 return pd.DataFrame(records,columns='src asset entry exit date net balance'.split())
if __name__=='__main__':
 x=pd.read_csv(root/'candidates47.csv')
 x['date']=pd.to_datetime(x.entry,unit='ms',utc=True).dt.strftime('%Y-%m-%d')
 rows=[]
 for m in ['adaptive','pair','reversal']:
  for label,s,e in [('JanSep','01-02','10-01'),('OctDec','10-01','12-14'),('afterFit','07-01','12-14'),('year','01-02','12-14'),('nov','11-01','12-01'),('week','12-07','12-14')]:
   a=x[x.date.between('2026-'+s,'2026-'+e,inclusive='left')]
   t=replay(a,m);v=t.net;w=v[v>0];l=-v[v<0];d=t.groupby('date')
   if label=='year':t.to_csv(root/(m+'47.csv'),index=False)
   rows.append([m,label,len(v),d.ngroups,(d.size()>=2).sum(),len(w),len(w)/len(v),w.mean()/l.mean(),w.sum()/l.sum(),v.sum(),replay(a,m,.0025).net.sum(),v.sum()-d.net.sum().max()])
 r=pd.DataFrame(rows,columns='mode period trades days multi wins win payoff pf net stress exbest'.split())
 assert np.isclose(r.iloc[6].net,29.177,atol=.001)
 r.round(6).to_csv(root/'paper47.csv',index=False);print(r.round(3).to_string(index=False))
