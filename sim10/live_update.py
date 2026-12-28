"""실전·모의투자용 가격 갱신: prices10 / pricesKSX / pricesKQ 를 오늘까지 이어 붙인다 (원본과 같은 야후 = KRX 정규장 종가).
- 최근 1개월만 받아서 이어 붙인다. 겹치는 날 종가가 0.5% 넘게 다르면 (분할·병합 등 수정주가 변경) 전체 이력을 다시 받는다.
- 장중(15:40 이전)에는 오늘 봉을 붙이지 않는다 (미완성 봉).
- 2026-12-22 (F16 A0, 사용자 승인): 9/14 애프터마켓 시작 후 네이버 종가·고저가에 장후 가격이 섞이고, 실시간 갱신 거래량이 확정치와 달라서
  ① 지난 거래일(오늘 제외) 봉 = KIS 일봉(KRX 정규장 OHLC + 하루 전체 거래량, 수정주가)으로 교정 — 최근 30일, 수정주가 재조회 종목은 9/14부터
  ② 오늘 봉 = 데몬 1분 기록(live/minute, 15:35까지)의 KRX 종가·고가·저가·거래량 (임시값, 다음 날 ①이 확정값으로 바꿈). 시가는 원래 소스(정상)
  ③ 네이버 소스 종목은 수정주가 판정을 시가로 (종가로 하면 오염 때문에 매일 전체 재조회됨)
- 결과 요약: live_update.log, 문제 종목: live_update_issues.csv
사용: python live_update.py  [--dry] [--nokis]"""
import os, sys, time, datetime as dt, concurrent.futures as cf
import numpy as np, pandas as pd, requests
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0'
IDX = {'^KS11', '^KQ11'}
NOW = dt.datetime.now(); CUT = pd.Timestamp(NOW.date()) if NOW.time() >= dt.time(15, 40) else pd.Timestamp(NOW.date()) - pd.Timedelta(days=1)

def yahoo(sym, rng):
    for a in range(4):
        try:
            r = S.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d', timeout=20)
            if r.status_code == 429: time.sleep(5 * (a + 1)); continue
            j = r.json()['chart']['result'][0]; q = j['indicators']['quote'][0]
            df = pd.DataFrame({'Open': q['open'], 'High': q['high'], 'Low': q['low'], 'Close': q['close'], 'Volume': q['volume']},
                              index=pd.to_datetime(j['timestamp'], unit='s').normalize())
            df.index.name = 'Date'; return df.dropna()
        except Exception:
            time.sleep(1 + a)
    return None

sys.path.insert(0, os.path.join(HERE, '..', 'tools')); import krx_data as KD
def naver(code, n):
    for a in range(3):
        try: return KD._naver(code, 'day', n)
        except Exception: time.sleep(1 + a)
    return None

def fetch(code, old):
    src = old.attrs.get('source', 'yahoo')
    if src == 'naver':                                   # 원래 소스 유지 (네이버 = NXT 포함 통합 종가)
        d = naver(code, 25); s = None
        if d is None or not len(d): return code, None, 'fail'
    else:
        syms = [code] if code in IDX else [code + '.KS', code + '.KQ']
        for s in syms:
            d = yahoo(s, '1mo')
            if d is not None and len(d): break
        else:
            return code, None, 'fail'
    d = d[d.index <= CUT]
    ov = old.index.intersection(d.index)
    if len(ov):
        key = 'Open' if src == 'naver' else 'Close'        # 네이버 종가는 9/14 이후 장후 가격이 섞임 → 시가로 판정
        x1, x0 = d.loc[ov, key], old.loc[ov, key]; ok = (x1 > 0) & (x0 > 0)   # 거래 없는 날 네이버 시가 0 → 비교 제외
        diff = (x1[ok] / x0[ok] - 1).abs().max() if ok.any() else 0.0
        if diff > 0.005:
            full = naver(code, 3000) if src == 'naver' else yahoo(s, '15y')
            if full is None: return code, None, f'adj diff {diff:.3f}, refetch fail'
            full = full[(full.index >= old.index[0]) & (full.index <= CUT)]
            full.attrs['source'] = src; return code, full, f'refetch (adj diff {diff:.3f})'
    if code in IDX:                                      # 야후 지수는 하루 늦을 때가 있음 → 네이버로 보충 (지수는 정규장만 계산되므로 값 동일)
        nv = naver({'^KS11': 'KOSPI', '^KQ11': 'KOSDAQ'}[code], 25)
        if nv is not None and len(nv):
            nv = nv[(nv.index <= CUT) & ~nv.index.isin(d.index)]
            if len(nv): d = pd.concat([d, nv[d.columns]]).sort_index()
    new = d[d.index > old.index[-1]]
    if not len(new): out, msg = old, 'nochange'
    else:
        out = pd.concat([old, new[old.columns.intersection(new.columns)]]).sort_index(); out.attrs['source'] = src; msg = f'+{len(new)}'
    if code not in IDX:
        out, m2 = sanity(code, out, src)
        if m2: msg = m2
    return code, out, msg

