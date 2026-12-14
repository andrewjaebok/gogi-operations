from pathlib import Path
exec(Path('decision45.py').read_text().split('z=breakout()')[0])
market45=trade(breakout(),False)
exec(Path('replay44.py').read_text().split('def calc(')[0])
v44=run(signals('confirm'),'limit')
v44['src']='reversal'
alltr=pick(a,v44[base],market45)
alltr=alltr[alltr.entry>=ts('2026-01-02')].copy()
alltr['date']=pd.to_datetime(alltr.entry,unit='ms').dt.strftime('%Y-%m-%d')
ref=pd.read_csv('frequency45.csv')
recent=alltr[alltr.date>='2026-10-01']
print(len(recent),len(ref))
assert list(recent.entry)==list(ref.entry) and np.allclose(recent.gross,ref.gross,atol=1e-7)
pd.concat([a,v44[base],market45],ignore_index=True).sort_values('entry',kind='stable').to_csv('streams47.csv',index=False)
alltr.to_csv('baseline47.csv',index=False)
