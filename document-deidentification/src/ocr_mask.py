"""[그림 속 글자 가리기] OCR(RapidOCR)로 글자 상자를 찾고, 식별정보에 해당하는 상자만 검게 가린다.
시험값·필드명·일반 화면 글자는 그대로 둔다. 로고 대조, OCR 오독(글자 혼동) 대응, 결과 캐시 포함.
"""
import os, re, io, hashlib
import deid_config as _C
import numpy as np
from PIL import Image, ImageDraw

_OCR = None
def _ko_kwargs():
    try:
        import rapidocr_onnxruntime as _r
        d = os.path.join(os.path.dirname(_r.__file__), 'models')
        m, k = os.path.join(d, 'korean_PP-OCRv4_rec_mobile.onnx'), os.path.join(d, 'korean_dict.txt')
        if os.path.exists(m) and os.path.exists(k):
            print('[ocr] rec=korean', flush=True)
            return {'rec_model_path': m, 'rec_keys_path': k}
    except Exception:
        pass
    print('[ocr] rec=default(ch/en)', flush=True)
    return {}

def _patch_det_cap():
    cap = float(os.environ.get('DEID_DET_CAP', '2') or 0)
    if cap <= 0:
        return
    try:
        import rapidocr_onnxruntime.ch_ppocr_det.utils as _DU
    except Exception:
        return
    if getattr(_DU.DetPreProcess, '_deid_cap', None):
        return
    _orig = _DU.DetPreProcess.resize

    def resize(self, img):
        h, w = img.shape[:2]
        if self.limit_type != 'max' and 0 < min(h, w) < self.limit_side_len and float(self.limit_side_len) / min(h, w) > cap:
            import cv2
            rh = max(32, int(round(h * cap / 32) * 32)); rw = max(32, int(round(w * cap / 32) * 32))
            try:
                return cv2.resize(img, (rw, rh))
            except Exception:
                return None
        return _orig(self, img)
    _DU.DetPreProcess.resize = resize
    _DU.DetPreProcess._deid_cap = cap
    print('[ocr] det upscale cap=%g' % cap, flush=True)


class _RemoteOCR:
    def __init__(self, addr, key):
        h, p = addr.rsplit(':', 1)
        self.addr = (h, int(p)); self.key = key.encode(); self.c = None
        import threading
        self.lock = threading.Lock()

    def __call__(self, a, use_cls=False):
        from multiprocessing.connection import Client
        import time as _t
        a = np.ascontiguousarray(a)
        with self.lock:
            last = None
            for attempt in range(12):  # 서버 재시작 중이면 최대 약 1분 기다린다
                try:
                    if self.c is None:
                        self.c = Client(self.addr, authkey=self.key)
                    self.c.send(('ocr', a))
                    st, r = self.c.recv()
                    break
                except (EOFError, ConnectionError, OSError) as ex:
                    last = ex
                    try:
                        if self.c is not None:
                            self.c.close()
                    except Exception:
                        pass
                    self.c = None; _t.sleep(5)
            else:
                raise RuntimeError('OCR 서버 연결 실패: %s' % str(last)[:80])
        if st != 'ok':
            raise RuntimeError('OCR 서버 오류: %s' % r)
        return r, None


def _get_ocr():
    global _OCR
    if _OCR is None and not os.environ.get('DEID_OCR_SERVER') and os.environ.get('DEID_OCR_NO_SERVER') != '1':
        # 점검 도구: 실행 중인 공용 서버가 있으면 그것을 쓴다(GPU 메모리를 따로 잡지 않게)
        try:
            from multiprocessing.connection import Client
            import json as _json
            _sj = _json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '_ocr_server.json'), encoding='utf-8'))
            Client(('127.0.0.1', int(_sj['port'])), authkey=_sj['key'].encode()).close()
            os.environ['DEID_OCR_SERVER'] = '127.0.0.1:%d' % int(_sj['port']); os.environ['DEID_OCR_AUTH'] = _sj['key']
        except Exception:
            pass
    if _OCR is None and os.environ.get('DEID_OCR_SERVER'):
        _OCR = _RemoteOCR(os.environ['DEID_OCR_SERVER'], os.environ.get('DEID_OCR_AUTH', ''))
        print('[ocr] device=server %s' % os.environ['DEID_OCR_SERVER'], flush=True)
        return _OCR
    if _OCR is None:
        from rapidocr_onnxruntime import RapidOCR
        _patch_det_cap()
        if os.environ.get('DEID_OCR_CUDA') == '1':
            try:
                import onnxruntime as ort
                if hasattr(ort, 'preload_dlls'):
                    ort.preload_dlls()
                _Base = ort.InferenceSession

                class _IS(_Base):
                    def __init__(self, path, sess_options=None, providers=None, provider_options=None, **kw):
                        if providers:
                            fixed = []
                            for p in providers:
                                if isinstance(p, tuple) and p[0] == 'CUDAExecutionProvider':
                                    o = dict(p[1]); o.update(gpu_mem_limit=int(os.environ.get('DEID_GPU_MEM_MB', '3072')) * 1024 * 1024)
                                    if os.environ.get('DEID_CUDNN_HEUR') == '1':
                                        o.update(cudnn_conv_algo_search='HEURISTIC', arena_extend_strategy='kSameAsRequested')
                                    p = (p[0], o)
                                fixed.append(p)
                            providers = fixed
                        super().__init__(path, sess_options, providers=providers, provider_options=provider_options, **kw)
                ort.InferenceSession = _IS
                import sys as _sys
                for _mn, _m in list(_sys.modules.items()):
                    if _mn.startswith('rapidocr_onnxruntime') and getattr(_m, 'InferenceSession', None) is _Base:
                        _m.InferenceSession = _IS
                if 'CUDAExecutionProvider' not in ort.get_available_providers():
                    raise RuntimeError('CUDAExecutionProvider 없음')
                _OCR = RapidOCR(det_use_cuda=True, cls_use_cuda=True, rec_use_cuda=True, rec_batch_num=32, **_ko_kwargs())
                prov = _OCR.text_det.infer.session.get_providers()
                print('[ocr] device=%s' % ('cuda' if 'CUDAExecutionProvider' in prov else 'cpu(!)'), flush=True)
            except Exception as e:
                print('[ocr] device=cpu (cuda 실패: %s)' % str(e)[:120], flush=True)
        if _OCR is None:
            _OCR = RapidOCR(rec_batch_num=32, **_ko_kwargs())
            if os.environ.get('DEID_OCR_CUDA') != '1':
                print('[ocr] device=cpu', flush=True)
        _raw = _OCR
        # [속도] 화면·문서 그림은 바로 선 글자 → 각도 분류(cls) 생략
        _OCR = lambda a, _r=_raw: _r(a, use_cls=False)
    return _OCR

