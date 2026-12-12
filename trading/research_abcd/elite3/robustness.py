from uncap import *
files=sorted(glob.glob('evidence/f*.csv.gz'))
raw=pd.concat([process(f) for f in files],ignore_index=True)
raw['code']=raw.w.map(codes.code);raw['month']=raw.day.str[5:7]
print(raw.groupby(['month','code']).net.agg(['size','sum']))
print(raw[raw.day=='2026-11-16'].groupby('code').net.agg(['size','sum']))
raw['entrytype']=np.select([raw.waitadd<1/60,raw.waitadd>=1,raw.waitadd.notna()],['rapid','delayed','other'],'single')
h=raw.groupby(['month','code','entrytype']).agg(n=('net','size'),pnl=('net','sum'),win=('win','mean'),turn=('turn','sum'),delay=('waitadd','median'),fraction=('initial','median'),adverse=('adverse','mean'),exitqty=('frac','median'),firstclose=('delay','median'),hold=('mins','median'))
h['bp']=10000*h.pnl/h.turn
h.round(5).to_csv('orderstyle.csv')
print(h[['n','pnl','win','fraction','adverse','bp']].round(3))
print(raw.groupby(['month','code']).day.nunique())
