"""[로고 목록 등록] 로고 후보 목록에서 고른 번호를 로고 목록(_logo_templates/bank.json)에 추가한다.
"""
import os, sys, json
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
A = os.path.join(BASE, '작업기록', '_analysis')
bank_p = os.path.join(BASE, '작업기록', '_logo_templates', 'bank.json')
meta = json.load(open(os.path.join(os.environ.get('LOGO_OUT', A), 'logo_cands.json'), encoding='utf-8'))
bank = json.load(open(bank_p, encoding='utf-8')) if os.path.exists(bank_p) else []
have = {b['dhash'] for b in bank}
n = 0
for i in sys.argv[1].split(','):
    m = meta[i.strip()]
    if m['dhash'] not in have:
        bank.append({'dhash': m['dhash'], 'size': m['size']}); have.add(m['dhash']); n += 1
json.dump(bank, open(bank_p, 'w', encoding='utf-8'), indent=0)
print('added', n, 'bank size', len(bank))
