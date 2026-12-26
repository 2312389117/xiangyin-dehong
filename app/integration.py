"""Explicit hotkeys, foreground focus, permission checks and conservative paste."""

import ctypes as C
import os
import sys
import time
import wx

WIN = sys.platform == "win32"
KEYS = (
    ["Ctrl + Alt + D", "Ctrl + Alt + S", "F8", "关闭快捷键"]
    if WIN
    else ["Control + Option + D", "Control + Option + S", "F8", "关闭快捷键"]
)
KEY_HELP = "Ctrl + Alt" if WIN else "⌃ Control  +  ⌥ Option"


def copy_plain(text):
    if not text:
        return False
    if not wx.TheClipboard.Open():
        return False
    try:
        ok = wx.TheClipboard.SetData(wx.TextDataObject(text))
        if ok:
            wx.TheClipboard.Flush()
        return bool(ok)
    finally:
        wx.TheClipboard.Close()


if WIN:
    from ctypes import wintypes as W

    u = C.WinDLL("user32", use_last_error=True)
    k = C.WinDLL("kernel32", use_last_error=True)
    u.GetForegroundWindow.restype = W.HWND
    u.GetAsyncKeyState.argtypes = [C.c_int]
    u.GetAsyncKeyState.restype = C.c_short
    u.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
    u.GetWindowThreadProcessId.restype = W.DWORD
    u.GetWindowLongW.argtypes = [W.HWND, C.c_int]
    u.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
    u.GetClipboardSequenceNumber.restype = W.DWORD
    k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
    k.OpenProcess.restype = W.HANDLE
    k.QueryFullProcessImageNameW.argtypes = [
        W.HANDLE,
        W.DWORD,
        W.LPWSTR,
        C.POINTER(W.DWORD),
    ]
    k.CloseHandle.argtypes = [W.HANDLE]

    class GUIINFO(C.Structure):
        _fields_ = [
            ("size", W.DWORD),
            ("flags", W.DWORD),
            ("active", W.HWND),
            ("focus", W.HWND),
            ("capture", W.HWND),
            ("menu", W.HWND),
            ("move", W.HWND),
            ("caret", W.HWND),
            ("rect", W.RECT),
        ]

    u.GetGUIThreadInfo.argtypes = [W.DWORD, C.POINTER(GUIINFO)]

    class KBD(C.Structure):
        _fields_ = [
            ("vk", W.WORD),
            ("scan", W.WORD),
            ("flags", W.DWORD),
            ("time", W.DWORD),
            ("extra", C.c_size_t),
        ]

    class MI(C.Structure):
        _fields_ = [
            ("x", W.LONG),
            ("y", W.LONG),
            ("data", W.DWORD),
            ("flags", W.DWORD),
            ("time", W.DWORD),
            ("extra", C.c_size_t),
        ]

    class INPUTDATA(C.Union):
        _fields_ = [("keyboard", KBD), ("mouse", MI)]

    class INPUT(C.Structure):
        _fields_ = [("type", W.DWORD), ("data", INPUTDATA)]

    u.SendInput.argtypes = [W.UINT, C.POINTER(INPUT), C.c_int]
    u.SendInput.restype = W.UINT

    def microphone_permission(action):
        action(True)

    class Shortcut:
        def __init__(self, win, start, end):
            self.win, self.start, self.end = win, start, end
            self.active = False
            self.held = False
            self.ident = wx.NewIdRef()
            win.Bind(wx.EVT_HOTKEY, self.down, id=int(self.ident))

        def set(self, index):
            self.close()
            if index == 3:
                return True
            self.code = [ord("D"), ord("S"), 0x77][index]
            modifiers = (wx.MOD_ALT | wx.MOD_CONTROL) if index < 2 else 0
            self.active = self.win.RegisterHotKey(int(self.ident), modifiers, self.code)
            return self.active

        def down(self, e):
            if self.active and not self.held:
                self.held = True
                self.start()

        def tick(self):
            if self.held and not u.GetAsyncKeyState(self.code) & 0x8000:
                self.held = False
                self.end()

        def close(self):
            if self.active:
                self.win.UnregisterHotKey(int(self.ident))
            self.active = self.held = False

    def clipboard_id():
        return u.GetClipboardSequenceNumber()

    def allowed():
        return True

    def focus():
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return None
        pid = W.DWORD()
        tid = u.GetWindowThreadProcessId(hwnd, C.byref(pid))
        if not tid or pid.value == os.getpid():
            return None
        info = GUIINFO()
        info.size = C.sizeof(info)
        if not u.GetGUIThreadInfo(tid, C.byref(info)) or not info.focus:
            return None
        buf = C.create_unicode_buffer(256)
        u.GetClassNameW(info.focus, buf, len(buf))
        if "edit" in buf.value.lower() and u.GetWindowLongW(info.focus, -16) & 32:
            return None
        return pid.value, hwnd, info.focus

    def is_codex(target):
        if not target:
            return False
        proc = k.OpenProcess(0x1000, False, target[0])
        if not proc:
            return False
        try:
            buf = C.create_unicode_buffer(4096)
            size = W.DWORD(len(buf))
            return bool(
                k.QueryFullProcessImageNameW(proc, 0, buf, C.byref(size))
                and os.path.basename(buf.value).lower() == "codex.exe"
            )
        finally:
            k.CloseHandle(proc)

    def modifiers_down():
        return any(u.GetAsyncKeyState(c) & 0x8000 for c in (16, 17, 18, 91, 92))

    def key_paste():
        events = (INPUT * 4)()
        for e, (vk, flags) in zip(events, ((17, 0), (86, 0), (86, 2), (17, 2))):
            e.type = 1
            e.data.keyboard = KBD(vk, 0, flags, 0, 0)
        done = u.SendInput(len(events), events, C.sizeof(INPUT))
        if 0 < done < 4:
            clean = (INPUT * 2)(events[2], events[3])
            u.SendInput(2, clean, C.sizeof(INPUT))
        return done == 4

    def stage(text):
        # Refuse to replace a file, rich content, or other non-plain item.
        if not wx.TheClipboard.Open():
            return None
        try:
            saved = ""
            had = bool(u.CountClipboardFormats())
            if had:
                if any(u.IsClipboardFormatAvailable(x) for x in (2, 8, 15, 17)):
                    return None
                for name in (
                    "HTML Format",
                    "Rich Text Format",
                    "PNG",
                    "ExcludeClipboardContentFromMonitorProcessing",
                ):
                    if u.IsClipboardFormatAvailable(
                        u.RegisterClipboardFormatW(C.c_wchar_p(name))
                    ):
                        return None
                data = wx.TextDataObject()
                if not wx.TheClipboard.GetData(data):
                    return None
                saved = data.GetText()
                if len(saved) > 500000:
                    return None
            if not wx.TheClipboard.SetData(wx.TextDataObject(text)):
                return None
        finally:
            wx.TheClipboard.Close()
        seq = clipboard_id()

        def restore():
            if seq != clipboard_id() or not wx.TheClipboard.Open():
                return
            try:
                if seq != clipboard_id():
                    return
                if had:
                    wx.TheClipboard.SetData(wx.TextDataObject(saved))
                    wx.TheClipboard.Flush()
                else:
                    wx.TheClipboard.Clear()
            finally:
                wx.TheClipboard.Close()

        return restore
