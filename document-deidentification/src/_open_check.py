"""[열림 확인] 결과 Office·PDF 파일이 정상적으로 열리는지 검사한다.
"""
import os, sys, zipfile, collections
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')

def _res_root(proj):
    r"""결과 폴더: 끝난 프로젝트는 3.완료, 진행 중은 2.작업중."""
    for d in ('3.완료', '2.작업중'):
        p_ = os.path.join(BASE, d, proj)
        if os.path.isdir(p_):
            return p_
    return os.path.join(BASE, '2.작업중', proj)

root = _res_root(sys.argv[1])
ok = collections.Counter(); bad = []
for r, _, fs in os.walk('\\\\?\\' + root):
    for f in fs:
        p = os.path.join(r, f); e = os.path.splitext(f)[1].lower()
        try:
            if e in ('.docx', '.docm'):
                import docx; docx.Document(p)
            elif e in ('.xlsx', '.xlsm'):
                import openpyxl; openpyxl.load_workbook(p, read_only=True).close()
            elif e in ('.pptx', '.zip'):
                zipfile.ZipFile(p).testzip()
            elif e == '.pdf':
                import pymupdf as fitz; d = fitz.open(p); d.page_count; d.close()
            elif e in ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tif', '.tiff'):
                from PIL import Image; Image.open(p).verify()
            else:
                ok['skip' + e] += 1; continue
            ok[e] += 1
        except Exception as ex:
            bad.append((os.path.relpath(p, '\\\\?\\' + root), str(ex)[:100]))
print('opened', dict(ok), 'bad', len(bad))
for b in bad[:20]:
    print(' BAD', b)
