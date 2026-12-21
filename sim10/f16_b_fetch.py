"""F16 B: 수급 일별 데이터 수집 (조회만). 종목 = kis_flow.pkl과 같은 1,201종목. 2025-12-22 ~ 2026-12-21.
kind: short(공매도) · prog(종목 프로그램 매매) · credit(신용잔고). 원자료 그대로 f16/b/{kind}/{code}.json 저장 (끝난 종목은 건너뜀 → 재시작 가능)
사용: python f16_b_fetch.py short [credit_top_n]"""
import os, sys, json, time; sys.stdout.reconfigure(encoding='utf-8')
import pandas as pd, f16_kis as K
kind = sys.argv[1]; START = '20251222'; END = '20261221'
codes = sorted(pd.read_pickle('kis_flow.pkl').code.astype(str).unique())
if kind == 'credit' and len(sys.argv) > 2:      # 신용잔고는 최근 60일 평균 거래대금 상위 n종목만
    os.environ['SIM_UNI'] = 'ALL'; import numpy as np, engine10 as E
    val = np.nanmean((E.Cl * E.V)[-60:], 0); rk = {E.CODES[j]: val[j] for j in range(E.N)}
    codes = sorted(codes, key=lambda c: -np.nan_to_num(rk.get(c, 0)))[:int(sys.argv[2])]
D = os.path.join(K.D, 'b', kind); os.makedirs(D, exist_ok=True)
SPEC = {
 'short': ('/uapi/domestic-stock/v1/quotations/daily-short-sale', 'FHPST04830000', lambda c, e: {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': c, 'FID_INPUT_DATE_1': START, 'FID_INPUT_DATE_2': e}, 'stck_bsop_date'),
 'prog': ('/uapi/domestic-stock/v1/quotations/program-trade-by-stock-daily', 'FHPPG04650201', lambda c, e: {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': c, 'FID_INPUT_DATE_1': e}, 'stck_bsop_date'),
 'credit': ('/uapi/domestic-stock/v1/quotations/daily-credit-balance', 'FHPST04760000', lambda c, e: {'fid_cond_mrkt_div_code': 'J', 'fid_cond_scr_div_code': '20476', 'fid_input_iscd': c, 'fid_input_date_1': e}, 'deal_date'),
}[kind]
path, tr, par, dk = SPEC; t0 = time.time()
for n, c in enumerate(codes, 1):
    p = os.path.join(D, f'{c}.json')
    if os.path.exists(p): continue
    rows, end = {}, END
    for page in range(15):
        K.guard()
        for a in range(4):
            try: j = K.k()._get(path, tr, par(c, end)); K.STATS['calls'] += 1; break
            except SystemExit: raise
            except Exception as e: K.STATS['err'] += 1; time.sleep(3 * (a + 1)); j = {}
        o = j.get('output2') if isinstance(j.get('output2'), list) else (j.get('output') if isinstance(j.get('output'), list) else j.get('output1') if isinstance(j.get('output1'), list) else [])
        o = [x for x in (o or []) if x.get(dk)]
        new = [x for x in o if x[dk] not in rows]
        for x in new: rows[x[dk]] = x
        if not new: break
        old = min(x[dk] for x in o)
        if old <= START: break
        end = (pd.Timestamp(old) - pd.Timedelta(days=1)).strftime('%Y%m%d')
    json.dump(dict(code=c, kind=kind, rows=sorted(rows.values(), key=lambda x: x[dk])), open(p + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False); os.replace(p + '.tmp', p)
    if n % 50 == 0: print(kind, n, '/', len(codes), K.STATS, f'{(time.time() - t0) / 60:.0f}분', flush=True)
print(kind, '완료', len(codes), K.STATS, flush=True)
