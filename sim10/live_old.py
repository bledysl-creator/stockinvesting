"""V6 모델(v5 60 · VCP-WF2 20 · N52 20, 2026-12-18) 실전 신호 — 이전 OLD(v5 70 + VCP 30) — 엔진과 같은 조건으로 '오늘' 매수·청산 목록을 만든다.
사용 (다른 스크립트에서): SIM_END · SIM_LIVEBAR 환경변수를 정한 뒤 import live_old → live_old.today()
규칙 출처: book2lib.base('v5'/'VCP'), fin_rounds VCP-WF2, 규칙서 §15~§20 (연구 구간 결과와 같은 코드)."""
import os
os.environ.setdefault('SIM_UNI', 'ALL')
import numpy as np, pandas as pd
from finlib import *           # book2lib · specs10 · engine10 포함

V5_K, VCP_K = 3, 10
W_V5, W_VCP = 0.70, 0.30
STAGE = MK['와인스타인: 지수 30주선 위·상승']
WF2 = FILT['매출 증가'] & FILT['영업흑자 (누적)']
SP_V5, _, F5 = base('v5')
F5E = own(kc > KMA[20], kq > KQMA[20])      # v5e (그림자 기록 전용): 시장 필터를 20일선만으로 완화
FALL_KS = np.ones((T, N), bool) & ~ISKQ[None, :]   # V5L (2026-12-11 사용자 지정 실험): 시장 필터 없음, 코스피만 — v5 필터가 꺼진 날에만 사용
_sv, _, _ = base('VCP'); SP_VCP = dict(_sv, order=_sv['order'] & WF2)
# N52 (V6, 2026-12-18 사용자 결정 실전 투입, 사전 등록 fresh/F15_PREREG_52W_REGIME.md 통과):
# 종가 ≥ 250일 최고가×0.98 · 코스피 지수 > 200일선 · 코스피 종목 → 다음 날 시가 매수, 종가 < 20일선이면 종가 매도(최대 60일), 점수 = 거래대금
N52_K = 10
KMA200 = pd.Series(kc).rolling(200).mean().to_numpy()
N52_ORDER = np.nan_to_num(Cl >= 0.98 * H250, nan=0).astype(bool) & ~ISKQ[None, :]
N52_F = kc > KMA200
MA20S = R_(Cl, 20, 'mean')

def dq_ok(t):
    """F11 D 데이터 이상 제외 (2026-12-11 채택): 오늘·어제 종가 변화 ±31% 초과(가격제한폭 위반 = 데이터 오류·권리 변동) 또는 10일 연속 같은 종가 → 제외"""
    jump = lambda u: np.abs(Cl[u] / Cl[u - 1] - 1) > 0.31
    stale = ((Cl[t - 9:t + 1] == Cl[t - 10:t]) & (V[t - 9:t + 1] > 0)).all(0)
    return ~(jump(t) | jump(t - 1) | stale)

def _mask(order, fm, t):
    """엔진 run()의 매수 가능 조건 재현 (종가 진입) + 데이터 이상 제외"""
    o = order[t] & UNIV[t] & ~BAD[t] & dq_ok(t)
    if engine10.NOLIM: o &= ~LIMUP_C[t]
    if fm.ndim == 2: o &= fm[t]
    elif not fm[t]: o &= False
    return o

def ranked(order, score, fm, t):
    js = np.where(_mask(order, fm, t))[0]
    sc = np.nan_to_num(score[t, js], nan=-1e9)
    return [int(j) for j in js[np.argsort(-sc)]]

def info(j, t):
    c = CODES[j]
    return dict(code=c, name=NAMES.get(c, ''), mkt='KQ' if ISKQ[j] else 'KS', close=float(Cl[t, j]), value=float(Cl[t, j] * V[t, j]),
                vx=round(float(vx[t, j]), 2), cap1pct=float(0.01 * Cl[t, j] * V[t, j]))

