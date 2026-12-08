"""[공유 디스크 캐시] 로고 대조처럼 입력에만 달린 계산 결과를 프로세스 사이에 sqlite로 공유한다(키 = 화소 md5 + 매개변수 + 템플릿 지문).
"""
import os, sqlite3, hashlib, json, threading

HERE = os.path.dirname(os.path.abspath(__file__))
DBP = os.path.join(HERE, '_logo_cache.sqlite')
_LOCK = threading.Lock()
_SIGS = {}


def _sig(tpls):
    s = _SIGS.get(id(tpls))
    if s is None:
        h = hashlib.sha1()
        for name, img, edge in tpls:
            h.update(('%s|%s|' % (name, img.shape)).encode('utf-8'))
            h.update(hashlib.md5(img.tobytes()).digest())
        s = _SIGS[id(tpls)] = h.hexdigest()[:16]
    return s


def install():
    try:
        import logo_mask as L
        import numpy as np
    except Exception:
        return False
    if getattr(L, '_deid_disk', False):
        return True
    try:
        db = sqlite3.connect(DBP, timeout=60, check_same_thread=False)
        db.execute('PRAGMA journal_mode=WAL'); db.execute('PRAGMA synchronous=NORMAL')
        db.execute('CREATE TABLE IF NOT EXISTS logo (k TEXT PRIMARY KEY, v TEXT)')
        db.commit()
    except Exception:
        return False
    orig = L._find_logo_boxes

    def cached(g, threshold, edge_threshold, scales, tpls):
        k = None
        try:
            k = '%s|%s|%s|%s|%s|%s' % (hashlib.md5(np.ascontiguousarray(g).tobytes()).hexdigest(), tuple(g.shape),
                                       threshold, edge_threshold, tuple(scales), _sig(tpls))
            with _LOCK:
                row = db.execute('SELECT v FROM logo WHERE k=?', (k,)).fetchone()
            if row is not None:
                return [tuple(x) for x in json.loads(row[0])]
        except Exception:
            pass
        out = orig(g, threshold, edge_threshold, scales, tpls)
        if k is not None:
            try:
                with _LOCK:
                    db.execute('INSERT OR REPLACE INTO logo (k, v) VALUES (?, ?)', (k, json.dumps([list(map(int, b)) for b in out])))
                    db.commit()
            except Exception:
                pass
        return out

    L._find_logo_boxes = cached
    L._deid_disk = True
    return True
