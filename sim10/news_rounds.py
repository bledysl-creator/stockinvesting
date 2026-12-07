"""뉴스·공시 학습 약 500회 — 사건 연구 + 사건 매매 + 차트 확인 + 기존 전략 필터 + 실적(PEAD) + 영문 뉴스 + 플라시보·견고성
진입: 공시일 다음 거래일 시가(kind='open'). 점수·시장 필터는 전일 값만 사용. 선택은 앞 5년(2017~21)만."""
import time, sys
from news_en_lib import *
OUT = 'news_rounds.pkl'; RES = []; t0 = time.time()
IS_END = int(np.searchsorted(DATES, engine10.SPLIT))
exec(open(os.path.join(engine10.HERE, 'fin_rounds.py'), encoding='utf-8').read().split('def tstats')[1].split('STRAT = {}')[0].join(['def tstats', '']))
STRAT = {}
STRAT['v5'] = base('v5')
_sv, _k, _ = base('VCP'); STRAT['VCP-WF2'] = (dict(_sv, order=_sv['order'] & FILT['매출 증가'] & FILT['영업흑자 (누적)']), 10, MK['와인스타인: 지수 30주선 위·상승'])
_s1, _k1, _f1 = base('S1'); STRAT['S1-F20'] = (dict(_s1, order=_s1['order'] & FILT['영업이익 +20% (오닐 C)']), _k1, _f1)

VS = np.nan_to_num(P(vx), nan=0)                # 전일 거래량 배수 (시가 진입용 점수)
FX = P(F_IDX).astype(bool)                      # 전일 기준 하락장 필터
NOF = np.ones(T, bool)
EV = load_events(); EVU = EV[EV.inU].copy()
AR0 = np.full((T, N), np.nan)
_r0 = (Cl / P(Cl) - 1) - (KIDX / P(KIDX) - 1); AR0 = _r0
print('events', len(EV), 'in univ', len(EVU), EVU.etype.value_counts().to_dict(), flush=True)

def ev_run(ev, h, K=10, filt=NOF, cond=None, lag=1, part='', name='', cost=1.0, **kw):
    m = mask_of(ev, lag)
    if cond is not None: m &= cond
    sp = dict(order=m, score=VS, kind='open', hold='nd', maxd=h)
    if cost != 1.0: engine10.SLIPJ = BASE_SLIP * cost
    try: r = go(sp, K, filt, record=True)
    finally: engine10.SLIPJ = BASE_SLIP
    return rec(part, name, kw.pop('filt_name', f'{h}일 보유 · K{K}' + (' · 시장필터' if filt is not NOF else '')), r, sp, h=h, K=K, **kw)

# ---------- 0. 사건 연구 (표, 매매 아님) ----------
ES = []
for et, g in EVU.groupby('etype'):
    if len(g) < 30: continue
    for mk, gm in (('전체', g), ('코스피', g[~ISKQ[g.j]]), ('코스닥', g[ISKQ[g.j]])):
        if len(gm) >= 30: ES.append(summarize(gm, et).assign(시장=mk))
ES = pd.concat(ES, ignore_index=True); pd.to_pickle(ES, 'news_eventstudy.pkl')
print(ES[(ES.구분 == '전체') & (ES.시장 == '전체')][['유형', 'n', '사전 20일', '반응 0일', '+1일', '+5일', '+20일', '+60일', '+20일 t']].sort_values('+20일').to_string(index=False), flush=True)

# ---------- NA. 사건 단독 매매 ----------
TYPES = [t for t, c in EVU.etype.value_counts().items() if c >= 100]
for et in TYPES:
    for h in (1, 5, 20, 60):
        for fl in (NOF, FX):
            ev_run(EVU[EVU.etype == et], h, filt=fl, part='NA', name=et)

# ---------- NB. 사건 + 차트 확인 ----------
COND = {'반응 0일 > +3%': P(np.nan_to_num(AR0) > 0.03), '반응 0일 < −3%': P(np.nan_to_num(AR0) < -0.03),
        '20일선 위': P(Cl > MA[20]), '추세 템플릿': P(TT), '20일 신고가 근처(5% 이내)': P(Cl >= 0.95 * HH[20])}
NB_T = [t for t in ['공급계약', '자사주 매입', '자사주 소각', '무상증자', '배당', '잠정 실적', '시설투자', '밸류업 계획', '타법인 지분 취득',
                    '유상증자', '전환사채', '풍문 해명', '조회공시 요구', '최대주주 변경', '손익구조 변경'] if t in TYPES]
