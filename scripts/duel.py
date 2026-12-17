"""Replay of published half-hour snapshots. All timestamps in Taipei."""
import datetime as dt
import collections, json, re, math, statistics
from txbars import DATA, ROOT, DAY, now, load_bars
MIN=dt.timedelta(minutes=1)
COST=10  # one contract, round-trip points including assumed slippage
START=dt.date(2026,11,25)
def market(t):
    m=t.hour*60+t.minute
    if 525<=m<825 and t.weekday()<5:return '日'
    if (m>=900 and t.weekday()<5) or (m<300 and 1<=t.weekday()<=5):return '夜'
    return ''

def contract(t,symbol):
    match=re.fullmatch(r'TXF([A-L])(\d)(?:-[MF])?',symbol or '')
    if match:
        y=t.year+(int(match[2])-t.year)%10
        return f'{y}{ord(match[1])-64:02d}'
    if symbol:return None
    # Historical training only. Never validate an inferred contract.
    expiry=15+(2-t.replace(day=15).weekday())%7
    return (t.replace(day=1)+DAY*(32 if t.day>=expiry else 0)).strftime('%Y%m')

def context(r):
    session='日' if r['phaseLabel'].startswith('日') else '夜'
    a=abs(r['score'])
    return session+'盤·'+r['dir']+('·強' if a>=8 else '·弱')

def endtime(t,label):
    m=re.match(r'(\d+)/(\d+)',label)
    if not m:return None
    d=dt.datetime(t.year,int(m[1]),int(m[2]),5)
    if d.date()<t.date():d=d.replace(year=d.year+1)
    return d+DAY if d-t<7*DAY else None

def play(r,books,asof,strict):
    if r.get('backfilled') or r.get('refStale') or not r.get('ref'):return '報價無效'
    if r.get('dir') not in ('多','空'):return '觀望'
    t=dt.datetime.fromisoformat(r['ts'][:19])
    if not market(t) or market(t)!=r['phaseLabel'][0]:return '非交易時段'
    if strict and not r.get('symbol'):return '無合約'
    if strict:
        try: quoted=dt.datetime.strptime(r.get('quoteAt') or '', '%Y%m%d%H%M%S')
        except ValueError:return '報價無效'
        if not -5<=(t-quoted).total_seconds()<=120:return '報價無效'
    month=contract(t,r.get('symbol'))
    end=endtime(t,r.get('cycleEndLabel',''))
    if not month or not end:return '無合約或期限'
    if end>asof:return '等待到期'
    if not all(r.get(k) for k in ['tpPts','slPts','sigCyclePts']):return '無風控參數'
    book=books.get(month,{})
    ref=r['ref']
    side=1 if r['dir']=='多' else -1
    # Last fully completed minute must corroborate the snapshot.
    t=t.replace(second=0,microsecond=0)
    prev=book.get(t-MIN)
    if not prev or abs(prev[3]-ref)>ref*.005:return '價差或缺報價'
    zone=min(800,max(40,int(r['sigCyclePts']*.3+.5)))
    entry=None
    stop=ref-side*r['slPts']
    target=ref+side*r['tpPts']
    gap=0
    at=t
    while at+MIN<end:
        at+=MIN
        if not entry and (at>t+30*MIN or market(at)!=market(t)):return '未成交'
        if not market(at):continue
        b=book.get(at)
        if not b:
            gap+=1
            if gap>5:return '行情缺口'
            continue
        gap=0
        o,h,l,c=b
        if not entry:
            # Limit at reference. Reject opens beyond the allowed entry band.
            if (o-ref)*side < -zone:return '跳空未成交'
            if (l>ref if side==1 else h<ref):continue
            entry=at
            price=ref if (o-ref)*side>0 else o
        if (l<=stop if side==1 else h>=stop):
            out=min(stop,o) if side==1 else max(stop,o)
            why='停損'
        elif (h>=target if side==1 else l<=target) and at!=entry:
            out=target
            why='停利'
        elif at==end-MIN:
            out=c
            why='到期'
        else:continue
        return dict(slot=r['slot'],key=context(r),month=month,entry=str(entry)[:16],exit=str(at)[:16],
                    price=price,out=out,reason=why,net=round((out-price)*side-COST,2))
    return '行情缺口'

def independent(trades,blocked=()):
    selected=[]
    for tr in trades:
        if tr['key'] in blocked:continue
        if selected and tr['slot']<=selected[-1]['exit']:continue
        selected.append(tr)
    return selected

def learn(trades):
    groups=collections.defaultdict(list)
    for tr in trades:groups[tr['key']].append(tr)
    result=[]
    for k,items in sorted(groups.items()):
        # One non-overlapping position per context. No count inflation from repeated calls.
        sample=independent(items)
        vals=[x['net'] for x in sample]
        losses=sum(v<0 for v in vals)
        block=len(vals)>=4 and losses/len(vals)>=.7 and sum(vals)-min(vals)<0
        result.append(dict(key=k,n=len(vals),losses=losses,net=sum(vals),block=block))
    return result

def stats(trades):
    peak=dd=net=0
    for x in trades:
        net+=x['net']
        peak=max(peak,net)
        dd=max(dd,peak-net)
    n=len(trades)
    return dict(n=n,net=net,dd=dd,wins=sum(x['net']>0 for x in trades),avg=round(net/n,1) if n else 0)

def compare(trades,blocked):
    a,b=independent(trades),independent(trades,blocked)
    old,new=stats(a),stats(b)
    weeks=collections.Counter()
    for sign,items in [(-1,a),(1,b)]:
        for x in items:
            t=dt.date.fromisoformat(x['entry'][:10])
            weeks[str(t-DAY*t.weekday())]+=sign*x['net']
    diffs=list(weeks.values())
    n=len(diffs)
    lower=statistics.mean(diffs)-2.58*statistics.stdev(diffs)/math.sqrt(n) if n>=2 else 0
    checks={'兩版各滿 20 筆':min(old['n'],new['n'])>=20,'至少 12 個交易週':n>=12,
        '新版淨利為正且更高':new['net']>max(old['net'],0),'每筆淨利提高':new['avg']>old['avg'],
        '最大回撤未增加':old['n']>0 and new['n']>0 and new['dd']<=old['dd'],'移除最佳週仍改善':sum(diffs)>max(diffs,default=0),
        '週差額保守下界為正':lower>0}
    return dict(old=old,new=new,weeks=n,lower=round(lower,1),checks=checks,
                recent=[dict(x,version=v) for v,items in [('舊',a),('新',b)] for x in items[-5:]])
