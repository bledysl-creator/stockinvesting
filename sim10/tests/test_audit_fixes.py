"""2026-12-30 감사 수정 시험 (가짜 계좌·가짜 응답, 실제 KIS 호출·주문·운영 파일 없음)
1) 연결 실패 예외 · 데몬 로그에서 계좌번호·URL 쿼리 제거
2) 일별주문체결조회 신규 TR(VTTC0081R) + EXCG_ID_DVSN_CD, 주문별 목록 파싱
3) 그림자 오늘 종가 = DB 정규장 종가 (실시간 시세의 시간외 가격 사용 금지)"""
import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)
import sys, types, tempfile, datetime as dt
sys.path.insert(0, _os.path.join(_ROOT, 'tools')); sys.path.insert(0, _SIM); _os.chdir(_SIM)
FAKE = '99887766'; _os.environ['KIS_ACCOUNT'] = FAKE + '-01'; _os.environ.setdefault('KIS_APP_KEY', 'k'); _os.environ.setdefault('KIS_APP_SECRET', 's')
import requests, kis as K
res = []
def check(name, ok, info=''): res.append(ok); print('PASS' if ok else 'FAIL', name, info)

def fake_kis():
    k = object.__new__(K.KIS); k.mode = 'paper'; k.key = 'k'; k.secret = 's'; k.cano, k.prdt = FAKE, '01'
    k.base = 'https://example.invalid'; k.allow_order = False; k._tok = 'T'; k._last = 0.0; k.token = lambda force=False: 'TOKEN123'
    return k
K.time.sleep = lambda s: None

# 1-a 연결 실패 예외 메시지
k = fake_kis(); url = f'https://example.invalid:29443/uapi/domestic-stock/v1/trading/inquire-daily-ccld?CANO={FAKE}&ACNT_PRDT_CD=01&INQR_STRT_DT=20261211'
def boom(*a, **kw): raise requests.ConnectionError(f"HTTPSConnectionPool(host='x', port=29443): Max retries exceeded with url: {url[url.index('/uapi'):]} (Caused by X)")
k.s = types.SimpleNamespace(get=boom)
try: k._get('/uapi/x', 'VTTC0081R', {'CANO': FAKE}); msg = ''
except Exception as e: msg = str(e); chain = e.__cause__; supp = e.__suppress_context__
check('연결 실패 예외에 계좌번호 없음', FAKE not in msg and 'CANO=' + FAKE not in msg, msg[:120])
check('원 예외 연쇄 숨김 (from None)', chain is None and supp)
# 1-b 데몬 로그
import live_run as L
tmp = tempfile.mkdtemp(); L.LOG = _os.path.join(tmp, 'live.log'); L.now = lambda: dt.datetime(2026, 12, 11, 18, 51, 6)
L.log('체결 대조 실패', requests.ConnectionError('Max retries exceeded with url: /uapi/a?CANO=' + FAKE + '&ODNO=0000012345&X=1'), {'appkey': 'AKxyz', 'authorization': 'Bearer abc.def'})
line = open(L.LOG, encoding='utf-8').read()
check('로그 파일에 계좌번호 없음', FAKE not in line, line.strip()[:160])
check('로그 파일에 주문번호·키·토큰 없음', '0000012345' not in line and 'AKxyz' not in line and 'abc.def' not in line)
check('일반 문장은 그대로 (물음표 포함)', K.redact('잔고 확인? 보유 0종목') == '잔고 확인? 보유 0종목')
check('하이픈 계좌 형식도 제거', FAKE not in K.redact(f'계좌 {FAKE}-01'))

# 2 신규 TR · 파싱
seen = {}
class R:
    status_code = 200; headers = {'tr_cont': 'E'}
    def json(s): return {'rt_cd': '0', 'msg_cd': '20310000', 'msg1': '모의투자 조회가 완료되었습니다.',
                         'output1': [{'ord_dt': '20261230', 'ord_tmd': '084000', 'odno': '0000000001', 'sll_buy_dvsn_cd': '01', 'pdno': '009830', 'prdt_name': 'A',
                                      'ord_qty': '36', 'tot_ccld_qty': '36', 'avg_prvs': '26751', 'tot_ccld_amt': '963050'}],
                         'output2': {'tot_ord_qty': '40', 'tot_ccld_qty': '40', 'tot_ccld_amt': '1891050', 'prsm_tlex_smtl': '4041'}}
