"""단타 학습 단계: python stage.py q26 | h | y10
q26 : 2026년 분기(Q1~Q4) — 60분봉 실제 장중 경로
h   : 2024~2026 반기(6개) — 60분봉
y10 : 2017~2026 연도(10개) — 일봉(장중 순서 모르면 불리하게 처리), 상장폐지 포함
각 1,000회 = 기법 × 청산 × 시장 필터 × 동시 종목 수
"""
import sys, time, numpy as np, pandas as pd
from intra import *
ST = sys.argv[1]
if ST == 'y10':
    X = daily10(); start = '2017-01-01'; AMB = sys.argv[2] if len(sys.argv) > 2 else 'opt'
    S = signals(X)
    # 일봉으로 가능한 기법 24개 + 변동성 돌파 k=1.0 → 25개
    S.append(dict(fam='A 변동성 돌파', name='k=1.0 · 없음', kind='stop', lvl=X['O'] + 1.0 * X['pRng'], score=X['pVR'], bars=False, bmin=0))
    EXITS = [(None, None), (0.02, None), (0.03, None), (0.02, 0.04), (0.03, 0.06)]; KS = (2, 3, 5, 10)
else:
    X = hourly(); start = '2026-01-01' if ST == 'q26' else '2024-01-01'; AMB = 'opt'
    S = signals(X)
    EXITS = [(None, None), (0.02, None), (0.03, None), (0.02, 0.04), (0.03, 0.06)]; KS = (3, 5)
D = X['DAYS']; i0 = int(np.searchsorted(D, pd.Timestamp(start)))
per = {'q26': lambda d: f'{d.year}Q{(d.month - 1) // 3 + 1}', 'h': lambda d: f'{d.year}H{1 if d.month <= 6 else 2}', 'y10': lambda d: str(d.year)}[ST]
PER = pd.Index([per(d) for d in D[i0:]]); PL = list(dict.fromkeys(PER))
ix = pd.Series(X['IX']['KOSPI'][i0 - 1:], index=D[i0 - 1:]).ffill()
IDX = {p: float(ix[D[i0:][PER == p]].iloc[-1] / ix[D[i0 - 1:][:-1][PER == p]].iloc[0] - 1) for p in PL}
IDXQ = {p: float(pd.Series(X['IX']['KOSDAQ'][i0 - 1:], index=D[i0 - 1:]).ffill().pipe(lambda s: s[D[i0:][PER == p]].iloc[-1] / s[D[i0 - 1:][:-1][PER == p]].iloc[0] - 1)) for p in PL}
print(ST, '기간', PL, '기법', len(S), '→ 실험', len(S) * len(EXITS) * 2 * len(KS))
rows, ev, curves = [], [], {}
t0 = time.time(); rid = 0
for si, sg in enumerate(S):
    for ei, (sp, tp) in enumerate(EXITS):
        eb, r = trades(X, sg, sp, tp, AMB)
        if ei == 0:   # 기법 하나씩: 손절 없이 거래 단위 성적 (시장/기간별)
            rr = r[i0:]; mk = X['ISKQ'][None, :].repeat(len(rr), 0)
            for p in PL + ['전체']:
                m = np.ones(len(rr), bool) if p == '전체' else np.asarray(PER == p)
                for mn, mm in (('코스피', ~mk), ('코스닥', mk), ('합계', np.ones_like(mk))):
                    v = rr[m][mm[m] & np.isfinite(rr[m])]
                    ev.append(dict(sig=si, fam=sg['fam'], name=sg['name'], per=p, mk=mn, n=len(v), avg=v.mean() * 100 if len(v) else np.nan, win=(v > 0).mean() * 100 if len(v) else np.nan,
                                   gross=np.nanmean(np.where(np.isfinite(rr[m]) & mm[m], (1 + rr[m]) * 1.0, np.nan)) if False else np.nan))
        for fl in ('없음', '지수 20일선 위'):
            for K in KS:
                rid += 1
                d, n, rt = portfolio(X, eb, r, sg['score'], K, X['OWNUP'] if fl != '없음' else None, i0)
                g = (1 + d).groupby(PER).prod() - 1
                c = (1 + d).cumprod(); mdd = (c / c.cummax() - 1).min() * 100
                row = dict(run=rid, sig=si, fam=sg['fam'], name=sg['name'], stop=sp or 0, tgt=tp or 0, filt=fl, K=K, n=n, avg=np.mean(rt) * 100 if n else np.nan, win=(rt > 0).mean() * 100 if n else np.nan,
                           total=(c.iloc[-1] - 1) * 100, mdd=mdd)
                for p in PL: row[p] = g.get(p, 0) * 100
                rows.append(row); curves[rid] = d.astype('float32')
    print(si + 1, '/', len(S), round(time.time() - t0), 's', flush=True)
