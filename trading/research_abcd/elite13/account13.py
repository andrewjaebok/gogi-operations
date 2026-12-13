import pandas as pd,glob,numpy as np
frames=[]
for venue in ['K','US']:
 if not glob.glob(venue+'13.csv'):continue
 d=pd.read_csv(venue+'13.csv')
 for name,a in d.groupby('rule'):
  for bp in [4,10,25]:
   for cap in ['cash','volume']:
    bal=peak=1000;dd=0;out=[]
    fee=bp/20000
    for r in a.sort_values('entry').itertuples():
     size=min(600,bal/(1+fee),5/(.005+2*fee),r.prior_usd*.02 if cap=='volume' else 600)
     if size<10:continue
     pnl=size*(r.ret-fee*(2+r.ret))
     bal+=pnl;peak=max(peak,bal);dd=max(dd,peak-bal);out.append(pnl)
    x=pd.Series(out)
    frames.append([venue,name,bp,cap,len(x),bal,dd,x.gt(0).mean(),-x[x>0].mean()/x[x<0].mean(),x.min(),x.lt(-5).sum()])
x=pd.DataFrame(frames,columns='venue rule bp sizing n ending drawdown win payoff worst above_risk'.split())
print(x.query("bp==10 and sizing=='cash'").round(3).to_string(index=False));x.to_csv('account13.csv',index=False)
