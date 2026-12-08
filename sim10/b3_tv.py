"""B4 수정: 추세형 가치(종합 점수 재순위) 다시 계산"""
src = open('b3_new.py', encoding='utf-8').read()
head = src.split('# ---------- B1 클레나우 ----------')[0]
b4 = src.split('# ---------- B4 가치 ----------')[1].split('for unm, un in')[0]
exec(head); QREB = rebal_days('M', months=(2, 5, 8, 11)); exec(b4)
OUT = 'b3_tv.pkl'
for unm, un in (('코스피200', KSU), ('코스피+코스닥', ALLU)):
    up = un & PROF
    for reb_nm, reb in (('연 1회(4월말)', AREB), ('분기', QREB)):
        V = prk(vc(up), up)
        for top in (0.9, 0.8):
            tv = up & (V >= top)
            rec('B4b', f'추세형 가치(수정) {unm} 가치 상위{int((1-top)*100)}% → 6개월 모멘텀 25종목 {reb_nm}', port_sim(topk_weights(MOM6, tv, reb, 25), reb))
pd.to_pickle(pd.DataFrame(RES), OUT); print('done')
