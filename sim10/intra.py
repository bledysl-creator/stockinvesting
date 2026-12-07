"""장중 단타 엔진 — 당일 매수, 당일 매도 (밤 보유 없음)

데이터
  hourly(): 2024~2026, 60분봉 6개(09,10,11,12,13,14시 시작) + 일봉 + 지수  (실제 장중 경로)
  daily10(): 2016~2026, 일봉 1개 = 봉 1개 (장중 순서 모름 → 애매하면 불리하게)

진입 종류
  stop  : 가격이 lvl 위로 올라오면 매수 (돌파). 체결가 = max(lvl, 봉 시가)
  limit : 가격이 lvl 아래로 내려오면 매수 (눌림). 체결가 = min(lvl, 봉 시가)
  bar   : 조건이 참인 첫 봉의 종가에 매수 (봉 마감 확인)
청산
  손절(진입가 −sp), 목표(진입가 +tp), 아니면 15:30 종가 동시호가
  같은 봉 안에서 손절·목표 둘 다 가능하면 손절 먼저(보수적)
비용: 수수료 0.015%×2, 슬리피지 코스피 0.05% / 코스닥 0.10% ×2, 매도 거래세(연도별)
상한가 근처(+29.5% 이상) 매수 불가
"""
import os, numpy as np, pandas as pd, warnings
warnings.filterwarnings('ignore'); np.seterr(all='ignore')
HERE = os.path.dirname(os.path.abspath(__file__))
FEE = 0.00015
TAX = {2015: .003, 2016: .003, 2017: .003, 2018: .003, 2019: .0025, 2020: .0025, 2021: .0023, 2022: .0023, 2023: .002, 2024: .0018, 2025: .0015, 2026: .002}
NB = 6


def sh(x, k=1):
    o = np.full_like(x, np.nan, dtype=float)
    if k > 0: o[k:] = x[:-k]
    return o


def roll(x, w, f):
    return getattr(pd.DataFrame(x).rolling(w, min_periods=w), f)().to_numpy()


def derive(X):
    """일봉 O,H,L,C,V (T,N) → 전날까지 알 수 있는 지표"""
    O, H, L, C, V = X['O'], X['H'], X['L'], X['C'], X['V']
    X['pC'], X['pH'], X['pL'], X['pO'], X['pV'] = sh(C), sh(H), sh(L), sh(O), sh(V)
    X['pRng'] = X['pH'] - X['pL']
    for m in (5, 20, 60): X[f'MA{m}'] = sh(roll(C, m, 'mean'))      # 전날 종가 기준 이평
    X['HH20'] = sh(roll(H, 20, 'max'))
    X['VMA20'] = sh(roll(V, 20, 'mean'))
    X['pVR'] = X['pV'] / sh(X['VMA20'])                                # 전날 거래량 / 그 전 20일 평균
    X['pBody'] = (X['pC'] - X['pO']) / X['pO']
    X['pRet'] = X['pC'] / sh(C, 2) - 1
    X['GAP'] = O / X['pC'] - 1
    X['VAL20'] = sh(roll(C * V, 20, 'mean'))
    X['UPLIM'] = X['pC'] * 1.295
    return X