def sanity(code, x, src):
    """거래량 0(거래정지)인 날에 종가가 30% 넘게 바뀌면 의심 (12-10 STX: 야후가 정지 중 수정주가를 잘못 적용해 ×116).
    야후 소스면 네이버 전체 이력과 대조해서 다르면 네이버로 교체하고 소스를 바꾼다. 네이버도 같으면(정지 중 병합 등 기준가 변경) 표시만 한다."""
    t = x.iloc[-60:]; r = t.Close.pct_change()
    bad = r[(r.abs() > 0.3) & (t.Volume == 0)]
    if not len(bad): return x, None
    when = f'{bad.index[-1].date()} {bad.iloc[-1]:+.0%}'
    if src != 'naver':
        nv = naver(code, 3000)
        if nv is not None and len(nv):
            nv = nv[(nv.index >= x.index[0]) & (nv.index <= CUT)]
            if len(nv) and abs(nv.Close.iloc[-1] / x.Close.iloc[-1] - 1) > 0.05:
                nv = nv[x.columns]; nv.attrs['source'] = 'naver'
                return nv, f'refetch naver (zero-vol jump {when})'
    return x, f'suspect zero-vol jump {when}'

def run(pk, idx_sym):
    px = pd.read_pickle(pk); jobs = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for c, df in px.items():
            sym = idx_sym if c == 'KOSPI' else c
            jobs[ex.submit(fetch, sym, df)] = c
        res = {}
        for f in cf.as_completed(jobs):
            c = jobs[f]; _, df, msg = f.result(); res[c] = msg
            if df is not None: px[c] = df
    return px, res

KRX_FIX0 = pd.Timestamp('2026-09-14')   # KRX 애프터마켓(16:00~20:00) 시작일
COLS = ['Open', 'High', 'Low', 'Close', 'Volume']
def _put(d, idx, vals):
    for col in COLS:
        if d[col].dtype != float: d[col] = d[col].astype(float)
    before = d.loc[idx, COLS].to_numpy(dtype=float); d.loc[idx, COLS] = vals
    return int((abs(before - vals) > 1e-9).sum())

def kis_fix(pxs, refetched, only=None):
    """① 지난 거래일 봉을 KIS 일봉으로. 겹치는 날 시가 중앙 차이 > 0.5% (수정주가 기준 다름)면 건드리지 않음. 새 날짜는 추가하지 않고 있는 날만 바꾼다."""
    from kis import KIS
    k = KIS(); end = min(CUT, pd.Timestamp(NOW.date()) - pd.Timedelta(days=1)); t0 = time.time()
    codes = sorted({c for px in pxs.values() for c, d in px.items() if c != 'KOSPI' and d.index[-1] >= end - pd.Timedelta(days=20) and (only is None or c in only)})
    st = dict(codes=len(codes), fixed=0, skip=0, fail=0, cells=0); iss = []; streak = 0
    for c in codes:
        if streak >= 5:                                   # KIS 장애(연속 5종목 실패) → 교정 중단. 30일 창이라 다음 정상 실행 때 메워짐
            st['abort'] = f'KIS 연속 실패 {streak}종목 → 나머지 건너뜀'; break
        if time.time() - t0 > 3000:                       # 50분 넘으면 중단 (EOD 지연 방지)
            st['abort'] = '50분 초과 → 나머지 건너뜀'; break
        a = KRX_FIX0 if c in refetched else max(KRX_FIX0, end - pd.Timedelta(days=30)); rows = []; b = end
        while b >= a:
            a2 = max(a, b - pd.Timedelta(days=120))
            r = None
            for at in range(3 if streak == 0 else 1):        # 접속 끊김 등 일시 오류 재시도 (실패가 이어지면 재시도 생략)
                try: r = k.daily(c, a2.strftime('%Y%m%d'), b.strftime('%Y%m%d')); break
                except Exception as e: err = e; time.sleep(5 * (at + 1))
            if r is None: iss.append((c, f'kis fail {err!r}'[:120])); break
            rows += r
            b = a2 - pd.Timedelta(days=1)
        streak = streak + 1 if not rows else 0
        if not rows: st['fail'] += 1; continue
        kd = pd.DataFrame(rows).drop_duplicates('d').assign(d=lambda x: pd.to_datetime(x.d)).set_index('d').sort_index().rename(columns=dict(o='Open', h='High', l='Low', c='Close', v='Volume'))
        kd = kd[(kd.index >= a) & (kd.index <= end) & (kd.Open > 0) & (kd.Close > 0) & (kd.High >= kd.Low)]
        for px in pxs.values():
            if c not in px: continue
            d = px[c]; ov = kd.index.intersection(d.index)
            if not len(ov): continue
            if (kd.loc[ov, 'Open'] / d.loc[ov, 'Open'] - 1).abs().median() > 0.005: st['skip'] += 1; iss.append((c, 'kis basis diff (수정주가 기준 다름)')); continue
            st['cells'] += _put(d, ov, kd.loc[ov, COLS].to_numpy(dtype=float)); st['fixed'] += 1
    st['sec'] = round(time.time() - t0); return st, iss

