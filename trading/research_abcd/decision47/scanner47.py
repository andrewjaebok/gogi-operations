from study36 import bars,idx,ts,B,D,tapes,np,pd,coins
from pathlib import Path
exec('def breakout():'+Path('decision45.py').read_text().split('def breakout():')[1].split('z=breakout()')[0])
base=['src','entry','exit','asset','gross']
z=breakout()
features=[]
for k,b in bars.items():
 h=b.h.rolling(12,min_periods=9).max();l=b.l.rolling(12,min_periods=9).min()
 v=b.usd.rolling(6).sum()
 f=pd.DataFrame(dict(range1=h/l-1,position=(b.c-l)/(h-l),flow=2*b.buy.rolling(3).sum()/b.usd.rolling(3).sum()-1,turn=v,ret=b.c/b.c.shift(12)-1,btc=bars['BTC'].c/bars['BTC'].c.shift(12)-1,vol=b.usd/b.usd.shift().rolling(12).median(),hold=b.c>b.h.shift(),change=b.c/b.c.shift()-1))
 f['asset']=k;f['entry']=idx+2*B
 features.append(f[f.entry>=ts('2024-10-01')])
t=pd.concat(features).set_index(['entry','asset'])
events=pd.DataFrame(z,columns='j neg asset src close'.split())
events['entry']=idx[events.j]
events=events.join(t,on=['entry','asset'])
events.to_pickle('events47.pkl')
events[events.entry>=ts('2026-01-02')].to_csv('signals47.csv',index=False)
