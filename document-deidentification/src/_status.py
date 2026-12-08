"""[운영 상태] 단계별 프로젝트 수, 처리 중 프로젝트의 진행·오류, 검토 대기를 한 화면에.
"""
import os, sys, json, glob, collections, subprocess, time
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
W = os.path.join(BASE, '작업기록')
s = json.load(open(os.path.join(W, '_orchestrator.json'), encoding='utf-8'))
tgt = json.load(open(os.path.join(W, '_대상목록.json'), encoding='utf-8'))['projects']
c = collections.Counter(v.get('stage') for v in s.values())
c['queued'] = len(tgt) - len(s)
print(time.strftime('%H:%M'), dict(c))
tot_done = 0
for k, v in s.items():
    st = v.get('stage')
    pl = os.path.join(W, k, '_progress.log')
    lines = open(pl, encoding='utf-8').read().splitlines() if os.path.exists(pl) else []
    err = [l for l in lines if ' error ' in l]
    if st in ('processing', 'claimed'):
        n_inv = next((p['files'] for p in tgt if p['project'] == k), 0)
        print('  RUN %-28s %5d/%-5d err %d %s' % (k[:28], len(lines), n_inv, len(err), (err[-1][:110] if err else '')))
    elif st in ('review',):
        print('  REVIEW %s %s' % (k[:40], 'approved-file' if os.path.exists(os.path.join(W, k, '_approved')) else ''))
    elif st in ('attention', 'process_error', 'prep_error', 'copy_failed'):
        print('  !! %s %s %s' % (st, k[:40], {x: v[x] for x in v if x in ('verify_failed', 'unprocessed', 'err')}))
    elif st == 'finished':
        print('  DONE %s %s unp=%s' % (k[:40], v.get('status'), v.get('unprocessed')))
cps = sorted(glob.glob(os.path.join(W, '*', '_checkpoints', '*.png')) + glob.glob(os.path.join(W, '0. *', '*', '_checkpoints', '*.png')),
             key=os.path.getmtime)
seen_p = os.path.join(W, '_cp_seen.txt')
seen = set(open(seen_p, encoding='utf-8').read().splitlines()) if os.path.exists(seen_p) else set()
cps = ['%s|%d' % (p, int(os.path.getmtime(p))) for p in cps]  # 같은 이름으로 다시 만든 비교 이미지도 새 것으로
new = [p for p in cps if p not in seen]
print('  new checkpoint sheets: %d' % len(new))
for p in new[-3:]:
    print('   ', p.split('|')[0])
try:
    g = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,memory.used', '--format=csv,noheader'], capture_output=True, text=True).stdout.strip()
    print('  GPU', g)
except Exception:
    pass
if '--mark' in sys.argv:
    with open(seen_p, 'a', encoding='utf-8') as f:
        for p in new:
            f.write(p + '\n')
