"""V8.4-R1: repair collection and checkpoint stages, preserve original study."""
import argparse, collections, hashlib, json, math, os
from pathlib import Path
import numpy as np
import pandas as pd
import strategy_v84_trader_behavior as v
ROOT=Path(".")
BATCH=30
def read(p):
    with open(p) as f:return json.load(f)
def write(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+".tmp")
    with open(tmp,"w") as f:json.dump(v.clean(x),f,allow_nan=False)
    tmp.replace(p)
def public_rows(api):
    x=api.call(url="https://stats-data.hyperliquid.xyz/Mainnet/leaderboard")
    return x["leaderboardRows"] if isinstance(x,dict) else x
def metadata(api):
    x=api.call(dict(type="meta"))
    coins=sorted({r["name"] for r in x["universe"] if r.get("name") and not r.get("isDelisted",False)})
    if not set(v.COINS).issubset(set(coins)):raise ValueError("unexpected main perpetual universe")
    return coins
def dedup(rows):
    # Same trade ID can be present on both sides of a self-match or distinct
    # orders. Retain distinct execution legs, discard byte-equivalent records
    # only; conflicting records for one execution identity remain a hard fail.
    seen={};out=[];duplicates=0
    for r in rows:
        k=(str(r["coin"]),int(r["tid"]),int(r["oid"]),str(r["side"]),int(r["time"]))
        signature=json.dumps(r,sort_keys=True,separators=(",",":"))
        if k in seen:
            if seen[k]!=signature:raise ValueError("conflicting execution records")
            duplicates+=1;continue
        seen[k]=signature;out.append(r)
    return sorted(out,key=lambda r:(int(r["time"]),int(r["tid"]),int(r["oid"]),str(r["side"]))),duplicates
class RepairedAPI(v.API):
    def __init__(self):
        super().__init__();self.coverage={};self.duplicates=0
    def fills(self,a):
        lo=v.ms(v.START);hi=v.ms(v.END)-1
        latest=self.call(dict(type="userFills",user=a,aggregateByTime=False))
        if not isinstance(latest,list):raise ValueError("unexpected latest fills schema")
        if not latest:self.coverage[a]="no recent fills";return []
        latest,nd=dedup(latest);self.duplicates+=nd
        oldest=min(int(r["time"]) for r in latest)
        # If 2000-fill snapshot crosses start, avoid redundant history requests.
        # An unsaturated latest response may represent shorter history; verify
        # separately using the same date window rather than assume completeness.
        if oldest<lo:
            self.coverage[a]="latest snapshot anchors before window"
            return [r for r in latest if lo<=int(r["time"])<=hi]
        # A narrow early anchor query tests whether requested history extends
        # before the study. If saturated latest history lacks any anchor, do
        # not waste requests downloading thousands of unprovably complete fills.
        probe=self.call(dict(type="userFillsByTime",user=a,startTime=lo-14*v.DAY,endTime=lo-1,aggregateByTime=False))
        if not isinstance(probe,list):raise ValueError("unexpected coverage probe schema")
        if len(latest)+nd>=2000 and not probe:
            raise ValueError("early coverage unestablished at prescreen")
        def part(start,end):
            x=self.call(dict(type="userFillsByTime",user=a,startTime=start,endTime=end,aggregateByTime=False))
            if not isinstance(x,list):raise ValueError("unexpected historical fills schema")
            if len(x)<2000:return x
            if start==end:raise ValueError("saturated single timestamp")
            mid=(start+end)//2
            return part(start,mid)+part(mid+1,end)
        x=part(lo,hi)
        if len(x)>=9500:raise ValueError("near or at recent history cap")
        x,nd=dedup(x);self.duplicates+=nd
        if any(not lo<=int(r["time"])<=hi for r in x):raise ValueError("fill outside requested interval")
        # Latest snapshot and dated query must agree on all latest in-window
        # fill identities, including distinct self-match legs.
        keys=lambda z:{(r["coin"],int(r["tid"]),int(r["oid"]),r["side"],int(r["time"])) for r in z}
        if not keys([r for r in latest if lo<=int(r["time"])<=hi]).issubset(keys(x)):
            raise ValueError("latest and historical fills disagree")
        self.coverage[a]="dated history with earlier anchor" if probe else "unsaturated latest and dated history agree; inception not independently established"
        return x
