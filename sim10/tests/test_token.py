"""KIS 토큰: 1분 1회 제한(EGW00133)에 걸려도 다른 프로세스가 받은 캐시를 씀 · 성공 시 원자적 저장 · 끝내 실패하면 KISError (가짜 서버, 실제 호출 없음)"""
import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)
import sys, os, json, time, tempfile, types
sys.path.insert(0, _os.path.join(_ROOT, 'tools')); import kis as K
K.time = types.SimpleNamespace(sleep=lambda s: None, time=time.time)
ok = True
def mk(responses, on_fail=None):
    k = object.__new__(K.KIS); k.base = 'x'; k.key = 'KEY123456'; k.secret = 's'; k.mode = 'paper'; k._tok = None
    tmp = tempfile.mkdtemp(); path = os.path.join(tmp, 'tok.json'); k._token_path = lambda: path
    calls = []
    def post(url, json=None, timeout=None):
        r = responses[min(len(calls), len(responses) - 1)]; calls.append(1)
        if on_fail and 'access_token' not in r: on_fail(path)
        return types.SimpleNamespace(json=lambda: r)
    k.s = types.SimpleNamespace(post=post); return k, path, calls
def other_process_writes(path):
    json.dump({'token': 'FROM_OTHER', 'exp': time.time() + 86000, 'key_tail': '123456'}, open(path, 'w'))
busy = {'error_code': 'EGW00133', 'error_description': '1분당 1회'}
k, path, calls = mk([busy], other_process_writes); t = k.token()
good = t == 'FROM_OTHER' and len(calls) == 1; ok &= good; print('PASS' if good else 'FAIL', '제한에 걸리면 다른 프로세스가 받은 토큰 사용', t, len(calls))
k, path, calls = mk([busy, busy, {'access_token': 'NEW', 'expires_in': 86400}]); t = k.token()
good = t == 'NEW' and json.load(open(path))['token'] == 'NEW' and not os.path.exists(path + '.tmp'); ok &= good; print('PASS' if good else 'FAIL', '두 번 거절 뒤 발급 → 저장', t, len(calls))
k, path, calls = mk([busy])
try: k.token(); good = False
except K.KISError as e: good = len(calls) == 4
ok &= good; print('PASS' if good else 'FAIL', '끝내 실패 → KISError (4번 시도)', len(calls))
print(chr(10) + ('ALL PASS' if ok else 'SOME FAIL'))
