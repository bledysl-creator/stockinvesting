# F8 결과 → dash_src/data10.json['f8']
import json, numpy as np, pandas as pd
R = pd.read_pickle('f8_res.pkl'); res = R['res']; FL = pd.read_pickle('f8_flow.pkl')
f = lambda v, d=1: None if v is None or (isinstance(v, float) and not np.isfinite(v)) else round(float(v), d)
X = {}
X['fam'] = [[r.fam, r['name'], f(r.IS_cagr), f(r.IS_sr, 2), f(r.OOS_cagr), f(r.OOS_sr, 2), f(r.OOS_mdd), int(r.OOS_n), f(r.OOS2_cagr), bool(r.base)] for _, r in res[res.fam != 'S'].iterrows()]
s = res[res.fam == 'S']; X['s_sum'] = [int(len(s)), int((s.OOS_cagr > 0).sum()), f(s.OOS_cagr.median()), f(s.OOS_cagr.max())]
X['win'] = [[k, v['name'], ' · '.join(c for c, ok in v['chk'].items() if not ok) or '통과'] for k, v in R['win'].items()]
A = R['adv']; X['adv'] = []
for k in ('v5', 'v5e', 'v5sss 후보'):
    a = A[k]; X['adv'].append([k, f(a['full']), f(a['monkey'], 0), f(a['monkey_med']), f(a['shuffle'], 0), f(a['shuffle_med']), f(a['inverse']), f(a['p_loss10m'], 0), f(a['y1_p5']), f(a['y1_med']), f(a['p_cost_neg'], 0), f(a['cost_at3'])])
X['opp'] = [f(A['정반대']['IS']['cagr']), f(A['정반대']['OOS']['cagr'])]
c = R['curves'][0]; X['year'] = [[str(d.year), f(v * 100)] for d, v in c.resample('YE').last().pct_change().dropna().items()]
X['flow'] = [[r.x, r.y, f(r.ic, 3), f(r.p_perm, 3), f(r.pos, 0)] for _, r in FL['res'].iterrows()]
X['quint'] = [f(v, 3) for v in FL['quint'].values]
J = json.load(open('../dash_src/data10.json', encoding='utf-8')); J['f8'] = X
json.dump(J, open('../dash_src/data10.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print('ok')
