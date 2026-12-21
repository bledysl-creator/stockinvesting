"""10년 코스피200 고속 시뮬레이터 (numpy 행렬)
- 날짜×종목 행렬. 유니버스: 매년 첫 거래일 '종가×현재 상장주식수' 상위 200 (생존편향 있음)
- 주문은 전일 정보(+당일 시가)로만 결정, 체결은 당일 OHLC로 판정(손절 우선, 지정가는 목표 미인정)
- 비용: 수수료 0.015%×2 + 슬리피지 0.05%×2 + 연도별 증권거래세(농특세 포함)
- 데이터 오류(일간 ±31% 초과) 구간: 진입 금지, 보유 중이면 전일 종가로 청산
"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 100_000_000
START, END = pd.Timestamp('2016-12-05'), pd.Timestamp(os.environ.get('SIM_END', '2026-12-04'))   # SIM_END: 실전 신호용 (기본값 = 연구 고정 구간)
SPLIT = pd.Timestamp('2022-01-01')   # 앞 5년 / 뒤 5년
FEE, SLIP = 0.00015, 0.0005
SLIPJ = None   # 종목별 슬리피지 배열(설정 시 SLIP 대신 사용)
TAX = {2015: .003, 2016: .003, 2017: .003, 2018: .003, 2019: .0025, 2020: .0025, 2021: .0023, 2022: .0023, 2023: .002, 2024: .0018, 2025: .0015, 2026: .002}

UNI = os.environ.get('SIM_UNI', 'KS')        # KS: 현재 코스피 상위400 / KQ: 현재 코스닥 상위400 / KSX: 코스피 전체+상장폐지 / KQX: 코스닥 상위400+상장폐지
STRICT = os.environ.get('SIM_STRICT', '1' if UNI in ('KSX', 'KQX') else '0') == '1'               # 보수적 체결: 급등락을 실제로 인정, 거래정지 중 보유 지속, 데이터 끝(상폐)=−90%
def _load(pk, mt):
    return pd.read_pickle(os.path.join(HERE, pk)), pd.read_csv(os.path.join(HERE, mt), dtype={'Code': str})
if UNI in ('KS', 'KSX', 'ALL'): px, META = _load('prices10.pkl', 'meta10.csv'); META['Market'] = 'KOSPI'
else: px, META = _load('pricesKQ.pkl', 'metaKQ.csv'); META['Market'] = 'KOSDAQ'
KQI = None
if UNI == 'ALL':   # 코스피 전체 + 코스닥 상위400 + 양 시장 상장폐지
    STRICT = os.environ.get('SIM_STRICT', '1') == '1'
    p2, m2 = _load('pricesKSX.pkl', 'metaKSX.csv'); m2['Market'] = 'KOSPI'
    p3, m3 = _load('pricesKQ.pkl', 'metaKQ.csv'); m3['Market'] = 'KOSDAQ'; KQI = p3.pop('KOSPI')
    p4, m4 = _load('pricesDL.pkl', 'metaDL.csv')
    for pp, mm in ((p2, m2), (p3, m3), (p4, m4)):
        mm = mm[~mm.Code.isin(META.Code) & mm.Code.isin(list(pp))]
        for c in mm.Code: px[c] = pp[c]
        META = pd.concat([META, mm[['Code', 'Name', 'Shares', 'Market']]], ignore_index=True)
if UNI in ('KSX', 'KQX'):
    mk = 'KOSPI' if UNI == 'KSX' else 'KOSDAQ'
    extra = [('pricesKSX.pkl', 'metaKSX.csv')] if UNI == 'KSX' and os.path.exists(os.path.join(HERE, 'pricesKSX.pkl')) else []
    for pk, mt in extra + [('pricesDL.pkl', 'metaDL.csv')]:
        p2, m2 = _load(pk, mt)
        if 'Market' in m2: m2 = m2[m2.Market == mk]
        m2 = m2[~m2.Code.isin(META.Code) & m2.Code.isin(list(p2))]
        for c in m2.Code: px[c] = p2[c]
        m2 = m2.assign(Market=mk); META = pd.concat([META, m2[['Code', 'Name', 'Shares', 'Market']]], ignore_index=True)
# 반대 논리 R1: SIM_ALTSRC=1 이면 네이버 소스(KSX·KQ, NXT 통합 종가) 종목을 야후(KRX 정규장 15:30) 자료로 바꿔 끼운다
if os.environ.get('SIM_ALTSRC') == '1':
    for _pk in ('pricesKSX_yahoo.pkl', 'pricesKQ_yahoo.pkl'):
        if os.path.exists(os.path.join(HERE, _pk)):
            for _c, _d in pd.read_pickle(os.path.join(HERE, _pk)).items():
                if _c in px and px[_c].attrs.get('source') == 'naver' and len(_d) > 200: px[_c] = _d
# F16 A0 보정(연구용, 실전 신호에는 쓰지 않음): SIM_KISOV=1 이면 2026-09-14(애프터마켓 시작) 이후 봉을 KIS 일봉(정규장 15:30 기준)으로 바꾼다.
# 9/14 이전 겹치는 날 종가가 같은(수정주가 기준이 같은) 종목만 바꾸고, 나머지는 KISOV_SKIP 에 남긴다.
KISOV_N, KISOV_SKIP = 0, []
if os.environ.get('SIM_KISOV') == '1':
    _cols = ['Open', 'High', 'Low', 'Close', 'Volume']
    for _c, _k in pd.read_pickle(os.path.join(HERE, 'f16', 'kis_overlay.pkl')).items():
        if _c not in px: continue
        _d = px[_c]; _pre = _k.index[_k.index < '2026-09-14'].intersection(_d.index); _post = _k.index[_k.index >= '2026-09-14']
        if len(_pre) < 5 or (_k.loc[_pre, 'Close'] / _d.loc[_pre, 'Close'] - 1).abs().median() > 1e-6: KISOV_SKIP.append(_c); continue
        _n = _d.reindex(_d.index.union(_post)); _n.loc[_post, _cols] = _k.loc[_post, _cols].to_numpy(dtype=float); _n.attrs = _d.attrs; px[_c] = _n; KISOV_N += 1
# 실전 신호용: 장중 스냅숏(15:15 전후)을 '오늘 봉'으로 붙인다. SIM_LIVEBAR = {'_date': 날짜, 코드: {Open,High,Low,Close,Volume}, '_KOSDAQ': {...}}
if os.environ.get('SIM_LIVEBAR'):
    _lb = pd.read_pickle(os.environ['SIM_LIVEBAR']); _ld = pd.Timestamp(_lb['_date'])
    def _app(df, row):
        if df.index[-1] >= _ld: return df
        out = pd.concat([df, pd.DataFrame([row], index=pd.DatetimeIndex([_ld], name=df.index.name))[df.columns.intersection(list(row))]]); out.attrs = df.attrs; return out
    for _c, _row in _lb.items():
        if _c in px: px[_c] = _app(px[_c], _row)
    if KQI is not None and '_KOSDAQ' in _lb: KQI = _app(KQI, _lb['_KOSDAQ'])
NAMES = dict(zip(META.Code, META.Name)); SHARES = dict(zip(META.Code, META.Shares))
KS = px['KOSPI']   # KQ 계열은 이 키에 코스닥 지수가 들어 있음
DATES = KS.index[(KS.index >= '2015-06-01') & (KS.index <= END)]
CODES = list(META.Code)
T, N = len(DATES), len(CODES)


def mat(col):
    return np.column_stack([px[c][col].reindex(DATES).to_numpy(dtype=float) for c in CODES])


O, H, L, Cl, V = mat('Open'), mat('High'), mat('Low'), mat('Close'), mat('Volume')
# (2026-12-08 수정) 하루짜리 자료 구멍(앞뒤 날은 정상)은 전일 종가로 채우고 거래량 0(거래 불가)으로 둔다.
# 구멍 하나가 200·250일 이평을 200일 넘게 NaN으로 만들던 문제(2025-09-19, 197종목) 해결. SIM_FILLGAP=0이면 예전 방식.
FILLGAP = os.environ.get('SIM_FILLGAP', '1') == '1'
if FILLGAP:
    _pc = np.vstack([np.full(Cl.shape[1], np.nan), Cl[:-1]]); _nc = np.vstack([Cl[1:], np.full(Cl.shape[1], np.nan)])
    GAPFILL = ~np.isfinite(Cl) & np.isfinite(_pc) & np.isfinite(_nc)
    for _a in (O, H, L, Cl): _a[GAPFILL] = _pc[GAPFILL]
    V[GAPFILL] = 0
# 거래 정지/결측 처리
bad_bar = ~np.isfinite(Cl) | (V <= 0) | (O <= 0) | ~np.isfinite(O)
prevC = np.vstack([np.full(N, np.nan), Cl[:-1]])
jump = (np.abs(Cl / prevC - 1) > 0.31) | (np.abs(O / prevC - 1) > 0.31)
BAD = bad_bar if STRICT else (bad_bar | jump)
BAD_NEXT = np.vstack([BAD[1:], np.zeros(N, bool)])
NOLIM = os.environ.get('SIM_NOLIM', '1') == '1'
LIMUP_C = np.nan_to_num(Cl / prevC - 1) >= 0.295
LIMUP_O = np.nan_to_num(O / prevC - 1) >= 0.295
LASTV = np.array([np.where(~bad_bar[:, j])[0].max() if (~bad_bar[:, j]).any() else -1 for j in range(N)])

def sma(x, n):
    df = pd.DataFrame(x); return df.rolling(n, min_periods=n).mean().to_numpy()

def rmax(x, n):
    return pd.DataFrame(x).rolling(n, min_periods=n).max().to_numpy()

def shift(x, k=1):
    out = np.full_like(x, np.nan, dtype=float) if x.dtype != bool else np.zeros_like(x)
    if k > 0: out[k:] = x[:-k]
    else: out[:k] = x[-k:]
    return out

MA = {n: sma(Cl, n) for n in (5, 10, 20, 60, 120)}
VMA20 = sma(V, 20)
HH = {n: rmax(H, n) for n in (20, 60)}
BODY = (Cl - O) / O
RNG = H - L
CLV = np.where(RNG > 0, (Cl - L) / np.where(RNG > 0, RNG, 1), 0.5)
UPW = (H - np.maximum(O, Cl)) / O
GAP = O / prevC - 1
RET = Cl / prevC - 1
DISP20 = Cl / MA[20] - 1

# 유니버스: 매년 첫 거래일 시총 상위 200
UNIV = np.zeros((T, N), bool)
sh = np.array([SHARES[c] for c in CODES], float)
years = DATES.year
ISKQ = (META.Market.to_numpy() == 'KOSDAQ')
for y, grp in [(y, g) for y in range(2016, 2027) for g in ((~ISKQ, ISKQ) if UNI == 'ALL' else (np.ones(N, bool),))]:
    idx = np.where(years == y)[0]
    if not len(idx): continue
    i0 = idx[0]
    cap = Cl[i0] * sh; cap[~grp] = -1
    cap[~np.isfinite(cap)] = -1
    # 상장 후 120일 미만 제외
    hist = np.isfinite(Cl[max(0, i0 - 120):i0 + 1]).sum(0) >= 100
    cap[~hist] = -1
    top = np.argsort(-cap)[:200]
    m = np.zeros(N, bool); m[top] = cap[top] > 0
    UNIV[idx] |= m

kc = KS.Close.reindex(DATES).to_numpy(float)
KMA20, KMA60 = pd.Series(kc).rolling(20).mean().to_numpy(), pd.Series(kc).rolling(60).mean().to_numpy()
MF = {'none': np.ones(T, bool), 'ma20': kc > KMA20, 'ma60': kc > KMA60}
# 필터는 '결정 시점' 기준: 종가 진입 전략은 당일 종가, 시가/장중 진입은 전일 종가 사용
MF_PREV = {k: np.r_[True, v[:-1]] for k, v in MF.items()}

S0 = int(np.searchsorted(DATES, START)); TAXV = np.array([TAX[y] for y in years])


def run(spec, K=5, mf='none', start=None, end=None, record=False, order_override=None, pause_dd=None, pause_days=10, max_part=None, sizer=None, size_cap=2.0, group=None, max_per_group=None,
        mloss=None, lossk=None, risk=None, lot=False, drop=None):
    """(새 학습 추가) lot: 정수 주식만 매수(소액 시드 현실화) / drop: bool[T,N] 체결 실패로 간주해 건너뛸 신호"""
    """(책 2차 추가, 기본값 None = 기존과 동일)
    mloss: 월 손실 한도(엘더 6% 규칙) — 이번 달 시작 대비 평가자산이 −mloss 이하면 그 달 신규 진입 중단
    lossk: (n, m) 연속 n번 손실이면 다음 진입 비중 ×m (미너비니 점진 노출), 이익 나면 원복
    risk: 거래당 위험 비율(타프·엘더·터틀) — 비중 = min(eq/K, eq·risk / 손절폭)
    spec['be']: 종가가 진입가 + be×(진입가−최초손절) 이상이면 손절을 본전으로 (미너비니)
    spec['oneil8']: 진입 15일 안에 +20% 도달 시 목표가 해제하고 최소 40일 보유 (오닐 8주 규칙)"""
    """spec: dict(order, score, kind, lvl, stop, tgt, hold, maxd, exit_ma)
    kind: open|stop|limit|close ; hold: 'day'|'next_open'|'next_close'|'nd'(maxd일 보유 후 종가)|'ma'(exit_ma 종가 이탈, maxd 한도)"""
    s = S0 if start is None else int(np.searchsorted(DATES, start))
    e = T - 1 if end is None else int(np.searchsorted(DATES, end, side='right')) - 1
    order = spec['order'] if order_override is None else order_override
    kind = spec['kind']; hold = spec['hold']
    order = order & UNIV & ~BAD
    if NOLIM:   # 상한가에서는 매수 체결 불가로 간주 (종가 진입: 종가 상한가 / 시가 진입: 시가 상한가)
        if kind == 'close': order = order & ~LIMUP_C
        elif kind == 'open': order = order & ~LIMUP_O
    if (kind == 'close' or hold != 'day') and not STRICT:   # STRICT: 다음 날 거래정지 여부는 미리 알 수 없음
        order = order & ~BAD_NEXT
    fm = mf if isinstance(mf, np.ndarray) else (MF if kind == 'close' else MF_PREV)[mf]
    if fm.ndim == 2: order = order & fm; fm = fm.any(1)   # 종목별(시장별) 필터
    peak = float(SEED); pause_until = -1
    score = np.nan_to_num(spec['score'], nan=-1e9)
    lvl, stop, tgt = spec.get('lvl'), spec.get('stop'), spec.get('tgt')
    maxd = spec.get('maxd', 1); exit_ma = spec.get('exit_ma')
    eq = float(SEED); pos = []; trades = []; curve = np.empty(e - s + 1); expo = np.zeros(e - s + 1)
    be = spec.get('be'); oneil8 = spec.get('oneil8', False)
    mstart = eq; mcur = DATES[s].month; mblock = False; nloss = 0
    for t in range(s, e + 1):
        # 1) 보유 청산
        keep = []
        for p in pos:
            j = p['j']; px_exit = None
            if BAD[t, j]:
                if STRICT:
                    if t > LASTV[j]: px_exit = p['last'] * 0.1      # 상장폐지: 남은 가격 없음 → −90%
                    else: keep.append(p); continue                  # 거래정지: 재개될 때까지 보유
                else: px_exit = Cl[t - 1, j]
            elif hold == 'next_open':
                px_exit = O[t, j]
            elif hold == 'nx':   # 다음 날 청산 변형: xmode/xp
                xm, xp = spec['xmode'], spec['xp']; g = O[t, j] / p['e'] - 1
                if xm == 'gapup_hold': px_exit = Cl[t, j] if g >= xp else O[t, j]          # 갭상승 크면 종가까지
                elif xm == 'gapdn_hold': px_exit = Cl[t, j] if g <= -xp else O[t, j]       # 갭하락 크면 종가까지
                elif xm == 'tgt': lv = O[t, j] * (1 + xp); px_exit = lv if H[t, j] >= lv else Cl[t, j]   # 시가 위 지정가, 못 닿으면 종가
                elif xm == 'stop': lv = O[t, j] * (1 - xp); px_exit = lv if L[t, j] <= lv else Cl[t, j]  # 시가 아래 손절, 아니면 종가
                elif xm == 'half': px_exit = (O[t, j] + Cl[t, j]) / 2                      # 절반 시가 · 절반 종가
                elif xm == 'gapup_tgt':   # 갭상승이면 시가 매도, 아니면 시가+xp 지정가 / 종가
                    lv = O[t, j] * (1 + xp); px_exit = O[t, j] if g > 0 else (lv if H[t, j] >= lv else Cl[t, j])
            else:
                if p['stop'] is not None and L[t, j] <= p['stop']:
                    px_exit = min(p['stop'], O[t, j])
                elif p['tgt'] is not None and H[t, j] >= p['tgt'] and not (oneil8 and t - p['t0'] <= 15):
                    px_exit = max(p['tgt'], O[t, j])
                elif hold == 'next_close' or ((t - p['t0']) >= p['maxd'] or (exit_ma is not None and Cl[t, j] < exit_ma[t, j])) and t >= p.get('minhold', 0):
                    px_exit = Cl[t, j]
            if px_exit is None:
                keep.append(p); continue
            sl = SLIP if SLIPJ is None else SLIPJ[j]
            r = px_exit * (1 - FEE - sl - TAXV[t]) / (p['e'] * (1 + FEE + sl)) - 1
            eq += p['size'] * r
            trades.append((p['t0'], t, j, r, p['size'] * r, p['e'], px_exit))
            nloss = nloss + 1 if r < 0 else 0
        pos = keep
        # 2) 신규
        if pause_dd is not None:
            peak = max(peak, eq)
            if eq / peak - 1 < -pause_dd and t > pause_until: pause_until = t + pause_days; peak = eq
        if DATES[t].month != mcur:
            mcur = DATES[t].month; mblock = False
            mstart = eq + sum(p['size'] * (p.get('last', p['e']) / p['e'] - 1) for p in pos)
        if mloss is not None and not mblock:
            mtm0 = eq + sum(p['size'] * (p.get('last', p['e']) / p['e'] - 1) for p in pos)
            if mtm0 / mstart - 1 <= -mloss: mblock = True
        slots = K - len(pos)
        if slots > 0 and fm[t] and t > pause_until and not mblock:
            cand = np.where(order[t])[0]
            if len(cand):
                held = {p['j'] for p in pos}
                cand = [j for j in cand[np.argsort(-score[t, cand])] if j not in held]
                if max_per_group is not None:
                    cnt = {}; keep_ = []
                    for j in cand:
                        gk = group[j]
                        if cnt.get(gk, 0) < max_per_group: keep_.append(j); cnt[gk] = cnt.get(gk, 0) + 1
                    cand = keep_
                cand = cand[:slots]
                size = eq / K
                mult = {j: (min(size_cap, max(0.0, sizer[t, j])) if np.isfinite(sizer[t, j]) else 1.0) for j in cand} if sizer is not None else {j: 1.0 for j in cand}
                tot = sum(mult.values()) * size
                if tot > eq * slots / K: mult = {j: m * eq * slots / K / tot for j, m in mult.items()}
                for j in cand:
                    o_, h_, l_, c_ = O[t, j], H[t, j], L[t, j], Cl[t, j]
                    if kind == 'open': en = o_
                    elif kind == 'stop':
                        if h_ < lvl[t, j]: continue
                        en = max(o_, lvl[t, j])
                    elif kind == 'limit':
                        if l_ > lvl[t, j]: continue
                        en = min(o_, lvl[t, j])
                    else: en = c_
                    st = None if stop is None or not np.isfinite(stop[t, j]) else stop[t, j]
                    tg = None if tgt is None or not np.isfinite(tgt[t, j]) else tgt[t, j]
                    if st is not None and st >= en: continue
                    x = None
                    if kind != 'close':
                        if st is not None and l_ <= st:
                            x = min(st, o_) if kind == 'open' else st
                        elif hold == 'day':
                            x = tg if (tg is not None and kind != 'limit' and h_ >= tg) else c_
                    size = eq / K * mult[j]
                    if risk is not None and st is not None:
                        size = min(size, eq * risk / max(1 - st / en, 0.005))
                    if lossk is not None and nloss >= lossk[0]:
                        size *= lossk[1]
                    if max_part is not None:
                        size = min(size, max_part * Cl[t, j] * V[t, j])   # 유동성 한도: 당일 거래대금의 일정 비율
                    if drop is not None and drop[t, j]: continue
                    if lot:
                        size = np.floor(size / (en * (1 + FEE + 0.002))) * en
                        if size <= 0: continue
                    if x is not None:
                        sl = SLIP if SLIPJ is None else SLIPJ[j]
                        r = x * (1 - FEE - sl - TAXV[t]) / (en * (1 + FEE + sl)) - 1
                        eq += size * r; trades.append((t, t, j, r, size * r, en, x)); continue
                    pos.append(dict(j=j, t0=t, e=en, size=size, stop=st, tgt=tg, maxd=maxd, st0=st))
        for p in pos:
            if np.isfinite(Cl[t, p['j']]): p['last'] = Cl[t, p['j']]
            if be is not None and p.get('st0') is not None and np.isfinite(Cl[t, p['j']]) and Cl[t, p['j']] >= p['e'] + be * (p['e'] - p['st0']):
                p['stop'] = max(p['stop'] or 0, p['e'] * 1.003)
            if oneil8 and not p.get('o8') and t - p['t0'] <= 15 and np.isfinite(H[t, p['j']]) and H[t, p['j']] >= p['e'] * 1.2:
                p['o8'] = True; p['tgt'] = None; p['minhold'] = p['t0'] + 40
        mtm = eq + sum(p['size'] * (p.get('last', p['e']) / p['e'] - 1) for p in pos)
        curve[t - s] = mtm; expo[t - s] = sum(p['size'] * (p.get('last', p['e']) / p['e']) for p in pos) / mtm if mtm > 0 else 0
    out = report(curve, trades, s, e, record)
    if record:
        out['expo'] = pd.Series(expo, index=DATES[s:e + 1])
        out['open_pos'] = [dict(code=CODES[p['j']], j=p['j'], t0=DATES[p['t0']], e=p['e'], stop=p['stop'], size=p['size'], days=e - p['t0']) for p in pos]
        out['eq_end'] = eq
    return out


def report(curve, trades, s, e, record):
    c = np.r_[SEED, curve]
    dd = (c / np.maximum.accumulate(c) - 1).min() * 100
    tr = np.array([x[3] for x in trades]) if trades else np.zeros(0)
    yrs = (e - s + 1) / 245
    out = dict(ret=round((c[-1] / SEED - 1) * 100, 1), cagr=round(((c[-1] / SEED) ** (1 / yrs) - 1) * 100, 2), mdd=round(dd, 1),
               n=len(tr), win=round((tr > 0).mean() * 100, 1) if len(tr) else 0, avg=round(tr.mean() * 100, 3) if len(tr) else 0,
               pf=round(tr[tr > 0].sum() / -tr[tr < 0].sum(), 2) if (tr < 0).any() else np.nan, final=int(c[-1]))
    # 연도별 수익률
    d = DATES[s:e + 1]; ser = pd.Series(curve, index=d)
    yr = ser.groupby(d.year).last(); prev = np.r_[SEED, yr.values[:-1]]
    out['yearly'] = dict(zip(yr.index.astype(int), np.round((yr.values / prev - 1) * 100, 1)))
    we = ser.groupby(d.to_period('W-FRI')).last(); out['weekly'] = pd.Series(np.r_[we.values[0] / SEED, we.values[1:] / we.values[:-1]] - 1, index=we.index.astype(str))
    me = ser.groupby(d.to_period('M')).last(); out['monthly'] = pd.Series(np.r_[me.values[0] / SEED, me.values[1:] / me.values[:-1]] - 1, index=me.index.astype(str))
    pre = ser[ser.index < SPLIT]
    if len(pre) and len(pre) < len(ser):
        v0 = pre.iloc[-1]; ny1 = len(pre) / 245; ny2 = (len(ser) - len(pre)) / 245
        out['IS'] = round(((v0 / SEED) ** (1 / ny1) - 1) * 100, 2); out['OOS'] = round(((ser.iloc[-1] / v0) ** (1 / ny2) - 1) * 100, 2)
    t0 = np.array([x[0] for x in trades]) if trades else np.zeros(0, int); si = np.searchsorted(DATES, SPLIT)
    out['avgIS'] = round(tr[t0 < si].mean() * 100, 3) if (t0 < si).any() else np.nan
    out['avgOOS'] = round(tr[t0 >= si].mean() * 100, 3) if (t0 >= si).any() else np.nan
    if record:
        out['curve'] = ser; out['trades'] = pd.DataFrame(trades, columns=['t0', 't1', 'j', 'ret', 'pnl', 'entry', 'exit'])
    return out


# ---- 시장 상태 지표 ----
BREADTH = np.nanmean(np.where(UNIV, (Cl > MA[20]).astype(float), np.nan), axis=1)
_kr = pd.Series(kc).pct_change()
KVOL20 = _kr.rolling(20).std().to_numpy()
KVOL_MED = pd.Series(KVOL20).expanding(250).median().to_numpy()
KMOM20 = kc / np.r_[np.full(20, np.nan), kc[:-20]] - 1
KMA = {n: pd.Series(kc).rolling(n).mean().to_numpy() for n in (5, 10, 20, 60, 120)}
GAPDAYS = np.r_[(DATES[1:] - DATES[:-1]).days, 1]   # 다음 거래일까지 달력일수 (≥3: 주말/연휴 보유)

if KQI is not None:
    kq = KQI.Close.reindex(DATES).ffill().to_numpy(float)
    KQMA = {n: pd.Series(kq).rolling(n).mean().to_numpy() for n in (20, 60)}