def today(vcp_hold=None):
    """vcp_hold: 실전 VCP 보유 [{code, entry_date, stop}] 또는 dict(vcp=[...], n52=[...]) → 청산 판정. 반환: dict(date, v5_buy, vcp_buy, vcp_exit, n52_buy, n52_exit, filters)"""
    n52_hold = []
    if isinstance(vcp_hold, dict): n52_hold = vcp_hold.get('n52') or []; vcp_hold = vcp_hold.get('vcp') or []
    t = T - 1; d = DATES[t]
    v5 = ranked(SP_V5['order'], SP_V5['score'], F5, t)
    vc = ranked(SP_VCP['order'], SP_VCP['score'], STAGE, t)
    v5e = ranked(SP_V5['order'], SP_V5['score'], F5E, t)
    v5l = [] if F5[t][~ISKQ].any() else ranked(SP_V5['order'], SP_V5['score'], FALL_KS, t)
    out = dict(date=str(d.date()),
               filters=dict(v5_KOSPI=bool(F5[t][~ISKQ].any()), v5e_KOSPI=bool(F5E[t][~ISKQ].any()), vcp_stage_KOSPI=bool(STAGE[t][~ISKQ].any())),
               v5_buy=[info(j, t) | dict(score=round(float(SC[t, j]), 3)) for j in v5[:V5_K]],
               v5_more=[CODES[j] for j in v5[V5_K:V5_K + 5]],
               v5e_buy=[info(j, t) | dict(score=round(float(SC[t, j]), 3)) for j in v5e[:V5_K]],
               v5l_buy=[info(j, t) | dict(score=round(float(SC[t, j]), 3)) for j in v5l[:V5_K]],
               vcp_buy=[info(j, t) | dict(stop=float(VCP_STOP[t, j]), stop_pct=round(float(VCP_STOP[t, j] / Cl[t, j] - 1) * 100, 1)) for j in vc[:VCP_K]],
               vcp_exit=[], n52_exit=[])
    n52 = []
    if N52_F[t]:      # 시가 진입형: 종가 상한가 제외 없음 (엔진은 다음 날 시가 상한가만 제외 → 실전은 08:40 예상 시가로 확인)
        o = N52_ORDER[t] & UNIV[t] & ~BAD[t] & dq_ok(t); js = np.where(o)[0]
        n52 = [int(j) for j in js[np.argsort(-(Cl[t, js] * V[t, js]))]]
    out['filters']['n52_KOSPI200'] = bool(N52_F[t])
    out['n52_buy'] = [info(j, t) for j in n52[:N52_K + 10]]
    idx = {c: j for j, c in enumerate(CODES)}
    for h in n52_hold:
        j = idx.get(h['code'])
        if j is None: out['n52_exit'].append(dict(code=h['code'], why='데이터 없음')); continue
        days = t - int(np.searchsorted(DATES, pd.Timestamp(h['entry_date']), side='left'))
        if days < 1: continue          # 엔진: 시가 진입 당일은 청산 판정 안 함
        why = None
        if Cl[t, j] < MA20S[t, j]: why = f'종가 {Cl[t, j]:,.0f} < 20일선 {MA20S[t, j]:,.0f}'
        elif days >= 60: why = f'보유 {days}일 ≥ 60'
        if why: out['n52_exit'].append(dict(code=h['code'], name=NAMES.get(h['code'], ''), why=why, close=float(Cl[t, j])))
    for h in (vcp_hold or []):
        j = idx.get(h['code'])
        if j is None: out['vcp_exit'].append(dict(code=h['code'], why='데이터 없음')); continue
        days = int(np.searchsorted(DATES, pd.Timestamp(h['entry_date']), side='left')); days = t - days
        why = None
        if Cl[t, j] < MA50[t, j]: why = f'종가 {Cl[t, j]:,.0f} < 50일선 {MA50[t, j]:,.0f}'
        elif days >= 120: why = f'보유 {days}일 ≥ 120'
        if why: out['vcp_exit'].append(dict(code=h['code'], name=NAMES.get(h['code'], ''), why=why, close=float(Cl[t, j])))
    return out

def shadow(start='2026-01-02'):
    """모델 그림자 장부: 같은 데이터로 엔진을 돌려 지금 모델이 들고 있을 VCP 포지션 (실전 계좌와 대조용)"""
    r = go(SP_VCP, VCP_K, STAGE, start=start, record=True)
    return r['open_pos'], r

if __name__ == '__main__':
    import json, sys
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(today(), ensure_ascii=False, indent=1, default=str))
