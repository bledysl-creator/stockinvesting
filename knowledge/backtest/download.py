import FinanceDataReader as fdr, pandas as pd, os, time, random, sys
import os; out=os.path.join(os.path.dirname(os.path.abspath(__file__)),'data')
L=fdr.StockListing('KRX')
L=L[L['Code'].str.endswith('0') & L['Market'].isin(['KOSPI','KOSDAQ'])]
L=L[~L['Name'].str.contains('스팩|리츠|ETN|우$|우B$|홀딩스우')]
L=L.sort_values('Marcap',ascending=False)
kospi=L[L.Market=='KOSPI'].head(250); kosdaq=L[L.Market=='KOSDAQ'].head(250)
rest=L[~L.Code.isin(set(kospi.Code)|set(kosdaq.Code))]
random.seed(7); rnd=rest.sample(250,random_state=7)
U=pd.concat([kospi,kosdaq,rnd])[['Code','Name','Market','Marcap']]
U.to_csv(out+'/../universe.csv',index=False,encoding='utf-8-sig')
for idx in ['KS11','KQ11']:
    fdr.DataReader(idx,'2013-01-01').to_csv(f'{out}/{idx}.csv')
ok=0
for c in U.Code:
    f=f'{out}/{c}.csv'
    if os.path.exists(f): ok+=1; continue
    for k in range(3):
        try:
            d=fdr.DataReader(c,'2013-01-01'); d.to_csv(f); ok+=1; break
        except Exception as e:
            time.sleep(1)
print('done',ok,len(U))
