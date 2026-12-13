import pandas as pd,glob,numpy as np
d=pd.read_csv('forward10.csv').query('used')
scores=[]
for key,a in d.groupby(['scale','style','lag']):
 for bp in [0,3,9,10,12,25]:
  q=a.gross-a.turnover*bp/20000
  scores.append([*key,bp,len(q),a.spent.mean(),a.gross.sum(),a.turnover.sum()*bp/20000,q.sum(),q.gt(0).mean(),-q[q>0].mean()/q[q<0].mean(),q.min(),q.sum()-q.groupby(a.ms//86400000).sum().max(),a.dust.sum(),a.gross.sum()*20000/a.turnover.sum()])
pd.DataFrame(scores,columns='scale style lag bp n mean_spent gross costs net win payoff worst exbest small_final_closes break_even_bp'.split()).round(6).to_csv('forward_summary10.csv',index=False)
days=[pd.Timestamp(f[-17:-7]).value//86400000000000 for f in glob.glob('raw9/sec*.gz') if f[-17:-7]>='2026-09-01']
print('days',len(days))
e=pd.read_csv('clock8.csv')
g=e[(e.ms//86400000).isin(days)].sort_values('ms')
end=0;rows=[]
marks={}
for f in glob.glob('raw9/sec*.gz'):
 if f[-17:-7]<'2026-09-01':continue
 for coin,v in pd.read_csv(f).groupby('coin'):
  marks[coin,v.sec.iloc[0]//86400]=v.set_index('sec').lastpx
cool={}
for r in g.itertuples():
 key=r.coin,r.side
 if r.ms<cool.get(key,0):continue
 cool[key]=r.ms+60000
 j=(int(r.ms)+999)//1000+1
 if j<=end or (j+621)//86400!=j//86400:continue
 v=marks[r.coin,j//86400].reindex([j,j+36,j+77,j+621],method='bfill',tolerance=4).values
 if not np.isfinite(v).all():continue
 end=j+625
 rows.append(['wallet_clock',r.ms,r.coin,r.side,r.side*(np.dot(v[1:],[.33,.33,.34])/v[0]-1)])
z=pd.concat([pd.read_csv('predict10.csv'),pd.DataFrame(rows,columns='rule t coin side gross'.split())])
stats=[]
for name,a in z.groupby('rule'):
 for bp in [0,9,10,25]:
  q=600*(a.gross-bp/1e4)
  stats.append([name,bp,len(q),q.sum(),q.mean(),q.gt(0).mean(),-q[q>0].mean()/q[q<0].mean(),q.min()])
s=pd.DataFrame(stats,columns='rule bp n net mean win payoff worst'.split())
print(s.round(3).to_string(index=False));s.to_csv('comparison10.csv',index=False)
