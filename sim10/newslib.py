"""뉴스·공시 → 날짜×종목 사건 배열 + 사건 연구 도구
- 공시(DART 웹 검색, dart_events.pkl): 시각이 없으므로 공시일(비거래일이면 다음 거래일) = t_e,
  매매는 t_e + 1 거래일 시가 진입(kind='open', 주문 행 = t_e + 1) → 장 마감 후 공시도 미래 정보가 아니다.
- 영문 뉴스(구글 뉴스 RSS, news_en.pkl): 게시 시각(GMT) → 한국 시각, 15:20 이전이면 그날, 이후면 다음 거래일을 t_e로.
- 초과 수익 = 종목 수익 − 같은 시장 지수 수익."""
import re
from finlib import *

KIDX = np.where(ISKQ[None, :], kq[:, None], kc[:, None])            # 종목별 시장 지수
_n = lambda s: re.sub(r'\s|\(주\)|㈜|주식회사', '', str(s)).upper()
NAME2J = {}
for j, c in enumerate(CODES): NAME2J.setdefault(_n(engine10.NAMES.get(c, '')), j)

# 보고서명 → 사건 유형
ETYPE = [
 ('공급계약', r'단일판매|공급계약'), ('자사주 매입', r'자기주식취득결정|자기주식취득신탁계약체결'), ('자사주 소각', r'주식소각'),
 ('무상증자', r'무상증자'), ('유상증자', r'유상증자'), ('배당', r'현금ㆍ현물배당|현금·현물배당|현금배당'),
 ('전환사채', r'전환사채'), ('신주인수권부사채', r'신주인수권부사채'), ('교환사채', r'교환사채'), ('횡령·배임', r'횡령|배임'),
 ('손익구조 변경', r'손익구조'), ('잠정 실적', r'영업\(잠정\)실적|잠정\)실적'), ('시설투자', r'신규시설투자'),
 ('타법인 지분 취득', r'타법인주식및출자증권취득'), ('자사주 처분', r'자기주식처분'), ('최대주주 변경', r'최대주주변경'),
 ('감자', r'감자결정'), ('소송', r'소송등의제기'), ('조회공시 요구', r'조회공시요구'), ('풍문 해명', r'풍문또는보도'),
 ('밸류업 계획', r'기업가치제고'), ('특허', r'특허권'), ('자사주 신탁 해지', r'신탁계약해지'), ('주식분할', r'주식분할'),
 ('합병', r'회사합병'), ('분할', r'회사분할'), ('영업양수', r'영업양수'), ('공개매수', r'공개매수'), ('불성실공시', r'불성실공시')]

def load_events():
    D = {}
    for f in ('dart_events.pkl', 'dart_events2.pkl', 'dart_events3.pkl'):
        fp = os.path.join(engine10.HERE, f)
        if os.path.exists(fp): D.update(pd.read_pickle(fp))
    df = pd.concat([v.assign(q=k[0]) for k, v in D.items() if len(v)], ignore_index=True)
    df = df[~df.title.str.contains(r'정정|첨부|추가|철회|연장|자회사|종속회사')]   # 원 공시만, 자회사 공시 제외
    df = df.drop_duplicates('rcp')
    df['etype'] = None
    for nm, pat in ETYPE:
        m = df.etype.isna() & df.title.str.replace(' ', '').str.contains(pat)
        df.loc[m, 'etype'] = nm
    df = df.dropna(subset=['etype'])
    df['j'] = df.name.map(lambda s: NAME2J.get(_n(s), -1))
    df = df[df.j >= 0].copy()
    d = pd.to_datetime(df.date, format='%Y.%m.%d')
    df['te'] = np.searchsorted(DATES.values, d.values.astype('datetime64[ns]'))    # 공시일 또는 다음 거래일
    df = df[(df.te < T - 1) & (df.te > 60)]
    df['inU'] = UNIV[df.te, df.j]
    return df.reset_index(drop=True)

def mask_of(ev, lag=1):
    """주문 마스크 (행 = t_e + lag, kind='open'이면 그날 시가 진입)"""
    m = np.zeros((T, N), bool); t = ev.te.to_numpy() + lag; ok = t < T
    m[t[ok], ev.j.to_numpy()[ok]] = True; return m

def recent(ev, days):
    """최근 days 거래일 안에 사건이 있었음 (그날 종가 기준으로 알 수 있는 정보: t_e 당일부터는 장 마감 후 공시일 수 있으므로 t_e+1부터)"""
    m = np.zeros((T, N), float); t = ev.te.to_numpy() + 1; ok = t < T
    np.add.at(m, (t[ok], ev.j.to_numpy()[ok]), 1)
    return pd.DataFrame(m).rolling(days, min_periods=1).sum().to_numpy() > 0

# ---------- 사건 연구 ----------
def _ar(t0, t1, j):
    """t0 시가 → t1 종가 초과 수익 (지수는 t0-1 종가 → t1 종가)"""
    r = Cl[t1, j] / O[t0, j] - 1; ri = KIDX[t1, j] / KIDX[t0 - 1, j] - 1
    return r - ri

def event_study(ev, H=(1, 5, 20, 60)):
    te = ev.te.to_numpy(); j = ev.j.to_numpy(); out = {}
    # 반응(거래 불가): t_e-1 종가 → t_e 종가
    out['반응 0일'] = (Cl[te, j] / Cl[te - 1, j] - 1) - (KIDX[te, j] / KIDX[te - 1, j] - 1)
    out['사전 20일'] = (Cl[te - 1, j] / Cl[te - 21, j] - 1) - (KIDX[te - 1, j] / KIDX[te - 21, j] - 1)
    for h in H:
        t0 = te + 1; t1 = np.minimum(te + h, T - 1)
        v = _ar(np.minimum(t0, T - 1), t1, j); v[te + h > T - 1] = np.nan; out[f'+{h}일'] = v
    df = pd.DataFrame(out)
    bad = BAD[np.minimum(te + 1, T - 1), j] | ~np.isfinite(df['+1일'])
    df = df[~bad]
    return df.clip(-1, 3)

def summarize(ev, label=''):
    ev = ev.reset_index(drop=True)
    es = event_study(ev); IS_END = int(np.searchsorted(DATES, engine10.SPLIT))
    isv = ev.loc[es.index, 'te'].to_numpy() < IS_END; rows = []
    for part, m in (('전체', np.ones(len(es), bool)), ('앞', isv), ('뒤', ~isv)):
        e = es[m]
        if len(e) < 10: continue
        d = {'구분': part, 'n': len(e)}
        for c in es.columns:
            v = e[c].dropna(); d[c] = round(v.mean() * 100, 2);
            if c.startswith('+'): d[c + ' 승률'] = round((v > 0).mean() * 100, 0); d[c + ' t'] = round(v.mean() / (v.std() / np.sqrt(len(v)) + 1e-12), 1)
        rows.append(d)
    return pd.DataFrame(rows).assign(유형=label)
