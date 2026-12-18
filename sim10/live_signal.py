"""하위 프로세스용: 환경변수 SIM_END(+ SIM_LIVEBAR)로 엔진을 새로 읽어 오늘 신호를 JSON으로 쓴다.
python live_signal.py <holdings.json> <out.json>"""
import sys, json, time
t0 = time.time()
import live_old
hold = json.load(open(sys.argv[1], encoding='utf-8')) if len(sys.argv) > 1 else []
out = live_old.today(hold)
out['secs'] = round(time.time() - t0, 1)
json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print('signal ok', out['date'], len(out['v5_buy']), len(out['vcp_buy']), len(out['vcp_exit']), 'N52', len(out['n52_buy']), len(out['n52_exit']), out['secs'])
