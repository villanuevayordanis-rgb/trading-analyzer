import threading
from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.spinner import Spinner
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, Rectangle
import engine

UP, DN = (0.15, 0.65, 0.6, 1), (0.94, 0.33, 0.31, 1)

class Chart(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.c, self.view, self.shift = [], 80, 0.0
        self.bind(pos=self.draw, size=self.draw)

    def set_data(self, c):
        cl = [x["c"] for x in c]
        self.c, self.e20, self.e50, self.r = c, engine.ema(cl, 20), engine.ema(cl, 50), engine.rsi(cl)
        self.buy, self.sell = engine.liquidity(c)
        self.draw()

    def on_touch_move(self, t):
        if self.c and self.collide_point(*t.pos):
            self.shift += t.dx / (self.width / self.view)
            self.shift = max(0, min(len(self.c) - self.view, self.shift))
            self.draw()

    def zoom(self, d):
        self.view = max(20, min(200, self.view + d)); self.draw()

    def draw(self, *a):
        self.canvas.clear()
        if len(self.c) < 60: return
        end = len(self.c) - int(self.shift); start = max(0, end - self.view)
        vis, n = self.c[start:end], end - start
        hi, lo = max(x["h"] for x in vis), min(x["l"] for x in vis)
        pad = (hi - lo) * 0.05 or 1; hi += pad; lo -= pad
        rh = self.height * 0.22; ph = self.height - rh - dp(4)
        cw = self.width / n
        py = lambda p: self.y + rh + dp(4) + (p - lo) / (hi - lo) * ph
        px = lambda i: self.x + (i + 0.5) * cw
        def poly(vals, col, f):
            pts = []
            for i, v in enumerate(vals[start:end]):
                if v is not None: pts += [px(i), f(v)]
            if len(pts) >= 4:
                Color(*col); Line(points=pts, width=1)
        with self.canvas:
            Color(0.07, 0.08, 0.1, 1); Rectangle(pos=self.pos, size=self.size)
            for p in self.buy + self.sell:
                if lo < p < hi:
                    Color(1, 0.8, 0.2, 0.55)
                    Line(points=[self.x, py(p), self.right, py(p)], dash_length=4, dash_offset=4)
            for i, x in enumerate(vis):
                Color(*(UP if x["c"] >= x["o"] else DN))
                Line(points=[px(i), py(x["l"]), px(i), py(x["h"])], width=1)
                top, bot = py(max(x["o"], x["c"])), py(min(x["o"], x["c"]))
                Rectangle(pos=(px(i) - cw * 0.35, bot), size=(cw * 0.7, max(1, top - bot)))
            poly(self.e20, (0.3, 0.6, 1, 1), py)
            poly(self.e50, (1, 0.6, 0.2, 1), py)
            ry = lambda v: self.y + v / 100 * rh
            Color(0.3, 0.3, 0.35, 1)
            for lv in (30, 70): Line(points=[self.x, ry(lv), self.right, ry(lv)], width=0.8)
            poly(self.r, (0.8, 0.5, 1, 1), ry)

class TradingApp(App):
    def build(self):
        root = BoxLayout(orientation="vertical", spacing=dp(2), padding=dp(2))
        bar = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(2))
        self.sym = Spinner(text="BTCUSDT", values=("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"), font_size=sp(11))
        self.tf = Spinner(text="1h", values=("5m", "15m", "1h", "4h", "1d"), font_size=sp(11))
        self.sym.bind(text=self.load); self.tf.bind(text=self.load)
        bar.add_widget(self.sym); bar.add_widget(self.tf)
        for t, d in (("+", -10), ("-", 10)):
            bar.add_widget(Button(text=t, size_hint_x=None, width=dp(32), on_release=lambda b, d=d: self.chart.zoom(d)))
        mid = BoxLayout(spacing=dp(2))
        self.chart = Chart()
        self.side = Label(text="Cargando...", markup=True, font_size=sp(10), size_hint_x=0.32, halign="left", valign="top")
        self.side.bind(size=lambda *a: setattr(self.side, "text_size", self.side.size))
        mid.add_widget(self.chart); mid.add_widget(self.side)
        root.add_widget(bar); root.add_widget(mid)
        self.load(); Clock.schedule_interval(self.load, 30)
        return root

    def load(self, *a):
        threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            c = engine.fetch(self.sym.text, self.tf.text)
            Clock.schedule_once(lambda dt: self.show(c))
        except Exception as e:
            Clock.schedule_once(lambda dt: setattr(self.side, "text", f"Error de red:\n{e}"))

    def show(self, c):
        self.chart.set_data(c); a = engine.analyze(c); f = lambda v: "-" if v is None else f"{v:,.2f}"
        self.side.text = (f"[b]{self.sym.text}[/b]\n{f(a['last'])}\n\n[b]Tendencia[/b]\n{a['trend']}\n\n"
            f"[b]Ruptura[/b]\n{a['brk']}\n\n[b]RSI[/b] {f(a['rsi'])}\n[b]EMA20[/b] {f(a['e20'])}\n[b]EMA50[/b] {f(a['e50'])}\n\n"
            f"[b]Liquidez[/b]\narriba {f(a['up'])}\nabajo {f(a['dn'])}\n\n[b]Rumbo[/b]\n{f(a['goal'])}\n\n"
            f"[b]Patron[/b]\n" + "\n".join(a["pats"]))

TradingApp().run()
