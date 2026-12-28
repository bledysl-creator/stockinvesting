"""새해 첫 거래일(10:00 개장): 휴장 오판 없음 · N52 10:05까지 · v5 매도 재시도 11:00까지 (가짜 시계·계좌)"""
import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__))
exec(open(_os.path.join(_H, 'test_guards.py'), encoding='utf-8').read().split("ok = True")[0])
ok = True
def check(name, cond, logs, extra=''):
    global ok; ok &= bool(cond); print(('PASS' if cond else 'FAIL'), name, extra)
    if not cond: print('    ' + '\n    '.join(logs))
for d, want in (('2027-01-04', True), ('2027-01-05', False), ('2029-01-02', True), ('2026-12-29', False)):
    good = L.late_open_day(dt.date.fromisoformat(d)) == want; ok &= good; print('PASS' if good else 'FAIL', d, '늦은 개장' if want else '보통')
L.now = lambda: dt.datetime(2027, 1, 4, 8, 40); L.index_quotes = lambda sess=None: {'KOSPI': dict(traded='2026-12-30')}
check('1/4 08:40 네이버 날짜가 작년이어도 장날', L.is_trading_day() is True, [])
L.now = lambda: dt.datetime(2027, 1, 5, 8, 40)
check('1/5 보통 날은 네이버 날짜 그대로 (작년 → 휴장 판정)', L.is_trading_day() is False, [])
plan = dict(date='2026-12-30', items=[dict(code='222222', name='B', close=10000, cap1pct=9e9)])
st = dict(v5=[], vcp=[], v5l=[], n52=[], peak=1e7, halt=False, n52_plan=plan)
c, k, logs, _ = setup(dt.datetime(2027, 1, 4, 9, 50), state=st); L.n52_open()
check('1/4 09:50 N52 시가 매수 진행 (10:05까지)', len(k.orders) == 1, logs, k.orders)
c, k, logs, _ = setup(dt.datetime(2027, 1, 5, 9, 50), state=st); L.n52_open()
check('1/5 09:50 N52 건너뜀 (보통 날 09:05 넘음)', k.orders == [], logs)
# v5 매도: 10:00 개장 전까지 모의 서버가 거부한다고 가정 → 10:00 이후 성공해야 함
st = dict(v5=[dict(code='111111', qty=3, entry_date='2026-12-30', entry_px=1)], vcp=[], v5l=[], n52=[], peak=1e7, halt=False)
c, k, logs, _ = setup(dt.datetime(2027, 1, 4, 8, 40), state=st, holdings=[dict(code='111111', qty=3, avg=1, price=1)])
real = k.order
def picky(side, code, qty):
    if c.t.time() < dt.time(10, 0): return dict(ok=False, msg='장 시작 전')
    return real(side, code, qty)
k.order = picky; L.cmd_open()
check('1/4 v5 매도: 10시 개장 뒤 체결 (재시도 11:00까지)', k.orders == [('sell', '111111', 3)] and L.load_state()['v5'] == [], logs[-2:], (k.orders, c.t.time()))
# N52: 보통 날 09:15까지 거부 → 09:15 이후 체결 (재시도 09:30까지)
plan = dict(date='2026-12-28', items=[dict(code='222222', name='B', close=10000, cap1pct=9e9)])
st = dict(v5=[], vcp=[], v5l=[], n52=[], peak=1e7, halt=False, n52_plan=plan)
c, k, logs, _ = setup(dt.datetime(2026, 12, 29, 8, 40), state=st); real2 = k.order
k.order = lambda side, code, qty: dict(ok=False, msg='거부') if c.t.time() < dt.time(9, 15) else real2(side, code, qty)
L.n52_open()
check('보통 날 N52: 09:15까지 거부돼도 09:30 전 체결', len(k.orders) == 1 and len(L.load_state()['n52']) == 1, logs[-2:], c.t.time())
print(chr(10) + ('ALL PASS' if ok else 'SOME FAIL'))
