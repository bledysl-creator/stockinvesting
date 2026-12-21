"""F16 C 분석(탐색 전용, 규칙 사용 금지): 15:10→15:19 흐름(m1), 종가 단일가 변화 15:19→15:30(m2), 다음 날 시가 수익(on=다음 시가/단일가−1).
후보군 = A1 후보(분봉 캐시 재사용, 조회 없음) · 대조군 = f16/c_ctrl.csv. 날짜 묶음 표준오차. 시장 효과 제거: on − 그날 대조군 on 평균."""
import os, sys, json, glob; sys.stdout.reconfigure(encoding='utf-8')
import numpy as np, pandas as pd
def bars(code, d):
    p = f'f16/min/{code}/{d}_153100.json'
    return [b for b in json.load(open(p)) if b['d'] == d] if os.path.exists(p) else None
def at(bs, hm): return next((b['c'] for b in bs if b['t'] <= hm), np.nan)
r = pd.read_csv('f16/a1_result.csv', dtype={'code': str, 'd': str})
rows = []
for x in r.itertuples():
    bs = bars(x.code, x.d)
    if not bs: continue
    rows.append(dict(d=x.d, code=x.code, g='신호(종가)' if x.s_close else '후보(비신호)', c1510=at(bs, '151000'), c1519=at(bs, '151900'), auc=x.auc, nxt_o=x.nxt_o, limup=x.limup))
cand = pd.DataFrame(rows)
ctrl = pd.read_csv('f16/c_ctrl.csv', dtype={'code': str, 'd': str}) if os.path.exists('f16/c_ctrl.csv') else pd.DataFrame()
if len(ctrl): ctrl['g'] = '대조군(무작위)'; ctrl['limup'] = False
a = pd.concat([cand, ctrl[[c for c in cand.columns if c in ctrl.columns]]] if len(ctrl) else [cand], ignore_index=True)
a = a[np.isfinite(a[['c1510', 'c1519', 'auc', 'nxt_o']]).all(1) & (a.auc > 0)].copy()
a['m1'] = a.c1519 / a.c1510 - 1; a['m2'] = a.auc / a.c1519 - 1; a['on'] = a.nxt_o / a.auc - 1
a = a[(a.m1.abs() < .3) & (a.m2.abs() < .3) & (a.on.abs() < .3)]
mk = a[a.g == '대조군(무작위)'].groupby('d').on.mean() if len(ctrl) else a.groupby('d').on.mean()
a['ex'] = a.on - a.d.map(mk).fillna(0)
def clus(y, x, d):
    """y = α + βx, 날짜 묶음(CR0) 표준오차 → β, t"""
    X = np.c_[np.ones(len(x)), x]; XtX = np.linalg.inv(X.T @ X); b = XtX @ X.T @ y; e = y - X @ b
    S = sum(np.outer(X[d == g].T @ e[d == g], X[d == g].T @ e[d == g]) for g in np.unique(d))
    return b[1], b[1] / np.sqrt((XtX @ S @ XtX)[1, 1])
print('기간', a.d.min(), '~', a.d.max(), '· 날짜', a.d.nunique())
for g, s in a.groupby('g'):
    print(f'\n== {g}: n={len(s)} · 날짜 {s.d.nunique()}')
    print(f'  15:10→15:19 평균 {s.m1.mean()*100:+.3f}% · 단일가 변화(15:19→종가) 평균 {s.m2.mean()*100:+.3f}% (0보다 큰 비율 {np.mean(s.m2>0):.0%}, 같음 {np.mean(s.m2==0):.0%}) · 다음 날 시가 평균 {s.on.mean()*100:+.3f}%')
    for xn, lab in (('m1', '15:10→15:19'), ('m2', '단일가 변화')):
        for yn, yl in (('on', '시가 수익'), ('ex', '시장 대비')):
            b, t = clus(s[yn].to_numpy(), s[xn].to_numpy(), s.d.to_numpy()); print(f'  {yl} ~ {lab}: 기울기 {b:+.3f} · 날짜 묶음 t {t:+.2f}')
    q = pd.qcut(s.m2.rank(method='first'), 3, labels=['단일가 하락쪽', '중간', '단일가 상승쪽'])
    print('  단일가 변화 3분위별 시장 대비 다음 날 시가:', ' · '.join(f'{k} {v*100:+.2f}%' for k, v in s.groupby(q, observed=True).ex.mean().items()))
n_test = a.g.nunique() * 4
print(f'\n※ 탐색 시험 {n_test}개 → 본페로니 기준 |t| > {2.5 if n_test <= 8 else 2.9} 정도여야 의미. 사전 등록 전에는 규칙에 쓰지 않음.')
a.to_csv('f16/c_result.csv', index=False, encoding='utf-8-sig')
