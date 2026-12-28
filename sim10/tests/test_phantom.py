import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)
import sys, os
sys.argv=['x']; exec(open(_os.path.join(_H, 'test_guards.py'), encoding='utf-8').read().split("ok = True")[0])
ok = True
def check(name, cond, logs, extra=''):
    global ok; ok &= bool(cond); print(('PASS' if cond else 'FAIL'), name, extra)
    if not cond: print('    ' + '\n    '.join(logs))
# G1: VCP 청산 신호 종목이 계좌에 없음 → 오류 없이 장부 삭제 + 종가 매수는 진행
sig['vcp_exit'] = [dict(code='333333', why='청산', close=5000)]
st = dict(v5=[], vcp=[dict(code='333333', name='C', qty=5, entry_date='2026-12-20', sig_px=5000, entry_px=5000, stop=4500)], v5l=[], n52=[], peak=1e7, halt=False)
c, k, logs, _ = setup(T('12-29 15:05'), state=st, holdings=[]); L.cmd_preclose(); s2 = L.load_state()
check('G1 계좌에 없는 VCP 청산 → 삭제, 매수는 진행', s2['vcp'] == [] and k.orders == [('buy', '111111', 200)], logs, k.orders)
# G2: 같은 상황인데 계좌에 있음 → 매도
c, k, logs, _ = setup(T('12-29 15:05'), state=st, holdings=[dict(code='333333', qty=5, avg=5000, price=5000)]); L.cmd_preclose(); s2 = L.load_state()
check('G2 계좌에 있는 VCP 청산 → 매도', ('sell', '333333', 5) in k.orders and s2['vcp'] == [], logs, k.orders)
sig['vcp_exit'] = []
# G3: v5 두 종목 중 하나만 계좌에 있음 → 있는 것만 매도, 둘 다 장부에서 빠짐
st = dict(v5=[dict(code='111111', qty=3, entry_date='2026-12-28', entry_px=1), dict(code='555555', qty=4, entry_date='2026-12-28', entry_px=1)], vcp=[], v5l=[], n52=[], peak=1e7, halt=False)
c, k, logs, _ = setup(T('12-29 08:40'), state=st, holdings=[dict(code='111111', qty=3, avg=1, price=1)]); L.cmd_open(); s2 = L.load_state()
check('G3 시가 매도: 있는 것만 팔고 유령 삭제', k.orders == [('sell', '111111', 3)] and s2['v5'] == [], logs, k.orders)
# G4: 10:30 늦게 깨어나도 v5 매도
c, k, logs, _ = setup(T('12-29 10:30'), state=st, holdings=[dict(code='111111', qty=3, avg=1, price=1), dict(code='555555', qty=4, avg=1, price=1)]); L.cmd_open()
check('G4 10:30 늦은 시가 매도 2종목', sorted(k.orders) == [('sell', '111111', 3), ('sell', '555555', 4)], logs, k.orders)
print('\nALL PASS' if ok else '\nSOME FAIL')
