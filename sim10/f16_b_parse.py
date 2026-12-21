"""F16 B 정리·검증: f16/b/{kind}/*.json → f16/b_{kind}.pkl + 내부·외부 교차 검증 (출력 f16_b.log)"""
import os, sys, glob, json; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'; os.environ['SIM_END'] = '2026-12-18'
import numpy as np, pandas as pd, engine10 as E
num = lambda x: pd.to_numeric(x, errors='coerce')
def load(kind, dk):
    rows = []
    for f in glob.glob(f'f16/b/{kind}/*.json'):
        j = json.load(open(f, encoding='utf-8'))
        for r in j['rows']: rows.append(dict(code=j['code'], **r))
    d = pd.DataFrame(rows)
    if len(d): d['date'] = pd.to_datetime(d[dk])
    return d
pos = {c: j for j, c in enumerate(E.CODES)}; ti = {d: t for t, d in enumerate(E.DATES)}
def vs_db(d, ccol, vcol, label):
    x = d[(d.date < '2026-09-14') & d.code.isin(pos) & d.date.isin(ti)].copy()
    j = x.code.map(pos).to_numpy(); t = x.date.map(ti).to_numpy()
    rc = num(x[ccol]).to_numpy() / E.Cl[t, j] - 1; rv = num(x[vcol]).to_numpy() / E.V[t, j] - 1
    print(f'  [{label}] 9/14 이전 {len(x)}행 · 종가 DB와 같음 {np.mean(np.abs(rc) < 1e-9):.1%} · 거래량 DB와 같음(±0.5%) {np.mean(np.abs(rv) < 0.005):.1%}')
for kind, dk in (('short', 'stck_bsop_date'), ('prog', 'stck_bsop_date'), ('credit', 'deal_date')):
    d = load(kind, dk)
    if not len(d): print(kind, '자료 없음'); continue
    n_code = d.code.nunique(); per = d.groupby('code').size()
    print(f'== {kind}: {n_code}종목 · {len(d)}행 · 기간 {d.date.min().date()}~{d.date.max().date()} · 종목당 행 중앙 {per.median():.0f} (최소 {per.min()})')
    print('  열:', [c for c in d.columns if c not in ('code',)][:30])
    if kind == 'short':
        q, v = num(d.ssts_cntg_qty), num(d.acml_vol); rr = num(d.ssts_vol_rlim)
        print(f'  내부 검증: 공매도 비중 = 공매도량/거래량 ×100 일치(±0.02) {np.mean(np.abs(q / v * 100 - rr) < 0.02):.1%}')
        vs_db(d, 'stck_clpr', 'acml_vol', '외부: DB')
    if kind == 'prog':
        vs_db(d, 'stck_clpr', 'acml_vol', '외부: DB')
    if kind == 'credit':
        vs_db(d, 'stck_prpr', 'acml_vol', '외부: DB (신용은 결제일 기준 지연 주의)')
    d.to_pickle(f'f16/b_{kind}.pkl')
# 외국인·기관(기존 kis_flow.pkl)과 날짜·종가 일치
f = pd.read_pickle('kis_flow.pkl'); f['date'] = pd.to_datetime(f.date); s = load('short', 'stck_bsop_date')
m = f.merge(s[['code', 'date', 'stck_clpr']], on=['code', 'date'], how='inner')
print(f'== kis_flow(외국인·기관) vs 공매도 자료: 겹치는 {len(m)}행 · 종가 같음 {np.mean(np.abs(num(m.c) / num(m.stck_clpr) - 1) < 1e-9):.1%}')
