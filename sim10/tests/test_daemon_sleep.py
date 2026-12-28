"""데몬 루프 절전 시나리오 시험 (가짜 시계). 실제 주문·파일·KIS 호출 없음."""
import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)

import sys, os, types, datetime as dt, tempfile
sys.path.insert(0, _SIM); sys.path.insert(0, _os.path.join(_ROOT, 'tools'))
os.chdir(_SIM)
import live_run as L

class _Stop(BaseException): pass      # 데몬의 except Exception 에 잡히지 않는 시험 종료 신호

class Clock:
    def __init__(s, t, jumps): s.t = t; s.jumps = sorted(jumps)
    def now(s): return s.t
    def sleep(s, sec):
        s.t += dt.timedelta(seconds=sec)
        for a, b in list(s.jumps):
            if s.t >= a: s.t = b; s.jumps.remove((a, b)); EV.append(('SLEEP', a.strftime('%m-%d %H:%M'), '→', b.strftime('%m-%d %H:%M')))
        if s.t > STOP: raise _Stop

EV = []
def run(start, jumps, stop, reports=()):
    global STOP, EV; EV = []; STOP = stop
    c = Clock(start, jumps); tmp = tempfile.mkdtemp()
    for r in reports: open(os.path.join(tmp, f'report_{r}.md'), 'w').write('x')
    L.now = c.now; L.time = types.SimpleNamespace(sleep=c.sleep, time=lambda: 0)
    L.LIVE = tmp; L._daemon_lock = lambda: None
    L.log = lambda *a: EV.append(('log', c.t.strftime('%m-%d %H:%M'), ' '.join(map(str, a))[:90]))
    L.is_trading_day = lambda: True
    rec = lambda name: (lambda *a, **k: EV.append((name, c.t.strftime('%m-%d %H:%M'))))
    L.late_reconcile = rec('late_reconcile'); L.start_minute_recorder = rec('minute'); L.catchup_update = rec('catchup')
    L.cmd_open = rec('OPEN'); L.cmd_eod = rec('EOD')
    def pre():
        EV.append(('PRECLOSE', c.t.strftime('%m-%d %H:%M'))); L.wait_until(15, 20, 10)
    L.cmd_preclose = pre
    L.load_state = lambda: dict(v5=[], vcp=[], v5l=[], n52=[])
    L.check_minute_recorder = lambda *a, **k: None
    try: L.cmd_daemon()
    except _Stop: pass
    return [e for e in EV if e[0] != 'minute']

T = lambda s: dt.datetime.strptime('2026-' + s, '%Y-%m-%d %H:%M')
def show(title, ev):
    print('\n==', title)
    for e in ev: print('  ', *e)

# 12/28 월 ~ 12/30 수

def names(ev): return [(e[0], e[1]) for e in ev if e[0] in ('OPEN', 'PRECLOSE', 'EOD')]
ok = True
def expect(title, ev, want):
    global ok; got = names(ev); good = got == want; ok &= good
    print('PASS' if good else 'FAIL', title); show(title, ev) if not good or VERBOSE else None
    if not good: print('   기대', want)
VERBOSE = '-v' in sys.argv
expect('S1 정상 하루', run(T('12-28 08:00'), [], T('12-29 08:00')),
       [('OPEN', '12-28 08:40'), ('PRECLOSE', '12-28 15:09'), ('EOD', '12-28 16:10')])
expect('S2 월 15:50 절전 → 화 08:50 (월 마감 건너뜀, 화 정상)', run(T('12-28 08:00'), [(T('12-28 15:50'), T('12-29 08:50'))], T('12-29 16:30')),
       [('OPEN', '12-28 08:40'), ('PRECLOSE', '12-28 15:09'), ('OPEN', '12-29 08:50'), ('PRECLOSE', '12-29 15:09'), ('EOD', '12-29 16:10')])
expect('S3 08:30 절전 → 10:30 (늦은 시가 작업)', run(T('12-29 08:00'), [(T('12-29 08:30'), T('12-29 10:30'))], T('12-29 16:30')),
       [('OPEN', '12-29 10:30'), ('PRECLOSE', '12-29 15:09'), ('EOD', '12-29 16:10')])
expect('S4 감시 중 절전 → 다음 날 10:00', run(T('12-29 08:00'), [(T('12-29 14:00'), T('12-30 10:00'))], T('12-30 16:30')),
       [('OPEN', '12-29 08:40'), ('OPEN', '12-30 10:00'), ('PRECLOSE', '12-30 15:09'), ('EOD', '12-30 16:10')])
expect('S5 종가 판단 중 절전 → 16:40', run(T('12-29 08:00'), [(T('12-29 15:15'), T('12-29 16:40'))], T('12-29 17:00')),
       [('OPEN', '12-29 08:40'), ('PRECLOSE', '12-29 15:09'), ('EOD', '12-29 16:40')])
expect('S6 마감 끝난 뒤 18:00 재시작', run(T('12-29 18:00'), [], T('12-30 08:41'), reports=['20261229']),
       [('OPEN', '12-30 08:40')])
print(chr(10) + ('ALL PASS' if ok else 'SOME FAIL'))
