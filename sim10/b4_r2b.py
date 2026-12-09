"""2차 이어서: R8 유니버스 분리 4 + R10 실행 지연 4 → b4_r2.pkl에 추가"""
import sys
from f_lib import *
from f_lib import _go
sys.stdout.reconfigure(encoding='utf-8')
R = pd.read_pickle('b4_r2.pkl'); RES = []
def add(part, name, c, **kw):
    s = summarize(c); RES.append(dict(part=part, name=name, cagr=s['cagr'], IS=s['IS'], OOS=s['OOS'], mdd=s['mdd'], sr=s['sr'], worst=s['worst_year'], **kw))
TOP400 = np.isin(CODES, list(pd.read_pickle(os.path.join(engine10.HERE, 'prices10.pkl')).keys()))
for stn, (m, w) in OLD.items():
    for un, msk in (('현재 코스피 상위 400', TOP400), ('그 밖 (나머지·상장폐지)', ~TOP400)):
        sp = dict(m[0]); sp['order'] = sp['order'] & msk[None, :]
        r = _go((sp, m[1], m[2]), SEED0); add('R8', f'{stn} · {un}', r['curve'], strat=stn, n=r['n'])
sp5, K5, f5 = OLD['v5'][0]
def run_spec(sp, extra=None):
    sp = dict(sp); o = sp.pop('order'); sc = sp.pop('score'); kind = sp.pop('kind')
    spec = S(o, sc, kind, **{k: v for k, v in sp.items() if k in ('hold', 'lvl', 'stop', 'tgt', 'maxd', 'exit_ma')})
    if extra: spec.update(extra)
    engine10.SEED = SEED0; r = run(spec, K5, f5, max_part=0.01, record=True, lot=True); engine10.SEED = SEED; return r
for nm, sp, ex in (('다음 날 시가 청산 (기준)', dict(sp5), None),
                   ('시가 놓침 → 시가·종가 평균', dict(sp5, hold='nx'), dict(xmode='half', xp=0)),
                   ('시가 놓침 → 다음 날 종가', dict(sp5, hold='next_close'), None),
                   ('종가 동시호가 놓침 → 다음 날 시가 매수·당일 종가 매도', dict(sp5, order=P(sp5['order'].astype(float)).astype(bool), score=P(sp5['score']), kind='open', hold='day'), None)):
    r = run_spec(sp, ex); add('R10', f'v5 {nm}', r['curve'], n=r['n'])
R['res'] = pd.concat([R['res'], pd.DataFrame(RES)], ignore_index=True); pd.to_pickle(R, 'b4_r2.pkl')
print(pd.DataFrame(RES)[['name', 'cagr', 'IS', 'OOS', 'mdd']].to_string(index=False)); print('total', len(R['res']))
