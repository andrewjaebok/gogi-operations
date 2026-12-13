import pandas as pd,numpy as np,glob,json
M=60000
h=pd.read_csv('minutes/market.csv.gz'); markets={c:v.set_index('t')[['o','h','l']] for c,v in h.groupby('coin')}
x=pd.concat([pd.read_csv(f) for f in glob.glob('main12.csv')+glob.glob('peer12.csv')+glob.glob('early12.csv')])
us={}
for f in glob.glob('us12/*.json'):
 if 'book' in f:continue
 b=pd.DataFrame(json.load(open(f)))
 if b.empty:continue
 b=b.set_index(0)[[1,2,3,8]].astype(float)
 b.columns=['o','h','l','n'];us[int(f.split('/')[1][:-5])]=b[b.n>0][['o','h','l']]
btc=h[h.coin=='BTC'].set_index('t').c
r=btc/btc.shift(60)-1
starts=r[(r<=-.01)&(r.shift(1)>-.01)].index
controls=pd.DataFrame(dict(code='drop',asset='BTC',first_ms=starts,prior=r.loc[starts].values,threshold=0,signal=starts))
x=pd.concat([x,controls]).sort_values('signal')
rows=[]
for venue in ['HL','US']:
 for delay in [0,1,2]:
  for (who,size),a in x.groupby(['code','threshold']):
   if who=='drop' and (delay or venue=='US'):continue
   end=0
   for v in a.itertuples():
    t=v.signal;j=(t//M+2+delay)*M
    if j<=end or (j+240*M)//86400000!=t//86400000:continue
    b=markets[v.asset] if venue=='HL' else us.get(v.first_ms) if who!='drop' else None
    if b is None or j not in b.index:continue
    p=b.at[j,'o']
    tape=b.loc[j:j+245*M]
    for stamp,(o,hi,lo) in zip(tape.index,tape.to_numpy()/p-1):
     if stamp>=j+240*M:ret=o;why='time';break
     if o>=.02:ret=.02;why='target';break
     if lo<=-.005:ret=min(o,-.005);why='stop';break
     if hi>=.02:ret=.02;why='target';break
    else:continue
    end=stamp
    rows.append([venue,delay,who,size,v.asset,v.first_ms,j,end,ret,why])
d=pd.DataFrame(rows,columns='venue delay code threshold asset first_ms entry exit ret why'.split())
d['month']=pd.to_datetime(d.entry,unit='ms').dt.month
d.to_csv('trades12.csv',index=False)
out=[]
for key,a in d.groupby(['venue','delay','code','threshold']):
 for lab,g in [('all',a),('old',a[a.month>=5]),('early',a[a.month<5]),('late',a[a.month>=9])]:
  if g.empty:continue
  for bp in [4,10,15,25]:
   q=600*(g.ret-bp/1e4*(1+g.ret/2))
   days=q.groupby(g.entry//86400000).sum()
   out.append([*key,lab,bp,len(g),len(days),q.sum(),q.gt(0).mean(),-q[q>0].mean()/q[q<0].mean(),-q[q>0].sum()/q[q<0].sum() if min(q)<0 else np.nan,q.sum()-days.max(),q[g.month!=6].sum(),q.min()])
s=pd.DataFrame(out,columns='venue delay code threshold period bp n days net win payoff PF exbest exJune worst'.split())
s.round(6).to_csv('scores12.csv',index=False)
print(s.query('delay==0 and period!="late" and bp==10').round(3).to_string(index=False))
