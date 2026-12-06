import time, json, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
np.seterr(all='ignore')
from specs10 import *
specs, runs = grid()
rows = []; t0 = time.time()
byspec = {}
for rid, (i, K, mf) in enumerate(runs, 1): byspec.setdefault(i, []).append((rid, K, mf))
for i, lst in byspec.items():
    sp = specs[i]()
    for rid, K, mf in lst:
        r = run(sp, K, mf)
        y = r.pop('yearly')
        rows.append(dict(run=rid, spec=i, fam=sp['fam'], name=sp['name'], K=K, mf=mf, kind=sp['kind'], hold=sp['hold'], **r, **{f'y{k}': v for k, v in y.items()}))
    del sp
    if i % 20 == 0: print(i, round(time.time() - t0), 's', flush=True)
R = pd.DataFrame(rows).sort_values('run'); R.to_csv('runs500_nolim_' + __import__('sys').argv[1] + '.csv', index=False, encoding='utf-8-sig')
print('done', len(R), round(time.time() - t0), 's')
