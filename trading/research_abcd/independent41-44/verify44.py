import pandas as pd,numpy as np
a=pd.read_csv('ledger44.csv').query('strategy=="confirm"')
assert (a.entry//86400000==a.exit//86400000).all()
assert (a.entry.values[1:]>a.exit.values[:-1]).all()
assert np.allclose(a.net,600*(a.gross-.001*(1+a.gross/2)))
d=a.groupby('date').net.sum().reindex(pd.date_range('2026-10-01','2026-12-13').strftime('%Y-%m-%d'),fill_value=0)
assert np.isclose(d.sum(),45.316555)
assert np.allclose(d.loc['2026-11-01':'2026-11-30'],pd.read_csv('nov44.csv')['sum'],atol=1e-5)
# Circular seven-day block bootstrap, descriptive only, ignores selection
i=np.random.default_rng(44).integers(0,len(d),(20000,11,1))
v=d.values[((i+np.arange(7))%len(d)).reshape(-1,77)[:,:74]].sum(axis=1)
print(np.percentile(v,[2.5,50,97.5]),(v<=0).mean())
print('breakeven bp',a.free.sum()/(600*(1+a.gross/2)).sum()*10000)
print(a.groupby('asset').net.agg(['size','sum']))
print(d.loc['2026-12-07':])
r=pd.read_csv('results44.csv')
print(r.query('period=="later" and net>0').round(2).to_string(index=False))
for buy,sell in [(.004,.004),(.004,.008)]:
 bal=1000
 for g in a.gross:bal+=min(600,bal/(1+buy))*(g-buy-sell*(1+g))
 print('fixed tier price sensitivity',buy,sell,bal)
