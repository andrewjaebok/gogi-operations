import pandas as pd,numpy as np
x=pd.read_csv('streams47.csv')
x=x[x.entry>=pd.Timestamp('2026-01-02').value//1000000].copy()
x['date']=pd.to_datetime(x.entry,unit='ms').dt.strftime('%Y-%m-%d')
x['month']=x.date.str[:7];x['mins']=(x.exit-x.entry)/60000
x['reason']=np.select([x.mins>=240,x.gross<=-.004999,x.gross>=.019999],['time','stop','target'],'other')
def simulate(q,cost=.001):
 busy=day=-1;sel=[];cash=1000
 for t in q.itertuples():
  if t.date!=day:day=t.date;loss=n=0
  if loss>=2 or n>=5 or t.entry<=busy:continue
  size=min(600,cash/(1+cost/2))
  net=size*(t.gross-cost*(1+t.gross/2));cash+=net
  loss+=int(net<0);n+=1;busy=t.exit
  sel.append([t.Index,n,net,size*t.gross,net>0])
 return q.loc[[r[0] for r in sel]].join(pd.DataFrame(sel,columns=['id','seq','net','before','win']).set_index('id'))
if __name__=='__main__':
 q=simulate(x[x.month<'2026-10'])
 print(len(q),q.before.sum(),q.net.sum())
 for k in ['src','reason','asset','month','seq']:
  print(q.groupby(k).agg({'win':['size','sum'],'before':'sum','net':'sum','mins':'median'}).round(2))
 print(pd.crosstab(q.src,q.reason));print(q.groupby(['month','src']).net.sum().unstack().round(1))
