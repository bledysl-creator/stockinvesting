# 책 2차 학습 결과 → docs/data10.json['book2']
import json, math
import pandas as pd

A = pd.read_pickle('b2_ra.pkl'); B = pd.read_pickle('b2_rb.pkl'); Cc = pd.read_pickle('b2_rc1.pkl')
Dd = pd.read_pickle('b2_rd.pkl'); E = pd.read_pickle('b2_re.pkl'); CV = pd.read_pickle('b2_curves.pkl')

def f(v, d=2):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else round(v, d)

def rows(df, cols):
    return [{c: (f(r[c]) if c not in ('hyp', 'sys', 'tag', 'pick') else r[c]) for c in cols if c in r} for _, r in df.iterrows()]

def by_sys(df, systems):
    out = []
    for (rd, hyp), g in df.groupby(['round', 'hyp'], sort=False):
        h = hyp
        for pre in ('시장 필터 교체: ', '상대강도 추가: ', '청산: ', '비중: '):
            if h.startswith(pre): h = h[len(pre):]
        h = h.replace('기존 필터 + ', '기존 + ')
        o = {'round': int(rd), 'hyp': h}
        for s in systems:
            x = g[g['sys'] == s]
            if len(x):
                x = x.iloc[0]; o[s] = [f(x['IS'], 1), f(x['OOS'], 1), f(x['mdd'], 1)]
        out.append(o)
    return out

base = by_sys(A[A['round'] == 0], ['v5', 'S1', 'VCP'])[0]
X = {}
X['base'] = base
X['filt'] = by_sys(A[A['round'].between(1, 16)], ['v5', 'S1', 'VCP'])
X['rs'] = by_sys(A[A['round'].between(17, 23)], ['v5', 'S1', 'VCP'])
v = A[A['round'].between(24, 33)]
X['vcp'] = [{'round': int(r), 'hyp': h.replace('VCP 원전: ', ''),
             'KS': [f(g[g.tag == '코스피'].iloc[0][k], 1) for k in ('IS', 'OOS', 'mdd')],
             'ALL': [f(g[g.tag == '코스피+코스닥'].iloc[0][k], 1) for k in ('IS', 'OOS', 'mdd')]}
            for (r, h), g in v.groupby(['round', 'hyp'], sort=False)]
X['exits'] = by_sys(B[B['round'].between(43, 54)], ['S1', 'VCP'])
X['size'] = by_sys(B[B['round'].between(55, 62)], ['v5', 'S1', 'VCP'])
w2 = B[B['round'].between(34, 42)]
X['w2'] = {'n': len(w2), 'mdd_lo': f(w2['mdd'].min(), 1), 'mdd_hi': f(w2['mdd'].max(), 1),
           'oos_med': f(w2['OOS'].median(), 1)}
mom = Cc[Cc['round'] == 75]
X['mom'] = rows(mom, ['tag', 'cagr', 'IS', 'OOS', 'mdd']) + rows(Cc[Cc['round'] == 75.5], ['tag', 'cagr', 'IS', 'OOS', 'mdd'])
idx = Cc[Cc['sys'] == 'IDX']
X['kospi'] = rows(idx, ['tag', 'cagr', 'IS', 'OOS', 'mdd'])
X['bail'] = rows(Cc[Cc['round'] == 73], ['tag', 'cagr', 'IS', 'OOS', 'mdd'])
X['v5s'] = rows(Cc[Cc['round'] == 74], ['tag', 'cagr', 'IS', 'OOS', 'mdd'])

# 후보 + 견고성
cand = Dd[Dd['round'] == 76]
X['cand'] = rows(cand, ['sys', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'expR', 'q', 'sqn', 'top10', 'rar', 'r3', 'last12', 'kq_pnl'])
rob = {}
for _, r in Dd[Dd['round'].isin([77, 78, 79])].iterrows():
    key = r['hyp']
    rob.setdefault(key, {})[r['tag']] = [f(r['cagr'], 1), f(r['IS'], 1), f(r['OOS'], 1), f(r.get('beat'), 0)]
