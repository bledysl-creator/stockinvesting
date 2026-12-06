import json, numpy as np, pandas as pd
from jsonclean import clean
p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
LAB = {'KS': '코스피 상위400(기존)', 'KS_strict': '코스피 · 보수적 체결', 'KSX': '코스피 전체+상장폐지', 'KQ': '코스닥 상위400', 'KQX': '코스닥+상장폐지'}
U = {k: pd.read_pickle(f'univ_{k}.pkl') for k in LAB}
rows = []
for k, o in U.items():
    for nm, r in o['rules'].items():
        rows.append(dict(u=k, ul=LAB[k], rule=nm, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], final=r['final'],
                         idx=o['index_cagr'], idxIS=o['index_IS'], idxOOS=o['index_OOS']))
nb = {k: dict(min=o['neighbors'].cagr.min(), med=o['neighbors'].cagr.median(), max=o['neighbors'].cagr.max(),
              beat=int(((o['neighbors'].IS > o['index_IS']) & (o['neighbors'].OOS > o['index_OOS'])).sum()), n=len(o['neighbors'])) for k, o in U.items()}
info = {k: dict(N=o['N'], univ=o['univ'], placebo=o['placebo'], slip=o['slip'], dl3=o.get('v3_dl_trades'), dl2=o.get('v2_dl_trades'), dlpnl=o.get('v3_dl_pnl'),
                yearly=o['rules']['MY v3']['yearly']) for k, o in U.items()}
# 곡선 (주 단위로 줄임)
idx = {'KOSPI': pd.read_pickle('prices10.pkl')['KOSPI'].Close, 'KOSDAQ': pd.read_pickle('pricesKQ.pkl')['KOSPI'].Close}
cv = pd.DataFrame({k: U[k]['rules']['MY v3']['curve'] for k in ('KS', 'KSX', 'KQ', 'KQX')})
for nm, s in idx.items(): s = s.reindex(cv.index).ffill(); cv[nm] = s / s.iloc[0] * 1e8
cv = cv.groupby(cv.index.to_period('W-FRI')).last(); cv.index = [str(i)[:10] for i in cv.index]
curve = [dict(d=i, **{k: round(float(v)) for k, v in r.items()}) for i, r in cv.iterrows()]
cap = sum([pd.read_pickle(f'cap_{k}.pkl') for k in ('KS', 'KSX', 'KQ', 'KQX')], [])
kq = U['KQ']['runs'].groupby('fam').agg(med=('cagr', 'median'), mx=('cagr', 'max')).reset_index()
ksf = {f['fam']: f['med'] for f in D['fam']}
fam = [dict(fam=r.fam, kq=r.med, kqmax=r.mx, ks=ksf.get(r.fam)) for r in kq.itertuples()]
fam.sort(key=lambda x: -x['kq'])
D['xv'] = clean(dict(rows=rows, nb=nb, info=info, curve=curve, cap=cap, fam=fam, lab=LAB))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok', len(curve), len(cap))
