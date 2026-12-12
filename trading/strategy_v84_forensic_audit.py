"""V8.4 R2: ten-account forensic audit, not strategy search."""
import argparse, collections, itertools, json, os
from decimal import Decimal as D
from pathlib import Path
import numpy as np
import pandas as pd
import strategy_v84_trader_behavior as v
import strategy_v84_recovery as r
ZERO=D(0)
def write(name,x):r.write(Path("audit")/name,x)
class Capture(r.RepairedAPI):
    def __init__(self):
        super().__init__();self.raw=[]
    def call(self,payload=None,url="https://api.hyperliquid.xyz/info"):
        x=super().call(payload,url)
        if payload and payload.get("type") in ["userFills","userFillsByTime","portfolio","userFunding"]:
            # Preserve exact public response fields and request interval, but
            # never publish wallet addresses or request user identifiers.
            self.raw.append(dict(request={k:v for k,v in payload.items() if k!="user"},response=x))
        return x
def select(accounts):
    eligible=[x for x in accounts if x.get("reason")=="continuity or sample" and x.get("coverage") and x.get("fill_count",0)>0]
    groups=[
        sorted(eligible,key=lambda x:(-x["discontinuities"]/x["fill_count"],-x["fill_count"],x["id"]))[:4],
        sorted(eligible,key=lambda x:(-x.get("n",0),-x.get("fill_count",0),x["id"]))[:4],
        sorted(eligible,key=lambda x:(x["discontinuities"],-x["fill_count"],x["id"]))[:4]
    ]
    out=[];seen=set()
    for group in groups:
        for x in group:
            if x["id"] not in seen and len(out)<10:
                out.append(x);seen.add(x["id"])
    return out
def parse(x):
    p=D(str(x["startPosition"]));sz=D(str(x["sz"]));px=D(str(x["px"]));fee=D(str(x["fee"]));gross=D(str(x["closedPnl"]))
    if not all(y.is_finite() for y in [p,sz,px,fee,gross]) or sz<=0 or px<=0 or x["side"] not in ["A","B"]:raise ValueError("invalid fill fields")
    q=p+(sz if x["side"]=="B" else -sz)
    return p,q,sz,px,fee,gross
def chain(block,prior):
    """Unique exact position chain within a timestamp; never assume tid order."""
    edges=[parse(x)[:2] for x in block]
    if len(block)==1:
        return [block[0]],None if prior is None or prior==edges[0][0] else "cross_timestamp_gap"
    if len(block)>80:return [],"block_size_limit"
    adj=collections.defaultdict(list)
    indeg=collections.Counter();outdeg=collections.Counter()
    for i,(p,q) in enumerate(edges):
        adj[p].append(i);outdeg[p]+=1;indeg[q]+=1
    if prior is None:
        starts=[p for p in outdeg if outdeg[p]-indeg[p]==1]
        starts=starts if len(starts)==1 else list(adj)
    else:starts=[prior]
    sol=[];visits=0;limited=False
    def dfs(p,used,path):
        nonlocal visits,limited
        visits+=1
        if visits>20000:limited=True;return
        if len(sol)>=2:return
        if len(path)==len(block):sol.append(path.copy());return
        for i in adj.get(p,[]):
            if i not in used:
                used.add(i);path.append(i);dfs(edges[i][1],used,path);path.pop();used.remove(i)
                if limited or len(sol)>=2:return
    for p in starts:
        dfs(p,set(),[])
        if limited or len(sol)>=2:break
    if limited:return [],"search_limit"
    if len(sol)==0:return [],"no_position_chain"
    if len(sol)>1:return [],"ambiguous_position_chain"
    return [block[i] for i in sol[0]],None
def basic_gaps(rows):
    last={};gaps=0
    for x in rows:
        p,q,*_=parse(x);s=x["coin"]
        if s in last and p!=last[s]:gaps+=1
        last[s]=q
    return gaps