X['rob'] = rob
X['nb'] = [{'tag': r['tag'], 'cagr': f(r['cagr'], 1), 'IS': f(r['IS'], 1), 'OOS': f(r['OOS'], 1), 'mdd': f(r['mdd'], 1)}
           for _, r in Dd[Dd['round'] == 80].iterrows()]
X['nb_s1'] = [{'sys': r['sys'], 'tag': r['tag'], 'cagr': f(r['cagr'], 1), 'IS': f(r['IS'], 1), 'OOS': f(r['OOS'], 1), 'mdd': f(r['mdd'], 1)}
              for _, r in Dd[Dd['round'] == 81].iterrows()]
X['mkt'] = [{'sys': r['hyp'], 'tag': r['tag'], 'cagr': f(r['cagr'], 1), 'IS': f(r['IS'], 1), 'OOS': f(r['OOS'], 1), 'mdd': f(r['mdd'], 1)}
            for _, r in Dd[Dd['round'] == 82].iterrows()]
X['er'] = [{'sys': r['sys'], 'tag': r['tag'], 'e': f(r['cagr']), 'rnd': f(r['IS'])} for _, r in Dd[Dd['round'] == 83].iterrows()]

# 혼합 · 몬테카를로 · 다중검정
corr = E[E['tag'] == '일간 수익 상관'].iloc[0]['note']
short = lambda k: k.split(' (')[0]
X['corr'] = {short(a): {short(b): round(v, 2) for b, v in d.items()} for a, d in corr.items()}
X['mix'] = rows(E[E['round'].between(84, 88) & E['cagr'].notna()], ['round', 'tag', 'cagr', 'IS', 'OOS', 'mdd', 'last12', 'ratio'])
X['mc'] = rows(E[E['round'] == 89], ['tag', 'p_loss1y', 'med1y', 'p5_1y', 'mdd_p95'])
m = E[E['round'] == 91].iloc[0]
X['multi'] = {k: int(m[k]) for k in ('n', 'IS_up', 'OOS_up', 'both', 'both_mdd_ok')}
X['rho_all'] = f(E[E['round'] == 90].iloc[0]['rho']) if (E['round'] == 90).any() else 0.64
X['pick'] = rows(E[E['round'] == 93], ['tag', 'pick', 'IS', 'OOS', 'oos_pct', 'rho'])

# 곡선 (주간 표본, 1배 기준) + v5 70 / VCP* 30 월간 재조정
keys = {'v5': 'v5 (현행)', 'vcp': 'VCP (현행)', 'vcps': 'VCP* (30주선 지수 + 첫 조정 ≤35%)', 's1n': 'S1-N (신고가-신저가 20일 + 3R 본전)'}
df = pd.DataFrame({k: CV[v] for k, v in keys.items()}).ffill()
r = df.pct_change().fillna(0)
mix, eq, w = [], 1.0, {'v5': .7, 'vcps': .3}
hold = dict(w); last_m = None
for d, row in r.iterrows():
    if last_m is not None and d.month != last_m:
        tot = sum(hold.values()); hold = {k: tot * w[k] for k in w}
    last_m = d.month
    hold = {k: hold[k] * (1 + row[k]) for k in hold}
    mix.append(sum(hold.values()))
df['mix'] = mix
df = df / df.iloc[0]
wk = df.resample('W-FRI').last().dropna()
X['curve'] = {'d': [d.strftime('%Y-%m-%d') for d in wk.index], **{k: [round(x, 4) for x in wk[k]] for k in wk.columns}}

J = json.load(open('../docs/data10.json', encoding='utf-8'))
J['book2'] = X
json.dump(J, open('../docs/data10.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok', {k: (len(v) if hasattr(v, '__len__') else v) for k, v in X.items()})
