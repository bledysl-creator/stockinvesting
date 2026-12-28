"""사용자 직접 지시 주문 (모의투자 전용) — 주문 전 점검 · 먼저 기록 · 체결 확인 · 직접 보유 장부.
사용: python tools/manual_order.py buy|sell 종목코드 수량 [--limit 가격] [--max 금액] [--force] [--dry]
  기본 시장가. --limit 지정가. --max 1회 주문 금액 상한(기본 2,000,000원). --force 경고성 차단 무시(거래정지·하한가 매도 등 체결 불가 차단은 유지).
기록: sim10/live/manual_orders.csv (주문 전 'sent' 행 → 결과 행), 직접 보유: sim10/live/manual_book.json (데몬이 V6 계산에서 제외)"""
import os, sys, json, argparse, datetime as dt
import pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'tools'))
from kis import KIS
LIVE = os.path.join(ROOT, 'sim10', 'live'); LOG = os.path.join(LIVE, 'manual_orders.csv'); BOOK = os.path.join(LIVE, 'manual_book.json'); STATE = os.path.join(LIVE, 'state.json')
FEE, TAX = 0.00014, 0.0020      # 모의 수수료·매도세 추정 (12/24 실측: 왕복 108.9만 원에 1,233원 ≈ 0.20%·매도 + 0.014%·양쪽)
NAMES = {}
for _m in ('meta10.csv', 'metaKSX.csv', 'metaKQ.csv'):
    try: _d = pd.read_csv(os.path.join(ROOT, 'sim10', _m), dtype={'Code': str}); NAMES.update(dict(zip(_d.Code.str.zfill(6), _d.Name)))
    except Exception: pass
COLS = ['ts', 'stage', 'side', 'code', 'name', 'qty', 'kind', 'limit', 'ok', 'odno', 'filled', 'avg', 'msg']

def rec(**kw):
    row = {c: kw.get(c, '') for c in COLS}; row['ts'] = f'{dt.datetime.now():%Y-%m-%d %H:%M:%S}'
    pd.DataFrame([row]).to_csv(LOG, mode='a', header=not os.path.exists(LOG), index=False, encoding='utf-8-sig')

