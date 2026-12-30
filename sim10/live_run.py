"""OLD 모델 KIS 모의투자 실행기 (v5 70 + VCP-WF2 30). 실전 계좌 주문은 tools/kis.py에서 막혀 있다.

명령
  python live_run.py check      연결·잔고·시세·데이터 점검 (주문 없음)
  python live_run.py plan       오늘(마지막 데이터) 종가 기준 신호 미리보기 (주문 없음)
  python live_run.py open       v5 보유 전량 시가 매도 (08:40~09:01)
  python live_run.py watch      VCP 손절 감시 (09:00~15:09, 60초 간격)
  python live_run.py preclose   15:10 스냅숏 → 신호 → 15:20 이후 종가 동시호가 주문
  python live_run.py eod        체결 대조 · 구현 부족분 기록 · 데이터 갱신 · 일일 보고서
  python live_run.py daemon     위 일정을 매 거래일 자동 반복 (백그라운드 실행용)
  옵션 --dry : 주문을 보내지 않고 기록만

규칙 (규칙서 §15~§20)
- v5: 코스피 강한 돌파, 종가 매수 → 다음 날 시가 전량 매도, 3종목, 계좌의 70% / 3
- VCP-WF2: 종가 매수, 손절 = 직전 5일 저가 × 0.99 (장중), 종가 < 50일선 또는 120일 보유 → 종가 매도, 10종목, 계좌의 30% / 10
- 종목당 크기 ≤ 그날 거래대금의 1%
- 동시호가 예상가가 15:10 가격보다 5% 넘게 높으면 매수 취소
- 중단선: 계좌 고점 대비 −15% → 신규 매수 중단 (청산은 계속)
"""
import os, sys, json, time, math, subprocess, datetime as dt
import numpy as np, pandas as pd, requests
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from kis import KIS, KISError, redact
LIVE = os.path.join(HERE, 'live'); os.makedirs(LIVE, exist_ok=True)
STATE = os.path.join(LIVE, 'state.json'); JOURNAL = os.path.join(LIVE, 'journal.csv'); LOG = os.path.join(LIVE, 'live.log')
DRY = '--dry' in sys.argv
VERSION = 'V6'    # 2026-12-18 사용자 결정: N52(52주 신고가×코스피 200일선, F15 통과) 실전 투입. 이전 OLD = v5 70 · VCP 30
W_V5, W_VCP, W_N52, V5_K, VCP_K, N52_K = 0.60, 0.20, 0.20, 3, 10, 10
N52_LIMUP = 0.29  # 08:40 예상 시가가 전일 종가 +29% 이상(상한가 시가)이면 매수 안 함 (엔진 LIMUP_O 와 같은 취지)
W_V5L = 0.10      # V5L (사용자 지정 실험, 2026-12-11): v5 필터가 꺼진 날 v5 신호를 종목당 계좌 10%로 매수 → 다음 날 시가 매도. 백테스트 기대는 마이너스(뒤 5년 연 −7%), 목적은 실제 체결 관찰
HALT_DD = -0.15; AUCTION_MAX = 0.05
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0'

def now(): return dt.datetime.now()
def log(*a):
    line = f'{now():%Y-%m-%d %H:%M:%S} ' + ' '.join(str(x) for x in a)
    try: line = redact(line)                 # 예외 문자열의 계좌번호·쿼리 제거 (2026-12-30 감사 P0)
    except Exception: pass
    print(line, flush=True); open(LOG, 'a', encoding='utf-8').write(line + '\n')

def load_state():
    if os.path.exists(STATE): st = json.load(open(STATE, encoding='utf-8')); st.setdefault('v5l', []); return st
    return dict(v5=[], vcp=[], v5l=[], peak=None, halt=False, created=str(now().date()))
def save_state(st):
    """임시 파일에 다 쓴 뒤 한 번에 교체 → 쓰는 중에 끊겨도(재시작·전원) 장부가 깨지지 않음 (2026-12-28 점검)"""
    tmp = STATE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)

def journal(**kw):
    row = dict(ts=f'{now():%Y-%m-%d %H:%M:%S}', dry=DRY) | kw
    df = pd.DataFrame([row]); df.to_csv(JOURNAL, mode='a', header=not os.path.exists(JOURNAL), index=False, encoding='utf-8-sig')

def wait_until(h, m, s=0):
    tgt = now().replace(hour=h, minute=m, second=s, microsecond=0)
    while now() < tgt: time.sleep(min(30, max(1, (tgt - now()).total_seconds())))

# ---------- 시세 (네이버 일괄) ----------
def _num(x):
    try: return float(str(x).replace(',', ''))
    except Exception: return float('nan')

def quotes(codes, sess=None):
    out = {}
    codes = list(codes)
    for i in range(0, len(codes), 150):
        for a in range(3):
            try:
                ds = (sess or S).get('https://polling.finance.naver.com/api/realtime/domestic/stock/' + ','.join(codes[i:i + 150]), timeout=15).json()['datas']; break
            except Exception: time.sleep(1 + a); ds = []
        for d in ds:
            ip = d.get('integratedPriceInfo') or {}
            out[d['itemCode']] = dict(price=_num(d.get('closePriceRaw')), open=_num(d.get('openPriceRaw')), high=_num(d.get('highPriceRaw')), low=_num(d.get('lowPriceRaw')),
                                      vol=_num(d.get('accumulatedTradingVolumeRaw')),
                                      iopen=_num(ip.get('openPrice')), ihigh=_num(ip.get('highPrice')), ilow=_num(ip.get('lowPrice')), ivol=_num(ip.get('accumulatedTradingVolumeRaw')),
                                      status=d.get('marketStatus'), traded=d.get('localTradedAt', '')[:10])
    return out

def index_quotes(sess=None):
    ds = (sess or S).get('https://polling.finance.naver.com/api/realtime/domestic/index/KOSPI,KOSDAQ', timeout=10).json()['datas']
    return {d['itemCode']: dict(price=_num(d.get('closePriceRaw')), open=_num(d.get('openPriceRaw')), high=_num(d.get('highPriceRaw')), low=_num(d.get('lowPriceRaw')),
                                status=d.get('marketStatus'), traded=d.get('localTradedAt', '')[:10]) for d in ds}

