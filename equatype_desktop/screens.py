"""Which part of which monitor the window may use.

Tk only knows the primary screen (winfo_screenwidth/height), so on its own it would pull a
window on a second monitor back to the first one. Here the OS is asked instead:
  * Windows: the work area (screen minus the taskbar) of the monitor nearest a point, and the
    bounds of the whole virtual desktop (all monitors, which can start at negative x or y).
  * macOS: NSScreen.visibleFrame of every screen (minus the menu bar and the Dock).
Every function returns None when it cannot tell; the caller then falls back to the primary
screen. Areas are (left, top, right, bottom) in Tk's screen coordinates (y grows downwards).
"""
import sys

_U32 = None


def _user32():
    global _U32
    if _U32 is None:
        import ctypes
        from ctypes import wintypes

        class RECT(ctypes.Structure):
            _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                        ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT), ("rcWork", RECT),
                        ("dwFlags", wintypes.DWORD)]

        u = ctypes.WinDLL("user32", use_last_error=True)
        u.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
        u.MonitorFromPoint.restype = wintypes.HMONITOR
        u.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(MONITORINFO))
        u.GetMonitorInfoW.restype = wintypes.BOOL
        u.GetSystemMetrics.argtypes = (ctypes.c_int,)
        u.GetSystemMetrics.restype = ctypes.c_int
        u._MONITORINFO = MONITORINFO
        _U32 = u
    return _U32


def win_work_area(x, y):
    """Work area of the monitor nearest the point (x, y), or None."""
    try:
        import ctypes
        from ctypes import wintypes
        u = _user32()
        mon = u.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)    # MONITOR_DEFAULTTONEAREST
        if not mon:
            return None
        info = u._MONITORINFO()
        info.cbSize = ctypes.sizeof(info)
        if not u.GetMonitorInfoW(mon, ctypes.byref(info)):
            return None
        r = info.rcWork
        return (r.left, r.top, r.right, r.bottom)
    except Exception:
        return None


def win_virtual_bounds():
    """All monitors together, (left, top, right, bottom), or None."""
    try:
        u = _user32()
        l, t = u.GetSystemMetrics(76), u.GetSystemMetrics(77)          # SM_X/YVIRTUALSCREEN
        w, h = u.GetSystemMetrics(78), u.GetSystemMetrics(79)          # SM_CX/CYVIRTUALSCREEN
        if w <= 0 or h <= 0:
            return None
        return (l, t, l + w, t + h)
    except Exception:
        return None


def mac_areas_from_frames(frames):
    """Cocoa frames -> Tk areas. frames = [(x, y, w, h) of visibleFrame, (x, y, w, h) of frame],
    one pair per screen, the main screen first. Cocoa's origin is the bottom-left corner of the
    main screen with y growing upwards; Tk's is the top-left corner with y growing downwards."""
    if not frames:
        return None
    main_h = frames[0][1][3]
    out = []
    for (vx, vy, vw, vh), _ in frames:
        top = main_h - (vy + vh)
        out.append((int(vx), int(top), int(vx + vw), int(top + vh)))
    return out


def mac_areas():
    try:
        from AppKit import NSScreen
        frames = []
        for s in NSScreen.screens():
            v, f = s.visibleFrame(), s.frame()
            frames.append(((v.origin.x, v.origin.y, v.size.width, v.size.height),
                           (f.origin.x, f.origin.y, f.size.width, f.size.height)))
        return mac_areas_from_frames(frames)
    except Exception:
        return None


def work_area(x, y, w, h, platform=None):
    """The usable area of the monitor the window (x, y, w, h) is on, or None."""
    platform = platform or sys.platform
    if platform.startswith("win"):
        return win_work_area(x + w // 2, y + 10)
    if platform == "darwin":
        from . import ui_layout as U
        areas = mac_areas()
        return U.pick_area(areas, x, y, w, h) if areas else None
    return None


def virtual_bounds(platform=None):
    """(left, top, right, bottom) of all monitors together, or None."""
    platform = platform or sys.platform
    if platform.startswith("win"):
        return win_virtual_bounds()
    if platform == "darwin":
        areas = mac_areas()
        if areas:
            return (min(a[0] for a in areas), min(a[1] for a in areas),
                    max(a[2] for a in areas), max(a[3] for a in areas))
    return None
