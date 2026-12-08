"""[공유 GPU OCR 서버] 이 PC 안(127.0.0.1)에서만 쓰는 OCR 서버. GPU 세션 N개를 열어 두고 여러 작업자의 요청을 처리한다.
세션마다 GPU 전담 스레드를 두어 GPU 메모리 폭증을 막고, 줄 그림 결과를 메모리·디스크(sqlite)에 캐시한다.
"""
import os, sys, time, queue, threading, traceback
from multiprocessing.connection import Listener
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ['DEID_OCR_CUDA'] = '1'
os.environ.pop('DEID_OCR_SERVER', None)
os.environ['DEID_OCR_NO_SERVER'] = '1'
import numpy as np
import ocr_mask as OM

N = int(os.environ.get('DEID_OCR_SESS', '3'))
# [운영] 전체 재시작 없이 세션 수 조정: 작업기록\_ocr_sess.txt 숫자(1~6)가 있으면 그 값(서버만 재시작하면 반영)
try:
    _ov = int(open(os.path.join(HERE, '_ocr_sess.txt'), encoding='utf-8').read().strip())
    if 1 <= _ov <= 6:
        N = _ov
except Exception:
    pass
port = int(sys.argv[1])
key = os.environ['DEID_OCR_AUTH'].encode()
pool = queue.Queue()
os.environ['DEID_GPU_MEM_MB'] = '2048'
try:
    _mv = int(open(os.path.join(HERE, '_ocr_mem.txt'), encoding='utf-8').read().strip())
    if 1024 <= _mv <= 4096:
        os.environ['DEID_GPU_MEM_MB'] = str(_mv)
except Exception:
    pass
try:
    HEUR = open(os.path.join(HERE, '_ocr_heur.txt'), encoding='utf-8').read().strip() or '1'
except Exception:
    HEUR = '1'
os.environ['DEID_CUDNN_HEUR'] = '0' if HEUR == '0' else '1'
OM._get_ocr()  # 세션 설정(메모리 상한 등) 적용 + 장치 확인
import onnxruntime as ort
from rapidocr_onnxruntime import RapidOCR

try:
    _MAXWS = open(os.path.join(HERE, '_ocr_maxws.txt'), encoding='utf-8').read().strip() or '0'
except Exception:
    _MAXWS = '0'
_IS1 = ort.InferenceSession


class _IS2(_IS1):
    def __init__(self, path, sess_options=None, providers=None, provider_options=None, **kw):
        if providers:
            providers = [(p[0], dict(p[1], cudnn_conv_use_max_workspace=_MAXWS)) if isinstance(p, tuple) and p[0] == 'CUDAExecutionProvider' else p
                         for p in providers]
        super().__init__(path, sess_options, providers=providers, provider_options=provider_options, **kw)


ort.InferenceSession = _IS2
for _mn, _m in list(sys.modules.items()):
    if _mn.startswith('rapidocr_onnxruntime') and getattr(_m, 'InferenceSession', None) is _IS1:
        _m.InferenceSession = _IS2


import hashlib as _hl, collections as _co
from rapidocr_onnxruntime.ch_ppocr_rec.text_recognize import TextRecognizer as _TR
_REC_ORIG = _TR.__call__
_RC = _co.OrderedDict()
_RCL = threading.Lock()
_RCMAX = int(os.environ.get('DEID_REC_CACHE', '300000'))
_RATIO_BUDGET = float(os.environ.get('DEID_REC_RATIO_BUDGET', '300'))
RSTAT = {'crops': 0, 'hit': 0, 'chunks': 0}