def audit_coin(rows):
    ordered=[];issues=[];prior=None;reordered=0;same=0
    rows=sorted(rows,key=lambda x:(int(x["time"]),int(x["tid"]),int(x["oid"]),str(x["side"])))
    for t,g in itertools.groupby(rows,key=lambda x:int(x["time"])):
        block=list(g);same+=int(len(block)>1);seq,problem=chain(block,prior)
        if problem:
            issues.append(dict(time=t,type=problem,block_size=len(block),previous_position=str(prior),edges=[dict(tid=x["tid"],oid=x["oid"],side=x["side"],before=str(parse(x)[0]),after=str(parse(x)[1])) for x in block[:12]]))
            # Subsequent blocks can still be diagnosed, but this market
            # cannot qualify as a continuous account history.
            prior=None
            if not seq:continue
        if [id(x) for x in seq]!=[id(x) for x in block]:reordered+=1
        ordered.extend(seq);prior=parse(seq[-1])[1]
    # Independently reconstruct weighted cost basis and realized P&L where
    # entry is known. Left-censored positions do not get an invented basis.
    basis=None;checks=[];gross_errors=0;known_checks=0;gross_reported=ZERO;gross_expected=ZERO
    for x in ordered:
        p,q,sz,px,fee,gross=parse(x)
        if p==0:basis=px
        elif basis is not None:
            direction=D(1) if p>0 else D(-1)
            signed=sz if x["side"]=="B" else -sz
            if p*signed>0:
                basis=(abs(p)*basis+sz*px)/abs(q)
                expected=ZERO;closed=ZERO
            else:
                closed=min(abs(p),sz);expected=direction*closed*(px-basis)
            tol=D(".01")+closed*px*D(".000001")
            delta=gross-expected;known_checks+=1;gross_reported+=gross;gross_expected+=expected
            if abs(delta)>tol:
                gross_errors+=1
                if len(checks)<20:checks.append(dict(time=x["time"],tid=x["tid"],oid=x["oid"],before=str(p),after=str(q),expected=str(expected),reported=str(gross),difference=str(delta),tolerance=str(tol)))
        if q==0:basis=None
        elif p*q<0:basis=px
    # Only use P&L checks on continuous chains; on gaps the independent cost
    # basis is not valid until flat again.
    return ordered,dict(fills=len(rows),original_exact_gaps=basic_gaps(rows),same_time_blocks=same,reordered_blocks=reordered,
        unresolved_blocks=len(issues),issues=issues[:20],pnl_checks=known_checks,pnl_mismatches=gross_errors,
        gross_reported_on_checks=str(gross_reported),gross_expected_on_checks=str(gross_expected),pnl_examples=checks)
def behavior(ep):
    if not ep:return dict(n=0)
    a=pd.DataFrame([dict(win=e["net"]>0,minutes=e["minutes"],net=e["net"],bps=e["net_bps"],
      additions=sum(x["action"]=="add" for x in e["actions"]),reductions=sum(x["action"]=="reduce" for x in e["actions"]),
      aggressive=np.mean([x["aggressive"] for x in e["actions"]])) for e in ep])
    def metrics(b):
        return dict(n=len(b),median_minutes=float(b.minutes.median()) if len(b) else None,median_net_bps=float(b.bps.median()) if len(b) else None,
            share_add=float((b.additions>0).mean()) if len(b) else None,share_reduce=float((b.reductions>0).mean()) if len(b) else None,mean_aggressive=float(b.aggressive.mean()) if len(b) else None)
    return dict(n=len(a),net=float(a.net.sum()),win_rate=float(a.win.mean()),winners=metrics(a[a.win]),losers=metrics(a[~a.win]))
