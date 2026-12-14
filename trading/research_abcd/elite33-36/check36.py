import pandas as pd,numpy as np
a=pd.read_csv('ledger18.csv').query("rule=='adaptive' and utc>='2026-11-01' and utc<'2026-12-01'")
b=pd.read_csv('ledger21.csv').query("method=='adaptive' and utc>='2026-11-01' and utc<'2026-12-01'")
assert np.allclose(a.net,b.net) and list(a.entry)==list(b.entry)
x=pd.DataFrame(index=pd.date_range('2026-11-01','2026-11-30'))
for n,g in [('adaptive',a),('scanner',pd.read_csv('ScannerNov.csv')),('mixed',pd.read_csv('NovemberTrades.csv').rename(columns={'inUTC':'utc'}))]:
 w=g.groupby(pd.to_datetime(g.utc).dt.normalize()).net
 x[n+'_trades']=w.size().reindex(x.index,fill_value=0)
 x[n+'_net']=w.sum().reindex(x.index,fill_value=0)
 x[n+'_balance']=1000+x[n+'_net'].cumsum()
 print(n,len(g),sum(g.net>0),g.net.sum(),g.stress.sum(),-g.net[g.net>0].mean()/g.net[g.net<0].mean(),(x[n+'_net']>0).sum())
print(x.filter(like='balance').iloc[[6,13,20,27,29]])
x.round(5).to_csv('NovemberComparison.csv',index_label='UTC')
