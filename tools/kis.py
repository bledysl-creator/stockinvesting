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
import os, re, json, time, datetime as dt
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


_RX_Q = re.compile(r"(?<=[/A-Za-z0-9_.\-])\?[^\s'\"()]*")          # URL 쿼리 문자열 전체 (CANO·ODNO 등 계좌 식별자 포함)
_RX_ID = re.compile(r"(?i)(CANO|ACNT_PRDT_CD|ODNO|appkey|appsecret|authorization)([\"']?\s*[:=]\s*[\"']?)[^&\s\"',}]+")
_RX_BEARER = re.compile(r'(?i)Bearer\s+[A-Za-z0-9._\-]+')
def redact(x):
    """로그·예외 문자열에서 계좌번호·주문번호·키·토큰·URL 쿼리를 지운다 (.env 계좌번호 원문도 제거)"""
    s = _RX_Q.sub('?<쿼리 생략>', str(x)); s = _RX_BEARER.sub('Bearer <가림>', s)
    s = _RX_ID.sub(lambda m: m.group(1) + m.group(2) + '<가림>', s)
    a = load_env().get('KIS_ACCOUNT', '').replace('-', '').replace(' ', '')
    if len(a) >= 8: s = s.replace(a[:8], '<계좌>')
    return s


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
        for attempt in range(4):
            try:
                j = self.s.post(self.base + '/oauth2/tokenP', json={'grant_type': 'client_credentials', 'appkey': self.key, 'appsecret': self.secret}, timeout=15).json()
            except (requests.RequestException, ValueError) as e: j = {'error_description': repr(e)[:200]}
            if 'access_token' in j: break
            # 발급은 1분에 1번(EGW00133): 다른 프로세스(데몬·따라잡기 갱신·수급 수집)가 방금 받았을 수 있음 → 캐시를 다시 읽고, 없으면 기다렸다 재시도 (2026-12-28 점검)
            time.sleep(3 if attempt == 0 else 62)
            try:
                c = json.load(open(p, encoding='utf-8'))
                if c.get('key_tail') == self.key[-6:] and c['exp'] > time.time() + 600 and (force is False or c['token'] != self._tok): self._tok = c['token']; return self._tok
            except Exception: pass
        else: raise KISError(f'토큰 발급 실패: {j.get("error_description") or j}')
        self._tok = j['access_token']
        with open(p + '.tmp', 'w', encoding='utf-8') as f: json.dump({'token': self._tok, 'exp': time.time() + int(j.get('expires_in', 86400)), 'key_tail': self.key[-6:]}, f)
        os.replace(p + '.tmp', p)                             # 원자적 교체: 다른 프로세스가 반쯤 쓴 파일을 읽지 않게
        return self._tok

    def _h(self, tr_id):
        return {'content-type': 'application/json; charset=utf-8', 'authorization': 'Bearer ' + self.token(), 'appkey': self.key, 'appsecret': self.secret, 'tr_id': tr_id, 'custtype': 'P'}

    def _get(self, path, tr_id, params):
        gap = 1.0 if self.mode == 'paper' else 0.06           # 모의투자는 초당 호출 제한이 낮음
        for attempt in range(6):
            w = gap - (time.time() - self._last)
            if w > 0: time.sleep(w)
            try:                                              # 조회는 다시 보내도 안전 → 연결 끊김·시간 초과는 재시도
                r = self.s.get(self.base + path, headers=self._h(tr_id), params=params, timeout=15); self._last = time.time(); j = r.json()
            except (requests.RequestException, ValueError) as e:
                self._last = time.time()
                if attempt >= 3: raise KISError(f'{tr_id} 연결 실패 ({type(e).__name__}): {redact(e)}') from None   # 원 예외에는 쿼리(계좌번호) 포함 URL이 들어 있음
                time.sleep(2 + 2 * attempt); continue
            if j.get('msg_cd') not in ('EGW00201', 'EGW00215'): break   # 초당 거래건수 초과(API·원장) → 쉬었다가 재시도
            time.sleep(1.0 + attempt)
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

    def investor(self, code):
        """종목별 투자자 수급 (최근 약 30거래일): 개인·외국인·기관 순매수 수량·거래대금(백만 원)"""
        j = self._get('/uapi/domestic-stock/v1/quotations/inquire-investor', 'FHKST01010900', {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': code})
        g = lambda x, k: float(x[k]) if x.get(k) not in (None, '') else float('nan')
        return [dict(d=x['stck_bsop_date'], c=g(x, 'stck_clpr'), prsn=g(x, 'prsn_ntby_qty'), frgn=g(x, 'frgn_ntby_qty'), orgn=g(x, 'orgn_ntby_qty'),
                     prsn_amt=g(x, 'prsn_ntby_tr_pbmn'), frgn_amt=g(x, 'frgn_ntby_tr_pbmn'), orgn_amt=g(x, 'orgn_ntby_tr_pbmn'))
                for x in j.get('output', []) if x.get('stck_bsop_date')]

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
    def _post(self, path, tr_id, body):
        gap = 1.0 if self.mode == 'paper' else 0.06           # 모의투자는 초당 호출 제한이 낮음
        for attempt in range(6):
            w = gap - (time.time() - self._last)
            if w > 0: time.sleep(w)
            r = self.s.post(self.base + path, headers=self._h(tr_id), json=body, timeout=15); self._last = time.time()
            j = r.json()
            if j.get('msg_cd') not in ('EGW00201', 'EGW00215'): break   # 초당 거래건수 초과(API·원장) → 쉬었다가 재시도
            time.sleep(1.0 + attempt)
        return j

    def order(self, side, code, qty, price=0, kind='market'):
        """side: buy|sell, kind: market(시장가 01)|limit(지정가 00). 모의투자에서만 동작 (실전 주문은 이 모듈에서 불가)."""
        if not self.allow_order or self.mode != 'paper': raise KISError('주문 잠금: 모의투자에서 KIS(allow_order=True)로만 허용 (실전 주문 불가)')
        if not self.cano: raise KISError('.env 에 KIS_ACCOUNT 가 없습니다')
        qty = int(qty)
        if qty <= 0: raise KISError(f'수량 0: {code}')
        body = {'CANO': self.cano, 'ACNT_PRDT_CD': self.prdt, 'PDNO': code, 'ORD_DVSN': '01' if kind == 'market' else '00',
                'ORD_QTY': str(qty), 'ORD_UNPR': '0' if kind == 'market' else str(int(price))}
        errs = []
        try: snap = self.totals()                                   # 주문 전 당일 합계 (끊김 시 접수 확인 · 모의투자 체결 확인용)
        except Exception: snap = None
        for tr in ({'buy': ('VTTC0012U', 'VTTC0802U'), 'sell': ('VTTC0011U', 'VTTC0801U')}[side]):   # 신규 TR → 구 TR 순서
            t_sent = dt.datetime.now()
            try: j = self._post('/uapi/domestic-stock/v1/trading/order-cash', tr, body)
            except (requests.RequestException, ValueError) as e:
                # 주문은 다시 보내면 두 번 체결될 수 있음 → 재전송 금지, 주문 내역으로 접수 여부 확인
                f = self._find_order(side, code, qty, t_sent)
                if f: return dict(ok=True, odno=f['odno'], time=f['time'], tr=tr, msg=f'연결 끊김 후 주문 내역에서 접수 확인 ({type(e).__name__})', verified=True, snap=snap)
                if snap is not None:                                    # 모의투자: 목록이 비어 오므로 합계 증가로 확인
                    try:
                        n = self.totals()
                        if n['ord_qty'] - snap['ord_qty'] >= int(qty): return dict(ok=True, odno=None, time=None, tr=tr, msg=f'연결 끊김 후 당일 주문 합계 증가로 접수 확인 ({type(e).__name__})', verified=True, snap=snap)
                    except Exception: pass
                return dict(ok=False, unknown=True, msg=f'{tr}: 연결 끊김 ({type(e).__name__}) · 주문 내역에 없음 → 재전송하지 않음, 잔고로 확인 필요')
            if j.get('rt_cd') == '0':
                o = j.get('output', {})
                return dict(ok=True, odno=o.get('ODNO'), time=o.get('ORD_TMD'), tr=tr, msg=j.get('msg1'), snap=snap)
            errs.append(f"{tr}: [{j.get('msg_cd')}] {j.get('msg1')}")
            if j.get('msg_cd') not in ('EGW00004', 'OPSQ0002', 'EGW00002', 'OPSQ0001'): break   # TR 문제(미지원)일 때만 구 TR 재시도
        return dict(ok=False, msg=' | '.join(errs))

    def _find_order(self, side, code, qty, t_sent, tries=3):
        """연결이 끊긴 주문이 실제로 접수됐는지 당일 주문 내역에서 찾는다 (같은 종목·방향·수량, 보낸 시각 −10초 이후)"""
        t0 = (t_sent - dt.timedelta(seconds=10)).strftime('%H%M%S')
        for i in range(tries):
            time.sleep(3 + 2 * i)
            try:
                for f in self.fills(t_sent.strftime('%Y%m%d')):
                    if f['side'] == side and f['code'] == code and f['qty'] == int(qty) and (f.get('time') or '') >= t0: return f
            except Exception: pass
        return None

    def totals(self, day=None):
        """당일 주문·체결 합계 (모의투자는 주문별 목록이 비어 오고 합계만 옴)"""
        d0 = day or dt.date.today().strftime('%Y%m%d'); tr = 'VTTC0081R' if self.mode == 'paper' else 'TTTC0081R'
        j = self._get('/uapi/domestic-stock/v1/trading/inquire-daily-ccld', tr,
                      {'CANO': self.cano, 'ACNT_PRDT_CD': self.prdt, 'INQR_STRT_DT': d0, 'INQR_END_DT': d0, 'SLL_BUY_DVSN_CD': '00', 'INQR_DVSN': '00',
                       'PDNO': '', 'CCLD_DVSN': '00', 'ORD_GNO_BRNO': '', 'ODNO': '', 'INQR_DVSN_3': '00', 'INQR_DVSN_1': '', 'CTX_AREA_FK100': '', 'CTX_AREA_NK100': '', 'EXCG_ID_DVSN_CD': 'KRX'})
        o = j.get('output2') or {}; o = o[0] if isinstance(o, list) and o else o
        f = lambda k: float(o.get(k) or 0)
        return dict(ord_qty=f('tot_ord_qty'), ccld_qty=f('tot_ccld_qty'), ccld_amt=f('tot_ccld_amt'))

    def order_fill(self, odno, wait=30, qty=None, snap=None):
        """주문의 체결 수량·평균가 (최대 wait 초). 주문별 목록이 비면(모의투자) 주문 전 합계 snap 과의 차이로 계산 — 그 사이 다른 주문이 없어야 정확."""
        t_end = time.time() + wait; last = None
        while True:
            try:
                fs = [f for f in self.fills() if odno and str(f.get('odno') or '').lstrip('0') == str(odno).lstrip('0')]
                if fs:
                    q = sum(f['filled'] for f in fs); last = dict(ordered=sum(f['qty'] for f in fs), filled=q, avg=(sum(f['amount'] for f in fs) / q) if q else 0.0, src='주문별')
                    if q >= last['ordered']: return last
                elif snap is not None and qty:
                    n = self.totals(); dq = n['ccld_qty'] - snap['ccld_qty']; da = n['ccld_amt'] - snap['ccld_amt']
                    last = dict(ordered=int(qty), filled=int(dq), avg=(da / dq) if dq > 0 else 0.0, src='합계 차이')
                    if dq >= qty: return last
            except Exception: pass
            if time.time() > t_end: return last
            time.sleep(3)

    def buyable(self, code, price=0):
        """미수 없는 매수 가능 금액·수량"""
        tr = 'VTTC8908R' if self.mode == 'paper' else 'TTTC8908R'
        j = self._get('/uapi/domestic-stock/v1/trading/inquire-psbl-order', tr,
                      {'CANO': self.cano, 'ACNT_PRDT_CD': self.prdt, 'PDNO': code, 'ORD_UNPR': str(int(price)), 'ORD_DVSN': '01' if not price else '00',
                       'CMA_EVLU_AMT_ICLD_YN': 'N', 'OVRS_ICLD_YN': 'N'})['output']
        return dict(cash=float(j.get('nrcvb_buy_amt') or 0), qty=int(float(j.get('nrcvb_buy_qty') or 0)), max_qty=int(float(j.get('max_buy_qty') or 0)))

    def fills(self, start=None, end=None):
        """일별 주문·체결 (최근 3개월)"""
        d0 = start or dt.date.today().strftime('%Y%m%d'); d1 = end or d0
        tr = 'VTTC0081R' if self.mode == 'paper' else 'TTTC0081R'
        j = self._get('/uapi/domestic-stock/v1/trading/inquire-daily-ccld', tr,
                      {'CANO': self.cano, 'ACNT_PRDT_CD': self.prdt, 'INQR_STRT_DT': d0, 'INQR_END_DT': d1, 'SLL_BUY_DVSN_CD': '00', 'INQR_DVSN': '00',
                       'PDNO': '', 'CCLD_DVSN': '00', 'ORD_GNO_BRNO': '', 'ODNO': '', 'INQR_DVSN_3': '00', 'INQR_DVSN_1': '', 'CTX_AREA_FK100': '', 'CTX_AREA_NK100': '', 'EXCG_ID_DVSN_CD': 'KRX'})
        return [dict(date=x.get('ord_dt'), time=x.get('ord_tmd'), odno=x.get('odno'), side='sell' if x.get('sll_buy_dvsn_cd') == '01' else 'buy',
                     code=x.get('pdno'), name=x.get('prdt_name'), qty=int(float(x.get('ord_qty') or 0)), filled=int(float(x.get('tot_ccld_qty') or 0)),
                     avg=float(x.get('avg_prvs') or 0), amount=float(x.get('tot_ccld_amt') or 0)) for x in j.get('output1', [])]


if __name__ == '__main__':
    k = KIS()
    print('모드', k.mode, '| 계좌', (k.cano[:2] + '******-' + k.prdt) if k.cano else '(미설정)')
    k.token(); print('토큰 OK')
    p = k.price('005930'); print('삼성전자 현재가', p['price'], f"({p['chg_pct']:+.2f}%)", '상한가', p['upper'])
    a = k.auction('005930'); print('호가 매도1', a['ask1'], '매수1', a['bid1'], '| 예상체결가', a['exp_price'])
    m = k.minute('005930', '153000'); print('분봉', len(m), '개', m[-1] if m else '')
    if k.cano:
        b = k.balance(); print('예수금', f"{b['cash']:,.0f}", '총평가', f"{b['eval']:,.0f}", '보유', len(b['holdings']), '종목')
