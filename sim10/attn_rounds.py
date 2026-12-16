"""관심도(위키백과 · 구글 트렌드) 학습 — 앞뒤 관계 사건 연구 + 매매 시뮬레이션 + 기존 전략 과열 필터 + 플라시보·견고성
선택은 앞 5년(2017~21)만, 뒤 5년은 확인. 진입은 관심 자료 확정 이후 첫 거래일 시가."""
import time
from attnlib import *
OUT = 'attn_rounds.pkl'; RES = []; t0 = time.time()
IS_END = int(np.searchsorted(DATES, engine10.SPLIT))
exec(open(os.path.join(engine10.HERE, 'fin_rounds.py'), encoding='utf-8').read().split('def tstats')[1].split('STRAT = {}')[0].join(['def tstats', '']))
STRAT = {}
STRAT['v5'] = base('v5')
_sv, _k, _ = base('VCP'); STRAT['VCP-WF2'] = (dict(_sv, order=_sv['order'] & FILT['매출 증가'] & FILT['영업흑자 (누적)']), 10, MK['와인스타인: 지수 30주선 위·상승'])
_s1, _k1, _f1 = base('S1'); STRAT['S1-F20'] = (dict(_s1, order=_s1['order'] & FILT['영업이익 +20% (오닐 C)']), _k1, _f1)
VS = np.nan_to_num(P(vx), nan=0); NOF = np.ones(T, bool)
R5p = Cl / shift(Cl, 5) - 1                                     # 사전 5일 수익 (그날 종가까지)

SRC = {}
(WS, WE), nW = load_wiki('ko', 20); SRC['위키(국문)'] = (WS, WE); print('wiki ko', nW, flush=True)
(ES_, EE), nE = load_wiki('en', 20); SRC['위키(영문)'] = (ES_, EE); print('wiki en', nE, flush=True)
GS, GE, THEME = gt_arrays(); SRC['구글 트렌드'] = (GS, GE); print('gt companies', int(np.isfinite(GS).any(0).sum()), 'themes', len(THEME), flush=True)

# ---------- 0. 앞뒤 관계 (설명용) ----------
LL = []
for sn, (AS, AE) in SRC.items():
    for k in (2, 3, 5):
        t, j = spikes(AS, np.log(k))
        if len(t) < 30: continue
        # 진입일: 진입 배열에서 같은 사건의 진입 거래일 = 사건일 + (위키 2일 / 구글 1일) 이후 첫 거래일 → 근사: t + 1 (위키는 t + 2)
        te = np.minimum(t + (2 if '위키' in sn else 1), T - 1)
        d = lead_lag(t, j, te)
        isv = d.t < IS_END
        for part, m in (('전체', np.ones(len(d), bool)), ('앞', isv.values), ('뒤', ~isv.values)):
            x = d[m]
            if len(x) < 20: continue
            moved = (x['사전 5일'] + x['당일']).abs() > 0.05
            LL.append(dict(src=sn, thr=f'{k}배', part=part, n=len(x), **{c: round(x[c].mean() * 100, 2) for c in ['전전날', '전날', '당일', '사전 5일', '+1일', '+5일', '+20일']},
                           **{c + ' t': round(x[c].mean() / (x[c].std() / np.sqrt(len(x)) + 1e-12), 1) for c in ['+1일', '+5일', '+20일']},
                           price_first=round(moved.mean() * 100, 0), up_day0=round((x['당일'] > 0).mean() * 100, 0), vol=round(x['거래량 배수(당일)'].median(), 2)))
# 상관: ASVI(t) vs 초과수익(t+k), k = −5..+5
AR = (Cl / P(Cl) - 1) - (KIDX / P(KIDX) - 1)
XC = []
for sn, (AS, AE) in SRC.items():
    for k in range(-5, 6):
        a = AS[S0 + 10:T - 10]; r = (AR if k == 0 else shift(AR, -k))[S0 + 10:T - 10]; m = np.isfinite(a) & np.isfinite(r) & UNIV[S0 + 10:T - 10]
        if m.sum() < 1000: continue
        az = (a - np.nanmean(np.where(m, a, np.nan), 0)); XC.append(dict(src=sn, k=k, corr=round(np.corrcoef(az[m], r[m])[0, 1], 4), n=int(m.sum())))
pd.to_pickle({'ll': pd.DataFrame(LL), 'xc': pd.DataFrame(XC)}, 'attn_leadlag.pkl')
print(pd.DataFrame(LL)[lambda x: x.part == '전체'].to_string(index=False), flush=True)
print(pd.DataFrame(XC).pivot(index='k', columns='src', values='corr').to_string(), flush=True)

def ev_run(mask, h, K=10, part='', name='', fn='', cost=1.0, lag=0):
    m = mask if lag == 0 else shift(mask, lag).astype(bool)
    sp = dict(order=m, score=VS, kind='open', hold='nd', maxd=h)
    if cost != 1.0: engine10.SLIPJ = BASE_SLIP * cost
    try: r = go(sp, K, NOF, record=True)
    finally: engine10.SLIPJ = BASE_SLIP
    return rec(part, name, fn, r, sp, h=h, K=K)

# 진입 배열(AE)은 '그 거래일 시가에 이미 알고 있는' 관심도. 조건은 전일 종가까지의 정보(P)로만.
COND = {'조건 없음': None, '아직 안 오름 (사전 5일 < +3%)': P(np.nan_to_num(R5p, nan=9) < 0.03),
        '이미 오름 (사전 5일 > +10%)': P(np.nan_to_num(R5p) > 0.10), '거래량 증가 (전일 1.5배+)': P(np.nan_to_num(vx) >= 1.5)}
