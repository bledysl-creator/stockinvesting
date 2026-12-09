"""2차 보충 R8b: 미래 정보 편향 판별 — '그 시점' 시총 순위 기준 유니버스로 v5·VCP 재실행 + 거래당 수익 비교"""
import sys
from f_lib import *
from f_lib import _go
sys.stdout.reconfigure(encoding='utf-8')
R = pd.read_pickle('b4_r2.pkl'); RES = []
def add(part, name, c, **kw):
    s = summarize(c); RES.append(dict(part=part, name=name, cagr=s['cagr'], IS=s['IS'], OOS=s['OOS'], mdd=s['mdd'], sr=s['sr'], worst=s['worst_year'], **kw))
TOP400 = np.isin(CODES, list(pd.read_pickle(os.path.join(engine10.HERE, 'prices10.pkl')).keys()))
SH = np.array([float(SHARES.get(c) or np.nan) for c in CODES]); MC = np.where(KSM[None, :] & np.isfinite(Cl), Cl * SH[None, :], np.nan)
MC20 = pd.DataFrame(MC).rolling(20, min_periods=5).mean().to_numpy()            # 20일 평균 시총 (그 시점 정보)
RK = pd.DataFrame(MC20).rank(axis=1, ascending=False).to_numpy()
# 1) 거래당 수익: 기준 실행의 거래를 '현재 상위 400 여부'와 '그 시점 순위'로 나눠 비교
co, rs = run_old()
for k, r in rs.items():
    tr = pd.DataFrame(r['trades'], columns=['t0', 't1', 'j', 'r', 'pnl', 'e', 'x']); tr['now400'] = TOP400[tr.j.astype(int)]
    tr['pit_rank'] = RK[tr.t0.astype(int), tr.j.astype(int)]
    g = tr.groupby('now400').r.agg(['count', 'mean']); print(k, '현재 상위 400 여부별 거래', g.round(4).to_dict('index'))
    print(k, '그 시점 순위 분포 (중앙·90%)', np.nanmedian(tr.pit_rank), np.nanquantile(tr.pit_rank, 0.9))
    R.setdefault('extra', {})[f'R8b_trades_{k}'] = tr
# 2) 그 시점 순위 기준 유니버스
for stn, (m, w) in OLD.items():
    for nm, msk in (('그 시점 시총 상위 200', RK <= 200), ('그 시점 시총 상위 400', RK <= 400), ('그 시점 시총 400위 밖', RK > 400),
                    ('그 시점 상위 400 중 현재 상위 400 아님', (RK <= 400) & ~TOP400[None, :])):
        sp = dict(m[0]); sp['order'] = sp['order'] & np.nan_to_num(msk, nan=0).astype(bool)
        r = _go((sp, m[1], m[2]), SEED0); tr = pd.DataFrame(r['trades'], columns=['t0', 't1', 'j', 'r', 'pnl', 'e', 'x'])
        add('R8b', f'{stn} · {nm}', r['curve'], strat=stn, n=len(tr), avg=round(tr.r.mean() * 100, 3) if len(tr) else np.nan)
R['res'] = pd.concat([R['res'], pd.DataFrame(RES)], ignore_index=True); pd.to_pickle(R, 'b4_r2.pkl')
print(pd.DataFrame(RES)[['name', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'avg']].to_string(index=False)); print('total', len(R['res']))
