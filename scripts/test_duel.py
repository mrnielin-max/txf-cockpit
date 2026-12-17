import unittest
from duel import *

class Simulation(unittest.TestCase):
    def setUp(self):
        self.t=dt.datetime(2026,12,17,10)
        self.r=dict(ts='2026-12-17 10:00:55',slot='2026-12-17 10:00',quoteAt='20261217100045',
          dir='多',ref=39000,score=9,symbol='TXFA7-M',phaseLabel='日盤',cycleEndLabel='12/21',
          tpPts=200,slPts=100,sigCyclePts=100)
        self.book={self.t+i*MIN:[39000,39010,38995,39000] for i in range(-1,40)}
        self.end=dt.datetime(2026,12,22,5)
    def play(self):
        return play(self.r,{'202701':self.book},self.end,True)
    def test_no_lookahead(self):
        self.book[self.t]=[39000,40000,38000,39000]
        self.book[self.t+MIN]=[39000,40000,39000,39000]
        self.book[self.t+2*MIN]=[39000,39205,38990,39000]
        self.assertEqual(self.play()['net'],190)
        self.assertEqual(self.play()['entry'],'2026-12-17 10:01')
    def test_stop_priority(self):
        self.book[self.t+MIN*2]=[39000,39500,38700,39000]
        self.assertEqual(self.play()['net'],-110)
        self.r['dir']='空'
        self.assertEqual(self.play()['net'],-110)
    def test_gap(self):
        self.book[self.t+MIN*2]=[38500,38700,38400,38500]
        self.assertEqual(self.play()['net'],-510)
    def test_invalid(self):
        self.assertEqual(self.play(),'行情缺口')
        self.r['symbol']=''
        self.assertEqual(self.play(),'無合約')
        self.r['backfilled']=True
        self.assertEqual(self.play(),'報價無效')
        self.r.update(backfilled=False,symbol='TXFA7-M',quoteAt='20261217095500')
        self.assertEqual(self.play(),'報價無效')
    def test_pending(self):
        self.end-=MIN
        self.assertEqual(self.play(),'等待到期')
    def test_no_fill(self):
        for i in range(1,31):self.book[self.t+i*MIN]=[39040]*4
        self.assertEqual(self.play(),'未成交')
    def test_expiry(self):
        for i in range(1,int((self.end-self.t)/MIN)):
            self.book[self.t+i*MIN]=[39010]*4
        self.book[self.t+MIN]=[39000]*4
        self.assertEqual(self.play()['reason'],'到期')
    def test_independent(self):
        a=dict(slot='2026-12-12 10:00',exit='2026-12-12 11:00',net=-10,key='A')
        b=dict(a,slot='2026-12-12 10:30',key='B')
        self.assertEqual(independent([a,b]),[a])
        self.assertEqual(independent([a,b],['A']),[b])
        self.assertFalse(learn([a]*10)[0]['block'])
    def test_paired(self):
        from duel_run import paired
        state=dict(version='trial',blocked=['日盤·多·強'])
        r=dict(self.r,candidate='trial',paperDir='觀望')
        rows=[r,dict(r,candidate='other'),dict(r,paperDir='多'),self.r]
        self.assertEqual(list(paired(rows,state)),[r])
    def test_gate(self):
        self.assertFalse(all(compare([],[])['checks'].values()))
        trades=[]
        for i in range(24):
            date=str(dt.date(2026,1,1)+DAY*(i*7))
            for h,k,n in [('10','A',-20),('11','B',10)]:
                t=date+' '+h+':00'
                trades.append(dict(slot=t,entry=t,exit=t,key=k,net=n))
        self.assertTrue(learn(trades)[0]['block'])
        self.assertTrue(all(compare(trades,['A'])['checks'].values()))
        self.assertFalse(all(compare(trades,[])['checks'].values()))
if __name__=='__main__':unittest.main()
