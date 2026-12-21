"""재무 지표 → 날짜×종목 배열 (그날 공시 기한이 지난 보고서만 사용)
fin_reports.pkl(fin_parse.py) 기준. 연결 우선, 누적(YTD) 값으로 전년 동기 대비 성장률, 직전 사업연도로 최근 4분기(TTM) 계산."""
import numpy as np, pandas as pd
from book2lib import *

FR = pd.read_pickle(os.path.join(engine10.HERE, 'fin_reports.pkl'))

def _feat(g):
    g = g.sort_values('pend').copy()
    fy = g[g.q == '4Q'].set_index(g[g.q == '4Q'].pend.dt.year)
    def ttm(col):
        out = []
        for _, r in g.iterrows():
            if r.q == '4Q': out.append(r[col + '_c']); continue
            # 직전 사업연도: 결산월 기준 같은 회계연도 이전 4Q
            prev = fy[fy.pend < r.pend]
            prev = prev[prev.pend > r.pend - pd.Timedelta(days=370)]
            out.append(r[col + '_c'] + prev.iloc[-1][col + '_c'] - r[col + '_p'] if len(prev) else np.nan)
        return np.array(out, float)
    f = pd.DataFrame({'pend': g.pend.values, 'avail': g.avail.values, 'q': g.q.values})
    f['rev_ttm'], f['op_ttm'], f['ni_ttm'], f['cfo_ttm'], f['eps_ttm'] = ttm('rev'), ttm('op'), ttm('ni'), ttm('cfo'), ttm('eps')
    v = lambda c: g[c].to_numpy(float)
    gr = lambda c, p: np.where(np.abs(p) > 0, (c - p) / np.abs(p), np.nan)
    f['op_g'], f['rev_g'], f['ni_g'] = gr(v('op_c'), v('op_p')), gr(v('rev_c'), v('rev_p')), gr(v('ni_c'), v('ni_p'))
    f['op_pos'] = v('op_c') > 0
    f['turn'] = (v('op_p') <= 0) & (v('op_c') > 0)
    eq, assets, liab = v('eq_c'), v('assets_c'), v('liab_c')
    f['roe'] = np.where(eq > 0, f.ni_ttm / eq, np.nan)
    f['roa'] = np.where(assets > 0, f.ni_ttm / assets, np.nan)
    f['margin'] = np.where(f.rev_ttm > 0, f.op_ttm / f.rev_ttm, np.nan)
    f['debt'] = np.where(eq > 0, liab / eq, np.inf)
    f['accr'] = np.where(assets > 0, (f.ni_ttm - f.cfo_ttm) / assets, np.nan)
    f['eq_neg'] = eq <= 0
    f['eps_ttm_v'] = f.eps_ttm
    # 피오트로스키 F-점수 (자료 있는 8개 항목)
    roa_ytd, roa_ytd_p = v('ni_c') / assets, v('ni_p') / np.where(v('assets_p') > 0, v('assets_p'), np.nan)
    lev, lev_p = liab / assets, v('liab_p') / v('assets_p')
    cr, cr_p = v('ca_c') / v('cl_c'), v('ca_p') / v('cl_p')
    mg, mg_p = v('op_c') / v('rev_c'), v('op_p') / v('rev_p')
    items = [f.ni_ttm > 0, f.cfo_ttm > 0, f.cfo_ttm > f.ni_ttm, roa_ytd > roa_ytd_p, lev < lev_p, cr > cr_p, mg > mg_p, v('rev_c') > v('rev_p')]
    f['fscore'] = np.sum([np.nan_to_num(np.asarray(x, float)) for x in items], 0)
    f['op_g_prev'] = f.op_g.shift(1)
    f['accel'] = (f.op_g > f.op_g_prev) & (f.op_g > 0)
    return f

FEATS = ['rev_ttm', 'op_ttm', 'ni_ttm', 'cfo_ttm', 'eps_ttm_v', 'op_g', 'rev_g', 'ni_g', 'op_pos', 'turn', 'roe', 'roa', 'margin', 'debt', 'accr', 'eq_neg', 'fscore', 'accel']
# (2026-12-21 속도 개선) 종목별 재무 지표(_feat)는 날짜와 무관 → fin_reports.pkl 이 바뀔 때만 계산해 fin_feat.pkl 에 저장.
# 날짜 배열 채우기는 매번 새로 (수 초). 예전 날짜별 fin_arrays_*.pkl (665MB/일) 캐시는 더 쓰지 않음 → 15:10 신호 220~337초 단축.
_fc = os.path.join(engine10.HERE, 'fin_feat.pkl')
if os.path.exists(_fc) and os.path.getmtime(_fc) > os.path.getmtime(os.path.join(engine10.HERE, 'fin_reports.pkl')):
    FEAT = pd.read_pickle(_fc)
else:
    FEAT = {}
    for c, g in FR.groupby('code'):
        f = _feat(g); FEAT[c] = f.sort_values('avail').drop_duplicates('avail', keep='last')[['avail', 'pend'] + FEATS].reset_index(drop=True)
    pd.to_pickle(FEAT, _fc + '.tmp'); os.replace(_fc + '.tmp', _fc)
