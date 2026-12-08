"""[재현 도구] 파일 1개를 실제와 같은 순서(처리 → 검증 → 수정·재처리)로 돌려 결과와 남은 지적을 보여 준다(결과 폴더는 건드리지 않음).
"""
import os, sys, tempfile, zipfile, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_project as R, processors as P, engine as E, perfile as PF, verify_file as VF
proj, rel = sys.argv[1], sys.argv[2]
st = R.load_state(proj)
src = os.path.join(R.ORIG, proj, rel)
if os.path.splitext(rel)[1].lower() in ('.doc', '.xls', '.ppt', '.rtf'):
    src = R._conv_cache_path(proj, rel)
td = tempfile.mkdtemp(); se = os.path.splitext(src)[1].lower(); dst = os.path.join(td, 'out' + se)
rep = E.ReplMap(st['map'], E.DEFAULT_REGEXES)
if se in VF.OFFICE:
    P.process_office(src, dst, rep, image_masker=R._office_masker(st))
    rp_ = lambda r, f: P.process_office(src, dst, r, image_masker=R._office_masker(st), force_mask=f)
elif se == '.pdf':
    P.process_pdf(src, dst, rep); rp_ = lambda r, f: P.process_pdf(src, dst, r)
else:
    import ocr_mask as OM
    OM.mask_image_file(src, dst, R._img_surfaces(st['map'])); rp_ = lambda r, f: OM.mask_image_file(src, dst, R._img_surfaces(st['map']))
SM = {'map': dict(st['map'])}
ok, v, t = PF.verify_and_fix(dst, SM, rp_, PF.Policy(), se, log=print, orig=src)
print('ok', ok, 'tries', t)
for x in VF.NOISE[:20]:
    print('small-text noise (hi-res clean):', x[1:])
for k in ('text', 'visual', 'media', 'orig', 'errors'):
    for x in v.get(k, [])[:8]:
        print(k, str(x)[:250])
# 남은 글자가 결과 파일 어디(XML 부분)에 있는지
if se in VF.OFFICE and len(sys.argv) > 3:
    needle = sys.argv[3]
    with zipfile.ZipFile(dst) as z:
        for n in z.namelist():
            try:
                d = z.read(n).decode('utf-8')
            except Exception:
                continue
            i = d.find(needle)
            if i >= 0:
                print('FOUND in', n, repr(d[max(0, i - 120):i + 60]))
print('out', dst)
