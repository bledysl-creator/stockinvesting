"""라운드 1~33: 시장 필터(와인스타인·오닐·엘더·강환국·타프) · 상대강도 · VCP 원전 조건"""
import time; t0 = time.time()
from book2lib import *
rows = []
def rec(rd, book, hyp, sysn, var, r, sp=None):
    d = row(var, r, round=rd, book=book, hyp=hyp, sys=sysn); rows.append(d)
    print(rd, sysn, var[:40], d['cagr'], d['IS'], d['OOS'], d['mdd'], d['n'], flush=True)
SYS = ('v5', 'S1', 'VCP')
for s in SYS:
    sp, K, f = base(s); rec(0, '-', '기준', s, '기준', go(sp, K, f))
# 1~16 시장 필터 교체 · 추가
rd = 0
for nm, m in MK.items():
    if nm.startswith('기존'): continue
    rd += 1
    for s in SYS:
        sp, K, f = base(s); f2 = m & (WEEK if s == 'S1' else True)
        rec(rd, nm.split(':')[0], '시장 필터 교체: ' + nm, s, '교체', go(sp, K, f2))
for nm in ('와인스타인: 탄력지수(200일 상승-하락) > 0', '엘더: 신고가-신저가 5일 합 > 0', '오닐: 분산일 25일 중 5일 미만 / 팔로 스루 재개'):
    rd += 1
    for s in SYS:
        sp, K, f = base(s); rec(rd, nm.split(':')[0], '기존 필터 + ' + nm, s, '추가', go(sp, K, f & MK[nm]))
# 17~23 상대강도 필터 추가
for nm, m in RSF.items():
    if nm == '없음': continue
    rd += 1
    for s in SYS:
        sp, K, f = base(s); sp = dict(sp); sp['order'] = sp['order'] & m
        rec(rd, '미너비니·와인스타인·오닐·강환국', '상대강도 추가: ' + nm, s, '추가', go(sp, K, f))
# 24~33 VCP 원전 조건
VV = {'첫 조정 ≤35% (미너비니 10~35%)': dict(d1max=0.35), '첫 조정 ≤50%': dict(d1max=0.50), '수축마다 직전의 0.6배 이하 (절반 규칙)': dict(half=0.6),
      '200일선 4개월 상승': dict(tc=TT & (MA200 > shift(MA200, 85))), '극저 거래량 하루 (50일 최저)': dict(xdry=True),
      '돌파 거래량 2배': dict(bv=2.0), '돌파 거래량 3배': dict(bv=3.0), '피봇 +5% 넘게 추격 금지': dict(chase=0.05),
      '원전 묶음 (≤35%·절반·4개월·극저·2배·추격금지)': dict(d1max=0.35, half=0.6, tc=TT & (MA200 > shift(MA200, 85)), xdry=True, bv=2.0, chase=0.05),
      '원전 묶음 느슨 (≤50%·0.7배·2배·추격금지)': dict(d1max=0.5, half=0.7, bv=2.0, chase=0.05)}
for nm, kw in VV.items():
    rd += 1; sp, K, f = base('VCP'); sp = dict(sp); sig = vcp(**kw)
    for mk, msk in (('코스피', KSM), ('코스피+코스닥', np.ones(N, bool))):
        sp['order'] = sig & msk[None, :]; rec(rd, '미너비니', 'VCP 원전: ' + nm, 'VCP', mk, go(sp, K, f))
pd.DataFrame(rows).to_pickle('b2_ra.pkl'); print('rounds', rd, 'runs', len(rows), round(time.time() - t0), 's')