def hourly():
    p = os.path.join(HERE, 'cache_hourly.pkl')
    if os.path.exists(p): return pd.read_pickle(p)
    Hd = pd.read_pickle(os.path.join(HERE, 'pricesH60.pkl')); Z = pd.read_pickle(os.path.join(HERE, 'pricesHD.pkl')); I = pd.read_pickle(os.path.join(HERE, 'idxHD.pkl'))
    codes = sorted(set(Hd) & set(Z['D']))
    days = I['KOSPI'].index[I['KOSPI'].index >= '2023-10-01']
    X = {k: np.column_stack([Z['D'][c][col].reindex(days).to_numpy(float) for c in codes]) for k, col in (('O', 'Open'), ('H', 'High'), ('L', 'Low'), ('C', 'Close'), ('V', 'Volume'))}
    derive(X)
    T, N = len(days), len(codes); B = {k: np.full((T, N, NB), np.nan) for k in 'OHLC'}
    di = {d: i for i, d in enumerate(days)}
    for j, c in enumerate(codes):
        h = Hd[c]; dd = h.index.normalize(); hr = h.index.hour - 9; ok = (hr >= 0) & (hr < NB) & dd.isin(days)
        ii = np.array([di[d] for d in dd[ok]]); hh = hr[ok]
        for k, col in zip('OHLC', ('Open', 'High', 'Low', 'Close')): B[k][ii, j, hh] = h[col].to_numpy(float)[ok]
    # 일봉-분봉 정합성: 09시 봉 시가가 일봉 시가와 1% 넘게 다르거나 일간 ±31% 초과 → 매매 제외
    bad = (np.abs(B['O'][:, :, 0] / X['O'] - 1) > 0.01) | ~np.isfinite(B['O'][:, :, 0]) | (np.abs(X['C'] / X['pC'] - 1) > 0.31) | (np.abs(X['GAP']) > 0.31)
    B['O'][:, :, 0] = X['O']
    mk = np.array([Z['mk'][c] == 'KOSDAQ' for c in codes])
    univ = np.zeros((T, N), bool)
    for j, c in enumerate(codes):
        for y in Z['univ'][c]: univ[days.year == int(y), j] = True
    ix = {}
    for k in ('KOSPI', 'KOSDAQ'):
        s = I[k].Close.reindex(days).ffill(); ix[k] = s.to_numpy(); ix[k + '_up'] = (s.shift(1) > s.rolling(20).mean().shift(1)).to_numpy()
    own_up = np.where(mk[None, :], ix['KOSDAQ_up'][:, None], ix['KOSPI_up'][:, None])
    X.update(B=B, bad=bad, ISKQ=mk, UNIV=univ & ~bad, DAYS=days, CODES=codes, NAMES=[Z['names'][c] for c in codes], IX=ix, OWNUP=own_up, nb=NB)
    pd.to_pickle(X, p); return X


def daily10():
    """10년 일봉(engine10 ALL 유니버스: 코스피+코스닥 상위 200, 상장폐지 포함) → 봉 1개짜리"""
    p = os.path.join(HERE, 'cache_daily10.pkl')
    if os.path.exists(p): return pd.read_pickle(p)
    os.environ['SIM_UNI'] = 'ALL'
    import engine10 as E
    X = dict(O=E.O, H=E.H, L=E.L, C=E.Cl, V=E.V); derive(X)
    B = {k: X[k2][:, :, None].copy() for k, k2 in zip('OHLC', 'OHLC')}
    days = pd.DatetimeIndex(E.DATES)
    ksu = (E.kc > E.KMA[20]); kqu = (E.kq > E.KQMA[20])
    own_up = np.where(E.ISKQ[None, :], sh(kqu.astype(float))[:, None] > 0.5, sh(ksu.astype(float))[:, None] > 0.5)
    bad = E.BAD | (np.abs(X['GAP']) > 0.31)
    X.update(B=B, bad=bad, ISKQ=E.ISKQ, UNIV=E.UNIV & ~bad, DAYS=days, CODES=E.CODES, NAMES=[E.NAMES[c] for c in E.CODES],
             IX={'KOSPI': E.kc, 'KOSDAQ': E.kq}, OWNUP=own_up, nb=1)
    pd.to_pickle(X, p); return X


