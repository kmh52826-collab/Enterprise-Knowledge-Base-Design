"""[그림 비교] 원본과 결과 그림이 바이트까지 같은지(가림 없음) 다른지(가림 있음) 집계한다.
"""
import os, sys, hashlib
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
IMG={'.png','.jpg','.jpeg','.bmp','.gif','.tif','.tiff'}

def h(p):
    try:
        with open(p,'rb') as f: return hashlib.md5(f.read()).hexdigest()
    except OSError: return None

same=0; diff=0; only_out=0; miss=0; pairs=0
# 결과 이미지 기준으로, 원본에서 같은 상대경로(단 치환으로 이름 바뀌었을 수 있음) 매칭 시도
orig_by_name={}
for d,_,fs in os.walk(origroot):
    for f in fs:
        if os.path.splitext(f)[1].lower() in IMG:
            orig_by_name.setdefault(f, []).append(os.path.join(d,f))

for d,_,fs in os.walk(outroot):
    for f in fs:
        if os.path.splitext(f)[1].lower() not in IMG: continue
        pairs+=1
        op=orig_by_name.get(f)
        if not op:
            only_out+=1; continue
        oh=h(op[0]); rh=h(os.path.join(d,f))
        if oh==rh: same+=1
        else: diff+=1
print(f'result_images={pairs} masked(diff)={diff} identical(unmasked)={same} name_changed_or_new={only_out}')
