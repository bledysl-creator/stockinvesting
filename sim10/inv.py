"""하락장 대비 학습: 차트로 하락장 판정 → 인버스 ETF 보유, 1,000회
신호: 코스피 지수 종가로 판정 → 다음 날 시가에 ETF 매매 (미리 알 수 없는 정보 사용 안 함)
비용: 수수료 0.015% + 호가차 0.03% (편도), ETF 매도 거래세 없음, 현금은 이자 0
"""
import numpy as np, pandas as pd, itertools, time, warnings; warnings.filterwarnings('ignore')
Z = pd.read_pickle('pricesINV.pkl'); P = Z['px']
ks = P['KOSPI']; d = P['114800'].index; d = d[(d >= '2010-01-04') & (d <= '2026-12-04')]
K = ks.reindex(ks.index.union(d)).ffill()
def etf(code, mult=None):
    if code in P:
        x = P[code][['Open', 'Close']].reindex(d)
        if mult is None or x.Close.notna().all(): return x.ffill()
    # 합성: KODEX 200 일간 수익 × 배수 − 연 보수 (2016-09 이전 2X)
    b = P['069500'][['Open', 'Close']].reindex(d).ffill(); rc = b.Close.pct_change().fillna(0) * mult - 0.0064 / 250
    ro = (b.Open / b.Close.shift(1) - 1).fillna(0) * mult
    syn = pd.DataFrame({'Close': 100 * (1 + rc).cumprod()}); syn['Open'] = syn.Close.shift(1) * (1 + ro); syn.Open.iloc[0] = 100
    real = P.get(code)
    if real is not None:   # 실제 상장 후는 실제 가격으로 이어 붙임
        r = real[['Open', 'Close']].reindex(d); f = r.Close.first_valid_index(); s = r.Close[f] / syn.Close[f]
        syn.loc[f:, 'Close'] = r.Close[f:] / s; syn.loc[f:, 'Open'] = r.Open[f:] / s
    return syn.ffill()
INST = {'인버스 1배': etf('114800'), '인버스 2배': etf('252670', -2)}
LONG = etf('069500')
C = K.Close; c = C.reindex(d).to_numpy()
MA = {m: C.rolling(m).mean().reindex(d).to_numpy() for m in (5, 10, 20, 60, 120)}
LOW = {n: C.rolling(n).min().reindex(d).to_numpy() for n in (20, 60)}
HI252 = C.rolling(252).max().reindex(d).to_numpy()
SLP60 = (C.rolling(60).mean() / C.rolling(60).mean().shift(5) - 1).reindex(d).to_numpy()
SLP20 = (C.rolling(20).mean() / C.rolling(20).mean().shift(5) - 1).reindex(d).to_numpy()
VOL = C.pct_change().rolling(20).std().reindex(d).to_numpy(); VOLM = pd.Series(VOL).rolling(250, min_periods=60).median().to_numpy()
DD = c / HI252 - 1
ENT = {
    '종가 < 20일선': c < MA[20], '종가 < 60일선': c < MA[60], '종가 < 120일선': c < MA[120],
    '20일선 < 60일선 (데드크로스)': MA[20] < MA[60], '데드크로스 + 종가 < 20일선': (MA[20] < MA[60]) & (c < MA[20]),
    '종가 < 20·60일선 둘 다': (c < MA[20]) & (c < MA[60]), '종가 < 20·60·120일선': (c < MA[20]) & (c < MA[60]) & (c < MA[120]),
    '20일 신저가': c <= LOW[20], '60일 신저가': c <= LOW[60],
    '고점 −7% + 20일선 아래': (DD <= -0.07) & (c < MA[20]), '고점 −10% + 20일선 아래': (DD <= -0.10) & (c < MA[20]), '고점 −15%': DD <= -0.15,
    '60일선 하락 + 종가 < 60일선': (SLP60 < 0) & (c < MA[60]), '20일선 하락 + 종가 < 20일선': (SLP20 < 0) & (c < MA[20]),
    '5일선 < 20일선 < 60일선 (역배열)': (MA[5] < MA[20]) & (MA[20] < MA[60]), '역배열 + 60일선 하락': (MA[5] < MA[20]) & (MA[20] < MA[60]) & (SLP60 < 0),
    '종가 < 60일선 + 고점 −7%': (c < MA[60]) & (DD <= -0.07), '20일 신저가 + 60일선 아래': (c <= LOW[20]) & (c < MA[60]),
    '종가 < 10일선 + 20일선 하락': (c < MA[10]) & (SLP20 < 0), '종가 < 120일선 + 60일선 하락': (c < MA[120]) & (SLP60 < 0),
    '고점 −10%': DD <= -0.10, '종가 < 20일선 + 고점 −5%': (c < MA[20]) & (DD <= -0.05), '데드크로스 + 60일선 하락': (MA[20] < MA[60]) & (SLP60 < 0),
    '종가 < 5·20일선 + 20일선 하락': (c < MA[5]) & (c < MA[20]) & (SLP20 < 0), '60일 신저가 + 고점 −10%': (c <= LOW[60]) & (DD <= -0.10)}
