from study36 import bars,coins,ts,pd
from phase18 import events,score,replay
from paper47 import replay as portfolio
import json
import inspect,phase18
exec(inspect.getsource(events).replace("raise ValueError('unresolved')","i=(j//D+1)*D-1;r=-.005;why='unpriced'"),phase18.__dict__)
events=phase18.events
a=events({k:bars[k] for k in coins[:3]},ts('2024-10-02'),ts('2026-01-01'))
score(a,json.load(open('model18.json')))
a=replay(a).query('rule=="adaptive"').rename(columns={'coin':'asset'})
a['src']='adaptive'
print(a.reason.value_counts())
a['date']=pd.to_datetime(a.entry,unit='ms').dt.strftime('%Y-%m-%d')
a[['src','entry','exit','asset','gross','date']].to_csv('older47.csv',index=False)
for fee in [.001,.0025]:
 t=portfolio(a,fee=fee);v=t.net
 print(fee,len(t),t.date.nunique(),v.sum(),(v>0).mean(),-v[v>0].mean()/v[v<0].mean(),-v[v>0].sum()/v[v<0].sum())
