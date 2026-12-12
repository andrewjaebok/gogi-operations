"""Run with extracted V6.22 artifact 16584519194 in x1/."""
import pandas as pd
a=pd.read_json('x1/v622_attribution.json')
c=pd.read_json('x1/v622_checkpoints.json')
for side in ['short','long']:
 t=c[(c.variant=='baseline')&(c.side==side)&(c.sec==30)].copy()
 t['opposed']=t.aligned_flow<0
 t['holding']=t.gross>=0
 print(side,t.groupby(['holding','opposed']).net_pnl.agg(['count','mean']))
z=a[(a.variant=='baseline')&(a.side_name=='short')].sort_values(['day','entry_sec'])
d=z.groupby(['period','day']).pnl.sum().reset_index()
for p,x in d.groupby('period'):
 print(p,len(x),(x.pnl>0).sum(),x.pnl.sum(),x.pnl.max(),x.pnl.sum()-x.pnl.max())
print('first entry UTC time and full day PnL')
d['early']=z.groupby(['period','day']).entry_sec.min().values<43200
print(d.groupby(['period','early']).pnl.agg(['count','sum','mean']))
import glob
m=pd.concat([pd.read_csv(f) for f in glob.glob("legacy_data/*.csv")])
m.index=pd.to_datetime(m.iloc[:,0],unit='ms',utc=True)
m=m.sort_index()
assert m.index.is_unique and (m.index.to_series().diff().dropna()==pd.Timedelta(minutes=1)).all()
price=m.iloc[:,4].astype(float)
volume=m.iloc[:,5].astype(float)
cut=pd.to_datetime(d.day,utc=True)+pd.to_timedelta(z.groupby(['period','day']).entry_sec.min().values,unit='s')
last=cut.dt.floor('min')-pd.Timedelta(minutes=1)
d['prior_hour_pct']=100*price.pct_change(60).loc[last].values
d['volume_ratio']=(volume.rolling(15).mean()/volume.shift(15).rolling(120).mean()).loc[last].values
d['falling']=d.prior_hour_pct<0
d['busy']=d.volume_ratio>=2
assert not d.isna().any().any()
for flag in ['falling','busy']:
 print(d.groupby(['period',flag]).pnl.agg(['count','sum','mean']))
 print(d.groupby(flag).pnl.agg(['count','sum','mean','max']))
d['later_pnl']=d.pnl-z.groupby(['period','day']).pnl.first().values
print(d.groupby('busy').later_pnl.agg(['count','sum','max']))
print(d.groupby('busy').pnl.apply(lambda v:(v>0).sum()))
d.to_csv('first_signal_days.csv',index=False)
for cutoff in [1.5,1.75,2,2.25,2.5,3]:
 v=d.loc[d.volume_ratio<cutoff,'pnl']
 print('sensitivity below',cutoff,len(v),round(v.sum(),2),round(v.sum()-v.max(),2))