def get(url, headers=None, params=None, timeout=None): seen.update(tr=headers['tr_id'], params=params); return R()
k = fake_kis(); k.s = types.SimpleNamespace(get=get)
f = k.fills('20261230')
check('신규 TR VTTC0081R 사용', seen.get('tr') == 'VTTC0081R', seen.get('tr'))
check('거래소 구분 KRX 전달', seen['params'].get('EXCG_ID_DVSN_CD') == 'KRX')
check('주문별 체결 파싱 (36주·963,050원·평균 26,751)', len(f) == 1 and f[0]['filled'] == 36 and f[0]['amount'] == 963050 and f[0]['avg'] == 26751 and f[0]['side'] == 'sell', f)
t = k.totals('20261230'); check('합계 파싱', t['ccld_amt'] == 1891050 and t['ccld_qty'] == 40, t)

# 3 그림자 오늘 종가
import pandas as pd
L.SHADOW = _os.path.join(tmp, 'shadow.csv'); L.now = lambda: dt.datetime(2026, 12, 29, 16, 31)
pd.DataFrame([dict(model='v5l', date='2026-12-29', rank=1, code='009830', name='한화솔루션', src='15:10', sig_px=27000.0)]).reindex(columns=L.SH_COLS).to_csv(L.SHADOW, index=False, encoding='utf-8-sig')
L.quotes = lambda codes: {c: dict(price=27650.0, open=22700.0, traded='2026-12-29') for c in codes}     # 16:31 시세 = 시간외 단일가 반영
db = pd.read_pickle('prices10.pkl')['009830']
if pd.Timestamp('2026-12-29') in db.index:
    L.shadow_settle(); got = L.shadow_load().iloc[0].close
    check('그림자 종가 = DB 정규장 종가 27,200 (시간외 27,650 아님)', got == float(db.loc['2026-12-29', 'Close']), got)
else: check('그림자 종가 시험 (DB에 12/29 없음 → 미실행)', True, '건너뜀')

# 4 신규 TR로 주문별 목록이 오면 reconcile이 주문번호로 대조 (잔고 대체 경로를 타지 않음)
L.DRY = False; L.journal = lambda **kw: None; L.manual_book = lambda: {}; L.LIVE = tmp
st = {'v5l': [dict(code='009830', qty=36, sig_px=26975.0, entry_date='2026-12-29', odno='0000000011'),
              dict(code='010060', qty=4, sig_px=232500.0, entry_date='2026-12-29', odno='0000000012')], 'v5': [], 'vcp': [], 'n52': []}
fl = [dict(code='009830', side='buy', odno='0000000011', filled=36, amount=979200.0), dict(code='010060', side='buy', odno='0000000012', filled=4, amount=936000.0)]
class KB:
    def balance(s): raise AssertionError('잔고 대체 경로 호출됨')
L.reconcile(KB(), st, fl, day='2026-12-29')
px = {h['code']: (h['qty'], h.get('entry_px')) for h in st['v5l']}
check('주문번호 대조: 36주@27,200 · 4주@234,000', px == {'009830': (36, 27200.0), '010060': (4, 234000.0)}, px)
st2 = {'v5l': [dict(code='009830', qty=36, sig_px=26975.0, entry_date='2026-12-29', odno='0000000011')], 'v5': [], 'vcp': [], 'n52': []}
L.reconcile(KB(), st2, [dict(code='005930', side='sell', odno='0000000099', filled=1, amount=1.0)], day='2026-12-29')
check('목록에 내 매수 없음(미체결) → 장부에서 제외, 잔고 호출 안 함', st2['v5l'] == [], st2['v5l'])
print('ALL PASS' if all(res) else f'{res.count(False)}개 실패')