LATE_OPEN_EXTRA = set()      # 10:00 개장하는 다른 날(수능일 등)을 'YYYY-MM-DD'로 추가. 수능일은 마감도 16:30으로 밀려 15:10·16:10 일정이 안 맞음 → 그날은 수동 점검
def late_open_day(d=None):
    """KRX 새해 첫 거래일은 10:00 개장. 1/2는 공휴일이 아니므로 '1/2 이후 첫 평일'이 첫 거래일 (2026-12-28 점검: 네이버 지수 날짜가
    10시 전엔 지난해로 남아 하루 전체를 휴장일로 건너뛸 위험)"""
    d = d or now().date()
    if d.isoformat() in LATE_OPEN_EXTRA: return True
    if d.month != 1 or d.day < 2 or d.weekday() >= 5: return False
    return all(dt.date(d.year, 1, x).weekday() >= 5 for x in range(2, d.day))
def oshift(h, m):
    """장 시작 관련 시각: 늦게 여는 날은 1시간 뒤로"""
    return dt.time(h + 1, m) if late_open_day() else dt.time(h, m)

def is_trading_day():
    if late_open_day(): return True
    try:
        q = index_quotes()['KOSPI']; return q['traded'] == str(now().date())
    except Exception as e:
        log('휴장 판정 실패', e); return now().weekday() < 5

# ---------- 오늘 봉 스냅숏 → 신호 ----------
def snapshot_livebar():
    """엔진 원본 소스와 같은 기준: prices10(야후) = KRX 정규장 값, KSX·KQ(네이버) = 통합(NXT 포함) 값"""
    src = {}
    for pk in ('prices10.pkl', 'pricesKSX.pkl', 'pricesKQ.pkl'):
        for c, d in pd.read_pickle(os.path.join(HERE, pk)).items():
            if c != 'KOSPI': src[c] = d.attrs.get('source', 'yahoo')
    q = quotes(src); lb = {'_date': str(now().date())}
    for c, x in q.items():
        if x['traded'] != str(now().date()) or not x['price'] > 0: continue
        if src.get(c) == 'naver' and x['ivol'] > 0:
            lb[c] = dict(Open=x['iopen'], High=max(x['ihigh'], x['price']), Low=min(x['ilow'], x['price']), Close=x['price'], Volume=x['ivol'])
        else:
            lb[c] = dict(Open=x['open'], High=x['high'], Low=x['low'], Close=x['price'], Volume=x['vol'])
    iq = index_quotes()
    kv = pd.read_pickle(os.path.join(HERE, 'prices10.pkl'))['KOSPI'].Volume.iloc[-1]; qv = pd.read_pickle(os.path.join(HERE, 'pricesKQ.pkl'))['KOSPI'].Volume.iloc[-1]
    lb['KOSPI'] = dict(Open=iq['KOSPI']['open'], High=iq['KOSPI']['high'], Low=iq['KOSPI']['low'], Close=iq['KOSPI']['price'], Volume=kv)
    lb['_KOSDAQ'] = dict(Open=iq['KOSDAQ']['open'], High=iq['KOSDAQ']['high'], Low=iq['KOSDAQ']['low'], Close=iq['KOSDAQ']['price'], Volume=qv)
    p = os.path.join(LIVE, f'livebar_{now():%Y%m%d_%H%M}.pkl'); pd.to_pickle(lb, p)
    cov = (len(lb) - 3) / max(len(src), 1)                  # 시세를 일부만 받으면 일부 종목만으로 후보를 고르게 됨 → 그날 종가 판단 중단 (안전한 쪽 실패, 2026-12-28 점검)
    if cov < 0.8 or not iq['KOSPI']['price'] > 0:
        raise RuntimeError(f'스냅숏 부족: {len(lb) - 3}/{len(src)}종목 ({cov:.0%}) · 코스피 {iq["KOSPI"]["price"]} → 오늘 종가 판단 중단')
    log(f'스냅숏 {len(lb) - 3}종목 · 코스피 {iq["KOSPI"]["price"]:,.2f} · 코스닥 {iq["KOSDAQ"]["price"]:,.2f}')
    return p, q

def run_signal(end, livebar=None, hold=None):
    hp = os.path.join(LIVE, 'hold_in.json'); json.dump(hold or [], open(hp, 'w', encoding='utf-8'), ensure_ascii=False)
    op = os.path.join(LIVE, f'signal_{end}{"_live" if livebar else ""}.json')
    env = dict(os.environ, SIM_UNI='ALL', SIM_END=end, PYTHONIOENCODING='utf-8')
    if livebar: env['SIM_LIVEBAR'] = livebar
    else: env.pop('SIM_LIVEBAR', None)
    r = subprocess.run([sys.executable, os.path.join(HERE, 'live_signal.py'), hp, op], cwd=HERE, env=env, capture_output=True, text=True, encoding='utf-8')
    if r.returncode != 0: raise RuntimeError('신호 계산 실패: ' + r.stderr[-1500:])
    log(r.stdout.strip().splitlines()[-1])
    return json.load(open(op, encoding='utf-8'))


# ---------- 그림자 장부 (주문 없음): v5 메인 vs v5e 완화 필터 (사전 등록 fresh/F6_PREREG_V5E.md) ----------
SHADOW = os.path.join(LIVE, 'shadow.csv'); COST_RT = 0.0033      # 왕복 비용: 백테스트 v5 평균 (비용 전 1.17% − 비용 후 0.84%)
SH_COLS = ['model', 'date', 'rank', 'code', 'name', 'src', 'sig_px', 'close', 'exit_date', 'exit_open', 'ret_gross', 'ret_net']
def shadow_load():
    return pd.read_csv(SHADOW, dtype={'code': str, 'date': str, 'exit_date': str}, encoding='utf-8-sig') if os.path.exists(SHADOW) else pd.DataFrame(columns=SH_COLS)
def shadow_save(df): df[SH_COLS].to_csv(SHADOW, index=False, encoding='utf-8-sig')
SH_MODELS = (('v5', 'v5_buy'), ('v5e', 'v5e_buy'), ('v5l', 'v5l_buy'))
def shadow_record(sig, src, q=None, suffix=''):
    """오늘의 v5·v5e·V5L 매수 후보를 기록 (이미 기록된 모델·날이면 건너뜀). 신호가 없는 날도 '없음' 행으로 남긴다.
    suffix='_종가': 16:10 종가 기준 후보를 따로 기록 → 15:10 후보와 비교해 '놓친 기회'(구현 부족분의 기회 비용, Kissell) 측정 (2026-12-18 사용자 승인)"""
    df = shadow_load(); d = str(now().date()); rows = []
    for model, key in SH_MODELS:
        model = model + suffix
        if ((df.date == d) & (df.model == model)).any(): continue
        lst = sig.get(key, [])[:V5_K]
        if not lst: rows.append(dict(model=model, date=d, rank=0, code='', name='(신호 없음)', src=src)); continue
        for i, x in enumerate(lst, 1):
            sp = (q or {}).get(x['code'], {}).get('price') or x.get('close')
            rows.append(dict(model=model, date=d, rank=i, code=x['code'], name=x.get('name', ''), src=src, sig_px=sp))
    if not rows: return
    shadow_save(pd.concat([df, pd.DataFrame(rows)], ignore_index=True)); log('그림자 기록', src, {m: [r['code'] for r in rows if r['model'] == m and r['code']] for m in sorted({r['model'] for r in rows})})
