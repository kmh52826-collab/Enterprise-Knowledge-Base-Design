"""[최근 처리] 최근 N분 동안 프로젝트별 완료·오류 수와 오류 줄.
"""
import os, sys, glob, datetime
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
mins = int(sys.argv[1]) if len(sys.argv) > 1 else 30
now = datetime.datetime.now()
start = now - datetime.timedelta(minutes=mins)


def in_window(t):
    try:
        hh, mm, ss = int(t[0:2]), int(t[3:5]), int(t[6:8])
    except ValueError:
        return None
    for day in (now.date(), now.date() - datetime.timedelta(days=1)):
        dt = datetime.datetime.combine(day, datetime.time(hh, mm, ss))
        if start <= dt <= now + datetime.timedelta(seconds=5):
            return True
    return False


tot_d = tot_e = 0
errs = []
for p in glob.glob(os.path.join(BASE, '작업기록', '*', '_progress.log')):
    if os.path.getmtime(p) < start.timestamp():
        continue
    proj = os.path.basename(os.path.dirname(p))
    lines = open(p, encoding='utf-8', errors='ignore').read().splitlines()[-5000:]
    sel = []
    for ln in reversed(lines):
        w = in_window(ln[:8])
        if w is None:
            continue
        if not w:
            break
        sel.append(ln)
    sel.reverse()
    d = e = 0
    done_after = set()
    for ln in reversed(sel):
        if ' done ' in ln[:14]:
            done_after.add(ln[14:].split(' tries=')[0].strip())
        elif ' error ' in ln[:15]:
            rel = ln[15:].split(' tries=')[0].strip()
            e += 1
            errs.append(proj[:4] + ' ' + ln[9:240] + ('  (이후 완료)' if rel in done_after else ''))
    d = sum(1 for ln in sel if ' done ' in ln[:14])
    if d or e:
        print('%-40s done %4d  err %3d' % (proj[:40], d, e))
    tot_d += d; tot_e += e
print('TOTAL last %d min: done %d err %d' % (mins, tot_d, tot_e))
for x in errs[-30:]:
    print('  ', x)