for et in NB_T:
    g = EVU[EVU.etype == et]
    for cn, c in COND.items():
        for h in (5, 20):
            ev_run(g, h, cond=c, part='NB', name=et, filt_name=f'{cn} · {h}일')
    # 사건 후 10일 안에 v5식 강한 돌파 → 종가 진입
    for h in (5, 20):
        sp = dict(order=SIGB & recent(g, 10), score=SC, kind='close', hold='nd', maxd=h)
        rec('NB', et, f'사건 후 10일 내 강한 돌파 · {h}일', go(sp, 10, NOF, record=True), sp, h=h, K=10)

# ---------- NC. 기존 전략에 뉴스 필터 ----------
GRP = {'희석(유상증자·CB·BW·EB)': ['유상증자', '전환사채', '신주인수권부사채', '교환사채'],
       '사고(횡령·감자·불성실·조회·소송·최대주주)': ['횡령·배임', '감자', '불성실공시', '조회공시 요구', '소송', '최대주주 변경'],
       '호재(공급계약·자사주·소각·무상·밸류업)': ['공급계약', '자사주 매입', '자사주 소각', '무상증자', '밸류업 계획']}
GM = {k: EV[EV.etype.isin(v)] for k, v in GRP.items()}
for sn, (sp0, K, f) in STRAT.items():
    r = go(sp0, K, f, record=True); rec('NC', sn, '기준', r, sp0)
    variants = [(f'제외 {k} {d}일', ~recent(GM[k], d)) for k in list(GRP)[:2] for d in (20, 60, 120)]
    variants += [(f'제외 희석+사고 60일', ~recent(GM[list(GRP)[0]], 60) & ~recent(GM[list(GRP)[1]], 60))]
    variants += [(f'필요 호재 {d}일', recent(GM[list(GRP)[2]], d)) for d in (5, 20, 60)]
    variants += [(f'필요 아무 공시 {d}일', recent(EV, d)) for d in (5, 20)]
    for vn, m in variants:
        sp = dict(sp0); sp['order'] = sp['order'] & m; rec('NC', sn, vn, go(sp, K, f, record=True), sp)

# ---------- ND. 실적 발표 후 표류 (PEAD) ----------
ER = EVU[EVU.etype == '잠정 실적'].copy()
FRc = FR.copy(); FRc['og'] = np.where(np.abs(FRc.op_p) > 0, (FRc.op_c - FRc.op_p) / np.abs(FRc.op_p), np.nan)
FRc['turn'] = (FRc.op_p <= 0) & (FRc.op_c > 0); FRc['j'] = FRc.code.map({c: j for j, c in enumerate(CODES)})
FRc = FRc.dropna(subset=['j']); FRc['j'] = FRc.j.astype(int)
ER['d'] = pd.to_datetime(DATES[ER.te.to_numpy()]).astype('datetime64[ns]'); FRc['pend'] = FRc.pend.astype('datetime64[ns]')
m = pd.merge_asof(ER.sort_values('d'), FRc.sort_values('pend')[['pend', 'j', 'og', 'turn']].rename(columns={'pend': 'd'}),
                  on='d', by='j', direction='backward', tolerance=pd.Timedelta(days=80))
ER = m.dropna(subset=['og']); print('PEAD events', len(ER), flush=True)
PG = {'영업이익 +30% 이상': ER[ER.og > 0.3], '영업이익 증가': ER[ER.og > 0], '영업이익 감소': ER[ER.og < 0], '흑자 전환': ER[ER.turn == True]}
for pn, g in PG.items():
    ES = pd.concat([ES, summarize(g, 'PEAD ' + pn).assign(시장='전체')], ignore_index=True)
    for cn, c in (('조건 없음', None), ('반응 0일 > 0', P(np.nan_to_num(AR0) > 0))):
        for h in (5, 20, 60):
            ev_run(g, h, cond=c, part='ND', name='PEAD ' + pn, filt_name=f'{cn} · {h}일')
pd.to_pickle(ES, 'news_eventstudy.pkl')