def shadow_settle():
    """장 마감 후: 오늘 행의 종가(KRX) 기록 · 지난 거래일 행을 오늘 시가(KRX)로 청산"""
    df = shadow_load(); d = str(now().date())
    if df.empty: return
    live = df[df.code.fillna('') != '']
    need = set(live[(live.date == d) & live.close.isna()].code) | set(live[(live.date < d) & live.exit_open.isna()].code)
    if not need: return
    q = quotes(sorted(need))
    idx = pd.read_pickle(os.path.join(HERE, 'prices10.pkl'))['KOSPI'].index
    days = [str(x.date()) for x in idx]; prev = days[-2] if days and days[-1] == d else (days[-1] if days else '')
    px = {}
    for pk in ('prices10.pkl', 'pricesKSX.pkl', 'pricesKQ.pkl'): px.update({c: v for c, v in pd.read_pickle(os.path.join(HERE, pk)).items() if c in need and c not in px})
    def settle(i, r, xd, o):
        df.at[i, 'exit_date'] = xd; df.at[i, 'exit_open'] = o
        df.at[i, 'ret_gross'] = round(o / r.close - 1, 5); df.at[i, 'ret_net'] = round(o / r.close - 1 - COST_RT, 5)
    for i, r in df.iterrows():
        if not isinstance(r.code, str) or not r.code: continue
        x = q.get(r.code)
        if r.date == d and pd.isna(r.close):        # 오늘 종가: 16:10 갱신된 DB 정규장 종가 (실시간 시세는 16시 이후 시간외 가격이 섞임 — 12/29 한화솔루션 27,650 vs 27,200)
            if r.code in px and pd.Timestamp(d) in px[r.code].index: df.at[i, 'close'] = float(px[r.code].loc[pd.Timestamp(d), 'Close'])
        elif r.date < d and pd.isna(r.exit_open):
            if pd.isna(r.close) and r.code in px and pd.Timestamp(r.date) in px[r.code].index:      # 종가 누락 → 데이터로 보충
                df.at[i, 'close'] = r.close = float(px[r.code].loc[pd.Timestamp(r.date), 'Close'])
            if pd.isna(r.close): continue
            if r.date == prev and x and x['traded'] == d: settle(i, r, d, x['open'])                  # 정상: 다음 거래일 KRX 시가
            elif r.code in px:                                                                        # 기록 누락 → 데이터의 다음 날 시가
                nx = px[r.code].loc[px[r.code].index > pd.Timestamp(r.date)]
                if len(nx): settle(i, r, str(nx.index[0].date()), float(nx.Open.iloc[0]))
    shadow_save(df)
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'live_review.py')], cwd=HERE, capture_output=True, text=True, encoding='utf-8'); log('그림자 비교', (r.stdout or r.stderr).strip().splitlines()[-1][:300])
    except Exception as e: log('그림자 비교 실패', e)

# ---------- 계좌 ----------
def kis(): return KIS(allow_order=True)

MANUAL_BOOK = os.path.join(LIVE, 'manual_book.json')       # 사용자 직접 주문 보유 (tools/manual_order.py 가 관리) — V6 계산에서 제외
def manual_book():
    try: return {c: int(q) for c, q in json.load(open(MANUAL_BOOK, encoding='utf-8')).get('hold', {}).items() if int(q) > 0}
    except Exception: return {}

def equity(k, st):
    b = k.balance(); e = b['eval']
    mb = manual_book()
    try: net_cash = float(json.load(open(MANUAL_BOOK, encoding='utf-8')).get('net_cash', 0))   # 직접 매매로 빠져나간 현금 순액 (매수 − 매도)
    except Exception: net_cash = 0.0
    if mb or net_cash:                                      # 직접 매매 손익(평가액 − 쓴 현금)만 빼서 V6 고점·중단선이 섞이지 않게
        px = {h['code']: h['price'] for h in b.get('holdings', [])}
        e -= sum(q * px.get(c, 0) for c, q in mb.items()) - net_cash
    # 고점·중단선은 두 번 연속 관측된 값으로만 움직인다: 모의 서버가 장 마감 뒤 이미 들어온 매도 대금을 '전날 매도분'으로 한 번 더 잡아
    # 총평가가 일시적으로 부풀었음 (2026-12-28 17시, +366,417원). 한 번 튄 값이 고점을 영구히 올리거나 중단선을 잘못 거는 것을 막음 (판단은 최대 반나절 늦어짐)
    prev = st.get('eq_last'); st['eq_last'] = e
    up = min(e, prev) if prev else e; dn = max(e, prev) if prev else e
    st['peak'] = max(st.get('peak') or up, up); dd = e / st['peak'] - 1
    if dn / st['peak'] - 1 <= HALT_DD and not st.get('halt'): st['halt'] = True; log(f'⚠ 중단선 도달: 고점 대비 {dd:.1%} (두 번 연속) → 신규 매수 중단')
    elif dd <= HALT_DD and not st.get('halt'): log(f'⚠ 고점 대비 {dd:.1%} — 한 번만 관측, 다음 관측에서도 같으면 중단')
    return e, b, dd

def send(k, side, code, qty, why, sig_px=None, exp_px=None, sleeve=''):
    if qty <= 0: return None
    if DRY: r = dict(ok=True, odno='DRY', msg='dry')
    else:
        try: r = k.order(side, code, qty)
        except Exception as e: r = dict(ok=False, msg=f'{type(e).__name__}: {e}'[:300])     # 연결 끊김 등 어떤 오류도 나머지 주문을 막지 않게
    journal(side=side, sleeve=sleeve, code=code, qty=qty, why=why, sig_px=sig_px, exp_px=exp_px, ok=r['ok'], odno=r.get('odno'), msg=r.get('msg'))
    log(f'{"주문" if r["ok"] else "실패"} {side} {sleeve} {code} {qty}주 ({why}) {r.get("msg", "")}')
    return r