def first_spike(AE, thr, quiet=10):
    hit = np.nan_to_num(AE, nan=-9) >= thr
    prev = pd.DataFrame(hit.astype(float)).shift(1).rolling(quiet, min_periods=1).max().to_numpy() > 0
    return hit & ~prev

# ---------- A. 관심 급증 매매 (원천 × 배수 × 조건 × 보유) ----------
for sn, (AS, AE) in SRC.items():
    for k in (2, 3, 5):
        base_m = first_spike(AE, np.log(k))
        for cn, c in COND.items():
            m = base_m if c is None else base_m & c
            for h in ((1, 3, 5, 10, 20) if sn != '위키(영문)' else (1, 5, 20)):
                ev_run(m, h, K=10 if sn == '위키(국문)' else 5, part='A', name=sn, fn=f'{k}배 · {cn} · {h}일')
pd.to_pickle(pd.DataFrame(RES), OUT)

# ---------- B. 기술·테마 키워드 → 관련 종목 (대장 · 후발) ----------
for k in (2, 3, 5):
    tv = theme_events(THEME, np.log(k))
    if len(tv) < 10: continue
    tvv = tv.copy(); tvv['r5'] = R5p[tvv.tday, tvv.j]
    g = tvv.groupby(['kw', 'tday']); tvv['rk'] = g.r5.rank(ascending=True)
    sub = {'전 종목': tvv, '후발 (사전 5일 수익 하위)': tvv[tvv.rk <= g.r5.transform('count') / 2], '대장 (사전 5일 수익 1위)': tvv[g.r5.rank(ascending=False) == 1]}
    for sn2, ev in sub.items():
        ev = ev[np.isfinite(ev.r5)]
        for h in (1, 3, 5, 10, 20):
            ev_run(mask_of(ev, 1), h, K=5, part='B', name='테마 키워드', fn=f'{k}배 · {sn2} · {h}일')
pd.to_pickle(pd.DataFrame(RES), OUT)

# ---------- C. 기존 전략 + 관심 과열 필터 ----------
def recent_hit(AE, thr, d):  # 종가 진입 전략: 그날까지 확정된 관심 급증이 최근 d거래일 안에 있었나 (진입 배열 기준 행 = 이미 아는 날)
    hit = (np.nan_to_num(AE, nan=-9) >= thr).astype(float)
    return pd.DataFrame(hit).rolling(d, min_periods=1).max().to_numpy() > 0
for sname, (sp0, K, f) in STRAT.items():
    rec('C', sname, '기준', go(sp0, K, f, record=True), sp0)
    for sn in ('위키(국문)', '구글 트렌드'):
        AE = SRC[sn][1]
        for k in (3, 5):
            for d in (1, 3, 5):
                sp = dict(sp0); sp['order'] = sp['order'] & ~recent_hit(AE, np.log(k), d); rec('C', sname, f'제외 {sn} {k}배 최근 {d}일', go(sp, K, f, record=True), sp)
        for k in (2,):
            for d in (5, 20):
                sp = dict(sp0); sp['order'] = sp['order'] & recent_hit(AE, np.log(k), d); rec('C', sname, f'필요 {sn} {k}배 최근 {d}일', go(sp, K, f, record=True), sp)
pd.to_pickle(pd.DataFrame(RES), OUT)

# ---------- D. 앞 기간 상위 → 플라시보 · 견고성 · 시장 분리 ----------
R = pd.DataFrame(RES); cand = R[R.part.isin(['A', 'B']) & (R.n_IS >= 30)].sort_values('IS', ascending=False).drop_duplicates(['strat', 'filt']).head(10)
pd.to_pickle(cand, 'attn_top.pkl'); print(cand[['part', 'strat', 'filt', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'q']].to_string(index=False), flush=True)
def rebuild(row):
    k, cn, h = row.filt.split(' · '); k = np.log(int(k[:-1])); h = int(h[:-1])
    if row.part == 'A':
        m = first_spike(SRC[row.strat][1], k); c = COND[cn]; m = m if c is None else m & c
    else:
        tv = theme_events(THEME, k); tv['r5'] = R5p[tv.tday, tv.j]; g = tv.groupby(['kw', 'tday']); tv['rk'] = g.r5.rank()
        ev = {'전 종목': tv, '후발 (사전 5일 수익 하위)': tv[tv.rk <= g.r5.transform('count') / 2], '대장 (사전 5일 수익 1위)': tv[g.r5.rank(ascending=False) == 1]}[cn]
        m = mask_of(ev[np.isfinite(ev.r5)], 1)
    return m, h, int(row.K)
for _, row in cand.iterrows():
    m, h, K = rebuild(row); tag = f'{row.strat} | {row.filt}'
    cnt = m.sum(0)                          # 종목별 건수 유지, 날짜만 무작위
    for sd in range(8):
        rng = np.random.default_rng(5000 + sd); fm = np.zeros_like(m)
        for j in np.where(cnt > 0)[0]:
            ok = np.where(UNIV[S0:, j])[0] + S0
            if len(ok): fm[rng.choice(ok, min(cnt[j], len(ok)), replace=False), j] = True
        ev_run(fm, h, K=K, part='D', name=tag, fn=f'플라시보 {sd}')
    ev_run(m, h, K=K, part='D', name=tag, fn='하루 더 늦게', lag=1)
    ev_run(m, h, K=K, part='D', name=tag, fn='비용 2배', cost=2.0)
    for hh in sorted({max(1, h // 2), h * 2}): ev_run(m, hh, K=K, part='D', name=tag, fn=f'보유 {hh}일')
    for mk, msk in (('코스피만', ~ISKQ), ('코스닥만', ISKQ)): ev_run(m & msk[None, :], h, K=K, part='D', name=tag, fn=mk)
pd.to_pickle(pd.DataFrame(RES), OUT)
print('done', len(RES), round(time.time() - t0), flush=True)
