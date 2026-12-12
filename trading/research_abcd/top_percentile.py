"""Extract hashed-fills artifact to sample/. Run with pandas 2.2, NumPy."""
import numpy as np,pandas as pd,os
def day(i):
 x=pd.read_csv(f'sample/{i}.csv.gz',dtype={'w':'uint64','order_id':'uint64','direction':'category','coin':'category'})
 x["stamp"]=x.t//60000
 prices=x[x.coin.isin(["BTC","ETH","SOL"])].groupby(["coin","stamp"],observed=True).p.median()
 x=x.sort_values(['w','coin','t','order_id'],kind='stable').reset_index(drop=True)
 x['end']=(x.s+x.sign_*x.q).round(8)
 o=x.direction.isin(['Open Long','Open Short'])
 c=x.direction.isin(['Close Long','Close Short'])
 keys=['w','coin']
 x['ep']=x.s.eq(0).groupby([x.w,x.coin],observed=True).cumsum()
 keys+=['ep']
 g=x.groupby(keys,sort=False,observed=True)
 prev=g.end.shift()
 x['bad']=~(o|c)|((prev.fillna(0)-x.s).abs()>1e-7)|x.net.isna()
 x['usd']=x.p*x.q
 x['maker']=x.usd*(~x.crossed)
 x['op']=x.order_id.where(o,0)
 x['cl']=x.order_id.where(c,0)
 x['entry']=x.p.where(o)
 x['entrysize']=x.q.where(o)
 x['entryusd']=x.usd.where(o)
 x['exitusd']=x.usd.where(c)
 x['islong']=x.sign_==1
 x['partial']=c&x.end.ne(0)
 x['add']=o&x.s.ne(0)&x.order_id.ne(g.order_id.shift())
 x['against']=x['add']&((x.p-g.p.transform('first'))*x.sign_<0)
 a=g.agg(t=('t','first'),finish=('t','last'),bad=('bad','max'),end=('end','last'),long=('islong','first'),partial=('cl','nunique'),adds=('op','nunique'),against=('against','max'),net=('net','sum'),turn=('usd','sum'),maker=('maker','sum'),entry=('entryusd','sum'),exit=('exitusd','sum')).reset_index()
 a=a[(a.ep>0)&(~a.bad)&(a.end==0)&(a.entry>0)&(a.exit>0)].copy()
 a['partial']=a.partial>2
 a['adds']=a['adds']>2
 a['min']=(a.finish-a.t)/60000
 a['day']=i
 a["stamp"]=a.t//60000
 def prior(j):return prices.reindex(pd.MultiIndex.from_arrays([a.coin,a.stamp-j])).values
 r=prior(1)/prior(16)-1
 a["follow15"]=np.where(np.isfinite(r)&(r!=0),(r>0)==a.long,np.nan)
 a['win']=a.net>0
 a['gain']=a.net.clip(lower=0)
 a['loss']=(-a.net).clip(lower=0)
 a['best']=a.net
 a['major']=a.coin.isin(['BTC','ETH','SOL'])
 a['wtime']=a['min'].where(a.win);a['ltime']=a['min'].where(a.net<0)
 print(i,len(x),len(a),a.w.nunique(),flush=True)
 return a
if not os.path.exists('episodes.pkl'):
 t=pd.concat([day(i) for i in range(4,18)],ignore_index=True)
 t.to_pickle('episodes.pkl')
else:t=pd.read_pickle('episodes.pkl')
def stats(t):
 g=t.groupby('w')
 a=g[['net','turn','maker','gain','loss']].sum()
 a['maker']/=a.turn
 a['bp']=1e4*a.net/a.turn
 a['days']=g.day.nunique();a['n']=g.size();a['coins']=g.coin.nunique()
 a['lessbest']=a.net-g.net.max()
 a['payoff']=g.gain.sum()/g.win.sum()/(g.loss.sum()/g.net.agg('size').sub(g.win.sum()))
 a[['win','long','adds','partial','major','against']]=g[['win','long','adds','partial','major','against']].mean()
 a[['min','wtime','ltime','entry']]=g[['min','wtime','ltime','entry']].median()
 a['topcoin']=t.groupby(['w','coin'],observed=True).size().groupby(level=0).max()/a.n
 return a
b=stats(t[t.day<=10]);b=b[(b.n>=10)&(b.days>=3)].sort_values('net',ascending=False)
k=len(b)//100
print('eligible',len(b),'top',k)
f=stats(t[t.day>10])
def summarize(group,label):
 later=f.reindex(group.index).dropna(subset=['n'])
 print(label,len(group),'min pnl',group.net.min(),'lessbest+',sum(group.lessbest>0),'follow',len(later),'profitable',sum(later.net>0),'median',later.net.median(),'sum',later.net.sum())
 print(group.median().round(4).to_dict())
 print('subsets', (group.maker>.5).sum(),(group['min']<5).sum(),(group.wtime>group.ltime).sum(),(group.payoff>=2).sum())
top=b.iloc[:k];rest=b.iloc[k:]
summarize(top,'top');summarize(rest,'rest')
summarize(b.nlargest(k,'bp'),'efficiency')
print('overlap',len(top.index.intersection(b.nlargest(k,'bp').index)))
def detail(group,label):
 u=t[(t.day<=10)&t.w.isin(group.index)]
 h=u.groupby('w')
 print(label,'median follow',h.follow15.mean().median(),'wallet coverage',h.follow15.mean().count(),'events',u.follow15.count(),'both times',sum(group.wtime.notna()&group.ltime.notna()))
 print('median among mixed',group.loc[group.wtime.notna()&group.ltime.notna(),'payoff'].median())
 print('most traded',u.coin.value_counts().head(7).to_dict())
 print('pnl retained',sum(group.lessbest>0),'days pos median',u.groupby(['w','day']).net.sum().gt(0).groupby(level=0).sum().median())
 print('net check',((u.exit-u.entry)*np.where(u.long,1,-1)-u.net).div(u.turn).quantile([.01,.5,.99]).to_dict())