EXIT = {'진입 조건 풀리면': None, '종가 > 5일선': c > MA[5], '종가 > 10일선': c > MA[10], '종가 > 20일선': c > MA[20], '종가 > 60일선': c > MA[60]}
HV = VOL > VOLM
def sim(ent, ex, conf, inst, vol, trail=None):
    on = np.nan_to_num(ent.astype(float)) > 0
    if conf > 1: on = on & (pd.Series(on.astype(float)).rolling(conf).sum().to_numpy() >= conf)
    if vol: on &= HV
    st = np.zeros(len(d), bool); h = False
    for t in range(len(d)):
        if not h and on[t]: h = True
        elif h:
            if (ex is None and not (np.nan_to_num(ent[t].astype(float)) > 0)) or (ex is not None and ex[t]): h = False
        st[t] = h
    pos = np.r_[False, st[:-1]]   # 판정 다음 날 보유 (시가 진입)
    E = INST[inst]; O, Cc = E.Open.to_numpy(), E.Close.to_numpy(); pc = np.r_[np.nan, Cc[:-1]]
    prev = np.r_[False, pos[:-1]]; r = np.zeros(len(d)); cost = 0.00045
    a = pos & ~prev; r[a] = Cc[a] / O[a] * (1 - cost) - 1            # 진입 날: 시가→종가
    b = pos & prev; r[b] = Cc[b] / pc[b] - 1                          # 보유 중
    x = ~pos & prev; r[x] = O[x] / pc[x] * (1 - cost) - 1             # 청산 날: 전날 종가→시가
    return pd.Series(np.nan_to_num(r), index=d), pd.Series(pos, index=d)
def stats(r):
    cur = (1 + r).cumprod(); yrs = len(r) / 250
    return dict(cagr=(cur.iloc[-1] ** (1 / yrs) - 1) * 100, mdd=(cur / cur.cummax() - 1).min() * 100, total=(cur.iloc[-1] - 1) * 100)
if __name__ == '__main__':
    grid = list(itertools.product(ENT, EXIT, (1, 3), INST, (False, True)))
    print('실험', len(grid)); rows = []; Y = {}; t0 = time.time()
    lr = LONG.Close.pct_change().fillna(0)
    for i, (en, ex, cf, ins, vf) in enumerate(grid, 1):
        r, pos = sim(ENT[en], EXIT[ex], cf, ins, vf)
        yr = (1 + r).groupby(d.year).prod() - 1
        row = dict(run=i, ent=en, ex=ex, conf=cf, inst=ins, vol=vf, days=pos.mean() * 100, trades=int((pos & ~pos.shift(1, fill_value=False)).sum()), **stats(r),
                   IS=stats(r[:'2017'])['cagr'], OOS=stats(r['2018':])['cagr'], IS_mdd=stats(r[:'2017'])['mdd'], OOS_mdd=stats(r['2018':])['mdd'])
        # 헤지 효과: 코스피200 보유 + 신호 때 인버스로 갈아타기
        hr = np.where(pos, r, lr); hs = stats(pd.Series(hr, index=d)); row.update(h_cagr=hs['cagr'], h_mdd=hs['mdd'])
        row.update({f'y{y}': v * 100 for y, v in yr.items()}); rows.append(row)
        if i % 200 == 0: print(i, round(time.time() - t0), 's', flush=True)
    R = pd.DataFrame(rows); R.to_pickle('inv1000.pkl')
