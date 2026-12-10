"""그림자 장부 비교: v5(메인) vs v5e(시장 필터 20일선만) — 월·분기 단위 (사전 등록 fresh/F6_PREREG_V5E.md)
live/shadow.csv 를 읽어
  live/review_latest.md         매일 갱신 (이번 달·이번 분기 진행 중 + 누적)
  live/review_YYYY-MM.md        끝난 달 (한 번만 생성)
  live/review_YYYY-Qn.md        끝난 분기 (한 번만 생성)
주문과 무관한 기록 전용. 판정 규칙은 사전 등록 문서를 따른다 (월간은 참고용, 판정은 분기 2개 이상)."""
import os, sys, json, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); LIVE = os.path.join(HERE, 'live')
SHADOW = os.path.join(LIVE, 'shadow.csv'); BASE = os.path.join(LIVE, 'v5e_baseline.json')
K = 3

def load():
    if not os.path.exists(SHADOW): return pd.DataFrame()
    df = pd.read_csv(SHADOW, dtype={'code': str, 'date': str}, encoding='utf-8-sig'); df['d'] = pd.to_datetime(df.date)
    return df

def stats(df, model, d0, d1):
    x = df[(df.model == model) & (df.d >= d0) & (df.d < d1)]
    days = x.date.nunique(); tr = x[x.code.fillna('') != '']; done = tr[tr.ret_net.notna()]
    # 슬리브 수익: 신호일마다 3칸 중 채운 칸만 투자 (빈 칸은 현금) → 하루 수익 = 합계 / 3
    daily = done.groupby('date').ret_net.sum() / K
    curve = (1 + daily).cumprod(); mdd = float((curve / curve.cummax() - 1).min()) if len(curve) else 0.0
    return dict(days=days, sig_days=int(tr.date.nunique()), trades=len(tr), settled=len(done),
                avg=float(done.ret_net.mean()) if len(done) else np.nan, avg_g=float(done.ret_gross.mean()) if len(done) else np.nan,
                win=float((done.ret_net > 0).mean()) if len(done) else np.nan, cum=float(curve.iloc[-1] - 1) if len(curve) else 0.0, mdd=mdd)

def extra(df, d0, d1):
    """v5e 에만 있는 거래 (같은 날 v5 에 없는 종목) — 완화가 추가한 거래"""
    a = df[(df.d >= d0) & (df.d < d1) & (df.code.fillna('') != '')]
    v5 = set(zip(a[a.model == 'v5'].date, a[a.model == 'v5'].code))
    e = a[(a.model == 'v5e').to_numpy() & np.array([(d, c) not in v5 for d, c in zip(a.date, a.code)], dtype=bool)]; done = e[e.ret_net.notna()]
    return dict(n=len(e), settled=len(done), avg=float(done.ret_net.mean()) if len(done) else np.nan,
                win=float((done.ret_net > 0).mean()) if len(done) else np.nan, sum=float(done.ret_net.sum()) if len(done) else 0.0)

wr = lambda v: '-' if v is None or (isinstance(v, float) and np.isnan(v)) else f'{v * 100:.0f}%'
pct = lambda v, d=2: '-' if v is None or (isinstance(v, float) and np.isnan(v)) else f'{v * 100:+.{d}f}%'

def section(df, title, d0, d1):
    a, b, e = stats(df, 'v5', d0, d1), stats(df, 'v5e', d0, d1), extra(df, d0, d1)
    L = [f'## {title} ({d0:%Y-%m-%d} ~ {(d1 - pd.Timedelta(days=1)):%Y-%m-%d})', '',
         '| 항목 | v5 (메인 · 20일선+60일선) | v5e (20일선만) |', '|---|---|---|',
         f"| 기록한 거래일 | {a['days']} | {b['days']} |", f"| 신호가 나온 날 | {a['sig_days']} | {b['sig_days']} |",
         f"| 거래 수 (청산 완료) | {a['trades']} ({a['settled']}) | {b['trades']} ({b['settled']}) |",
         f"| 거래당 평균 (비용 전) | {pct(a['avg_g'])} | {pct(b['avg_g'])} |", f"| 거래당 평균 (비용 후) | {pct(a['avg'])} | {pct(b['avg'])} |",
         f"| 승률 | {wr(a['win'])} | {wr(b['win'])} |", f"| 슬리브 누적 수익 (계좌 70% 기준 아님, 슬리브 자체) | {pct(a['cum'])} | {pct(b['cum'])} |",
         f"| 슬리브 최대 낙폭 | {pct(a['mdd'], 1)} | {pct(b['mdd'], 1)} |", '',
         f"- **v5e 에만 있는 거래 (완화가 추가한 거래)**: {e['n']}건 (청산 {e['settled']}) · 거래당 {pct(e['avg'])} · 승률 {wr(e['win'])} · 합계 {pct(e['sum'])}"]
    if e['settled'] == 0: L.append('- 판단: 추가 거래가 아직 없음 → 두 모델이 같은 결과 (비교 불가)')
    else:
        better = 'v5e' if b['cum'] > a['cum'] else 'v5'
        L.append(f"- 이 기간 슬리브 누적이 더 높은 쪽: **{better}** (참고용 — 판정은 사전 등록 기준, 분기 2개 이상)")
    return L, dict(v5=a, v5e=b, extra=e)

