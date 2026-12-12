from rebuild import *
e=pd.read_pickle('event3.pkl')
assert len(glob.glob('evidence/*.csv.gz'))==112
assert len(e)==2999
x=pd.concat([pd.read_pickle(n+'.pkl') for n in ['before','nov']]).join(codes,on='w',rsuffix='_c')
x=x[x.code.isin(['W04','W05','W27'])]
rows=[]
for name,table in [('90d',x),('July',e[e.period=='July']),('Nov',e[e.period=='Nov'])]:
 for code,g in table.groupby('code'):
  a=g[g['add']]
  rows.append(dict(period=name,wallet=code,n=len(g),days=g.day.nunique(),net=g.net.sum(),turn=g.turn.sum(),basis_points=10000*g.net.sum()/g.turn.sum(),med_entry=g.entry.median(),top_day=g.groupby('day').net.sum().max(),add_n=len(a),adverse=int(a.adverse.sum()),median_second_bp=a.addBP.median(),first_exit_s=g.delay.median()*60,exit30_45=sum(g.delay.between(.5,.75)),hold_s=g.mins.median()*60,exit_count=g.outN.median(),fraction=g.frac.median(),pre15_observed=g.pre.count() if name!='90d' else None,contrarian=(g.pre*g.side<0).sum() if name!='90d' else None))
z=pd.DataFrame(rows);z.round(5).to_csv('diagnostics.csv',index=False);print(z.round(3).to_string(index=False))
for label,g in e[e.code=='W27'].groupby('period'):
 a=g.dropna(subset=['mark1','mark3','mark0'])
 print(label,len(a),(a.mark1-a.mark0).mean(),(a.mark3-a.mark1).mean(),(a.mark3-a.mark1).median(),(a.mark3-a.mark1-10).mean())