# ---------- 일정별 작업 ----------
def cmd_check():
    k = KIS(); log('모드', k.mode, '계좌', (k.cano[:2] + '******-' + k.prdt) if k.cano else '(미설정)')
    k.token(); b = k.balance(); log(f'총평가 {b["eval"]:,.0f} · 예수금 {b["cash"]:,.0f} · 보유 {len(b["holdings"])}종목')
    p = k.price('005930'); log('삼성전자', p['price'])
    q = quotes(['005930']); log('네이버 시세', q.get('005930', {}).get('price'))
    last = pd.read_pickle(os.path.join(HERE, 'prices10.pkl'))['KOSPI'].index[-1]; log('데이터 마지막 날', last.date())
    st = load_state(); log('상태', {k_: len(v) if isinstance(v, list) else v for k_, v in st.items()})

def hold_in(st): return dict(vcp=st.get('vcp', []), n52=st.get('n52', []))

def cmd_plan():
    end = str(pd.read_pickle(os.path.join(HERE, 'prices10.pkl'))['KOSPI'].index[-1].date())
    st = load_state(); sig = run_signal(end, hold=hold_in(st))
    log('신호(마지막 종가 기준)', json.dumps(sig, ensure_ascii=False, default=str)[:3000]); return sig

def cmd_open():
    st = load_state()
    todo = [('v5', h) for h in st['v5']] + [('v5l', h) for h in st.get('v5l', [])]
    if not todo: log('v5·V5L 보유 없음 → 시가 매도 없음'); n52_open(); return
    k = kis(); held = {h['code']: h['qty'] for h in k.balance()['holdings']}
    gone = [(sl, h) for sl, h in todo if held.get(h['code'], 0) <= 0]       # 계좌에 없는 보유 → 팔 수 없으니 장부에서 뺀다 (10시까지 헛주문 반복 방지)
    if gone: log('⚠ 계좌에 없는 v5·V5L 보유 → 장부에서 삭제', [(sl, h['code']) for sl, h in gone])
    todo = [x for x in todo if x not in gone]
    pending = list(todo)
    for attempt in range(1000):                         # 횟수가 아니라 시각(oshift(10,0))으로 멈춤 (예전 200회 × 20초는 09:47에 끝나 '10시까지'가 아니었음)
        left = []
        for sl, h in pending:
            qty = min(h['qty'], held[h['code']])
            r = send(k, 'sell', h['code'], qty, f'{sl} 다음 날 시가 청산', sleeve=sl)
            if not (r and r['ok']): left.append((sl, h))
        pending = left
        if not pending or now().time() > oshift(10, 0): break
        time.sleep(20)          # 모의투자가 장 시작 전 주문을 거부하면 09:00 이후 재시도. 반대 논리 R10: v5는 늦게라도 반드시 판다 (다음 날 종가까지 들면 수익 소멸)
    for sl in ('v5', 'v5l'): st[sl] = [h for h in st.get(sl, []) if (sl, h) in pending]
    save_state(st)
    if pending: log('⚠ 시가 매도 실패', [(sl, h['code']) for sl, h in pending])
    n52_open(k)

def n52_open(k=None):
    """V6 N52: 전날 16:10 종가 기준 계획(st['n52_plan'])을 08:40 장 시작 동시호가에 시장가 매수 → 시가 체결 (백테스트 '다음 날 시가 매수')"""
    st = load_state(); plan = st.get('n52_plan') or {}
    items = plan.get('items', [])
    if not items: log('N52 매수 계획 없음'); return
    if now().time() > oshift(9, 5):                        # 늦게 깨어남(절전 등) → 시가가 아닌 값에 사게 되므로 백테스트와 다름 → 건너뜀
        log('⚠ N52 시가 매수 시간 지남 → 오늘 건너뜀', [x['code'] for x in items]); st['n52_plan'] = {}; save_state(st); return
    if plan.get('date', '') >= str(now().date()) or (now() - pd.Timestamp(plan['date'])).days > 5:
        log('N52 계획 날짜 이상 → 건너뜀', plan.get('date')); st['n52_plan'] = {}; save_state(st); return
    if st.get('halt'): log('중단선 상태 → N52 매수 없음'); st['n52_plan'] = {}; save_state(st); return
    k = k or kis(); e = k.balance()['eval']
    have = {h['code'] for sl in ('n52', 'vcp') for h in st.get(sl, [])}
    todo = [x for x in items if x['code'] not in have][:N52_K - len(st.get('n52', []))]
    log('N52 시가 매수 계획', [x['code'] + ' ' + x.get('name', '') for x in todo])
    for attempt in range(1000):                         # 시각(oshift(9,30))으로 멈춤 (예전 60회 × 20초는 약 09:00에 끝나 '09:30까지'가 아니었음)
        left = []
        for x in todo:
            c = x['code']; sp = x['close']
            try: a = k.auction(c); exp = a['exp_price'] or sp
            except Exception: exp = sp
            if exp >= sp * (1 + N52_LIMUP):
                journal(side='skip', sleeve='n52', code=c, qty=0, why=f'예상 시가 상한가 +{exp / sp - 1:.1%}', sig_px=sp, exp_px=exp, ok=False); log('N52 취소', c, '상한가 시가'); continue
            size = min(W_N52 * e / N52_K, x['cap1pct'])
            try: size = min(size, k.buyable(c)['cash'] * 0.98)
            except Exception: pass
            qty = math.floor(size / (exp * 1.02))
            if qty <= 0: log('N52 수량 0', c); continue
            r = send(k, 'buy', c, qty, 'n52 52주 신고가 (전날 종가 신호 → 시가 매수)', sig_px=sp, exp_px=exp, sleeve='n52')
            if r and r['ok']:
                st.setdefault('n52', []).append(dict(code=c, name=x.get('name', ''), qty=qty, entry_date=str(now().date()), sig_px=sp, exp_px=exp, odno=r.get('odno'))); save_state(st)
            else: left.append(x)
        todo = left
        if not todo or now().time() > oshift(9, 30): break
        time.sleep(20)          # 모의투자가 장 시작 전 주문을 거부하면 09:00 이후 재시도 (09:30까지)
    if todo: log('⚠ N52 매수 실패', [x['code'] for x in todo])
    st['n52_plan'] = {}; save_state(st)


