import subprocess, sys
from duel import (DATA,ROOT,DAY,START,now,load_bars,play,compare,learn,dt,json,
                  collections,market)
STORE=ROOT.parent/'txf-advice-data'
STATE=DATA/'state.json'
REPORT=STORE/'duel.json'
INVALID={'行情缺口','無合約','無合約或期限','無風控參數','價差或缺報價','報價無效'}
def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
    tmp.replace(path)

def inputs():
    path=DATA/'ledger.json'
    rows=json.loads(path.read_text()) if path.exists() else {}
    with (ROOT/'data/snap-archive.jsonl').open() as f:
        for line in f:
            try:r=json.loads(line)
            except ValueError:continue
            if not r.get('ok') or not r.get('slot') or r.get('backfilled'):continue
            if r.get('baseline'):r.update(r['baseline'])
            rows.setdefault(r['slot'],r)
    save(path,rows)
    return [rows[k] for k in sorted(rows)]

def replay(rows,books,cutoff,strict):
    trades=[]
    reasons=collections.Counter()
    for r in rows:
        x=play(r,books,cutoff,strict)
        if isinstance(x,dict):trades.append(x)
        else:reasons[x]+=1
    return trades,dict(reasons)

def paired(rows,state):
    # Reject missing/stale versions and any disagreement with the frozen filter.
    from duel import context
    for r in rows:
        if not r.get('symbol') or r.get('candidate')!=state['version']:continue
        if r.get('dir') not in ('多','空','觀望'):continue
        expected='觀望' if context(r) in state['blocked'] else r['dir']
        if r.get('paperDir')==expected:yield r

def build():
    current=now()
    today=current.date()
    rows=inputs()
    state=json.loads(STATE.read_text()) if STATE.exists() else {}
    if state and state.get('status')=='retired':
        state={}
    first=dt.date.fromisoformat(state['start']) if state else today+DAY
    origin=max(START,first-180*DAY)
    end=today if current.hour>=15 else today-DAY
    books,missing=load_bars(origin,end)
    asof=min(current,dt.datetime.combine(end,dt.time(14)))
    if state and today<first and state['status']=='shadow':
        state={}  # permit refreshed training inputs only BEFORE holdout begins
    if not state:
        past=[r for r in rows if str(origin)<=r['slot']<str(first)]
        training,ignored=replay(past,books,asof,False)
        if not training:raise RuntimeError('no training data')
        lessons=learn(training)
        veto=[x['key'] for x in lessons if x['block']]
        state=dict(start=str(first),version='TX2-'+first.isoformat(),lessons=lessons,
             blocked=veto,training=compare(training,veto),excluded=ignored,
             status='shadow',deadline=str(first+DAY*(182 if veto else 28)))
        save(DATA/('training-'+str(first)+'.json'),training)
    deadline=dt.date.fromisoformat(state['deadline'])
    stop=dt.datetime.combine(deadline,dt.time())
    valid=[r for r in paired(rows,state) if state['start']<=r['slot']<state['deadline']]
    trades,reasons=replay(valid,books,min(asof,stop),True)
    result=compare(trades,state['blocked'])
    bad=sum(v for k,v in reasons.items() if k in INVALID)
    count=bad+len(trades)+reasons.get('未成交',0)+reasons.get('跳空未成交',0)
    result['checks']['有效行情覆蓋至少 90%']=count>0 and bad<=count*.1
    observed={r['slot'] for r in valid if r.get('symbol')}
    expected=set()
    for book in books.values():
        for t in book:
            if t.minute in (0,30) and first<=t.date()<deadline and t<asof and market(t):
                expected.add(str(t)[:16])
    result['coverage']=[len(expected & observed),len(expected)]
    result['checks']['整半點快照覆蓋至少 90%']=bool(expected) and len(expected&observed)>=.9*len(expected)
    result['checks']['固定驗證期已結束']=asof>=stop
    # One decision per frozen epoch. Never promote on a rolling winning streak.
    if state['status']=='shadow' and asof>=stop:
        passed=all(result['checks'].values()) and bool(state['blocked'])
        state.update(status='active' if passed else 'retired',decision=str(today),activatedAt=str(current+dt.timedelta(minutes=30))[:16],verdict=result)
        save(DATA/('decision-'+state['start']+'.json'),state)
    monitor=None
    if state['status']=='active':
        after=[r for r in paired(rows,state) if r['slot']>=state['activatedAt']]
        live,_=replay(after,books,asof,True)
        monitor=compare(live,state['blocked'])
        a,b=monitor['old'],monitor['new']
        if not all(result['checks'].values()) or (a['n']>=5 and (b['net']<a['net'] or b['dd']>a['dd'])):
            state.update(status='retired',rollback=str(today))
            save(DATA/('rollback-'+state['start']+'.json'),state)
    save(STATE,state)
    save(DATA/('validation-'+state['start']+'.json'),trades)
    latest=max((max(b) for b in books.values() if b),default=None)
    return dict(**state,asOf=str(current)[:16],barsTo=str(latest)[:16],cost=10,
                validation=result,monitor=monitor,missing=missing[-8:],reasons=reasons,
                expires=str(min(current+DAY*3,latest+DAY*5))[:16] if latest else '')
def git(*args):
    subprocess.run(['git','-C',str(STORE),*args],check=True,timeout=90)
if __name__=='__main__':
    day=str(now().date())
    if '--cron' in sys.argv:
        if now().hour<15 or (DATA/'published').exists() and (DATA/'published').read_text()==day:sys.exit()
    report=build()
    print(report['version'],report['status'],report['blocked'],report['barsTo'])
    if '--publish' in sys.argv:
        git('pull','--rebase','-q')
        save(REPORT,report)
        git('add','duel.json')
        if subprocess.run(['git','-C',str(STORE),'diff','--cached','--quiet','--','duel.json']).returncode:
            git('commit','-qm','TX review '+day,'--','duel.json')
        git('push','-q','origin','HEAD')
        if report['barsTo'].startswith(day) or now().weekday()>4:
            (DATA/'published').write_text(day)
