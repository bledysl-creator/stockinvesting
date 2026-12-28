import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)
import sys, os
exec(open(_os.path.join(_H, 'test_guards.py'), encoding='utf-8').read().split("ok = True")[0])
ok = True
def check(name, cond, logs, extra=''):
    global ok; ok &= bool(cond); print(('PASS' if cond else 'FAIL'), name, extra)
    if not cond: print('    ' + '\n    '.join(logs))
L.check_minute_recorder = lambda *a, **k: None
L.quotes = lambda codes, sess=None: {c: dict(price=4400.) for c in codes}
st = dict(v5=[], vcp=[dict(code='333333', qty=5, entry_date='2026-12-20', entry_px=5000, stop=4500)], v5l=[], n52=[], peak=1e7, halt=False)
for held, exp in ((5, [('sell', '333333', 5)]), (3, [('sell', '333333', 3)]), (0, [])):
    c, k, logs, _ = setup(T('12-29 15:07'), state=st, holdings=[dict(code='333333', qty=held, avg=5000, price=4400)] if held else [])
    L.cmd_watch(); s2 = L.load_state()
    check(f'VCP 손절: 계좌 {held}주 → 주문 {exp}, 장부 비움', k.orders == exp and s2['vcp'] == [], logs, k.orders)
print('\nALL PASS' if ok else '\nSOME FAIL')
