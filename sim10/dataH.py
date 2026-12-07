"""장중 데이터: 2024~2026 코스피·코스닥 상위 200 종목의 60분봉(약 3년) + 5분봉(최근 60일) + 같은 종목 일봉"""
import numpy as np, pandas as pd, yfinance as yf, time, warnings; warnings.filterwarnings('ignore')
import engine10 as E
sel = (E.DATES >= pd.Timestamp('2024-01-01'))
codes = [c for j, c in enumerate(E.CODES) if E.UNIV[sel, j].any()]
alive = [c for c in codes if np.isfinite(E.Cl[-5:, E.CODES.index(c)]).any()]
mk = dict(zip(E.META.Code, E.META.Market)); tk = {c: c + ('.KQ' if mk[c] == 'KOSDAQ' else '.KS') for c in alive}
print('종목', len(codes), '살아있음', len(alive))
def grab(iv, per):
    out = {}; L = list(tk.values())
    for i in range(0, len(L), 40):
        for t in range(3):
            try:
                d = yf.download(L[i:i + 40], period=per, interval=iv, progress=False, auto_adjust=False, group_by='ticker', threads=True); break
            except Exception as e: print('retry', e); time.sleep(5)
        for c, s in tk.items():
            if s in L[i:i + 40] and s in d.columns.get_level_values(0):
                x = d[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close'])
                if len(x): x.index = x.index.tz_localize(None); out[c] = x
        print(iv, i, len(out), flush=True)
    return out
H = grab('60m', '730d'); pd.to_pickle(H, 'pricesH60.pkl')
M5 = grab('5m', '60d'); pd.to_pickle(M5, 'pricesM5.pkl')
D = {}
L = list(tk.values()); d = yf.download(L, start='2023-10-01', progress=False, auto_adjust=False, group_by='ticker')
for c, s in tk.items():
    x = d[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close']); x = x[x.Volume > 0]
    if len(x): D[c] = x
pd.to_pickle(dict(D=D, mk={c: mk[c] for c in alive}, names={c: E.NAMES[c] for c in alive}, univ={c: [str(y) for y in (2024, 2025, 2026) if E.UNIV[(E.DATES.year == y), E.CODES.index(c)].any()] for c in alive}), 'pricesHD.pkl')
print('일봉', len(D))
