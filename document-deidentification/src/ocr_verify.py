"""[결과 그림 재검사] 결과 그림을 다시 OCR해 식별 상자가 잡히면 "잔존"으로 기록한다(로고 크기 그림 전부 + 나머지 표본).
"""
import os, sys, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocr_mask as M
from PIL import Image
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')

def _res_root(proj):
    r"""결과 폴더: 끝난 프로젝트는 3.완료, 진행 중은 2.작업중."""
    for d in ('3.완료', '2.작업중'):
        p_ = os.path.join(BASE, d, proj)
        if os.path.isdir(p_):
            return p_
    return os.path.join(BASE, '2.작업중', proj)

proj = sys.argv[1]
outroot = _res_root(proj)
mp_p = os.path.join(BASE, '작업기록', proj, '_repl_map.json')
mp = json.load(open(mp_p, encoding='utf-8')) if os.path.exists(mp_p) else {}
surfaces = [k for k, v in mp.items() if v and not str(v).startswith('[') and len(k) >= 2]
imgs = [os.path.join(d, f) for d, _, fs in os.walk(outroot) for f in fs
        if os.path.splitext(f)[1].lower() in ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tif', '.tiff')]
small, big = [], []
for p in imgs:
    try:
        w, h = Image.open(p).size
    except Exception:
        continue
    (small if M._is_logo_sized(w, h) else big).append(p)
random.seed(1); random.shuffle(big)
sample = small + big[:400]
resid = []
for p in sample:
    im = Image.open(p).convert('RGB')
    boxes, _ = M._detect_boxes(im, surfaces)
    # 이미 검게 가린 영역에서 다시 잡힌 것은 제외(박스 안이 거의 검정)
    real = []
    for (x1, y1, x2, y2) in boxes:
        crop = im.crop((x1, y1, max(x1 + 1, x2), max(y1 + 1, y2))).convert('L')
        hist = crop.histogram(); n = sum(hist) or 1
        if sum(hist[:20]) / n < 0.9:
            real.append((x1, y1, x2, y2))
    if real:
        resid.append({'file': os.path.relpath(p, outroot), 'boxes': real[:10]})
        # 재검사에서 잡힌 영역은 결과 이미지에 바로 검정 박스를 더 칠한다
        M._apply_and_save(im, real, p, None)
json.dump({'sampled': len(sample), 'images_total': len(imgs), 'residual': resid},
          open(os.path.join(BASE, '작업기록', proj, '_ocr_verify.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('sampled=%d of %d images, residual_found_and_masked=%d' % (len(sample), len(imgs), len(resid)))
for r in resid[:5]:
    print(' RESIDUAL', r['file'])
