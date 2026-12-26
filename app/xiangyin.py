"""Standalone Dehong dictation. No board, native input method or network service."""

from __future__ import annotations
import os, sys, time, threading, warnings
from pathlib import Path

warnings.filterwarnings("ignore", message="'audioop' is deprecated")
if sys.platform == "win32":
    _dll_dir = Path(sys.prefix) / "Lib/site-packages/sherpa_onnx/lib"
    if _dll_dir.is_dir():
        _dll_cookie = os.add_dll_directory(str(_dll_dir))
import datafiles as df


def internal_test():
    import recognizer as r
    import capture
    import integration

    assert integration.KEYS
    import wx

    engine = r.Engine(df.ROOT / df.BASIC)
    if engine.run(r.np.zeros(16000))[0]:
        return 11
    if r.normalize("从忙市去瑞里。") != "从芒市去瑞丽。":
        return 12
    if r.normalize("买两盒茶叶。") != "买两盒茶叶。":
        return 13
    if len(capture.to_16k(bytes(2 * 48000), 48000)) != 16000:
        return 14
    if not (df.ROOT / "Xiangyin.png").exists():
        return 15
    if sys.stdout:
        print("OK", df.VERSION, wx.version())
    return 0


if __name__ == "__main__" and sys.argv[1:] == ["--self-test"]:
    raise SystemExit(internal_test())

import wx
import design
import panels
import integration as hot
from capture import Recording
import recognizer as r


