"""[Office 자동화(COM)] 구형 형식(doc/xls/ppt/rtf)을 OOXML로 변환하고, 검증용으로 결과를 PDF로 렌더링한다.
동시 실행 슬롯·PowerPoint 단일 잠금·시간 제한(멈춘 Office만 종료)·암호 문서 즉시 실패 처리.
"""
import os, sys, time, subprocess, contextlib, msvcrt, shutil

TIMEOUT = int(os.environ.get('DEID_CONVERT_TIMEOUT', '300'))
_LOCK = os.path.join(os.environ.get('TEMP', os.getcwd()), 'deid_office_convert.lock')
_EXE = {'doc': 'WINWORD.EXE', 'ppt': 'POWERPNT.EXE', 'xls': 'EXCEL.EXE'}
_NOPASS = 'deid_no_password'

SLOTS = int(os.environ.get('DEID_OFFICE_SLOTS', '3'))
_SPAWN_LOCK = os.path.join(os.environ.get('TEMP', os.getcwd()), 'deid_office_spawn.lock')


def _try_lock(path):
    f = open(path, 'a+b')
    try:
        f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); return f
    except OSError:
        f.close(); return None


@contextlib.contextmanager
def _office_lock():
    f = None
    while f is None:
        for i in range(SLOTS):
            f = _try_lock(_LOCK if i == 0 else _LOCK.replace('.lock', '_%d.lock' % i))
            if f:
                break
        if f is None:
            time.sleep(0.3)
    try:
        yield
    finally:
        try:
            f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        f.close()


_PPT_LOCK = os.path.join(os.environ.get('TEMP', os.getcwd()), 'deid_ppt_convert.lock')


@contextlib.contextmanager
def _ppt_lock():
    f = None
    while f is None:
        f = _try_lock(_PPT_LOCK)
        if f is None:
            time.sleep(0.3)
    try:
        yield
    finally:
        try:
            f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        f.close()


@contextlib.contextmanager
def _spawn_lock():
    f = None
    while f is None:
        f = _try_lock(_SPAWN_LOCK)
        if f is None:
            time.sleep(0.2)
    try:
        yield
    finally:
        try:
            f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        f.close()

def _pids(exe):
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq %s' % exe, '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True, errors='replace').stdout
    pids = set()
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) > 1 and parts[1].strip('"').isdigit():
            pids.add(int(parts[1].strip('"')))
    return pids

RENDER_TIMEOUT = int(os.environ.get('DEID_RENDER_TIMEOUT', '1200'))


def _convert(kind, src, dst):
    import tempfile
    if len(os.path.abspath(src)) > 200 or len(os.path.abspath(dst)) > 200:
        td_ = tempfile.mkdtemp()
        try:
            s2 = os.path.join(td_, 'in' + os.path.splitext(src)[1]); shutil.copy2(src, s2)
            d2 = os.path.join(td_, 'out' + os.path.splitext(dst)[1])
            _convert(kind, s2, d2)
            shutil.move(d2, dst)
        finally:
            shutil.rmtree(td_, ignore_errors=True)
        return
    TIMEOUT = globals()['TIMEOUT'] if not kind.endswith('pdf') else max(globals()['TIMEOUT'], RENDER_TIMEOUT)
    with (_ppt_lock() if kind.startswith('ppt') else contextlib.nullcontext()), _office_lock():
        pidfile = tempfile.mktemp(suffix='.pid')
        def _kill_mine():
            try:
                for pid in open(pidfile).read().split():
                    subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True)
            except OSError:
                pass
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__), '--one', kind,
                                os.path.abspath(src), os.path.abspath(dst), pidfile],
                               capture_output=True, text=True, errors='replace', timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill_mine()
            raise RuntimeError('convert-timeout(%ds): 암호·손상 문서일 수 있음' % TIMEOUT)
        finally:
            pass
        if r.returncode != 0 or not os.path.exists(dst):
            _kill_mine()
            msg = (r.stderr or r.stdout or '').strip().splitlines()
            raise RuntimeError('convert-failed: ' + (msg[-1][:150] if msg else 'no output'))
        try:
            os.remove(pidfile)
        except OSError:
            pass

