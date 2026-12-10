"""실전·모의투자용 가격 갱신: prices10 / pricesKSX / pricesKQ 를 오늘까지 이어 붙인다 (원본과 같은 야후 = KRX 정규장 종가).
- 최근 1개월만 받아서 이어 붙인다. 겹치는 날 종가가 0.5% 넘게 다르면 (분할·병합 등 수정주가 변경) 전체 이력을 다시 받는다.
- 장중(15:40 이전)에는 오늘 봉을 붙이지 않는다 (미완성 봉).
- 결과 요약: live_update.log, 문제 종목: live_update_issues.csv
사용: python live_update.py  [--dry]"""
import os, sys, time, datetime as dt, concurrent.futures as cf
import pandas as pd, requests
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
        diff = (d.loc[ov, 'Close'] / old.loc[ov, 'Close'] - 1).abs().max()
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

if __name__ == '__main__':
    dry = '--dry' in sys.argv; issues = []; log = []
    for pk, isym in (('prices10.pkl', '^KS11'), ('pricesKSX.pkl', None), ('pricesKQ.pkl', '^KQ11')):
        t0 = time.time(); px, res = run(pk, isym)
        last = pd.Series({c: d.index[-1] for c, d in px.items()})
        vc = pd.Series(res).str.split(' ').str[0].value_counts().to_dict()
        line = f'{pk}: {len(px)}종목 · 마지막 날짜 최빈 {last.mode()[0].date()} · {vc} · {time.time() - t0:.0f}초'
        print(line, flush=True); log.append(line)
        issues += [(pk, c, m) for c, m in res.items() if m.startswith(('fail', 'refetch', 'adj', 'suspect'))]
        if not dry: pd.to_pickle(px, pk)
    pd.DataFrame(issues, columns=['file', 'code', 'msg']).to_csv('live_update_issues.csv', index=False, encoding='utf-8-sig')
    open('live_update.log', 'a', encoding='utf-8').write(f'{NOW:%Y-%m-%d %H:%M} CUT={CUT.date()}\n' + '\n'.join(log) + '\n')
    print('issues', len(issues), 'cut', CUT.date())
