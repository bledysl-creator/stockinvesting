import sys, re, glob
sys.stdout.reconfigure(encoding='utf-8')
f = glob.glob(sys.argv[1])[0]; pats = sys.argv[2].split('|'); w = int(sys.argv[3]) if len(sys.argv) > 3 else 500; mx = int(sys.argv[4]) if len(sys.argv) > 4 else 4
t = open(f, encoding='utf-8').read(); t = re.sub(r'\s+', ' ', t)
for p in pats:
    ms = [m.start() for m in re.finditer(p, t, re.I)]
    print(f'### {p} ({len(ms)}건)')
    last = -10**9; k = 0
    for s in ms:
        if s - last < w * 2: continue
        print('…' + t[max(0, s - w // 3): s + w] + '…\n'); last = s; k += 1
        if k >= mx: break
