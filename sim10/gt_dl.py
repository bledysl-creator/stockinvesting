"""구글 트렌드 (한국, 일별) — 회사명 + 기술·테마 키워드 → gt_daily.pkl (이어받기 가능)
일별 값은 약 8개월 이하 구간에서만 나오므로 240일 창을 120일씩 겹쳐 받는다.
창마다 0~100 상대값이라 이어 붙이지 않고, 분석에서는 창 안에서 '평소 대비 배수'(직전 8주 중앙값 대비)만 계산한다."""
import os, time, json, random
import pandas as pd

THEMES = {  # 기술·테마 키워드 → 관련 종목 (가격 자료에 있는 이름만 분석에 사용)
    'HBM': ['SK하이닉스', '한미반도체', '삼성전자'],
    '2차전지': ['에코프로', '에코프로비엠', '포스코퓨처엠', 'LG에너지솔루션', '엘앤에프', '삼성SDI'],
    '초전도체': ['신성델타테크', '서남', '덕성'],
    '원전': ['두산에너빌리티', '한전기술', '우리기술', '비에이치아이'],
    '방산': ['한화에어로스페이스', 'LIG디펜스앤에어로스페이스', '현대로템', '한국항공우주'],
    '조선': ['HD한국조선해양', '한화오션', '삼성중공업', 'HD현대중공업'],
    '로봇': ['레인보우로보틱스', '두산로보틱스', '로보티즈'],
    '비만치료제': ['한미약품', '펩트론'],
    '챗GPT': ['솔트룩스', '코난테크놀로지', '셀바스AI'],
    '유리기판': ['SKC', '필옵틱스'],
    '변압기': ['HD현대일렉트릭', 'LS ELECTRIC', '효성중공업'],
    '엔비디아': ['SK하이닉스', '한미반도체'],
    '메타버스': ['자이언트스텝', '맥스트', '위지윅스튜디오'],
    '리튬': ['POSCO홀딩스', '금양'],
    '코로나 진단키트': ['씨젠'],
}
RENAME = {'NC': '엔씨소프트'}           # 너무 짧은 이름 → 검색어 교체
DROP = {'SK', 'LG', 'KT'}               # 일반 단어와 겹쳐 제외

def windows():
    st = pd.Timestamp('2016-09-01'); end = pd.Timestamp('2026-12-06'); out = []
    while st < end:
        e = min(st + pd.Timedelta(days=259), end); out.append((st, e)); st += pd.Timedelta(days=200)
    return out

def keywords():
    comp = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt_companies.json'), encoding='utf-8'))
    return list(THEMES) + [RENAME.get(c, c) for c in comp[:55] if c not in DROP]

if __name__ == '__main__':
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    from pytrends.request import TrendReq
    OUT = 'gt_daily.pkl'; done = pd.read_pickle(OUT) if os.path.exists(OUT) else {}
    p = TrendReq(hl='ko-KR', tz=-540, timeout=(10, 30))
    W = windows(); fails = 0
    for kw in keywords():
        for (a, b) in W:
            key = (kw, a.strftime('%Y-%m-%d'))
            if key in done: continue
            for att in range(5):
                try:
                    p.build_payload([kw], geo='KR', timeframe=f'{a:%Y-%m-%d} {b:%Y-%m-%d}')
                    d = p.interest_over_time()
                    done[key] = d[kw] if len(d) else pd.Series(dtype=float); fails = 0; break
                except Exception as e:
                    fails += 1; w = 60 * (att + 1); print('wait', kw, key[1], type(e).__name__, w, flush=True); time.sleep(w)
            time.sleep(4 + random.random() * 3)
        pd.to_pickle(done, OUT); print('kw', kw, sum(1 for k in done if k[0] == kw), flush=True)
        if fails >= 15: print('stop: too many failures', flush=True); break
    pd.to_pickle(done, OUT); print('done', len(done), flush=True)
