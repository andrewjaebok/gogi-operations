from phase18 import *
bars={k:read(k) for k in ['BTC','ETH','SOL']}
model=json.load(open('model18.json'))
for delay in [0,1,2]:
 x=events(bars,date('10-01'),date('12-13'),delay)
 score(x,model)
 y=replay(x)
 a=y[y.rule=='adaptive']
 print('delay',delay*5,stats(a))
 if delay:continue
 b=y[y.rule=='baseline']
 print(pd.crosstab(b.utc.dt.month,b.reason))
 print(b.groupby(b.utc.dt.month)[['trend','volatility','volume','slowing','bounce','support','breadth','hour']].median().round(4).to_string())
 print(b.groupby([b.utc.dt.month,b.reason]).net.sum())
 print('shared',len(set(a.entry)&set(b.entry)))
 print('break even',a.gross.sum()/(1+a.gross/2).sum()*10000)
 rng=np.random.default_rng(18)
 sims=np.zeros(20000)
 for m,g in a.groupby(a.utc.dt.month):
  base=b[b.utc.dt.month==m].net.values
  sims+=base[rng.random((20000,len(base))).argsort(axis=1)[:,:len(g)]].sum(axis=1)
 print('random matched counts by month',np.mean(sims),np.quantile(sims,[.025,.975]),np.mean(sims>=a.net.sum()))
 days=np.arange(date('10-01')//D,date('12-13')//D)
 def daily(q):return q.groupby(q.entry//D).net.sum().reindex(days,fill_value=0).values
 aa,bb=daily(a),daily(b)
 ix=rng.integers(0,len(days),(20000,len(days)))
 print('day bootstrap',np.quantile(aa[ix].sum(axis=1),[.025,.975]),np.quantile((aa-bb)[ix].sum(axis=1),[.025,.975]))