def _rec_call(self, img_list, return_word_box=False):
    if isinstance(img_list, np.ndarray):
        img_list = [img_list]
    if return_word_box or not img_list:
        return _REC_ORIG(self, img_list, return_word_box)
    keys = []
    for im in img_list:
        try:
            keys.append(_hl.md5(np.ascontiguousarray(im).tobytes()).hexdigest() + str(im.shape))
        except Exception:
            keys.append(None)
    out = [None] * len(img_list); miss = []
    with _RCL:
        for i, k in enumerate(keys):
            v = _RC.get(k) if k is not None else None
            if v is not None:
                out[i] = v; _RC.move_to_end(k)
            else:
                miss.append(i)
    RSTAT['crops'] += len(img_list); RSTAT['hit'] += len(img_list) - len(miss)
    el = 0.0
    if miss:
        miss.sort(key=lambda i: img_list[i].shape[1] / float(max(1, img_list[i].shape[0])))
        chunks, cur, cur_max = [], [], 0.0
        for i in miss:
            r = img_list[i].shape[1] / float(max(1, img_list[i].shape[0]))
            nm = max(cur_max, r, 320 / 48.0)
            if cur and (len(cur) >= self.rec_batch_num or (len(cur) + 1) * nm > _RATIO_BUDGET):
                chunks.append(cur); cur, cur_max = [], 0.0
                nm = max(r, 320 / 48.0)
            cur.append(i); cur_max = nm
        if cur:
            chunks.append(cur)
        RSTAT['chunks'] += len(chunks)
        for ch in chunks:
            res, e = _REC_ORIG(self, [img_list[i] for i in ch], False)
            el += e
            with _RCL:
                for j, i in enumerate(ch):
                    out[i] = res[j]
                    if keys[i] is not None:
                        _RC[keys[i]] = res[j]
                while len(_RC) > _RCMAX:
                    _RC.popitem(last=False)
    return out, el


_TR.__call__ = _rec_call


def _shrink(r):
    if os.path.exists(os.path.join(HERE, '_ocr_noshrink.txt')):
        return
    ro = ort.RunOptions()
    ro.add_run_config_entry('memory.enable_memory_arena_shrinkage', 'gpu:0')
    for inf in (getattr(r.text_det, 'infer', None), getattr(r.text_rec, 'session', None), getattr(getattr(r, 'text_cls', None), 'session', None)):
        s = getattr(inf, 'session', None)
        if s is not None:
            _orig = s.run
            s.run = lambda out, feed, run_options=None, _o=_orig, _ro=ro: _o(out, feed, _ro)


def _new(heur=None):
    if heur is not None:
        os.environ['DEID_CUDNN_HEUR'] = '1' if heur else '0'
    r = RapidOCR(det_use_cuda=True, cls_use_cuda=True, rec_use_cuda=True, rec_batch_num=32, **OM._ko_kwargs())
    if 'CUDAExecutionProvider' not in r.text_det.infer.session.get_providers():
        raise SystemExit('cuda 아님')
    _shrink(r)
    return r


def _new_cpu():
    r = RapidOCR(det_use_cuda=False, cls_use_cuda=False, rec_use_cuda=False, rec_batch_num=32,
                 intra_op_num_threads=CPU_TH, inter_op_num_threads=1, **OM._ko_kwargs())
    if 'CUDAExecutionProvider' in r.text_det.infer.session.get_providers():
        raise RuntimeError('cpu 세션이 GPU를 잡음')  # GPU 메모리(12GB) 보호
    return r


class _Slot:
    def __init__(self, r=None, factory=None, label='gpu'):
        self.factory = factory or _new
        self.label = label
        if r is not None:
            _shrink(r)  # _get_ocr가 만든 첫 인스턴스(_new를 거치지 않음)
        self.r = r if r is not None else self.factory()

    def __call__(self, a):
        t0 = time.time()
        out = self.r(a, use_cls=False)
        try:
            s = TSTAT.setdefault(self.label, [0, 0.0, 0.0, 0])  # 호출 수, 초, 백만 화소, 글자 상자 수
            s[0] += 1; s[1] += time.time() - t0; s[2] += a.shape[0] * a.shape[1] / 1e6; s[3] += len(out[0] or [])
        except Exception:
            pass
        return out

    def renew(self):
        import gc
        self.r = None; gc.collect()
        for k in range(5):
            try:
                self.r = self.factory(); return
            except Exception as ex:
                print(time.strftime('%H:%M:%S'), '[ocr-server] renew failed: %s' % str(ex)[-120:], flush=True)
                time.sleep(3 + 3 * k)
        self.r = self.factory()