class Window(wx.Frame):
    def __init__(self, test=False):
        super().__init__(
            None,
            title="乡音输入 · 德宏",
            style=wx.DEFAULT_FRAME_STYLE & ~(wx.RESIZE_BORDER | wx.MAXIMIZE_BOX),
        )
        self.testing = test
        self.code = 0
        self.SetClientSize(self.FromDIP((480, 550)))
        self.SetBackgroundColour(design.PAPER)
        self.cfg = df.DEFAULTS.copy() if test else df.prefs()
        try:
            r.dictionary(self.cfg["vocab"])
        except ValueError:
            self.cfg["vocab"] = ""
        if not df.present(df.USER / df.PLUS):
            self.cfg["enhanced"] = False
        self.state = "loading"
        self.engine = None
        self.engine_name = "本地识别"
        self.message = "首次加载可能需要几秒"
        self.problem = False
        self.text = ""
        self.meta = ""
        self.rec = None
        self.closed = False
        self.modal = False
        self.seq = 0
        self.target = None
        self.bykey = False
        self.registered = False
        self.seconds = 0
        self.levels = [0.0] * 29
        self.badge = panels.Badge()
        self.board = design.Home(self)
        self.shortcut = hot.Shortcut(self, self.press, self.release)
        self.feedback_until = 0
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.tick, self.timer)
        self.timer.Start(48)
        self.Bind(wx.EVT_CHAR_HOOK, self.keyboard)
        self.Bind(wx.EVT_CLOSE, self.close)
        if not df.WIN:
            bar = wx.MenuBar()
            menu = wx.Menu()
            menu.Append(wx.ID_CLOSE, "关闭窗口\tCtrl+W")
            menu.Append(wx.ID_EXIT, "退出乡音输入\tCtrl+Q")
            bar.Append(menu, "文件")
            self.SetMenuBar(bar)
            self.Bind(wx.EVT_MENU, lambda e: self.Close(), id=wx.ID_CLOSE)
            self.Bind(wx.EVT_MENU, lambda e: self.Close(), id=wx.ID_EXIT)
        icon = df.ROOT / "Xiangyin.png"
        if icon.exists():
            i = wx.Icon()
            i.CopyFromBitmap(wx.Bitmap(str(icon), wx.BITMAP_TYPE_PNG))
            self.SetIcon(i)
        self.Centre()
        wx.CallAfter(self.init)

    def notify(self, text, issue=False):
        self.message = text
        self.problem = issue
        self.board.Refresh()

    def hint(self):
        if self.state == "error":
            return "请完整解压，再打开应用"
        if self.state == "thinking":
            return "正在这台电脑上识别，请稍等"
        if self.state == "starting":
            return "等收音开始后再说，首次使用请允许麦克风"
        if self.state == "loading":
            return "不需要连接遥控器或开发板"
        if not self.registered:
            return "点击开始，再点一次结束"
        name = hot.KEYS[self.cfg["key"]]
        action = "再按一次结束" if self.cfg["toggle"] else "松开结束"
        if self.cfg["auto"]:
            action = "再按一次输入" if self.cfg["toggle"] else "松开输入"
        return ("按下 " if self.cfg["toggle"] else "按住 ") + name + " 说话，" + action

    def transition(self, state):
        self.state = state
        self.board.sync()

    def init(self):
        if self.closed:
            return
        self.transition("loading")
        self.notify("正在准备本地语音识别")

        def load():
            warn = ""
            try:
                if not self.engine:
                    self.engine = r.Engine(df.ROOT / df.BASIC)
                if self.cfg["enhanced"] and not self.engine.plus:
                    try:
                        self.engine.enhance(df.USER / df.PLUS)
                    except Exception:
                        warn = "增强模型载入失败，已改用基础识别"
                if not self.cfg["enhanced"]:
                    self.engine.plus = None
            except Exception:
                wx.CallAfter(self.load_error)
                return
            wx.CallAfter(self.ready, warn)

        threading.Thread(target=load, daemon=True).start()

    def load_error(self):
        if self.closed:
            return
        self.engine_name = "基础模型未就绪"
        self.notify("请完整解压下载包后再试。", True)
        self.transition("error")
        if self.testing:
            self.finish_test(21)

    def bind_key(self):
        self.registered = False
        try:
            self.registered = (
                self.shortcut.set(self.cfg["key"]) and self.cfg["key"] != 3
            )
        except Exception:
            pass
        if self.cfg["key"] != 3 and not self.registered:
            self.notify("快捷键不可用，请打开设置换一组。", True)

    def ready(self, warn):
        if self.closed:
            return
        self.engine_name = "本地识别  ·  " + ("增强" if self.engine.plus else "基础")
        self.notify(warn or "点击按钮在这里试说，切到输入框后用快捷键。", bool(warn))
        self.bind_key()
        self.transition("idle")
        if self.testing:
            try:
                if not self.registered:
                    self.code = 22
                self.badge.show("已就绪")
                self.badge.hide()
                dialog = panels.Dictionary(self)
                dialog.Destroy()
                dialog = panels.Preferences(self)
                dialog.Destroy()
                self.board.Refresh()
                self.board.Update()
                self.text = "芒市 · 瑞丽"
                self.board.sync()
                if self.board.answer.GetValue() != self.text:
                    self.code = 24
            except Exception:
                self.code = 23
                if sys.stderr:
                    import traceback

                    traceback.print_exc()
            wx.CallLater(400, self.finish_test, self.code)

    def finish_test(self, code):
        self.code = code
        self.Close()

    def keyboard(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE and self.rec:
            self.rec.stop(True)
            return
        event.Skip()

    def press(self):
        if self.closed or self.modal or self.testing:
            return
        if self.cfg["toggle"] and self.rec and self.bykey:
            self.rec.stop()
            return
        if self.state == "idle" and self.registered:
            self.begin(True)

    def release(self):
        if self.bykey and self.rec and not self.cfg["toggle"]:
            self.rec.stop()

    def manual(self):
        if self.state == "error":
            self.init()
        elif self.rec:
            self.rec.stop()
        elif self.state == "idle":
            self.begin(False)

    def begin(self, bykey):
        if self.closed or self.modal or self.testing:
            return
        self.seq += 1
        self.bykey = bykey
        self.feedback_until = 0
        self.badge.hide()
        self.target = hot.destination() if bykey else None
        self.levels = [0.0] * 29
        self.seconds = 0
        self.rec = Recording()
        self.transition("starting")
        self.notify("正在打开麦克风")
        wx.CallLater(38000, self.watchdog, self.seq)
        try:
            hot.microphone_permission(self.permitted)
        except Exception:
            self.finished("", "", 0, "请检查麦克风权限。")

    def watchdog(self, seq):
        if (
            not self.closed
            and self.seq == seq
            and self.rec is not None
            and self.state in ("starting", "listening")
        ):
            self.rec.stop(True)

    def permitted(self, ok):
        if self.closed or not self.rec:
            return
        if not ok:
            self.finished("", "", 0, "请在系统隐私设置中允许麦克风访问。")
            return
        rec = self.rec
        if rec.end.is_set():
            self.finished("", "", 0, "请重新按住快捷键，等收音开始后再说话。")
            return
        context = hot.is_codex(self.target[0]) if self.target else False

        def record():
            try:
                data = rec.read(
                    self.cfg["mic"], lambda: wx.CallAfter(self.started, rec)
                )
                if rec.cancelled:
                    wx.CallAfter(self.finished, "", "", 0, "已取消")
                    return
                if len(data) < 4800:
                    wx.CallAfter(
                        self.finished, "", "", 0, "时间太短，请等开始收音后再说。"
                    )
                    return
            except Exception as error:
                reason = (
                    str(error)
                    if isinstance(error, ValueError)
                    else "麦克风不可用，请检查连接、输入设备和权限。"
                )
                wx.CallAfter(self.finished, "", "", 0, reason)
                return
            wx.CallAfter(self.thinking)
            try:
                text, mode = self.engine.run(data, self.cfg["vocab"], context)
                wx.CallAfter(
                    self.finished,
                    text,
                    mode,
                    len(data) / 16000,
                    "" if text else "没有听清，请靠近麦克风再试。",
                )
            except Exception:
                wx.CallAfter(
                    self.finished, "", "", 0, "本次识别失败，可尝试切换基础模式。"
                )

        threading.Thread(target=record, daemon=True).start()

    def started(self, rec):
        if self.closed or self.rec is not rec:
            return
        self.transition("listening")
        self.notify("最长 30 秒。回到此窗口按 Esc 取消。")

    def thinking(self):
        if self.closed:
            return
        self.transition("thinking")
        if self.bykey:
            self.feedback("正在本地识别…", 12)
        self.notify("麦克风已关闭，正在本地识别。")

    def finished(self, text, mode, secs, issue):
        if self.closed:
            return
        cancel = self.rec and self.rec.cancelled
        limit = self.rec and self.rec.limit
        self.rec = None
        if cancel:
            issue = "已取消"
            text = ""
        if text:
            self.text = text
            self.meta = f"{mode}   ·   {secs:.1f} 秒   ·   {len(text)} 字符"
            if limit:
                self.meta += "   ·   已到 30 秒上限"
        self.transition("idle")
        if issue:
            self.notify(issue, True)
            if self.bykey:
                self.feedback(
                    issue if len(issue) < 16 else "请回到乡音输入查看提示", 2.4
                )
            return
        if self.cfg["auto"] and self.target and self.target[0] and not limit:
            sequence = self.seq

            def status(message):
                if self.closed:
                    return
                self.notify(message)
                self.feedback(
                    "已请求粘贴"
                    if message.startswith("已请求")
                    else "请回到乡音输入查看结果",
                    1.4,
                )

            hot.insert(
                text,
                self.target,
                status,
                lambda: not self.closed and sequence == self.seq,
            )
        else:
            self.notify(
                "已达 30 秒上限，结果请核对后复制。"
                if limit
                else "结果已就绪，点复制即可使用。"
            )
            if self.bykey:
                self.feedback("结果已留在窗口", 1.6)
        self.target = None

    def feedback(self, text, seconds):
        try:
            self.badge.show(text)
        except Exception:
            pass
        self.feedback_until = time.monotonic() + seconds

    def tick(self, event):
        self.shortcut.tick()
        now = time.monotonic()
        if self.state == "listening" and self.rec:
            prev = int(self.seconds)
            self.seconds = now - self.rec.started
            self.levels = self.levels[1:] + [self.rec.level]
            self.board.RefreshRect(
                wx.Rect(self.FromDIP(wx.Point(26, 115)), self.FromDIP((428, 163)))
            )
            if self.bykey and (prev != int(self.seconds) or not self.feedback_until):
                self.feedback("●   正在收音     %02d / 30 秒" % int(self.seconds), 1.6)
        if self.feedback_until and now > self.feedback_until:
            self.badge.hide()
            self.feedback_until = 0

    def copy(self):
        if self.text:
            self.notify(
                "已复制，粘贴到输入框即可。"
                if hot.copy_plain(self.text)
                else "剪贴板不可用，请稍后再试。"
            )

    def clear(self):
        self.seq += 1
        self.text = self.meta = ""
        self.board.sync()
        self.notify("听写窗口已清空。")

    def configure(self, dictionary):
        if self.modal or self.state not in ("idle", "error"):
            return
        self.modal = True
        try:
            self.badge.hide()
            self.shortcut.set(3)
            changes = {}
            if dictionary:
                with panels.Dictionary(self) as dialog:
                    if dialog.ShowModal() != wx.ID_OK:
                        return
                    changes["vocab"] = dialog.value
            else:
                with panels.Preferences(self) as dialog:
                    result = dialog.ShowModal()
                    if result not in (wx.ID_OK, wx.ID_APPLY):
                        return
                    changes = dialog.result
                    src = getattr(dialog, "local", None)
                if result == wx.ID_APPLY:
                    with panels.Download(self, src) as dl:
                        code = dl.ShowModal()
                        if dl.error:
                            wx.MessageBox(
                                dl.error, "增强模型", wx.OK | wx.ICON_INFORMATION, self
                            )
                        if code == wx.ID_OK:
                            changes["enhanced"] = True
                        else:
                            return
            cfg = {**self.cfg, **changes}
            try:
                df.save(cfg)
            except OSError:
                wx.MessageBox(
                    "无法保存到用户目录，原设置不变。", "保存失败", parent=self
                )
                return
            reload = cfg["enhanced"] != self.cfg["enhanced"]
            self.cfg = cfg
            self.notify("已保存到本机。")
            if reload:
                self.init()
            self.board.Refresh()
        finally:
            self.modal = False
            self.bind_key()

    def preferences(self):
        self.configure(False)

    def dictionary(self):
        self.configure(True)

    def close(self, e):
        if self.closed:
            return
        self.closed = True
        if self.rec:
            self.rec.stop(True)
        self.timer.Stop()
        self.shortcut.close()
        self.badge.close()
        self.Destroy()


def main():
    testing = sys.argv[1:] == ["--gui-test"]
    app = wx.App(False)
    app.SetAppName("XiangyinDehong")
    if not testing:
        checker = wx.SingleInstanceChecker("xiangyin-dehong-" + wx.GetUserId())
        if checker.IsAnotherRunning():
            wx.MessageBox("乡音输入已经打开，请切换到先前的窗口。", "乡音输入")
            return 0
    frame = Window(testing)
    app.SetTopWindow(frame)
    frame.Show()
    if testing:
        wx.CallLater(45000, lambda: frame.finish_test(26) if not frame.closed else None)
    app.MainLoop()
    return frame.code


if __name__ == "__main__":
    raise SystemExit(main())
