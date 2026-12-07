# 재무 결합(fin_*) · 뉴스·공시(news_*) 결과 → docs/data10.json['fin'], ['news']
import json, math
import pandas as pd, numpy as np

def f(v, d=2):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return None if (math.isnan(v) or math.isinf(v)) else round(v, d)
def rows(df, cols, txt=('strat', 'filt', 'part', 'tag')):
    return [{c: (r[c] if c in txt else f(r[c])) for c in cols if c in r} for _, r in df.iterrows()]
C = ['strat', 'filt', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'q', 'top10']

# ---------- 재무 ----------
R = pd.read_pickle('fin_rounds.pkl'); RL = pd.read_pickle('fin_relearn.pkl'); CV = pd.read_pickle('fin_curves.pkl')
X = {}
X['parts'] = {k: int(v) for k, v in R.part.value_counts().sort_index().items()}; X['n_total'] = len(R) + len(RL)
A = R[R.part == 'A']
X['single'] = {s: rows(A[A.strat == s].sort_values('IS', ascending=False), C) for s in ('v5', 'VCP-W', 'S1')}
X['D'] = rows(R[R.part == 'D'].sort_values('IS', ascending=False).head(12), C)
X['F'] = rows(R[(R.part == 'F')].sort_values('IS', ascending=False).head(12), C)
X['R1'] = rows(RL[RL.part == 'R1'], C + ['q_IS', 'q_OOS', 'kq_pnl'] + [f'y{y}' for y in range(2017, 2027)])
X['mix'] = rows(RL[RL.part == 'R5'], ['filt', 'cagr', 'IS', 'OOS', 'mdd', 'ratio', 'worst_year'])
G = pd.concat([R[R.part == 'G'], RL[RL.part.isin(['R3', 'R4'])]])
def plc(label, actual, mask):
    g = G[mask]; return {'tag': label, 'act': actual, 'n': len(g), 'mean': f(g.cagr.mean()), 'max': f(g.cagr.max()), 'beat': int((g.cagr < actual).sum())}
X['placebo'] = [plc('VCP-W + 매출 증가', 15.34, G.filt.str.contains('매출 증가, 통과율') | ((G.part == 'R4'))),
                plc('S1 + 영업이익 +20%', 20.71, G.filt.str.contains('영업이익 +20%', regex=False)),
                plc('S1 + 영업이익 증가 (코스닥만)', 17.51, G.filt.str.contains('코스닥만 플라시보')),
                plc('S1 + 영업현금흐름 흑자', 11.15, G.filt.str.contains('영업현금흐름 흑자, 통과율'))]
H = R[R.part == 'H']
X['rob'] = rows(H[~H.filt.str.startswith('이웃')], C)
X['nb'] = rows(pd.concat([H[(H.strat == 'S1') & H.filt.str.contains('이웃 영업이익')], RL[RL.part == 'R2']]), C)
keys = {'v5': 'v5', 'vcpw': 'VCP-W', 'vcpf': 'VCP-WF2 (매출 증가 + 영업흑자)', 's1': 'S1', 's1f': 'S1-F20 (영업이익 +20%)',
        'mix0': 'MIX 현행 v5 70 + VCP-W 30', 'mix': 'MIX v5 70 + VCP-WF2 30'}
df = pd.DataFrame({k: CV[v] for k, v in keys.items()}).ffill().dropna(); df = df / df.iloc[0]
wk = df.resample('W-FRI').last().dropna()
X['curve'] = {'d': [d.strftime('%Y-%m-%d') for d in wk.index], **{k: [round(x, 4) for x in wk[k]] for k in wk.columns}}

# ---------- 뉴스 ----------
N = pd.read_pickle('news_rounds.pkl'); NC = pd.read_pickle('news_confirm.pkl'); ES = pd.read_pickle('news_eventstudy.pkl'); TOP = pd.read_pickle('news_top.pkl')
Y = {'parts': {k: int(v) for k, v in N.part.value_counts().sort_index().items()}, 'n_total': len(N) + len(NC)}
e = ES[(ES['구분'] == '전체') & (ES['시장'] == '전체') & ~ES['유형'].str.startswith('PEAD')].sort_values('+20일')
ecols = ['유형', 'n', '사전 20일', '반응 0일', '+1일', '+5일', '+20일', '+60일', '+20일 t']
Y['es'] = [{c: (r[c] if c == '유형' else f(r[c])) for c in ecols} for _, r in e.iterrows()]
p = ES[(ES['구분'] == '전체') & (ES['유형'].str.startswith('PEAD') | ES['유형'].str.startswith('영문'))]
Y['es2'] = [{c: (r[c] if c == '유형' else f(r[c])) for c in ecols} for _, r in p.iterrows()]
Y['base'] = {'+1일': -0.14, '+5일': -0.14, '+20일': -0.16, '+60일': -0.33}
for part in ('NA', 'NB'):
    d = N[N.part == part]
    Y[part] = {'n': len(d), 'both': int(((d.IS > 0) & (d.OOS > 0)).sum()), 'top': rows(d.sort_values('IS', ascending=False).head(10), C)}
Y['NC'] = rows(N[N.part == 'NC'], C)
Y['ND'] = rows(N[N.part == 'ND'].sort_values('IS', ascending=False).head(8), C)
Y['NE'] = rows(N[N.part == 'NE'].sort_values('IS', ascending=False).head(8), C)
val = []
for _, r in TOP.iterrows():
    tag = f'{r.strat} | {r.filt}'; fp = N[(N.part == 'NF') & (N.strat == tag)]; g = N[N.part.isin(['NG', 'NH']) & (N.strat == tag)]
    if not len(fp): continue
    lt = g[g.filt == '하루 더 늦게']; ks = g[g.filt == '코스피만']
    val.append({'tag': tag, 'cagr': f(r.cagr), 'IS': f(r.IS), 'OOS': f(r.OOS), 'mdd': f(r.mdd), 'pl_mean': f(fp.cagr.mean()), 'beat': int((fp.cagr < r.cagr).sum()),
                'late': f(lt.cagr.iloc[0]) if len(lt) else None, 'ks': f(ks.cagr.iloc[0]) if len(ks) else None})
Y['val'] = val
Y['conf'] = rows(NC, ['part', 'filt', 'cagr', 'IS', 'OOS', 'mdd', 'ratio'])

J = json.load(open('../docs/data10.json', encoding='utf-8'))
J['fin'] = X; J['news'] = Y
json.dump(J, open('../docs/data10.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok', X['n_total'], Y['n_total'], X['placebo'], len(X['curve']['d']))
