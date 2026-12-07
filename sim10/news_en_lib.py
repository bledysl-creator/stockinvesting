"""영문 헤드라인(구글 뉴스 RSS) → 종목·날짜별 관심도(기사 수)·감성 점수
감성: 금융 영어 사전(로이드-맥도널드 계열 핵심 단어) 간이판. 날짜만 있는 기사(07:00 GMT)는 한국 16:00 → 다음 거래일."""
import re
from newslib import *

POS = set('''beat beats surge surges soar soars soaring jump jumps record rally rallies gain gains rise rises rising upgrade upgrades upgraded
strong stronger outperform boost boosts boosted profit profits growth win wins won deal deals contract contracts order orders expand expands
expansion approval approved approves breakthrough buyback dividend raise raises raised bullish optimism optimistic recover recovery rebound
rebounds high highs top tops best exceed exceeds exceeded robust solid upbeat demand partnership launch launches invest investment'''.split())
NEG = set('''miss misses missed fall falls fell plunge plunges plunged drop drops dropped slump slumps tumble tumbles sink sinks loss losses
downgrade downgrades downgraded weak weaker underperform cut cuts warning warns warn lawsuit sue sued probe investigation fine fined
recall recalls delay delays halt halts strike strikes decline declines declining bearish concern concerns fear fears risk risks crisis
slowdown layoff layoffs scandal fraud raid arrest arrested bribery penalty glut oversupply tariff tariffs sanctions low lows worst'''.split())
POS -= {'win', 'wins', 'won', 'top', 'tops', 'best', 'high', 'highs', 'launch', 'launches', 'invest', 'investment', 'demand'}
NEG -= {'low', 'lows', 'risk', 'risks', 'strike', 'strikes'}
TOK = re.compile(r"[a-z]+")

def load_en():
    E = pd.read_pickle(os.path.join(engine10.HERE, 'news_en.pkl')); rows = []
    for c, d in E.items():
        if c not in CODES or not len(d): continue
        j = CODES.index(c)
        t = pd.to_datetime(d.dt, format='%a, %d %b %Y %H:%M:%S %Z', errors='coerce', utc=True).dt.tz_convert('Asia/Seoul').dt.tz_localize(None)
        title = d.title.str.rsplit(' - ', n=1).str[0].str.lower()
        for ts, tt, src in zip(t, title, d.source):
            if pd.isna(ts) or 'stock price' in tt or 'quote' in tt: continue
            w = TOK.findall(tt); p = sum(x in POS for x in w); n = sum(x in NEG for x in w)
            # 그날 15:20 이전이면 그날 종가에 반영 → 다음 거래일 시가 진입 / 이후면 다음 거래일이 t_e
            d0 = ts.normalize() + (pd.Timedelta(days=1) if (ts.hour, ts.minute) >= (15, 20) else pd.Timedelta(0))
            rows.append((c, j, ts, d0, tt, src, p, n))
    df = pd.DataFrame(rows, columns=['code', 'j', 'ts', 'd0', 'title', 'src', 'pos', 'neg']).drop_duplicates(['code', 'title'])
    df['te'] = np.searchsorted(DATES.values, df.d0.values.astype('datetime64[ns]'))
    df = df[(df.te > 60) & (df.te < T - 1)]
    df['s'] = np.sign(df.pos - df.neg)
    return df.reset_index(drop=True)

def daily(df):
    """종목·날짜(t_e) 단위: 기사 수, 순감성"""
    g = df.groupby(['j', 'te']).agg(cnt=('s', 'size'), net=('s', 'sum'), pos=('pos', 'sum'), neg=('neg', 'sum')).reset_index()
    out = []
    for j, x in g.groupby('j'):
        full = pd.DataFrame({'te': np.arange(T)}).merge(x, on='te', how='left').fillna({'cnt': 0, 'net': 0})
        base = full.cnt.shift(1).rolling(60, min_periods=20).mean()
        full['spike'] = full.cnt / (base + 0.5); full['j'] = j
        out.append(full[full.cnt > 0])
    return pd.concat(out, ignore_index=True)
