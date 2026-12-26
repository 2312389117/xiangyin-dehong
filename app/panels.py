"""Native preferences, personal dictionary and non-activating recording status."""

import threading, os
import wx
import datafiles as df
import integration as hot
from design import GREEN, INK, PAPER, GRAY, nativefont


class Dialog(wx.Dialog):
    def __init__(self, frame, title):
        super().__init__(frame, title=title, style=wx.DEFAULT_DIALOG_STYLE)
        self.frame = frame
        self.SetBackgroundColour(PAPER)
        self.body = wx.BoxSizer(wx.VERTICAL)
        self.SetFont(nativefont(self, 14))

    def line(self, control, bottom=12):
        self.body.Add(control, 0, wx.EXPAND | wx.BOTTOM, self.FromDIP(bottom))
        return control

    def text(self, s, bold=False):
        w = wx.StaticText(self, label=s)
        w.SetFont(nativefont(self, 14 if bold else 13, bold))
        w.SetForegroundColour(INK if bold else GRAY)
        w.Wrap(self.FromDIP(401))
        return self.line(w, 8)

    def finish(self):
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.AddStretchSpacer()
        buttons.Add(wx.Button(self, wx.ID_CANCEL, "取消"), 0, wx.RIGHT, self.FromDIP(6))
        done = wx.Button(self, wx.ID_OK, "保存")
        buttons.Add(done)
        done.Bind(wx.EVT_BUTTON, self.accept)
        self.body.Add(buttons, 0, wx.EXPAND | wx.TOP, self.FromDIP(4))
        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(self.body, 0, wx.EXPAND | wx.ALL, self.FromDIP(20))
        self.SetSizerAndFit(outer)
        self.CentreOnParent()


class Dictionary(Dialog):
    def __init__(self, frame):
        super().__init__(frame, "个人词库")
        self.text("把经常听错的词改过来", True)
        self.text(
            "每行写一组，例如「芒仕=芒市」。会直接替换匹配的字词，尽量写清上下文，避免误改普通词。"
        )
        self.text("增强模式也支持每行写一个提示词，例如「姐告口岸」。")
        self.field = self.line(
            wx.TextCtrl(
                self,
                value=frame.cfg["vocab"],
                size=self.FromDIP((402, 210)),
                style=wx.TE_MULTILINE,
            )
        )
        self.field.SetName("个人词库")
        self.field.SetFont(nativefont(self, 15))
        self.text("最多 25 行。只保存在这台电脑上，清空并保存即可删除。")
        self.finish()

    def accept(self, e):
        from recognizer import dictionary

        value = self.field.GetValue().strip()
        try:
            dictionary(value)
        except ValueError as err:
            wx.MessageBox(str(err), "检查词库", wx.OK | wx.ICON_INFORMATION, self)
            return
        self.value = value
        self.EndModal(wx.ID_OK)


