cd C:/stockinvesting/sim10
python -X utf8 f_sim500.py W > f500_W.log 2>&1 &
python -X utf8 f_sim500.py Y5 > f500_Y5.log 2>&1
wait
python -X utf8 f_sim500.py M > f500_M.log 2>&1 &
python -X utf8 f_sim500.py Y3 > f500_Y3.log 2>&1
wait
python -X utf8 f_sim500.py Q > f500_Q.log 2>&1 &
python -X utf8 f_sim500.py Y1 > f500_Y1.log 2>&1
wait
python -X utf8 f_analyze.py > f_analyze.log 2>&1
echo ALLDONE
