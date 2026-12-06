"""Backtest engine for chart-timing rules learned from the books.
Daily OHLCV (KRX). Signals at day t close. Entry: close of t (종가베팅) unless strategy gives limit price.
Exits checked from t+1: stop (intraday low), target (intraday high), indicator exit (at close), time stop.
Cost: 0.3% round trip (commission+tax+slippage).
"""
import pandas as pd, numpy as np, os, glob

DATA = os.path.join(os.path.dirname(__file__), 'data')
COST = 0.003


def load(code):
    d = pd.read_csv(f'{DATA}/{code}.csv', parse_dates=['Date'], index_col='Date')
    d = d[['Open', 'High', 'Low', 'Close', 'Volume']].astype(float)
    d = d[(d.Volume > 0) & (d.Open > 0)]
    return d


def segments(d):
    """split on probable splits/data breaks (|ret|>32%) so they never cross a trade"""
    r = d.Close.pct_change().abs()
    brk = np.where(r > 0.32)[0]
    edges = [0] + list(brk) + [len(d)]
    for a, b in zip(edges[:-1], edges[1:]):
        if b - a > 300:
            yield d.iloc[a:b]


def ind(d):
    d = d.copy()
    for n in (5, 10, 20, 60, 120, 240):
        d[f'ma{n}'] = d.Close.rolling(n).mean()
    d['vma5'] = d.Volume.rolling(5).mean()
    d['vma20'] = d.Volume.rolling(20).mean()
    d['hh60'] = d.High.rolling(60).max().shift(1)
    d['ll60'] = d.Low.rolling(60).min().shift(1)
    d['hh120'] = d.High.rolling(120).max().shift(1)
    d['vmax120'] = d.Volume.rolling(120).max().shift(1)
    d['body'] = (d.Close - d.Open) / d.Open
    d['ret'] = d.Close.pct_change()
    rng = (d.High - d.Low).replace(0, np.nan)
    d['clv'] = (d.Close - d.Low) / rng  # 1 = close at high
    d['upwick'] = (d.High - d[['Open', 'Close']].max(axis=1)) / d.Open
    return d


def simulate(d, sig_idx, stop_pct=None, stop_px=None, target_pct=None,
             exit_fn=None, max_days=60, entry_px=None):
    """sig_idx: integer positions of signal days. One position per stock at a time.
    stop_px/entry_px: optional arrays aligned with sig_idx. exit_fn(d, i) -> bool exit at close of day i."""
    O, H, L, C = d.Open.values, d.High.values, d.Low.values, d.Close.values
    out = []
    busy_until = -1
    for k, s in enumerate(sig_idx):
        if s <= busy_until or s >= len(d) - 1:
            continue
        ep = C[s] if entry_px is None else entry_px[k]
        if not np.isfinite(ep) or ep <= 0:
            continue
        sp = None
        if stop_px is not None and np.isfinite(stop_px[k]):
            sp = stop_px[k]
        elif stop_pct is not None:
            sp = ep * (1 - stop_pct)
        tp = ep * (1 + target_pct) if target_pct else None
        xi, xp, why = None, None, None
        for i in range(s + 1, min(s + 1 + max_days, len(d))):
            if sp is not None and L[i] <= sp:
                xi, xp, why = i, min(O[i], sp), 'stop'; break
            if tp is not None and H[i] >= tp:
                xi, xp, why = i, max(O[i], tp), 'target'; break
            if exit_fn is not None and exit_fn(d, i, s):
                xi, xp, why = i, C[i], 'rule'; break
        if xi is None:
            xi = min(s + max_days, len(d) - 1); xp, why = C[xi], 'time'
        out.append(dict(entry_date=d.index[s], exit_date=d.index[xi], entry=ep, exit=xp,
                        ret=xp / ep - 1 - COST, days=xi - s, why=why))
        busy_until = xi
    return out


def summarize(trades, label=''):
    if len(trades) == 0:
        return dict(rule=label, n=0)
    t = pd.DataFrame(trades)
    r = t.ret
    pf = r[r > 0].sum() / max(1e-9, -r[r <= 0].sum())
    return dict(rule=label, n=len(t), win=round((r > 0).mean() * 100, 1),
                avg=round(r.mean() * 100, 2), med=round(r.median() * 100, 2),
                pf=round(pf, 2), avg_win=round(r[r > 0].mean() * 100, 2),
                avg_loss=round(r[r <= 0].mean() * 100, 2), days=round(t.days.mean(), 1))
