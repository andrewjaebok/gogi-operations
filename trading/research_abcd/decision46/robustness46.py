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
out=[]
for strategy in ['five','twoLoss']:
 for name,s,e in [('earlier','2026-01-02','2026-10-01'),('Q3','2026-07-01','2026-10-01'),('nov','2026-11-01','2026-12-01'),('recent','2026-10-01','2026-12-14')]:
  for fee in [.001,.0025]:
   bal=1000;pn=[];dates=[];losses=0;day=''
   for t in alltr[alltr.date.between(s,e,inclusive='left')].itertuples():
    if day!=t.date:day=t.date;losses=0
    if strategy=='twoLoss' and losses>=2:continue
    p=min(bal/(1+fee/2),600)*(t.gross-fee*(1+t.gross/2));bal+=p;losses+=int(p<0);pn.append(p);dates.append(day)
   v=pd.Series(pn);d=v.groupby(dates).sum()
   out.append([strategy,name,fee,len(v),len(d),v.sum(),(v>0).mean(),-v[v>0].mean()/v[v<0].mean(),-v[v>0].sum()/v[v<0].sum(),v.sum()-d.max()])
r=pd.DataFrame(out,columns='rule period cost trades days net win payoff pf exbest'.split());print(r.round(3).to_string(index=False));r.to_csv('validation46.csv',index=False)