# 식별 패턴
RE_IP = re.compile(r'\b(?:10|172|192|198|127)\.\d{1,3}\.\d{1,3}\.\d{1,3}')
RE_IP2 = re.compile(r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}')
RE_EMAIL = re.compile(r'(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
RE_MAC = re.compile(r'(?:[0-9A-Fa-f]{2}[:\-]){5}[0-9A-Fa-f]{2}')
# 호스트/머신명 패턴(이 데이터셋 특성): 대문자+숫자 조합, DESKTOP-, 서버 접미사 등
RE_HOST = re.compile(
    r'(DESKTOP-[A-Z0-9]+'
    r'|LAPTOP-[A-Z0-9]+'
    r'|[A-Za-z][A-Za-z0-9]*-PC'
    r'|admin-[0-9a-fA-F]{4,}'
    r'|dong-[0-9a-fA-F]{4,}'
    r'|[A-Z]{3,}\d{2,}'
    r'|[A-Za-z0-9]*(?:SRV|SVR|VAL|FAC|HANA|WAS|WEB|APP|BIOSTAT|MFCS)[A-Za-z0-9]*'
    r'|Dong-?A[_\-][A-Za-z0-9]+'
    r')')
RE_HOST_WORD = re.compile(r'^(?:(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z][A-Z0-9]*[A-Z])[A-Z0-9]{5,}|[A-Z][a-z]+-[A-Z0-9]+)$')

RE_HOST_LABEL = re.compile(r'(?i)(?:(?:time\s*server|ntp\s*server|dns\s*server|server\s*name|host\s*name|hostname|full\s*computer\s*name|'
                           r'computer\s*name|fqdn|domain\s*name|서버\s*(?:이름|명)|호스트\s*(?:이름|명)|컴퓨터\s*이름)\s*[:：]?'
                           r'|(?:domain|workgroup|서버|호스트|도메인|작업\s*그룹)\s*[:：])'
                           r'\s*([A-Za-z0-9][A-Za-z0-9.\-_]{3,})')


def host_label_hit(t):
    for m in RE_HOST_LABEL.finditer(t or ''):
        v = m.group(1)
        if re.fullmatch(r'(?i)(?:prod|dev|test|qa|stg|stage|uat|bak|backup)[-_]?\d{0,2}', v.strip('.')):
            continue
        if len(re.findall(r'[A-Za-z]', v)) >= 2 and (re.search(r'\d', v) or '.' in v.strip('.')):
            return True
    return False


RE_URL = re.compile(r'\b(?:https?|ftp)://[^\s]+', re.I)
RE_DOMAIN = re.compile(
    r'\b(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.){1,10}'
    r'(?:com|net|org|co\.kr|or\.kr|go\.kr|kr|io|biz|info|local|internal)'
    r'(?:[/:][^\s]*)?', re.I)

RE_IP_NODOT = re.compile(r'(?<!\d)(?:19[28]168\d{2,6}|172(?:1[6-9]|2\d|3[01])\d{2,6})(?!\d)')
RE_IP_CTX = re.compile(r'(?i)(?:\bI\s?P(?:V4)?\b|1PV4|IP주소|IP\s*:|서버\s*IP|PC)\D{0,6}(\d{8,12})(?!\d)')


def ip_nodot(t):
    t = re.sub(r'(?<!\d)0\d(?:\s*[,，]\s*0\d){2,}(?!\d)', ' ', t or '')
    tn = re.sub(r'(?<=\d)[\s,]+(?=\d)', '', t or '')
    if RE_IP_NODOT.search(tn):
        return True
    m = RE_IP_CTX.search(tn)
    return bool(m and not m.group(1).startswith('255'))  # 서브넷 마스크(255255255...)는 제외


_EXACT_SURF = set()


def img_surfaces(mp):
    out = []
    for k, v in (mp or {}).items():
        if not v:
            continue
        if str(v).startswith('['):
            if len(k) >= 4:
                out.append(k)
                _EXACT_SURF.add(k)  # 이런 값은 정확(공백 무시) 일치만 — 1글자 차이 회사명 비교에는 쓰지 않는다
        elif len(k) >= 2:
            out.append(k)
    _CO_WORDS.update(company_words(mp))
    return out


_GENERIC_CO_WORDS = set('''pharm pharma pharmaceutical pharmaceuticals information holdings holding group company corp corporation
inc ltd limited korea global bio biologics bioscience biosciences science sciences technology technologies tech service services
system systems solution solutions data center lab labs laboratory laboratories international industrial industries electronics
chemical chemicals medical healthcare life lifesciences network networks software consulting partners partner the and campus
factory plant research institute hospital university foods food cosmetics logistics engineering energy materials
ingredient ingredients regulatory analytics drug drugs market markets identity parts machine machinery quality clinical products
product packing packaging trading diagnostics therapeutics instrument instruments equipment scientific biotech biopharma vaccine
vaccines medicine medicines health care standard standards process control management development manufacturing supply supplies
european american national korean asia pacific united general advanced digital smart total value label operation'''.split())
_GENERIC_CO_WORDS |= set('''glass amino abogados advisers aircraft allergy allied amplified analgesic antibiotic banking biobank
biochemical bioengineering biology biomedical bioprocess biosensors biosystems biotechnology bottlers brilliant brother camphor
carton cartoner ceramic ceramics cereals charioteer chemic chemistry citrus cobalt collaborating committee concord corpora cubist
disorder diversity dream electric electro electron emerald emulsion enterprises enzyme ferro flavine flexion forestry fortune frisk
granules harvest hetero hormone imperial impex informatics infotech innovation insurance interna internation investments kingdom
labeler labware laser liaison lichen lipoid livedo marine micron microsystem motor neuroscientists northeast oceanic oleochemicals
optical optima organics overseas oyster peptide peptides petrochemical pharmacy physio polyethylene polymer proactive quest
radiometer reaction royal saint sales savant scion securities shady silicas stellar stimulus sunny surgical swords synergy techno
television tempus tenofovir textile titan tobacco treasure trench welding wellness western'''.split())
_CO_WORDS = set()


RE_HOLDINGS = re.compile(r'[가-힣]{1,10}홀딩스|' + _C.regex('ocr_misread_regex'))


def company_words(mp):
    try:
        import mapfix as _MFw
        _rmw = {x.lower() for x in _MFw.REMOVED}
        _enw = lambda w: _MFw._en_word(w) or w.lower() in _rmw
    except Exception:
        _enw = lambda w: False
    ws = {}
    for k, v in (mp or {}).items():
        if not str(v).startswith('회사') or not k or not k.isascii():
            continue
        parts = re.split(r'[\s\-_.,&()]+', k)
        if len(parts) < 2:
            continue
        for p in parts:
            if len(p) >= 5 and p.isalpha() and p.lower() not in _GENERIC_CO_WORDS and not _enw(p):
                ws.setdefault(p.lower(), str(v))
    return ws


def co_word_hit(t, words):
    return bool(words) and any(w.lower() in words for w in re.findall(r'[A-Za-z]{5,}', t or ''))


def build_text_matcher(repl_literals):
    r"""repl_literals(회사/사이트 원본표면형)도 이미지 텍스트 매칭에 포함."""
    return img_surfaces(repl_literals)

# [보완 6a] 과잉 가림 예외 목록
RE_SAFE_NUM = re.compile(
    r'^[\s\d.,:;/%\-+()\[\]~xX×*#]*'
    r'(?:[KMGTP]i?B|[KMGT]?bps|[KMG]Hz|MB/s|GB/s|ms|sec|min|hr|EA|ea|rpm|℃|°C|ppm|ppb|mL|ml|mg|kg|nm|mm|cm|um|μm|V|W|A|%)?'
    r'[\s\d.,:;/%\-+()]*$', re.I)
SAFE_WORDS = set("""
NTFS FAT FAT16 FAT32 EXFAT REFS HFS EXT3 EXT4 XFS OK PASS PASSED FAIL FAILED NG N/A NA YES NO TRUE FALSE
ON OFF NONE NULL ENABLE ENABLED DISABLE DISABLED START STOP STARTED STOPPED RUNNING ONLINE OFFLINE
SUCCESS SUCCEEDED ERROR WARNING INFO DEBUG CPU RAM HDD SSD NVME USB LAN WAN TCP UDP IP HTTP HTTPS DNS
DHCP NTP SMTP FTP SFTP SSH SQL RAID BIOS UEFI UTC GMT KST AM PM IPV4 IPV6 TOTAL FREE USED SIZE
VERSION VALUE VALUES VALID VALIDATION VALIDATED APPLY APPLIED APPLICATION APPLICATIONS WEBSITE
CANCEL SAVE CLOSE OPEN EDIT DELETE APPLYALL NEXT BACK FINISH HELP FILE VIEW TOOLS WINDOW DATE TIME
GB MB KB TB BYTES PDF DOCX XLSX CSV LOG TXT EXE DLL ZIP JPG PNG BMP TIF TIFF
""".split())
_SAFE_SPLIT = re.compile(r'[\s,;:/()\[\]|]+')

_UI_WORDS3 = set("""
이메일 이름은 이력서 이전값 이후에 이상무 이상값 이용자 이동중 최대값 최소값 최종본 최근값 최신화 최적화 최종값
정상적 정보팀 정상임 정렬순 정의서 정기적 정산서 정확도 정상값 정지됨 정보창 강제로 조회수 조건식 조건부 조회중 조회됨
장비명 장비별 장애시 장비군 임시로 임계값 임시저 한국어 한글판 한계값 오류율 오류시 오전중 오류코 오류명 오류내 서버명
서명란 서비스 서명자 서브넷 서버측 신규로 신뢰성 신청서 신규등 권한명 권한별 안정성 안내문 안전성 송신중 송신함 송수신
조치함 장소명 서식명 오프라 최대치 최소치 정밀도 이력관 조회기 한도값 신청자 서명일 승인자 송신일 조작자 강도값 장비코
이중화 이관시 이상치 이력서 이행중 이벤트 이미지 이용률 이전에 이후로 정합성 정상화 정의된 조회일 조건값 장애율 임시값
한도액 오류건 서버군 신규건 권한자 안전성 송장번 황반변 최초값 최종일 박스수 강제종 홍보용 윤리성 조직도 정보화
""".split())
_ID_SUBSTR_LOWER = ['http', 'www.'] + [x.lower() for x in _C.get('id_substrings', [])]
RE_PHONE = re.compile(r'(?:^|[^\d\-])0\d{1,2}[\-\s.)]\s?\d{3,4}[\-\s.]\d{4}(?!\d)(?![\-.]\d)')

def _is_safe_text(t):
    if RE_PHONE.search(t):
        return False
    if RE_SAFE_NUM.match(t):
        return True
    words = [w.strip('.-_*') for w in _SAFE_SPLIT.split(t) if w.strip('.-_*')]
    if not words:
        return True
    return all(w.upper() in SAFE_WORDS or RE_SAFE_NUM.match(w) for w in words)

def ocr_rot(ocr, a, first=None):
    r"""[보완] 회전 대응 OCR. 세로로 선 글자 상자가 많으면(가로로 돌려 스캔한 쪽 등) 90°·270° 돌려 다시 읽고
    원래 좌표로 되돌려 합친다. 반환 [(box, txt, score)] — box는 원래 그림 좌표.
    """
    r0 = first if first is not None else (ocr(a)[0] or [])
    nv = nh = 0
    for box, t, s in r0:
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if h > 1.8 * w and h > 20:
            nv += 1
        elif w > 1.8 * h:
            nh += 1
    if nv < 3 or nv < 0.3 * (nv + nh):
        return list(r0)
    H, W = a.shape[:2]
    best, best_sc = None, -1
    for k in (1, 3):
        b = np.ascontiguousarray(np.rot90(a, k))
        try:
            rk = ocr(b)[0] or []
        except Exception:
            rk = []
        sc = sum(s for _, _, s in rk if s > 0.7)
        if sc > best_sc:
            best, best_sc, bk = rk, sc, k
    out = [x for x in r0 if not (lambda xs, ys: (max(ys) - min(ys)) > 1.8 * (max(xs) - min(xs)))([p[0] for p in x[0]], [p[1] for p in x[0]])]
    for box, t, s in (best or []):
        pts = []
        for x_, y_ in box:
            if bk == 1:
                pts.append([W - 1 - y_, x_])
            else:
                pts.append([y_, H - 1 - x_])
        out.append((pts, t, s))
    return out


def _lev_le1(a, b):
    r"""편집 거리 1 이하인지(빠른 판정)."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = 0
    while i < la and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] if la == lb else a[i:] == b[i + 1:]


_ASCII_ORG = None


_FUZZY_BENIGN = {'eduinfo', 'building', 'buildings', 'handover', 'userinfo', 'iteminfo', 'datainfo', 'baseinfo',
                 'mainform', 'mainforms', 'maininfo', 'saleinfo', 'mainfo'}
_FUZZY_EXACT_ONLY = {x.lower() for x in _C.get('fuzzy_exact_only', [])}


def ascii_org_fuzzy(t, surfaces=()):
    global _ASCII_ORG
    if _ASCII_ORG is None:
        names = set()
        try:
            import detect as _D2
            for rep, al in _D2.KNOWN_ORG_GROUPS:
                for x in [rep] + al:
                    x2 = re.sub(r'[^a-z0-9]', '', x.lower())
                    if x.isascii() and len(x2) >= 6:
                        names.add(x2)
        except Exception:
            pass
        names |= {k for k in _ID_SUBSTR_LOWER if len(k) >= 6 and k.isalnum()}
        names -= _FUZZY_EXACT_ONLY
        _ASCII_ORG = names
    cand = set(_ASCII_ORG) | _surf(surfaces)['ascii6']
    for tok in re.findall(r'[A-Za-z0-9.\-]{5,}', t):
        tk = re.sub(r'[^a-z0-9]', '', tok.lower())
        if len(tk) < 5 or tk in _FUZZY_BENIGN:
            continue
        for n in cand:
            if len(n) < 6:
                continue
            if n in _FUZZY_EXACT_ONLY:
                if tk == n:
                    return True
                continue
            if tk == n or _lev_le1(tk, n):
                return True
            if n in tk:
                return True
            if len(n) >= 7 and len(tk) >= 5 and len(tk) >= 0.6 * len(n) and n.startswith(tk):
                return True
            # 부분 창 비교는 토큰 길이가 이름과 비슷할 때만(깨진 긴 OCR 문자열 속 우연 일치 방지)
            if len(n) < len(tk) <= len(n) + 3 and any(_lev_le1(tk[i:i + len(n)], n) for i in range(0, len(tk) - len(n) + 1)):
                return True
    return False


_SURF_CACHE = {}
_CONF_TR = str.maketrans({'0': 'O', '1': 'I', 'l': 'I', '|': 'I', '!': 'I', '5': 'S', '$': 'S', '8': 'B', '2': 'Z', '6': 'G'})


def conf_norm(s):
    return s.translate(_CONF_TR).upper()


def conf_short_keys(keys):
    return {conf_norm(s) for s in keys if s and s.isascii() and 3 <= len(s) <= 5 and re.fullmatch(r'[A-Za-z0-9]+', s) and re.search(r'[A-Za-z]', s)}


def conf_hit(t, cs):
    return bool(cs) and any(conf_norm(tok) in cs for tok in re.findall(r'[A-Za-z0-9|$!]+', t)
                            if 3 <= len(tok) <= 5 and len(re.findall(r'[A-Za-z]', tok)) >= 2)


def _surf(surfaces):
    r"""[속도] 치환표 표면형 목록을 미리 컴파일(줄마다 수천 개를 하나씩 비교하지 않게). 같은 목록 객체는 재사용."""
    key = (id(surfaces), len(surfaces), surfaces[0] if surfaces else None, surfaces[-1] if surfaces else None)
    c = _SURF_CACHE.get(key)
    if c is None:
        ss = sorted({s for s in surfaces if s}, key=len, reverse=True)
        ns = sorted({s.replace(' ', '') for s in ss if len(s.replace(' ', '')) >= 2}, key=len, reverse=True)
        try:
            import engine as _Ew
            risky = {s for s in ns if re.fullmatch(r'[A-Za-z]{5,}', s) and _Ew._inword_risky(s.lower())}
        except Exception:
            risky = set()
        numk = {s for s in ns if re.fullmatch(r'\d+(?:\.\d+)+', s)}
        ss_rx = [s for s in ss if s.replace(' ', '') not in risky and s.replace(' ', '') not in numk]
        ns_rx = [s for s in ns if s not in risky and s not in numk]
        ci_l = sorted({s for s in ns if s.isascii() and len(s) >= 5 and re.search(r'[A-Za-z]', s) and s not in risky}, key=len, reverse=True)
        ci_s = sorted({s for s in ns if s.isascii() and 2 <= len(s) <= 4 and re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', s)}, key=len, reverse=True)
        _ci = (['(?:%s)' % '|'.join(re.escape(s) for s in ci_l)] if ci_l else []) + \
              ([r'(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])' % '|'.join(re.escape(s) for s in ci_s)] if ci_s else []) + \
              ([r'(?<![A-Za-z])(?:%s)(?![A-Za-z])' % '|'.join(re.escape(s) for s in sorted(risky, key=len, reverse=True))] if risky else []) + \
              ([r'(?<![\d.])(?:%s)(?!\.?\d)' % '|'.join(re.escape(s) for s in sorted(numk, key=len, reverse=True))] if numk else [])
        c = {'rx': re.compile('|'.join(re.escape(s) for s in ss_rx)) if ss_rx else None,
             'rx_ns': re.compile('|'.join(re.escape(s) for s in ns_rx)) if ns_rx else None,
             'rx_ci': re.compile('|'.join(_ci), re.I) if _ci else None,
             'conf_short': conf_short_keys(ns),
             'ascii6': {re.sub(r'[^a-z0-9]', '', s.lower()) for s in ss if s.isascii() and len(s) >= 6 and s not in _EXACT_SURF
                        and s.replace(' ', '') not in risky},
             'kor4': [s.replace(' ', '') for s in ss if len(s) >= 4 and not s.isascii() and s not in _EXACT_SURF],
             'name_tails': {s[1:] for s in ss if re.fullmatch(r'[가-힣]{3}', s)}}
        c['k4idx'] = _kor4_index(c['kor4'] + _KNOWN_KOR4)
        if len(_SURF_CACHE) > 50:
            _SURF_CACHE.clear()
        _SURF_CACHE[key] = c
    return c


def _kor4_index(words):
    exact, masks, lens = set(), set(), set()
    for s in words:
        if not s:
            continue
        exact.add(s); lens.add(len(s))
        for i in range(len(s)):
            masks.add((len(s), s[:i] + '\x00' + s[i + 1:]))
    return sorted(lens), exact, masks


def _kor4_hit(tn, idx):
    lens, exact, masks = idx
    n = len(tn)
    for L in lens:
        if L > n + 1:
            break
        for i in range(0, max(0, n - L) + 1):
            if tn[i:i + L] in exact:
                return True
        # 1글자 차이는 줄 길이가 표면형과 비슷할 때만(예전 규칙과 같게)
        if n > L + 2 or n < L - 1:
            continue
        for i in range(0, max(0, n - L) + 1):
            w = tn[i:i + L]
            if len(w) != L:
                continue
            for j in range(L):
                if (L, w[:j] + '\x00' + w[j + 1:]) in masks:
                    return True
    return False


def _surf_in(t, surfaces):
    rx = _surf(surfaces)['rx']
    return bool(rx and rx.search(t))


RE_ID_NAME = re.compile(r'(?<![\dA-Za-z])[A-Za-z]?\d{6,8}\s*[,，]\s*[김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예경봉][가-힣]{1,2}(?![가-힣])')


_RE_USER_LABEL = re.compile(r'(?i)(?<![A-Za-z])(?:User(?:\s*ID)?|Login(?:\s*ID)?|사용자\s*ID|사번)\s*[:：]?\s*([A-Za-z]{0,2}[0-9oOlIsSzZ]{5,10})(?![A-Za-z0-9])')


class _UserLabel:
    def search(self, t):
        for m in _RE_USER_LABEL.finditer(t):
            if sum(c.isdigit() for c in m.group(1)) >= 4:
                return m
        return None


RE_USER_LABEL = _UserLabel()
_OCR_ID_TR = str.maketrans({'o': '0', 'O': '0', 'l': '1', 'I': '1', '|': '1', 'i': '1', 's': '5', 'S': '5', 'z': '2', 'Z': '2'})
_ID_NORM_CACHE = {}


def _id_norm(s):
    return re.sub(r'[^0-9A-Za-z]', '', s).translate(_OCR_ID_TR).upper()


def ocr_id_hit(t, surfaces):
    r"""치환표의 사번·ID(영문 0~2자 + 숫자 5자 이상) 값을 OCR 글자 혼동을 무시하고 찾는다."""
    if not surfaces:
        return False
    key = id(surfaces)
    ks = _ID_NORM_CACHE.get(key)
    if ks is None:
        try:
            src = surfaces.keys() if isinstance(surfaces, dict) else surfaces
        except Exception:
            src = []
        ks = {_id_norm(k) for k in src if isinstance(k, str) and re.fullmatch(r'[A-Za-z]{0,2}\d{5,10}', k.strip())}
        if len(_ID_NORM_CACHE) > 50:
            _ID_NORM_CACHE.clear()
        _ID_NORM_CACHE[key] = ks
    return ocr_id_hit_set(t, ks)


def id_norm_set(keys):
    return {_id_norm(k) for k in keys if isinstance(k, str) and re.fullmatch(r'[A-Za-z]{0,2}\d{5,10}', k.strip())}


def ocr_id_hit_set(t, ks):
    if not ks:
        return False
    for tok in re.findall(r'[A-Za-z0-9oOlI|]{6,12}', t):
        if _id_norm(tok) in ks:
            return True
    return False


def _is_identifier(text, surfaces, extra_terms):
    t = text.strip()
    if not t:
        return False
    if t.isascii() and ascii_org_fuzzy(t, surfaces):
        return True
    if re.search(r'(?<![\d-])\d{3}\s?-\s?\d{2}\s?-\s?\d{5}(?![\d-])', t):  # 사업자등록번호
        return True
    if RE_NAME_TITLE.search(t):
        return True
    if RE_ID_NAME.search(t):
        return True
    if RE_USER_LABEL.search(t):
        return True
    if ocr_id_hit(t, surfaces):  # 사번·ID의 OCR 글자 혼동(o↔0, l/I↔1)까지 치환표와 대조
        return True
    if RE_IP.search(t) or RE_EMAIL.search(t) or RE_MAC.search(t):
        return True
    if ip_nodot(t):
        return True
    if RE_URL.search(t) or RE_DOMAIN.search(t):
        return True
    if host_label_hit(t):
        return True
    t_nospace = re.sub(r'\s*\.\s*', '.', t)
    if RE_IP2.search(t_nospace):
        m = RE_IP2.search(t_nospace)
        parts = m.group(0).split('.')
        if len(parts) == 4 and all(p.isdigit() and int(p) <= 255 for p in parts):
            return True
    mfz = re.match(r'^(10|127|172|192)\.[\d.]{3,}$', t_nospace)
    if mfz:
        digitgroups = [g for g in t_nospace.split('.') if g.isdigit()]
        if 3 <= len(digitgroups) <= 4 and 6 <= sum(len(g) for g in digitgroups) <= 12:
            return True
    # 4옥텟 IP 비슷(사설 아니어도 머신목록이면)
    if RE_IP2.search(t) and ('.' in t):
        m = RE_IP2.search(t)
        parts = m.group(0).split('.')
        if all(p.isdigit() and int(p) <= 255 for p in parts):
            return True
    # [보완 6a] 숫자·단위·파일시스템명·판정·일반 화면 문구만으로 된 박스는 가리지 않는다
    # (IP/이메일/MAC/URL/도메인은 위에서 이미 판정됨. 치환표·회사명 표면형은 아래에서 계속 검사)
    if RE_PHONE.search(t):
        return True
    tl = t.lower().replace(' ', '')
    if any(k in tl for k in _ID_SUBSTR_LOWER):
        return True
    if _is_safe_text(t) and not _surf_in(t, surfaces):
        return False
    if RE_HOST.search(t):
        return True
    # 단독 토큰이 호스트명스러운 경우(공백 없는 영숫자 4+ 전부 대문자/숫자)
    tok = t.strip() if ' ' not in t.strip() else ''
    if len(tok) >= 4 and RE_HOST_WORD.match(tok):
        return True
    if _surf_in(t, surfaces):
        return True
    for s in extra_terms:
        if s and s in t:
            return True
    if any(k in t.replace(' ', '') for k in _LOGO_TERMS):
        return True
    for s in _KNOWN_SURFACES + EXTRA_SITE_TERMS:
        if s in t:
            if len(s) <= 4 and s.isascii() and not re.search(r'(?<![A-Za-z])' + re.escape(s) + r'(?![A-Za-z])', t):
                continue
            return True
    core = re.sub(r'[\s\W_]+', '', t)
    if re.fullmatch(r'[가-힣]{3}', core) and core[1:] in _surf(surfaces)['name_tails']:
        return True
    if core.endswith('님'):
        core = core[:-1]
    if re.fullmatch(r'[김이박최정강조윤장임한오서신권황안송류홍][가-힣]{2}', core) and core not in _UI_WORDS3 \
            and core[-1] not in '값률율별란팀실':
        return True
    tn = re.sub(r'\s+', '', t)
    sc_ = _surf(surfaces)
    if sc_['rx_ns'] is not None and sc_['rx_ns'].search(tn):
        return True
    if sc_.get('rx_ci') is not None and sc_['rx_ci'].search(tn):
        return True
    if conf_hit(t, sc_.get('conf_short')):
        return True
    if co_word_hit(t, _CO_WORDS):
        return True
    if RE_HOLDINGS.search(tn):
        return True
    if len(tn) > 30:
        return False  # 1글자 차이 비교는 줄 길이가 표면형과 비슷할 때만 의미가 있다
    return _kor4_hit(tn, sc_['k4idx'])

# [보완] 치환표에 아직 없어도 이미지에서 가릴 알려진 회사명·사업장명
try:
    import detect as _D
    _KNOWN_SURFACES = sorted({x for rep, al in _D.KNOWN_ORG_GROUPS for x in [rep] + al if len(x) >= 3})
    _KNOWN_KOR4 = [s.replace(' ', '') for s in _KNOWN_SURFACES if len(s) >= 4 and not s.isascii()]
    EXTRA_SITE_TERMS = [a for v in _D.SITE_ALIASES.values() for a in v] + [s + '공장' for s in _D.SITE_ALIASES] + \
                       [s + '캠퍼스' for s in _D.SITE_ALIASES] + [s + ' 캠퍼스' for s in _D.SITE_ALIASES]
except Exception:
    _KNOWN_SURFACES, EXTRA_SITE_TERMS, _KNOWN_KOR4 = [], [], []

EXTRA_ID_TERMS = ['Process-PC', 'User-PC'] + list(_C.get('extra_id_terms', []))

def to_rgb(im):
    try:
        has_alpha = im.mode in ('RGBA', 'LA', 'PA') or 'transparency' in im.info
        if has_alpha:
            rgba = im.convert('RGBA')
            a = np.asarray(rgba)
            al = a[..., 3]
            if (al < 250).mean() > 0.005:
                op = a[al > 128][:, :3]
                lum = float(op.mean()) if op.size else 0.0
                bg = (255, 255, 255, 255) if lum < 140 else (0, 0, 0, 255)
                return Image.alpha_composite(Image.new('RGBA', rgba.size, bg), rgba).convert('RGB')
    except Exception:
        pass
    return im.convert('RGB')


def mask_image_file(src, dst, surfaces, maxside=2000, pad=3, cache=None):
    r"""이미지 1개 OCR→식별박스 마스킹→저장. 반환 (masked_box_count, had_text)."""
    try:
        im = Image.open(src)
    except Exception:
        # [보완] 열 수 없는 이미지를 가리지 않은 채 결과에 넣지 않는다 → 오류 처리(미처리로 기록됨)
        raise RuntimeError('image open-fail')
    fmt = (im.format or 'PNG').upper()
    im = to_rgb(im)
    W, H = im.size

    # 캐시(동일 내용 이미지)
    key = None
    if cache is not None:
        with open(src, 'rb') as f:
            key = hashlib.md5(f.read()).hexdigest()
        if key in cache:
            boxes = cache[key]
            _apply_and_save(im, boxes, dst, fmt)
            return (len(boxes), bool(boxes))

    boxes, had_any = _detect_boxes(im, surfaces, maxside, pad)
    if cache is not None and key is not None:
        cache[key] = boxes
    _apply_and_save(im, boxes, dst, fmt)
    return (len(boxes), had_any)


RE_SIGN_LABEL = re.compile(
    r'(서명|사인|성명|이름|작성자|검토자|승인자|확인자|수행자|시험자|점검자|책임자|담당자|담당|Signature|Sign|Signed|Name|'
    r'Prepared\s*[Bb]y|Reviewed\s*[Bb]y|Approved\s*[Bb]y|Performed\s*[Bb]y|Executed\s*[Bb]y|Verified\s*[Bb]y|Checked\s*[Bb]y)\s*[:：]?\s*$')


def scan_extra_boxes(im, maxside=2000):
    r"""스캔 페이지: 서명·인명 라벨 오른쪽 영역 + 붉은 도장 영역. 반환 절대좌표 박스."""
    W, H = im.size
    sc = min(1.0, maxside / max(W, H))
    small = im.resize((int(W*sc), int(H*sc))) if sc < 1.0 else im
    try:
        o = _get_ocr(); arr = np.array(small)
        r = ocr_rot(o, arr)
    except Exception:
        r = None
    boxes = []
    ocr_abs = [((min(p[0] for p in b) / sc, min(p[1] for p in b) / sc, max(p[0] for p in b) / sc, max(p[1] for p in b) / sc), t)
               for b, t, s_ in (r or [])]

    def _keep(bx):
        return _label_region_needs_mask(im, bx, ocr_abs)
    for box, txt, score in (r or []):
        if RE_SIGN_LABEL.search(txt.strip()):
            xs = [p[0] for p in box]; ys = [p[1] for p in box]
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            if bh > 1.5 * bw:
                # [수정] 세로로 선 라벨(돌린 쪽): 글자 방향(아래쪽)으로 이어지는 칸을 가린다 — 높이 기준으로 크게 잡지 않음
                cw = max(8, bw)
                # 돌린 표에서는 서명 값 칸이 라벨 옆(좌우) 칸이다 → 라벨 길이만큼, 옆으로 글자 폭의 4배까지 양쪽
                for bx in (_scale_box(max(xs) + 2, min(ys), min(small.width, max(xs) + 4 * cw), max(ys), sc, 2, W, H),
                           _scale_box(max(0, min(xs) - 4 * cw), min(ys), min(xs) - 2, max(ys), sc, 2, W, H)):
                    if _keep(bx):
                        boxes.append(bx)
                continue
            x2, y1, y2 = max(xs), min(ys), max(ys); h = max(8, y2 - y1)
            bx = _scale_box(x2 + 2, y1 - 0.4*h, min(small.width, x2 + 9*h), y2 + 0.4*h, sc, 2, W, H)
            # 진한 배경 위 흰 글자 라벨 = 표의 열 제목 → 같은 줄 오른쪽은 다른 열 제목이므로 가리지 않는다
            try:
                lb = im.crop(tuple(int(v / sc) for v in (min(xs), y1, x2, y2))).convert('L')
                dark_hdr = float((np.asarray(lb) < 120).mean()) >= 0.4  # 흰 글자가 섞여도 바탕 대부분이 진하면 열 제목
            except Exception:
                dark_hdr = False
            if not dark_hdr and _keep(bx):
                boxes.append(bx)
            # [보완] 표 머리글형(라벨 아래 칸에 이름·서명): 라벨 폭의 1.5배, 아래로 글자 높이 4배
            x1_ = min(xs); lw = max(xs) - x1_
            bx = _scale_box(x1_ - 0.25 * lw, y2 + 2, x2 + 0.25 * lw, min(small.height, y2 + 4 * h), sc, 2, W, H)
            if _keep(bx):
                boxes.append(bx)
    boxes += red_stamp_boxes(im)
    # [보완] 서명 라벨 주변의 펜 잉크(파랑·검정 손글씨) 덩어리를 통째로 가린다(돌린 표·칸 밖으로 삐져나온 서명 포함)
    try:
        def _ctr(box):
            return (sum(p[0] for p in box) / len(box) / sc, sum(p[1] for p in box) / len(box) / sc)
        sign_c = [_ctr(b) for b, t, s_ in (r or []) if RE_SIGN_LABEL.search(t.strip())]
        date_c = [_ctr(b) for b, t, s_ in (r or []) if re.search(r'(?i)date|일자|날짜|일시', t)]
        for box, txt, score in (r or []):
            if RE_SIGN_LABEL.search(txt.strip()):
                xs = [p[0] / sc for p in box]; ys = [p[1] / sc for p in box]
                s = 6 * min(max(xs) - min(xs), max(ys) - min(ys)) + 20
                for bb in ink_blobs(im, (min(xs) - s, min(ys) - s, max(xs) + s, max(ys) + s)):
                    c = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
                    ds = min((c[0] - x) ** 2 + (c[1] - y) ** 2 for x, y in sign_c)
                    dd = min([(c[0] - x) ** 2 + (c[1] - y) ** 2 for x, y in date_c] or [1e18])
                    if ds <= dd:  # 날짜 라벨에 더 가까운 손글씨(날짜)는 남긴다
                        boxes.append(bb)
    except Exception:
        pass
    return boxes


_NAMELIKE = re.compile(r'^[가-힣]{2,4}$')


def _label_region_needs_mask(im, bx, ocr_abs):
    r"""서명 라벨 옆·아래 영역: (1) 그 안의 OCR 글자가 이름처럼 보이거나(한글 2~4자·이름+직위·영문 이름) 식별정보이면,
    (2) OCR 글자 상자와 표 선을 뺀 나머지에 잉크(손글씨·도장·읽지 못한 글자)가 있으면 True. 빈 칸·일반 글자만 있으면 False.
    """
    try:
        import cv2
        x1, y1, x2, y2 = [int(v) for v in bx]
        W, H = im.size
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(W, x2), min(H, y2)
        if x2 - x1 < 4 or y2 - y1 < 4:
            return False
        inside = []
        for (a, b, c, d), t in ocr_abs:
            cx, cy = (a + c) / 2, (b + d) / 2
            if x1 <= cx <= x2 and y1 <= cy <= y2:
                inside.append(((a, b, c, d), t))
                # 날짜·숫자·N/A·라벨·일반 표 문구가 아닌 글자가 있으면 가린다(작은 글씨 이름을 잘못 읽은 경우 포함 — 안전장치 유지)
                if not _safe_cell_text(t):
                    return True
        g = np.asarray(im.crop((x1, y1, x2, y2)).convert('L'))
        ink = (g < 150).astype(np.uint8)
        # 표 선(긴 가로·세로 선) 제거
        hk = max(15, (x2 - x1) // 3); vk = max(15, (y2 - y1) // 3)
        lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, hk), np.uint8)) | \
            cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((vk, 1), np.uint8))
        ink = ink & (1 - lines)
        # 표 머리글 배경처럼 넓게 칠한 영역은 잉크가 아니다(굵은 덩어리 제거 → 가는 획만 남김)
        fill = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        fill = cv2.dilate(fill, np.ones((5, 5), np.uint8))
        ink = ink & (1 - fill)
        for (a, b, c, d), t in inside:  # 읽은 글자 자리는 뺀다
            ink[max(0, int(b) - y1 - 2):max(0, int(d) - y1 + 2), max(0, int(a) - x1 - 2):max(0, int(c) - x1 + 2)] = 0
        n = int(ink.sum())
        return n >= max(40, 0.004 * ink.size)
    except Exception:
        return True  # 판단 못 하면 가린다(안전)


_SAFE_CELL = re.compile(r'(?i)^(?:[\d\s./:\-~()년월일시분]+|n/?a|na|-+|ok|pass|fail|yes|no|o|x|v|date|page|\d+\s*of\s*\d+|'
                        r'department|dept\.?|title|position|role|signature|sign|name|remarks?|comments?|version|rev\.?|no\.?)$')


def _safe_cell_text(t):
    tt = re.sub(r'\s+', '', t or '')
    if not tt:
        return True
    if _SAFE_CELL.match((t or '').strip()) or tt in _NAME_SAFE or RE_SIGN_LABEL.search(tt):
        return True
    if re.fullmatch(r'[\W_]+', tt):
        return True
    return False


def _looks_name(tt):
    try:
        import detect as _D
        return _D.is_name(tt) or (len(tt) == 3 and tt[0] in _D.KOREAN_SURNAMES)
    except Exception:
        return True


_NAME_SAFE = set('없음 해당 서명 성명 날짜 일자 확인 승인 검토 작성 담당 비고 부서 직위 직책 소속 이름 결과 내용 기타 완료 적합 부적합 해당없음'.split())


def ink_blobs(im, region):
    r"""region 안의 파란 펜 잉크 덩어리 박스(손글씨 서명). 인쇄 글자(검정)는 제외."""
    import cv2
    W, H = im.size
    x1, y1, x2, y2 = [int(v) for v in (max(0, region[0]), max(0, region[1]), min(W, region[2]), min(H, region[3]))]
    if x2 - x1 < 5 or y2 - y1 < 5:
        return []
    a = np.asarray(im.crop((x1, y1, x2, y2)).convert('RGB')).astype(np.int16)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    m = ((B - R > 35) & (B - G > 10) & (B > 80)).astype(np.uint8) * 255
    if m.sum() < 255 * 30:
        return []
    m0 = m > 0
    m = cv2.dilate(m, np.ones((7, 7), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area >= 60 and w >= 8 and h >= 8:
            # [수정] 펜 획은 가늘어 상자 안 밀도가 낮다 — 꽉 찬 파란 채움(표 머리글 배경 등)은 잉크가 아니다
            if float(m0[y:y + h, x:x + w].mean()) > 0.5:
                continue
            out.append((x1 + x - 4, y1 + y - 4, x1 + x + w + 4, y1 + y + h + 4))
    return out


def red_stamp_boxes(im):
    r"""붉은(인주색) 덩어리 = 도장. 너무 작거나 큰 것은 제외."""
    try:
        import cv2
    except Exception:
        return []
    a = np.asarray(im.convert('RGB')).astype(np.int16)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    m = ((R > 140) & (R - G > 60) & (R - B > 40)).astype(np.uint8) * 255
    if m.sum() == 0:
        return []
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    W, H = im.size; out = []
    # [수정] 빨간 글씨(금액 등)를 도장으로 오인하지 않게: 더 크고(긴 변 3% 이상) 정사각형에 가까운 덩어리만
    lo, hi = max(40, int(min(W, H) * 0.03)), int(min(W, H) * 0.25)
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if lo <= w <= hi and lo <= h <= hi and 0.6 <= w / max(1, h) <= 1.7 and 0.15 * w * h <= area:
            out.append((max(0, x - 4), max(0, y - 4), min(W, x + w + 4), min(H, y + h + 4)))
    return out


_RE_SAP_MENU = re.compile(r'^\s*(?:주\s*[메머매]\s*[뉴누]|Main\s*Menu)\s*$', re.I)


def sap_menu_region(x1, y1, x2, y2, verify=False):
    r"""머리글 상자 → 아래 두 줄 영역. 가림은 넉넉히(2.6줄), 검증은 그 안쪽(2.0줄)만 본다(서로 어긋나지 않게)."""
    h = max(8.0, y2 - y1)
    if (x2 - x1) > 8 * h:
        return None  # 머리글이 아니라 긴 문장
    if verify:
        return (x1 - 0.5 * h, y2 + 0.2 * h, x1 + 15 * h, y2 + 2.0 * h)
    return (x1 - 1.0 * h, y2 + 0.05 * h, x1 + 17 * h, y2 + 2.6 * h)


def sap_menu_boxes(res, sc=1.0, W=None, H=None, pad=2):
    out = []
    for box, txt, *_ in (res or []):
        if not _RE_SAP_MENU.match(str(txt)):
            continue
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        r = sap_menu_region(min(xs), min(ys), max(xs), max(ys))
        if r:
            out.append(_scale_box(r[0], r[1], r[2], r[3], sc, pad,
                                  W if W is not None else 10 ** 6, H if H is not None else 10 ** 6))
    return out


def _detect_boxes(im, surfaces, maxside=2000, pad=3):
    r"""PIL RGB 이미지에서 식별 박스(절대좌표) 탐지. 반환 (boxes, had_ocr)."""
    W, H = im.size
    # [보완] 로고 목록과 같은 그림이면 OCR 없이 전체를 가린다
    if bank_match(im):
        return [(0, 0, W, H)], True
    sc = min(1.0, maxside / max(W, H))
    small = im.resize((int(W*sc), int(H*sc))) if sc < 1.0 else im
    arr = np.array(small)
    ocr = _get_ocr()

    def _run_ocr(a):
        try:
            r, _ = ocr(a)
            return ocr_rot(ocr, a, first=r or [])  # 세로 글자가 많으면 돌려서 다시 읽음
        except Exception:
            pass
        h, w = a.shape[:2]
        f = 0.6
        small_a = np.array(Image.fromarray(a).resize((max(1, int(w * f)), max(1, int(h * f)))))
        try:
            r, _ = ocr(small_a)
        except Exception as ex:
            raise RuntimeError('OCR 실패: %s' % str(ex)[:80])
        out = []
        for box, txt, score in (r or []):
            out.append(([[p[0] / f, p[1] / f] for p in box], txt, score))
        return out

    res = _run_ocr(arr)
    # [보완] 글자가 작은 화면 캡처(줄 높이 중앙값 14px 미만)는 2배로 키워 한 번 더 읽고 합친다(작은 이름·IP 누락 방지)
    hs = sorted(max(p[1] for p in b) - min(p[1] for p in b) for b, _, _ in res)
    if hs and hs[len(hs) // 2] < 18 and max(arr.shape[:2]) <= 2000:
        try:
            up = np.array(Image.fromarray(arr).resize((arr.shape[1] * 2, arr.shape[0] * 2), Image.LANCZOS))
            r2 = _run_ocr(up)
            res = list(res) + [([[p[0] / 2, p[1] / 2] for p in b], t, s) for b, t, s in r2]
        except Exception:
            pass
    dark = float((arr.mean(axis=2) < 90).mean()) if arr.ndim == 3 else float((arr < 90).mean())
    res_inv = _run_ocr(255 - arr) if dark > 0.02 else []
    had_any = bool(res) or bool(res_inv)

    boxes = []
    company_hit = False
    all_txt = []
    for rr in (res, res_inv):
        items = []
        for box, txt, score in rr:
            xs = [p[0] for p in box]; ys = [p[1] for p in box]
            items.append([min(xs), min(ys), max(xs), max(ys), txt])
            all_txt.append(txt)
            if _is_identifier(txt, surfaces, EXTRA_ID_TERMS):
                x1b, x2b = min(xs), max(xs)
                tn = txt.replace(' ', '')
                sp = _id_span(tn, surfaces)
                bw_, bh_ = max(xs) - min(xs), max(ys) - min(ys)
                one_line = bh_ > 0 and bw_ / bh_ >= 0.35 * len(tn)  # 여러 줄이 한 상자로 읽히면 비율 자르기가 틀린다
                if sp and one_line and len(tn) >= 4 and (sp[1] - sp[0]) <= len(tn) - 2:
                    s0, e0 = sp
                    wt_ = [1.0 if ord(c) > 0x2E80 else 0.55 for c in tn]
                    tot_ = sum(wt_) or 1.0
                    W_ = x2b - x1b
                    x1b, x2b = x1b + W_ * sum(wt_[:max(0, s0 - 1)]) / tot_, x1b + W_ * sum(wt_[:min(len(tn), e0 + 1)]) / tot_
                if _is_company(txt, surfaces):
                    company_hit = True
                    # [보완] 회사명 앞에 붙은 로고 기호까지: 가로 글자는 왼쪽으로 글자 높이의 1.3배, 세로 글자는 위아래로
                    if bh_ > 1.5 * bw_:
                        e = 1.3 * bw_
                        boxes.append(_scale_box(min(xs), min(ys) - e, max(xs), max(ys) + e, sc, pad, W, H))
                    else:
                        lead = (x1b <= min(xs) + 1)  # 회사명이 줄 맨 앞이면(로고가 그 앞에 있을 수 있음)
                        boxes.append(_scale_box(x1b - (1.3 * bh_ if lead else 0), min(ys), x2b, max(ys), sc, pad, W, H))
                else:
                    boxes.append(_scale_box(x1b, min(ys), x2b, max(ys), sc, pad, W, H))
        for grp in _group_line([it for it in items if (it[2] - it[0]) >= 0.7 * (it[3] - it[1])]):
            if len(grp) < 2:
                continue
            joined = ''.join(g[4] for g in grp)
            if _is_identifier(joined, surfaces, EXTRA_ID_TERMS):
                sub = grp
                jn = joined.replace(' ', '')
                sp = _id_span(jn, surfaces)
                if sp:
                    pos, sub = 0, []
                    for g in grp:
                        L = len(g[4].replace(' ', ''))
                        if pos < sp[1] and pos + L > sp[0]:
                            sub.append(g)
                        pos += L
                    sub = sub or grp
                boxes.append(_scale_box(min(g[0] for g in sub), min(g[1] for g in sub),
                                        max(g[2] for g in sub), max(g[3] for g in sub), sc, pad, W, H))
                if _is_company(joined, surfaces):
                    company_hit = True
    _ocr_abs = None
    for box, txt, score in (res or []):
        if RE_SIGN_LABEL.search(txt.strip()):
            xs = [p[0] for p in box]; ys = [p[1] for p in box]
            bw_, bh_ = max(xs) - min(xs), max(ys) - min(ys)
            if bh_ > 1.5 * bw_:
                continue  # 세로 라벨은 scan_extra_boxes(스캔 쪽)에서 처리
            h = max(8, bh_)
            bx = _scale_box(min(xs) - 0.25 * bw_, max(ys) + 1, max(xs) + 0.25 * bw_, max(ys) + 6 * h, sc, pad, W, H)
            if _ocr_abs is None:
                _ocr_abs = [((min(p[0] for p in b) / sc, min(p[1] for p in b) / sc, max(p[0] for p in b) / sc, max(p[1] for p in b) / sc), t)
                            for b, t, s_ in (res or [])]
            # [수정] 빈 칸·안전한 글자만 있는 칸(빈 양식의 표 머리 아래)은 가리지 않는다
            if _label_region_needs_mask(im, bx, _ocr_abs):
                boxes.append(bx)
    boxes.extend(sap_menu_boxes(list(res or []) + list(res_inv or []), sc, W, H, pad))
    logo_hit = False
    try:
        import logo_mask as LOGO
        gray = np.array(im.convert('L'))
        for (lx1, ly1, lx2, ly2) in LOGO.find_logo_boxes(gray):
            boxes.append((max(0, lx1-pad), max(0, ly1-pad),
                          min(W, lx2+pad), min(H, ly2+pad)))
            logo_hit = True
    except Exception:
        pass
    # [보완] 로고 크기의 작은 이미지에서 회사명·로고가 보이면 이미지 전체를 가린다(로고는 영역을 통째로)
    if _is_logo_sized(W, H) and (company_hit or logo_hit or _is_company(''.join(all_txt), surfaces)):
        boxes = [(0, 0, W, H)]
    global _LAST_RAW
    _LAST_RAW = (res, res_inv, sc, W, H)
    return boxes, had_any


_LAST_RAW = None
RAW_UNCHANGED = {}  # 원본 그림 md5 → 가릴 것이 없던 그림의 OCR 원자료(검증에서 재사용)


RE_NAME_TITLE = re.compile(r'(?<![가-힣])[김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진지엄채원천방공현함변염여추도석선설마길위표명기반라왕금옥육인맹제모탁국어은편용]'
                           r'[가-힣]{2}(?<![팀실])(?=\s?(?:부장|과장|차장|대리|사원|팀장|팀원|실장|이사|상무|전무|본부장|센터장|파트장|주임|선임|책임|수석|연구원|매니저|님)(?![가-힣]))')
_SPAN_RX = re.compile(r'(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}|(?<!\d)0\d{1,2}\)?[\-.]?\d{3,4}[\-.]\d{4}(?!\d)|'
                      r'(?<![\d-])\d{3}-\d{2}-\d{5}(?![\d-])|(?:10|172|192)\.\d{1,3}\.\d{1,3}\.\d{1,3}|https?://\S+')


def _id_span(tn, surfaces):
    r"""공백 뺀 OCR 줄에서 식별정보 부분의 위치(시작, 끝). 줄 전체가 식별정보이거나 모르면 None."""
    if tn and sum(c.isascii() for c in tn) / len(tn) > 0.8 and not _SPAN_RX.search(tn):
        return None
    best = None
    rx = _surf(surfaces)['rx_ns']
    if rx is not None:
        for mm in rx.finditer(tn):
            best = (min(best[0], mm.start()), max(best[1], mm.end())) if best else mm.span()
    rci = _surf(surfaces).get('rx_ci')
    if rci is not None:
        for mm in rci.finditer(tn):
            best = (min(best[0], mm.start()), max(best[1], mm.end())) if best else mm.span()
    for m in [_SPAN_RX.search(tn), RE_NAME_TITLE.search(tn), RE_IP_NODOT.search(tn)]:
        if m:
            best = (min(best[0], m.start()), max(best[1], m.end())) if best else m.span()
    mc = RE_IP_CTX.search(tn)
    if mc and not mc.group(1).startswith('255'):
        best = (min(best[0], mc.start(1)), max(best[1], mc.end(1))) if best else mc.span(1)
    return best  # 모르면 None → 줄 전체를 가린다(덜 가리는 것보다 안전)


def _scale_box(x1, y1, x2, y2, sc, pad, W, H):
    return (max(0, int(x1/sc) - pad), max(0, int(y1/sc) - pad), min(W, int(x2/sc) + pad), min(H, int(y2/sc) + pad))


def _group_line(items):
    r"""같은 줄(세로 중심 차이 < 높이의 0.6)이고 가로 간격이 글자 높이 이내인 박스를 묶는다."""
    items = sorted(items, key=lambda b: ((b[1] + b[3]) / 2, b[0]))
    lines = []
    for b in items:
        h = max(1, b[3] - b[1]); cy = (b[1] + b[3]) / 2
        for ln in lines:
            lb = ln[-1]; lh = max(1, lb[3] - lb[1])
            if abs(cy - (lb[1] + lb[3]) / 2) < 0.6 * max(h, lh) and -0.3 * h <= b[0] - lb[2] <= 1.0 * max(h, lh):
                ln.append(b); break
        else:
            lines.append([b])
    for ln in lines:
        ln.sort(key=lambda b: b[0])
    return lines


_BANK = None


def dhash(im, n=8):
    g = im.convert('L').resize((n + 1, n), Image.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for r in range(n):
        for c in range(n):
            bits = (bits << 1) | (px[r * (n + 1) + c] > px[r * (n + 1) + c + 1])
    return bits


def _low_info(h):
    r"""지문 8줄 중 서로 다른 줄이 3개 이하(줄무늬·가로띠·단색 상자)면 정보가 적다."""
    return len({(h >> (8 * i)) & 0xff for i in range(8)}) <= 3


def bank_match(im, maxdist=6):
    r"""[보완] 로고 목록(_logo_templates/bank.json)의 그림과 같은 그림(크기·형식이 달라도)이면 True."""
    global _BANK
    if _BANK is None:
        import json as _j
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_logo_templates', 'bank.json')
        _BANK = [(int(b['dhash'], 16), b['size'][0] / max(1, b['size'][1])) for b in _j.load(open(p, encoding='utf-8'))] \
            if os.path.exists(p) else []
    if not _BANK or im.width < 16 or im.height < 12:
        return False
    h = dhash(im); ar = im.width / max(1, im.height)
    lo_im = _low_info(h)
    for bh, bar in _BANK:
        lim = 2 if (lo_im or _low_info(bh)) else maxdist
        if bin(h ^ bh).count('1') <= lim and 0.75 <= ar / bar <= 1.33:
            return True
    return False


def _is_logo_sized(W, H):
    return max(W, H) <= 1200 and min(W, H) <= 400 and W * H <= 400000


def _is_company(t, surfaces):
    tn = re.sub(r'\s+', '', t)
    if not tn:
        return False
    if tn.isascii() and ascii_org_fuzzy(t, surfaces):
        return True
    tl = tn.lower()
    if any(k in tn for k in _LOGO_TERMS) or any(k in tl for k in _ID_SUBSTR_LOWER if k not in ('http', 'www.')):
        return True
    # [수정] 회사 판정은 알려진 회사 표기·회사 패턴만(치환표의 인명·사업장을 회사로 보면 넓게 가려짐)
    global _KNOWN_RX
    if _KNOWN_RX is None:
        ks = sorted({s.replace(' ', '') for s in _KNOWN_SURFACES if len(s.replace(' ', '')) >= 3
                     and not (s.isascii() and len(s.replace(' ', '')) <= 4)}, key=len, reverse=True)
        _KNOWN_RX = re.compile('|'.join(re.escape(s) for s in ks)) if ks else re.compile(r'(?!x)x')
    if _KNOWN_RX.search(tn):
        return True
    try:
        import detect as _D3
        return bool(_D3.find_org_mentions(t))
    except Exception:
        return False


_KNOWN_RX = None

_LOGO_TERMS = list(_C.get('logo_terms', []))


def mask_image_bytes_ocr(img_bytes, surfaces, maxside=2000, pad=3, cache=None):
    r"""임베디드(docx/pptx/xlsx media) 이미지 bytes를 OCR+로고 마스킹. 반환 (newbytes, masked_bool)."""
    import io as _io
    key = None
    if cache is not None:
        key = hashlib.md5(img_bytes).hexdigest()
        if key in cache:
            b = cache[key]
            if b is None:
                return img_bytes, False
            return b, True
    try:
        im = Image.open(_io.BytesIO(img_bytes))
    except Exception:
        if cache is not None and key is not None:
            cache[key] = None
        return img_bytes, False
    fmt = (im.format or 'PNG').upper()
    im = to_rgb(im)
    boxes, _ = _detect_boxes(im, surfaces, maxside, pad)
    if not boxes:
        if cache is not None and key is not None:
            cache[key] = None
        if _LAST_RAW is not None and len(RAW_UNCHANGED) < 20000:
            RAW_UNCHANGED[hashlib.md5(img_bytes).hexdigest()] = _LAST_RAW
        return img_bytes, False
    d = ImageDraw.Draw(im)
    for b in boxes:
        d.rectangle(b, fill=(0, 0, 0))
    out = _io.BytesIO()
    save_fmt = 'PNG' if fmt not in ('JPEG', 'JPG', 'PNG', 'BMP', 'GIF') else fmt
    if save_fmt in ('JPEG', 'JPG'):
        try:
            im.save(out, format='JPEG', quality=90)
        except Exception:
            im.save(out, format='PNG'); save_fmt = 'PNG'
    else:
        try:
            im.save(out, format=save_fmt)
        except Exception:
            im.save(out, format='PNG')
    nb = out.getvalue()
    if cache is not None and key is not None:
        cache[key] = nb
    return nb, True

def _apply_and_save(im, boxes, dst, fmt):
    if boxes:
        d = ImageDraw.Draw(im)
        for b in boxes:
            d.rectangle(b, fill=(0, 0, 0))
    save_fmt = 'PNG'
    ext = os.path.splitext(dst)[1].lower()
    if ext in ('.jpg', '.jpeg', '.jfif', '.jpe'):
        save_fmt = 'JPEG'
    elif ext == '.bmp':
        save_fmt = 'BMP'
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        im.save(dst, format=save_fmt)
    except Exception:
        im.save(dst, format='PNG')
