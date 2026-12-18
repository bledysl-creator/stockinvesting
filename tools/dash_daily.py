"""모의투자 일지 → 대시보드 자동 반영 (매 거래일 장 마감 처리 뒤 daemon이 실행)
1) 그날 기록 수집: 계좌·필터·주문·체결(구현 부족분)·v5/v5e 그림자·누적 비교·1분봉·데이터 문제
2) 개선·수정: 그날 git 커밋 제목 (daily: 커밋 제외) + dash_src/notes.json 수동 메모
3) 부족한 점: 자동 감지 (오류·빠진 단계·1분봉 누락·체결 오차 > 0.2% 등) + 수동 메모
4) dash_src/data10.json['daily'] 갱신 → node tools/dash_build.mjs → docs 커밋·푸시
사용: python tools/dash_daily.py [YYYY-MM-DD] [--no-push]"""
import os, sys, json, re, glob, shutil, subprocess, datetime as dt
import pandas as pd, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SIM = os.path.join(ROOT, 'sim10'); LIVE = os.path.join(SIM, 'live')
HIST = os.path.join(LIVE, 'daily_hist.json'); NOTES = os.path.join(ROOT, 'dash_src', 'notes.json')
GIT = shutil.which('git') or r'C:\Program Files\Git\cmd\git.exe'; NODE = shutil.which('node') or r'C:\Program Files\nodejs\node.exe'

def f(v, d=2):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return None if (np.isnan(v) or np.isinf(v)) else round(v, d)

