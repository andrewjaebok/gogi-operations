from paper17 import *
end=1797120000000
start=end-73*D
bars={k:load(k,start,end,True) for k in ['BTC','ETH','SOL']}
orig=pd.read_csv('trades17.csv').query("rule=='drop'")
rows=[]
for delay,limit in [(0,999),(1,999),(2,999),(0,1),(0,2)]:
 x=replay(bars,start,end,delay,limit)
 if not delay and limit==999:
  assert np.allclose(orig.net,x.net) and list(orig.entry)==list(x.entry.astype(str))
  x[x.entry.dt.month==12].to_csv('december_paper.csv',index=False)
 if limit==2:x[x.entry.dt.month==12].to_csv("december_capped.csv",index=False)
 for name,y in [('OctNov',x[x.entry.dt.month<12]),('Dec',x[x.entry.dt.month==12]),('week',x[x.entry>='2026-12-06'])]:
  q=y.net
  rows.append([name,5*delay,limit,len(y),sum(q>0),q.sum(),y.stress.sum(),q.sum()-q.groupby(y.entry.dt.date).sum().max()])
z=pd.DataFrame(rows,columns='period extra_minutes cap n wins net stress exbest'.split())
z.round(4).to_csv('sensitivity17.csv',index=False)
print(z.round(2))
