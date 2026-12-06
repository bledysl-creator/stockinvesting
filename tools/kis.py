"""한국투자증권 KIS Open API 클라이언트 (조회 전용 + 모의투자 주문 잠금)

설정: C:/stockinvesting/.env  (KIS_MODE=paper|real, KIS_APP_KEY, KIS_APP_SECRET, KIS_ACCOUNT=12345678-01)
토큰: 24시간 유효, tools/cache/kis_token_<mode>.json 에 캐시 (발급은 1분에 1회 제한)

사용 예:
    from kis import KIS
    k = KIS()
    k.price('005930')            # 현재가
    k.auction('005930')          # 호가 + 동시호가 예상체결가
    k.minute('005930')           # 당일 1분봉 (최근 30개씩)
    k.daily('005930', '20260101', '20261204')
    k.balance()                  # 잔고
"""
import os, json, time, datetime as dt
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = {'real': 'https://openapi.koreainvestment.com:9443', 'paper': 'https://openapivts.koreainvestment.com:29443'}


def load_env(path=os.path.join(ROOT, '.env')):
    env = {}
    if os.path.exists(path):
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1); env[k.strip()] = v.strip().strip('"').strip("'")
    for k in ('KIS_MODE', 'KIS_APP_KEY', 'KIS_APP_SECRET', 'KIS_ACCOUNT'):
        if os.environ.get(k): env[k] = os.environ[k]
    return env


class KISError(Exception):
    pass


