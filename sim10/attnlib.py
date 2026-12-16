"""관심도(위키백과 조회수 · 구글 트렌드) → 날짜×종목 배열 + 앞뒤 관계 분석 도구
- 비정상 관심도 ASVI = log((오늘+1) / (직전 56일 중앙값+1))  (Da·Engelberg·Gao 2011 방식)
- 위키백과: UTC 날짜 D의 조회수는 한국 D+1 09:00에 확정 → 매매는 D+2일 이후 첫 거래일 시가
- 구글 트렌드: 한국 날짜 D → 매매는 D+1일 이후 첫 거래일 시가
- 설명용(매매 아님) 비교: D 당일 · 전날 · 전전날 주가 변화"""
from newslib import *
import gt_dl

def asvi(s, base=56, minbase=0):
    s = s.astype(float); med = s.shift(1).rolling(base, min_periods=base).median()
    a = np.log((s + 1) / (med + 1)); a[med < minbase] = np.nan
    return a

def td_of(dates, lag_days=0):
    """달력 날짜 → (그날 또는 다음 거래일 index, 매매 진입 거래일 index)"""
    d = pd.DatetimeIndex(dates)
    t_same = np.searchsorted(DATES.values, d.values.astype('datetime64[ns]'))
    t_entry = np.searchsorted(DATES.values, (d + pd.Timedelta(days=lag_days)).values.astype('datetime64[ns]'))
    return t_same, t_entry

def to_arrays(series_by_j, lag_days, minbase):
    """종목별 일별 관심도 → ASVI_T (사건일 기준), ENTRY 기준 배열 2개 (T×N)"""
    A_same = np.full((T, N), np.nan); A_entry = np.full((T, N), np.nan)
    for j, s in series_by_j.items():
        a = asvi(s, minbase=minbase).dropna()
        if not len(a): continue
        ts, te = td_of(a.index, lag_days)
        ok = (ts < T) & (te < T)
        # 같은 거래일에 여러 달력일(주말)이 겹치면 최대값
        for arr, t in ((A_same, ts), (A_entry, te)):
            df = pd.DataFrame({'t': t[ok], 'v': a.values[ok]}).groupby('t').v.max()
            arr[df.index.values, j] = df.values
    return A_same, A_entry

# ---------- 위키백과 ----------
def load_wiki(lang='ko', minbase=20):
    W = pd.read_pickle(os.path.join(engine10.HERE, 'wiki_views.pkl')); idx = {c: j for j, c in enumerate(CODES)}
    ser = {idx[c]: v[lang] for c, v in W.items() if lang in v and c in idx}
    return to_arrays(ser, 2, minbase), len(ser)

# ---------- 구글 트렌드 ----------
def gt_series():
    G = pd.read_pickle(os.path.join(engine10.HERE, 'gt_daily.pkl')); out = {}
    for (kw, w0), s in G.items():
        if not len(s): continue
        a = asvi(s).dropna()                      # 창 안에서만 계산 (창마다 척도가 다름)
        out.setdefault(kw, []).append(a)
    # 겹치는 날은 나중 창(더 긴 직전 이력) 값 사용
    return {kw: pd.concat(v).groupby(level=0).last().sort_index() for kw, v in out.items()}

def gt_arrays():
    S = gt_series(); name2j = {}
    for j, c in enumerate(CODES): name2j.setdefault(engine10.NAMES.get(c, ''), j)
    inv = {v: k for k, v in gt_dl.RENAME.items()}
    A_same = np.full((T, N), np.nan); A_entry = np.full((T, N), np.nan)
    for kw, a in S.items():
        j = name2j.get(inv.get(kw, kw))
        if j is None: continue
        ts, te = td_of(a.index, 1); ok = (ts < T) & (te < T)
        for arr, t in ((A_same, ts), (A_entry, te)):
            df = pd.DataFrame({'t': t[ok], 'v': a.values[ok]}).groupby('t').v.max(); arr[df.index.values, j] = df.values
    theme = {kw: S[kw] for kw in gt_dl.THEMES if kw in S}
    return A_same, A_entry, theme

def theme_events(theme, thr):
    """테마 키워드 관심 급증일 → 관련 종목들의 사건표 (te = 진입 거래일 − 1, newslib.mask_of(lag=1)과 맞춤)"""
    name2j = {}
    for j, c in enumerate(CODES): name2j.setdefault(engine10.NAMES.get(c, ''), j)
    rows = []
    for kw, a in theme.items():
        js = [name2j[n] for n in gt_dl.THEMES[kw] if n in name2j]
        sp = a[(a >= thr) & (a.shift(1) < thr)]                    # 급증 첫날만
        ts, te = td_of(sp.index, 1)
        for t0, t1 in zip(ts, te):
            if t1 >= T - 1 or t0 < 30: continue
            for j in js: rows.append((kw, j, t0, t1 - 1))
    return pd.DataFrame(rows, columns=['kw', 'j', 'tday', 'te'])

# ---------- 설명용 사건 연구: 관심 급증일 D 기준 앞뒤 ----------
def spikes(A_same, thr, quiet=10):
    """급증 첫날 (직전 quiet 거래일 동안 thr 미만) → (t, j)"""
    hit = np.nan_to_num(A_same, nan=-9) >= thr
    prev = pd.DataFrame(hit.astype(float)).shift(1).rolling(quiet, min_periods=1).max().to_numpy() > 0
    t, j = np.where(hit & ~prev & UNIV)
    ok = (t > 30) & (t < T - 61)
    return t[ok], j[ok]

def lead_lag(t, j, A_entry_t=None):
    """D-2, D-1, D 당일 초과 수익(종가 기준, 설명용) + 진입 후 +1·+5·+20일 (진입일 시가 기준)"""
    r = lambda a, b: (Cl[b, j] / Cl[a, j] - 1) - (KIDX[b, j] / KIDX[a, j] - 1)
    out = {'전전날': r(t - 3, t - 2), '전날': r(t - 2, t - 1), '당일': r(t - 1, t), '사전 5일': r(t - 6, t - 1)}
    te = np.minimum(t + 1 if A_entry_t is None else A_entry_t, T - 1)
    for h in (1, 5, 20):
        t1 = np.minimum(te + h - 1, T - 1)
        out[f'+{h}일'] = (Cl[t1, j] / O[te, j] - 1) - (KIDX[t1, j] / KIDX[te - 1, j] - 1)
    out['거래량 배수(당일)'] = vx[t, j]
    df = pd.DataFrame(out); df['t'] = t; df['j'] = j
    return df[np.isfinite(df['당일']) & np.isfinite(df['+1일'])].clip(-1, 3)