# ---------- 1분봉 수집 (F7 결과 처리: 다음 사전 등록용 장중 DB) ----------
MINREC = dict(gen=0, last=0.0)                          # 1분봉 수집 세대 번호 · 마지막 저장 시각 (감시용)

def minute_recorder(until=dt.time(15, 36), gen=0):
    """09:00 ~ 15:35, 1분마다 전 종목·지수 현재가·누적 거래량(KRX·통합) → live/minute/YYYYMMDD.pkl
    매분 원자적 저장. 자기 세대가 아니면 즉시 종료(멈췄다 풀린 옛 스레드가 파일을 덮어쓰지 않게). 전용 세션 사용."""
    import traceback
    try:
        sess = requests.Session(); sess.headers['User-Agent'] = 'Mozilla/5.0'
        d = os.path.join(LIVE, 'minute'); os.makedirs(d, exist_ok=True); fn = os.path.join(d, f'{now():%Y%m%d}.pkl')
        codes = sorted({c for pk in ('prices10.pkl', 'pricesKSX.pkl', 'pricesKQ.pkl') for c in pd.read_pickle(os.path.join(HERE, pk)) if c != 'KOSPI'})
        rows = pd.read_pickle(fn).to_dict('records') if os.path.exists(fn) else []; n = 0
        MINREC['last'] = time.time(); log('1분봉 수집 시작', len(codes), '종목 · 세대', gen)
        d0 = now().date()
        while now().time() < until and MINREC['gen'] == gen and now().date() == d0:     # 날짜가 바뀌면(절전 후 다음 날 깨어남) 어제 파일에 쓰지 않게 종료
            t0 = time.time(); ts = now().replace(second=0, microsecond=0)
            if now().time() >= dt.time(9, 0):
                try:
                    q = quotes(codes, sess)
                    iq = index_quotes(sess)
                    if MINREC['gen'] != gen: break
                    for c, x in q.items():
                        rows.append(dict(ts=ts, code=c, price=x['price'], vol=x['vol'], ivol=x['ivol'], high=x['high'], low=x['low'], status=x['status']))
                    for k, x in iq.items(): rows.append(dict(ts=ts, code=k, price=x['price'], vol=np.nan, ivol=np.nan, high=x['high'], low=x['low'], status=''))
                    n += 1
                    pd.to_pickle(pd.DataFrame(rows), fn + f'.{gen}.tmp'); os.replace(fn + f'.{gen}.tmp', fn)   # 매분 원자적 저장
                    MINREC['last'] = time.time()
                except Exception as e: log('1분봉 수집 오류', repr(e))
            time.sleep(max(1, 60 - (time.time() - t0)))
        log('1분봉 수집 종료 · 세대', gen, n, '분', len(rows), '행')
    except Exception:
        log('1분봉 수집 스레드 비정상 종료', traceback.format_exc()[-800:])

def start_minute_recorder():
    import threading
    MINREC['gen'] += 1; MINREC['last'] = time.time()
    th = threading.Thread(target=minute_recorder, kwargs=dict(gen=MINREC['gen']), daemon=True); th.start(); return th

def check_minute_recorder(stall=180):
    """장중(09:01~15:30) 저장이 stall초 넘게 끊기면 새 세대로 다시 띄움"""
    t = now().time()
    if dt.time(9, 1) <= t <= dt.time(15, 30) and time.time() - MINREC['last'] > stall:
        log(f'⚠ 1분봉 저장 {int(time.time() - MINREC["last"])}초 끊김 → 수집 스레드 재시작'); start_minute_recorder()

def cmd_watch(until=dt.time(15, 9)):
    log('VCP 손절 감시 시작'); d0 = now().date()
    while now().time() < until and now().date() == d0:          # 절전 후 다음 날 깨어나면 끝내고 데몬이 새 날 작업(늦은 시가 매도 등)부터
        st = load_state(); hv = [h for h in st['vcp'] if h.get('stop')]
        if hv:
            q = quotes([h['code'] for h in hv]); k = None
            for h in hv:
                px = q.get(h['code'], {}).get('price')
                if px and px <= h['stop']:
                    k = k or kis(); held = {x['code']: x['qty'] for x in k.balance()['holdings']}
                    qty = min(h['qty'], held.get(h['code'], 0))       # 실제 보유만큼만 (일부 체결·직접 매도 시 헛주문 반복 방지)
                    if qty <= 0:
                        log('⚠ 계좌에 없는 VCP 보유 → 장부에서 삭제', h['code']); st['vcp'] = [x for x in st['vcp'] if x['code'] != h['code']]; save_state(st); continue
                    r = send(k, 'sell', h['code'], qty, f'VCP 손절 {px:,.0f} ≤ {h["stop"]:,.0f}', sig_px=h['stop'], exp_px=px, sleeve='vcp')
                    if r and r['ok']: st['vcp'] = [x for x in st['vcp'] if x['code'] != h['code']]; save_state(st)
        check_minute_recorder()
        time.sleep(60)