def today_fix(pxs):
    """② 오늘 봉(15:40 이후 실행 시)을 데몬 1분 기록의 KRX 정규장 값으로. 기록이 15:30 전에 끊겼거나 값이 비면 원래 값 유지."""
    today = pd.Timestamp(NOW.date())
    if CUT != today: return dict(skip='장중 실행'), []
    fn = os.path.join(HERE, 'live', 'minute', f'{NOW:%Y%m%d}.pkl')
    if not os.path.exists(fn): return dict(skip='1분 기록 없음'), [('*', 'no minute file')]
    m = pd.read_pickle(fn); m = m[m.ts <= today + pd.Timedelta(hours=15, minutes=35)].sort_values('ts').groupby('code').last()
    if not len(m) or m.ts.max() < today + pd.Timedelta(hours=15, minutes=31): return dict(skip=f'기록 마지막 {m.ts.max() if len(m) else None}'), [('*', 'minute file ends before 15:31')]
    st = dict(fixed=0, nodata=0, cells=0); iss = []
    for px in pxs.values():
        for c, d in px.items():
            if c == 'KOSPI' or today not in d.index: continue
            if c not in m.index or not all(np.isfinite([m.at[c, 'price'], m.at[c, 'high'], m.at[c, 'low'], m.at[c, 'vol']])) or m.at[c, 'price'] <= 0: st['nodata'] += 1; continue
            x = m.loc[c]; o = float(d.at[today, 'Open'])
            if not (x.high >= x.price >= x.low > 0): iss.append((c, 'minute bar inconsistent')); continue
            st['cells'] += _put(d, [today], np.array([[o, max(x.high, o), min(x.low, o), x.price, x.vol]], dtype=float)); st['fixed'] += 1
    return st, iss

if __name__ == '__main__':

    dry = '--dry' in sys.argv; issues = []; log = []; pxs = {}; refetched = set()
    for pk, isym in (('prices10.pkl', '^KS11'), ('pricesKSX.pkl', None), ('pricesKQ.pkl', '^KQ11')):
        t0 = time.time(); px, res = run(pk, isym); pxs[pk] = px
        last = pd.Series({c: d.index[-1] for c, d in px.items()})
        vc = pd.Series(res).str.split(' ').str[0].value_counts().to_dict()
        line = f'{pk}: {len(px)}종목 · 마지막 날짜 최빈 {last.mode()[0].date()} · {vc} · {time.time() - t0:.0f}초'
        print(line, flush=True); log.append(line)
        issues += [(pk, c, m) for c, m in res.items() if m.startswith(('fail', 'refetch', 'adj', 'suspect'))]
        refetched |= {c for c, m in res.items() if m.startswith('refetch')}
    st, iss = today_fix(pxs); line = f'오늘 봉 = 1분 기록 KRX 정규장 값: {st}'; print(line, flush=True); log.append(line); issues += [('today', c, m) for c, m in iss]
    if '--nokis' not in sys.argv:
        try:
            st, iss = kis_fix(pxs, refetched); line = f'지난 거래일 = KIS 일봉 확정값: {st}'
        except Exception as e: iss = []; line = f'KIS 교정 실패 {e!r}'
        print(line, flush=True); log.append(line); issues += [('kis', c, m) for c, m in iss]
    if not dry:
        for pk, px in pxs.items(): pd.to_pickle(px, pk + '.tmp'); os.replace(pk + '.tmp', pk)     # 원자적 교체 (가격 DB가 쓰는 중 끊겨 깨지지 않게)
    pd.DataFrame(issues, columns=['file', 'code', 'msg']).to_csv('live_update_issues.csv', index=False, encoding='utf-8-sig')
    open('live_update.log', 'a', encoding='utf-8').write(f'{NOW:%Y-%m-%d %H:%M} CUT={CUT.date()}\n' + '\n'.join(log) + '\n')
    print('issues', len(issues), 'cut', CUT.date())
