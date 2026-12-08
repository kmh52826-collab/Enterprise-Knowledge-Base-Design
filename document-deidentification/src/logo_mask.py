"""[로고 찾기] 로고 템플릿(_logo_templates/*.png)을 여러 배율로 대조(밝기 상관 + 윤곽선 상관)해 실제 로고 위치만 찾는다.
"""
import os, glob
import numpy as np
try:
    import cv2
    cv2.setNumThreads(int(os.environ.get('DEID_CV_THREADS', '2')))
except Exception:
    cv2 = None

BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
TPL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_logo_templates')

_TEMPLATES = None
def _load_templates():
    global _TEMPLATES
    if _TEMPLATES is not None:
        return _TEMPLATES
    _TEMPLATES = []
    if cv2 is None or not os.path.isdir(TPL_DIR):
        return _TEMPLATES
    for p in glob.glob(os.path.join(TPL_DIR, '*.png')):
        img = cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is not None and img.shape[0] >= 8 and img.shape[1] >= 8:
            edge = cv2.Canny(img, 50, 150)
            _TEMPLATES.append((os.path.basename(p), img, edge))
    return _TEMPLATES


def find_logo_boxes(gray_full, threshold=0.80, edge_threshold=0.70,
                    scales=(0.4,0.5,0.6,0.7,0.8,0.9,1.0,1.1,1.25,1.5,1.75,2.0,2.5)):
    r"""gray_full: numpy grayscale(full-res). 반환 절대좌표 박스 리스트.
    그레이스케일 상관 + 에지(Canny) 상관을 함께 사용(배경/색 변화에 강건).
    """
    tpls = _load_templates()
    if cv2 is None or not tpls:
        return []
    # [속도] 같은 그림(같은 화소)은 결과도 같다: 처리 때 찾은 결과를 검증·다른 문서(같은 그림 재사용)에서 다시 쓴다
    import hashlib
    g = np.ascontiguousarray(gray_full)
    ck = (hashlib.md5(g.tobytes()).hexdigest(), g.shape, threshold, edge_threshold, tuple(scales), len(tpls))
    hit = _CACHE.get(ck)
    if hit is not None:
        return list(hit)
    out = _find_logo_boxes(g, threshold, edge_threshold, scales, tpls)
    if len(_CACHE) > 5000:
        _CACHE.clear()
    _CACHE[ck] = tuple(out)
    return out


_CACHE = {}


def _find_logo_boxes(gray_full, threshold, edge_threshold, scales, tpls):
    # [속도] 큰 그림은 긴 변 1000px로 줄여서 찾고(그림 1장 2초 → 0.2초 수준) 좌표를 원래 크기로 되돌린다
    H0, W0 = gray_full.shape[:2]
    f = min(1.0, 1000.0 / max(H0, W0))
    if f < 1.0:
        gray_full = cv2.resize(gray_full, (max(1, int(W0 * f)), max(1, int(H0 * f))), interpolation=cv2.INTER_AREA)
    H, W = gray_full.shape[:2]
    edge_full = cv2.Canny(gray_full, 50, 150)
    boxes = []
    for name, tpl, tpl_edge in tpls:
        th0, tw0 = tpl.shape[:2]
        for sc0 in scales:
            sc = sc0 * f if f < 1.0 else sc0
            tw, th = int(tw0*sc), int(th0*sc)
            if tw < 12 or th < 8 or tw > W or th > H:
                continue
            interp = cv2.INTER_AREA if sc < 1 else cv2.INTER_LINEAR
            tt = cv2.resize(tpl, (tw, th), interpolation=interp)
            te = cv2.resize(tpl_edge, (tw, th), interpolation=interp)
            # 그레이 상관
            try:
                res = cv2.matchTemplate(gray_full, tt, cv2.TM_CCOEFF_NORMED)
                ys, xs = np.where(res >= threshold)
                for (x, y) in zip(xs, ys):
                    boxes.append((int(x), int(y), int(x+tw), int(y+th), float(res[y, x])))
            except Exception:
                pass
            # 에지 상관(배경 무관)
            try:
                rese = cv2.matchTemplate(edge_full, te, cv2.TM_CCOEFF_NORMED)
                ys, xs = np.where(rese >= edge_threshold)
                for (x, y) in zip(xs, ys):
                    boxes.append((int(x), int(y), int(x+tw), int(y+th), float(rese[y, x])))
            except Exception:
                pass
    out = _nms(boxes)
    if f < 1.0:
        out = [(int(x1 / f), int(y1 / f), int(x2 / f) + 1, int(y2 / f) + 1) for (x1, y1, x2, y2) in out]
    return out


def _nms(boxes, iou_thr=0.3):
    if not boxes:
        return []
    boxes = sorted(boxes, key=lambda b: -b[4])
    kept = []
    for b in boxes:
        x1,y1,x2,y2,_=b
        drop=False
        for k in kept:
            kx1,ky1,kx2,ky2=k[:4]
            ix1,iy1=max(x1,kx1),max(y1,ky1)
            ix2,iy2=min(x2,kx2),min(y2,ky2)
            iw,ih=max(0,ix2-ix1),max(0,iy2-iy1)
            inter=iw*ih
            a1=(x2-x1)*(y2-y1); a2=(kx2-kx1)*(ky2-ky1)
            if inter and inter/float(a1+a2-inter) > iou_thr:
                drop=True; break
        if not drop:
            kept.append(b)
    return [(b[0],b[1],b[2],b[3]) for b in kept]
