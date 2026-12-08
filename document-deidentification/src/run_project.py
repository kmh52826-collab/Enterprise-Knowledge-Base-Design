"""[단계 구현] inventory(파일 목록) · map(치환표 자동 구축) · process(형식별 처리 + 파일마다 검증·수정) · verify.
상태는 작업기록/<프로젝트>/_state.json 에 저장되어 언제 멈춰도 이어서 처리한다. 조각 처리 결과 병합(merge_shards)도 여기.

사용: python run_project.py "<프로젝트>" [all|inventory|map|process|verify]
"""
import os, re, sys, io, json, zipfile, shutil, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E
import processors as P
import detect as D
try:
    import convert_office as CONV
    _HAVE_CONV = True
except Exception:
    _HAVE_CONV = False
try:
    import ocr_mask as OCRMASK
    _HAVE_OCR = True
except Exception:
    _HAVE_OCR = False

try:
    import perfile as PF
    _PERFILE = os.environ.get('DEID_PERFILE_VERIFY', '1') == '1'
except Exception:
    _PERFILE = False


SHARD = None
if os.environ.get('DEID_SHARD'):
    try:
        _k, _n = (int(x) for x in os.environ['DEID_SHARD'].split('/'))
        if 0 <= _k < _n:
            SHARD = (_k, _n)
    except ValueError:
        SHARD = None


def shard_of(rp, n):
    return int(hashlib.md5(rp.lower().encode('utf-8')).hexdigest(), 16) % n


def _policy(st):
    if '_pol' not in st.get('_rt', {}):
        st.setdefault('_rt', {})['_pol'] = PF.Policy(st.get('policy'))
    return st['_rt']['_pol']


def _cp_log(proj, line):
    with open(os.path.join(WORK, proj, '_checkpoints.log'), 'a', encoding='utf-8') as f:
        f.write(time.strftime('%m-%d %H:%M ') + line + '\n')


def _checkpoint5(proj, st, items):
    r"""5개 묶음 재검증: 최신 치환표(그 뒤에 배운 표기 포함)로 텍스트·그림·화면·원본 대조를 다시 한다."""
    import verify_file as VF
    repl = E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES)
    bad = []
    for rp, dst, orig in items:
        if not os.path.exists(dst):
            continue
        v = VF.verify(dst, repl, visual=True, orig=orig if orig and os.path.exists(orig) else None)
        if not v['ok']:
            bad.append(rp)
            rec = st['files'].get(rp, {})
            rec.update({'status': 'error', 'error': 'checkpoint5 재검증 실패',
                        'verify': {'ok': False, 'left': {k: [str(x)[:160] for x in v[k][:6]] for k in ('text', 'visual', 'media', 'errors', 'orig') if v.get(k)}}})
            try:
                os.remove(dst)
            except OSError:
                pass
    _cp_log(proj, 'CP5 %d files, failed %d %s' % (len(items), len(bad), bad[:5]))
    save_state(proj, st)


def _render_first_pages(path, n=2, width=420):
    import verify_file as VF
    out = []
    try:
        ext = os.path.splitext(path)[1].lower()
        if ext in VF.IMG:
            from PIL import Image
            im = Image.open(path).convert('RGB'); im.thumbnail((width, width * 2)); return [im]
        for i, im in VF.render_pages(path, dpi=60, max_pages=n):
            if i >= n:
                break
            im.thumbnail((width, width * 2)); out.append(im)
    except Exception:
        pass
    return out


