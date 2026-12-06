"""국장(KRX) 차트 데이터 통합 로더.

소스 우선순위 (2026-12-06 실측):
  일/주/월봉 : 네이버 fchart(1순위, 수정주가, ~2014~) → 다음 금융(2순위) → FinanceDataReader(3순위) → 야후(최후, 종가 불일치 있음)
  분봉       : 네이버 증권 모바일 API (1분 OHLCV, 최근 약 5거래일만) → 3/5/15/30/60분 리샘플
  지수       : 네이버 fchart (KOSPI, KOSDAQ, KPI200)
  수급       : 네이버 모바일 trend (외국인/기관/개인 순매수, 외국인 보유율)
  현재가     : 네이버 polling
  종목목록   : FinanceDataReader StockListing('KRX')
⚠ 종가 기준 차이 (2026-12 실측): 네이버/다음/FDR 일봉 종가 = NXT(넥스트레이드) 애프터마켓 20:00 최종가(통합),
   야후 일봉 종가 = KRX 정규장 15:30 종가(분봉 15:30 단일가와 일치). 정규장 기준 종가베팅/백테스트는 session='krx' 사용.
사용 불가: KRX 정보데이터시스템(로그인 필요 → pykrx도 사실상 불가), 증권사 API(계좌/앱키 필요).
"""
import requests, re, time, os, json
import pandas as pd

UA = {'User-Agent': 'Mozilla/5.0'}
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
os.makedirs(CACHE, exist_ok=True)
INDEX = {'KOSPI': 'KOSPI', 'KOSDAQ': 'KOSDAQ', 'KOSPI200': 'KPI200'}
_COLS = ['Open', 'High', 'Low', 'Close', 'Volume']


def _get(url, headers=UA, retries=3, **kw):
    for i in range(retries):
        try:
            r = requests.get(url, headers=headers, timeout=10, **kw)
            r.raise_for_status()
            return r
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(0.5 * (i + 1))


# ---------------- 일/주/월봉 ----------------
def _naver(code, tf, count):
    sym = INDEX.get(code, code)
    r = _get(f'https://fchart.stock.naver.com/sise.nhn?symbol={sym}&timeframe={tf}&count={count}&requestType=0')
    rows = [x.split('|') for x in re.findall(r'data="([^"]+)"', r.text)]
    if not rows:
        raise ValueError('naver: empty')
    df = pd.DataFrame(rows, columns=['Date'] + _COLS)
    df['Date'] = pd.to_datetime(df.Date, format='%Y%m%d')
    df = df.set_index('Date').replace('null', None).astype(float)
    return df


def _daum(code, tf, count):
    if code in INDEX:
        raise ValueError('daum: index not supported here')
    path = {'day': 'days', 'week': 'weeks', 'month': 'months'}[tf]
    h = dict(UA, Referer=f'https://finance.daum.net/quotes/A{code}')
    r = _get(f'https://finance.daum.net/api/charts/A{code}/{path}?limit={min(count, 3000)}&adjusted=true', headers=h)
    d = pd.DataFrame(r.json()['data'])
    df = pd.DataFrame({'Date': pd.to_datetime(d.date), 'Open': d.openingPrice, 'High': d.highPrice,
                       'Low': d.lowPrice, 'Close': d.tradePrice, 'Volume': d.candleAccTradeVolume}).set_index('Date')
    return df.astype(float)


def _fdr(code, tf, count):
    import FinanceDataReader as fdr
    sym = {'KOSPI': 'KS11', 'KOSDAQ': 'KQ11', 'KOSPI200': 'KS200'}.get(code, code)
    df = fdr.DataReader(sym, '1990-01-01')[_COLS].astype(float)
    if tf != 'day':
        df = _resample(df, 'W-FRI' if tf == 'week' else 'ME')
    return df.tail(count)


