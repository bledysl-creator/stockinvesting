"""ETF 단타 (거래세 없음): 하락 출발 + 첫 1시간 약세 확인 → 인버스 10시 매수 → 종가 매도  (반대로 상승일엔 지수 ETF)
2024~2025로 고르고 2026 확인. 비용: 수수료 0.015% + 호가차 0.02% 편도"""
import numpy as np, pandas as pd, yfinance as yf, itertools, warnings; warnings.filterwarnings('ignore')
T = {'114800': '인버스 1배', '252670': '인버스 2배', '069500': '코스피200 1배', '122630': '레버리지 2배'}
H, Dy = {}, {}
for c in T:
    h = yf.download(c + '.KS', period='730d', interval='60m', progress=False, auto_adjust=False); h.columns = h.columns.droplevel(1); h.index = h.index.tz_localize(None); H[c] = h
    x = yf.download(c + '.KS', start='2023-06-01', progress=False, auto_adjust=False); x.columns = x.columns.droplevel(1); Dy[c] = x[x.Volume > 0]
pd.to_pickle(dict(H=H, D=Dy), 'pricesETFH.pkl')
k = Dy['069500']; days = k.index[k.index >= '2024-01-02']
def bars(c):
    h = H[c]; h = h[h.index.normalize().isin(days)]; g = h.groupby(h.index.normalize())
    return g
base = Dy['069500']; pc = base.Close.shift(1); gap = (base.Open / pc - 1).reindex(days)
ma20 = base.Close.rolling(20).mean().shift(1).reindex(days); up = (pc.reindex(days) > ma20)
hb = H['069500']; b0 = hb[hb.index.hour == 9].copy(); b0.index = b0.index.normalize(); b0 = b0.reindex(days)
b0O = base.Open.reindex(days); b0C = b0.Close; b0H, b0L = b0.High, b0.Low; pos0 = (b0C - b0L) / (b0H - b0L)
def leg(c, sp):
    """c ETF를 10시(첫 봉 종가)에 사서 종가에 매도, 손절 sp(진입가 대비)"""
    h = H[c]; d0 = Dy[c].reindex(days)
    e = h[h.index.hour == 9].Close; e.index = e.index.normalize(); e = e.reindex(days)
    lo = h[h.index.hour >= 10].Low.groupby(h[h.index.hour >= 10].index.normalize()).min().reindex(days)
    ex = d0.Close.copy()
    if sp: s = e * (1 - sp); ex = np.where(lo <= s, s, ex)
    return pd.Series(np.asarray(ex) * (1 - 0.00035) / (e.to_numpy() * (1 + 0.00035)) - 1, index=days)
rows = []; LG = {}
for c in T:
    for sp in (None, 0.01, 0.02): LG[(c, sp)] = leg(c, sp)
for side, g, fb, flt, inst, sp in itertools.product(('하락일 → 인버스', '상승일 → 지수'), (0.0, 0.005, 0.01), ('첫 봉 방향 확인', '첫 봉 강하게 마감', '조건 없음'), ('없음', '추세 맞을 때만'), (0, 1), (None, 0.01, 0.02)):
    if side == '하락일 → 인버스':
        ok = (gap <= -g); c = ('114800', '252670')[inst]
        if fb == '첫 봉 방향 확인': ok &= b0C < b0O
        if fb == '첫 봉 강하게 마감': ok &= (b0C < b0O) & (pos0 <= 0.3)
        if flt != '없음': ok &= ~up
    else:
        ok = (gap >= g); c = ('069500', '122630')[inst]
        if fb == '첫 봉 방향 확인': ok &= b0C > b0O
        if fb == '첫 봉 강하게 마감': ok &= (b0C > b0O) & (pos0 >= 0.7)
        if flt != '없음': ok &= up
    r = LG[(c, sp)].where(ok.fillna(False)).dropna()
    a, b = r[:'2025'], r['2026':]
    rows.append(dict(side=side, gap=g, fb=fb, filt=flt, inst=T[c], stop=sp or 0, n=len(r), avg=r.mean() * 100, nIS=len(a), IS=a.mean() * 100, ISsum=((1 + a).prod() - 1) * 100,
                     nOOS=len(b), OOS=b.mean() * 100, OOSsum=((1 + b).prod() - 1) * 100, win=(r > 0).mean() * 100))
R = pd.DataFrame(rows); R.to_pickle('invday.pkl'); pd.set_option('display.width', 250)
print('조합', len(R), '| 2024~25 거래당 > 0:', int((R.IS > 0).sum()), '| 그중 2026도 > 0:', int(((R.IS > 0) & (R.OOS > 0)).sum()))
for col in ('side', 'gap', 'fb', 'filt', 'inst', 'stop'): print('\n■', col); print(R.groupby(col)[['IS', 'OOS', 'ISsum', 'OOSsum']].median().round(2).to_string())
print('\n2024~25 상위 12 → 2026'); print(R[R.nIS >= 20].sort_values('IS', ascending=False).head(12).round(2).to_string(index=False))
for c in T: print(T[c], '60분봉', H[c].index.min().date(), len(H[c]))
