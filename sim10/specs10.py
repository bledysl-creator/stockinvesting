"""10년 시뮬레이션 전략 정의 + 500개 실험 격자"""
import numpy as np
from engine10 import *

P = lambda x: shift(x, 1)
NAN = np.full((T, N), np.nan)


def S(order, score, kind, hold, lvl=None, stop=None, tgt=None, maxd=1, exit_ma=None, fam='', name=''):
    return dict(order=np.nan_to_num(order, nan=0).astype(bool), score=score, kind=kind, hold=hold, lvl=lvl, stop=stop, tgt=tgt,
                maxd=maxd, exit_ma=exit_ma, fam=fam, name=name)


# 종가 진입형 청산 옵션
def close_exit(ex):
    return {'next_open': dict(hold='next_open'), 'next_close': dict(hold='next_close'),
            'nd5': dict(hold='nd', maxd=5), 'nd3': dict(hold='nd', maxd=3), 'nd2': dict(hold='nd', maxd=2),
            'ma20': dict(hold='ma', maxd=60, exit_ma=MA[20]), 'ma60': dict(hold='ma', maxd=250, exit_ma=MA[60])}[ex]


def closebet(hh=20, volx=1.5, body=0.02, ex='next_open'):
    o = (Cl > P(HH[hh])) & (V >= volx * P(VMA20)) & (BODY >= body) & (CLV >= 0.7)
    stop = Cl * 0.9 if ex in ('ma20', 'ma60', 'nd5') else None
    return S(o, V / P(VMA20), 'close', stop=stop, fam='A 종가베팅(돌파+거래량)', name=f'종가베팅 hh{hh} v{volx} b{body} →{ex}', **close_exit(ex))


def vb_close(k=0.5, trend='ma5', ex='next_open'):
    lvl = O + k * P(RNG)
    o = Cl > lvl
    if trend == 'ma5': o &= (Cl > MA[5]) & (P(Cl) > P(MA[5]))
    if trend == 'ma20': o &= Cl > MA[20]
    return S(o, Cl / lvl - 1, 'close', fam='B 변동성돌파 확정(종가)', name=f'변동성돌파확정 k{k} {trend} →{ex}', **close_exit(ex))


def vb_intraday(k=0.5, trend=False, ex='day'):
    lvl = O + k * P(RNG)
    o = np.ones((T, N), bool)
    if trend: o &= P(Cl) > P(MA[5])
    return S(o, -(k * P(RNG) / O), 'stop', hold=ex, lvl=lvl, fam='C 변동성돌파 장중', name=f'변동성돌파장중 k{k} tr{trend} →{ex}')


def gapgo(g=0.02, st=0.02, ex='day'):
    return S(GAP >= g, GAP, 'open', hold=ex, stop=O * (1 - st), fam='D 갭앤고', name=f'갭앤고 g{g} s{st} →{ex}')


def prevhigh(trend=True, st=0.02, ex='day'):
    o = np.ones((T, N), bool)
    if trend: o &= (P(Cl) > P(MA[20])) & (P(MA[20]) > P(MA[60]))
    lvl = P(H)
    return S(o, -(lvl / P(Cl) - 1), 'stop', hold=ex, lvl=lvl, stop=lvl * (1 - st), fam='E 전일고가 돌파', name=f'전일고가돌파 tr{trend} s{st} →{ex}')


def ma_pullback(m=5, ex='day'):
    o = (P(MA[5]) > P(MA[20])) & (P(MA[20]) > P(MA[60])) & (P(Cl) > P(MA[m]))
    lvl = P(MA[m]); kw = dict(hold='nd', maxd=5) if ex == 'nd5' else dict(hold=ex)
    return S(o, P(Cl) / P(MA[60]), 'limit', lvl=lvl, stop=lvl * 0.97, fam='F 이평선 눌림', name=f'{m}일선눌림 →{ex}', **kw)


def disparity(th=-0.08, ex='next_open'):
    o = (P(DISP20) <= th) & (P(Cl) > P(MA[120]))
    kw = {'next_open': dict(hold='next_open'), 'nd5': dict(hold='nd', maxd=5), 'nd10': dict(hold='nd', maxd=10)}[ex]
    return S(o, -P(DISP20), 'open', stop=O * 0.93, fam='G 이격도 과매도', name=f'이격과매도 {th} →{ex}', **kw)


def hwangbong(ex='day'):
    bull = Cl > O
    o = P(bull) & shift(bull, 2) & ~shift(bull, 3) & (P(V) > P(VMA20))
    kw = dict(hold='nd', maxd=5) if ex == 'nd5' else dict(hold=ex)
    return S(o, P(RET), 'open', stop=O * 0.97, fam='H 황봉', name=f'황봉 →{ex}', **kw)


def gapdown(g=0.02, ex='day'):
    o = (GAP <= -g) & (P(Cl) > P(MA[60]))
    return S(o, -GAP, 'open', hold=ex, stop=O * 0.97, fam='I 갭하락 반등', name=f'갭하락반등 g{g} →{ex}')


