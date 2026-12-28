import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)
import sys, os, tempfile, datetime as dt
sys.path.insert(0, _SIM); sys.path.insert(0, _os.path.join(_ROOT, 'tools')); os.chdir(_SIM)
import live_run as L
L.LIVE = tempfile.mkdtemp(); L.log = lambda *a: print('  log', *a)
L.now = lambda: dt.datetime(2026, 12, 28, 15, 10)
real = L.quotes
def fake_quotes(frac):
    def q(codes, sess=None):
        codes = list(codes)[:int(len(list(codes)) * frac)]
        return {c: dict(price=1000., open=990., high=1010., low=980., vol=1e5, iopen=990., ihigh=1010., ilow=980., ivol=1e5, status='CLOSE', traded='2026-12-28') for c in codes}
    return q
L.index_quotes = lambda sess=None: {k: dict(price=5000., open=4990., high=5010., low=4980.) for k in ('KOSPI', 'KOSDAQ')}
ok = True
for frac, want in ((1.0, True), (0.85, True), (0.5, False)):
    L.quotes = fake_quotes(frac)
    try: L.snapshot_livebar(); got = True
    except RuntimeError as e: got = False
    ok &= got == want; print('PASS' if got == want else 'FAIL', f'시세 {frac:.0%} →', '통과' if got else '중단')
L.quotes = fake_quotes(1.0); L.index_quotes = lambda sess=None: {k: dict(price=float('nan'), open=0, high=0, low=0) for k in ('KOSPI', 'KOSDAQ')}
try: L.snapshot_livebar(); print('FAIL 지수 NaN → 통과'); ok = False
except RuntimeError as e: print('PASS 지수 NaN → 중단')
print(chr(10) + ('ALL PASS' if ok else 'SOME FAIL'))
