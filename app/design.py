"""The desktop window. Drawing uses logical pixels and native text widgets."""

import wx
from datafiles import WIN

GREEN = "#10594F"
INK = "#152F2D"
GRAY = "#57716B"
TEAL = "#126A5D"
PAPER = "#F5F7F4"
WHITE = "#FFFFFF"
CORAL = "#AE3D29"
MINT = "#D8F4DD"


def pt(win, px, bold=False):
    f = wx.Font(wx.FontInfo(12).Family(wx.FONTFAMILY_SWISS))
    f.SetFaceName("Microsoft YaHei UI" if WIN else "PingFang SC")
    f.SetFractionalPointSize(px * 72 / float(win.GetDPI()[1] or 96) if WIN else px)
    if bold:
        f.SetWeight(wx.FONTWEIGHT_SEMIBOLD)
    return f


def nativefont(win, n, bold=False):
    f = pt(win, n, bold)
    if WIN:
        f.SetFractionalPointSize(n * 0.75)
    return f


def box(g, colour, x, y, w, h, r):
    g.SetPen(wx.TRANSPARENT_PEN)
    g.SetBrush(wx.Brush(colour))
    g.DrawRoundedRectangle(x, y, w, h, r)


def circle(g, c, x, y, r):
    g.SetPen(wx.TRANSPARENT_PEN)
    g.SetBrush(wx.Brush(c))
    g.DrawEllipse(x - r, y - r, r * 2, r * 2)


def label(g, win, text, x, y, px, col=INK, bold=False, align="left", width=0):
    g.SetFont(pt(win, px, bold), wx.Colour(col))
    if width and g.GetTextExtent(text)[0] > width:
        while len(text) > 1 and g.GetTextExtent(text + "…")[0] > width:
            text = text[:-1]
        text += "…"
    w, h = g.GetTextExtent(text)[:2]
    g.DrawText(text, x - ({"center": w / 2, "right": w}.get(align, 0)), y - h / 2)


def wave(g, x, y, size, colour, sun):
    for j, (a, b) in enumerate(
        ((0.45, 0.61), (0.25, 0.77), (0.075, 0.91), (0.37, 0.77), (0.48, 0.61))
    ):
        box(
            g,
            colour,
            x + size * (0.05 + 0.192 * j),
            y + size * a,
            size * 0.128,
            size * (b - a),
            size * 0.064,
        )
    circle(g, sun, x + size * 0.697, y + size * 0.174, size * 0.096)


def mic(g, x, y, col):
    box(g, col, x - 3, y - 9, 6, 12, 3)
    g.SetBrush(wx.TRANSPARENT_BRUSH)
    g.SetPen(wx.Pen(col, 2))
    p = g.CreatePath()
    p.MoveToPoint(x - 6, y)
    p.AddCurveToPoint(x - 6, y + 8, x + 6, y + 8, x + 6, y)
    p.MoveToPoint(x, y + 6)
    p.AddLineToPoint(x, y + 9)
    g.StrokePath(p)


class Canvas(wx.Panel):
    def __init__(self, parent, rect, back=PAPER, style=0):
        super().__init__(
            parent,
            pos=parent.FromDIP(wx.Point(*rect[:2])),
            size=parent.FromDIP(rect[2:]),
            style=style,
        )
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetBackgroundColour(back)
        self.Bind(wx.EVT_PAINT, self.paint)

    def paint(self, e):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        g = wx.GraphicsContext.Create(dc)
        scale = self.FromDIP(100) / 100.0
        g.Scale(scale, scale)
        w, h = self.GetClientSize()
        self.draw(g, w / scale, h / scale)
        del g


