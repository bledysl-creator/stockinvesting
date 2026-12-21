"""F16 KIS 조회 + 디스크 캐시 (재시작해도 이어서). 조회만, 주문 없음.
minute(code, ymd, hhmmss): 그 시각 이전 1분봉 최대 120개 (FHKST03010230) → f16/min/{code}/{ymd}_{hhmmss}.json
daily(code, a, b): 일봉 (FHKST03010100) → f16/day/{code}_{a}_{b}.json"""
import os, sys, json, time, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from kis import KIS
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'f16'); os.makedirs(D, exist_ok=True)
_k = None; STATS = dict(calls=0, cache=0, err=0)
def k():
    global _k
    if _k is None: _k = KIS()
    return _k
def guard():
    """08:20~16:20 사이엔 KIS 조회 중단 (실전 데몬 보호). 15:05~15:25는 특히 금지."""
    t = dt.datetime.now().time()
    if dt.time(8, 20) <= t <= dt.time(16, 20) and dt.datetime.now().weekday() < 5:
        raise SystemExit(f'시간 보호: {t} — 실전 데몬 시간대라 중단')
def _cached(p, fn):
    if os.path.exists(p): STATS['cache'] += 1; return json.load(open(p, encoding='utf-8'))
    guard()
    for a in range(4):
        try:
            r = fn(); STATS['calls'] += 1
            os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(r, open(p + '.tmp', 'w', encoding='utf-8')); os.replace(p + '.tmp', p); return r
        except SystemExit: raise
        except Exception as e:
            STATS['err'] += 1; time.sleep(3 * (a + 1)); last = e
    raise RuntimeError(f'조회 실패 {p}: {last}')
def minute(code, ymd, hhmmss='153100'):
    p = os.path.join(D, 'min', code, f'{ymd}_{hhmmss}.json')
    def f():
        j = k()._get('/uapi/domestic-stock/v1/quotations/inquire-time-dailychartprice', 'FHKST03010230',
                     {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': code, 'FID_INPUT_HOUR_1': hhmmss, 'FID_INPUT_DATE_1': ymd, 'FID_PW_DATA_INCU_YN': 'Y', 'FID_FAKE_TICK_INCU_YN': ''})
        if j.get('rt_cd') not in ('0', None): raise RuntimeError(j.get('msg1'))
        return [dict(d=x['stck_bsop_date'], t=x['stck_cntg_hour'], o=float(x['stck_oprc']), h=float(x['stck_hgpr']), l=float(x['stck_lwpr']), c=float(x['stck_prpr']), v=float(x['cntg_vol'])) for x in j.get('output2', []) if x.get('stck_bsop_date')]
    return _cached(p, f)
def daily(code, a, b):
    p = os.path.join(D, 'day', f'{code}_{a}_{b}.json')
    return _cached(p, lambda: k().daily(code, a, b))