FA = {k: np.full((T, N), np.nan) for k in FEATS}
_dv = DATES.values.astype('datetime64[ns]')
for j, c in enumerate(CODES):
    f = FEAT.get(c)
    if f is None or not len(f): continue
    pos = np.searchsorted(f.avail.values.astype('datetime64[ns]'), _dv, side='right') - 1
    ok = pos >= 0
    # 15개월 넘게 새 보고서가 없으면 자료 없음
    stale = np.zeros(T, bool); stale[ok] = (_dv[ok] - f.pend.values.astype('datetime64[ns]')[pos[ok]]) > np.timedelta64(460, 'D')
    ok &= ~stale
    for k in FEATS:
        a = f[k].to_numpy(float); FA[k][ok, j] = a[pos[ok]]

HAS = np.isfinite(FA['op_ttm'])
nz = lambda k: np.nan_to_num(FA[k], nan=-np.inf)
EP = np.where((FA['eps_ttm_v'] > 0) & (Cl > 0), FA['eps_ttm_v'] / Cl, np.where(np.isfinite(FA['eps_ttm_v']), -1.0, np.nan))

def frank(x):
    """같은 날 유니버스 안 백분위 (자료 없으면 nan)"""
    a = np.where(UNIV & np.isfinite(x), x, np.nan); return pd.DataFrame(a).rank(axis=1, pct=True).to_numpy()

QUAL = frank(np.nanmean(np.stack([frank(FA['roe']), frank(FA['margin']), frank(FA['fscore']), frank(-FA['accr'])]), 0))
GROW = frank(np.nanmean(np.stack([frank(FA['op_g']), frank(FA['rev_g']), frank(FA['ni_g'])]), 0))
VALU = frank(EP)

# 재무 필터: 자료 없음 → True(통과) 기본, 엄격 모드에서는 False
def F(cond, strict=False):
    c = np.nan_to_num(np.asarray(cond, float), nan=0).astype(bool)
    return c | (~HAS if not strict else np.zeros_like(HAS))

FILT = {
 '없음': np.ones((T, N), bool),
 '재무 자료 있음': HAS,
 '영업흑자 (누적)': F(nz('op_pos') > 0),
 '영업·순이익 흑자 (4분기)': F((nz('op_ttm') > 0) & (nz('ni_ttm') > 0)),
 '이중 적자 제외 (부실)': ~(HAS & (FA['op_ttm'] < 0) & (FA['ni_ttm'] < 0)),
 '자본잠식 제외': ~(HAS & (FA['eq_neg'] > 0)),
 '영업이익 증가 (전년 동기)': F(nz('op_g') > 0),
 '영업이익 +20% (오닐 C)': F(nz('op_g') > 0.2),
 '영업이익 +25% · 매출 +10%': F((nz('op_g') > 0.25) & (nz('rev_g') > 0.1)),
 '매출 증가': F(nz('rev_g') > 0),
 '매출 +20%': F(nz('rev_g') > 0.2),
 '이익 가속 (미너비니·오닐)': F(nz('accel') > 0),
 '흑자 전환': F(nz('turn') > 0),
 'ROE > 5%': F(nz('roe') > 0.05),
 'ROE > 10%': F(nz('roe') > 0.10),
 'ROE > 15% (오닐 A)': F(nz('roe') > 0.15),
 '영업이익률 > 5%': F(nz('margin') > 0.05),
 '영업이익률 > 10%': F(nz('margin') > 0.10),
 '부채비율 < 200%': F(np.nan_to_num(FA['debt'], nan=np.inf) < 2),
 '부채비율 < 100%': F(np.nan_to_num(FA['debt'], nan=np.inf) < 1),
 '현금흐름 > 이익 (발생액 < 0)': F(np.nan_to_num(FA['accr'], nan=np.inf) < 0),
 '영업현금흐름 흑자': F(nz('cfo_ttm') > 0),
 'F-점수 ≥ 5': F(nz('fscore') >= 5),
 'F-점수 ≥ 6': F(nz('fscore') >= 6),
 'F-점수 ≥ 7': F(nz('fscore') >= 7),
 'PER < 20 (이익수익률 > 5%)': F(np.nan_to_num(EP, nan=-1) > 0.05),
 'PER < 10': F(np.nan_to_num(EP, nan=-1) > 0.10),
 '품질 상위 50%': F(np.nan_to_num(QUAL, nan=0) >= 0.5),
 '성장 상위 50%': F(np.nan_to_num(GROW, nan=0) >= 0.5),
 '건전 묶음 (흑자·부채<200%·현금흐름 흑자)': F((nz('op_ttm') > 0) & (nz('ni_ttm') > 0) & (np.nan_to_num(FA['debt'], nan=np.inf) < 2) & (nz('cfo_ttm') > 0)),
 '캔슬림 묶음 (영업이익 +20% · ROE > 10%)': F((nz('op_g') > 0.2) & (nz('roe') > 0.10)),
}
