from rebuild import *
a=pd.concat([pd.read_pickle('before.pkl'),pd.read_pickle('nov.pkl')]).join(codes,on='w',rsuffix='_c').dropna(subset=['code'])
g=a.groupby('code')
d=g.agg(positions=('net','size'),markets=('coin','nunique'),days=('day','nunique'),net=('net','sum'),turnover=('turn','sum'),win=('win','mean'),hold_seconds=('mins',lambda t:t.median()*60),multi_exit=('multi','mean'),staged=('staged','mean'),multi_entry=('add','mean'),first_exit_fraction=('frac','median'))
d['payoff']=g.gain.mean()/g.loss.mean()
d['bp']=10000*d.net/d.turnover
d['lessbestday']=d.net-a.groupby(['code','day']).net.sum().groupby(level=0).max()
d['maker']=(a.maker*a.turn).groupby(a.code).sum()/d.turnover
d['style']=np.select([d.hold_seconds<5,d.maker>=.8,d.hold_seconds<300,d.multi_entry>=.5],['under 5 seconds','maker heavy','under 5 minutes','multiple entries'],default='other intraday')
print(d[d.payoff>=2][['positions','payoff','hold_seconds','lessbestday']])
print(d.loc[['W04','W05','W24','W27']].round(4).to_string())
d.round(6).to_csv('styles.csv')
print(d.positions.sum(),d['style'].value_counts())