# ---------------------------------------------------------------- 신호 정의 (차트 기법 50개)
def signals(X):
    """각 신호: dict(fam, name, kind, lvl | cond, bmin, score, need_bars)"""
    O, pC, pH, pL, pO, pR = X['O'], X['pC'], X['pH'], X['pL'], X['pO'], X['pRng']
    MA5, MA20, MA60, HH20, pVR, pBody, pRet, GAP = X['MA5'], X['MA20'], X['MA60'], X['HH20'], X['pVR'], X['pBody'], X['pRet'], X['GAP']
    B = X['B']; S = []
    add = lambda **k: S.append(k)
    # A 변동성 돌파 (래리 윌리엄스): 시가 + k × 전날 변동폭
    for k in (0.3, 0.5, 0.7):
        for tr in ('없음', '5일선 위'):
            ok = np.ones_like(O, bool) if tr == '없음' else (pC > MA5)
            add(fam='A 변동성 돌파', name=f'k={k} · {tr}', kind='stop', lvl=np.where(ok, O + k * pR, np.nan), score=pVR, bars=False)
    # B 전일 고가 돌파
    for gap in ('갭 제외', '갭 허용'):
        for tr in ('없음', '20일선 위'):
            ok = np.ones_like(O, bool) if tr == '없음' else (pC > MA20) & (MA20 > MA60)
            if gap == '갭 제외': ok = ok & (O < pH)
            add(fam='B 전일 고가 돌파', name=f'{gap} · {tr}', kind='stop', lvl=np.where(ok, pH, np.nan), score=pVR, bars=False)
    # L 20일 신고가 장중 돌파
    for vf in ('없음', '전날 거래량 1.5배'):
        ok = (O < HH20) & (pC > MA20) & ((pVR >= 1.5) if vf != '없음' else True)
        add(fam='L 20일 신고가 돌파', name=f'추세 · {vf}', kind='stop', lvl=np.where(ok, HH20, np.nan), score=pVR, bars=False)
    # F 이평선 눌림 (지정가)
    for m, MAm in ((5, MA5), (20, MA20)):
        for al in ('정배열', '이평 위'):
            ok = (pC > MAm) & (((MA5 > MA20) & (MA20 > MA60)) if al == '정배열' else True)
            add(fam='F 이평선 눌림', name=f'{m}일선 · {al}', kind='limit', lvl=np.where(ok, MAm, np.nan), score=-(pC / MAm), bars=False)
    # G 기준봉 1/2 (전날 장대양봉 몸통 절반 지정가)
    for bd in (0.05, 0.08):
        ok = (pVR >= 2) & (pBody >= bd) & (pC >= sh(HH20) * 0.99)
        add(fam='G 기준봉 1/2', name=f'몸통 ≥{int(bd*100)}% → 절반', kind='limit', lvl=np.where(ok, pC - (pC - pO) / 2, np.nan), score=pVR, bars=False)
    ok = (pVR >= 2) & (pBody >= 0.05) & (pC >= sh(HH20) * 0.99)
    add(fam='G 기준봉 1/2', name='몸통 ≥5% → 전날 시가', kind='limit', lvl=np.where(ok, pO, np.nan), score=pVR, bars=False)
    # H 강한 날 다음 날 시가 눌림
    for x in (0.01, 0.02, 0.03):
        ok = (pRet >= 0.05) & (pVR >= 2)
        add(fam='H 강세 다음 날 시가 눌림', name=f'시가 −{int(x*100)}%', kind='limit', lvl=np.where(ok, O * (1 - x), np.nan), score=pRet, bars=False)
    # K 지지선 (전일 저가 / 전일 종가 −2%)
    ok = (pC > MA20) & (MA20 > MA60)
    add(fam='K 지지선 지정가', name='전일 저가 · 추세', kind='limit', lvl=np.where(ok, pL, np.nan), score=-pRet, bars=False)
    add(fam='K 지지선 지정가', name='전일 종가 −2% · 추세', kind='limit', lvl=np.where(ok, pC * 0.98, np.nan), score=-pRet, bars=False)
    # ---- 여기부터 장중 봉이 필요한 기법 ----
    if X['nb'] > 1:
        b0H, b0L, b0C = B['H'][:, :, 0], B['L'][:, :, 0], B['C'][:, :, 0]
        # C 시초 범위 돌파 (첫 1시간 고가 돌파)
        for fb in ('아무 봉', '첫 봉 양봉'):
            for gp in ('없음', '갭 ≥1%'):
                ok = np.ones_like(O, bool)
                if fb == '첫 봉 양봉': ok = ok & (b0C > O)
                if gp != '없음': ok = ok & (GAP >= 0.01)
                add(fam='C 시초 범위 돌파', name=f'{fb} · {gp}', kind='stop', lvl=np.where(ok, b0H, np.nan), bmin=1, score=pVR, bars=True)
        # D 갭앤고 (갭 상승 + 첫 봉 확인 → 10시 매수)
        for g in (0.01, 0.02, 0.03):
            for cf in ('첫 봉 양봉', '첫 봉 고가권 마감'):
                c0 = (b0C > O) if cf == '첫 봉 양봉' else (b0C > O) & (b0C >= b0L + 0.7 * (b0H - b0L))
                cond = np.zeros_like(B['C'], bool); cond[:, :, 0] = (GAP >= g) & c0
                add(fam='D 갭앤고', name=f'갭 ≥{int(g*100)}% · {cf}', kind='bar', cond=cond, score=GAP, bars=True)
        # E 갭하락 반등 (갭 하락 후 시가 회복 봉 마감)
        for g in (0.01, 0.02, 0.03):
            for tr in ('없음', '60일선 위'):
                ok = (GAP <= -g) & ((pC > MA60) if tr != '없음' else True)
                cond = ok[:, :, None] & (B['C'] > O[:, :, None]); cond[:, :, 4:] = False
                add(fam='E 갭하락 반등', name=f'갭 ≤−{int(g*100)}% · {tr}', kind='bar', cond=cond, score=-GAP, bars=True)
        # I 장중 모멘텀 (당일 상승 + 고가권 → 11시/13시 매수)
        hi_so_far = np.fmax.accumulate(np.nan_to_num(B['H'], nan=-np.inf), axis=2)
        for bb, lab in ((1, '11시'), (3, '13시')):
            for x in (0.03, 0.05, 0.08):
                cond = np.zeros_like(B['C'], bool)
                cb = B['C'][:, :, bb]; cond[:, :, bb] = (cb / pC - 1 >= x) & (cb >= hi_so_far[:, :, bb] * 0.99) & (cb / pC - 1 < 0.25)
                add(fam='I 장중 모멘텀', name=f'{lab} · 당일 ≥+{int(x*100)}% · 고가권', kind='bar', cond=cond, score=cb / pC, bars=True)
        # J 장중 급락 반등 (시가 대비 −x% 후 반전 양봉)
        lo_so_far = np.fmin.accumulate(np.nan_to_num(B['L'], nan=np.inf), axis=2)
        for x in (0.03, 0.05):
            for tr in ('없음', '20일선 위'):
                ok = ((pC > MA20) if tr != '없음' else np.ones_like(O, bool))
                cond = ok[:, :, None] & (lo_so_far / O[:, :, None] - 1 <= -x) & (B['C'] > B['O'])
                cond[:, :, 0] = False; cond[:, :, 4:] = False
                add(fam='J 장중 급락 반등', name=f'시가 −{int(x*100)}% 후 반전 · {tr}', kind='bar', cond=cond, score=-GAP, bars=True)
    for s in S: s.setdefault('bmin', 0)
    return S


