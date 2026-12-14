"""Paper portfolio V47.1. Retain adaptive, reversal, and reclaim signals only."""
from review47 import x,simulate,pd,np
from pathlib import Path
from study36 import bars,idx,ts,B,D,tapes,coins
base=['src','entry','exit','asset','gross']
exec('def trade('+Path('decision45.py').read_text().split('def trade(')[1].split('z=breakout()')[0])
z=pd.read_pickle('events47.pkl')
def portfolio(mode='V47.1'):
 reclaim=z.src.eq('reclaim')
 options={'V46.1':z.j>0,'V47.1':reclaim,'confirmation':reclaim|z.hold,'strongFlow':reclaim|(z.flow>.5),'highRange':reclaim|(z.range1>=.01),'adaptiveReversal':z.j<0}
 raw=list(z.loc[options[mode],['j','neg','asset','src','close']].itertuples(index=False,name=None))
 m=trade(raw,False)
 m['date']=pd.to_datetime(m.entry,unit='ms').dt.strftime('%Y-%m-%d')
 m['month']=m.date.str[:7]
 return pd.concat([x[x.src.isin(['adaptive','reversal'])][base+['date','month']],m[m.date>='2026-01-02']],ignore_index=True).sort_values('entry',kind='stable')
if __name__=='__main__':
 rows=[];ledger=[]
 for mode in ['V46.1','V47.1','confirmation','strongFlow','highRange','adaptiveReversal']:
  y=portfolio(mode)
  for period,q in [('JanSep',y[y.month<'2026-10']),('Q3',y[y.month.between('2026-07','2026-09')]),('OctDec',y[y.month>='2026-10']),('full',y)]+list(y.groupby('month')):
   t=simulate(q)
   if period=='full' and mode in ['V46.1','V47.1']:
    ledger.append(t.assign(version=mode))
   if mode=='V46.1' and period=='JanSep':assert abs(t.net.sum()+246.9631)<.001
   if mode=='V46.1' and period=='OctDec':assert abs(t.net.sum()-33.6062)<.001
   v=t.net;w=v[v>0];l=-v[v<0];d=t.groupby('date');eq=np.r_[1000,1000+v.cumsum()]
   assert (t.entry.values[1:]>t.exit.values[:-1]).all() and (t.entry//D==t.exit//D).all() and (d.size()<=5).all()
   rows.append([mode,period,len(v),d.ngroups,(d.size()>=2).sum(),len(w),t.win.mean(),w.mean()/l.mean(),w.sum()/l.sum() if len(l) else np.nan,t.before.sum(),v.sum(),simulate(q,.0025).net.sum(),v.sum()-d.net.sum().max(),max(np.maximum.accumulate(eq)-eq)])
 r=pd.DataFrame(rows,columns='version period trades days multi wins win payoff pf gross net stress exbest drawdown'.split());r.round(6).to_csv('results47.csv',index=False)
 pd.concat(ledger).round(9).to_csv('ledger47.csv',index=False)
 print(r[~r.period.str.startswith('20')].round(3).to_string(index=False));print(r[r.period.str.startswith('20')].pivot(index='period',columns='version',values='net').round(2))
