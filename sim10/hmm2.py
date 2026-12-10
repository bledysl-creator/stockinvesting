"""2상태 정규 HMM (Zucchini·MacDonald 4장 EM, 5장 전향 확률). 실시간용: 전향(filtering) 확률만 사용."""
import numpy as np
from math import sqrt, pi
def _dens(x, mu, sd):
    return np.exp(-0.5 * ((x[:, None] - mu) / sd) ** 2) / (sd * sqrt(2 * pi))
def forward(x, mu, sd, G, d0):
    P = _dens(x, mu, sd); a = np.empty((len(x), 2)); c = np.empty(len(x)); v = d0 * P[0]
    for t in range(len(x)):
        if t: v = (a[t - 1] @ G) * P[t]
        c[t] = v.sum(); a[t] = v / c[t]
    return a, c, P
def fit(x, init=None, iters=60, tol=1e-6):
    if init is None:
        q = np.abs(x) > np.median(np.abs(x)); mu = np.array([x[~q].mean(), x[q].mean()]); sd = np.array([x[~q].std(), x[q].std()])
        G = np.array([[0.97, 0.03], [0.05, 0.95]]); d0 = np.array([0.5, 0.5])
    else: mu, sd, G, d0 = (np.array(z, float).copy() for z in init)
    ll0 = -np.inf
    for _ in range(iters):
        a, c, P = forward(x, mu, sd, G, d0)
        b = np.empty_like(a); b[-1] = 1
        for t in range(len(x) - 2, -1, -1): b[t] = (G @ (P[t + 1] * b[t + 1])) / c[t + 1]
        g = a * b; g /= g.sum(1, keepdims=True)
        xi = (a[:-1, :, None] * G[None] * (P[1:] * b[1:])[:, None, :]) / c[1:, None, None]
        G = xi.sum(0); G /= G.sum(1, keepdims=True); d0 = g[0]
        w = g.sum(0); mu = (g * x[:, None]).sum(0) / w; sd = np.sqrt((g * (x[:, None] - mu) ** 2).sum(0) / w).clip(1e-3)
        ll = np.log(c).sum()
        if ll - ll0 < tol: break
        ll0 = ll
    o = np.argsort(sd); return mu[o], sd[o], G[np.ix_(o, o)], d0[o]   # 0 = calm (작은 분산)
def p_calm_series(x, warm=500, every=21):
    """x: 일간 수익 배열. t일 값 = t일까지 자료로 계산한 calm 확률 (warm 이전 NaN)."""
    out = np.full(len(x), np.nan); par = None; a_last = None
    for t in range(warm, len(x)):
        if par is None or (t - warm) % every == 0:
            par = fit(x[:t + 1], init=par, iters=60 if par is None else 15)
            a, _, _ = forward(x[:t + 1], *par); a_last = a[-1]
        else:
            mu, sd, G, d0 = par; v = (a_last @ G) * _dens(x[t:t + 1], mu, sd)[0]; a_last = v / v.sum()
        out[t] = a_last[0]
    return out