def select():
    api=RepairedAPI()
    old=read("original/v84_B_accounts.json");sampling=read("original/v84_A_sampling.json")
    assert len(old)==220 and len({r["id"] for r in old})==220
    old_ids={r["id"] for r in old};pending=set(sampling["ids"])-old_ids
    rows=public_rows(api);coins=metadata(api);groups=collections.defaultdict(list);seen=set()
    # Restrict monthly volume to lower-activity traders, not P&L rank.
    # This is a different sampling design, report it separately.
    for r in rows:
        try:
            a=r["ethAddress"].lower();id=v.ident(a);w=dict(r["windowPerformances"])
            equity=float(r["accountValue"]);vol=float(w["month"]["vlm"])
            if id in seen or id in old_ids or not (1000<=equity<=1e7 and 10000<=vol<=2e6):continue
            if len(a)!=42 or not a.startswith("0x"):continue
            seen.add(id);groups[(int(np.log10(equity)),int(np.log10(vol)))].append(id)
        except (KeyError,TypeError,ValueError):continue
    for b in groups:groups[b].sort(key=lambda id:(id not in pending,hashlib.sha256(("repair:"+id).encode()).hexdigest()))
    ids=[]
    while len(ids)<360 and any(groups.values()):
        for b in sorted(groups):
            if groups[b] and len(ids)<360:ids.append(groups[b].pop(0))
    if not ids:raise ValueError("no eligible repair sample")
    write("selection/manifest.json",dict(ids=ids,main_perp_coins=coins,chart_coins=v.COINS,
        original_accounts=len(old),original_exclusions=dict(collections.Counter(r.get("reason") for r in old)),
        original_pending_recovered=sum(i in pending for i in ids),new_sample=len(ids),leaderboard_rows=len(rows),
        note="original excluded accounts retained, not counted as repaired cohort; new low-activity sample; current leaderboard survivorship bias"))
    write("selection/original_accounts.json",old)
    # Capture expiring chart history before the account collection jobs.
    chart=[];coverage=[]
    for s in v.COINS:
        for m in [5,1]:
            try:
                a=v.candles(api,s,m)
                chart.append(dict(coin=s,interval=m,rows=[[v.ms(t),*[float(r[k]) if np.isfinite(r[k]) else None for k in ["o","h","l","c","v"]]] for t,r in a.iterrows()]))
                coverage.append(dict(coin=s,interval=m,rows=int(a.c.notna().sum()),missing=int(a.c.isna().sum()),start=str(a.index[0]),end=str(a.index[-1])))
            except Exception as e:coverage.append(dict(coin=s,interval=m,error=str(e)))
    write("selection/charts.json",chart);write("selection/coverage.json",coverage);write("selection/source_audit.json",api.audit)
    print("V84_REPAIR_SAMPLE",len(ids),"PENDING_RECOVERED",sum(i in pending for i in ids),"CHARTS",len(chart),flush=True)