def _yahoo(code, tf, count):
    if code in INDEX:
        sym = {'KOSPI': '^KS11', 'KOSDAQ': '^KQ11', 'KOSPI200': '^KS200'}[code]
    else:
        sym = code + '.KS'
    iv = {'day': '1d', 'week': '1wk', 'month': '1mo'}[tf]
    def q(s):
        return _get(f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=15y&interval={iv}').json()['chart']['result'][0]
    try:
        j = q(sym)
    except Exception:
        j = q(code + '.KQ')
    qq = j['indicators']['quote'][0]
    df = pd.DataFrame({'Open': qq['open'], 'High': qq['high'], 'Low': qq['low'], 'Close': qq['close'], 'Volume': qq['volume']},
                      index=pd.to_datetime(j['timestamp'], unit='s').normalize())
    df.index.name = 'Date'
    return df.dropna().tail(count)


SOURCES = {'naver': _naver, 'daum': _daum, 'fdr': _fdr, 'yahoo': _yahoo}


def get_ohlcv(code, tf='day', count=3000, start=None, end=None, source='auto', use_cache=True, session='integrated'):
    if session == 'krx':
        source = 'yahoo'  # 정규장(15:30) 기준 OHLC
    """code: '005930' or 'KOSPI'/'KOSDAQ'/'KOSPI200'. tf: day|week|month. returns DataFrame[Open,High,Low,Close,Volume] + attrs['source']"""
    key = os.path.join(CACHE, f'{code}_{tf}_{source}.pkl')
    df = None
    if use_cache and os.path.exists(key) and time.time() - os.path.getmtime(key) < 3600 * 6:
        df = pd.read_pickle(key)
    if df is None:
        order = ['naver', 'daum', 'fdr', 'yahoo'] if source == 'auto' else [source]
        errs = []
        for s in order:
            try:
                df = SOURCES[s](code, tf, count)
                df.attrs['source'] = s
                break
            except Exception as e:
                errs.append(f'{s}: {e}')
        if df is None:
            raise RuntimeError('모든 소스 실패: ' + ' | '.join(errs))
        df = df[~df.index.duplicated(keep='last')].sort_index()
        if use_cache:
            df.to_pickle(key)
    if start:
        df = df[df.index >= pd.Timestamp(start)]
    if end:
        df = df[df.index <= pd.Timestamp(end)]
    return df


# ---------------- 분봉 ----------------
def get_minute(code, date=None, interval=1):
    """1분봉(최근 약 5거래일). date='YYYYMMDD'(기본: 가장 최근 거래일). interval: 1,3,5,10,15,30,60"""
    sym = INDEX.get(code, code)
    kind = 'index' if code in INDEX else 'item'
    days = [date] if date else [(pd.Timestamp.now() - pd.Timedelta(days=k)).strftime('%Y%m%d') for k in range(0, 10)]
    for d in days:
        r = _get(f'https://api.stock.naver.com/chart/domestic/{kind}/{sym}/minute?startDateTime={d}0900&endDateTime={d}1530')
        j = r.json()
        if j:
            df = pd.DataFrame(j)
            df = pd.DataFrame({'Open': df.openPrice.values, 'High': df.highPrice.values, 'Low': df.lowPrice.values,
                               'Close': df.currentPrice.values, 'Volume': df.accumulatedTradingVolume.values},
                              index=pd.to_datetime(df.localDateTime, format='%Y%m%d%H%M%S')).astype(float)
            df.index.name = 'Time'
            return df if interval == 1 else _resample(df, f'{interval}min', label='left')
    raise ValueError('분봉 없음 (최근 약 5거래일만 제공)')


def _resample(df, rule, label='right'):
    o = df.resample(rule, label=label, closed=label).agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'})
    return o.dropna(subset=['Close'])


# ---------------- 수급/현재가/목록 ----------------
def get_investor(code, n=20):
    """외국인/기관/개인 순매수(주), 외국인 보유율 — 최근 n일"""
    r = _get(f'https://m.stock.naver.com/api/stock/{code}/trend?pageSize={n}')
    d = pd.DataFrame(r.json())
    num = lambda s: pd.to_numeric(s.astype(str).str.replace(',', '').str.replace('%', '').str.replace('+', ''), errors='coerce')
    out = pd.DataFrame({'Close': num(d.closePrice), 'Foreign': num(d.foreignerPureBuyQuant),
                        'Institution': num(d.organPureBuyQuant), 'Individual': num(d.individualPureBuyQuant),
                        'ForeignRatio': num(d.foreignerHoldRatio)})
    out.index = pd.to_datetime(d.bizdate, format='%Y%m%d'); out.index.name = 'Date'
    return out.sort_index()


def get_quote(code):
    d = _get(f'https://polling.finance.naver.com/api/realtime/domestic/stock/{code}').json()['datas'][0]
    return {k: d.get(k) for k in ['stockName', 'closePrice', 'compareToPreviousClosePrice', 'fluctuationsRatio',
                                  'openPrice', 'highPrice', 'lowPrice', 'accumulatedTradingVolume', 'marketStatus', 'localTradedAt']}


def listing():
    import FinanceDataReader as fdr
    return fdr.StockListing('KRX')


def find(name):
    L = listing()
    return L[L.Name.str.contains(name)][['Code', 'Name', 'Market', 'Marcap']]


def cross_check(code, n=20):
    """여러 소스 종가 비교 (데이터 신뢰성 점검)"""
    cols = {}
    for s in ['naver', 'daum', 'fdr', 'yahoo']:
        try:
            cols[s] = get_ohlcv(code, source=s, count=max(n, 60), use_cache=False).Close.tail(n)
        except Exception as e:
            print(s, 'fail', e)
    df = pd.DataFrame(cols)
    base = df['naver'] if 'naver' in df else df.iloc[:, 0]
    mism = {s: int((df[s] - base).abs().gt(0.5).sum()) for s in df}
    return df, mism


# ---------------- 차트 이미지 ----------------
def plot(code, tf='day', bars=150, mas=(5, 20, 60, 120), out=None, title=None, end=None, marks=None):
    """캔들+이평+거래량 PNG 생성 → 경로 반환. marks: {date: 'B'/'S'} 매매 표시. end: 이 날짜까지만(시뮬레이션용, 미래 숨김)"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in ['Malgun Gothic', 'NanumGothic', 'AppleGothic']:
        if any(f == x.name for x in font_manager.fontManager.ttflist):
            plt.rcParams['font.family'] = f; break
    plt.rcParams['axes.unicode_minus'] = False
    df = get_ohlcv(code, tf)
    if end:
        df = df[df.index <= pd.Timestamp(end)]
    full = df.copy()
    for m in mas:
        full[f'ma{m}'] = full.Close.rolling(m).mean()
    d = full.tail(bars).reset_index()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(14, 8), sharex=True, gridspec_kw={'height_ratios': [3, 1]})
    up = d.Close >= d.Open
    colr = ['#d62728' if u else '#1f50b4' for u in up]  # 국내식: 양봉 빨강, 음봉 파랑
    a1.vlines(d.index, d.Low, d.High, color=colr, linewidth=0.8)
    a1.bar(d.index, (d.Close - d.Open).abs().clip(lower=d.Close * 0.0005), bottom=d[['Open', 'Close']].min(axis=1),
           color=colr, width=0.7)
    for m, c in zip(mas, ['#ff9900', '#e377c2', '#2ca02c', '#7f7f7f', '#8c564b']):
        a1.plot(d.index, d[f'ma{m}'], color=c, linewidth=1, label=f'MA{m}')
    a1.legend(loc='upper left', fontsize=8); a1.grid(alpha=0.3)
    a2.bar(d.index, d.Volume, color=colr, width=0.7); a2.plot(d.index, d.Volume.rolling(20).mean(), color='k', linewidth=0.8)
    a2.grid(alpha=0.3)
    if marks:
        for dt, tag in marks.items():
            hit = d.index[d.Date == pd.Timestamp(dt)]
            if len(hit):
                i = hit[0]; y = d.Low[i] * 0.98 if tag == 'B' else d.High[i] * 1.02
                a1.annotate(tag, (i, y), color='red' if tag == 'B' else 'blue', fontsize=12, fontweight='bold', ha='center')
    step = max(1, len(d) // 12)
    a2.set_xticks(d.index[::step]); a2.set_xticklabels(d.Date.dt.strftime('%y-%m-%d')[::step], rotation=45, fontsize=8)
    a1.set_title(title or f'{code} {tf} (src={df.attrs.get("source", "?")}) ~{d.Date.iloc[-1].date()}')
    plt.tight_layout()
    out = out or os.path.join(CACHE, f'{code}_{tf}_{d.Date.iloc[-1]:%Y%m%d}.png')
    fig.savefig(out, dpi=80); plt.close(fig)
    return out


if __name__ == '__main__':
    print(get_ohlcv('005930').tail(3), get_ohlcv('005930').attrs)
