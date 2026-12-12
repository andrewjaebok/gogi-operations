import pandas as pd,numpy as np,glob
x=pd.read_csv('episodes4.csv')
l=pd.read_csv('ledger4.csv')
rates=pd.read_csv('iv/rates.csv')
rates['h']=rates.t//3600000
rates=rates.set_index(['coin','h']).rate
assert rates.index.is_unique
out=[]
for i,r in x.iterrows():
 a=l[l.id==r.id]
 t=a.time_ms.values
 for h in range(int(t[0]//3600000+1),int(t[-1]//3600000+1)):
  assert (r.symbol,h) in rates.index
 funding=sum(-r.side*rates[r.symbol,h]*u.position*u.open_vwap for h in range(int(t[0]//3600000+1),int(t[-1]//3600000+1)) for u in [a.iloc[t.searchsorted(h*3600000)-1]])
 assert np.isclose(r.net,r.realized-r.fees)
 assert abs(r.gross-r.firstOnly-r.entryEffect)<.001
 assert abs(r.gross-r.lastOnly-r.exitEffect)<.001
 out.append(funding)
x['fundingEstimate']=out
x['estimated']=x.net+x.fundingEstimate
x['scaled_bp']=x.net/x.entry*10000
x['cost10']=x.gross-.001*x.entry
x['timed10']=x.timed-.001*x.entry
x['ladder10']=x.ladder-.001*x.entry
x['counter_bps']=10000*x.first660/250
x['scaled10']=250*(x.gross/x.entry-.001)
x['sizing']=pd.cut(x.entry,[0,1000,10000,100000,1000000,np.inf])
rows=[]
for period,z in x.groupby('period'):
 print(period,z.date.nunique(),z.net.groupby(z.date).sum().max(),z.net.nlargest(3).sum(),z.net.nlargest(10).sum(),z.net.nsmallest(1).sum())
 print('delays',sum(z.firstexit.between(30,45)),z.firstexit.median(),z.hold.median(),'peak1000',(z.peak<=1000).sum(),'mae',z.mae.min(),z.mae.median(),z.mfe.max(),z.mfe.median(),'net%',(z.net>0).mean(),z.net[z.net>0].mean()/-z.net[z.net<0].mean())
 print('funding',z.fundingEstimate.sum(), 'mae hit',sum(z.mae<-5),'maxentry',z.entry.max())
 print(z.groupby('sizing',observed=True).net.agg(['size','sum','median']))
 print(z.groupby('side')[['net','entryEffect','exitEffect','fixed250','scaled10','estimated','gross','firstOnly']].sum().round(2).to_string())
 print(z.groupby('side')[['mae','mfe','peak','hold','firstexit']].median())
 for name,u in [('all',z),('long',z[z.side>0]),('short',z[z.side<0]),('one',z[z.ordersIn==1]),('multiple',z[z.ordersIn>1])]:
  for col in ['net','gross','estimated','firstOnly','lastOnly','cost10','timed10','ladder10','fixed250','scaled10','first35','first660']:
   v=u[col].dropna()
   if not len(v):continue
   daily=v.groupby(u.loc[v.index].date).sum()
   rows.append([period,name,col,len(v),v.sum(),v.mean(),v.median(),(v>0).mean(),-v[v>0].mean()/v[v<0].mean(),v.sum()-daily.max(),v.sum()-v.nlargest(3).sum(),daily.min()])
 print('constant',z.fixed250.sum(),z.scaled10.sum(),z.first660.sum(),z.first35.sum())
 q=z.dropna(subset=['timed','ladder'])
 print('matched',len(q),q[['gross','timed','ladder','cost10','timed10','ladder10']].sum().to_dict())
d=pd.DataFrame(rows,columns='period group measure n total mean median win payoff nobestday noTop3 worstday'.split())
d.round(6).to_csv('metrics4.csv',index=False)
x.round(8).to_csv('positions4.csv',index=False)
