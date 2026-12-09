"""반대 논리 R1: 네이버(NXT 통합 20:00) 종가 vs 야후(KRX 15:30) 종가. SIM_ALTSRC=0/1 두 번 실행해 비교. 결과 b4_r1src_{0|1}.pkl"""
import os, sys
from f_lib import *
sys.stdout.reconfigure(encoding='utf-8')
alt = os.environ.get('SIM_ALTSRC', '0')
co, rs = run_old(); out = {'OLD': summarize(co)}
for k, r in rs.items():
    out[k] = summarize(r['curve']); tr = pd.DataFrame(r['trades'], columns=['t0', 't1', 'j', 'r', 'pnl', 'e', 'x'])
    tr['date'] = DATES[tr.t0.astype(int)]; tr['code'] = [CODES[int(j)] for j in tr.j]; out[k + '_trades'] = tr
pd.to_pickle(out, f'b4_r1src_{alt}.pkl')
print(alt, {k: (v['cagr'], v['IS'], v['OOS'], v['mdd']) for k, v in out.items() if isinstance(v, dict)})
