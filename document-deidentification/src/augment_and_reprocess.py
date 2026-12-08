"""[보강 후 재처리] 전수 점검에서 남은 표기를 같은 대상의 기존 가명으로 치환표에 넣고, 그 파일들의 원본만 다시 처리한다.
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E, processors as P, detect as D, run_project as R
import verify_existing as V

BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')

def _res_root(proj):
    r"""결과 폴더: 끝난 프로젝트는 3.완료, 진행 중은 2.작업중."""
    for d in ('3.완료', '2.작업중'):
        p_ = os.path.join(BASE, d, proj)
        if os.path.isdir(p_):
            return p_
    return os.path.join(BASE, '2.작업중', proj)

proj = sys.argv[1]
origroot = os.path.join(BASE, '1.원본', proj)
outroot = _res_root(proj)
st = R.load_state(proj)
mp = dict(st['map'])

by_term, kinds, failed, _, _ = V.scan_results(proj, mp)

# 1) 기존 대체명 파악
rep_label = {}
for k, v in mp.items():
    if str(v).startswith('회사'):
        for _, rep in D.find_org_mentions(k):
            rep_label.setdefault(rep, v)
used = set(mp.values())
def next_label(prefix):
    for lab in D._label_seq(prefix, letters=(prefix != '서버' and prefix != '사용자')):
        if lab not in used:
            used.add(lab); return lab

builder = D.MapBuilder(); builder.literals = mp
added = {}
_rmn = {R._rm_norm(k) for k in R.removed_keys(proj)}
for term, (kind, rep) in sorted(kinds.items(), key=lambda x: -len(x[0])):
    if term in mp or R._rm_norm(term) in _rmn:  # 관리자가 뺀 키는 되살리지 않는다
        continue
    if kind == 'company':
        lab = rep_label.get(rep)
        if not lab:
            lab = next_label('회사'); rep_label[rep] = lab
        mp[term] = lab; added[term] = lab
    elif kind == 'site':
        canon = D.site_canon(rep)
        same = [v for s, v in mp.items() if str(v).startswith('사업장') and D.site_canon(s) == canon]
        lab = same[0] if same else next_label('사업장')
        mp[term] = lab; added[term] = lab
    elif kind == 'address':
        mp[term] = '[주소삭제]'; added[term] = '[주소삭제]'
    elif kind == 'url':
        mp[term] = '[URL삭제]'; added[term] = '[URL삭제]'
    elif kind == 'person':
        lab = mp.get(rep) if str(mp.get(rep, '')).startswith('담당자') else None
        if not lab:
            lab = next_label('담당자'); mp[rep] = lab
        mp[term] = lab; added[term] = lab

print('newly added:', json.dumps(added, ensure_ascii=False))
print('leftover terms:', len(by_term), 'files:', len({r for v in by_term.values() for r in v}))
if not by_term:
    print('nothing to augment'); sys.exit(0)

st['map'] = mp
R.save_state(proj, st)

# 2) 남은 것이 있는 결과 파일 → 원본 항목
dst2rp = {os.path.normcase(v.get('dst_rel') or ''): rp for rp, v in st['files'].items() if v.get('status') == 'done'}
targets = set()
for rels in by_term.values():
    for r in rels:
        rp = dst2rp.get(os.path.normcase(r))
        if rp:
            targets.add(rp)
        else:
            print('결과에만 있는 파일(원본 대응 없음) → 삭제:', r)
            try: os.remove(os.path.join(outroot, r))
            except OSError: pass

repl = E.ReplMap(literals=mp, regexes=E.DEFAULT_REGEXES)
inv = {i['rel']: i for i in st['inventory']}
reproc = 0
for rp in sorted(targets):
    item = inv[rp]; rec = st['files'][rp]; ext = item['ext']
    src = os.path.join(origroot, rp)
    kind, reason = R.classify(item)
    rp_deid, _ = repl.apply(rp)
    if kind == 'convert_office':
        b, e = os.path.splitext(rp_deid); rp_deid = b + {'.doc': '.docx', '.ppt': '.pptx', '.xls': '.xlsx'}.get(e.lower(), e)
    dst = os.path.join(outroot, rp_deid)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        if kind == 'process_office':
            P.process_office(src, dst, repl, image_masker=R._office_masker(st))
        elif kind == 'process_pdf':
            P.process_pdf(src, dst, repl)
        elif kind == 'process_text':
            R.process_text_file(src, dst, repl)
        elif kind == 'process_image':
            R.OCRMASK.mask_image_file(src, dst, R._img_surfaces(mp), cache=R._IMG_CACHE)
        elif kind == 'convert_office':
            import convert_office as CONV, shutil, tempfile
            td = tempfile.mkdtemp(); tf = os.path.join(td, 'c' + {'.doc': '.docx', '.ppt': '.pptx', '.xls': '.xlsx'}[ext])
            cp = R._conv_cache_path(proj, rp)
            if os.path.exists(cp):
                shutil.copy2(cp, tf)
            else:
                (CONV.convert_doc if ext == '.doc' else CONV.convert_ppt if ext == '.ppt' else CONV.convert_xls)(src, tf)
            P.process_office(tf, dst, repl, image_masker=R._office_masker(st))
            shutil.rmtree(td, ignore_errors=True)
        elif kind == 'archive' and src.lower().endswith('.zip'):
            R._process_zip(src, dst, repl, st)
        else:
            continue
        reproc += 1
        old = rec.get('dst_rel')
        if old and os.path.normcase(old) != os.path.normcase(rp_deid):
            op = os.path.join(outroot, old)
            if os.path.exists(op): os.remove(op)
        rec['dst_rel'] = rp_deid
    except Exception as ex:
        print('REPROC ERR', rp, str(ex)[:150])
        for p in (dst, os.path.join(outroot, rec.get('dst_rel') or rp_deid)):
            try:
                if os.path.exists(p): os.remove(p)
            except OSError:
                pass
        rec.update({'status': 'error', 'error': 'reprocess: ' + str(ex)[:150]})

R.save_state(proj, st)
print('reprocessed files:', reproc)