CPU_N = int(os.environ.get('DEID_OCR_CPU_SESS', '0'))
CPU_TH = int(os.environ.get('DEID_OCR_CPU_THREADS', '4'))
CPU_MAXPX = int(os.environ.get('DEID_OCR_CPU_MAXPX', str(1500000)))
cpu_pool = queue.Queue()
TSTAT = {}
_first = OM._OCR.__defaults__[0] if getattr(OM._OCR, '__defaults__', None) else None  # _get_ocr가 만든 인스턴스 재사용
_lab0 = 'exh' if HEUR == '0' else 'heur'
_first = None; OM._OCR = None
import gc as _gc; _gc.collect()
pool.put(_Slot(factory=(lambda h=(HEUR != '0'): _new(h)), label=_lab0))
for _i in range(1, N):
    _h = (HEUR != '0') if HEUR != 'ab' else (_i % 2 == 0)  # ab: 0·2·4번 휴리스틱, 1·3번 전수 탐색
    pool.put(_Slot(factory=(lambda h=_h: _new(h)), label='heur' if _h else 'exh'))
for _ in range(CPU_N):
    try:
        cpu_pool.put(_Slot(factory=_new_cpu))
    except Exception as _ex:
        print('[ocr-server] cpu session failed: %s' % str(_ex)[-120:], flush=True)
stats = {'n': 0, 'err': 0, 'hit': 0, 'cpu': 0, 'dbhit': 0}


def _acquire(arr):
    r"""GPU 세션 우선. 모두 바쁘고 그림이 작으면 CPU 세션."""
    small = CPU_N > 0 and getattr(arr, 'ndim', 0) >= 2 and arr.shape[0] * arr.shape[1] <= CPU_MAXPX
    while True:
        try:
            return pool.get(timeout=0.01), pool
        except queue.Empty:
            pass
        if small:
            try:
                return cpu_pool.get_nowait(), cpu_pool
            except queue.Empty:
                pass
import hashlib, collections
_CACHE = collections.OrderedDict()  # [속도] 같은 화소 배열 → 같은 OCR 결과(결정적). 문서 버전·계획서/보고서에 반복되는 그림
_CLOCK = threading.Lock()
_CMAX = int(os.environ.get('DEID_OCR_CACHE', '15000'))

import sqlite3, pickle, zlib
_DBP = os.path.join(HERE, '_ocr_cache.sqlite')
_DB = None
_DBLOCK = threading.Lock()
_DBQ = queue.Queue()
try:
    _DB = sqlite3.connect(_DBP, check_same_thread=False, timeout=30)
    _DB.execute('PRAGMA journal_mode=WAL'); _DB.execute('PRAGMA synchronous=OFF')
    _DB.execute('CREATE TABLE IF NOT EXISTS c (k TEXT PRIMARY KEY, v BLOB)')
    _DB.commit()
except Exception as _ex:
    print('[ocr-server] disk cache off: %s' % _ex, flush=True); _DB = None


def _db_get(ck):
    if _DB is None:
        return None
    try:
        with _DBLOCK:
            row = _DB.execute('SELECT v FROM c WHERE k=?', (ck,)).fetchone()
        return pickle.loads(zlib.decompress(row[0])) if row else None
    except Exception:
        return None


def _db_writer():
    while True:
        items = [_DBQ.get()]
        time.sleep(2)
        while True:
            try:
                items.append(_DBQ.get_nowait())
            except queue.Empty:
                break
        try:
            rows = [(k, zlib.compress(pickle.dumps(v, protocol=4), 6)) for k, v in items]
            with _DBLOCK:
                _DB.executemany('INSERT OR REPLACE INTO c (k, v) VALUES (?, ?)', rows)
                _DB.commit()
        except Exception as ex:
            print(time.strftime('%H:%M:%S'), '[ocr-server] disk cache write failed: %s' % str(ex)[:120], flush=True)


if _DB is not None:
    threading.Thread(target=_db_writer, daemon=True).start()


JOBQ = queue.Queue()


def _compute(o, arr):
    r"""한 세션으로 OCR. 반환 (결과, 축소판독여부). 메모리 부족이면 세션 새로 만들어 재시도, 그래도 안 되면 줄여 읽기."""
    try:
        return o(arr)[0], False
    except Exception as ex1:
        print(time.strftime('%H:%M:%S'), '[ocr-server] retry after renew: %s' % str(ex1)[-160:].replace('\n', ' '), flush=True)
        o.renew()
        try:
            return o(arr)[0], False
        except Exception:
            import cv2
            for f in (0.7, 0.5, 0.35):
                try:
                    o.renew()
                    h, w = arr.shape[:2]
                    small = cv2.resize(arr, (max(1, int(w * f)), max(1, int(h * f))), interpolation=cv2.INTER_AREA)
                    r2 = o(small)[0] or []
                    res = [([[p[0] / f, p[1] / f] for p in box], t, s) for box, t, s in r2]
                    print(time.strftime('%H:%M:%S'), '[ocr-server] downscaled %.2f ok shape=%s' % (f, arr.shape), flush=True)
                    return res, True
                except Exception:
                    continue
            raise


