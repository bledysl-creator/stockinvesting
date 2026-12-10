"""V5sss 데이터: 지수 ETF 일봉(2016~) · 60분봉(최근 730일) — 야후 차트 API → etf_daily.pkl · etf_h60.pkl"""
import requests, pandas as pd, sys, time
sys.stdout.reconfigure(encoding='utf-8')
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0'
ETF = {'069500': 'KODEX 200', '229200': 'KODEX 코스닥150'}
def get(code, interval, **kw):
    for a in range(3):
        try:
            r = S.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{code}.KS', params=dict(interval=interval, **kw), timeout=30).json()['chart']['result'][0]; break
        except Exception as e: print('retry', code, e); time.sleep(2 + a)
    q = r['indicators']['quote'][0]
    idx = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_convert('Asia/Seoul').tz_localize(None)
    df = pd.DataFrame({'Open': q['open'], 'High': q['high'], 'Low': q['low'], 'Close': q['close'], 'Volume': q['volume']}, index=idx)
    if interval == '1d' and r['indicators'].get('adjclose'):                # 분배금 반영 (총수익): O·H·L·C 에 같은 비율 적용
        df['Adj'] = r['indicators']['adjclose'][0]['adjclose']
    df = df.dropna(subset=['Close'])
    if 'Adj' in df:
        f = df.Adj / df.Close
        for k in ('Open', 'High', 'Low', 'Close'): df[k] = df[k] * f
        df = df.drop(columns='Adj')
    return df
D, H = {}, {}
for c, n in ETF.items():
    D[c] = get(c, '1d', period1=int(pd.Timestamp('2015-06-01').timestamp()), period2=int(time.time())); D[c].index = D[c].index.normalize()
    H[c] = get(c, '60m', range='730d')
    print(n, '일봉', D[c].index[0].date(), '~', D[c].index[-1].date(), len(D[c]), '| 60분봉', H[c].index[0], '~', H[c].index[-1], len(H[c]), sorted(set(H[c].index.strftime('%H:%M')))[:8])
pd.to_pickle(D, 'etf_daily.pkl'); pd.to_pickle(H, 'etf_h60.pkl')
