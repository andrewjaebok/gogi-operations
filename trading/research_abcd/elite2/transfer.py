import pandas as pd,numpy as np,glob
rows=[]
for symbol,lot,tick in [('LTC',5,.01),('SOL',5,.01),('BTC',.01,5)]:
 f=sorted(glob.glob('data/K'+symbol+'*.csv'));assert len(f)==3
 a=pd.concat([pd.read_csv(i,header=None,names=['t','o','h','l','c','v','n']) for i in f])
 a.index=pd.to_datetime(a.t,unit='s',utc=True);assert a.index.is_unique
 a=a.where(a.v>0).reindex(pd.date_range('2026-01-01','2026-10-01',freq='min',inclusive='left',tz='UTC'))
 r=a.c/a.c.shift(15)-1
 p=a.o.shift(-2);p1=a.o.shift(-17);p2=a.o.shift(-32)
 valid=(a.index.minute==14)&(r.abs()>=.003)&p.notna()&p1.notna()&p2.notna()
 for label,side in [('follow',np.sign(r)),('fade',-np.sign(r))]:
  for period,m in [('H1',a.index.month<7),('Q3',a.index.month>6)]:
   sel=valid&m
   for how,end in [('full15',p1),('full30',p2),('half15_half30',(p1+p2)/2)]:
    cost=10000*(.0226/lot+2*tick)/p
    gross=1e4*side*(end/p-1)
    ret=(gross-cost-10)[sel]
    rows.append([symbol,label,period,how,len(ret),gross[sel].mean(),ret.mean(),ret.mean()-15,ret.gt(0).mean(),-ret[ret>0].mean()/ret[ret<0].mean(),sum(sel&(p*lot*2<=1000)),sum(sel&p.mul(lot).le(1000))])
d=pd.DataFrame(rows,columns='asset direction period exit n gross_bp net_bp stress_bp wins payoff two_lots one_lot'.split())
d.round(5).to_csv('transfer.csv',index=False)
print(d[d.exit=='half15_half30'].round(2).to_string(index=False))