# ---------- NE. 영문 뉴스 (대형주 30) ----------
try:
    EN = load_en(); DY = daily(EN); print('EN articles', len(EN), 'days', len(DY), flush=True)
    SIG = {'관심 급증(3배)': DY[DY.spike >= 3], '관심 급증 + 긍정': DY[(DY.spike >= 3) & (DY.net > 0)], '관심 급증 + 부정': DY[(DY.spike >= 3) & (DY.net < 0)],
           '긍정 2건 이상': DY[DY.net >= 2], '부정 2건 이상': DY[DY.net <= -2], '긍정 기사 있음': DY[DY.net > 0]}
    for sn, g in SIG.items():
        g = g[UNIV[g.te.astype(int), g.j.astype(int)]].assign(te=lambda x: x.te.astype(int), j=lambda x: x.j.astype(int))
        if len(g) < 20: continue
        ES = pd.concat([ES, summarize(g, '영문 ' + sn).assign(시장='대형주30')], ignore_index=True)
        for h in (1, 5, 20): ev_run(g, h, K=5, part='NE', name='영문 ' + sn)
        ev_run(g, 5, K=5, cond=COND['20일선 위'], part='NE', name='영문 ' + sn, filt_name='20일선 위 · 5일')
    pd.to_pickle(ES, 'news_eventstudy.pkl'); pd.to_pickle(EN, 'news_en_scored.pkl')
except Exception as e:
    print('EN skip', e, flush=True)
pd.to_pickle(pd.DataFrame(RES), OUT)

# ---------- 앞 기간 상위 선택 → NF 플라시보 · NG 견고성 · NH 시장 분리 ----------
R = pd.DataFrame(RES); cand = R[R.part.isin(['NA', 'NB', 'ND', 'NE']) & (R.n_IS >= 40)].sort_values('IS', ascending=False)
TOP = cand.drop_duplicates(['strat']).head(8)
print(TOP[['part', 'strat', 'filt', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'q']].to_string(index=False), flush=True)
pd.to_pickle(TOP, 'news_top.pkl')
def rebuild(row):
    """앞 기간 상위 결과 → (사건표, 조건, 보유일, K, 필터)"""
    nm, fn = row.strat, row.filt; h = int(row.h); K = int(row.K)
    if row.part == 'NA': g = EVU[EVU.etype == nm]; c = None
    elif row.part == 'NB': g = EVU[EVU.etype == nm]; c = COND.get(fn.split(' · ')[0])
    elif row.part == 'ND': g = PG[nm.replace('PEAD ', '')]; c = None if fn.startswith('조건 없음') else P(np.nan_to_num(AR0) > 0)
    else:
        g = SIG[nm.replace('영문 ', '')]; g = g[UNIV[g.te.astype(int), g.j.astype(int)]].assign(te=lambda x: x.te.astype(int), j=lambda x: x.j.astype(int))
        c = COND['20일선 위'] if fn.startswith('20일선') else None
    fl = FX if '시장필터' in fn else NOF
    return g, c, h, K, fl
for _, row in TOP.iterrows():
    if '강한 돌파' in row.filt: continue
    g, c, h, K, fl = rebuild(row); tag = f'{row.strat} | {row.filt}'
    # NF 플라시보: 같은 종목·같은 건수, 날짜만 무작위 (유니버스 안)
    for sd in range(8):
        rng = np.random.default_rng(3000 + sd); fake = g.copy()
        fake['te'] = rng.integers(S0 + 21, T - 2, len(g)); fake = fake[UNIV[fake.te, fake.j]]
        ev_run(fake, h, K=K, filt=fl, cond=c, part='NF', name=tag, filt_name=f'플라시보 {sd}')
    # NG 견고성
    ev_run(g, h, K=K, filt=fl, cond=c, lag=2, part='NG', name=tag, filt_name='하루 더 늦게')
    ev_run(g, h, K=K, filt=fl, cond=c, cost=2.0, part='NG', name=tag, filt_name='비용 2배')
    for hh in sorted({max(1, h // 2), h * 2}): ev_run(g, hh, K=K, filt=fl, cond=c, part='NG', name=tag, filt_name=f'보유 {hh}일')
    for kk in (5, 20): ev_run(g, h, K=kk, filt=fl, cond=c, part='NG', name=tag, filt_name=f'K{kk}')
    # NH 시장 분리
    for mk, msk in (('코스피만', ~ISKQ), ('코스닥만', ISKQ)):
        ev_run(g, h, K=K, filt=fl, cond=(c if c is not None else np.ones((T, N), bool)) & msk[None, :], part='NH', name=tag, filt_name=mk)
pd.to_pickle(pd.DataFrame(RES), OUT)
print('done', len(RES), round(time.time() - t0), flush=True)
