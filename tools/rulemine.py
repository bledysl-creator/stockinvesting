"""책 텍스트에서 주제별로 규칙 문장이 가장 많은 단락을 뽑는다 (재학습용 발췌)"""
import sys, glob, re, os
TH = {
 '종목선정': ['종목', '선정', '고르', '실적', '매출', '영업이익', '주도주', '상대강도', '업종', '조건'],
 '매수': ['매수', '돌파', '거래량', '진입', '사라', '눌림', '신고가', '피벗', '바닥', '지지'],
 '매도손절': ['매도', '손절', '청산', '팔아', '이탈', '손실', '추적', '이익 실현', '익절', '%'],
 '자금관리': ['비중', '자금', '분할', '위험', '포지션', '1%', '2%', '계좌', '종목 수', '집중'],
 '시장판단': ['시장', '지수', '하락장', '상승장', '추세', '이동평균', '200일', '국면', '약세', '강세'],
}
def paras(t):
    t = re.sub(r'\[\[[ps]\d+\]\]', '\n', t)
    ps = [p.strip() for p in re.split(r'\n\s*\n|(?<=[.다요])\s{2,}', t) if 150 < len(p.strip()) < 1500]
    if len(ps) < 50:  # 줄바꿈 없는 텍스트: 600자 창
        s = re.sub(r'\s+', ' ', t); ps = [s[i:i+700] for i in range(0, len(s), 600)]
    return ps
for f in sys.argv[2:]:
    t = open(f, encoding='utf-8', errors='ignore').read(); ps = paras(t)
    print('#####', os.path.basename(f)[:40], len(ps))
    used = set()
    for th, kws in TH.items():
        sc = sorted(((sum(p.count(k) for k in kws) / (len(p) ** 0.5), i) for i, p in enumerate(ps) if i not in used), reverse=True)
        for s, i in sc[:int(sys.argv[1])]:
            used.add(i); print(f'[{th}]', re.sub(r'\s+', ' ', ps[i])[:600])
