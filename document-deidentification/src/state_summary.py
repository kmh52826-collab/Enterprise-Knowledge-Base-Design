"""[상태 요약] 프로젝트 상태 파일의 처리 결과를 상태·오류별로 센다.
"""
import os, sys, json, collections
BASE=os.environ.get('DEID_BASE', r'C:\deid_workspace')
proj=sys.argv[1]
st=json.load(open(os.path.join(BASE,'작업기록',proj,'_state.json'),encoding='utf-8'))
bystatus=collections.Counter(); bykind=collections.Counter(); errs=[]
img_repl=0; txt_repl=0
for rp,rec in st['files'].items():
    bystatus[rec.get('status')]+=1
    bykind[rec.get('kind')]+=1
    if rec.get('status')=='error': errs.append((rp,rec.get('error')))
    txt_repl+=rec.get('text_repl',0) or 0
print('status:',dict(bystatus))
print('kind:',dict(bykind))
print('total_text_repl:',txt_repl)
print('errors:',len(errs))
for rp,e in errs[:15]: print('  ERR',e,'::',rp)
