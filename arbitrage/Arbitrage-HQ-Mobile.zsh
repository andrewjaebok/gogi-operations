#!/bin/zsh -f
# Arbitrage HQ Mac 1.0. With no argument, only checks the local paper scanner.
# connect requests one-way publishing only after confirmation in your existing HQ.
# Local scanner tokens, wallet details and raw transactions are excluded.
emulate -L zsh
setopt NO_UNSET
umask 077
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
unset PYTHONHOME PYTHONPATH PYTHONSTARTUP
typeset py='' candidate
typeset -a candidates
candidates=()
for plist in "$HOME/Library/Application Support/Arbitrage HQ Mac Paper/session.plist" "$HOME/Library/LaunchAgents/local.arbitragehq.mac.paper.v1.plist"; do
  if [[ -f "$plist" ]]; then
    pyfromapp="$(/usr/bin/plutil -extract ProgramArguments.0 raw -o - "$plist" 2>/dev/null)"
    case "$pyfromapp" in
       /Library/Frameworks/Python.framework/*/python3*|/opt/homebrew/*/python3*|/usr/local/*/python3*) candidates+=("$pyfromapp") ;;
    esac
  fi
done
candidates+=(/Library/Frameworks/Python.framework/Versions/Current/bin/python3
  /opt/homebrew/bin/python3 /usr/local/bin/python3
  /Library/Frameworks/Python.framework/Versions/3.*/bin/python3(NOn)
  /opt/homebrew/opt/python@3.*/libexec/bin/python3(NOn)
  /usr/local/opt/python@3.*/libexec/bin/python3(NOn))
if /usr/bin/xcode-select -p >/dev/null 2>&1; then
  candidates+=(/usr/bin/python3)
fi
for candidate in "${candidates[@]}"; do
  [[ -x "$candidate" ]] || continue
  if "$candidate" -I -B -c 'import sys,sqlite3,ssl,fcntl;sys.exit(sys.version_info < (3,10))' >/dev/null 2>&1; then
    py="$candidate"
    break
  fi
done

if [[ -z "$py" ]]; then
  print 'Arbitrage HQ needs Python 3.10 or newer on your Mac.'
  exit 2