def cmd_preclose():
    st = load_state(); k = kis(); day = now().date()
    wait_until(15, 10)
    if not wait_catchup(dt.time(15, 19), '15:10 판단'):          # 자료 파일을 쓰는 중이거나 어제 봉이 아직 없음 → 오늘 종가 판단 중단
        log('⚠ 데이터 따라잡기 갱신이 안 끝남 → 오늘 종가 판단 중단'); return
    lbp, q = snapshot_livebar()
    sig = run_signal(str(now().date()), lbp, hold_in(st))
    try: shadow_record(sig, '15:10', q)
    except Exception as ex: log('그림자 기록 실패', ex)
    e, b, dd = equity(k, st); save_state(st)
    log(f'{VERSION} 계좌 {e:,.0f} · 고점 대비 {dd:.1%} · 시장필터 {sig["filters"]} · v5 {len(sig["v5_buy"])} · VCP {len(sig["vcp_buy"])} · VCP 청산 {len(sig["vcp_exit"])} · N52 청산 {len(sig.get("n52_exit", []))}')
    wait_until(15, 20, 10)                                     # 종가 동시호가 (15:20~15:30)
    if now().time() > dt.time(15, 29) or now().date() != day:  # 절전 등으로 장 마감 뒤에 깨어남 → 끝난 장에 주문하지 않음
        log('⚠ 종가 동시호가 시간 지남 → 오늘 종가 주문 건너뜀', now()); return
    held = {h['code']: h['qty'] for h in k.balance()['holdings']}
    for sl, exits in (('vcp', sig['vcp_exit']), ('n52', sig.get('n52_exit', []))):
        for x in exits:
            h = next((h for h in st.get(sl, []) if h['code'] == x['code']), None)
            if not h: continue
            qty = min(h['qty'], held.get(h['code'], 0))
            if qty <= 0:                                    # 장부엔 있는데 계좌엔 없음(직접 매도·미체결) → 주문 없이 장부에서 삭제 (예전엔 None['ok'] 오류로 종가 매수 전체가 멈췄음)
                log('⚠ 계좌에 없는 V6 보유 → 장부에서 삭제', sl, h['code']); st[sl] = [y for y in st[sl] if y['code'] != h['code']]; continue
            r = send(k, 'sell', h['code'], qty, sl.upper() + ' ' + x['why'], sig_px=x.get('close'), sleeve=sl)
            if r and r['ok']: st[sl] = [y for y in st[sl] if y['code'] != h['code']]
    save_state(st)
    if st.get('halt'): log('중단선 상태 → 신규 매수 없음'); return
    plans = [('v5', x, W_V5 * e / V5_K) for x in sig['v5_buy'][:V5_K - len(st['v5'])]]
    have = {h['code'] for h in st['vcp']} | {h['code'] for h in st['v5']} | {h['code'] for h in st.get('n52', [])}
    plans += [('vcp', x, W_VCP * e / VCP_K) for x in [y for y in sig['vcp_buy'] if y['code'] not in have][:VCP_K - len(st['vcp'])]]
    have |= {x['code'] for _, x, _ in plans} | {h['code'] for h in st['v5l']}
    plans += [('v5l', x, W_V5L * e) for x in [y for y in sig.get('v5l_buy', []) if y['code'] not in have][:V5_K - len(st['v5l'])]]
    log('V5L 후보', [x['code'] + ' ' + x.get('name', '') for x in sig.get('v5l_buy', [])])
    for sleeve, x, budget in plans:
        c = x['code']; sp = q.get(c, {}).get('price') or x['close']
        try: a = k.auction(c); exp = a['exp_price'] or sp
        except Exception: exp = sp
        if exp > sp * (1 + AUCTION_MAX):
            journal(side='skip', sleeve=sleeve, code=c, qty=0, why=f'동시호가 예상가 +{exp / sp - 1:.1%}', sig_px=sp, exp_px=exp, ok=False); log('취소', c, '예상가 과열'); continue
        size = min(budget, x['cap1pct'])
        try: size = min(size, k.buyable(c)['cash'] * 0.98)
        except Exception: pass
        qty = math.floor(size / exp)
        if qty <= 0: log('수량 0', c); continue
        r = send(k, 'buy', c, qty, f'{sleeve} 신호', sig_px=sp, exp_px=exp, sleeve=sleeve)
        if r and r['ok']:
            pos = dict(code=c, name=x.get('name', ''), qty=qty, entry_date=str(now().date()), sig_px=sp, exp_px=exp, odno=r.get('odno'))
            if sleeve == 'vcp': pos['stop'] = x['stop']
            st.setdefault(sleeve, []).append(pos); save_state(st)

def reconcile(k, st, fl, day=None):
    """오늘 매수한 V6 보유의 체결 수량·가격 반영 (주문별 목록 → 없으면 잔고 대체). 체결 확인 안 된 오늘 매수는 장부에서 뺀다."""
    # 체결가·수량 반영 + 구현 부족분 (매수: 체결가/신호가 − 1, 매도: 신호가/체결가 − 1 → +면 손해)
    day = day or str(now().date()); by, byo = {}, {}
    try: mo = set(pd.read_csv(os.path.join(LIVE, 'manual_orders.csv'), dtype=str, encoding='utf-8-sig').odno.dropna().str.lstrip('0'))
    except Exception: mo = set()
    for f in fl:
        if f['filled'] > 0 and str(f.get('odno') or '').lstrip('0') not in mo:     # 사용자 직접 주문은 V6 대조에서 제외
            by.setdefault((f['code'], f['side']), []).append(f)
            if f.get('odno'): byo.setdefault(str(f['odno']).lstrip('0'), []).append(f)
    # 모의투자 서버는 주문별 체결 목록을 비워 보냄(합계만) → 목록이 비면 잔고(종목별 수량·평균가)로 대조 (2026-12-23 발견)
    bal = {x['code']: x for x in k.balance()['holdings']} if not by else {}
    mbk = manual_book(); used = {}
    for sleeve in ('v5', 'vcp', 'v5l', 'n52'):                  # 오늘 전에 들어온 V6 보유는 잔고에서 먼저 뺀다
        for h in st.get(sleeve, []):
            if h.get('entry_date') != day: used[h['code']] = used.get(h['code'], 0) + int(h.get('qty', 0))
    for sleeve in ('v5', 'vcp', 'v5l', 'n52'):
        st.setdefault(sleeve, [])
        for h in st.get(sleeve, []):
            f = byo.get(str(h.get('odno') or '').lstrip('0')) if h.get('odno') else None      # V6: 주문번호로 대조 (같은 날 두 바구니가 같은 종목을 사도 안 섞임)
            f = f or by.get((h['code'], 'buy'))
            if not f and bal and h.get('entry_date') == day and h['code'] in bal:
                x = bal[h['code']]; free = int(x['qty']) - used.get(h['code'], 0) - mbk.get(h['code'], 0)
                q = max(0, min(int(h.get('qty', 0)), free))
                if q > 0:
                    used[h['code']] = used.get(h['code'], 0) + q
                    f = [dict(filled=q, amount=q * float(x['avg']))]
                    log('체결 대조(잔고 대체)', sleeve, h['code'], q, '주 평균', x['avg'], '· 같은 종목을 전에 보유했으면 평균가는 섞인 값')
            if f and h.get('entry_date') == day:
                qty = sum(x['filled'] for x in f); avg = sum(x['amount'] for x in f) / max(qty, 1)
                h['qty'] = qty; h['entry_px'] = avg; h['shortfall'] = round(avg / h['sig_px'] - 1, 5)
                journal(side='fill', sleeve=sleeve, code=h['code'], qty=qty, why='매수 체결', sig_px=h['sig_px'], exp_px=avg, ok=True, msg=f'구현 부족분 {h["shortfall"]:+.3%}')
        st[sleeve] = [h for h in st[sleeve] if h.get('qty', 0) > 0 and not (h.get('entry_date') == day and 'entry_px' not in h and not DRY)]