def _checkpoint10(proj, st, items, count):
    from PIL import Image, ImageDraw
    import verify_file as VF
    pairs = []
    # 원본 렌더링은 비싸므로 그림을 많이 가린 3개만 원본과 나란히, 나머지는 결과만(결과 첫 쪽은 검증 때 렌더링한 것 재사용)
    score = {rp: (st['files'].get(rp, {}).get('img_masked', 0) or 0) + 3 * (st['files'].get(rp, {}).get('hdr_img_black', 0) or 0)
             for rp, _, _ in items}
    top = set(sorted(score, key=lambda r: -score[r])[:3])
    for rp, dst, orig in items:
        if not os.path.exists(dst):
            continue
        src_view = orig if orig and os.path.exists(orig) and rp in top else None
        a = _render_first_pages(src_view, n=1, width=300) if src_view else []
        tb = VF.THUMB.get(os.path.abspath(dst))
        b = [tb] if tb is not None else _render_first_pages(dst, n=1, width=300)
        if a or b:
            pairs.append((a[0] if a else None, b[0] if b else None))
    if not pairs:
        return
    # 한 칸 = 원본 1쪽 | 결과 1쪽 (빨간 선으로 구분), 한 줄에 3칸
    cw, chh = 610, 430
    cols = 3; rows_n = (len(pairs) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * cw, rows_n * chh), (255, 255, 255)); d = ImageDraw.Draw(sheet)
    for k, (a, b) in enumerate(pairs):
        x0, y0 = (k % cols) * cw, (k // cols) * chh
        if a is not None:
            sheet.paste(a.crop((0, 0, min(300, a.width), min(chh - 6, a.height))), (x0, y0))
        if b is not None:
            sheet.paste(b.crop((0, 0, min(300, b.width), min(chh - 6, b.height))), (x0 + 304, y0))
        d.line((x0 + 302, y0, x0 + 302, y0 + chh - 6), fill=(255, 0, 0), width=2)
        d.rectangle((x0, y0, x0 + cw - 2, y0 + chh - 2), outline=(0, 0, 255))
    cd = os.path.join(WORK, proj, '_checkpoints'); os.makedirs(cd, exist_ok=True)
    p = os.path.join(cd, ('cp_%05d.png' % count) if not SHARD else ('cp_s%d_%05d.png' % (SHARD[0], count)))
    sheet.save(p)
    _cp_log(proj, 'CP10 sheet %s' % os.path.basename(p))


_IMG_CACHE = {}
_IMG_CACHE_EMB = {}  # 삽입이미지용 별도 캐시(파일용 캐시와 값 형식이 달라 충돌)

def _img_surfaces(mp):
    import ocr_mask as OM
    return OM.img_surfaces(mp)

def _office_masker(st):
    r"""Office 삽입 이미지 OCR 마스킹(기존엔 None으로 미연결)"""
    if not _HAVE_OCR: return None
    sf = _img_surfaces(st['map'])
    return lambda name, data: OCRMASK.mask_image_bytes_ocr(data, sf, cache=_IMG_CACHE_EMB)

_ZIP_CACHE_DIR = None  # phase_process가 프로젝트별로 정한다(작업기록\<proj>\_zipcache)


def _map_sig(mp):
    return hashlib.sha1(json.dumps(sorted((mp or {}).items()), ensure_ascii=False).encode('utf-8')).hexdigest()


def _member_reproc(s, d, e, st):
    if e in OFFICE:
        return lambda r, f, s=s, d=d: P.process_office(s, d, r, image_masker=_office_masker(st), force_mask=f)
    if e in PDF:
        return lambda r, f, s=s, d=d: P.process_pdf(s, d, r)
    if e in IMG:
        return lambda r, f, s=s, d=d: OCRMASK.mask_image_file(s, d, _img_surfaces(st['map']))
    if e in TEXT:
        return lambda r, f, s=s, d=d: process_text_file(s, d, r)
    if e == '.zip':
        return lambda r, f, s=s, d=d: _process_zip(s, d, r, st)
    raise RuntimeError('reproc 없음 %s' % e)


def _process_zip(src, dst, repl, st):
    """[보완] 구성 파일마다 일반 파일과 같은 처리 → 검증(텍스트·그림·화면·원본 대조) → 수정·재처리.
    구형 Office는 변환, zip 안의 zip은 재귀. 검증을 통과하지 못한 구성 파일은 zip에 넣지 않는다(미처리로 기록)."""
    import tempfile
    td = tempfile.mkdtemp(); n = 0; skipped = []; vfail = []
    try:
        with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zo:
            for i, zinf in enumerate(zi.infolist()):
                nm = zinf.filename
                if not (zinf.flag_bits & 0x800):
                    try: nm = nm.encode('cp437').decode('cp949')
                    except Exception: pass
                if nm.endswith('/'): continue
                e = os.path.splitext(nm)[1].lower(); a = os.path.join(td, '%d_in%s' % (i, e))
                data = zi.read(zinf)
                open(a, 'wb').write(data)
                out_nm = nm
                # [재개] 큰 zip은 중단·재시작 때 처음부터 다시 하지 않게 구성 파일 결과를 저장해 둔다(내용 해시 기준).
                # 치환표가 그때와 같으면 그대로 쓰고, 달라졌으면 최신 표로 다시 검증·수정한 뒤 쓴다.
                zc = zkey = None
                if _ZIP_CACHE_DIR:
                    os.makedirs(_ZIP_CACHE_DIR, exist_ok=True)
                    zkey = hashlib.sha1(data).hexdigest() + '_' + hashlib.sha1(nm.encode('utf-8', 'replace')).hexdigest()[:8]
                    zc = os.path.join(_ZIP_CACHE_DIR, zkey)
                    if os.path.exists(zc + '.json'):
                        try:
                            meta = json.load(open(zc + '.json', encoding='utf-8'))
                            cf = zc + meta['ext']
                            if os.path.exists(cf):
                                b = os.path.join(td, '%d_out%s' % (i, meta['ext']))
                                shutil.copy2(cf, b)
                                ok_c = meta.get('map_sig') == _map_sig(st['map'])
                                if not ok_c and _PERFILE:
                                    src_c = a
                                    if e in OLD_OFFICE:
                                        src_c = os.path.join(td, '%d_conv%s' % (i, meta['ext']))
                                        CONV_FN[e](a, src_c)
                                    rp_c = _member_reproc(src_c, b, meta['ext'], st)
                                    ok_c, _v, _t = PF.verify_and_fix(b, st, rp_c, _policy(st), meta['ext'],
                                                                     orig=src_c if meta['ext'] != '.zip' else None)
                                if ok_c:
                                    zo.write(b, E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES).apply(meta['out_nm'])[0]); n += 1
                                    if meta.get('map_sig') != _map_sig(st['map']):
                                        shutil.copy2(b, cf); meta['map_sig'] = _map_sig(st['map'])
                                        json.dump(meta, open(zc + '.json', 'w', encoding='utf-8'), ensure_ascii=False)
                                    continue
                        except SystemExit:
                            raise
                        except Exception:
                            pass  # 저장본을 못 쓰면 아래에서 새로 처리
                try:
                    if e in OLD_OFFICE:
                        if not _HAVE_CONV:
                            skipped.append(nm); continue
                        ne = NEW_EXT[e]
                        c = os.path.join(td, '%d_conv%s' % (i, ne))
                        CONV_FN[e](a, c)
                        a, e = c, ne
                        out_nm = os.path.splitext(nm)[0] + ne
                    b = os.path.join(td, '%d_out%s' % (i, e))
                    if e in OFFICE:
                        P.process_office(a, b, repl, image_masker=_office_masker(st))
                        rp_ = lambda r, f, s=a, d=b: P.process_office(s, d, r, image_masker=_office_masker(st), force_mask=f)
                    elif e in PDF:
                        P.process_pdf(a, b, repl); rp_ = lambda r, f, s=a, d=b: P.process_pdf(s, d, r)
                    elif e in IMG and _HAVE_OCR:
                        OCRMASK.mask_image_file(a, b, _img_surfaces(st['map']), cache=_IMG_CACHE)
                        rp_ = lambda r, f, s=a, d=b: OCRMASK.mask_image_file(s, d, _img_surfaces(st['map']))
                    elif e in TEXT:
                        process_text_file(a, b, repl); rp_ = lambda r, f, s=a, d=b: process_text_file(s, d, r)
                    elif e == '.zip':
                        _process_zip(a, b, repl, st); rp_ = lambda r, f, s=a, d=b: _process_zip(s, d, r, st)
                    else:
                        skipped.append(nm); continue  # 내용 확인이 안 되는 형식은 원본 그대로 넣지 않는다
                    if _PERFILE:
                        ok, v, _t = PF.verify_and_fix(b, st, rp_, _policy(st), e, orig=a if e != '.zip' else None)
                        if not ok:
                            vfail.append(nm); continue
                    zo.write(b, E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES).apply(out_nm)[0]); n += 1
                    if zc:
                        try:
                            shutil.copy2(b, zc + e)
                            json.dump({'ext': e, 'out_nm': out_nm, 'map_sig': _map_sig(st['map'])},
                                      open(zc + '.json', 'w', encoding='utf-8'), ensure_ascii=False)
                        except Exception:
                            pass
                except SystemExit:
                    raise
                except Exception as ex:
                    skipped.append('%s (%s)' % (nm, str(ex)[:60]))
    finally:
        shutil.rmtree(td, ignore_errors=True)
    return {'type': 'zip', 'members': n, 'skipped_members': skipped[:50], 'skipped_count': len(skipped),
            'verify_failed_members': vfail[:50], 'verify_failed_count': len(vfail)}

BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
ORIG = os.path.join(BASE, '1.원본')
DEID = os.path.join(BASE, '2.작업중')  # 처리 중 결과. 끝나면 3.완료로 이동
WORK = os.path.join(BASE, '작업기록')

OFFICE = {'.docx', '.xlsx', '.pptx', '.docm', '.xlsm', '.pptm'}
OLD_OFFICE = {'.doc', '.ppt', '.xls', '.rtf'}
CONV_FN = {'.doc': CONV.convert_doc, '.rtf': CONV.convert_doc, '.ppt': CONV.convert_ppt, '.xls': CONV.convert_xls}
NEW_EXT = {'.doc': '.docx', '.rtf': '.docx', '.ppt': '.pptx', '.xls': '.xlsx'}
IMG = {'.png', '.jpg', '.jpeg', '.jfif', '.jpe', '.bmp', '.gif', '.tif', '.tiff'}  # .jfif·.jpe = JPEG
PDF = {'.pdf'}
TEXT = {'.txt', '.csv', '.html', '.htm', '.xml', '.json', '.md', '.log'}
EXCLUDE_EXT = {'.tmp', '.lock', '.~lock', '.bak', '.ds_store', '.ini', '.db',
               '.exe', '.msi', '.dll', '.bin', '.cab',
               '.avi', '.mp4', '.mov', '.wmv', '.mkv',  # 대형 영상(별도 처리 곤란) → 미처리 기록
               '.dwg', '.vsd', '.xps'}  # CAD/비지오/xps: 형식처리 곤란 → 미처리 기록
EXCLUDE_NAMES = {'thumbs.db', 'desktop.ini', '.ds_store'}

def rel(path, root):
    return os.path.relpath(path, root)

def state_path(proj, shard=None):
    shard = SHARD if shard is None else shard
    return os.path.join(WORK, proj, '_state.json' if not shard else '_state.s%d.json' % shard[0])

def map_path(proj, shard=None):
    shard = SHARD if shard is None else shard
    return os.path.join(WORK, proj, '_repl_map.json' if not shard else '_repl_map.s%d.json' % shard[0])

def org_cand_path(proj):
    return os.path.join(WORK, proj, '_org_candidates.json' if not SHARD else '_org_candidates.s%d.json' % SHARD[0])

def load_state(proj):
    p = state_path(proj)
    if SHARD and not os.path.exists(p):
        # 조각 시작: 본 상태(파일 기록·치환표·목록)를 복사해서 시작
        st = load_state_main(proj)
        st['shard'] = '%d/%d' % SHARD
        return st
    if not os.path.exists(p):
        return {'phase': 'init', 'files': {}, 'map': None, 'inventory': None}
    with open(p, 'r', encoding='utf-8') as f:
        st = json.load(f)
    # 사람이(또는 AI가) _repl_map.json을 고쳤으면 그것을 실제 치환표로 쓴다
    mp = map_path(proj)
    if st.get('map') is not None and os.path.exists(mp) and os.path.getmtime(mp) > os.path.getmtime(p):
        with open(mp, 'r', encoding='utf-8') as f:
            st['map'] = json.load(f)
    merge_map_add(proj, st)
    return st


def load_state_main(proj):
    global SHARD
    sv = SHARD; SHARD = None
    try:
        return load_state(proj)
    finally:
        SHARD = sv