class Button(Canvas):
    def __init__(self, parent, rect, name, fn, kind="soft", back=PAPER):
        super().__init__(parent, rect, back, wx.WANTS_CHARS)
        self.value = name
        self.fn = fn
        self.kind = kind
        self.hot = False
        self.SetName(name)
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        self.Bind(wx.EVT_LEFT_UP, self.click)
        self.Bind(wx.EVT_ENTER_WINDOW, self.hover)
        self.Bind(wx.EVT_LEAVE_WINDOW, self.hover)
        self.Bind(wx.EVT_CHAR_HOOK, self.onkey)
        self.Bind(wx.EVT_SET_FOCUS, self.focused)
        self.Bind(wx.EVT_KILL_FOCUS, self.focused)

    def focused(self, e):
        self.Refresh()
        e.Skip()

    def hover(self, e):
        self.hot = e.Entering()
        self.Refresh()
        e.Skip()

    def set(self, name, enabled=True):
        self.value = name
        self.SetName(name)
        self.Enable(enabled)
        self.Refresh()

    def onkey(self, e):
        if e.GetKeyCode() in (wx.WXK_SPACE, wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.IsEnabled():
                self.fn()
        elif e.GetKeyCode() == wx.WXK_TAB:
            self.Navigate(
                wx.NavigationKeyEvent.IsBackward
                if e.ShiftDown()
                else wx.NavigationKeyEvent.IsForward
            )
        else:
            e.Skip()

    def click(self, e):
        if self.IsEnabled() and self.GetClientRect().Contains(e.GetPosition()):
            self.fn()

    def draw(self, g, w, h):
        if self.kind == "primary":
            busy = "停止" in self.value or "取消" in self.value
            bg = (
                ("#FCD6BD" if self.hot else "#FFE6D4")
                if busy
                else ("#D2FADE" if self.hot else "#F2FFF0")
            )
            fg = "#8C3628" if busy else GREEN
            if not self.IsEnabled():
                bg, fg = "#B6D2C5", "#405F55"
            box(g, bg, 0, 0, w, h, h / 2)
            if busy:
                box(g, fg, 42, h / 2 - 6, 12, 12, 3)
            else:
                mic(g, 48, h / 2, fg)
            label(g, self, self.value, w / 2 + 11, h / 2, 16, fg, True, "center")
        else:
            if self.kind == "soft":
                box(g, "#DAEAE3" if self.hot else "#E6EEE8", 0, 0, w, h, 10)
            elif self.hot and self.IsEnabled():
                box(g, "#EFF5F1", 0, 0, w, h, 8)
            label(
                g,
                self,
                self.value,
                w / 2,
                h / 2,
                13,
                ("#8A9B95" if not self.IsEnabled() else GREEN),
                True,
                "center",
            )
        if self.HasFocus():
            g.SetPen(wx.Pen("#DB8C51", 2))
            g.SetBrush(wx.TRANSPARENT_BRUSH)
            g.DrawRoundedRectangle(
                2, 2, w - 4, h - 4, h / 2 if self.kind == "primary" else 8
            )


class Home(Canvas):
    def __init__(self, frame):
        super().__init__(frame, (0, 0, 480, 550), style=wx.TAB_TRAVERSAL)
        self.f = frame
        self.settings = Button(self, (390, 20, 66, 34), "设置", frame.preferences)
        self.speak = Button(
            self, (148, 177, 184, 48), "正在准备", frame.manual, "primary", GREEN
        )
        self.vocab = Button(self, (310, 20, 70, 34), "词库", frame.dictionary)
        self.clear = Button(
            self, (329, 327, 52, 30), "清空", frame.clear, "text", WHITE
        )
        self.copy = Button(self, (384, 327, 56, 30), "复制", frame.copy, "soft", WHITE)
        self.answer = wx.TextCtrl(
            self,
            pos=self.FromDIP(wx.Point(42, 370)),
            size=self.FromDIP((396, 94)),
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.BORDER_NONE | wx.TE_WORDWRAP,
        )
        self.answer.SetName("最近一次听写")
        self.answer.SetBackgroundColour(WHITE)
        self.answer.SetFont(nativefont(self, 16))
        self.answer.SetForegroundColour(INK)
        self.sync()

    def sync(self):
        f = self.f
        live = f.state in ("starting", "listening")
        idle = f.state == "idle"
        self.speak.set(
            {
                "loading": "正在准备",
                "starting": "取消收音",
                "listening": "停止听写",
                "thinking": "正在识别",
                "error": "重新加载",
            }.get(f.state, "开始听写"),
            idle or live or f.state == "error",
        )
        self.settings.Enable(idle or f.state == "error")
        self.vocab.Enable(idle or f.state == "error")
        self.copy.set("复制", bool(f.text))
        self.clear.set("清空", bool(f.text))
        if self.answer.GetValue() != f.text:
            self.answer.ChangeValue(f.text)
        self.answer.Show(bool(f.text))
        self.Refresh()

    def draw(self, g, w, h):
        f = self.f
        box(g, GREEN, 24, 18, 39, 39, 12)
        wave(g, 31, 24, 26, "#F4F7E5", "#FFAE6B")
        label(g, self, "乡音输入", 74, 37, 19, INK, True)
        box(g, "#E9EFE8", 166, 24, 50, 25, 12)
        label(g, self, "德宏", 191, 36, 12, GREEN, True, "center")
        box(g, GREEN, 24, 76, 432, 222, 20)
        g.PushState()
        # Rounded corners are kept clear of the hand-drawn ridge lines.
        circle(g, "#F2B580", 391, 130, 19)
        for col, pts in [
            (
                "#286E5E",
                [
                    (24, 138),
                    (65, 110),
                    (110, 133),
                    (158, 121),
                    (208, 144),
                    (251, 136),
                    (285, 153),
                    (356, 116),
                    (397, 140),
                    (456, 118),
                ],
            ),
            (
                "#1D6356",
                [
                    (24, 123),
                    (73, 148),
                    (121, 137),
                    (165, 148),
                    (226, 165),
                    (277, 147),
                    (325, 135),
                    (384, 161),
                    (456, 126),
                ],
            ),
            (
                GREEN,
                [
                    (24, 153),
                    (98, 130),
                    (153, 153),
                    (213, 149),
                    (266, 159),
                    (311, 155),
                    (383, 144),
                    (456, 166),
                ],
            ),
        ]:
            g.SetPen(wx.TRANSPARENT_PEN)
            g.SetBrush(wx.Brush(col))
            p = g.CreatePath()
            p.MoveToPoint(24, 174)
            for a, b in pts:
                p.AddLineToPoint(a, b)
            p.AddLineToPoint(456, 174)
            p.CloseSubpath()
            g.FillPath(p)
        g.PopState()
        circle(g, "#BBE8B9" if f.state != "error" else "#F8A688", 47, 100, 3.5)
        label(g, self, f.engine_name, 58, 100, 12, "#E2F6E8", True, width=220)
        live = f.state == "listening"
        if live:
            for i in range(-14, 15):
                hh = 3 + f.levels[i + 14] * 32
                box(g, "#EEFFC7", 238 + i * 7, 143 - hh / 2, 3.5, hh, 1.7)
        else:
            label(
                g,
                self,
                {
                    "loading": "正在载入本地模型",
                    "error": "模型载入失败",
                    "starting": "等麦克风就绪",
                    "thinking": "正在整理这句话",
                }.get(f.state, "用平时的口音说话"),
                240,
                143,
                22,
                "#F8FFF8",
                True,
                "center",
            )
        if live:
            label(
                g,
                self,
                "收音中    %02d : %02d     /     30 秒"
                % (int(f.seconds) // 60, int(f.seconds) % 60),
                240,
                257,
                14,
                "#F7ECD3",
                True,
                "center",
            )
        else:
            label(g, self, f.hint(), 240, 256, 13, "#DEF4E9", False, "center", 395)
        box(g, WHITE, 24, 314, 432, 184, 20)
        label(g, self, "听写结果", 44, 342, 15, INK, True)
        if not f.text:
            label(g, self, "先点上方按钮试一句", 44, 391, 15, GRAY)
            label(
                g,
                self,
                "“明天从芒市去瑞丽，下午到姐告口岸。”",
                44,
                424,
                15,
                "#637B74",
                width=392,
            )
        label(
            g,
            self,
            f.meta or "只显示最近一句，退出后清空",
            44,
            477,
            12,
            GRAY,
            width=388,
        )
        circle(g, CORAL if f.problem else "#28856A", 32, 524, 3)
        label(
            g,
            self,
            f.message,
            43,
            524,
            13,
            CORAL if f.problem else "#41655B",
            False,
            width=414,
        )
