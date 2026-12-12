from rebuild import *
import json
x=pd.read_pickle('paths.pkl').sort_values('t')
px=pd.concat([pd.read_pickle('px%d.pkl'%i) for i in range(4,18)])
bycoin={k:dict(v.droplevel(0)) for k,v in px.groupby(level=0)}
a=[]
for u in x.itertuples():
 ticks=bycoin[u.coin]
 path=[round((ticks[i]/u.price-1)*1e4,2) if i in ticks else None for i in range(u.t//60000-60,u.finish//60000+31)]
 a.append([u.code,u.coin,u.t,u.finish,u.side,round(u.net,2),round(u.maker*100,1),u.inN,u.outN,u.price,u.last,path,u.addtime,u.addpx,u.close1,u.exit1,round(u.frac*100,1)])
open('chartdata','w').write(json.dumps(a,separators=(',',':')).replace('NaN','null').replace('<','\\u003c'))
