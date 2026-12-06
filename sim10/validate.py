import numpy as np, pandas as pd, json, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
R = pd.read_csv('runs500.csv'); out = {}
ok = R[R.n >= 200]
# 1) 자체 검증: 앞 5년(IS) 상위 → 뒤 5년(OOS)
rk = lambda a, b: round(ok[a].rank().corr(ok[b].rank()), 3)
out['spearman_IS_OOS'] = rk('IS', 'OOS')
top_is = ok.sort_values('IS', ascending=False).head(10)
top_oos = ok.sort_values('OOS', ascending=False).head(10)
print('Spearman(IS,OOS) =', out['spearman_IS_OOS'])
print('\n[자체검증] IS 상위10 → OOS'); print(top_is[['run', 'name', 'K', 'mf', 'IS', 'OOS', 'cagr', 'mdd']].to_string(index=False))
print('  OOS 순위(500중):', [int((ok.OOS > x).sum() + 1) for x in top_is.OOS])
print('\n[반대검증-시간역전] OOS 상위10 → IS'); print(top_oos[['run', 'name', 'K', 'mf', 'IS', 'OOS', 'cagr', 'mdd']].to_string(index=False))
print('  IS 순위:', [int((ok.IS > x).sum() + 1) for x in top_oos.IS])
out['top_is'] = top_is[['run', 'name', 'K', 'mf', 'IS', 'OOS', 'cagr', 'mdd']].to_dict('records')
out['top_oos'] = top_oos[['run', 'name', 'K', 'mf', 'IS', 'OOS', 'cagr', 'mdd']].to_dict('records')
both = ok[(ok.IS > 10.32) & (ok.OOS > 10.32)]  # 양쪽 모두 KOSPI 10년 CAGR 상회
print('\n양쪽 기간 모두 코스피 CAGR(10.3%) 상회:', len(both), '/', len(ok)); print(both.sort_values('cagr', ascending=False)[['run', 'name', 'K', 'mf', 'IS', 'OOS', 'cagr', 'mdd', 'n']].to_string(index=False))
out['both'] = both.sort_values('cagr', ascending=False)[['run', 'name', 'K', 'mf', 'IS', 'OOS', 'cagr', 'mdd', 'n']].to_dict('records')
pd.to_pickle(out, 'val_part1.pkl')