class KIS:
    def __init__(self, mode=None, allow_order=False):
        e = load_env()
        self.mode = (mode or e.get('KIS_MODE') or 'paper').lower()
        if self.mode not in BASE: raise KISError(f'KIS_MODE는 paper 또는 real: {self.mode}')
        self.key, self.secret = e.get('KIS_APP_KEY', ''), e.get('KIS_APP_SECRET', '')
        acct = e.get('KIS_ACCOUNT', '').replace(' ', '')
        if not self.key or not self.secret:
            raise KISError('.env 에 KIS_APP_KEY / KIS_APP_SECRET 이 없습니다 (.env.example 참고)')
        self.cano, self.prdt = (acct.split('-') + [''])[:2] if '-' in acct else (acct[:8], acct[8:10])
        self.base = BASE[self.mode]
        self.allow_order = allow_order and self.mode == 'paper'   # 실전 주문은 이 모듈에서 불가
        self.s = requests.Session()
        self._tok = None
        self._last = 0.0

    # ---------- 공통 ----------
    def _token_path(self):
        d = os.path.join(HERE, 'cache'); os.makedirs(d, exist_ok=True)
        return os.path.join(d, f'kis_token_{self.mode}.json')

    def token(self, force=False):
        p = self._token_path()
        if not force and self._tok is None and os.path.exists(p):
            try:
                c = json.load(open(p, encoding='utf-8'))
                if c.get('key_tail') == self.key[-6:] and c['exp'] > time.time() + 600: self._tok = c['token']
            except Exception:
                pass
        if self._tok and not force: return self._tok
        r = self.s.post(self.base + '/oauth2/tokenP', json={'grant_type': 'client_credentials', 'appkey': self.key, 'appsecret': self.secret}, timeout=15)
        j = r.json()
        if 'access_token' not in j: raise KISError(f'토큰 발급 실패: {j.get("error_description") or j}')
        self._tok = j['access_token']
        json.dump({'token': self._tok, 'exp': time.time() + int(j.get('expires_in', 86400)), 'key_tail': self.key[-6:]}, open(p, 'w', encoding='utf-8'))
        return self._tok

    def _h(self, tr_id):
        return {'content-type': 'application/json; charset=utf-8', 'authorization': 'Bearer ' + self.token(), 'appkey': self.key, 'appsecret': self.secret, 'tr_id': tr_id, 'custtype': 'P'}

    def _get(self, path, tr_id, params):
        gap = 0.55 if self.mode == 'paper' else 0.06          # 모의투자는 초당 2건 제한
        w = gap - (time.time() - self._last)
        if w > 0: time.sleep(w)
        r = self.s.get(self.base + path, headers=self._h(tr_id), params=params, timeout=15); self._last = time.time()
        j = r.json()
        if j.get('rt_cd') not in ('0', None): raise KISError(f'{tr_id} 실패: [{j.get("msg_cd")}] {j.get("msg1")}')
        return j

    # ---------- 시세 ----------
    def price(self, code):
        o = self._get('/uapi/domestic-stock/v1/quotations/inquire-price', 'FHKST01010100', {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': code})['output']
        f = lambda k: float(o.get(k) or 0)
        return dict(code=code, price=f('stck_prpr'), open=f('stck_oprc'), high=f('stck_hgpr'), low=f('stck_lwpr'), prev_close=f('stck_sdpr'),
                    chg_pct=f('prdy_ctrt'), volume=f('acml_vol'), value=f('acml_tr_pbmn'), upper=f('stck_mxpr'), lower=f('stck_llam'), raw=o)

    def auction(self, code):
        """호가 10단계 + 예상체결가(동시호가 시간에 의미)"""
        j = self._get('/uapi/domestic-stock/v1/quotations/inquire-asking-price-exp-ccn', 'FHKST01010200', {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': code})
        a, b = j.get('output1', {}), j.get('output2', {})
        f = lambda d, k: float(d.get(k) or 0)
        return dict(code=code, ask1=f(a, 'askp1'), bid1=f(a, 'bidp1'), ask_qty=f(a, 'total_askp_rsqn'), bid_qty=f(a, 'total_bidp_rsqn'),
                    exp_price=f(b, 'antc_cnpr'), exp_qty=f(b, 'antc_cnqn'), exp_chg_pct=f(b, 'antc_cntg_prdy_ctrt'), raw=(a, b))

    def minute(self, code, hhmmss=None):
        """해당 시각 이전 1분봉 30개 (당일)"""
        hhmmss = hhmmss or dt.datetime.now().strftime('%H%M%S')
        j = self._get('/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice', 'FHKST03010200',
                      {'FID_ETC_CLS_CODE': '', 'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': code, 'FID_INPUT_HOUR_1': hhmmss, 'FID_PW_DATA_INCU_YN': 'N'})
        rows = [dict(t=x['stck_cntg_hour'], o=float(x['stck_oprc']), h=float(x['stck_hgpr']), l=float(x['stck_lwpr']), c=float(x['stck_prpr']), v=float(x['cntg_vol'])) for x in j.get('output2', [])]
        return sorted(rows, key=lambda r: r['t'])

    def daily(self, code, start, end, adj=True):
        j = self._get('/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice', 'FHKST03010100',
                      {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': code, 'FID_INPUT_DATE_1': start, 'FID_INPUT_DATE_2': end, 'FID_PERIOD_DIV_CODE': 'D', 'FID_ORG_ADJ_PRC': '0' if adj else '1'})
        rows = [dict(d=x['stck_bsop_date'], o=float(x['stck_oprc']), h=float(x['stck_hgpr']), l=float(x['stck_lwpr']), c=float(x['stck_clpr']), v=float(x['acml_vol'])) for x in j.get('output2', []) if x.get('stck_bsop_date')]
        return sorted(rows, key=lambda r: r['d'])

    # ---------- 계좌 ----------
    def balance(self):
        if not self.cano: raise KISError('.env 에 KIS_ACCOUNT(12345678-01) 가 없습니다')
        tr = 'VTTC8434R' if self.mode == 'paper' else 'TTTC8434R'
        j = self._get('/uapi/domestic-stock/v1/trading/inquire-balance', tr,
                      {'CANO': self.cano, 'ACNT_PRDT_CD': self.prdt, 'AFHR_FLPR_YN': 'N', 'OFL_YN': '', 'INQR_DVSN': '02', 'UNPR_DVSN': '01', 'FUND_STTL_ICLD_YN': 'N',
                       'FNCG_AMT_AUTO_RDPT_YN': 'N', 'PRCS_DVSN': '00', 'CTX_AREA_FK100': '', 'CTX_AREA_NK100': ''})
        s = (j.get('output2') or [{}])[0]
        f = lambda k: float(s.get(k) or 0)
        hold = [dict(code=x['pdno'], name=x['prdt_name'], qty=int(x['hldg_qty']), avg=float(x['pchs_avg_pric']), price=float(x['prpr']), pnl=float(x['evlu_pfls_amt']))
                for x in j.get('output1', []) if int(x.get('hldg_qty') or 0) > 0]
        return dict(cash=f('dnca_tot_amt'), d2_cash=f('prvs_rcdl_excc_amt'), eval=f('tot_evlu_amt'), stock_eval=f('scts_evlu_amt'), holdings=hold)

    # ---------- 주문 (모의투자 전용, 기본 잠금) ----------
    def order(self, side, code, qty, price=0, kind='limit'):
        if not self.allow_order: raise KISError('주문 잠금 상태입니다 (모의투자에서 KIS(allow_order=True) 로만 허용)')
        raise KISError('주문 기능은 다음 단계에서 모의투자 확인 후 활성화합니다')


if __name__ == '__main__':
    k = KIS()
    print('모드', k.mode, '| 계좌', (k.cano[:2] + '******-' + k.prdt) if k.cano else '(미설정)')
    k.token(); print('토큰 OK')
    p = k.price('005930'); print('삼성전자 현재가', p['price'], f"({p['chg_pct']:+.2f}%)", '상한가', p['upper'])
    a = k.auction('005930'); print('호가 매도1', a['ask1'], '매수1', a['bid1'], '| 예상체결가', a['exp_price'])
    m = k.minute('005930', '153000'); print('분봉', len(m), '개', m[-1] if m else '')
    if k.cano:
        b = k.balance(); print('예수금', f"{b['cash']:,.0f}", '총평가', f"{b['eval']:,.0f}", '보유', len(b['holdings']), '종목')