fi
exec "$py" -I -B -X utf8 - "$@" <<'END_AHQ_MOBILE'
SOURCE=r'''"""Arbitrage HQ 1.0 · Mac status and optional private, one-way sync. Requires Python 3.10+."""
import sys,os,hashlib,json,math,fcntl,secrets,http.client,subprocess,sqlite3,time,plistlib,signal,re,shlex,datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from contextlib import closing
ROOT=Path.home()/'Library'/'Application Support'/'Arbitrage HQ Mac Paper'
APP=ROOT/'program'
sys.path.insert(0,str(APP))
if not (APP/'control.py').is_file():
    raise SystemExit("Arbitrage HQ is not installed in this Mac account. Run the Mac 1.0 installer first.")
from control import health,json_call,LABEL
from mac_support import atomic_write
from markets import FEEDS,CHAIN
from model import CAPITAL,KEYS,NAMES
HOME='https://andrewjaebok.github.io/gogi-operations/?arbitrage=open'
REMOTE='kamgahzeybudbazrfkbz.supabase.co'
PUBLISH='sb_publishable_lcV-T3krwfGUWhFo-UPElA_ktOlx_hh'
TABLE='/rest/v1/arbitrage_hq_mac_v1?id=eq.1&select=id,received_at'
DIR=ROOT/'mobile-v1'
SERVICE='local.arbitragehq.mac.summary.v1'
DOMAIN='gui/'+str(os.getuid())
TARGET=DOMAIN+'/'+SERVICE
PLIST=DIR/'session.plist'
CMD=Path.home()/'bin'/'arbitrage-hq-mobile'
STAMP=DIR/'delivery.json'
PRIVATE=DIR/'device'
PT=ZoneInfo('America/Los_Angeles')
OFF='Scanner unavailable. Reopen Arbitrage HQ on your Mac, then run the check again.'
PAIRS=[(i,n) for i in range(4) for n in CAPITAL]
STOP=False

def state():
    h=health(ROOT)
    if not h: raise RuntimeError(OFF)
    d=json_call(h['url'],'/api/status')
    if d['run_id']!=h['run_id'] or d['app']!=LABEL:
        raise RuntimeError('Session changed. Repeat the check.')
    if len(d['accounts'])!=20 or sorted((a['s'],a['cap']) for a in d['accounts'])!=PAIRS:
        raise RuntimeError('Missing or duplicate paper accounts. Expected four strategies at five sizes.')
    return d

def feed_reason(f):
    if not f:return 'No reading'
    if not f.get('error'):return ''
    e=f['error']
    if re.fullmatch(r'HTTP \d{3}',e):return e
    for tag in ('Slow','Stale','Old','Clock','Cooling','Timeout','DNS','certificate','slot','depth','Connection','RPC','Pool','timed out'):
        if tag.lower() in e.lower():return tag.capitalize()+' issue'
    return 'Read error'

def assess(prev,d):
    # Both samples must come from the same running profile. A successful trade is never required.
    same=bool(prev and prev['run_id']==d['run_id'] and prev['id']==d['id'])
    was={(x['s'],x['cap']):x for x in prev['accounts']} if same else {}
    now=d['server']
    interval=d['settings']['scan_seconds']
    age=max(20,interval*1.7+4)
    running=not (d['paused'] or d['error']) and 0<=now-d['time']<age
    advanced=bool(same and running and d['rounds']>prev['rounds'])
    bykey={}
    for k in FEEDS:
        x=d['feeds'].get(k,{})
        before=prev['feeds'].get(k,{}) if same else {}
        why=feed_reason(x)
        if not why and (not running or not 0<=now-x.get('end',0)<age):why='Paused' if d['paused'] else 'Stale'
        if not why and (not advanced or x['end']<=before.get('end',0)):why='Waiting for new round'
        if not why and k==CHAIN and (x.get('slot',0)<=before.get('slot',0) or len(x.get('pools',[]))!=2):
            why='No new pool slot'
        bykey[k]={'name':k,'ok':not why,'note':why,'time':int(x.get('end',0)),'ms':round(x.get('ms',0),1),'slot':int(x.get('slot',0))}
    rows=[]
    for x in sorted(d['accounts'],key=lambda v:(v['s'],v['cap'])):
        s,n=x['s'],x['cap']
        old=was.get((s,n),{})
        reason=''
        if d['error']:reason='Scanner error'
        elif d['paused']:reason='Paused'
        elif x.get('hold') or x.get('recover'):reason='Open hedge'
        elif x['status']=='Loss limit or reserve':reason='Risk limit'
        elif not advanced:reason='Waiting for new round' if running else 'Stale scanner'
        elif any(not bykey[k]['ok'] for k in KEYS[s]):reason='Feed unavailable'
        elif (x['checks']<=old.get('checks',0) or x['seen']<=old.get('seen',0) or not 0<=now-x['seen']<age
              or x['status'].startswith(tuple(FEEDS)) or x['status']=='Books arrived too far apart'):
            reason='No new valid check'
        note=x['status'] if x['status'] in ('Rebalancing','Below net threshold','Outside supported depth',
          'Same opportunity','Waiting for reprice','Completed','Reverted','Hedged','Unpriced','Missed auction') else 'Price checked'
        entry={k:round(x[k],8) for k in ('s','cap','checks','blocked','signals','fills','wins','losses','breaks',
                        'unresolved','costs','loanfees','borrowed','dd','miss','latency','seen')}
        entry.update(ok=not reason,reason=reason or note,net=round(x['balance']-n,8))
        rows.append(entry)
    return list(bykey.values()),rows

def check():
    a=state()
    if a['paused'] or a['error']:raise RuntimeError('Scanner paused or stopped by an error. Check its local dashboard and resume before testing.')
    print('Watching for new prices and account checks. The default interval is 12 seconds.',flush=True)
    deadline=time.monotonic()+min(100,2*a['settings']['scan_seconds']+15)
    b=a
    while time.monotonic()<deadline:
        time.sleep(1)
        b=state()
        if b['run_id']!=a['run_id']:raise RuntimeError('The scanner restarted. Run the check again.')
        if b['rounds']>a['rounds'] or b['paused'] or b['error']:break
    feeds,accounts=assess(a,b)
    nf=sum(x['ok'] for x in feeds)
    na=sum(x['ok'] for x in accounts)
    print('Rounds %s → %s   |   Feeds %d/5   |   Accounts %d/20' % (a['rounds'],b['rounds'],nf,na))
    for x in feeds:
        k=x['name']
        print('  %-18s  %s'%(k,('OK  %.0f ms'%x['ms'] if x['ok'] else b['feeds'].get(k,{}).get('error') or x['note'])))
    for i,name in enumerate(NAMES):
        group=[x for x in accounts if x['s']==i]
        print('  %-18s  %d/5   %s'%(name,sum(x['ok'] for x in group),'  '.join('$%s %s'%(x['cap'],'OK' if x['ok'] else x['reason']) for x in group)))
    if b['error']:print('Check the local worker log.')
    if na==20 and nf==5:
        print('PASS · All 20 accounts processed fresh market inputs. Zero fills can be normal.')
        return 0
    print('REVIEW · Some inputs or account checks did not advance. Check the flagged rows and try again.')
    return 1

def daily(d):
    if not re.fullmatch('[a-f0-9]{12}',d['id']):raise ValueError('Unexpected ledger profile.')
    db=ROOT/('profile-'+d['id']+'.sqlite3')
    if db.is_symlink() or not db.is_file():return [],True
    start=d['time']-120*86400
    agg={}
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=.8)) as cur:
        cur.execute('pragma query_only=on')
        low=cur.execute('select min(id) from events').fetchone()[0]
        query="""select time,s,cap,json_extract(data,'$.net') from events where time>=? and time<=? order by id"""
        for ts,i,cap,val in cur.execute(query,(start,d['time'])):
            if val is None or (i,cap) not in PAIRS:continue
            key=(datetime.datetime.fromtimestamp(ts,PT).date().isoformat(),i,cap)
            if key not in agg:agg[key]=[0,0.]
            agg[key][0]+=1
            agg[key][1]+=val
    return [[*k,t[0],round(t[1],8)] for k,t in sorted(agg.items())][-2400:], bool((low or 1)>1 or d['start']<start or len(agg)>2400)

def snapshot(before,d):
    feeds,accounts=assess(before,d)
    try: days,limited=daily(d)
    except (OSError,sqlite3.Error,ValueError):days,limited=[],True
    events=[]
    for e in d.get('events',[])[:40]:
        label=e['outcome']
        if label not in ('Completed','Hedged','Reverted','Unpriced','Missed both legs','Missed first leg','Missed auction'):label='Other attempt'
        events.append([int(e['time']),e['s'],e['cap'],label,round(e['size'],5),None if e['net'] is None else round(e['net'],8),round(e['costs'],7),int(e['latency'])])
    return dict(v=1,asof=int(d['time']),start=int(d['start']),round=d['rounds'],paused=bool(d['paused']),
            failure=bool(d['error']),interval=d['settings']['scan_seconds'],feeds=feeds,accounts=accounts,daily=days,
            recent=events,partial=limited,gap=int(d.get('last_gap',{}).get('seconds',0)))

def device():
    if PRIVATE.is_symlink() or PRIVATE.stat().st_mode & 0o077:raise ValueError('Device file permissions are not private.')
    value=PRIVATE.read_text().strip()
    if not re.fullmatch('[a-f0-9]{64}',value):raise ValueError('Invalid device file.')
    return value

def deliver(content,key):
    raw=json.dumps({'snapshot':content},separators=(',',':'),allow_nan=False).encode()
    conn=http.client.HTTPSConnection(REMOTE,timeout=12)
    try:
        conn.request('PATCH',TABLE,body=raw,headers={'apikey':PUBLISH,'x-ahq-mac':key,
          'Content-Type':'application/json','Prefer':'return=representation','User-Agent':'ArbitrageHQ-Mac/1.0'})
        response=conn.getresponse()
        if response.status not in (200,204):return 'Delivery failed · HTTP '+str(response.status)
        records=json.loads(response.read(4096) or b'[]')
        return 'Synced' if records and records[0].get('id')==1 and records[0].get('received_at') else 'Waiting for HQ approval'
    finally:conn.close()

def record(message):
    atomic_write(STAMP,json.dumps(dict(at=int(time.time()),message=message)).encode())

def wait(delay):
    until=time.monotonic()+delay
    while not STOP and time.monotonic()<until:time.sleep(min(.5,max(0,until-time.monotonic())))

def quit_worker(*_):
    global STOP
    STOP=True

def worker():
    signal.signal(signal.SIGTERM,quit_worker)
    lock=(DIR/'worker.lock').open('a+b')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:return
    key=device()
    before=None
    failures=0
    while not STOP:
        try:
            d=state()
            if not d['time'] or len(d['feeds'])<5:
                record('Waiting for first completed scan')
                wait(5)
                continue
            if before is None and not d['paused']:
                before=d
                record('Checking for new prices')
                wait(min(45,d['settings']['scan_seconds']+3))
                continue
            if before and d['rounds']==before['rounds'] and not d['paused'] and not d['error'] and d['server']-d['time']<d['settings']['scan_seconds']+8:
                wait(5)
                continue
            result=deliver(snapshot(before,d),key)
            before=d
            record(result)
            if result=='Synced':failures=0
            else:failures+=1
            wait(45 if not failures else min(180,10*2**min(5,failures-1)))
        except Exception as exc:
            record('Scanner unavailable' if isinstance(exc,RuntimeError) else 'Sync delayed · '+type(exc).__name__)
            failures+=1
            wait(min(180,15*2**min(4,failures-1)))

def managed():
    if PLIST.is_symlink():raise ValueError('Unexpected service link.')
    if PLIST.is_file():
        cfg=plistlib.loads(PLIST.read_bytes())
        if cfg.get('Label')!=SERVICE or cfg.get('ProgramArguments',[])[-2:]!=[str(DIR/'bridge.py'),'worker']:
            raise ValueError('Another service owns this name.')
    return subprocess.run(['/bin/launchctl','print',TARGET],capture_output=True,text=True,timeout=10)

def install(source):
    d=state()
    if DIR.is_symlink() or CMD.is_symlink():raise ValueError('A link occupies a required path.')
    DIR.mkdir(mode=0o700,exist_ok=True)
    if DIR.stat().st_uid!=os.getuid():raise ValueError('Wrong owner on the mobile folder.')
    controller=DIR/'bridge.py'
    wrapper=('#!/bin/zsh -f\n# Arbitrage HQ summary 1.0\nexec '+shlex.quote(sys.executable)+' -I -B '+shlex.quote(str(controller))+' "$@"\n').encode()
    if CMD.exists() and CMD.read_bytes()!=wrapper:raise ValueError('An unrelated command occupies the shortcut path.')
    if controller.exists() and controller.read_bytes()!=source:raise ValueError('Different bridge version already present. No change made.')
    if not PRIVATE.exists():atomic_write(PRIVATE,secrets.token_hex(32).encode())
    digest=hashlib.sha256(device().encode()).hexdigest()
    proc=managed()
    if not proc.returncode and (not PLIST.is_file() or (str(PLIST) not in proc.stdout and str(controller) not in proc.stdout)):
        raise ValueError('Could not verify the background service.')
    if not controller.exists():atomic_write(controller,source)
    CMD.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not CMD.exists():atomic_write(CMD,wrapper)
    CMD.chmod(0o700)
    if proc.returncode:
        obj={'Label':SERVICE,'RunAtLoad':True,'KeepAlive':False,'ProcessType':'Background',
             'WorkingDirectory':str(DIR),'ProgramArguments':[sys.executable,'-I','-B',str(controller),'worker']}
        atomic_write(PLIST,plistlib.dumps(obj))
        subprocess.run(['/bin/launchctl','bootstrap',DOMAIN,str(PLIST)],check=True,timeout=15)
    elif not re.search(r'\bstate = running\b',proc.stdout):
        subprocess.run(['/bin/launchctl','kickstart',TARGET],check=True,timeout=15)
    print('Arbitrage HQ · Private summary only · Scanner unchanged')
    print('Compare the code in HQ with',digest[:8].upper(),'and choose Connect this Mac.')
    print('Check delivery with ~/bin/arbitrage-hq-mobile status')
    subprocess.run(['/usr/bin/open',HOME+'#mac='+digest],timeout=10,check=True)

def main(args,source):
    os.umask(0o077)
    op=args[0] if len(args)==1 else ('check' if not args else 'help')
    if op=='check':return check()
    if sys.platform!='darwin' or os.geteuid()==0:raise ValueError('Run from your normal Mac account.')
    if op=='worker' and source is None:worker()
    elif op=='connect':install(source if source is not None else Path(__file__).read_bytes())
    elif op=='status':
        if not STAMP.is_file():print('No delivery recorded yet. Run connect first.')
        else:
            info=json.loads(STAMP.read_text())
            print('Latest report ·',time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(info['at'])),info['message'])
            if managed().returncode or 'state = running' not in managed().stdout:print('Sync is stopped. Run ~/bin/arbitrage-hq-mobile connect to restart.')
    elif op=='stop':
        proc=managed()
        if not proc.returncode:
            if not PLIST.is_file() or (str(PLIST) not in proc.stdout and str(DIR/'bridge.py') not in proc.stdout):
                raise ValueError('Could not verify this service.')
            subprocess.run(['/bin/launchctl','bootout',TARGET],check=True,timeout=15)
        print('Mobile updates stopped. Paper scanning continues. Disconnect in HQ to clear its online copy.')
    else:print('Commands · check, connect, status, stop')
    return 0

def entry(source=None):
    try:return main(sys.argv[1:],source)
    except (ValueError,RuntimeError,OSError,KeyError,TypeError,subprocess.SubprocessError,http.client.HTTPException,sqlite3.Error) as exc:
        print('Arbitrage HQ ·',str(exc) if not isinstance(exc,subprocess.SubprocessError) else 'macOS could not launch the summary service.')
        return 2

if __name__=='__main__':raise SystemExit(entry())
'''
env={'__name__':'arbitrage_mobile'}
exec(compile(SOURCE,'Arbitrage-HQ-Mobile','exec'),env)
raise SystemExit(env['entry'](SOURCE.encode('utf-8')))
END_AHQ_MOBILE