v=rest.copy();matches=[]
for w,row in top.iterrows():
 distance=(np.log(v.turn/row.turn)).abs()
 if len(distance) and distance.min()<np.log(1.25):
  j=distance.idxmin();matches.append(j);v=v.drop(j)
m=rest.loc[matches]
if len(m):summarize(m,'matched');detail(m,'matched')
detail(top,'top');detail(rest,'rest')
for cohort,nm in [(top,'top'),(rest,'others')]:
 a=cohort.join(f.net.rename('nextnet'),how='inner')
 print(nm,'active later',len(a),'median behaviors by next week result')
 print(a.groupby(a.nextnet>0)[['maker','entry','min','partial','adds','win','payoff','long','n','bp']].median().round(3).to_string())
 h=t[(t.day<=10)&t.w.isin(cohort.index)]
 print('wallet median percent split, scale in, against first fill',cohort[['partial','adds','against']].median().to_dict())
 print('median follow 15 with 5 observations',h.groupby('w').follow15.agg(['count','mean']).query('count>=5')['mean'].describe())
 print('shares in top by method')
 for tag,ind in [('majority passive',a.maker>.5),('under 5 min',a['min']<5),('payoff >=2',a.payoff>=2),('more time winning',a.wtime>a.ltime),('mostly short',a.long<.5),('mainly split exits',a.partial>.5)]:
  print(tag,ind.sum(),(a.nextnet[ind]>0).sum(),(a.nextnet[~ind]>0).sum())
active=top.join(f.net.rename('nextnet'),how='inner')
both=active.loc[active.index.isin(f[(f.n>=10)&(f.days>=3)].nlargest(len(f[(f.n>=10)&(f.days>=3)])//100,'net').index)]
print('both',len(both))
if len(both):
 print(both[['min','long','win','maker','n','partial','adds','payoff','bp']].round(3).reset_index(drop=True).head(12).to_string())
 print('repeat unique',both[['min','long','win','maker','n','partial','adds','payoff','bp']].median().round(3).to_dict())
print('all episodes',len(t),'dates',pd.to_datetime(t.t,unit='ms').dt.date.nunique())
print('repeat second',f.loc[both.index].median().round(3).to_dict())
print('repeat turnover btc')
for u in [both,f.loc[both.index]]:
 print('counts',sum(u['min']<5),sum(u['adds']>.5),sum(u.partial>.5),sum(u.maker>.5),sum(u.payoff>=2),sum(u.lessbest>0))
print('repeat w2+1 combined')
h=t[t.w.isin(both.index)]
print(h.groupby(['w','coin'],observed=True).size().reset_index().sort_values(0).groupby('w').tail(1).coin.value_counts().head(10))
for var in ['adds','partial','maker','against']:
 a=top.join(f.net.rename('later'),how='inner')
 print(var,a.groupby(a[var]>a[var].median()).later.agg(['count','median','sum',lambda x:sum(x>0)]))
print('second eligible',len(f[(f.n>=10)&(f.days>=3)]))
print('next outcomes')
for name,ind in [('fast',active['min']<5),('passive',active.maker>.5),('multi exit',active.partial>.5),('add',active['adds']>.5),('multi exit slow',(active.partial>.5)&(active['min']>=5)),('slow single',(active.partial<=.5)&(active['min']>=5))]:
 u=f.loc[active[ind].index]
 print(name,len(u),sum(u.net>0),sum(u.lessbest>0),round(u.net.sum()),round(u.net.median()),sum((u.days>=3)&(u.n>=10)),len(u.index.intersection(both.index)))
print('repeat held',both[['wtime','ltime','against']].median())
out=[]
for i in range(4,11):
 x=pd.read_csv(f'sample/{i}.csv.gz',dtype={'w':'uint64','order_id':'uint64'},usecols=['w','coin','t','order_id','p','q','s','sign_','direction'])
 x=x[x.w.isin(top.index.union(m.index))].sort_values(['w','coin','t','order_id'],kind='stable')
 x['ep']=x.s.eq(0).groupby([x.w,x.coin]).cumsum()
 x=x.merge(t[t.day==i][['w','coin','ep','partial','finish','long']],on=['w','coin','ep'])
 keys=['w','coin','ep']
 x['first']=x.groupby(keys).p.transform('first')
 x=x[x.direction.str.startswith('Close')].groupby(keys).head(1).copy()
 x['spaced']=x.partial&((x.finish-x.t)>=60000)
 x['favorable']=(x.p-x['first'])*np.where(x.long,1,-1)>0
 x['change']=(x.p/x['first']-1)*np.where(x.long,1,-1)
 out.append(x)
y=pd.concat(out)
for label,co in [('top',top),('matched',m),('slow',top[top['min']>=5])]:
 z=y[y.w.isin(co.index)]
 a=z.groupby('w').spaced.mean()
 print(label,len(z),len(z[z.spaced]),'med spaced',a.median(),'fav',z[z.spaced].favorable.mean(),'first move',z[z.spaced].change.median())
 for cond in [a>.25,a<=.25]:
  u=f.loc[f.index.intersection(a[cond].index)]
  print(len(u),sum(u.net>0),round(u.net.median()),sum(u.lessbest>0))