class Preferences(Dialog):
    def __init__(self, frame):
        super().__init__(frame, "听写设置")
        cfg = frame.cfg
        self.text("麦克风", True)
        options = ["跟随系统默认输入"]
        self.missing = False
        try:
            from capture import microphone_list

            options.extend(name for i, name in microphone_list())
        except Exception:
            pass
        self.devices = options[:]
        if cfg["mic"] and cfg["mic"] not in options:
            self.devices.append(cfg["mic"])
            options.append("未连接 · " + cfg["mic"])
        self.mic = self.line(
            wx.Choice(self, choices=options, size=self.FromDIP((402, 30)))
        )
        self.mic.SetName("麦克风")
        self.mic.SetSelection(self.devices.index(cfg["mic"]) if cfg["mic"] else 0)
        self.text("全局快捷键", True)
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.key = wx.Choice(self, choices=hot.KEYS)
        self.key.SetName("快捷键")
        self.key.SetSelection(cfg["key"])
        self.toggle = wx.Choice(
            self, choices=["按住说，松开停", "按一次开始，再按一次停止"]
        )
        self.toggle.SetSelection(int(cfg["toggle"]))
        self.toggle.SetName("录音方式")
        row.Add(self.key, 1, wx.RIGHT | wx.EXPAND, self.FromDIP(8))
        row.Add(self.toggle, 2, wx.EXPAND)
        self.line(row, 8)
        self.auto = self.line(
            wx.CheckBox(self, label="用快捷键听写后，自动粘贴到原来的窗口"), 7
        )
        self.auto.SetValue(cfg["auto"])
        self.text(
            "不会自动按回车。请避开密码框。剪贴板历史或接收应用可能保留文字。点主窗口按钮时只预览。"
        )
        if not df.WIN:
            self.text(
                "自动粘贴需在「隐私与安全性 → 辅助功能」中允许乡音输入。麦克风权限在首次听写时申请。"
            )
            links = wx.BoxSizer(wx.HORIZONTAL)
            for label, key in [
                ("麦克风权限", "Microphone"),
                ("辅助功能权限", "Accessibility"),
            ]:
                button = wx.Button(self, label=label)
                button.Bind(wx.EVT_BUTTON, lambda e, k=key: self.openprivacy(k))
                links.Add(button, 1, wx.RIGHT, self.FromDIP(4))
            self.line(links)
        else:
            button = self.line(wx.Button(self, label="打开 Windows 麦克风隐私设置"))
            button.Bind(wx.EVT_BUTTON, lambda e: self.openprivacy("Microphone"))
        self.text("识别模型", True)
        self.plus = self.line(
            wx.CheckBox(self, label="使用增强识别  ·  Qwen3-ASR 0.6B"), 6
        )
        on = df.present(df.USER / df.PLUS)
        self.plus.Enable(on)
        self.plus.SetValue(bool(cfg["enhanced"] and on))
        if on:
            self.text("已就绪。长于 20 秒的语句自动使用基础识别。")
        else:
            self.text(
                "基础版已内置。增强包约 879 MB，需预留 2.4 GB 磁盘空间。仅下载模型时联网，也可从本地导入。"
            )
            row = wx.BoxSizer(wx.HORIZONTAL)
            for label, local in [("下载增强包", False), ("导入原始压缩包", True)]:
                button = wx.Button(self, label=label)
                button.Bind(wx.EVT_BUTTON, lambda e, b=local: self.upgrade(b))
                row.Add(button, 1, wx.RIGHT, self.FromDIP(4))
            self.line(row, 8)
        self.text("乡音输入  " + df.VERSION + "   ·   本地识别，录音不会写入文件")
        self.finish()

    def openprivacy(self, key):
        try:
            if df.WIN:
                os.startfile("ms-settings:privacy-microphone")
            else:
                import AppKit

                AppKit.NSWorkspace.sharedWorkspace().openURL_(
                    AppKit.NSURL.URLWithString_(
                        "x-apple.systempreferences:com.apple.preference.security?Privacy_"
                        + key
                    )
                )
        except Exception:
            wx.MessageBox("请从系统设置打开隐私权限。", "乡音输入", parent=self)

    def values(self):
        idx = self.mic.GetSelection()
        return dict(
            mic=self.devices[idx] if idx > 0 else "",
            key=self.key.GetSelection(),
            auto=self.auto.GetValue(),
            toggle=self.toggle.GetSelection() == 1,
            enhanced=self.plus.GetValue(),
        )

    def accept(self, e):
        self.result = self.values()
        self.EndModal(wx.ID_OK)

    def upgrade(self, local):
        path = None
        if local:
            with wx.FileDialog(
                self,
                "选择 " + df.PLUS + ".tar.bz2",
                wildcard="原始模型包 (*.tar.bz2)|*.tar.bz2",
                style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
            ) as fd:
                if fd.ShowModal() != wx.ID_OK:
                    return
                path = fd.GetPath()
        else:
            if (
                wx.MessageBox(
                    "从 GitHub 的 sherpa-onnx 发布页下载 Qwen3-ASR 增强模型。仅发送下载请求，不上传听写内容。现在下载吗？",
                    "下载增强包 · 879 MB",
                    wx.YES_NO | wx.ICON_INFORMATION,
                    self,
                )
                != wx.YES
            ):
                return
        self.result = self.values()
        self.local = path
        self.EndModal(wx.ID_APPLY)


