from study40 import a,load,stats,pd,np
b=load('new40')
M=60000;D=1440*M
h=pd.read_csv('minutes/market.csv.gz').query("coin in ['BTC','ETH']").set_index(['coin','t']).o
assert h.index.is_unique
rows=[];ledger=[]
def run(x,label):
 x=x[x.coin.isin(['BTC','ETH'])].sort_values(['t','wallet','coin'])
 for lag in [1,2,6]:
  for mode in ['flat','reduce']:
   j=(x.t//M+lag)*M
   t=x.finish.where(x.end==0,2000000000000) if mode=='flat' else x.firstExit.fillna(2000000000000)
   # decision at j. Only enter if source has not exited before j
   e=np.minimum((t//M+lag)*M,j+240*M).fillna(j+240*M).astype('int64')
   z=x.drop(columns='ep').assign(j=j,e=e)
   z=z[(j//D==x.t//D)&((j+240*M)//D==j//D)&(t>=j)]
   for col in ['j','e']:z[col+'p']=h.reindex(pd.MultiIndex.from_arrays([z.coin,z[col]])).values
   for side,k in [('both',0),('long',1),('short',-1)]:
    y=z if k==0 else z[z.side==k]
    free=0;day=-1;n=0;tr=[]
    for u in y.itertuples():
     if u.j<free or np.isnan(u.jp):continue
     if day!=u.day:n=0;day=u.day
     if n>=5:continue
     assert np.isfinite(u.ep)
     n+=1;free=u.e+M
     tr.append((day,u.wallet,u.coin,u.side,u.j,u.e,u.jp,u.ep))
    if not tr:continue
    q=pd.DataFrame(tr,columns='day source asset direction start end price out'.split())
    g=q.out/q.price-1
    for bp in [0,4,10,25]:
     cost=bp/10000
     p=600*(g*q.direction-cost*(1+g/2))
     if 1000+p.cumsum().min()<=601:
      cash=1000;vals=[]
      for v in p:
       v*=min(1,cash/(600*(1+cost/2)));cash+=v;vals.append(v)
      p=pd.Series(vals)
     d=p.groupby(q.day)
     eq=np.r_[1000,1000+p.cumsum()]
     rows.append(dict(label=label,lag=lag,mode=mode,side=side,cost=bp,days=d.ngroups,multi=(d.size()>=2).sum(),green=(d.sum()>0).sum(),**stats(p),exDay=p.sum()-d.sum().max(),dd=max(np.maximum.accumulate(eq)-eq)))
     if bp==10 and lag==1 and mode=='flat' and label in ['W05','W14','pool','daily']:ledger.append(q.assign(label=label,side=side,pnl=p))
for w,x in a.groupby('wallet'):run(x,w)
run(a[a.wallet.isin(['W05','W14'])],'daily')
run(b,'pool')
for w,x in b.groupby('wallet'):run(x,w)
r=pd.DataFrame(rows);r.round(6).to_csv('copy40.csv',index=False)
pd.concat(ledger).to_csv('ledger40.csv',index=False)
s=r.query('lag==1 and cost==10 and mode=="flat"')
print(s[s.label.isin(['daily','W05','W14','pool','W27'])].round(3).to_string(index=False))
print(s[s.label.str.startswith('S')].groupby('side').agg({'net':['sum','count',lambda x:(x>0).sum()],'days':'max','n':'sum'}))
print(r.query('days>=166 or (days>=7 and label.str.startswith("S") and pay>=2 and cost==10)').shape)