def render_pdf(src, dst):
    r"""[검증용] Office 문서 → PDF(화면에 보이는 그대로). 종류는 확장자로."""
    e = os.path.splitext(src)[1].lower()
    k = 'doc' if e in ('.doc', '.docx', '.docm', '.rtf') else 'ppt' if e in ('.ppt', '.pptx', '.pptm') else 'xls'
    # [보완] 매크로가 든 문서는 열 때 매크로·보안 확인으로 멈출 수 있다 → 매크로를 뺀 사본으로 그린다(보이는 내용은 같음)
    if e in ('.xlsm', '.docm', '.pptm'):
        import zipfile, re as _re, tempfile, shutil
        try:
            with zipfile.ZipFile(src) as z:
                if any('vbaproject' in n.lower() for n in z.namelist()):
                    td = tempfile.mkdtemp()
                    ne = {'.xlsm': '.xlsx', '.docm': '.docx', '.pptm': '.pptx'}[e]
                    tmp = os.path.join(td, 'novba' + ne)
                    mains = {'.xlsm': (b'application/vnd.ms-excel.sheet.macroEnabled.main+xml', b'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml'),
                             '.docm': (b'application/vnd.ms-word.document.macroEnabled.main+xml', b'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'),
                             '.pptm': (b'application/vnd.ms-powerpoint.presentation.macroEnabled.main+xml', b'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml')}[e]
                    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zo:
                        for n in z.namelist():
                            if _re.search(r'(?i)vba(?:project\w*\.bin|data\.xml)$', n):
                                continue
                            d = z.read(n)
                            if n == '[Content_Types].xml':
                                d = d.replace(mains[0], mains[1])
                                d = _re.sub(rb'<Override[^>]*(?:vbaProject|vbaData)[^>]*/>', b'', d, flags=_re.I)
                            elif n.endswith('.rels'):
                                d = _re.sub(rb'<Relationship[^>]*(?:vbaProject|vbaData)[^>]*/>', b'', d, flags=_re.I)
                            zo.writestr(n, d)
                    try:
                        _convert(k + 'pdf', tmp, dst)
                    finally:
                        shutil.rmtree(td, ignore_errors=True)
                    return
        except zipfile.BadZipFile:
            pass
    try:
        _convert(k + 'pdf', src, dst)
    except RuntimeError as ex:
        if 'convert-failed' not in str(ex) or e not in ('.pptx', '.pptm', '.ppsx', '.potx'):
            raise
        import zipfile, re as _re, tempfile, shutil
        try:
            with zipfile.ZipFile(src) as z:
                if not any(n.lower().startswith('ppt/fonts/') for n in z.namelist()):
                    raise ex
                td = tempfile.mkdtemp()
                tmp = os.path.join(td, 'nofont.pptx')
                with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zo:
                    for n in z.namelist():
                        if n.lower().startswith('ppt/fonts/'):
                            continue
                        d = z.read(n)
                        if n == 'ppt/presentation.xml':
                            d = _re.sub(rb'<p:embeddedFontLst>.*?</p:embeddedFontLst>|<p:embeddedFontLst\s*/>', b'', d, flags=_re.S)
                            d = _re.sub(rb'\s(?:embedTrueTypeFonts|saveSubsetFonts)="[^"]*"', b'', d)
                        elif n == 'ppt/_rels/presentation.xml.rels':
                            d = _re.sub(rb'<Relationship[^>]*Target="fonts/[^"]*"[^>]*/>', b'', d)
                        elif n == '[Content_Types].xml':
                            d = _re.sub(rb'<Override[^>]*PartName="/ppt/fonts/[^"]*"[^>]*/>', b'', d)
                        zo.writestr(z.getinfo(n), d)
        except zipfile.BadZipFile:
            raise ex
        try:
            _convert(k + 'pdf', tmp, dst)
        finally:
            shutil.rmtree(td, ignore_errors=True)

_EXE.update({'docpdf': 'WINWORD.EXE', 'pptpdf': 'POWERPNT.EXE', 'xlspdf': 'EXCEL.EXE'})

