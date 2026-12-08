"""[치환표 점검] 과잉 치환 위험 키(짧은 영문·숫자만·두 글자 한글·이름 모양이 아닌 사람 키)를 찾고 --fix면 뺀다.
"""
import os, sys, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_project as R, detect as D
proj = sys.argv[1]
st = R.load_state(proj)
mp = st['map']
known = {x.lower() for rep, al in D.KNOWN_ORG_GROUPS for x in [rep] + al} | {s.lower() for s in D.KNOWN_SITES}
risky = []
for k, v in mp.items():
    v = str(v)
    kn = k.strip()
    why = None
    if re.fullmatch(r'[A-Za-z]{1,4}', kn) and kn.lower() not in known:
        why = 'short-ascii'
    elif re.fullmatch(r'\d{1,8}', kn):
        why = 'digits'
    elif re.fullmatch(r'[가-힣]{2}', kn) and kn.lower() not in known and not v.startswith('담당자'):
        why = 'hangul2'
    elif v.startswith('담당자') and re.fullmatch(r'[가-힣]{3}', kn) and not D.is_name(kn):
        why = 'not-name'
    elif v.startswith('사용자') and re.fullmatch(r'[A-Za-z]{1,8}', kn):
        why = 'account-word'
    elif v.startswith('회사') and kn in D._CORP_STOP:
        why = 'corp-stop'
    if why:
        risky.append((why, k, v))
for r in risky:
    print(*r)
print('risky', len(risky), 'of', len(mp))
if '--fix' in sys.argv and risky:
    for _, k, _ in risky:
        mp.pop(k, None)
    st['map'] = mp
    R.save_state(proj, st)
    print('removed', len(risky))
