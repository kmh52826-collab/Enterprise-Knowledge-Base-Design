"""[누락 대조] 원본 상대 경로를 치환표로 바꿔 결과와 정확히 맞춰 보고, 결과에 없는 원본을 사유별로 분류한다.
"""
import os, sys, json
BASE=os.environ.get('DEID_BASE', r'C:\deid_workspace')

def _res_root(proj):
    r"""결과 폴더: 끝난 프로젝트는 3.완료, 진행 중은 2.작업중."""
    for d in ('3.완료', '2.작업중'):
        p_ = os.path.join(BASE, d, proj)
        if os.path.isdir(p_):
            return p_
    return os.path.join(BASE, '2.작업중', proj)

proj=sys.argv[1]
origroot=os.path.join(BASE,'1.원본',proj)
outroot=_res_root(proj)
mp=json.load(open(os.path.join(BASE,'작업기록',proj,'_repl_map.json'),encoding='utf-8')) if os.path.exists(os.path.join(BASE,'작업기록',proj,'_repl_map.json')) else {}

def deid_path(p):
    for o,r in sorted(mp.items(),key=lambda kv:-len(kv[0])):
        if o and not r.startswith('['):
            p=p.replace(o,r)
    return p

out_rel=set()
for d,_,fs in os.walk(outroot):
    for f in fs:
        out_rel.add(os.path.relpath(os.path.join(d,f),outroot))

# PDF 변환: 원본 스캔 .pdf 는 결과도 .pdf. docx 는 docx. doc->docx 는 확장자 바뀜.
missing=[]
for d,_,fs in os.walk(origroot):
    for f in fs:
        rel=os.path.relpath(os.path.join(d,f),origroot)
        cand=deid_path(rel)
        ext=os.path.splitext(f)[1].lower()
        cands={cand}
        # doc->docx, ppt->pptx, xls->xlsx
        if ext=='.doc': cands.add(cand[:-4]+'.docx')
        if ext=='.ppt': cands.add(cand[:-4]+'.pptx')
        if ext=='.xls': cands.add(cand[:-4]+'.xlsx')
        if any(c in out_rel for c in cands):
            continue
        sz=os.path.getsize(os.path.join(d,f))
        missing.append((rel,ext,sz))

cats={}
for rel,ext,sz in missing:
    if ext in ('.avi','.mp4','.mov','.wmv'): k='video_unprocessed'
    elif ext=='.zip': k='zip_excluded'
    elif ext=='.html': k='html_stub_excluded'
    elif 'old' in rel.lower(): k='old_duplicate_excluded'
    else: k='other'
    cats.setdefault(k,[]).append((rel,round(sz/1024/1024,2)))

print('missing_total',len(missing))
for k,v in cats.items():
    print(f'== {k} ({len(v)}) ==')
    for rel,mb in v: print(f'   {mb}MB  {rel}')
json.dump({k:[r for r,_ in v] for k,v in cats.items()}, open(os.path.join(BASE,'작업기록',proj,'_exclusions.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=1)