def merge_shards(proj, st, log=print):
    r"""조각 상태 파일들을 본 상태에 합친다. 반환: 합친 조각 수."""
    import glob
    wd = os.path.join(WORK, proj)
    parts = sorted(glob.glob(os.path.join(wd, '_state.s*.json')))
    parts = [p for p in parts if re.search(r'_state\.s\d+\.json$', p)]
    if not parts:
        return 0
    files = st.setdefault('files', {})
    nrec = nmap = 0
    for p in parts:
        try:
            s = json.load(open(p, encoding='utf-8'))
        except Exception as ex:
            log('[merge] %s 읽기 실패: %s' % (os.path.basename(p), ex)); continue
        for rp, rec in (s.get('files') or {}).items():
            if rec.get('status') not in ('done', 'error', 'unprocessed', 'excluded'):
                continue
            cur = files.get(rp)
            if cur is not None and cur.get('status') == 'done':
                continue
            if cur is not rec and cur != rec:
                files[rp] = rec; nrec += 1
        rm_ = {_rm_norm(x) for x in removed_keys(proj)}
        for k, v in (s.get('map') or {}).items():
            if k and v and k not in st['map'] and _rm_norm(k) not in rm_:
                st['map'][k] = v; nmap += 1
    # 결과 이름 충돌 검사
    by_dst = {}
    for rp, rec in files.items():
        if rec.get('status') == 'done' and rec.get('dst_rel'):
            by_dst.setdefault(rec['dst_rel'].lower(), []).append(rp)
    ncol = 0
    for d, rps in by_dst.items():
        if len(rps) > 1:
            for rp in rps:
                files.pop(rp, None); ncol += 1
            try:
                fp = os.path.join(DEID, proj, d)
                if os.path.exists(fp) and os.path.abspath(fp).lower().startswith(os.path.abspath(DEID).lower() + os.sep):
                    os.remove(fp)
            except OSError:
                pass
    # 회사 후보 합치기
    try:
        main_c = os.path.join(wd, '_org_candidates.json')
        old = json.load(open(main_c, encoding='utf-8')) if os.path.exists(main_c) else {}
        for cp in glob.glob(os.path.join(wd, '_org_candidates.s*.json')):
            try:
                d = json.load(open(cp, encoding='utf-8'))
            except Exception:
                continue
            for c, e in d.items():
                o = old.setdefault(c, {'n': 0, 'e.g.': e.get('e.g.', ''), 'reviewed': bool(e.get('reviewed'))})
                o['n'] += e.get('n', 0)
            os.replace(cp, cp[:-5] + '.merged.json')
        json.dump(old, open(main_c, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    except Exception as ex:
        log('[merge] 회사 후보 합치기 실패: %s' % ex)
    save_state(proj, st)
    for p in parts:
        try:
            os.replace(p, p[:-5] + '.merged.json')
        except OSError:
            pass
        mp_ = p.replace('_state.s', '_repl_map.s')
        try:
            os.remove(mp_)
        except OSError:
            pass
    log('[merge] 조각 %d개: 기록 %d · 치환표 추가 %d · 이름 충돌로 다시 처리 %d' % (len(parts), nrec, nmap, ncol))
    return len(parts)


def merge_map_add(proj, st):
    r"""관리자 추가 항목(작업기록/<proj>/_map_add.json) 합치기 — 실행 중인 처리가 치환표 파일을 덮어써도 사라지지 않게
    따로 두고 불러올 때마다(처리 중엔 파일마다) 합친다. 기존 키는 바꾸지 않음.
    """
    if st.get('map') is None:
        return 0
    _rk = removed_keys(proj)
    _rkn = {_rm_norm(k) for k in _rk}
    if _rkn:
        for k in [k for k in st['map'] if _rm_norm(k) in _rkn]:
            del st['map'][k]
    try:  # 자동 보강(mapfix)이 뺀 키를 되살리지 않게
        import mapfix as _MF
        _MF.REMOVED = _rk
    except Exception:
        pass
    ap = os.path.join(WORK, proj, '_map_add.json')
    if not os.path.exists(ap):
        return 0
    try:
        add = json.load(open(ap, encoding='utf-8'))
    except Exception:
        return 0
    n = 0
    for k, v in add.items():
        if k and v and k not in st['map'] and _rm_norm(k) not in _rkn:
            st['map'][k] = v; n += 1
    return n


def _rm_norm(k):
    return re.sub(r'\s+', '', str(k)).lower()


def removed_keys(proj):
    rp_ = os.path.join(WORK, proj, '_map_remove.json')
    try:
        return set(json.load(open(rp_, encoding='utf-8'))) if os.path.exists(rp_) else set()
    except Exception:
        return set()

def save_state(proj, st):
    os.makedirs(os.path.join(WORK, proj), exist_ok=True)
    with open(state_path(proj), 'w', encoding='utf-8') as f:
        json.dump({k: v for k, v in st.items() if k != '_rt'}, f, ensure_ascii=False, indent=1)
    if st.get('map') is not None:
        with open(map_path(proj), 'w', encoding='utf-8') as f:
            json.dump(st['map'], f, ensure_ascii=False, indent=1)
        # [보완] 완료 후 작업 폴더가 정리돼도 최종 재검사(개선된 검증 규칙으로 결과 다시 확인)에 쓸 치환표 사본.
        # 이 PC 안(작업기록\_maps)에만 두고 마지막 정리 때 지운다.
        try:  # 회사처럼 보이는 미등록 표기 후보(검토용)
            import verify_file as _VF
            _VF.dump_org_candidates(org_cand_path(proj))
        except Exception:
            pass
        if SHARD:
            return
        try:
            md = os.path.join(WORK, '_maps'); os.makedirs(md, exist_ok=True)
            with open(os.path.join(md, proj + '.json'), 'w', encoding='utf-8') as f:
                json.dump(st['map'], f, ensure_ascii=False)
        except OSError:
            pass

def sha1_head(path, n=1<<20):
    h = hashlib.sha1()
    try:
        with open(path, 'rb') as f:
            h.update(f.read(n))
    except OSError:
        return None
    return h.hexdigest()

# Phase 1: inventory
def phase_inventory(proj, st):
    root = os.path.join(ORIG, proj)
    inv = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            fp = os.path.join(dp, f)
            ext = os.path.splitext(f)[1].lower()
            try:
                size = os.path.getsize(fp)
            except OSError:
                size = 0
            inv.append({'rel': rel(fp, root), 'ext': ext, 'size': size})
    st['inventory'] = inv
    st['phase'] = 'inventory_done'
    save_state(proj, st)
    return inv

# Phase 2: text extract + map
def extract_text_for(fp, ext):
    try:
        if ext in OFFICE:
            return P.extract_office_text(fp)
        if ext in PDF:
            return P.extract_pdf_text(fp, max_pages=2000)
    except Exception:
        return ''
    return ''

def _conv_cache_path(proj, rel):
    ext = os.path.splitext(rel)[1].lower()
    h = hashlib.sha1(rel.encode('utf-8')).hexdigest()[:16]
    return os.path.join(WORK, proj, '_conv', h + NEW_EXT.get(ext, ext))


def _read_text(fp, limit=5_000_000):
    try:
        with open(fp, 'rb') as f:
            b = f.read(limit)
    except OSError:
        return ''
    for enc in ('utf-8', 'cp949', 'utf-16'):
        try:
            return b.decode(enc)
        except Exception:
            continue
    return b.decode('utf-8', errors='replace')


def _zip_text(fp):
    r"""[보완] zip 안 Office·PDF·텍스트 파일 내용과 파일명(치환표 구축용)."""
    import tempfile
    out = []
    try:
        with zipfile.ZipFile(fp) as z:
            for zinf in z.infolist():
                nm = zinf.filename
                if not (zinf.flag_bits & 0x800):
                    try: nm = nm.encode('cp437').decode('cp949')
                    except Exception: pass
                out.append(nm)
                e = os.path.splitext(nm)[1].lower()
                if zinf.file_size > 200_000_000 or e not in OFFICE | PDF | TEXT:
                    continue
                td = tempfile.mkdtemp()
                try:
                    a = os.path.join(td, 'm' + e)
                    with open(a, 'wb') as f:
                        f.write(z.read(zinf))
                    out.append(_read_text(a) if e in TEXT else extract_text_for(a, e))
                finally:
                    shutil.rmtree(td, ignore_errors=True)
    except Exception:
        pass
    return '\n'.join(out)


def phase_map(proj, st):
    root = os.path.join(ORIG, proj)
    builder = D.MapBuilder()
    # 프로젝트 폴더명/상위 경로에서 회사·사업장 시드
    known_surfaces = set()
    for rep, aliases in D.KNOWN_ORG_GROUPS:
        for s in [rep] + aliases:
            known_surfaces.add(s)
    # 폴더명에 등장하는 알려진 회사 선등록(레이블 안정화)
    for s in sorted(known_surfaces, key=lambda x: -len(x)):
        if s in proj:
            builder.assign_company(s)
    for site in D.KNOWN_SITES:
        if site in proj:
            builder.assign_site(site)

    text_sample_count = 0
    import collections as _c
    particle_cnt, total_cnt = _c.Counter(), _c.Counter()  # 인명 후보 뒤에 조사가 붙은 횟수(일반 단어 판별용)
    _PRT = re.compile(r'(?:을|를|에|로|으로|에서)(?![가-힣])')
    for item in st['inventory']:
        ext = item['ext']
        fp = os.path.join(root, item['rel'])
        # [보완] 파일명·폴더명은 형식과 상관없이 모두 스캔
        D.detect_identifiers(item['rel'], builder, known_surfaces)
        if ext in OLD_OFFICE:
            cp = _conv_cache_path(proj, item['rel'])
            if not os.path.exists(cp) and _HAVE_CONV:
                try:
                    os.makedirs(os.path.dirname(cp), exist_ok=True)
                    CONV_FN[ext](fp, cp)
                except Exception:
                    pass
            txt = P.extract_office_text(cp) if os.path.exists(cp) else ''
        elif ext == '.zip':
            txt = _zip_text(fp)
        elif ext in TEXT:
            txt = _read_text(fp)
        elif ext in OFFICE or ext in PDF:
            txt = extract_text_for(fp, ext)
        else:
            continue
        if not txt:
            continue
        text_sample_count += 1
        D.detect_identifiers(txt, builder, known_surfaces)
        for m in re.finditer(r'(?<![가-힣])([가-힣]{3})(?=([가-힣]{0,2}))', txt):
            w = m.group(1); total_cnt[w] += 1
            if _PRT.match(txt, m.end()):
                particle_cnt[w] += 1

    # [수정] 담당자로 잡힌 3글자 중 문장에서 조사와 함께 자주 쓰이는 일반 단어는 뺀다
    for k, v in list(builder.literals.items()):
        if str(v).startswith('담당자') and re.fullmatch(r'[가-힣]{3}', k):
            pc, tc = particle_cnt[k], total_cnt[k]
            if pc >= 3 and pc >= 0.4 * tc:
                builder.literals.pop(k, None)
                for k2 in [x for x, y in builder.literals.items() if y == v and re.sub(r'\s+', '', x) == k]:
                    builder.literals.pop(k2, None)

    for kor, brands in D.PARTNER_BRANDS.items():
        lab = builder.literals.get(kor)
        if lab and str(lab).startswith('회사'):
            for b_ in brands:
                builder.literals.setdefault(b_, lab)
    st['map'] = builder.literals
    st['map_meta'] = {'text_files_scanned': text_sample_count,
                      'literal_count': len(builder.literals)}
    st['phase'] = 'map_done'
    save_state(proj, st)
    # 사람이 확인/보정 가능한 맵 파일도 저장
    with open(os.path.join(WORK, proj, '_repl_map.json'), 'w', encoding='utf-8') as f:
        json.dump(builder.literals, f, ensure_ascii=False, indent=1)
    return builder.literals

# Phase 3: selection
def map_sig(mp):
    r"""치환표 지문 — 처리 뒤 치환표가 늘면(검토·자동 보완) 최종 관문이 그 전 파일을 다시 검사하게."""
    return hashlib.sha1(json.dumps(sorted((mp or {}).items()), ensure_ascii=False).encode('utf-8')).hexdigest()[:12]


_CODE_VER = None


def _code_ver():
    global _CODE_VER
    if _CODE_VER is None:
        import final_gate as _FG
        _CODE_VER = _FG.code_version()  # 이 프로세스가 불러온 코드 기준(시작 시점)
    return _CODE_VER


UNPACK_EXT = {'.tar', '.tgz', '.gz', '.7z', '.rar', '.egg', '.alz', '.bz2', '.xz'}
_BZ = r'C:\Program Files\Bandizip\bz.exe'


def _can_unpack(src):
    e = os.path.splitext(src)[1].lower()
    return e in UNPACK_EXT and (e in ('.tar', '.tgz') or os.path.exists(_BZ))


def _unpack_to_zip(src, td):
    r"""[보완] zip이 아닌 압축(tar·7z·rar·egg 등)을 이 PC 임시 폴더에 풀어 zip으로 다시 묶는다 → 기존 zip 처리·검증 경로를 그대로 탄다."""
    import tarfile, subprocess
    xd = os.path.join(td, 'x'); os.makedirs(xd, exist_ok=True)
    done_ = False
    try:
        if tarfile.is_tarfile(src):
            with tarfile.open(src) as tf:
                tf.extractall(xd, filter='data')  # 경로 탈출·링크 차단
            done_ = True
    except Exception:
        shutil.rmtree(xd, ignore_errors=True); os.makedirs(xd, exist_ok=True)
    if not done_:
        if not os.path.exists(_BZ):
            raise RuntimeError('압축 해제 도구 없음')
        r = subprocess.run([_BZ, 'x', '-y', '-o:' + xd, src], stdin=subprocess.DEVNULL, capture_output=True, timeout=1800)
        if r.returncode != 0:  # 분할 압축 일부만 있음·암호·손상 → 일부만 풀린 내용은 쓰지 않는다(빠진 구성원이 보고에서 사라지지 않게 미처리)
            msg = [l for l in (r.stdout or b'').decode('utf-8', 'replace').splitlines() if l.strip()]
            raise RuntimeError('압축 해제 실패 rc=%s %s' % (r.returncode, (msg[-1] if msg else '')[:100]))
    xs = os.path.realpath(xd)
    files = [os.path.join(dp, f) for dp, dn, fn in os.walk(xd) for f in fn]
    files = [p for p in files if os.path.realpath(p).startswith(xs + os.sep)]
    if not files:
        raise RuntimeError('압축 해제 결과 없음(암호·손상)')
    zp = os.path.join(td, 'unpacked.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for p in files:
            z.write(p, os.path.relpath(p, xd).replace(os.sep, '/'))
    shutil.rmtree(xd, ignore_errors=True)
    return zp


HEIC_EXT = {'.heic', '.heif'}


def _heic_to_jpg(src, dst):
    r"""[보완] 휴대폰 사진(HEIC) → JPEG(Windows HEIF 확장). 예전에는 미처리로 빠졌다(화면 사진 속 서버명 등)."""
    import subprocess
    ps1 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'heic2jpg.ps1')
    r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps1, src, dst],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
    if r.returncode != 0 or not os.path.exists(dst) or os.path.getsize(dst) == 0:
        raise RuntimeError('HEIC 변환 실패: %s' % (r.stderr or b'').decode('utf-8', 'replace')[-120:])


def classify(item):
    ext = item['ext']
    name = os.path.basename(item['rel']).lower()
    if name in EXCLUDE_NAMES:
        return 'exclude', '시스템/임시파일'
    if ext in EXCLUDE_EXT:
        if ext in {'.avi', '.mp4', '.mov', '.wmv', '.mkv'}:
            return 'unprocessed', '대형 영상(비식별화 수단 없음)'
        if ext in {'.dwg', '.vsd', '.xps'}:
            return 'unprocessed', 'CAD/Visio/XPS(형식 직접처리 곤란)'
        return 'exclude', '실행/임시/캐시 파일'
    if item['size'] == 0:
        return 'exclude', '빈 파일'
    if ext in OFFICE:
        return 'process_office', ''
    if ext in PDF:
        return 'process_pdf', ''
    if ext in IMG:
        return 'process_image', ''
    if ext in HEIC_EXT:
        return 'process_image', 'HEIC 사진 → JPEG 변환 후 비식별화'
    if ext in OLD_OFFICE:
        return 'convert_office', '구형 Office(doc/ppt/xls) → 변환 후 비식별화'
    if ext in {'.zip'} | UNPACK_EXT:
        return 'archive', '압축파일(내부 확인 필요)'
    if ext in TEXT:
        return 'process_text', ''
    # 내용을 확인·치환할 수 없는 형식은 결과에 원본 그대로 넣지 않는다
    return 'unprocessed', '미지원 형식(%s)' % (ext or '확장자 없음')

# Phase 4: process
def read_text_any(path):
    return decode_text_bytes(open(path, 'rb').read())


def decode_text_bytes(b):
    if b.startswith(b'\xef\xbb\xbf'):
        return b[3:].decode('utf-8'), 'utf-8-sig'
    if b.startswith((b'\xff\xfe', b'\xfe\xff')):
        return b.decode('utf-16'), 'utf-16'
    for enc in ('utf-8', 'cp949'):
        try:
            return b.decode(enc), enc
        except UnicodeDecodeError:
            pass
    for enc in ('cp949', 'utf-8'):
        t = b.decode(enc, errors='surrogateescape')
        bad = sum(1 for ch in t if '\udc80' <= ch <= '\udcff')
        if bad <= max(8, len(b) // 2000) and '\x00' not in t:
            return t, enc
    raise RuntimeError('텍스트 인코딩 판별 실패')


def process_text_file(src, dst, repl_map):
    # [수정] 예전에는 무조건 UTF-8로 읽어 CP949 한글이 깨졌고, 읽기 실패 시 원본을 그대로 복사했다 → 인코딩 유지, 실패는 오류
    t, enc = read_text_any(src)
    new, n = repl_map.apply(t)
    try:
        data = new.encode(enc, errors='surrogateescape')  # 보존한(풀 수 없던) 바이트는 원래 바이트로
    except UnicodeEncodeError:
        enc = 'utf-8-sig'; data = new.encode(enc, errors='surrogateescape')
    with open(dst, 'wb') as f:
        f.write(data)
    return {'type': 'text', 'text_repl': n, 'enc': enc}

_ENC_PKG = 'EncryptedPackage'.encode('utf-16-le')


def _is_encrypted_office(path):
    r"""암호 보호 Office 문서(OOXML을 암호화하면 OLE 컨테이너 안 EncryptedPackage 스트림이 된다)."""
    try:
        with open(path, 'rb') as f:
            if f.read(8) != b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
                return False
            f.seek(0)
            return _ENC_PKG in f.read()
    except OSError:
        return False


def phase_process(proj, st, limit=None):
    if not _HAVE_OCR:
        # OCR이 없으면 이미지가 가려지지 않은 채 결과에 들어가므로 아예 처리하지 않는다
        raise RuntimeError('OCR(rapidocr_onnxruntime)를 불러올 수 없어 처리를 중단합니다')
    root = os.path.join(ORIG, proj)
    outroot = os.path.join(DEID, proj)
    global _ZIP_CACHE_DIR
    _ZIP_CACHE_DIR = os.path.join(WORK, proj, '_zipcache')
    repl = E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES)
    files = st.setdefault('files', {})
    selp = os.path.join(WORK, proj, '_select.json')
    selected_out = json.load(open(selp, encoding='utf-8')) if os.path.exists(selp) else {}
    done = 0
    stop_flag = os.path.join(WORK, '_stop')
    for item in st['inventory']:
        if os.path.exists(stop_flag):  # [운영] 작업기록\_stop 파일이 있으면 상태 저장 후 멈춤(재시작하면 이어서)
            save_state(proj, st)
            print('[stop flag] 중단', flush=True)
            sys.exit(3)
        rp = item['rel']
        if SHARD and shard_of(rp, SHARD[1]) != SHARD[0]:
            continue  # 다른 조각 몫
        if rp in files and files[rp].get('status') == 'done':
            continue
        # [수정] 앞 파일 검증에서 치환표에 추가된 항목도 이 파일 처리에 쓰도록 매 파일 새로 만든다(예전 표로 처리되던 문제)
        merge_map_add(proj, st)  # 관리자 추가 항목(_map_add.json)
        repl = E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES)
        if rp in selected_out:
            files[rp] = {'kind': 'exclude', 'reason': selected_out[rp], 'status': 'excluded'}
            continue
        kind, reason = classify(item)
        src = os.path.join(root, rp)
        rec = {'kind': kind, 'reason': reason}
        if kind in ('exclude',):
            rec['status'] = 'excluded'
            files[rp] = rec
            continue
        if kind == 'unprocessed' or (kind == 'archive' and not src.lower().endswith('.zip') and not _can_unpack(src)):
            rec['status'] = 'unprocessed'
            files[rp] = rec
            continue
        # 결과 경로 (파일명/폴더명 식별부 치환)
        rp_deid, _ = repl.apply(rp)
        if kind == 'archive' and not src.lower().endswith('.zip'):
            rp_deid += '.zip'
        if os.path.splitext(src)[1].lower() in HEIC_EXT:
            rp_deid += '.jpg'
        vorig = None
        # 치환 후 파일명 충돌 방지(예: 서로 다른 IP가 같은 [내부IP삭제]로 치환)
        _used = {v.get('dst_rel') for k2, v in files.items() if k2 != rp and v.get('dst_rel')}
        _b, _e = os.path.splitext(rp_deid); _k = 2
        while rp_deid in _used or os.path.splitext(rp_deid)[0] + NEW_EXT.get(_e.lower(), _e) in _used:
            rp_deid = '%s_%d%s' % (_b, _k, _e); _k += 1
        # 레거시 Office는 확장자 변경(.doc→.docx 등)
        if kind == 'convert_office':
            base, ext = os.path.splitext(rp_deid)
            newext = NEW_EXT.get(ext.lower(), ext)
            rp_deid = base + newext
        dst = os.path.join(outroot, rp_deid)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmpf = None
        try:
            if kind == 'process_office':
                osrc = src
                if not zipfile.is_zipfile(src):
                    if _is_encrypted_office(src):
                        raise RuntimeError('암호 보호 문서: 비밀번호 없이 열 수 없음(결과에 넣지 않음)')
                    import tempfile as _tf
                    _tdr = _tf.mkdtemp(); tmpf = _tdr
                    _e0 = os.path.splitext(src)[1].lower()
                    osrc = os.path.join(_tdr, 'repaired' + {'.docm': '.docx', '.xlsm': '.xlsx', '.pptm': '.pptx'}.get(_e0, _e0))
                    try:
                        (CONV.convert_xls if _e0.startswith('.xl') else CONV.convert_ppt if _e0.startswith('.pp') else CONV.convert_doc)(src, osrc)
                        if not zipfile.is_zipfile(osrc):
                            raise RuntimeError('not zip')
                    except Exception:
                        raise RuntimeError('손상 파일: 원본도 Office·zip으로 열리지 않음(결과에 넣지 않음)')
                    vorig = osrc
                stt = P.process_office(osrc, dst, repl, image_masker=_office_masker(st))
                if osrc != src:
                    stt['repaired_from_corrupt'] = True
                reproc = lambda r, f, s=osrc, d=dst: P.process_office(s, d, r, image_masker=_office_masker(st), force_mask=f)
            elif kind == 'convert_office':
                if not _HAVE_CONV:
                    raise RuntimeError('conversion-unavailable')
                import tempfile; tmpdir = tempfile.mkdtemp()
                os.makedirs(tmpdir, exist_ok=True)
                ext0 = os.path.splitext(rp)[1].lower()
                tmpf = os.path.join(tmpdir, 'conv' + NEW_EXT[ext0])
                if os.path.exists(tmpf):
                    os.remove(tmpf)
                _cp = _conv_cache_path(proj, rp)
                if os.path.exists(_cp):
                    shutil.copy2(_cp, tmpf)
                else:
                    try:
                        CONV_FN[ext0](src, tmpf)
                    except RuntimeError as _ce:
                        if 'convert-failed' in str(_ce) and "'Microsoft Word'" in str(_ce) and '-2147352567' in str(_ce):
                            raise RuntimeError('손상 파일: Word가 원본을 열 수 없음(손상 가능, 결과에 넣지 않음)')
                        raise
                try:
                    import zipfile as _zf
                    _need = {'.docx': 'word/document.xml', '.xlsx': 'xl/workbook.xml', '.pptx': 'ppt/presentation.xml'}[NEW_EXT[ext0]]
                    with _zf.ZipFile(tmpf) as _z:
                        _ok = _need in _z.namelist()
                except Exception:
                    _ok = False
                if not _ok:
                    raise RuntimeError('convert-mismatch: 변환본 종류가 확장자(%s)와 다름' % NEW_EXT[ext0])
                # 변환된 modern office를 비식별화
                stt = P.process_office(tmpf, dst, repl, image_masker=_office_masker(st))
                stt['converted_from'] = ext0
                reproc = lambda r, f, s=tmpf, d=dst: P.process_office(s, d, r, image_masker=_office_masker(st), force_mask=f)
            elif kind == 'process_pdf':
                import bigpdf as _BP
                if _BP.pages_if_big(src):
                    # 큰 PDF(120쪽+): 쪽 묶음별 처리·검증을 여러 프로세스로 → 합침(묶음마다 화면 검증·수정 완료)
                    stt = _BP.process(proj, st, src, dst, rp, log=lambda s: print(s, flush=True))
                    reproc = None
                else:
                    stt = P.process_pdf(src, dst, repl)
                    reproc = lambda r, f, s=src, d=dst: P.process_pdf(s, d, r)
            elif kind == 'process_image':
                # OCR 기반 식별영역 마스킹
                if not _HAVE_OCR:
                    raise RuntimeError('OCR 없음')
                isrc = src
                if os.path.splitext(src)[1].lower() in HEIC_EXT:
                    import tempfile as _tf
                    _tdh = _tf.mkdtemp(); tmpf = _tdh  # 아래 정리에서 폴더째 지운다
                    isrc = os.path.join(_tdh, 'heic.jpg'); _heic_to_jpg(src, isrc); vorig = isrc
                nb, had = OCRMASK.mask_image_file(isrc, dst, _img_surfaces(st['map']), cache=_IMG_CACHE)
                stt = {'type': 'image', 'img_masked_boxes': nb, 'ocr_text': had}
                if isrc != src:
                    stt['converted_from'] = os.path.splitext(src)[1].lower()
                reproc = lambda r, f, s=isrc, d=dst: OCRMASK.mask_image_file(s, d, _img_surfaces(st['map']))
            elif kind == 'archive':
                zsrc = src
                if not src.lower().endswith('.zip'):
                    import tempfile as _tf
                    _tdz = _tf.mkdtemp()
                    tmpf = _tdz  # 아래 정리에서 폴더째 지운다
                    zsrc = _unpack_to_zip(src, _tdz)
                stt = _process_zip(zsrc, dst, repl, st)
                if zsrc != src:
                    stt['converted_from'] = os.path.splitext(src)[1].lower()
                reproc = lambda r, f, s=zsrc, d=dst: _process_zip(s, d, r, st)
            elif kind == 'process_text':
                stt = process_text_file(src, dst, repl)
                reproc = lambda r, f, s=src, d=dst: process_text_file(s, d, r)
            else:
                raise RuntimeError('처리 방법 없음: %s' % kind)  # 원본을 그대로 결과에 넣지 않는다
            rec.update(stt)
            # [보완] 파일 단위 검증 → 남은 것 고쳐 재처리(최대 3회). 그래도 남으면 결과에서 빼고 미처리
            if _PERFILE and kind == 'process_pdf' and stt.get('chunked'):
                rec['verify'] = {'ok': True, 'tries': stt.get('max_tries', 0), 'visual': True, 'ver': _code_ver(), 'map': map_sig(st['map']),
                                 'notes': ['큰 PDF %d묶음(%d쪽씩) 묶음별 처리·화면 검증 + 합친 뒤 글자 검사' % (stt['chunked'], stt.get('chunk_pages', 0))]}
            elif _PERFILE:
                pol = _policy(st)
                ok, v, tries = PF.verify_and_fix(dst, st, reproc, pol, os.path.splitext(dst)[1].lower(),
                                                 log=lambda s: print(s, flush=True),
                                                 orig=vorig or ((tmpf if kind == 'convert_office' else src) if kind != 'archive' else None))
                st['policy'] = pol.state()
                rec['verify'] = {'ok': ok, 'tries': tries, 'visual': bool(v and (v['visual'] or tries or pol.want_visual(os.path.splitext(dst)[1].lower()))),
                                 'ver': _code_ver(), 'map': map_sig(st['map'])}  # 처리·검증에 쓴 코드 판본·치환표 지문(최종 관문이 둘 다 같으면 건너뜀)
                if v and v.get('notes'):
                    rec['verify']['notes'] = v['notes']
                if not ok:
                    rec['verify']['left'] = {k: [str(x)[:160] for x in v[k][:6]] for k in ('text', 'visual', 'media', 'errors', 'orig') if v.get(k)}
                    raise RuntimeError('검증 실패: ' + '; '.join('%s %d' % (k, len(v[k])) for k in ('text', 'visual', 'media', 'errors', 'orig') if v.get(k)))
            rec['status'] = 'done'
            rec['dst_rel'] = rp_deid
        except Exception as e:
            if kind == 'archive' and 'password required' in str(e):
                e = RuntimeError('암호 보호 문서: 압축 안 파일이 암호로 보호됨(결과에 넣지 않음)')
            elif re.search(r'broken data stream|unrecognized data stream|cannot identify image file|Bad CRC-32 for file', str(e)):
                e = RuntimeError('손상 파일: 문서 속 그림이 손상되어 읽을 수 없음(검사·가림 불가, 결과에 넣지 않음)')
            rec['status'] = 'error'
            rec['error'] = str(e)[:200]
            if str(e).startswith(('손상 파일', '암호 보호 문서')):
                rec['status'] = 'unprocessed'; rec['reason'] = str(e)[:200]  # 원본부터 열리지 않는 파일 → 미처리(사유 기록)
            # 처리 도중 실패한 파일이 결과 폴더에 반쯤 남지 않게 지운다
            try:
                if os.path.exists(dst):
                    os.remove(dst)
            except OSError:
                pass
        if tmpf:
            try:
                if os.path.isdir(tmpf):
                    shutil.rmtree(tmpf, ignore_errors=True)
                else:
                    os.remove(tmpf)
            except OSError:
                pass
        files[rp] = rec
        done += 1
        try:
            with open(os.path.join(WORK, proj, '_progress.log'), 'a', encoding='utf-8') as _pf:
                _pf.write('%s %s %s tries=%s %s\n' % (time.strftime('%H:%M:%S'), rec.get('status'), rp[-90:],
                          (rec.get('verify') or {}).get('tries'), (rec.get('error') or '')[:120]))
        except OSError:
            pass
        # [검증 강화] 5개마다 최근 5개를 최신 치환표로 다시 전부 검증, 10개마다 원본·결과 나란히 비교 이미지
        if _PERFILE and rec.get('status') == 'done':
            rt = st.setdefault('_rt', {}); recent = rt.setdefault('recent', [])
            recent.append((rp, dst, (_conv_cache_path(proj, rp) if kind == 'convert_office'
                                     else None if ((kind == 'archive' and not src.lower().endswith('.zip')) or vorig) else src)))
            if len(recent) % 5 == 0:
                _checkpoint5(proj, st, recent[-5:])
            if len(recent) % 10 == 0:
                _checkpoint10(proj, st, recent[-10:], len(recent))
        if done % 10 == 0:
            save_state(proj, st)
        if limit and done >= limit:
            break
    st['phase'] = 'process_partial' if (limit and done >= limit) else 'process_done'
    save_state(proj, st)
    return done