def _gpu_worker(o):
    while True:
        arr, rq = JOBQ.get()
        try:
            res, reduced = _compute(o, arr)
            rq.put((True, res, reduced))
        except Exception as ex:
            rq.put((False, ex, False))


_slots = []
while True:
    try:
        _slots.append(pool.get_nowait())
    except queue.Empty:
        break
for _s in _slots:
    threading.Thread(target=_gpu_worker, args=(_s,), daemon=True).start()


def handle(conn):
    try:
        while True:
            try:
                kind, arr = conn.recv()
            except (EOFError, OSError):
                break
            try:
                ck = hashlib.md5(np.ascontiguousarray(arr).tobytes()).hexdigest() + str(arr.shape) + str(arr.dtype)
            except Exception:
                ck = None
            if ck is not None:
                with _CLOCK:
                    hit = _CACHE.get(ck)
                    if hit is not None:
                        _CACHE.move_to_end(ck)
                if hit is None:
                    dv = _db_get(ck)
                    if dv is not None:
                        hit = (dv,); stats['dbhit'] += 1
                        with _CLOCK:
                            _CACHE[ck] = hit
                            while len(_CACHE) > _CMAX:
                                _CACHE.popitem(last=False)
                if hit is not None:
                    stats['hit'] += 1; stats['n'] += 1
                    conn.send(('ok', hit[0]))
                    continue
            # GPU 실행은 세션마다 전담 스레드 1개가 한다(_gpu_worker). 연결 스레드마다 직접 실행하면
            # onnxruntime CUDA가 스레드별 자원(cudnn/cublas 핸들·작업공간)을 세션마다 따로 만들어 작업자 20개에서 VRAM 초과·느려짐.
            rq = queue.Queue(1)
            JOBQ.put((arr, rq))
            ok_, res, reduced = rq.get()
            try:
                if not ok_:
                    raise res
                if ck is not None and not reduced:
                    with _CLOCK:
                        _CACHE[ck] = (res,)
                        while len(_CACHE) > _CMAX:
                            _CACHE.popitem(last=False)
                    if _DB is not None:
                        _DBQ.put((ck, res))
                conn.send(('ok', res))
                stats['n'] += 1
            except Exception as ex:
                stats['err'] += 1
                msg = str(ex)
                print(time.strftime('%H:%M:%S'), '[ocr-server] error shape=%s %s' % (getattr(arr, 'shape', None), msg[-400:].replace('\n', ' ')), flush=True)
                try:
                    conn.send(('err', '%s: %s' % (type(ex).__name__, msg[-300:])))
                except Exception:
                    break
    finally:
        try:
            conn.close()
        except Exception:
            pass


lst = Listener(('127.0.0.1', port), authkey=key)
print('[ocr-server] ready port=%d sessions=%d cpu_sessions=%d' % (port, N, cpu_pool.qsize()), flush=True)


def report():
    while True:
        time.sleep(300)
        print(time.strftime('%H:%M'), '[ocr-server] calls=%d cache_hits=%d (disk %d) cpu=%d err=%d' % (stats['n'], stats['hit'], stats['dbhit'], stats['cpu'], stats['err']), flush=True)
        try:
            print(time.strftime('%H:%M'), '[ocr-server] timing ' + ' | '.join(
                '%s n=%d avg=%.0fms %.0fms/Mpx %.1fMpx/call boxes/call=%.0f' % (k, v[0], 1000 * v[1] / max(v[0], 1), 1000 * v[1] / max(v[2], 1e-9), v[2] / max(v[0], 1), v[3] / max(v[0], 1))
                for k, v in sorted(TSTAT.items())) + ' | rec crops=%d hit=%d chunks=%d' % (RSTAT['crops'], RSTAT['hit'], RSTAT['chunks']), flush=True)
        except Exception:
            pass


threading.Thread(target=report, daemon=True).start()
while True:
    try:
        c = lst.accept()
    except Exception:
        traceback.print_exc(); time.sleep(1); continue
    threading.Thread(target=handle, args=(c,), daemon=True).start()