def sh(*a): return subprocess.run(list(a), cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace')

def collect(day):
    D = str(day); ymd = day.strftime('%Y%m%d'); R = dict(date=D)
    # 계좌
    eq = pd.read_csv(os.path.join(LIVE, 'equity.csv'), dtype={'date': str}) if os.path.exists(os.path.join(LIVE, 'equity.csv')) else pd.DataFrame(columns=['date', 'equity', 'dd'])
    row = eq[eq.date == D].tail(1)
    R['equity'] = f(row.equity.iloc[0], 0) if len(row) else None; R['dd'] = f(row.dd.iloc[0] * 100, 2) if len(row) else None
    prev = eq[eq.date < D].tail(1); R['pnl'] = f(row.equity.iloc[0] - prev.equity.iloc[0], 0) if len(row) and len(prev) else None
    R['pnl_pct'] = f((row.equity.iloc[0] / prev.equity.iloc[0] - 1) * 100, 2) if len(row) and len(prev) else None
    st = json.load(open(os.path.join(LIVE, 'state.json'), encoding='utf-8'))
    R['hold_v5'] = [h['code'] + ' ' + h.get('name', '') for h in st['v5']]; R['hold_vcp'] = [h['code'] + ' ' + h.get('name', '') for h in st['vcp']]; R['halt'] = bool(st.get('halt')); R['hold_n52'] = [h['code'] + ' ' + h.get('name', '') for h in st.get('n52', [])]; R['version'] = 'V6' if 'n52' in st else 'OLD'
    # 필터 (15:10 장중 판단 우선, 없으면 종가 신호)
    sig = None
    for p in (f'signal_{D}_live.json', f'signal_{D}.json'):
        if os.path.exists(os.path.join(LIVE, p)): sig = json.load(open(os.path.join(LIVE, p), encoding='utf-8')); R['sig_src'] = '15:10 장중' if 'live' in p else '종가'; break
    R['filters'] = sig.get('filters', {}) if sig else {}
    R['sig'] = {k: [x['code'] + ' ' + x.get('name', '') for x in sig.get(k, [])] for k in ('v5_buy', 'v5e_buy', 'vcp_buy', 'n52_buy')} if sig else {}
    R['vcp_exit'] = [x['code'] + ' ' + x.get('name', '') + ' (' + x.get('why', '') + ')' for x in sig.get('vcp_exit', [])] if sig else []
    # 주문·체결
    jp = os.path.join(LIVE, 'journal.csv'); J = pd.read_csv(jp, dtype={'code': str}, encoding='utf-8-sig') if os.path.exists(jp) else pd.DataFrame(columns=['ts'])
    J = J[J.ts.astype(str).str.startswith(D)] if len(J) else J
    R['orders'] = [[str(r.ts)[11:16], r.get('side', ''), r.get('sleeve', ''), r.get('code', ''), r.get('qty', ''), str(r.get('why', ''))[:40], 'OK' if r.get('ok') in (True, 'True') else '실패'] for _, r in J.iterrows()]
    sf = J[(J.get('side', pd.Series(dtype=str)) == 'fill')] if len(J) else J
    R['shortfall'] = [[r.code, str(r.get('msg', ''))] for _, r in sf.iterrows()] if len(sf) else []
    # 그림자
    sp = os.path.join(LIVE, 'shadow.csv'); S = pd.read_csv(sp, dtype={'code': str, 'date': str, 'exit_date': str}, encoding='utf-8-sig') if os.path.exists(sp) else pd.DataFrame()
    if len(S):
        R['shadow_today'] = [[r.model, r.code if isinstance(r.code, str) else '', r['name'], r.src, f(r.close, 0)] for _, r in S[S.date == D].iterrows()]
        R['shadow_settled'] = [[r.model, r.date, r.code, r['name'], f(r.ret_net * 100, 2)] for _, r in S[S.exit_date == D].iterrows()]
    else: R['shadow_today'], R['shadow_settled'] = [], []
    rv = os.path.join(LIVE, 'review_latest.md'); R['review'] = open(rv, encoding='utf-8').read() if os.path.exists(rv) else ''
    # 1분봉 · 데이터 · 로그
    mp = os.path.join(LIVE, 'minute', f'{ymd}.pkl')
    if os.path.exists(mp): m = pd.read_pickle(mp); R['minute'] = dict(minutes=int(m.ts.nunique()), codes=int(m.code.nunique()), rows=len(m))
    else: R['minute'] = dict(minutes=0, codes=0, rows=0)
    ip = os.path.join(SIM, 'live_update_issues.csv'); R['data_issues'] = len(pd.read_csv(ip)) if os.path.exists(ip) else 0
    log = [l.rstrip() for l in open(os.path.join(LIVE, 'live.log'), encoding='utf-8', errors='replace') if l.startswith(D)]
    R['log_err'] = [l[11:160] for l in log if re.search(r'오류|실패|Traceback|⚠', l)]
    R['steps'] = {'시가 매도': any('시가 매도' in l or 'v5 보유 없음' in l for l in log), '15:10 스냅숏': any('스냅숏' in l for l in log),
                  '15:20 주문 단계': any(re.search(r'계좌 .* 시장필터', l) for l in log), '장 마감 처리': any('모의투자 일일 보고' in l for l in log),
                  '1분봉 수집': R['minute']['minutes'] > 0}
    # 개선·수정 = 그날 커밋 (daily: 제외)
    g = sh(GIT, 'log', f'--since={D} 00:00', f'--until={D} 23:59', '--pretty=%h\t%s')
    cm = [l.split('\t', 1) for l in g.stdout.splitlines() if '\t' in l and not l.split('\t', 1)[1].startswith('daily:')]
    R['fixes'] = [[h, s] for h, s in cm if re.search(r'수정|버그|오류|fix|정정|폐기', s, re.I)]
    R['improves'] = [[h, s] for h, s in cm if [h, s] not in R['fixes']]
    # 결정 품질 (의사결정 책: 결과가 아닌 과정으로 평가) — 손익과 분리
    q = []
    lsig = json.load(open(os.path.join(LIVE, f'signal_{D}_live.json'), encoding='utf-8')) if os.path.exists(os.path.join(LIVE, f'signal_{D}_live.json')) else None
    buys = {(o[2], str(o[3])) for o in R['orders'] if o[1] == 'buy'}
    if lsig is not None:
        want = {('v5', x['code']) for x in lsig.get('v5_buy', [])} | {('vcp', x['code']) for x in lsig.get('vcp_buy', [])}
        miss = [c for s, c in want if (s, c) not in buys]; extra = [c for s, c in buys if (s, c) not in want]
        q.append(['15:10 신호 = 실제 매수 주문', not miss and not extra, f'신호 {len(want)} · 주문 {len(buys)}' + (f' · 누락 {miss}' if miss else '') + (f' · 신호 밖 {extra}' if extra else '')])
    else: q.append(['15:10 신호 = 실제 매수 주문', None, '15:10 판단 기록 없음'])
    sells = [o for o in R['orders'] if o[1] == 'sell' and o[2] == 'v5']
    q.append(['v5 시가 매도 10:00 전 완료', all(o[0] < '10:00' for o in sells) if sells else None, f'{len(sells)}건' if sells else '매도 대상 없음'])
    prev_miss = [o for o in R['orders'] if o[1] == 'buy' and o[0] < '15:00']
    q.append(['놓친 종가 매수를 다음 날 따라 사지 않음', not prev_miss, '장중 매수 0건' if not prev_miss else f'장중 매수 {len(prev_miss)}건'])
    sfv = [float(m.group(1)) for _, msg in R['shortfall'] for m in [re.search(r'([+-]?\d+\.\d+)%', msg)] if m]
    q.append(['체결 오차 편도 ≤ 0.2%', all(abs(x) <= 0.2 for x in sfv) if sfv else None, f'평균 {np.mean(sfv):+.3f}%' if sfv else '체결 없음'])
    q.append(['중단선·필터 규칙 준수', not (R['halt'] and buys), '중단 중 매수 없음' if not (R['halt'] and buys) else '중단 중 매수 발생'])
    R['quality'] = q
    # 부족한 점 (자동)
    gaps = [f'결정 품질 위반: {n} ({d})' for n, ok, d in q if ok is False]
    for k, ok in R['steps'].items():
        if not ok: gaps.append(f'{k} 기록 없음')
    if R['minute']['minutes'] and R['minute']['minutes'] < 380: gaps.append(f"1분봉 {R['minute']['minutes']}분만 수집 (정상 약 395분)")
    for c, msg in R['shortfall']:
        mm = re.search(r'([+-]?\d+\.\d+)%', msg)
        if mm and abs(float(mm.group(1))) > 0.2: gaps.append(f'{c} 체결 오차 {mm.group(1)}% (기준 0.2% 초과)')
    if R['data_issues']: gaps.append(f"데이터 갱신 문제 {R['data_issues']}건 (수정주가 재수신 포함, 확인 필요)")
    gaps += [f'로그: {e}' for e in R['log_err'][:5]]
    if R['halt']: gaps.append('중단선 상태 (고점 대비 −15%) — 신규 매수 중단 중')
    if not R['filters'].get('v5_KOSPI') and not R['filters'].get('vcp_stage_KOSPI'): gaps.append('시장 필터 꺼짐 → 실제 주문 0 (규칙상 정상, 모의투자 표본이 쌓이지 않음)')
    R['gaps_auto'] = gaps
    notes = json.load(open(NOTES, encoding='utf-8')) if os.path.exists(NOTES) else {}
    R['notes'] = notes.get(D, {})
    return R

def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    day = dt.date.fromisoformat(a[0]) if a else dt.date.today()
    rec = collect(day)
    H = json.load(open(HIST, encoding='utf-8')) if os.path.exists(HIST) else []
    H = [h for h in H if h['date'] != rec['date']] + [rec]; H.sort(key=lambda h: h['date'])
    json.dump(H, open(HIST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    dp = os.path.join(ROOT, 'dash_src', 'data10.json'); J = json.load(open(dp, encoding='utf-8')); J['daily'] = H
    json.dump(J, open(dp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), default=str)
    b = sh(NODE, os.path.join(ROOT, 'tools', 'dash_build.mjs')); print(b.stdout.strip()[-200:], b.stderr.strip()[-300:])
    if b.returncode != 0: raise SystemExit('빌드 실패')
    if '--no-push' in sys.argv: print('빌드만 (푸시 안 함)'); return
    sh(GIT, 'add', 'docs/index.html', 'docs/data10.json')
    if not sh(GIT, 'diff', '--cached', '--quiet').returncode: print('변경 없음'); return
    c = sh(GIT, 'commit', '-q', '-m', f'daily: 모의투자 일지 {rec["date"]} (대시보드 자동 반영)\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>')
    p = sh(GIT, 'push', '-q', 'origin', 'HEAD'); print('commit', c.returncode, 'push', p.returncode, p.stderr.strip()[-200:])

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