else:
    import AppKit as A
    import Quartz as Q
    from ApplicationServices import (
        AXIsProcessTrusted,
        AXUIElementCreateSystemWide,
        AXUIElementCopyAttributeValue,
    )
    import objc

    # Loading the system framework directly also works with Intel Python builds
    # lacking a Swift CoreMedia runtime search path.
    A.NSBundle.bundleWithPath_(
        "/System/Library/Frameworks/AVFoundation.framework"
    ).load()
    objc.registerMetaDataForSelector(
        b"AVCaptureDevice",
        b"requestAccessForMediaType:completionHandler:",
        {
            "arguments": {
                3: {
                    "callable": {
                        "retval": {"type": b"v"},
                        "arguments": {0: {"type": b"^v"}, 1: {"type": b"Z"}},
                    }
                }
            }
        },
    )
    av_device = objc.lookUpClass("AVCaptureDevice")

    def microphone_permission(action):
        kind = "soun"
        status = av_device.authorizationStatusForMediaType_(kind)
        if status == 0:
            av_device.requestAccessForMediaType_completionHandler_(
                kind, lambda granted: wx.CallAfter(action, bool(granted))
            )
        else:
            action(status == 3)

    c = C.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
    ptr = C.c_void_p
    u32 = C.c_uint32

    class KeyID(C.Structure):
        _fields_ = [("signature", u32), ("value", u32)]

    class Type(C.Structure):
        _fields_ = [("klass", u32), ("kind", u32)]

    def carbon(name, returns, *args):
        fn = getattr(c, name)
        fn.restype = returns
        fn.argtypes = list(args)
        return fn

    app_target = carbon("GetApplicationEventTarget", ptr)
    event_kind = carbon("GetEventKind", u32, ptr)
    PROC = C.CFUNCTYPE(C.c_int32, ptr, ptr, ptr)
    addhandler = carbon(
        "InstallEventHandler",
        C.c_int32,
        ptr,
        PROC,
        u32,
        C.POINTER(Type),
        ptr,
        C.POINTER(ptr),
    )
    register = carbon(
        "RegisterEventHotKey", C.c_int32, u32, u32, KeyID, ptr, u32, C.POINTER(ptr)
    )
    unregister = carbon("UnregisterEventHotKey", C.c_int32, ptr)
    remove = carbon("RemoveEventHandler", C.c_int32, ptr)
    get_param = carbon(
        "GetEventParameter", C.c_int32, ptr, u32, u32, ptr, u32, ptr, ptr
    )

    class Shortcut:
        def __init__(self, win, start, end):
            self.start, self.end = start, end
            self.held = False
            self.ref, self.handler = ptr(), ptr()
            self.proc = PROC(self.on_event)
            self.id = KeyID(int.from_bytes(b"XiDh", "big"), 1)
            types = (Type * 2)(Type(0x6B657962, 5), Type(0x6B657962, 6))
            self.installed = (
                addhandler(
                    app_target(), self.proc, 2, types, None, C.byref(self.handler)
                )
                == 0
            )

        def set(self, index):
            if self.ref.value:
                unregister(self.ref)
            self.ref = ptr()
            self.held = False
            if index == 3:
                return True
            return (
                self.installed
                and register(
                    [2, 1, 100][index],
                    (4096 | 2048) if index < 2 else 0,
                    self.id,
                    app_target(),
                    0,
                    C.byref(self.ref),
                )
                == 0
            )

        def on_event(self, next_handler, event, unused):
            got = KeyID()
            if (
                get_param(
                    event,
                    0x2D2D2D2D,
                    0x686B6964,
                    None,
                    C.sizeof(got),
                    None,
                    C.byref(got),
                )
                != 0
                or got.signature != self.id.signature
                or got.value != self.id.value
            ):
                return -9874
            down = event_kind(event) == 5
            if down != self.held:
                self.held = down
                wx.CallAfter(self.start if down else self.end)
            return 0

        def tick(self):
            pass

        def close(self):
            self.set(3)
            if self.handler.value:
                remove(self.handler)
            self.handler = ptr()

    def clipboard_id():
        return A.NSPasteboard.generalPasteboard().changeCount()

    def allowed():
        return bool(AXIsProcessTrusted())

    def focus():
        a = A.NSWorkspace.sharedWorkspace().frontmostApplication()
        if not a or a.processIdentifier() == os.getpid():
            return None
        ax_id = 0
        if allowed():
            _, field = AXUIElementCopyAttributeValue(
                AXUIElementCreateSystemWide(), "AXFocusedUIElement", None
            )
            if field is not None:
                _, role = AXUIElementCopyAttributeValue(field, "AXSubrole", None)
                if str(role) == "AXSecureTextField":
                    return None
                # AX objects compare by underlying element, even across lookups.
                ax_id = field
        return a.processIdentifier(), str(a.bundleIdentifier() or ""), ax_id

    def is_codex(target):
        return bool(target and target[1].lower() == "com.openai.codex")

    def modifiers_down():
        flags = Q.CGEventSourceFlagsState(Q.kCGEventSourceStateCombinedSessionState)
        return bool(
            flags
            & (
                Q.kCGEventFlagMaskShift
                | Q.kCGEventFlagMaskControl
                | Q.kCGEventFlagMaskAlternate
                | Q.kCGEventFlagMaskCommand
            )
        )

    def key_paste():
        for down in (True, False):
            ev = Q.CGEventCreateKeyboardEvent(None, 9, down)
            Q.CGEventSetFlags(ev, Q.kCGEventFlagMaskCommand)
            Q.CGEventPost(Q.kCGHIDEventTap, ev)
        return True

    def stage(text):
        pb = A.NSPasteboard.generalPasteboard()
        before = pb.changeCount()
        saved = []
        budget = 1_000_000
        for item in pb.pasteboardItems() or []:
            if any(
                k in item.types()
                for k in (
                    "org.nspasteboard.ConcealedType",
                    "org.nspasteboard.TransientType",
                    "public.file-url",
                )
            ):
                return None
            cached = A.NSPasteboardItem.alloc().init()
            for t in item.types():
                data = item.dataForType_(t)
                if data is None:
                    return None
                budget -= len(data)
                if budget < 0 or not cached.setData_forType_(data, t):
                    return None
            saved.append(cached)
        if before != pb.changeCount():
            return None
        pb.clearContents()
        if not pb.setString_forType_(text, A.NSPasteboardTypeString):
            if saved:
                pb.writeObjects_(saved)
            return None
        seq = pb.changeCount()

        def restore():
            if pb.changeCount() == seq:
                pb.clearContents()
                if saved:
                    pb.writeObjects_(saved)

        return restore


def destination():
    try:
        return focus(), clipboard_id()
    except Exception:
        return None, 0


def insert(text, original, report, valid, deadline=None):
    """Do not send Enter. Abort on a focus/clipboard change or stale result."""
    if not valid():
        return
    if not text or not original or not original[0]:
        report("结果留在窗口，请点复制")
        return
    try:
        if not allowed():
            report("请在辅助功能中允许乡音输入，或点复制")
            return
        if destination() != original:
            report("窗口或剪贴板已变动，请点复制")
            return
        if modifiers_down():
            deadline = deadline or time.monotonic() + 1.6
            if time.monotonic() < deadline:
                wx.CallLater(75, insert, text, original, report, valid, deadline)
                return
            report("请松开修饰键，然后点复制")
            return
        restore = stage(text)
        if not restore:
            report("已保留原剪贴板，请点复制")
            return
        try:
            if not valid() or original[0] != focus() or modifiers_down():
                report("输入位置发生变化，请点复制")
                return
            ok = key_paste()
            report("已请求粘贴，未上屏可点复制" if ok else "未能粘贴，请点复制")
        finally:
            wx.CallLater(750, restore)
    except Exception:
        report("未能自动输入，请点复制")