def main():
    old=r.read("prior/v84_B_accounts.json");manifest=r.read("selection/manifest.json")
    targets=select(old);write("targets.json",targets)
    api=Capture();lookup={v.ident(x["ethAddress"]):x["ethAddress"].lower() for x in r.public_rows(api) if x.get("ethAddress")}
    v.COINS=manifest["main_perp_coins"];records=[];all_ep=[];cohort_ep=[]
    for target in targets:
        id=target["id"];api.raw=[]
        try:
            if id not in lookup:raise ValueError("account no longer in public leaderboard")
            address=lookup[id]
            fills=api.fills(address)
            portfolio=api.call(dict(type="portfolio",user=address));eq,pnl=v.equity_history(portfolio)
            write("raw/"+id+".json",dict(captured=api.raw,selected_fills=fills,coverage=api.coverage.get(address)))
            original,oa=v.reconstruct(fills,eq)
            by=collections.defaultdict(list);unsupported=collections.Counter();fees=collections.Counter();schema=collections.Counter();valid=[]
            for x in fills:
                s=x["coin"];fees[str(x.get("feeToken","<missing>"))]+=1
                if s not in v.COINS:unsupported[s]+=1;continue
                try:
                    parse(x)
                    if x.get("feeToken")!="USDC":raise ValueError("unsupported fee token")
                    if not isinstance(x.get("crossed"),bool):raise ValueError("missing maker/taker flag")
                    by[s].append(x)
                except Exception as e:schema[str(e)]+=1
            reports=[]
            # Single independent market reconstruction prevents an ambiguous
            # sequence on one coin from manufacturing an episode on another.
            for s,rows in by.items():
                seq,stats=audit_coin(rows);stats["coin"]=s
                if not stats["unresolved_blocks"] and not stats["pnl_mismatches"]:
                    episodes,aud=v.reconstruct(seq,eq);stats["legacy_after_chain"]=aud
                    if aud["discontinuities"]==0:
                        for e in episodes:e.update(id=id,group="diagnostic")
                        valid.extend(episodes);stats["validated_episodes"]=len(episodes)
                    else:stats["validated_episodes"]=0
                else:stats["validated_episodes"]=0
                reports.append(stats)
            clean_account=(not schema and sum(unsupported.values())<=.1*len(fills) and all(not x["unresolved_blocks"] and not x["pnl_mismatches"] and not x.get("legacy_after_chain",{}).get("discontinuities",0) for x in reports))
            group,stats=v.cohort(valid,eq,pnl,dict(discontinuities=int(not clean_account)))
            for e in valid:
                e["group"]=group if group!="excluded" else "diagnostic"
                all_ep.append(e)
                if group!="excluded":cohort_ep.append(e)
            result=dict(id=id,original_checkpoint=target,current_fills=len(fills),legacy_current=oa,legacy_episodes=len(original),
                        fee_tokens=dict(fees),unsupported_symbols=dict(unsupported),schema_errors=dict(schema),market_audits=reports,
                        validated_episodes=len(valid),group=group,cohort=stats,behavior=behavior(valid))
            records.append(result)
        except Exception as e:
            write("raw/"+id+".json",dict(captured=api.raw,error=str(e)))
            records.append(dict(id=id,original_checkpoint=target,error=str(e)))
        write("account_audit.json",records);write("validated_episodes.json",all_ep)
        print("V84_R2_ACCOUNT",id,"progress",len(records),"/",len(targets),"validated",records[-1].get("validated_episodes",0),flush=True)
    write("summary.json",dict(targeted=len(targets),processed=len(records),groups=dict(collections.Counter(x.get("group","error") for x in records)),
        current_fills=sum(x.get("current_fills",0) for x in records),legacy_current_discontinuities=sum(x.get("legacy_current",{}).get("discontinuities",0) for x in records),
        exact_tid_order_gaps=sum(y["original_exact_gaps"] for x in records for y in x.get("market_audits",[])),
        reordered_blocks=sum(y["reordered_blocks"] for x in records for y in x.get("market_audits",[])),
        unresolved_blocks=sum(y["unresolved_blocks"] for x in records for y in x.get("market_audits",[])),
        pnl_checks=sum(y["pnl_checks"] for x in records for y in x.get("market_audits",[]) if not y["unresolved_blocks"]),
        pnl_mismatches=sum(y["pnl_mismatches"] for x in records for y in x.get("market_audits",[]) if not y["unresolved_blocks"]),
        validated_episode_count=len(all_ep),behavior=behavior(all_ep),cohort_episodes=len(cohort_ep),
        note="diagnostic purposive sample, not elite-trader cohort; funding excluded from episode net; no LTC strategy or qualification"))
    # Recover original chart snapshots, not newly shifted rolling candles.
    markets={};minute={}
    for z in r.read("selection/charts.json"):
        a=pd.DataFrame(z["rows"],columns=["t","o","h","l","c","v"]);a.index=pd.to_datetime(a.pop("t"),unit="ms",utc=True)
        (markets if z["interval"]==5 else minute)[z["coin"]]=a
    v.COINS=manifest["chart_coins"]
    cwd=os.getcwd()
    try:
        os.chdir("audit")
        en,de,eligible,frames=v.analyze(all_ep,markets,minute)
        print("V84_R2_CHART_CONTEXTS",len(en),"CHECKPOINTS",len(de),flush=True)
    finally:os.chdir(cwd)
    write("chart_summary.json",dict(entry_contexts=len(en),checkpoints=len(de),episodes_with_context=len(eligible),note="diagnostic descriptive only"))
def smoke():
    def f(t,p,side,sz,px,tid,gross="0"):
        return dict(coin="LTC",time=t,startPosition=str(p),side=side,sz=str(sz),px=str(px),tid=tid,oid=tid,fee=".01",feeToken="USDC",closedPnl=gross,crossed=True)
    a=[f(1,0,"B",2,100,3),f(1,2,"B",1,103,1),f(2,3,"A",1,104,2,"3"),f(3,2,"A",2,105,4,"8")]
    ordered,d=audit_coin(a)
    assert [x["tid"] for x in ordered]==[3,1,2,4] and d["original_exact_gaps"]>0 and d["reordered_blocks"]==1 and d["unresolved_blocks"]==0 and d["pnl_mismatches"]==0
    loop=[f(1,0,"B",1,100,1),f(1,1,"A",1,100,2),f(1,0,"B",1,100,3),f(1,1,"A",1,100,4)]
    assert chain(loop,D(0))[1]=="ambiguous_position_chain"
    assert chain([f(2,3,"A",1,104,1)],D(2))[1]=="cross_timestamp_gap"
    print("V84_R2_SMOKE_PASSED",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");a=p.parse_args()
    if a.smoke:smoke()
    else:main()
