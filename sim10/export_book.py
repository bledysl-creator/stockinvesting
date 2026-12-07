import json, numpy as np, pandas as pd
from jsonclean import clean
p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
R = pd.read_pickle('booklearn.pkl'); V = pd.read_pickle('bookval.pkl'); V2 = pd.read_pickle('bookval2.pkl')
FN = {'E1': '기준봉 후 거래량 마름 눌림', 'E2': '약세함정 (지지 이탈 후 복귀)', 'E3': '근거 중첩 (충격파·피보·20일선)', 'E4': '소반발 반전 (신저점 후 고점 돌파)', 'E5': '기준봉 1/2·1/3 지지', 'E6': '좁은 박스 각성', 'E7': '돌파 (비교 기준)'}
fam = R.groupby('fam')[['IS', 'OOS', 'mdd', 'avg', 'win']].median().reset_index(); fam['name'] = fam.fam.map(FN)
fam['both'] = fam.fam.map(R.assign(b=(R.IS > 0) & (R.OOS > 0)).groupby('fam').b.mean() * 100)
ex = R.groupby('ex')[['IS', 'OOS', 'mdd', 'avg', 'win']].median().reset_index()
flt = R.groupby('filt')[['IS', 'OOS', 'mdd', 'avg']].median().reset_index()
ent = R.groupby('ent')[['IS', 'OOS', 'mdd', 'n', 'avg']].median().reset_index().sort_values('OOS', ascending=False)
R['oop'] = R.OOS.rank(pct=True) * 100
top = R.sort_values('IS', ascending=False).head(10)[['ent', 'ex', 'filt', 'mkt', 'K', 'n', 'avg', 'win', 'IS', 'OOS', 'oop', 'mdd']]
VR = V['R']; ys = [c for c in VR if c.startswith('y')]
val = VR[VR.pause == 0][['mkt', 'ex', 'K', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'avg', 'win', 'stress', 'pl_mean', 'pl_max'] + ys]
pause = VR[VR.ex.str.startswith('추적')][['mkt', 'K', 'pause', 'cagr', 'IS', 'OOS', 'mdd', 'stress']]
nb = V2[['trail', 'stop', 'K', 'mkt', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'avg', 'win', 'med', 'top10_share']]
cv = V['curves']['코스피+코스닥|추적: 10일 저점 이탈 (슈웨거)|10|None']; cv = cv.resample('W').last()
D['book'] = clean(dict(n=len(R), both=int(((R.IS > 0) & (R.OOS > 0)).sum()), beat=int(((R.IS > 8.56) & (R.OOS > 12.15)).sum()), rc=float(R.IS.rank().corr(R.OOS.rank())),
                       fam=fam.to_dict('records'), ex=ex.to_dict('records'), flt=flt.to_dict('records'), ent=ent.to_dict('records'), top=top.to_dict('records'),
                       val=val.to_dict('records'), pause=pause.to_dict('records'), nb=nb.to_dict('records'),
                       curve=dict(d=[x.strftime('%Y-%m-%d') for x in cv.index], v=[round(float(x), 4) for x in cv.values])))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok', len(R))
