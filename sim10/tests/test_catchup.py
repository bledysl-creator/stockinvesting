import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)
import sys, os, tempfile, types, datetime as dt
sys.path.insert(0, _SIM); sys.path.insert(0, _os.path.join(_ROOT, 'tools')); os.chdir(_SIM)
import live_run as L
logs = []; L.log = lambda *a: logs.append(' '.join(map(str, a)))
started = []
class FakeP:
    def __init__(s, n): s.n = n
    def poll(s):
        s.n -= 1; return 0 if s.n <= 0 else None
L.subprocess = types.SimpleNamespace(Popen=lambda *a, **k: started.append(a) or FakeP(3), run=L.subprocess.run, STDOUT=-2)
import builtins; _open = builtins.open
def case(name, today, reports, expect):
    global started; started = []; L.CATCHUP.clear()
    tmp = tempfile.mkdtemp(); L.LIVE = tmp
    for r in reports: _open(os.path.join(tmp, f'report_{r}.md'), 'w').write('x')
    L.now = lambda: dt.datetime.strptime(today, '%Y-%m-%d %H:%M')
    L.catchup_update(); got = bool(started)
    print('PASS' if got == expect else 'FAIL', name, '→ 갱신 시작' if got else '→ 안 함', logs[-1] if got else '')
last = L.pd.read_pickle('prices10.pkl')['KOSPI'].index[-1].date(); print('데이터 마지막', last)
case('화 12/29: 월 보고서 있음', '2026-12-29 08:50', ['20261228'], False)
case('화 12/29: 월 보고서 없지만 자료는 12/28까지 있음', '2026-12-29 08:50', [], False)
case('수 12/30: 화 보고서 없음, 자료가 12/29 전이면 갱신 (화 16:10 전 절전)', '2026-12-30 08:50', [], last < dt.date(2026, 12, 29))   # 실제 DB 마지막 날에 따라 기대값이 달라짐 (12/30 감사: 날짜 의존 시험)
case('월 1/4: 직전 장날 12/30 (1/1·12/31 고정 휴장 건너뜀), 자료 12/30까지면 안 함', '2027-01-04 08:50', [], last < dt.date(2026, 12, 30))
case('월 1/4: 12/30 보고서 있으면 안 함', '2027-01-04 08:50', ['20261230'], False)
# wait_catchup: 진행 중 → 끝날 때까지 기다림
c = [dt.datetime(2026, 12, 30, 15, 10)]
L.now = lambda: c[0]; L.time = types.SimpleNamespace(sleep=lambda s: c.__setitem__(0, c[0] + dt.timedelta(seconds=s)), time=lambda: 0)
L.CATCHUP['p'] = FakeP(3); r = L.wait_catchup(dt.time(15, 19), 'test'); print('PASS' if r and c[0].minute == 10 else 'FAIL', '갱신이 1분 안에 끝남 → True', c[0].time())
L.CATCHUP['p'] = FakeP(10**9); c[0] = dt.datetime(2026, 12, 30, 15, 10); r = L.wait_catchup(dt.time(15, 19), 'test'); print('PASS' if not r and c[0].time() >= dt.time(15, 19) else 'FAIL', '15:19까지 안 끝남 → False', c[0].time())
L.CATCHUP.clear(); print('PASS' if L.wait_catchup(dt.time(15, 19), 'x') else 'FAIL', '갱신 없음 → 바로 True')