R = pd.DataFrame(rows); EV = pd.DataFrame(ev)
R['pos_all'] = (R[PL] > 0).all(1); R['beat_all'] = (R[PL].values > np.array([IDX[p] * 100 for p in PL])).all(1)
R['mean_p'] = R[PL].mean(1); R['min_p'] = R[PL].min(1)
# 교차검증: 한 기간 빼고 나머지 평균으로 상위 10 선택 → 뺀 기간 성적
cv = []
for p in PL:
    oth = [q for q in PL if q != p]; sc = R[oth].mean(1); top = R.loc[sc.sort_values(ascending=False).index[:10]]
    cv.append(dict(hold=p, sel_mean=top[p].mean(), sel_pos=(top[p] > 0).mean() * 100, all_med=R[p].median(), all_pos=(R[p] > 0).mean() * 100, idx=IDX[p] * 100,
                   top1=f"{top.iloc[0].fam} · {top.iloc[0]['name']} · 손절{top.iloc[0].stop} 목표{top.iloc[0].tgt} · {top.iloc[0].filt} · K{top.iloc[0].K}", top1_ret=top.iloc[0][p]))
CV = pd.DataFrame(cv)
# 인접 기간 순위 상관
rc = [R[PL[i]].rank().corr(R[PL[i + 1]].rank()) for i in range(len(PL) - 1)]
pd.to_pickle(dict(R=R, EV=EV, CV=CV, PL=PL, IDX=IDX, IDXQ=IDXQ, rc=rc, curves=pd.DataFrame(curves)), f'stage_{ST}' + ('_pess' if ST == 'y10' and AMB == 'pess' else '') + '.pkl')
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
print('\n지수(코스피)', {p: round(IDX[p] * 100, 1) for p in PL}, '\n지수(코스닥)', {p: round(IDXQ[p] * 100, 1) for p in PL})
print('\n■ 기법별 거래 평균(%, 손절 없음, 비용 후) — 기간별')
pv = EV[EV.mk == '합계'].pivot_table(index=['fam', 'name'], columns='per', values='avg')[PL + ['전체']]
pv['+기간수'] = (pv[PL] > 0).sum(1); print(pv.round(2).to_string())
print('\n■ 계열별 1,000회 중앙값(%)'); print(R.groupby('fam')[PL + ['total', 'mdd']].median().round(1).to_string())
print('\n■ 청산별'); print(R.groupby(['stop', 'tgt'])[PL + ['total']].median().round(1).to_string())
print('\n■ 필터별'); print(R.groupby('filt')[PL + ['total']].median().round(1).to_string())
print('\n모든 기간 플러스', int(R.pos_all.sum()), '/ 모든 기간 코스피 초과', int(R.beat_all.sum()), '/ 인접 기간 순위상관', np.round(rc, 2))
print('\n■ 교차검증 (한 기간 빼고 고른 상위 10 → 뺀 기간)'); print(CV.round(2).to_string(index=False))
print('\n■ 최악 기간 기준 상위 10'); print(R.sort_values('min_p', ascending=False).head(10)[['fam', 'name', 'stop', 'tgt', 'filt', 'K', 'n', 'avg', 'win'] + PL + ['total', 'mdd']].round(2).to_string(index=False))
