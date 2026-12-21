"""F16 C 대조군: 같은 날 무작위 비후보 코스피 유니버스 종목 10개씩 1분봉(13:31~15:30). 출력 f16/c_ctrl.csv"""
import os, sys, random; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'
import numpy as np, pandas as pd, engine10 as E, f16_kis as K
cand = pd.read_csv('f16/a1_cand.csv', dtype={'code': str, 'd': str}); cs = set(zip(cand.d, cand.code))
random.seed(1631); out = []
for d in sorted(cand.d.unique()):
    t = int(cand[cand.d == d].t.iloc[0]); pool = [E.CODES[j] for j in np.where(E.UNIV[t] & ~E.ISKQ & ~E.BAD[t] & np.isfinite(E.O[t + 1]))[0] if (d, E.CODES[j]) not in cs]
    for c in random.sample(pool, min(10, len(pool))):
        j = E.CODES.index(c); bars = [b for b in K.minute(c, d, '153100') if b['d'] == d]
        get = lambda hm: next((b['c'] for b in bars if b['t'] <= hm), np.nan)
        auc = next((b for b in bars if b['t'] == '153000'), None)
        out.append(dict(d=d, t=t, code=c, C_day=E.Cl[t, j], nxt_o=E.O[t + 1, j], prevC=E.Cl[t - 1, j], c1510=get('151000'), c1519=get('151900'), auc=auc['c'] if auc else np.nan,
                        auc_v=auc['v'] if auc else np.nan, v_day=E.V[t, j], v_after=sum(b['v'] for b in bars if b['t'] > '151000')))
    if len(out) % 200 < 10: print(d, len(out), K.STATS, flush=True); pd.DataFrame(out).to_csv('f16/c_ctrl.csv', index=False, encoding='utf-8-sig')
pd.DataFrame(out).to_csv('f16/c_ctrl.csv', index=False, encoding='utf-8-sig'); print('C 대조군 완료', len(out), K.STATS)