def refhalf(ex='day'):
    p = lambda x: P(x)
    ref = (p(V) >= 2 * p(VMA20)) & (p(BODY) >= 0.05) & (p(Cl) >= p(HH[20]) * 0.99) & (p(UPW) < p(BODY) / 2)
    lvl = p(Cl) - (p(Cl) - p(O)) / 2
    kw = dict(hold='nd', maxd=5) if ex == 'nd5' else dict(hold=ex)
    return S(ref, p(V) / p(VMA20), 'limit', lvl=lvl, stop=p(O) * 0.98, fam='J 기준봉 1/2', name=f'기준봉절반 →{ex}', **kw)


def aligned(ex='next_open'):
    o = (MA[5] > MA[20]) & (MA[20] > MA[60]) & (Cl > MA[5])
    return S(o, Cl / shift(Cl, 20) - 1, 'close', fam='K 정배열 종가매수', name=f'정배열종가 →{ex}', **close_exit(ex))


def swing(entry='S1', ex='ma60'):
    if entry == 'S1':
        o = (Cl > P(HH[60])) & (V >= 2 * P(VMA20)) & (BODY >= 0.03) & (CLV >= 0.7)
    else:
        o = (MA[5] > MA[60]) & (P(MA[5]) <= P(MA[60])) & (MA[60] >= shift(MA[60], 5) * 0.995) & (Cl > MA[60])
    return S(o, V / P(VMA20), 'close', stop=Cl * 0.9, fam='L 룰북 스윙(12년 백테스트)', name=f'스윙 {entry} →{ex}이탈', **close_exit(ex))


def my(volx=1.5, ex='next_open'):
    a = closebet(20, volx, 0.02, 'next_open'); b = vb_close(0.5, 'ma5', 'next_open')
    o = a['order'] | b['order']
    sc = np.where(a['order'], 1000 + np.nan_to_num(a['score']), np.nan_to_num(b['score']))
    return S(o, sc, 'close', fam='M MY 매매법(1년 결과)', name=f'MY v{volx} →{ex}', **close_exit(ex))


def grid():
    specs = []
    for hh in (20, 60):
        for vx in (1.5, 2, 3):
            for b in (0.02, 0.03):
                for ex in ('next_open', 'next_close', 'nd5', 'ma20'):
                    specs.append(lambda hh=hh, vx=vx, b=b, ex=ex: closebet(hh, vx, b, ex))
    for k in (0.3, 0.5, 0.7):
        for tr in ('none', 'ma5', 'ma20'):
            for ex in ('next_open', 'next_close', 'nd3'):
                specs.append(lambda k=k, tr=tr, ex=ex: vb_close(k, tr, ex))
    for k in (0.3, 0.5, 0.7):
        for tr in (False, True):
            for ex in ('day', 'next_open'):
                specs.append(lambda k=k, tr=tr, ex=ex: vb_intraday(k, tr, ex))
    for g in (0.01, 0.02, 0.03):
        for st in (0.02, 0.03):
            for ex in ('day', 'next_open'):
                specs.append(lambda g=g, st=st, ex=ex: gapgo(g, st, ex))
    for tr in (False, True):
        for st in (0.02, 0.03):
            for ex in ('day', 'next_open'):
                specs.append(lambda tr=tr, st=st, ex=ex: prevhigh(tr, st, ex))
    for m in (5, 20):
        for ex in ('day', 'next_open', 'nd5'):
            specs.append(lambda m=m, ex=ex: ma_pullback(m, ex))
    for th in (-0.05, -0.08, -0.10):
        for ex in ('next_open', 'nd5', 'nd10'):
            specs.append(lambda th=th, ex=ex: disparity(th, ex))
    for ex in ('day', 'next_open', 'nd5'):
        specs.append(lambda ex=ex: hwangbong(ex))
    for g in (0.02, 0.03):
        for ex in ('day', 'next_open'):
            specs.append(lambda g=g, ex=ex: gapdown(g, ex))
    for ex in ('day', 'next_open', 'nd5'):
        specs.append(lambda ex=ex: refhalf(ex))
    for ex in ('next_open', 'nd5'):
        specs.append(lambda ex=ex: aligned(ex))
    for en in ('S1', 'S6'):
        for ex in ('ma60', 'ma20'):
            specs.append(lambda en=en, ex=ex: swing(en, ex))
    for vx in (1.5, 2):
        for ex in ('next_open', 'nd2'):
            specs.append(lambda vx=vx, ex=ex: my(vx, ex))
    runs = []
    for i, f in enumerate(specs):
        for mf in ('none', 'ma20', 'ma60'):
            runs.append((i, 5, mf))
    nA, nB = 48, 27
    myidx = list(range(len(specs) - 4, len(specs)))
    for i in myidx:
        for K in (3, 10):
            for mf in ('none', 'ma20', 'ma60'):
                runs.append((i, K, mf))
    for i in list(range(nA)) + list(range(nA, nA + nB)):
        runs.append((i, 3, 'ma20'))
    return specs, runs[:500]