# ---------------------------------------------------------------- 거래 생성
def trades(X, sg, sp=None, tp=None, amb='opt'):
    """신호 하나 + 청산 규칙 → (entry_bar, ret) 둘 다 (T,N). ret NaN = 거래 없음"""
    B, nb = X['B'], X['nb']; T, N = X['O'].shape
    eb = np.full((T, N), -1); e = np.full((T, N), np.nan)
    valid = X['UNIV']
    for b in range(sg['bmin'], nb):
        BO, BH, BL, BC = B['O'][:, :, b], B['H'][:, :, b], B['L'][:, :, b], B['C'][:, :, b]
        ny = (eb < 0) & valid & np.isfinite(BO)
        if sg['kind'] == 'stop':
            lv = sg['lvl']; hit = ny & np.isfinite(lv) & (BH >= lv); px = np.fmax(lv, BO)
        elif sg['kind'] == 'limit':
            lv = sg['lvl']; hit = ny & np.isfinite(lv) & (BL <= lv); px = np.fmin(lv, BO)
        else:
            hit = ny & sg['cond'][:, :, b] & np.isfinite(BC); px = BC
        hit &= px < X['UPLIM'] * 0.995
        eb = np.where(hit, b, eb); e = np.where(hit, px, e)
    has = eb >= 0
    s = e * (1 - sp) if sp else np.full((T, N), -np.inf)
    g = e * (1 + tp) if tp else np.full((T, N), np.inf)
    ex = np.full((T, N), np.nan)
    for b in range(nb):
        BO, BH, BL, BC = B['O'][:, :, b], B['H'][:, :, b], B['L'][:, :, b], B['C'][:, :, b]
        live = has & np.isnan(ex) & np.isfinite(BO)
        at = live & (eb == b); after = live & (eb < b)
        if sg['kind'] != 'bar':   # 진입한 봉 안
            if sg['kind'] == 'stop':
                st = at & ((BC < s) | ((BL <= s) if amb == 'pess' else False))
                tg = at & ~st & (BH >= g) & (True if (amb == 'opt' or nb == 1) else False)
                if nb == 1 and amb == 'pess': tg = at & ~st & (BH >= g) & (BL > s)
            else:                  # 눌림 매수: 저가를 찍은 뒤 → 손절선 아래 저가면 손절
                st = at & (BL <= s); tg = at & ~st & (BC >= g)
            ex = np.where(st, s, ex); ex = np.where(tg, g, ex)
        # 이후 봉
        st_o = after & (BO <= s); ex = np.where(st_o, BO, ex); after &= ~st_o
        st = after & (BL <= s); ex = np.where(st, s, ex); after &= ~st
        tg_o = after & (BO >= g); ex = np.where(tg_o, BO, ex); after &= ~tg_o
        tg = after & (BH >= g); ex = np.where(tg, g, ex)
    ex = np.where(has & np.isnan(ex), X['C'], ex)
    yrs = X['DAYS'].year.to_numpy(); tax = np.array([TAX[y] for y in yrs])[:, None]
    sl = np.where(X['ISKQ'], 0.001, 0.0005)[None, :]
    r = ex * (1 - FEE - sl - tax) / (e * (1 + FEE + sl)) - 1
    r = np.where(has & np.isfinite(r), r, np.nan)
    return eb, r