def shard(index):
    api=RepairedAPI();manifest=read("selection/manifest.json")
    ids=manifest["ids"][index*BATCH:(index+1)*BATCH]
    # Keep wallet addresses in memory only; resolve sampled hashes from live snapshot.
    lookup={v.ident(r["ethAddress"]):r["ethAddress"].lower() for r in public_rows(api) if r.get("ethAddress")}
    v.COINS=manifest["main_perp_coins"]
    records=[];episodes=[];directory=Path("shard-"+str(index))
    def checkpoint():
        write(directory/"accounts.json",records);write(directory/"episodes.json",episodes)
        write(directory/"progress.json",dict(index=index,planned=len(ids),completed=len(records),duplicates_removed=api.duplicates))
        write(directory/"source_audit.json",api.audit)
    checkpoint()
    for id in ids:
        a=lookup.get(id)
        if a is None:records.append(dict(id=id,group="excluded",reason="sampled account absent from current leaderboard"));checkpoint();continue
        try:
            f=api.fills(a)
            if not f:raise ValueError("no fills in observation window")
            # Main perpetual markets are now supported for account accounting;
            # chart behavior still restricted to the original eight assets.
            unsupported=sum(r["coin"] not in v.COINS for r in f)
            if unsupported/len(f)>.1:raise ValueError("more than 10% outside main perpetual universe")
            eq,pnl=v.equity_history(api.call(dict(type="portfolio",user=a)))
            ep,aud=v.reconstruct(f,eq)
            group,stats=v.cohort(ep,eq,pnl,aud)
            records.append(dict(id=id,group=group,fill_count=len(f),coverage=api.coverage.get(a),**aud,**stats))
            if group!="excluded":
                for e in ep:
                    if e["coin"] in manifest["chart_coins"]:
                        e.update(id=id,group=group);episodes.append(e)
        except Exception as e:records.append(dict(id=id,group="excluded",reason=str(e)[:180]))
        checkpoint()
        print("V84_REPAIR_SHARD",index,"PROGRESS",len(records),"/",len(ids),"GROUPS",dict(collections.Counter(x["group"] for x in records)),flush=True)
def analyze():
    manifest=read("selection/manifest.json");accounts=[];ep=[];progress=[]
    for d in sorted(Path("batches").glob("shard-*")):
        if not (d/"progress.json").exists():continue
        progress.append(read(d/"progress.json"));accounts.extend(read(d/"accounts.json"));ep.extend(read(d/"episodes.json"))
    ids=[r["id"] for r in accounts]
    if len(ids)!=len(set(ids)) or not set(ids).issubset(set(manifest["ids"])):raise ValueError("inconsistent shard identities")
    v.COINS=manifest["chart_coins"]
    markets={};minute={}
    for z in read("selection/charts.json"):
        a=pd.DataFrame(z["rows"],columns=["t","o","h","l","c","v"])
        a.index=pd.to_datetime(a.pop("t"),unit="ms",utc=True)
        (markets if z["interval"]==5 else minute)[z["coin"]]=a
    v.save("B_accounts",accounts);v.save("C_episodes",ep);v.save("D_coverage",read("selection/coverage.json"))
    en,de,eligible,frames=v.analyze(ep,markets,minute)
    pairs=v.match_accounts(accounts);rule=v.summary(en,de,pairs,ep,frames)
    # Transfer only if the original matching and sample criteria produce a rule.
    v.transfer(rule)
    v.save("gate",dict(qualified=0,original_processed=manifest["original_accounts"],new_planned=len(manifest["ids"]),new_processed=len(accounts),
        all_batches_complete=len(accounts)==len(manifest["ids"]),batch_progress=progress,groups=dict(collections.Counter(r["group"] for r in accounts)),
        exclusions=dict(collections.Counter(r.get("reason","unspecified") for r in accounts if r["group"]=="excluded")),
        matched_pairs=len(pairs),entry_contexts=len(en),checkpoints=len(de),rule_discovered=bool(rule and rule["entry"]),prospective=False,
        reason="historical observational evidence only; native US derivatives execution and prospective testing unavailable"))
def smoke():
    v.smoke()
    r=dict(coin="LTC",tid=1,oid=2,side="B",time=3,px="100")
    x,n=dedup([r,r]);assert len(x)==1 and n==1
    r2=dict(r,oid=3,side="A");assert len(dedup([r,r2])[0])==2
    try:dedup([r,dict(r,px="101")])
    except ValueError:pass
    else:raise AssertionError("conflicting fill accepted")
    print("V84_REPAIR_SMOKE_PASSED",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",choices=["smoke","select","shard","analyze"]);p.add_argument("--index",type=int,default=0);a=p.parse_args()
    if a.stage=="smoke":smoke()
    elif a.stage=="select":select()
    elif a.stage=="shard":shard(a.index)
    else:analyze()
