import pandas as pd, numpy as np, glob, os, sys, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(__file__))
from engine import load, segments, ind, simulate, summarize, DATA
from strategies import BUY

U = pd.read_csv(os.path.join(DATA, '..', 'universe.csv'), dtype={'Code': str})
mk = dict(zip(U.Code, U.Market))
idx = {}
for k, f in [('KOSPI', 'KS11'), ('KOSDAQ', 'KQ11')]:
    x = pd.read_csv(f'{DATA}/{f}.csv', parse_dates=['Date'], index_col='Date')
    idx[k] = (x.Close > x.Close.rolling(60).mean())  # market filter: index above its 60MA


def ex_ma(n):
    def f(d, i, s, _c={}):
        return d.Close.values[i] < d[f'ma{n}'].values[i]
    return f

EXITS = {
    'A_단타(-3%/+5%/3일)': dict(stop_pct=0.03, target_pct=0.05, max_days=3),
    'B_스윙(-6%,20선이탈)': dict(stop_pct=0.06, exit=20, max_days=60),
    'C_추세(-10%,60선이탈)': dict(stop_pct=0.10, exit=60, max_days=250),
    'D_고정(-6%/+12%/20일)': dict(stop_pct=0.06, target_pct=0.12, max_days=20),
}

rows = []; trades_all = []; fwd = []; base_fwd = []
rng = np.random.default_rng(1)
codes = [os.path.basename(f)[:-4] for f in glob.glob(f'{DATA}/*.csv') if os.path.basename(f)[0].isdigit()]
for ci, code in enumerate(codes):
    try:
        raw = load(code)
    except Exception:
        continue
    mf = idx[mk.get(code, 'KOSPI')]
    for seg in segments(raw):
        d = ind(seg).iloc[240:]  # need ma240
        if len(d) < 100:
            continue
        mfilt = mf.reindex(d.index).ffill().fillna(False).values
        C = d.Close.values
        f5 = np.r_[C[5:] / C[:-5] - 1, [np.nan] * 5]; f20 = np.r_[C[20:] / C[:-20] - 1, [np.nan] * 20]
        # baseline: random 3% of days
        rs = rng.random(len(d)) < 0.03
        for i in np.where(rs)[0]:
            base_fwd.append((d.index[i], f5[i], f20[i], mfilt[i]))
        sigsets = {name: fn(d) for name, fn in BUY.items()}
        sigsets['R_무작위'] = (np.sort(rng.choice(len(d), size=max(1, len(d) // 40), replace=False)), {})
        for name, (sig, extra) in sigsets.items():
            for i in sig:
                fwd.append((name, d.index[i], f5[i], f20[i], mfilt[i]))
            for ename, ec in EXITS.items():
                for filt in (False, True):
                    s = sig[mfilt[sig]] if filt else sig
                    if len(s) == 0:
                        continue
                    kw = dict(stop_pct=ec['stop_pct'], target_pct=ec.get('target_pct'), max_days=ec['max_days'])
                    if 'exit' in ec:
                        n = ec['exit']; ma = d[f'ma{n}'].values
                        kw['exit_fn'] = (lambda dd, i, s0, ma=ma, C=C: C[i] < ma[i])
                    pos = {v: k for k, v in enumerate(sig)}
                    sel = [pos[v] for v in s]
                    if 'stop_px' in extra and ename != 'A_단타(-3%/+5%/3일)':
                        sp = extra['stop_px'].values[s]
                        # use the tighter of chart stop and pct stop? keep chart stop but cap risk at 10%
                        ep = C[s] if 'entry_px' not in extra else extra['entry_px'].values[s]
                        sp = np.maximum(sp, ep * (1 - 0.10))
                        kw['stop_px'] = sp
                    if 'entry_px' in extra:
                        kw['entry_px'] = extra['entry_px'].values[s]
                    tr = simulate(d, s, **kw)
                    for t in tr:
                        t.update(rule=name, exit_cfg=ename, mfilter=filt, code=code)
                    trades_all += tr
    if ci % 100 == 0:
        print(ci, len(trades_all), flush=True)

T = pd.DataFrame(trades_all)
T.to_pickle(os.path.join(DATA, '..', 'trades.pkl'))
F = pd.DataFrame(fwd, columns=['rule', 'date', 'f5', 'f20', 'mf'])
F.to_pickle(os.path.join(DATA, '..', 'fwd.pkl'))
B = pd.DataFrame(base_fwd, columns=['date', 'f5', 'f20', 'mf'])
B.to_pickle(os.path.join(DATA, '..', 'base.pkl'))
print('saved', len(T), len(F), len(B))
