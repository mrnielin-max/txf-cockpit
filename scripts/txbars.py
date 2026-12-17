"""TAIFEX TX monthly contracts. Taipei wall-clock minutes, close tick belongs to last bar."""
import datetime as dt
import json, zipfile, urllib.request, io, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'duel'
DATA.mkdir(parents=True,exist_ok=True)
LOCAL = Path('/mnt/c/Users/mrnir/Desktop/股票分析/robot-data/month')
DAY = dt.timedelta(days=1)
def now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)

def convert(src):
    out={}
    with zipfile.ZipFile(src) as z,z.open(z.namelist()[0]) as stream:
        next(stream)
        for line in stream:
            if line[9:12]!=b'TX ': continue
            date,_,month,stamp,price,*_=line.split(b',')
            if len(month.strip())!=6 or not month.strip().isdigit():continue
            month=month.strip().decode()
            date=date.decode()
            stamp=int(stamp)
            minute=stamp//10000*60+stamp//100%100
            if stamp in (50000,134500):minute-=1
            p=int(float(price))
            if p<=0:continue
            group=out.setdefault(month,{}).setdefault(date,{})
            b=group.setdefault(minute,[p,p,p,p])
            b[1]=max(b[1],p)
            b[2]=min(b[2],p)
            b[3]=p
    if not out:raise ValueError('No monthly TX')
    return out

def load_bars(start,end):
    bars={}
    day=start
    failures=[]
    while day<=end:
        f=DATA/(str(day)+'.json')
        local=LOCAL/(str(day)+'.zip')
        if day.weekday()<5 and not f.exists():
            try:
                if local.exists():
                    src=io.BytesIO(local.read_bytes())
                else:
                    url='https://www.taifex.com.tw/file/taifex/Dailydownload/DailydownloadCSV/Daily_'+day.strftime('%Y_%m_%d')+'.zip'
                    src=io.BytesIO(urllib.request.urlopen(url,timeout=14).read(60000000))
                out=convert(src)
                def complete():
                    return any(824 in dates.get(day.strftime('%Y%m%d'),{}) for dates in out.values())
                if not complete() and local.exists():
                    url='https://www.taifex.com.tw/file/taifex/Dailydownload/DailydownloadCSV/Daily_'+day.strftime('%Y_%m_%d')+'.zip'
                    out=convert(io.BytesIO(urllib.request.urlopen(url,timeout=14).read(60000000)))
                if not complete():raise ValueError('incomplete TX session')
                tmp=f.with_suffix('.tmp')
                tmp.write_text(json.dumps(out,separators=(',',':')))
                os.replace(tmp,f)
            except (OSError,zipfile.BadZipFile,ValueError):
                failures.append(str(day))
        if f.exists():
            for month,dates in json.loads(f.read_text()).items():
                book=bars.setdefault(month,{})
                for date,minutes in dates.items():
                    base=dt.datetime.strptime(date,'%Y%m%d')
                    for m,b in minutes.items():
                        book[base+dt.timedelta(minutes=int(m))]=b
        day+=DAY
    return bars,failures

if __name__=='__main__':
    b,fail=load_bars(dt.date(2026,11,25),now().date())
    print([(k,len(v)) for k,v in b.items()],fail)
