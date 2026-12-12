from rebuild import *
import json
assert len(glob.glob('prior/*.csv.gz'))==76
n=pd.read_pickle('paths.pkl')
p=pd.read_pickle('before.pkl')
def scores(a):
 a=a.copy()
 a['passusd']=a.maker*a.turn
 a['delayed']=a.waitadd>=1
 g=a.groupby('w')
 z=g.agg(n=('net','size'),active=('day','nunique'),pnl=('net','sum'),turn=('turn','sum'),top=('net','max'),win=('win','mean'),mins=('mins','median'),adds=('add','mean'),staged=('staged','mean'),delayed=('delayed','mean'),multi=('multi','mean'),passusd=('passusd','sum'))
 z['payoff']=g.gain.mean()/g.loss.mean()
 z['bp']=1e4*z.pnl/z.turn
 z['maker']=z.passusd/z.turn
 daily=a.groupby(['w','day']).net.sum()
 z['lessbestday']=z.pnl-daily.groupby(level=0).max()
 z['favCoin']=g.coin.agg(lambda u:u.value_counts().index[0])
 return z.drop(columns=['passusd','top'])
base=scores(p)
elite=base.reindex(codes.index)
for name,ind in [('repeat',codes['repeat']),('fast',codes.fast),('union',codes.code.notna())]:
 z=elite[ind].dropna(subset='n')
 print(name,len(z),int(z.n.sum()),sum(z.pnl>0),sum(z.lessbestday>0),sum(z.payoff>=2),sum((z.payoff>=2)&(z.lessbestday>0)&(z.n>=100)),z.pnl.sum(),z.pnl.median())
 a=p[p.w.isin(z.index)]
 q=a[a.clean]
 print('clean',len(q),q.deltaFirst.sum(),q.deltaLast.sum(),q.w.nunique(),(q.groupby('w').deltaLast.sum()>0).sum())
 print('delay',len(a[a.waitadd>=1]),a[a.waitadd>=1].adverse.mean(),a[a.staged].frac.median(),a[a.staged].fav.mean())
 print('prior metrics',z.median(numeric_only=True).round(3).to_dict())
dashboard=codes.join(scores(n).add_prefix('nov_')).join(elite.add_prefix('prior_'))
dashboard.round(5).to_csv('profiles.csv',index=False)
print(dashboard[['code','prior_n','prior_pnl','prior_payoff','prior_lessbestday','prior_mins','prior_staged']].round(2).to_string(index=False))
profiles={}
for row in dashboard.itertuples():
 tag='Repeat + fast' if row.repeat and row.fast else 'Repeat' if row.repeat else 'Fast'
 prior=f'Earlier 76 days · {int(row.prior_n)} positions across {int(row.prior_active)} active days · ${row.prior_pnl:,.0f} after reported fees.' if pd.notna(row.prior_n) else 'No eligible prior positions.'
 profiles[row.code]=[tag,f'November sample · {row.nov_n} positions · {row.nov_mins:.2f} min median hold · {row.nov_maker:.0%} maker volume · {row.nov_staged:.0%} staged exits. '+prior]
open('Elite-Traders-II.html','w').write(open('view.html').read().replace('CHARTDATA',open('chartdata').read()).replace('PROFDATA',json.dumps(profiles)))
print('matched split')
for sel in [p.day<'2026-10-01',p.day>='2026-10-01']:
 a=scores(p[sel]);print(len(a))
 if sel.iloc[0]:first=a[a.n>=10]
 else:second=a
z=first.join(second[['pnl','n','bp']].add_prefix('later_'),how='inner')
for test in [z.multi>.5,z.staged>.25,z.mins<5,z.maker>.5,z.delayed>.25]:
 print(z.groupby(test).later_pnl.agg(['size','median',lambda x:(x>0).sum()]))