def late_reconcile():
    """절전 등으로 지난 장날 16:10 마감 대조를 놓친 경우: 그날 매수분을 지금 잔고로 대조 (장 시작 매도 전에 호출해야 잔고가 전날 종가 그대로).
    체결 확인 안 된 매수는 장부에서 빠진다 → 없는 주식을 계속 팔려는 '유령 보유' 방지 (2026-12-28 점검)"""
    st = load_state(); today = str(now().date())
    days = sorted({h['entry_date'] for sl in ('v5', 'vcp', 'v5l', 'n52') for h in st.get(sl, [])     # 대조가 끝난 매수는 모두 entry_px가 있거나 빠짐 → 없는 지난 매수 = 대조 누락
                   if h.get('entry_date', today) < today and 'entry_px' not in h})          # (절전으로 마감을 놓친 날 + 12/22처럼 마감은 돌았지만 KIS 장애로 대조만 실패한 날)
    if not days or DRY: return
    k = kis()
    for d in days:
        log('⚠ 지난 장날 마감 대조 누락 → 지금 잔고로 대조', d)
        try: reconcile(k, st, [], day=d)
        except Exception as ex: log('늦은 대조 실패', d, ex)
    save_state(st)

BACKUP_FILES = ('prices10.pkl', 'pricesKSX.pkl', 'pricesKQ.pkl', 'kis_flow.pkl', 'kis_prog.pkl')
def backup_data(keep=5):
    """마감 갱신 직전 가격 DB·수급 누적 파일을 live/backup/YYYYMMDD 로 복사, 최근 keep일만 남김 (약 160MB/일).
    git 제외 파일이라 다른 사본이 없음 → 깨지거나 잘못 갱신되면 여기서 되살림 (2026-12-28 점검)"""
    import shutil
    root = os.path.join(LIVE, 'backup'); d = os.path.join(root, f'{now():%Y%m%d}'); os.makedirs(d, exist_ok=True)
    for f in BACKUP_FILES:
        src = os.path.join(HERE, f)
        if os.path.exists(src): shutil.copy2(src, os.path.join(d, f))
    days = sorted(x for x in os.listdir(root) if x.isdigit())
    for x in days[:-keep]: shutil.rmtree(os.path.join(root, x), ignore_errors=True)
    return d

FIXED_CLOSED = {(1, 1), (3, 1), (5, 1), (5, 5), (6, 6), (8, 15), (10, 3), (10, 9), (12, 25), (12, 31)}   # 날짜가 고정된 KRX 휴장일 (설·추석·대체휴일은 해마다 달라 제외 → 그날 뒤엔 헛갱신 한 번)
CATCHUP = {}
def catchup_update():
    """지난 장날 데이터 갱신(16:10 마감 작업)을 놓쳤으면 지금 백그라운드로 갱신. live_update는 15:40 전 실행이면 어제까지만 붙여 미완성 봉이 없다.
    없으면 15:10 신호가 하루 빠진 자료에 오늘 봉을 붙여 계산됨 (2026-12-28 점검). 직전 평일이 휴장이었으면 헛갱신 한 번 (해 없음)."""
    pd_ = now().date() - dt.timedelta(days=1)
    while pd_.weekday() >= 5 or (pd_.month, pd_.day) in FIXED_CLOSED: pd_ -= dt.timedelta(days=1)
    if os.path.exists(os.path.join(LIVE, f'report_{pd_:%Y%m%d}.md')): return
    last = pd.read_pickle(os.path.join(HERE, 'prices10.pkl'))['KOSPI'].index[-1].date()
    if last >= pd_: return
    log('⚠ 지난 장날 데이터 갱신 누락 → 백그라운드 갱신 시작', pd_, '· 데이터 마지막', last)
    CATCHUP['p'] = subprocess.Popen([sys.executable, os.path.join(HERE, 'live_update.py')], cwd=HERE, stdout=open(os.path.join(LIVE, 'catchup_update.log'), 'a', encoding='utf-8'), stderr=subprocess.STDOUT)

def wait_catchup(until, why):
    """따라잡기 갱신이 돌고 있으면 until까지 기다림. 끝나면 True, 아직이면 False"""
    p = CATCHUP.get('p')
    if not p or p.poll() is not None: return True
    log('데이터 따라잡기 갱신 진행 중 → 기다림', why)
    while p.poll() is None and now().time() < until: time.sleep(20)
    return p.poll() is not None

