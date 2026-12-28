"""종가 주문 차단 · N52 늦은 매수 건너뛰기 · 놓친 마감 대조 시험 (가짜 KIS·시계·상태, 실제 주문 없음)"""
import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)

import sys, os, types, datetime as dt, tempfile, json
sys.path.insert(0, _SIM); sys.path.insert(0, _os.path.join(_ROOT, 'tools'))
os.chdir(_SIM)
import live_run as L

class Clock:
    def __init__(s, t, jumps=()): s.t = t; s.jumps = list(jumps)
    def now(s): return s.t
    def sleep(s, sec):
        s.t += dt.timedelta(seconds=sec)
        for a, b in list(s.jumps):
            if s.t >= a: s.t = b; s.jumps.remove((a, b))

class FakeKIS:
    def __init__(s, holdings): s.h = holdings; s.orders = []
    def balance(s): return dict(eval=10_000_000, cash=10_000_000, holdings=s.h)
    def auction(s, c): return dict(exp_price=10000)
    def buyable(s, c): return dict(cash=10_000_000)
    def order(s, side, code, qty): s.orders.append((side, code, qty)); return dict(ok=True, odno='T1', msg='ok')

def setup(start, jumps=(), state=None, holdings=()):
    c = Clock(start, jumps); tmp = tempfile.mkdtemp(); logs = []
    L.now = c.now; L.time = types.SimpleNamespace(sleep=c.sleep, time=lambda: 0)
    L.LIVE = tmp; L.STATE = os.path.join(tmp, 'state.json'); L.JOURNAL = os.path.join(tmp, 'journal.csv')
    L.MANUAL_BOOK = os.path.join(tmp, 'manual_book.json'); L.DRY = False
    L.log = lambda *a: logs.append(f'{c.t:%m-%d %H:%M} ' + ' '.join(map(str, a))[:110])
    json.dump(state or dict(v5=[], vcp=[], v5l=[], n52=[], peak=10_000_000, halt=False), open(L.STATE, 'w'))
    k = FakeKIS(list(holdings)); L.kis = lambda: k
    return c, k, logs, tmp

T = lambda s: dt.datetime.strptime('2026-' + s, '%Y-%m-%d %H:%M')
sig = dict(filters={}, v5_buy=[dict(code='111111', name='A', close=10000, cap1pct=9e9)], vcp_buy=[], vcp_exit=[], n52_exit=[], v5l_buy=[])
L.snapshot_livebar = lambda: ({}, {'111111': dict(price=10000)}); L.run_signal = lambda *a, **k: sig; L.shadow_record = lambda *a, **k: None
ok = True
def check(name, cond, logs, extra=''):
    global ok; ok &= bool(cond); print(('PASS' if cond else 'FAIL'), name, extra)
    if not cond: print('   ', *logs, sep='\n    ')

# A. 종가 판단: 정상 → 주문 1건
c, k, logs, _ = setup(T('12-29 15:05')); L.cmd_preclose()
check('A 정상 종가 매수', k.orders == [('buy', '111111', k.orders[0][2] if k.orders else 0)] and len(k.orders) == 1, logs, k.orders)
# B. 15:15 절전 → 16:40 깨어남 → 주문 0
c, k, logs, _ = setup(T('12-29 15:05'), [(T('12-29 15:15'), T('12-29 16:40'))]); L.cmd_preclose()
check('B 장 마감 뒤 깨어남 → 주문 없음', k.orders == [] and any('건너뜀' in x for x in logs), logs, logs[-1:])
# C. 다음 날 아침 깨어남 → 주문 0
c, k, logs, _ = setup(T('12-29 15:05'), [(T('12-29 15:15'), T('12-30 15:21'))]); L.cmd_preclose()
check('C 다음 날 15:21 깨어남 → 어제 신호로 주문 안 함', k.orders == [], logs, logs[-1:])

# D. N52: 08:40 정상 → 매수 / 10:30 → 건너뜀·계획 삭제
plan = dict(date='2026-12-28', items=[dict(code='222222', name='B', close=10000, cap1pct=9e9)])
st = dict(v5=[], vcp=[], v5l=[], n52=[], peak=1e7, halt=False, n52_plan=plan)
c, k, logs, _ = setup(T('12-29 08:40'), state=st); L.n52_open()
check('D1 N52 08:40 시가 매수', len(k.orders) == 1, logs, k.orders)
c, k, logs, _ = setup(T('12-29 10:30'), state=st); L.n52_open()
check('D2 N52 10:30 → 건너뜀', k.orders == [] and L.load_state()['n52_plan'] == {}, logs, logs[-1:])

# E. 놓친 마감 대조: 12/28 v5 매수 3주 주문 → 실제 2주 체결(잔고), 16:10 전에 잠듦 → 12/29 08:50 깨어남
v5 = [dict(code='111111', name='A', qty=3, entry_date='2026-12-28', sig_px=10000, exp_px=10000, odno='9')]
vcp = [dict(code='333333', name='C', qty=5, entry_date='2026-12-28', sig_px=5000, exp_px=5000, odno='8', stop=4500)]   # 미체결 → 빠져야 함
old = [dict(code='444444', name='D', qty=7, entry_date='2026-12-20', sig_px=1000, exp_px=1000, entry_px=1000)]       # 이미 대조된 옛 보유 → 그대로
st = dict(v5=v5, vcp=vcp, v5l=[], n52=old, peak=1e7, halt=False)
c, k, logs, tmp = setup(T('12-29 08:50'), state=st, holdings=[dict(code='111111', qty=2, avg=10100, price=10100), dict(code='444444', qty=7, avg=1000, price=1000)])
L.late_reconcile(); s2 = L.load_state()
check('E1 v5 → 2주·평균 10,100 반영', s2['v5'] and s2['v5'][0]['qty'] == 2 and s2['v5'][0]['entry_px'] == 10100, logs, s2['v5'])
check('E2 미체결 VCP → 장부에서 삭제', s2['vcp'] == [], logs, s2['vcp'])
check('E3 옛 N52 보유 그대로', s2['n52'] == old, logs, s2['n52'])
# F. 마감은 돌았지만(보고서 있음) 대조만 실패한 날도 대조 (12/22 KIS 장애 같은 경우)
c, k, logs, tmp = setup(T('12-29 08:50'), state=st, holdings=[dict(code='111111', qty=3, avg=10000, price=10000)])
open(os.path.join(tmp, 'report_20261228.md'), 'w').write('x'); L.late_reconcile(); s3 = L.load_state()
check('F 보고서 있어도 대조 누락분은 대조', s3['v5'][0]['qty'] == 3 and s3['vcp'] == [], logs, s3['v5'])
# G. 모두 대조된 장부면 KIS 호출 없이 끝
st_ok = dict(v5=[], vcp=[], v5l=[], n52=old, peak=1e7, halt=False)
c, k, logs, tmp = setup(T('12-29 08:50'), state=st_ok, holdings=[]); L.kis = lambda: (_ for _ in ()).throw(AssertionError('KIS 호출됨'))
L.late_reconcile(); check('G 대조할 것 없으면 아무것도 안 함', L.load_state()['n52'] == old and not logs, logs)
print('\nALL PASS' if ok else '\nSOME FAIL')