# ---------------------------------------------------------------- 포트폴리오 (하루 K종목, 먼저 신호 나온 순)
def portfolio(X, eb, r, score, K=3, flt=None, i0=0, i1=None, cap=0.01, seed=1e8):
    i1 = i1 or len(X['DAYS'])
    ok = np.isfinite(r)
    if flt is not None: ok &= flt
    key = np.where(ok, eb * 1e3 - np.clip(np.nan_to_num(score, nan=0), -999, 999), np.inf)[i0:i1]
    idx = np.argsort(key, axis=1, kind='stable')[:, :K]
    rr = np.take_along_axis(r[i0:i1], idx, 1); vv = np.take_along_axis(X['VAL20'][i0:i1], idx, 1)
    has = np.isfinite(np.take_along_axis(key, idx, 1))
    rr = np.where(has, rr, 0.0); vv = np.where(has, np.nan_to_num(vv, nan=0), 0)
    eq = seed; out = np.zeros(i1 - i0)
    for t in range(i1 - i0):
        w = np.minimum(1 / K, cap * vv[t] / eq) if has[t].any() else 0
        d = float(np.sum(w * rr[t])); out[t] = d; eq *= 1 + d
    n = int(has.sum()); rt = rr[has]
    return pd.Series(out, index=X['DAYS'][i0:i1]), n, rt


def stop_at_level(X, sg, s_lvl):
    """손절선을 가격 수준(예: 첫 봉 저가)으로 지정. 반환 ret (T,N)"""
    B, nb = X['B'], X['nb']; T, N = X['O'].shape
    eb = np.full((T, N), -1); e = np.full((T, N), np.nan)
    for b in range(sg['bmin'], nb):
        BO, BH, BL, BC = B['O'][:, :, b], B['H'][:, :, b], B['L'][:, :, b], B['C'][:, :, b]
        ny = (eb < 0) & X['UNIV'] & np.isfinite(BO)
        if sg['kind'] == 'stop': lv = sg['lvl']; hit = ny & np.isfinite(lv) & (BH >= lv); px = np.fmax(lv, BO)
        elif sg['kind'] == 'limit': lv = sg['lvl']; hit = ny & np.isfinite(lv) & (BL <= lv); px = np.fmin(lv, BO)
        else: hit = ny & sg['cond'][:, :, b] & np.isfinite(BC); px = BC
        hit &= px < X['UPLIM'] * 0.995
        eb = np.where(hit, b, eb); e = np.where(hit, px, e)
    has = eb >= 0; s = np.where(s_lvl < e, s_lvl, e * 0.995); ex = np.full((T, N), np.nan)
    for b in range(nb):
        BO, BL, BC = B['O'][:, :, b], B['L'][:, :, b], B['C'][:, :, b]
        live = has & np.isnan(ex) & np.isfinite(BO)
        at = live & (eb == b); after = live & (eb < b)
        if sg['kind'] == 'stop': ex = np.where(at & (BC < s), s, ex)
        so = after & (BO <= s); ex = np.where(so, BO, ex); after &= ~so
        ex = np.where(after & (BL <= s), s, ex)
    ex = np.where(has & np.isnan(ex), X['C'], ex)
    tax = np.array([TAX[y] for y in X['DAYS'].year])[:, None]; sl = np.where(X['ISKQ'], 0.001, 0.0005)[None, :]
    r = ex * (1 - FEE - sl - tax) / (e * (1 + FEE + sl)) - 1
    return np.where(has & np.isfinite(r), r, np.nan)
