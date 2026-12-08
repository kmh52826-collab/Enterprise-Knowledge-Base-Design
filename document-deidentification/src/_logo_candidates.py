"""[로고 후보] 여러 문서에 반복되거나 머리글·마스터에 쓰인 그림을 모아 번호 붙인 목록 이미지로 만든다(사람이 고름).
"""
import os, io, re, sys, json, zipfile, hashlib, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import processors as P

BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
A = os.path.join(BASE, '작업기록', '_analysis')
dirs = sys.argv[1:] or [os.path.join(A, 'samples'), os.path.join(A, 'conv')]


def dhash(im, n=8):
    g = im.convert('L').resize((n + 1, n), Image.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for r in range(n):
        for c in range(n):
            bits = (bits << 1) | (px[r * (n + 1) + c] > px[r * (n + 1) + c + 1])
    return '%016x' % bits


groups = {}  # dhash -> info
OUT = os.environ.get('LOGO_OUT', A)
os.makedirs(OUT, exist_ok=True)
paths = [os.path.join(dp, f) for d in dirs for dp, _, fs in os.walk(d) for f in fs
         if f.lower().endswith(('.docx', '.xlsx', '.pptx', '.docm', '.xlsm', '.pptm'))]
import ocr_mask as OM
for fp in paths:
    f = fp
    if True:
        try:
            z = zipfile.ZipFile(fp)
        except Exception:
            continue
        names = z.namelist()
        special = {}
        for n in names:
            l = n.lower()
            m = re.search(r'/(header|footer|slidemaster|slidelayout)\d*\.xml\.rels$', l) or re.search(r'(vmldrawinghf)\d*\.vml\.rels$', l)
            if m:
                for t in re.findall(r'Target="([^"]+)"', z.read(n).decode('utf-8', errors='replace')):
                    special[t.rsplit('/', 1)[-1].lower()] = m.group(1)
        for n in names:
            l = n.lower()
            e = l.rsplit('.', 1)[-1]
            if '/media/' not in l or e not in ('png', 'jpg', 'jpeg', 'gif', 'bmp', 'emf', 'wmf'):
                continue
            data = z.read(n)
            try:
                if e in ('emf', 'wmf'):
                    png = P._render_vector(data)
                    if not png:
                        continue
                    im = Image.open(io.BytesIO(png)).convert('RGB')
                else:
                    im = Image.open(io.BytesIO(data)).convert('RGB')
            except Exception:
                continue
            if im.width < 16 or im.height < 12:
                continue
            k = dhash(im)
            g = groups.setdefault(k, {'files': set(), 'where': set(), 'size': im.size, 'thumb': None})
            g['files'].add(f)
            g['where'].add(special.get(n.rsplit('/', 1)[-1].lower(), 'body'))
            if g['thumb'] is None:
                t = im.copy(); t.thumbnail((150, 90)); g['thumb'] = t
# 이미 로고 목록에 있는 것은 빼고(새 로고만 보이게), 여러 파일에 반복되거나 머리글·마스터에 쓰인 작은 그림
cands = [(k, g) for k, g in groups.items()
         if (len(g['files']) >= 2 or g['where'] != {'body'}) and g['size'][0] * g['size'][1] <= 1200 * 700
         and not OM.bank_match(g['thumb'].resize(g['size']) if g['thumb'] else None)]
cands.sort(key=lambda x: (-len(x[1]['files']), x[0]))
cands = cands[:240]
cols = 12; cw, ch = 160, 112
rows = (len(cands) + cols - 1) // cols
sheet = Image.new('RGB', (cols * cw, max(1, rows) * ch), (255, 255, 255))
dr = ImageDraw.Draw(sheet)
meta = {}
for i, (k, g) in enumerate(cands):
    x, y = (i % cols) * cw, (i // cols) * ch
    sheet.paste(g['thumb'], (x + 5, y + 16))
    dr.rectangle((x, y, x + cw - 1, y + ch - 1), outline=(200, 200, 200))
    dr.text((x + 3, y + 2), '%d (%d) %s' % (i, len(g['files']), ''.join(sorted(w[0] for w in g['where']))), fill=(255, 0, 0))
    meta[i] = {'dhash': k, 'size': g['size'], 'files': len(g['files']), 'where': sorted(g['where'])}
sheet.save(os.path.join(OUT, 'logo_cands.png'))
json.dump(meta, open(os.path.join(OUT, 'logo_cands.json'), 'w', encoding='utf-8'), indent=0)
print('groups', len(groups), 'candidates', len(cands), 'sheet', sheet.size)