def baseline_lines():
    if not os.path.exists(BASE): return []
    B = json.load(open(BASE, encoding='utf-8'))
    return ['## 참고: 10년 백테스트 기준선 (2017~2026)', '',
            f"- v5 거래당 비용 후 {B['v5_avg']:+.2f}% · v5e 추가 거래 {B['extra_n']}건 · 거래당 {B['extra_avg']:+.2f}% · 승률 {B['extra_win']:.0f}%",
            f"- 분기별 v5e 추가 거래 평균이 플러스였던 분기 비율 {B['q_pos']:.0f}% ({B['q_n']}개 분기 중, 추가 거래가 있던 분기 기준)", '']

def judge_lines(df):
    """사전 등록 판정 (F6): 완료된 분기 ≥ 2 이고 추가 거래 청산 ≥ 20 일 때만"""
    if df.empty: return []
    q = df.d.dt.to_period('Q'); cur = pd.Timestamp(dt.date.today()).to_period('Q'); done_q = sorted(set(q[q < cur]))
    e = extra(df, df.d.min(), pd.Timestamp(cur.start_time)); a = stats(df, 'v5', df.d.min(), pd.Timestamp(cur.start_time)); b = stats(df, 'v5e', df.d.min(), pd.Timestamp(cur.start_time))
    L = ['## 사전 등록 판정 (F6)', '', f'- 완료된 분기 {len(done_q)}개 · v5e 추가 거래 청산 {e["settled"]}건']
    if len(done_q) < 2 or e['settled'] < 20: L.append('- **판정 보류**: 기준(완료 분기 ≥ 2, 추가 거래 ≥ 20건) 미달 → v5 메인 유지'); return L + ['']
    ok = [e['avg'] > 0.002, b['cum'] >= a['cum'] + 0.01, b['mdd'] >= a['mdd'] - 0.03]
    L.append(f"- 추가 거래 비용 후 평균 > +0.20%: {'통과' if ok[0] else '미달'} ({pct(e['avg'])})")
    L.append(f"- v5e 슬리브 누적 ≥ v5 + 1%p: {'통과' if ok[1] else '미달'} ({pct(b['cum'])} vs {pct(a['cum'])})")
    L.append(f"- v5e 낙폭이 v5보다 3%p 넘게 나쁘지 않음: {'통과' if ok[2] else '미달'} ({pct(b['mdd'], 1)} vs {pct(a['mdd'], 1)})")
    L.append('- **결론: v5e 전환 후보 (사람이 최종 결정)**' if all(ok) else '- **결론: v5 메인 유지**')
    return L + ['']

def main():
    df = load()
    if df.empty: print('그림자 기록 없음'); return
    today = pd.Timestamp(dt.date.today()); os.makedirs(LIVE, exist_ok=True); made = []
    # 끝난 달·분기 보고서 (한 번만)
    for per, fmt in (('M', '%Y-%m'), ('Q', None)):
        for p in sorted(set(df.d.dt.to_period(per))):
            if p.end_time.normalize() >= today: continue
            name = p.strftime('%Y-%m') if per == 'M' else f'{p.year}-Q{p.quarter}'
            fn = os.path.join(LIVE, f'review_{name}.md')
            if os.path.exists(fn): continue
            L, _ = section(df, ('월간 ' if per == 'M' else '분기 ') + name, p.start_time.normalize(), (p.end_time + pd.Timedelta(seconds=1)).normalize())
            open(fn, 'w', encoding='utf-8').write('\n'.join([f'# v5 vs v5e 그림자 비교 — {name}', ''] + L + [''] + judge_lines(df) + baseline_lines()) + '\n'); made.append(name)
    # 진행 중 (매일)
    m, q = today.to_period('M'), today.to_period('Q')
    L = [f'# v5 vs v5e 그림자 비교 — {today:%Y-%m-%d} 기준', '', '주문 없는 기록 전용. 매수 = 종가(KRX), 매도 = 다음 거래일 시가(KRX), 왕복 비용 0.33%. 메인 v5도 실제 체결과 별개로 같은 방식으로 기록.', '']
    for title, d0 in ((f'이번 달 {m}', m.start_time), (f'이번 분기 {q}', q.start_time), ('시작 이후 누적', df.d.min())):
        sec, _ = section(df, title, pd.Timestamp(d0).normalize(), today + pd.Timedelta(days=1)); L += sec + ['']
    L += judge_lines(df) + baseline_lines()
    open(os.path.join(LIVE, 'review_latest.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    s = stats(df, 'v5', df.d.min(), today + pd.Timedelta(days=1)); t = stats(df, 'v5e', df.d.min(), today + pd.Timedelta(days=1))
    print(f"review ok · 누적 v5 {s['trades']}건 {pct(s['cum'])} · v5e {t['trades']}건 {pct(t['cum'])}" + (f' · 새 보고서 {made}' if made else ''))

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
