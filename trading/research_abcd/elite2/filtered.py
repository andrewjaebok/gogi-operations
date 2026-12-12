from rebuild import *
p=pd.read_pickle('before.pkl')
for tag,c in [('prior',p[p.w.isin(codes.index)]),('nov',pd.read_pickle('paths.pkl'))]:
 a=c[c.clean].copy()
 print(tag,'clean',len(a))
 for subset in [a,a[a.mins>=5]]:
  for ref in ['deltaFirst','deltaLast']:
   u=subset[ref]
   print(ref,len(u),u.sum(),(u/subset.entry*10000).median(),u.sum()-u.groupby(subset.w).sum().max())
 print('fees stressed cost')
 for b in [0,1,5,10]:
  g=(c.net-c.turn*b/10000).groupby(c.w).sum()
  print(b,(g>0).sum(),g.sum())