def cmd_eod():
    st = load_state(); today = now().strftime('%Y%m%d'); k = None
    try:
        k = kis(); fl = k.fills(today)
        pd.DataFrame(fl).to_csv(os.path.join(LIVE, f'fills_{today}.csv'), index=False, encoding='utf-8-sig')
        reconcile(k, st, fl)
        e, b, dd = equity(k, st)
        ep = os.path.join(LIVE, 'equity.csv')
        pd.DataFrame([dict(date=str(now().date()), equity=e, cash=b.get('cash'), peak=st.get('peak'), dd=dd, n_hold=len(b.get('holdings', [])))]).to_csv(ep, mode='a', header=not os.path.exists(ep), index=False, encoding='utf-8')
    except Exception as ex:
        log('체결 대조 실패', ex); e, dd = None, None
    save_state(st)
    wait_catchup(dt.time(23, 0), '마감 갱신')                        # 같은 자료 파일에 두 갱신이 동시에 쓰지 않게
    try: backup_data()
    except Exception as ex: log('자료 백업 실패', ex)
    r = subprocess.run([sys.executable, os.path.join(HERE, 'live_update.py')], cwd=HERE, capture_output=True, text=True, encoding='utf-8'); log(r.stdout.strip().splitlines()[-1] if r.stdout else r.stderr[-300:])
    sig = cmd_plan()
    try:
        if sig.get('date') == str(now().date()): shadow_record(sig, '종가'); shadow_record(sig, '종가', suffix='_종가')
        shadow_settle()
    except Exception as ex: log('그림자 정산 실패', ex)
    if sig.get('date') == str(now().date()):            # V6 N52: 오늘 종가 신호 → 내일 08:40 시가 매수 계획
        have = {h['code'] for sl in ('n52', 'vcp') for h in st.get(sl, [])}
        items = [x for x in sig.get('n52_buy', []) if x['code'] not in have][:max(0, N52_K - len(st.get('n52', [])))]
        st['n52_plan'] = dict(date=sig['date'], items=items); save_state(st)
        log('N52 내일 시가 매수 계획', [x['code'] + ' ' + x.get('name', '') for x in items])
    rep = [f'# 모의투자 일일 보고 {now():%Y-%m-%d} ({VERSION})', '', f'- 계좌 평가: {e:,.0f}원 · 고점 대비 {dd:.1%} · 신규 매수 {"중단" if st.get("halt") else "가능"}' if e else '- 계좌 조회 실패',
           f'- 시장 필터 (종가 기준): {sig["filters"]}', f'- v5 보유 (내일 시가 매도): {[h["code"] + " " + h.get("name", "") for h in st["v5"]]}',
           f'- VCP 보유: {[(h["code"], h.get("name", ""), h.get("stop")) for h in st["vcp"]]}',
           f'- V5L 보유 (실험, 내일 시가 매도): {[(h["code"] + " " + h.get("name", ""), h.get("qty"), h.get("entry_px"), h.get("shortfall")) for h in st.get("v5l", [])]}',
           f'- N52 보유 (20일선 이탈 시 종가 매도): {[(h["code"] + " " + h.get("name", ""), h.get("qty"), h.get("entry_px"), h.get("entry_date")) for h in st.get("n52", [])]}',
           f'- N52 내일 08:40 시가 매수 계획: {[x["code"] + " " + x.get("name", "") for x in (st.get("n52_plan") or {}).get("items", [])]}',
           f'- 종가 기준 신호 (참고, 실제 매수는 15:10 판단): v5 {[x["code"] + " " + x["name"] for x in sig["v5_buy"]]} · VCP {[x["code"] + " " + x["name"] for x in sig["vcp_buy"]]} · VCP 청산 {sig["vcp_exit"]}']
    open(os.path.join(LIVE, f'report_{today}.md'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n'); log('\n'.join(rep))
    try:                                                  # 대시보드 모의투자 일지 자동 반영 (빌드 · 커밋 · 푸시)
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'dash_daily.py')], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)
        out = (r.stdout or r.stderr).strip()
        log('대시보드 일지', out.splitlines()[-1][:300] if out else r.returncode)
    except Exception as ex: log('대시보드 일지 실패', ex)
    try:                                                  # KIS 투자자 수급 누적 (F9 후보 표본, 약 40분 · 백그라운드)
        subprocess.Popen([sys.executable, os.path.join(ROOT, 'tools', 'kis_flow.py')], cwd=ROOT, stdout=open(os.path.join(LIVE, 'kis_flow.log'), 'a', encoding='utf-8'), stderr=subprocess.STDOUT)
        log('KIS 수급 누적 시작 (백그라운드)')
    except Exception as ex: log('KIS 수급 누적 실패', ex)

def _daemon_lock():
    """중복 실행 방지: live/daemon.pid 의 프로세스가 살아 있으면 종료"""
    pf = os.path.join(LIVE, 'daemon.pid')
    if os.path.exists(pf):
        try:
            pid = int(open(pf).read().strip())
            out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True).stdout.decode('cp949', errors='replace')
            if str(pid) in out and 'python' in out.lower(): log('이미 실행 중인 데몬 PID', pid, '→ 종료'); sys.exit(0)
        except ValueError: pass
    open(pf, 'w').write(str(os.getpid()))

def cmd_daemon():
    _daemon_lock()
    log('데몬 시작', '(DRY)' if DRY else '', 'PID', os.getpid())
    while True:
        d = now(); day = d.date()
        if d.weekday() >= 5: time.sleep(3600); continue
        if d.time() < dt.time(8, 40): wait_until(8, 40)
        if now().date() != day: continue                        # 기다리는 동안 날짜가 바뀜(절전 등) → 새 날로 다시
        if not is_trading_day() and now().time() < dt.time(9, 30):
            wait_until(9, 6)
            if not is_trading_day(): log('휴장일'); wait_until(23, 59); time.sleep(120); continue
        try: late_reconcile()
        except Exception as e: log('늦은 대조 오류', e)
        try: catchup_update()
        except Exception as e: log('따라잡기 갱신 오류', e)
        if now().time() < dt.time(15, 30):
            try: start_minute_recorder()
            except Exception as e: log('1분봉 수집 시작 오류', e)
        if now().time() < dt.time(15, 15):                      # 09:05 뒤에 깨어나도 v5·V5L은 늦게라도 판다 (N52 시가 매수는 n52_open이 09:05 뒤면 건너뜀)
            if now().time() > oshift(9, 5): log('⚠ 장 시작 작업 늦게 실행 (절전 등)', now().strftime('%H:%M'))
            try: cmd_open()
            except Exception as e: log('open 오류', e)
        if now().time() < dt.time(15, 9) and now().date() == day:
            try: cmd_watch()
            except Exception as e: log('watch 오류', e)
        if now().time() < dt.time(15, 19) and now().date() == day:
            try: cmd_preclose()
            except Exception as e: log('preclose 오류', e)
        if now().date() == day and now().time() < dt.time(16, 10): wait_until(16, 10)
        if now().date() != day:                                 # 16:10 전에 잠들어 다음 날 깨어남 → 어제 마감 작업을 오늘 장중에 돌리지 않음 (다음 루프의 late_reconcile가 대조)
            log('⚠ 날짜가 바뀜 (절전 등) → 어제 마감 작업 건너뜀', day); continue
        if now().time() < dt.time(23, 0) and os.path.exists(os.path.join(LIVE, f'report_{day:%Y%m%d}.md')):
            log('오늘 마감 작업 이미 끝남 → 건너뜀 (재시작 중복 방지)')
        elif now().time() < dt.time(23, 0):
            try: cmd_eod()
            except Exception as e: log('eod 오류', e)
        wait_until(23, 59); time.sleep(120)

if __name__ == '__main__':
    if sys.stdout is None:          # pythonw (작업 스케줄러, 창 없음) → 출력·오류를 로그 파일로
        sys.stdout = sys.stderr = open(os.path.join(LIVE, 'daemon_console.log'), 'a', encoding='utf-8', buffering=1)
    sys.stdout.reconfigure(encoding='utf-8')
    c = sys.argv[1] if len(sys.argv) > 1 else 'check'
    {'check': cmd_check, 'plan': cmd_plan, 'open': cmd_open, 'watch': cmd_watch, 'preclose': cmd_preclose, 'eod': cmd_eod, 'daemon': cmd_daemon}[c]()