def book_load():
    try: return json.load(open(BOOK, encoding='utf-8'))
    except Exception: return {'hold': {}}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('side', choices=['buy', 'sell']); ap.add_argument('code'); ap.add_argument('qty', type=int)
    ap.add_argument('--limit', type=float, default=0); ap.add_argument('--max', type=float, default=2_000_000); ap.add_argument('--force', action='store_true'); ap.add_argument('--dry', action='store_true')
    a = ap.parse_args(); code = a.code.zfill(6); now = dt.datetime.now(); t = now.time()
    k = KIS(allow_order=True)
    if k.mode != 'paper': sys.exit('✗ 모의투자 계좌가 아니면 주문하지 않습니다')
    if a.qty <= 0: sys.exit('✗ 수량은 1 이상')
    block, warn = [], []
    # 1) 시간: 정규장 연속 매매만 기본 허용, 데몬 주문 시간대와 겹치면 차단
    if now.weekday() >= 5: block.append('주말')
    if not (dt.time(9, 0, 30) <= t <= dt.time(15, 19, 30)): (block if not (dt.time(8, 30) <= t < dt.time(15, 30)) else warn).append(f'정규장 연속 매매 시간(09:00:30~15:19:30) 밖 — {"동시호가로 체결" if dt.time(8, 30) <= t < dt.time(15, 30) else "주문 거부됨"}')
    if dt.time(8, 38) <= t <= dt.time(9, 6) or dt.time(15, 8) <= t <= dt.time(15, 32): warn.append('데몬 자동 주문 시간대(08:38~09:06, 15:08~15:32)와 겹침')
    # 2) 종목 상태·가격 제한
    p = k.price(code); raw = p['raw']; px = p['price']
    if px <= 0: block.append('현재가 없음(코드 확인)')
    if raw.get('temp_stop_yn') == 'Y': block.append('거래정지')
    if raw.get('vi_cls_code', 'N') not in ('N', '', None): warn.append(f'VI 발동 중({raw.get("vi_cls_code")}) — 2분 단일가, 시장가 체결 지연')
    if raw.get('mang_issu_cls_code', 'N') not in ('N', '', None) or raw.get('invt_caful_yn') == 'Y': warn.append('관리·투자주의 종목')
    if a.side == 'buy' and px >= p['upper'] > 0: warn.append('상한가 — 매수 체결 안 될 수 있음')
    if a.side == 'sell' and 0 < px <= p['lower']: warn.append('하한가 — 매도 체결 안 될 수 있음')
    if a.limit and p['upper'] > 0 and not (p['lower'] <= a.limit <= p['upper']): block.append(f'지정가 {a.limit:,.0f}가 가격 제한폭({p["lower"]:,.0f}~{p["upper"]:,.0f}) 밖')
    amt = (a.limit or px) * a.qty
    if amt > a.max: warn.append(f'주문 금액 {amt:,.0f}원 > 상한 {a.max:,.0f}원 (--max 로 변경)')
    # 3) 자금·수량
    b = k.balance(); held = {h['code']: h['qty'] for h in b['holdings']}
    name = next((h['name'] for h in b['holdings'] if h['code'] == code), '') or NAMES.get(code, code)
    st = json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {}
    v6q = sum(int(h.get('qty', 0)) for sl in ('v5', 'vcp', 'v5l', 'n52') for h in st.get(sl, []) if h.get('code') == code)
    bk = book_load(); mq = int(bk['hold'].get(code, 0))
    if a.side == 'buy':
        cash = k.buyable(code, a.limit)['cash']
        if amt * 1.003 > cash: block.append(f'매수 가능 금액 부족 ({cash:,.0f}원)')
    else:
        if a.qty > held.get(code, 0): block.append(f'보유 {held.get(code, 0)}주보다 많이 팔 수 없음')
        elif a.qty > held.get(code, 0) - v6q: warn.append(f'V6 자동매매 보유 {v6q}주를 건드림 (직접 보유 {mq}주) — 데몬 장부와 어긋남')
    print(f'{name}({code}) 현재가 {px:,.0f} · 상한 {p["upper"]:,.0f} 하한 {p["lower"]:,.0f} · {a.side} {a.qty}주 {"지정가 " + format(a.limit, ",.0f") if a.limit else "시장가"} ≈ {amt:,.0f}원 · 보유 {held.get(code, 0)}주(V6 {v6q} · 직접 {mq})')
    for w in warn: print('  ⚠', w)
    for x in block: print('  ✗', x)
    if block or (warn and not a.force):
        rec(stage='blocked', side=a.side, code=code, name=name, qty=a.qty, kind='limit' if a.limit else 'market', limit=a.limit or '', ok=False, msg=' / '.join(block + warn))
        sys.exit('주문 안 함' + ('' if block else ' (경고를 확인했으면 --force)'))
    if a.dry: print('DRY: 점검 통과, 주문은 보내지 않음'); return
    rec(stage='sent', side=a.side, code=code, name=name, qty=a.qty, kind='limit' if a.limit else 'market', limit=a.limit or '')      # 먼저 기록 (중간에 끊겨도 흔적이 남게)
    r = k.order(a.side, code, a.qty, price=a.limit, kind='limit' if a.limit else 'market')
    if not r.get('ok'):
        rec(stage='failed' if not r.get('unknown') else 'unknown', side=a.side, code=code, name=name, qty=a.qty, ok=False, msg=r.get('msg', ''))
        sys.exit(f'✗ 주문 실패: {r.get("msg")}' + (' — 재전송하지 말고 잔고부터 확인' if r.get('unknown') else ''))
    f = k.order_fill(r.get('odno'), wait=30, qty=a.qty, snap=r.get('snap')) or {}
    q = int(f.get('filled', 0)); avg = f.get('avg', 0)
    rec(stage='filled' if q >= a.qty else ('partial' if q else 'accepted'), side=a.side, code=code, name=name, qty=a.qty, ok=True, odno=r.get('odno') or '', filled=q, avg=round(avg, 2), msg=f"{r.get('msg', '')} · 체결 확인: {f.get('src', '없음')}")
    if q:
        h = bk['hold']; h[code] = max(0, int(h.get(code, 0)) + (q if a.side == 'buy' else -q))
        if a.side == 'sell' and q > mq: h[code] = 0                     # V6 몫까지 판 경우 직접 보유는 0
        amt = q * avg; cost = amt * (FEE + (TAX if a.side == 'sell' else 0))  # 수수료·세금 추정치 포함 (빠지면 비용이 V6 손익으로 샘, 12/24 실측 1,233원)
        bk['net_cash'] = round(float(bk.get('net_cash', 0)) + (amt + cost if a.side == 'buy' else -amt + cost), 2)     # V6 계산에서 직접 매매 손익만 빼기 위한 현금 순액
        bk['hold'] = {c: v for c, v in h.items() if v > 0}; bk['updated'] = f'{dt.datetime.now():%Y-%m-%d %H:%M:%S}'
        with open(BOOK + '.tmp', 'w', encoding='utf-8') as fh: json.dump(bk, fh, ensure_ascii=False, indent=1)
        os.replace(BOOK + '.tmp', BOOK)                                  # 원자적 교체 (쓰는 중 끊겨도 장부 안 깨짐)
    print(f'✓ 주문번호 {r.get("odno")} · 체결 {q}/{a.qty}주' + (f' · 평균 {avg:,.0f}원' if q else ' · 아직 미체결(지정가면 대기 중)') + (f' · {r["msg"]}' if r.get('verified') else ''))
    print('  직접 보유:', book_load()['hold'])

if __name__ == '__main__': main()
