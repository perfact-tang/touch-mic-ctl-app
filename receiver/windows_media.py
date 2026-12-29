"""Windows zero-dependency screenshot capture (JPEG) and clipboard image staging (CF_DIB)."""
import ctypes
import ctypes.wintypes as wt
import time

from media_store import save_received_image

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
SRCCOPY = 0x00CC0020
CAPTUREBLT = 0x40000000


class _GdiplusStartupInput(ctypes.Structure):
    _fields_ = [
        ("GdiplusVersion", wt.UINT),
        ("DebugEventCallback", ctypes.c_void_p),
        ("SuppressBackgroundThread", wt.BOOL),
        ("SuppressExternalCodecs", wt.BOOL),
    ]


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wt.DWORD),
        ("Data2", wt.WORD),
        ("Data3", wt.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


_CLSID_JPEG = _GUID(
    0x557CF401, 0x1A04, 0x11D3,
    (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E),
)
_CLSID_BMP = _GUID(
    0x557CF400, 0x1A04, 0x11D3,
    (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E),
)


def _setup_apis():
    gdiplus = ctypes.windll.gdiplus
    ole32 = ctypes.windll.ole32
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    kernel32 = ctypes.windll.kernel32

    user32.GetDC.argtypes = [wt.HWND]
    user32.GetDC.restype = wt.HDC
    user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int

    gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
    gdi32.CreateCompatibleDC.restype = wt.HDC
    gdi32.DeleteDC.argtypes = [wt.HDC]
    gdi32.DeleteDC.restype = wt.BOOL
    gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
    gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
    gdi32.SelectObject.restype = wt.HGDIOBJ
    gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
    gdi32.DeleteObject.restype = wt.BOOL
    gdi32.BitBlt.argtypes = [
        wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD,
    ]
    gdi32.BitBlt.restype = wt.BOOL

    ole32.CreateStreamOnHGlobal.argtypes = [wt.HGLOBAL, wt.BOOL, ctypes.POINTER(ctypes.c_void_p)]
    ole32.GetHGlobalFromStream.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.HGLOBAL)]

    kernel32.GlobalSize.argtypes = [wt.HGLOBAL]
    kernel32.GlobalSize.restype = ctypes.c_size_t
    kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalUnlock.restype = wt.BOOL

    gdiplus.GdiplusStartup.argtypes = [
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(_GdiplusStartupInput), ctypes.c_void_p
    ]
    gdiplus.GdiplusShutdown.argtypes = [ctypes.c_void_p]
    gdiplus.GdipCreateBitmapFromHBITMAP.argtypes = [wt.HBITMAP, wt.HPALETTE, ctypes.POINTER(ctypes.c_void_p)]
    gdiplus.GdipSaveImageToStream.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(_GUID), ctypes.c_void_p
    ]
    gdiplus.GdipLoadImageFromFile.argtypes = [wt.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
    gdiplus.GdipDisposeImage.argtypes = [ctypes.c_void_p]

    return gdiplus, ole32, user32, gdi32, kernel32


def _release_com(ptr):
    if not ptr:
        return
    vtbl = ctypes.cast(ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(vtbl[2])(ptr)


def _save_gp_image_bytes(gdiplus, ole32, kernel32, gp_image, clsid):
    stream = ctypes.c_void_p()
    if ole32.CreateStreamOnHGlobal(None, True, ctypes.byref(stream)) != 0:
        raise OSError("CreateStreamOnHGlobal failed")
    try:
        if gdiplus.GdipSaveImageToStream(gp_image, stream, ctypes.byref(clsid), None) != 0:
            raise OSError("GdipSaveImageToStream failed")
        hmem = wt.HGLOBAL()
        if ole32.GetHGlobalFromStream(stream, ctypes.byref(hmem)) != 0:
            raise OSError("GetHGlobalFromStream failed")
        size = kernel32.GlobalSize(hmem)
        ptr = kernel32.GlobalLock(hmem)
        if not ptr or size <= 0:
            raise OSError("GlobalLock failed")
        try:
            return ctypes.string_at(ptr, size)
        finally:
            kernel32.GlobalUnlock(hmem)
    finally:
        _release_com(stream)


def capture_screenshot():
    """Capture the virtual desktop as JPEG bytes."""
    gdiplus, ole32, user32, gdi32, kernel32 = _setup_apis()
    try:
        fn = user32.SetProcessDpiAwarenessContext
        fn.argtypes = [ctypes.c_void_p]
        fn.restype = wt.BOOL
        fn(ctypes.c_void_p(-4))
    except Exception:
        pass

    token = ctypes.c_void_p()
    si = _GdiplusStartupInput(1, None, False, False)
    if gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(si), None) != 0:
        raise OSError("GdiplusStartup failed")
    try:
        vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
        vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        vw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
        vh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
        if vw <= 0 or vh <= 0:
            raise OSError("Invalid screen dimensions")

        hdc = user32.GetDC(None)
        if not hdc:
            raise OSError("GetDC failed")
        memdc = gdi32.CreateCompatibleDC(hdc)
        hbmp = gdi32.CreateCompatibleBitmap(hdc, vw, vh)
        gp_bmp = ctypes.c_void_p()
        try:
            old = gdi32.SelectObject(memdc, hbmp)
            try:
                if not gdi32.BitBlt(memdc, 0, 0, vw, vh, hdc, vx, vy, SRCCOPY | CAPTUREBLT):
                    if not gdi32.BitBlt(memdc, 0, 0, vw, vh, hdc, vx, vy, SRCCOPY):
                        raise OSError("BitBlt failed")
            finally:
                gdi32.SelectObject(memdc, old)
            if gdiplus.GdipCreateBitmapFromHBITMAP(hbmp, None, ctypes.byref(gp_bmp)) != 0:
                raise OSError("GdipCreateBitmapFromHBITMAP failed")
            return _save_gp_image_bytes(gdiplus, ole32, kernel32, gp_bmp, _CLSID_JPEG)
        finally:
            if gp_bmp:
                gdiplus.GdipDisposeImage(gp_bmp)
            if hbmp:
                gdi32.DeleteObject(hbmp)
            if memdc:
                gdi32.DeleteDC(memdc)
            user32.ReleaseDC(None, hdc)
    finally:
        gdiplus.GdiplusShutdown(token)


def _image_file_to_dib(path):
    gdiplus, ole32, _, _, kernel32 = _setup_apis()
    token = ctypes.c_void_p()
    si = _GdiplusStartupInput(1, None, False, False)
    if gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(si), None) != 0:
        raise OSError("GdiplusStartup failed")
    try:
        gp_img = ctypes.c_void_p()
        if gdiplus.GdipLoadImageFromFile(str(path), ctypes.byref(gp_img)) != 0:
            raise OSError("GdipLoadImageFromFile failed")
        try:
            bmp = _save_gp_image_bytes(gdiplus, ole32, kernel32, gp_img, _CLSID_BMP)
            if len(bmp) <= 14 or bmp[:2] != b"BM":
                raise OSError("Invalid BMP conversion")
            return bmp[14:]  # Strip BITMAPFILEHEADER -> CF_DIB
        finally:
            gdiplus.GdipDisposeImage(gp_img)
    finally:
        gdiplus.GdiplusShutdown(token)


def stage_image(data, ext="jpg", base_dir=None):
    """Save image to ~/Pictures/TouchMic and place CF_DIB on Windows clipboard.

    Returns (saved_path, clipboard_ok).
    """
    saved = save_received_image(data, ext, base_dir=base_dir)
    clipboard_ok = False
    try:
        import win32clipboard as clipboard
        import win32con as wc
        import win32gui as gui

        dib = _image_file_to_dib(saved)
        owner = gui.CreateWindowEx(0, "STATIC", "TouchMic", 0, 0, 0, 0, 0, 0, 0, 0, None)
        try:
            for attempt in range(6):
                try:
                    clipboard.OpenClipboard(owner)
                    break
                except Exception:
                    if attempt == 5:
                        raise
                    time.sleep(0.04)
            try:
                clipboard.EmptyClipboard()
                clipboard.SetClipboardData(wc.CF_DIB, dib)
                clipboard_ok = True
            finally:
                clipboard.CloseClipboard()
        finally:
            gui.DestroyWindow(owner)
    except Exception:
        clipboard_ok = False
    return saved, clipboard_ok
