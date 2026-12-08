"""3차 B5: 퀀트 모멘텀(그레이·보겔) 코스피200 견고성 — 이웃 파라미터·교체 시점·플라시보·연도별·혼합 기여
+ 추세형 가치 수정판(종합 점수 재순위)"""
import time
exec(open('b3_new.py', encoding='utf-8').read().split('# ---------- B1 클레나우 ----------')[0])
OUT = 'b3_qm.pkl'; RES = []; CURV = {}
def save(): pd.to_pickle(pd.DataFrame(RES), OUT); pd.to_pickle(CURV, 'b3_qm_curves.pkl')
src = open('b3_new.py', encoding='utf-8').read()
exec(src.split('# ---------- B2 그레이·보겔 ----------')[1].split("QREB = rebal_days")[0])   # MOM12, FIP, qm_W
def rec2(name, out, **kw):
    d = {k: v for k, v in out.items() if k not in ('curve', 'yearly')}; d.update(name=name, **kw); d.update({f'y{y}': v for y, v in out['yearly'].items()})
    RES.append(d); CURV[name] = out['curve']; print(name, {k: d.get(k) for k in ('cagr', 'IS', 'OOS', 'mdd', 'sr')}, flush=True)
QREB = rebal_days('M', months=(2, 5, 8, 11))
# 이웃
for dec in (0.05, 0.1, 0.15, 0.2, 0.3):
    for half in (0.33, 0.5, 1.0):
        rec2(f'QM 상위{int(dec*100)}% FIP {int(half*100)}%', port_sim(qm_W(KSU, QREB, dec, half, fip=half < 1), QREB), dec=dec, half=half)
save()
# 교체 시점
for ms in ((1, 4, 7, 10), (3, 6, 9, 12), (2, 5, 8, 11)):
    rb = rebal_days('M', months=ms); rec2(f'QM 10% FIP 50% 교체월 {ms}', port_sim(qm_W(KSU, rb), rb))
# 모멘텀 기간
for lb, sk in ((126, 21), (252, 1), (189, 21)):
    m_ = shift(Cl, sk) / shift(Cl, lb) - 1; _MOM = MOM12; MOM12 = m_
    rec2(f'QM 룩백 {lb} 제외 {sk}', port_sim(qm_W(KSU, QREB), QREB)); MOM12 = _MOM
# 플라시보: FIP 대신 무작위로 절반
rng = np.random.default_rng(1); _FIP = FIP.copy(); outs = []
for b in range(10):
    FIP = rng.random((T, N)); r = port_sim(qm_W(KSU, QREB), QREB); outs.append((r['cagr'], r['IS'], r['OOS'], r['mdd']))
FIP = _FIP; outs = np.array(outs)
RES.append(dict(name='QM 상위10% → 무작위 절반 ×10', cagr=outs[:, 0].mean(), IS=outs[:, 1].mean(), OOS=outs[:, 2].mean(), mdd=outs[:, 3].mean(), cagr_sd=outs[:, 0].std()))
print('placebo', outs.mean(0), outs[:, 0].std(), flush=True)
# FIP 역방향(급등형 절반)
FIP = -_FIP; rec2('QM 상위10% → FIP 나쁜(급등형) 절반', port_sim(qm_W(KSU, QREB), QREB)); FIP = _FIP
# 대형 상위 50 제외(삼성·하이닉스 의존 확인), 반도체 제외는 업종 자료 없어 시총 기준
capr = pd.DataFrame(np.where(KSU, CAP if 'CAP' in dir() else Cl * np.array([SHARES[c] for c in CODES])[None, :], np.nan)).rank(axis=1, ascending=False).to_numpy()
rec2('QM 시총 상위 20 제외', port_sim(qm_W(KSU & ~(capr <= 20), QREB), QREB))
# 지수 필터 변형
for n in (100, 150, 200, 250):
    f = kc > pd.Series(kc).rolling(n).mean().to_numpy()
    rec2(f'QM + 코스피 {n}일선', port_sim(qm_W(KSU, QREB, idxf=f), QREB | (f != np.r_[f[0], f[:-1]])))
save()
# 혼합 기여: 기존 혼합(v5 70 + VCP-WF2 30)과 상관·혼합
CUR = pd.read_pickle('fin_curves.pkl'); mixc = CUR['MIX v5 70 + VCP-WF2 30']
qm = CURV['QM + 코스피 200일선']; qm0 = CURV['QM 상위10% FIP 50%']
df = pd.DataFrame({'mix': mixc, 'qm': qm0, 'qmf': qm}).dropna(); r = df.pct_change().dropna()
print('corr', r.corr().round(2).to_dict(), flush=True)
for nm, ser in (('QM', 'qm'), ('QM+200일선', 'qmf')):
    for w in (0.1, 0.2, 0.3):
        port = (1 + (1 - w) * r['mix'] + w * r[ser]).cumprod() * SEED   # 매일 재조정 근사
        rec2(f'혼합 {int((1-w)*100)} + {nm} {int(w*100)}', summarize(port) | {'curve': port})
save()
print('done')
