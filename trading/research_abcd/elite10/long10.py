import pandas as pd
d=pd.read_csv('forward10.csv').query("scale==1667 and style=='mid' and lag==1 and orders>0 and side==1").sort_values(['first','ms'])
end=0;ix=[]
for a in d.itertuples():
 if a.first>end:ix.append(a.Index);end=a.close
g=d.loc[ix]
rows=[]
for b in [0,3,9,10,25,80,160]:
 q=g.gross-g.turnover*b/20000
 rows.append([len(g),b,q.sum(),q.mean(),q.gt(0).mean(),-q[q>0].mean()/q[q<0].mean(),q.min()])
pd.DataFrame(rows,columns='n bp net mean win payoff worst'.split()).to_csv('long10.csv',index=False)