def convert_doc(src, dst): _convert('doc', src, dst)
def convert_ppt(src, dst): _convert('ppt', src, dst)
def convert_xls(src, dst): _convert('xls', src, dst)

def _word_open(app, src):
    import time as _t
    kw = dict(ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False, PasswordDocument=_NOPASS, WritePasswordDocument=_NOPASS)
    try:
        d = app.Documents.Open(src, **kw)
    except Exception:
        return app.Documents.Open(src, OpenAndRepair=True, **kw)
    if d is None:
        _t.sleep(2)
        d = app.Documents.Open(src, **kw)
    if d is None:
        try:
            if app.ProtectedViewWindows.Count:
                d = app.ProtectedViewWindows(1).Edit()
        except Exception:
            d = None
    if d is None:
        d = app.Documents.Open(src, OpenAndRepair=True, **kw)
    if d is None:
        raise RuntimeError('Word가 문서를 열지 못함(None)')
    return d


def _xl_open(app, src):
    try:
        return app.Workbooks.Open(src, UpdateLinks=0, ReadOnly=True, Password=_NOPASS,
                                  WriteResPassword=_NOPASS, IgnoreReadOnlyRecommended=True)
    except Exception:
        return app.Workbooks.Open(src, UpdateLinks=0, ReadOnly=True, Password=_NOPASS,
                                  WriteResPassword=_NOPASS, IgnoreReadOnlyRecommended=True, CorruptLoad=1)


def _one(kind, src, dst, pidfile=None):
    import win32com.client as win32
    import pythoncom
    pythoncom.CoInitialize()
    exe = _EXE[kind]
    _real = win32.DispatchEx

    def _dispatch(progid):
        # Office를 띄우는 순간만 잠가서 새로 생긴 프로세스 번호 = 이 변환의 것으로 기록
        with _spawn_lock():
            before = _pids(exe)
            app = _real(progid)
            new = _pids(exe) - before
        if pidfile:
            with open(pidfile, 'w') as f:
                f.write(' '.join(str(p) for p in new))
        return app
    win32.DispatchEx = _dispatch
    try:
        if kind == 'docpdf':
            app = win32.DispatchEx('Word.Application'); app.Visible = False; app.DisplayAlerts = 0
            try:
                d = _word_open(app, src)
                d.ExportAsFixedFormat(dst, 17); d.Close(False)
            finally:
                app.Quit()
        elif kind == 'pptpdf':
            app = win32.DispatchEx('PowerPoint.Application')
            try:
                p = app.Presentations.Open(src, ReadOnly=True, WithWindow=False)
                p.SaveAs(dst, 32); p.Close()
            finally:
                app.Quit()
        elif kind == 'xlspdf':
            app = win32.DispatchEx('Excel.Application'); app.Visible = False; app.DisplayAlerts = False
            try:
                wb = _xl_open(app, src)
                wb.ExportAsFixedFormat(0, dst); wb.Close(False)
            finally:
                app.Quit()
        elif kind == 'doc':
            app = win32.DispatchEx('Word.Application'); app.Visible = False; app.DisplayAlerts = 0
            try:
                d = _word_open(app, src)
                d.SaveAs2(dst, FileFormat=12); d.Close(False)
            finally:
                app.Quit()
        elif kind == 'ppt':
            app = win32.DispatchEx('PowerPoint.Application')
            try:
                p = app.Presentations.Open(src, ReadOnly=True, WithWindow=False)
                p.SaveAs(dst, 24); p.Close()
            finally:
                app.Quit()
        else:
            app = win32.DispatchEx('Excel.Application'); app.Visible = False; app.DisplayAlerts = False
            try:
                wb = _xl_open(app, src)
                wb.SaveAs(dst, FileFormat=51); wb.Close(False)
            finally:
                app.Quit()
    finally:
        pythoncom.CoUninitialize()

if __name__ == '__main__':
    if len(sys.argv) in (5, 6) and sys.argv[1] == '--one':
        _one(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) == 6 else None)
    else:
        print('사용: run_project.py가 convert_doc/convert_ppt/convert_xls를 호출한다. '
              '단독 시험: python convert_office.py --one doc|ppt|xls <src> <dst>')
