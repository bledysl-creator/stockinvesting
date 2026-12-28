"""V6 고점·중단선: 한 번 튄 총평가는 무시, 두 번 연속이면 반영 (가짜 계좌)"""
import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)
import sys, os, tempfile, types
sys.path.insert(0, _SIM); sys.path.insert(0, _os.path.join(_ROOT, 'tools')); os.chdir(_SIM)
import live_run as L
L.MANUAL_BOOK = os.path.join(tempfile.mkdtemp(), 'none.json'); logs = []; L.log = lambda *a: logs.append(' '.join(map(str, a)))
ok = True
def run(seq, peak=1e7):
    st = dict(peak=peak, halt=False)
    for e in seq: L.equity(types.SimpleNamespace(balance=lambda e=e: dict(eval=e, holdings=[])), st)
    return st
def check(name, cond, extra=''):
    global ok; ok &= bool(cond); print('PASS' if cond else 'FAIL', name, extra)
st = run([1e7, 10_370_884, 1e7]); check('한 번 튄 +36만 → 고점 그대로', st['peak'] == 1e7, st['peak'])
st = run([1e7, 10_200_000, 10_200_000]); check('두 번 연속 1,020만 → 고점 반영', st['peak'] == 10_200_000, st['peak'])
st = run([1e7, 8_400_000, 1e7]); check('한 번 −16% → 중단 안 함', not st['halt'], st)
st = run([1e7, 8_400_000, 8_300_000]); check('두 번 연속 −16% 이하 → 중단', st['halt'], st)
st = run([1e7, 9_000_000, 8_400_000, 1e7]); check('−10% 뒤 −16% 한 번 → 중단 안 함 (두 번 다 −15% 이하여야)', not st['halt'], st)
print(chr(10) + ('ALL PASS' if ok else 'SOME FAIL'))