# Phase 5: verify
def phase_verify(proj, st):
    r"""결과 파일에서 원본 literal 잔존 검사(샘플/전수)."""
    outroot = os.path.join(DEID, proj)
    repl = E.ReplMap(literals=st['map'], regexes=[])
    # 회사/인명/사이트 literal만 검사(치환되었어야 하는 것)
    check_terms = [k for k, v in st['map'].items()
                   if not v.startswith('[')]
    leftovers = {}
    checked = 0
    for item in st['inventory']:
        rp = item['rel']
        rec = st['files'].get(rp)
        if not rec or rec.get('status') != 'done':
            continue
        dst_rel = rec.get('dst_rel', rp)
        dst = os.path.join(outroot, dst_rel)
        ext = item['ext']
        txt = ''
        if ext in OFFICE:
            txt = P.extract_office_text(dst)
        elif ext in PDF:
            txt = P.extract_pdf_text(dst, max_pages=20)
        elif ext in {'.txt', '.csv', '.html', '.htm', '.xml'}:
            try:
                with open(dst, 'r', encoding='utf-8', errors='replace') as f:
                    txt = f.read()
            except Exception:
                txt = ''
        if not txt:
            continue
        checked += 1
        for term in check_terms:
            if term and term in txt:
                leftovers.setdefault(term, []).append(dst_rel)
    st['verify'] = {'checked': checked,
                    'leftover_terms': {k: v[:5] for k, v in leftovers.items()},
                    'leftover_count': len(leftovers)}
    st['phase'] = 'verify_done'
    save_state(proj, st)
    return st['verify']

def main():
    proj = sys.argv[1]
    phase = sys.argv[2] if len(sys.argv) > 2 else 'all'
    st = load_state(proj)
    if phase in ('all', 'inventory') and not st.get('inventory'):
        phase_inventory(proj, st)
    if phase in ('all', 'map') and not st.get('map'):
        phase_map(proj, st)
    if phase in ('all', 'process'):
        phase_process(proj, st)
    if phase in ('all', 'verify'):
        phase_verify(proj, st)
    print(json.dumps({'proj': proj, 'phase': st.get('phase'),
                      'map_literals': len(st.get('map') or {}),
                      'inv': len(st.get('inventory') or []),
                      'verify': st.get('verify')}, ensure_ascii=False))

try:
    _code_ver()
except Exception:
    pass

if __name__ == '__main__':
    main()