class Download(wx.Dialog):
    def __init__(self, frame, local):
        super().__init__(frame, title="准备增强模型")
        self.cancel = threading.Event()
        self.done = False
        self.note = wx.StaticText(self, label="正在准备…", size=self.FromDIP((342, 28)))
        self.gauge = wx.Gauge(self, range=1000, size=self.FromDIP((342, 12)))
        self.button = wx.Button(self, label="取消")
        self.button.Bind(wx.EVT_BUTTON, self.stop)
        self.Bind(wx.EVT_CLOSE, self.stop)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(self.note, 0, wx.TOP | wx.LEFT | wx.RIGHT, self.FromDIP(20))
        s.Add(self.gauge, 0, wx.LEFT | wx.RIGHT, self.FromDIP(20))
        s.Add(self.button, 0, wx.ALL | wx.ALIGN_RIGHT, self.FromDIP(20))
        self.SetSizerAndFit(s)
        self.CentreOnParent()
        self.last = -1
        self.error = ""
        threading.Thread(target=self.load, args=(local,), daemon=True).start()

    def on_key(self, e):
        if e.GetKeyCode() == wx.WXK_ESCAPE:
            self.stop(e)
        else:
            e.Skip()

    def stop(self, e):
        self.cancel.set()
        self.button.Disable()
        self.note.SetLabel("正在停止并清理临时文件…")
        if hasattr(e, "CanVeto") and e.CanVeto():
            e.Veto()

    def report(self, title, num):
        n = int(num * 1000)
        if n != self.last:
            self.last = n
            wx.CallAfter(self.update, title, n)

    def update(self, title, n):
        if not self.done and not self.cancel.is_set():
            self.note.SetLabel(title)
            self.gauge.SetValue(n)

    def load(self, path):
        try:
            df.acquire_plus(self.report, self.cancel, path)
        except InterruptedError:
            pass
        except ValueError as exc:
            self.error = str(exc)
        except Exception:
            self.error = "下载或读取失败。可重试，或在发布说明中下载原始增强包后导入。"
        wx.CallAfter(self.finish)

    def finish(self):
        self.done = True
        self.EndModal(wx.ID_OK if df.present(df.USER / df.PLUS) else wx.ID_CANCEL)


class Badge:
    """Short status, never the words themselves. No keyboard focus change."""

    def __init__(self):
        self.win = None

    def show(self, text):
        if df.WIN:
            if not self.win:
                self.win = wx.Frame(
                    None, style=wx.FRAME_NO_TASKBAR | wx.STAY_ON_TOP | wx.BORDER_NONE
                )
                self.win.SetBackgroundColour(GREEN)
                self.win.SetClientSize(self.win.FromDIP((236, 44)))
                self.t = wx.StaticText(
                    self.win,
                    label="",
                    style=wx.ALIGN_CENTER | wx.ST_NO_AUTORESIZE,
                    pos=self.win.FromDIP(wx.Point(4, 10)),
                    size=self.win.FromDIP((228, 27)),
                )
                self.t.SetForegroundColour("#FFFFFF")
                self.t.SetFont(nativefont(self.t, 14, True))
                area = wx.GetClientDisplayRect()
                self.win.Move(
                    (
                        area.x + (area.width - self.win.GetSize().width) // 2,
                        area.y + area.height - self.win.FromDIP(92),
                    )
                )
            self.t.SetLabel(text)
            if not self.win.IsShown():
                self.win.ShowWithoutActivating()
        else:
            import AppKit as A

            if not self.win:
                bounds = A.NSScreen.mainScreen().visibleFrame()
                rect = A.NSMakeRect(
                    bounds.origin.x + (bounds.size.width - 224) / 2,
                    bounds.origin.y + 46,
                    224,
                    40,
                )
                self.win = (
                    A.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
                        rect,
                        A.NSWindowStyleMaskNonactivatingPanel,
                        A.NSBackingStoreBuffered,
                        False,
                    )
                )
                self.win.setLevel_(A.NSStatusWindowLevel)
                self.win.setCollectionBehavior_(
                    A.NSWindowCollectionBehaviorCanJoinAllSpaces
                    | A.NSWindowCollectionBehaviorFullScreenAuxiliary
                )
                self.win.setHidesOnDeactivate_(False)
                self.win.setIgnoresMouseEvents_(True)
                self.win.setOpaque_(False)
                self.win.setBackgroundColor_(A.NSColor.clearColor())
                content = self.win.contentView()
                content.setWantsLayer_(True)
                layer = content.layer()
                layer.setCornerRadius_(20)
                layer.setBackgroundColor_(
                    A.NSColor.colorWithSRGBRed_green_blue_alpha_(
                        0.05, 0.31, 0.27, 0.97
                    ).CGColor()
                )
                self.t = A.NSTextField.labelWithString_("")
                self.t.setFrame_(A.NSMakeRect(2, 9, 220, 22))
                self.t.setAlignment_(A.NSTextAlignmentCenter)
                self.t.setFont_(
                    A.NSFont.systemFontOfSize_weight_(14, A.NSFontWeightMedium)
                )
                self.t.setTextColor_(A.NSColor.whiteColor())
                content.addSubview_(self.t)
            self.t.setStringValue_(text)
            if not self.win.isVisible():
                self.win.orderFrontRegardless()

    def hide(self):
        if self.win:
            if df.WIN:
                self.win.Hide()
            else:
                self.win.orderOut_(None)

    def close(self):
        self.hide()
        if df.WIN and self.win:
            self.win.Destroy()
        self.win = None
