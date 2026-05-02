"""
SYAJAMUR - Sistem Penjualan Jamur
Aplikasi penjualan jamur untuk Android
Dibuat dengan Kivy (Python)
"""

# ── CRASH LOGGER — tulis semua error ke file teks di HP ─────────────────────
import sys
import traceback
import os
import json
import random
import tempfile
from datetime import datetime

def _setup_crash_logger():
    """Redirect semua exception & stderr ke file crash_log.txt di storage HP."""
    try:
        # Coba tulis ke internal storage Android
        log_dirs = [
            "/sdcard/syajamur_crash.txt",
            "/storage/emulated/0/syajamur_crash.txt",
            os.path.join(os.path.expanduser("~"), "syajamur_crash.txt"),
            os.path.join(os.getcwd(), "syajamur_crash.txt"),
        ]
        log_path = None
        for p in log_dirs:
            try:
                with open(p, "a") as f:
                    f.write("")
                log_path = p
                break
            except Exception:
                continue

        if not log_path:
            return

        def _log(msg):
            try:
                with open(log_path, "a") as f:
                    f.write(msg + "\n")
            except Exception:
                pass

        _log("\n" + "="*60)
        _log(f"SYAJAMUR START: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        _log("="*60)

        # Tangkap semua exception yang tidak tertangani
        _orig_excepthook = sys.excepthook
        def _excepthook(exc_type, exc_value, exc_tb):
            msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
            _log(f"\n[CRASH] {datetime.now().strftime('%H:%M:%S')}\n{msg}")
            _orig_excepthook(exc_type, exc_value, exc_tb)
        sys.excepthook = _excepthook

        # Redirect stderr ke file juga
        class _TeeStderr:
            def __init__(self, orig):
                self._orig = orig
            def write(self, s):
                if s.strip():
                    _log(f"[STDERR] {s.rstrip()}")
                try:
                    self._orig.write(s)
                except Exception:
                    pass
            def flush(self):
                try:
                    self._orig.flush()
                except Exception:
                    pass

        sys.stderr = _TeeStderr(sys.stderr)
        _log(f"[INFO] Log aktif di: {log_path}")
        print(f"[SYAJAMUR] Crash log: {log_path}")

    except Exception as e:
        print(f"[SYAJAMUR] Gagal setup crash logger: {e}")

_setup_crash_logger()
# ── END CRASH LOGGER ─────────────────────────────────────────────────────────

# CATATAN: PIL/Pillow di-import secara lazy di dalam fungsi _export_nota()
# agar tidak crash saat startup di Android jika Pillow belum siap.

from kivy.app import App
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import (Color, Ellipse, Line, Rectangle,
                           RoundedRectangle)
from kivy.metrics import dp
from kivy.properties import NumericProperty, ListProperty, BooleanProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

# ── Kode Acak Global (dibuat sekali saat startup) ────────────────────────────────
import random as _random
_KODE_ACAK = [_random.randint(0, 9) for _ in range(3)]

# ── Warna tema SYAJAMUR ──────────────────────────────────────────────────────────
C_BG        = (0.961, 0.918, 0.843, 1)   # Krem / latar utama
C_DARK_GRN  = (0.267, 0.310, 0.133, 1)   # Hijau tua
C_RED_BTN   = (0.741, 0.196, 0.137, 1)   # Merah bata
C_OLIVE     = (0.478, 0.498, 0.157, 1)   # Hijau olive
C_CARD      = (0.843, 0.780, 0.639, 1)   # Krem tua untuk card
C_WHITE     = (1, 1, 1, 1)
C_TEXT_DRK  = (0.18, 0.18, 0.14, 1)
C_GOLD      = (0.698, 0.576, 0.235, 1)
C_TEAL      = (0.055, 0.624, 0.549, 1)   # Teal/cyan — khusus tombol SIMPAN TRANSAKSI

def _get_data_file():
    """Kembalikan path file JSON di direktori privat app (aman di Android)."""
    try:
        from kivy.app import App
        app = App.get_running_app()
        if app is not None:
            return os.path.join(app.user_data_dir, "syajamur_data.json")
    except Exception:
        pass
    # Fallback saat belum ada App instance (unit test / Colab)
    return os.path.join(os.getcwd(), "syajamur_data.json")


# ── Utilitas data ────────────────────────────────────────────────────────────

def load_data():
    data_file = _get_data_file()
    if os.path.exists(data_file):
        try:
            with open(data_file, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {"transactions": []}


def save_data(data):
    data_file = _get_data_file()
    parent = os.path.dirname(data_file)
    if parent:  # Hindari makedirs("") yang menyebabkan FileNotFoundError
        os.makedirs(parent, exist_ok=True)
    with open(data_file, "w") as f:
        json.dump(data, f, indent=2)


def get_stats(data):
    txs = data.get("transactions", [])
    total_income  = sum(t["harga_kg"] * t["jumlah_kg"] for t in txs)
    total_kg      = sum(t["jumlah_kg"] for t in txs)
    total_tx      = len(txs)
    avg_price     = (total_income / total_kg) if total_kg else 0
    return total_income, total_kg, total_tx, avg_price


# ── Widget bantu ─────────────────────────────────────────────────────────────

class _ButtonPressMixin:
    """
    Mixin animasi press untuk semua tombol SYAJAMUR.

    Efek:
    • Scale-down  → tombol mengecil ke 0.93× saat jari menyentuh
    • Flash       → overlay putih kilat sesaat (ripple feel)
    • Scale-up    → kembali ke 1.0× dengan ease-out saat dilepas
    Semua animasi ≤ 120 ms sehingga terasa snappy, bukan lambat.
    """

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            # — Scale down —
            Animation.cancel_all(self, "scale_x", "scale_y", "_flash_alpha")
            anim = Animation(scale_x=0.93, scale_y=0.93,
                             _flash_alpha=0.18,
                             duration=0.08, t="out_quad")
            anim.start(self)
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if self.collide_point(*touch.pos):
            # — Scale back + fade flash —
            Animation.cancel_all(self, "scale_x", "scale_y", "_flash_alpha")
            anim = Animation(scale_x=1.0, scale_y=1.0,
                             _flash_alpha=0.0,
                             duration=0.14, t="out_back")
            anim.start(self)
        return super().on_touch_up(touch)


class RoundedButton(_ButtonPressMixin, Button):
    """Tombol dengan sudut membulat, background berwarna, dan animasi press."""

    bg_color      = ListProperty([0.741, 0.196, 0.137, 1])
    text_color    = ListProperty([1, 1, 1, 1])
    radius        = NumericProperty(dp(8))
    scale_x       = NumericProperty(1.0)
    scale_y       = NumericProperty(1.0)
    _flash_alpha  = NumericProperty(0.0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_color  = (0, 0, 0, 0)
        self.background_normal = ""
        self.color  = self.text_color
        self.bold   = True
        self.font_size = dp(15)
        self.bind(pos=self._draw, size=self._draw,
                  bg_color=self._draw,
                  scale_x=self._draw, scale_y=self._draw,
                  _flash_alpha=self._draw)

    def _draw(self, *_):
        self.canvas.before.clear()
        cx = self.center_x
        cy = self.center_y
        w  = self.width  * self.scale_x
        h  = self.height * self.scale_y
        x  = cx - w / 2
        y  = cy - h / 2
        r  = self.radius * min(self.scale_x, self.scale_y)
        with self.canvas.before:
            # Bayangan tipis (kesan depth)
            Color(0, 0, 0, 0.18 * self.scale_x)
            RoundedRectangle(pos=(x + dp(1.5), y - dp(1.5)),
                             size=(w, h), radius=[r])
            # Isi tombol
            Color(*self.bg_color)
            RoundedRectangle(pos=(x, y), size=(w, h), radius=[r])
            # Flash overlay putih
            if self._flash_alpha > 0:
                Color(1, 1, 1, self._flash_alpha)
                RoundedRectangle(pos=(x, y), size=(w, h), radius=[r])


class BorderedButton(_ButtonPressMixin, Button):
    """Tombol dengan background berwarna + border outline kontras + animasi press."""

    bg_color     = ListProperty([0.055, 0.624, 0.549, 1])
    border_color = ListProperty([1, 1, 1, 1])
    text_color   = ListProperty([1, 1, 1, 1])
    radius       = NumericProperty(dp(10))
    border_width = NumericProperty(dp(2.5))
    scale_x      = NumericProperty(1.0)
    scale_y      = NumericProperty(1.0)
    _flash_alpha = NumericProperty(0.0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_color  = (0, 0, 0, 0)
        self.background_normal = ""
        self.color  = self.text_color
        self.bold   = True
        self.font_size = dp(15)
        self.bind(pos=self._draw, size=self._draw,
                  bg_color=self._draw, border_color=self._draw,
                  scale_x=self._draw, scale_y=self._draw,
                  _flash_alpha=self._draw)

    def _draw(self, *_):
        self.canvas.before.clear()
        cx = self.center_x
        cy = self.center_y
        w  = self.width  * self.scale_x
        h  = self.height * self.scale_y
        x  = cx - w / 2
        y  = cy - h / 2
        r  = self.radius * min(self.scale_x, self.scale_y)
        bw = self.border_width
        with self.canvas.before:
            # Bayangan tipis
            Color(0, 0, 0, 0.20 * self.scale_x)
            RoundedRectangle(pos=(x + dp(1.5), y - dp(1.5)),
                             size=(w, h), radius=[r])
            # Border luar
            Color(*self.border_color)
            RoundedRectangle(pos=(x, y), size=(w, h), radius=[r])
            # Isi dalam
            Color(*self.bg_color)
            RoundedRectangle(pos=(x + bw, y + bw),
                             size=(w - bw * 2, h - bw * 2),
                             radius=[max(dp(1), r - bw)])
            # Flash overlay
            if self._flash_alpha > 0:
                Color(1, 1, 1, self._flash_alpha)
                RoundedRectangle(pos=(x + bw, y + bw),
                                 size=(w - bw * 2, h - bw * 2),
                                 radius=[max(dp(1), r - bw)])


class FieldLabel(Label):
    def __init__(self, **kwargs):
        kwargs.setdefault("color", C_WHITE)
        kwargs.setdefault("bold", True)
        kwargs.setdefault("font_size", dp(12))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(28))
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("text_size", (None, None))
        super().__init__(**kwargs)
        self.bind(width=lambda *_: setattr(self, "text_size", (self.width, None)))


class StyledInput(TextInput):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_color", C_WHITE)
        kwargs.setdefault("foreground_color", C_TEXT_DRK)
        kwargs.setdefault("cursor_color", C_RED_BTN)
        kwargs.setdefault("font_size", dp(14))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(38))
        kwargs.setdefault("padding", [dp(8), dp(8)])
        kwargs.setdefault("multiline", False)
        super().__init__(**kwargs)


def popup_content(**kwargs):
    """BoxLayout dengan background krem C_BG — dipakai sebagai content Popup."""
    kwargs.setdefault("orientation", "vertical")
    box = BoxLayout(**kwargs)
    with box.canvas.before:
        Color(*C_BG)
        rect = Rectangle(pos=box.pos, size=box.size)
    box.bind(pos=lambda *_: setattr(rect, "pos", box.pos),
             size=lambda *_: setattr(rect, "size", box.size))
    return box


class StatCard(BoxLayout):
    """Kartu statistik untuk Dashboard."""

    def __init__(self, label_text, value_text, **kwargs):
        super().__init__(orientation="vertical",
                         size_hint_y=None, height=dp(72),
                         padding=[dp(10), dp(6)], **kwargs)
        self.label_text = label_text
        self.value_text = value_text

        with self.canvas.before:
            Color(*C_DARK_GRN)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size,
                                          radius=[dp(6)])
        self.bind(pos=self._upd, size=self._upd)

        self._lbl = Label(text=label_text, color=C_GOLD,
                          font_size=dp(11), bold=True,
                          size_hint_y=None, height=dp(20),
                          halign="left", text_size=(None, None))
        self._lbl.bind(width=lambda *_: setattr(
            self._lbl, "text_size", (self._lbl.width, None)))

        self._val = Label(text=value_text, color=C_WHITE,
                          font_size=dp(20), bold=True,
                          size_hint_y=None, height=dp(34),
                          halign="left", text_size=(None, None))
        self._val.bind(width=lambda *_: setattr(
            self._val, "text_size", (self._val.width, None)))

        self.add_widget(self._lbl)
        self.add_widget(self._val)

    def _upd(self, *_):
        self._rect.pos  = self.pos
        self._rect.size = self.size

    def update(self, value_text):
        self._val.text = value_text


# ── Grafik Penjualan ─────────────────────────────────────────────────────────

# Palet warna titik per hari (bergantian 2 warna agar mudah dibedakan)
_DAY_COLORS = [
    (0.98, 0.78, 0.18, 1),   # Kuning emas   — hari ganjil
    (0.25, 0.85, 0.65, 1),   # Hijau mint    — hari genap
]

class SalesChart(Widget):
    """Grafik kurva per-transaksi dengan titik 2 warna per pergantian hari."""

    def __init__(self, data_points=None, labels=None, day_indices=None, **kwargs):
        super().__init__(**kwargs)
        self.data_points = data_points or []
        self.labels      = labels or []
        # day_indices: list int — indeks hari (0,1,2,...) untuk setiap transaksi
        # digunakan untuk memilih warna titik bergantian per hari
        self.day_indices = day_indices or []
        self.bind(pos=self._draw, size=self._draw)

    def set_data(self, data_points, labels, day_indices=None):
        self.data_points = data_points
        self.labels      = labels
        self.day_indices = day_indices or [0] * len(data_points)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        # Hapus label lama
        for child in list(self.children):
            self.remove_widget(child)

        if not self.data_points or self.width < dp(10) or self.height < dp(10):
            return

        pad_l, pad_r = dp(52), dp(14)
        pad_t, pad_b = dp(18), dp(44)
        w  = self.width  - pad_l - pad_r
        h  = self.height - pad_t - pad_b
        x0 = self.x + pad_l
        y0 = self.y + pad_b

        if w <= 0 or h <= 0:
            return

        mx = max(self.data_points) if self.data_points else 1
        mn = 0
        n  = len(self.data_points)

        def px(i):
            return x0 + (i / max(n - 1, 1)) * w

        def py(v):
            return y0 + ((v - mn) / max(mx - mn, 1)) * h

        with self.canvas:
            # ── Background chart (gelap) ──────────────────────────────────────
            Color(0.13, 0.15, 0.10, 1)
            RoundedRectangle(pos=(x0, y0), size=(w, h), radius=[dp(4)])

            # ── Grid horizontal (5 garis tipis) ──────────────────────────────
            for step in range(1, 5):
                yy = y0 + step * h / 4
                Color(1, 1, 1, 0.07)
                Line(points=[x0, yy, x0 + w, yy], width=dp(0.6))

            # ── Grid vertikal ringan per transaksi (max 10) ───────────────────
            step_v = max(1, n // 10)
            for i in range(0, n, step_v):
                xx = px(i)
                Color(1, 1, 1, 0.05)
                Line(points=[xx, y0, xx, y0 + h], width=dp(0.5))

            # ── Garis sumbu ───────────────────────────────────────────────────
            Color(*C_OLIVE)
            Line(points=[x0, y0, x0, y0 + h], width=dp(1.8))
            Line(points=[x0, y0, x0 + w, y0], width=dp(1.8))

            # ── Kurva utama ───────────────────────────────────────────────────
            pts = []
            for i, v in enumerate(self.data_points):
                pts += [px(i), py(v)]

            if len(pts) >= 4:
                # Bayangan bawah kurva (warna emas redup)
                Color(0.698, 0.576, 0.235, 0.13)
                # Buat polygon tipis sebagai area fill (titik bawah kiri–kanan)
                shadow_pts = [x0, y0] + pts + [px(n - 1), y0]
                Line(points=shadow_pts, width=dp(0.1))

                # Kurva emas tebal
                Color(*C_GOLD)
                Line(points=pts, width=dp(2.2), joint="round", cap="round")

            # ── Titik data — 2 warna bergantian per hari ─────────────────────
            r_outer = dp(6)
            r_inner = dp(3.5)
            for i, v in enumerate(self.data_points):
                day_idx = self.day_indices[i] if i < len(self.day_indices) else 0
                dot_color = _DAY_COLORS[day_idx % 2]

                cx, cy = px(i), py(v)

                # Lingkaran luar putih tipis (border)
                Color(1, 1, 1, 0.55)
                Ellipse(pos=(cx - r_outer, cy - r_outer),
                        size=(r_outer * 2, r_outer * 2))

                # Lingkaran dalam berwarna
                Color(*dot_color)
                Ellipse(pos=(cx - r_inner, cy - r_inner),
                        size=(r_inner * 2, r_inner * 2))

            # ── Garis pemisah hari (vertikal putus-putus tipis) ───────────────
            prev_day = None
            for i, v in enumerate(self.data_points):
                day_idx = self.day_indices[i] if i < len(self.day_indices) else 0
                if prev_day is not None and day_idx != prev_day:
                    xx = (px(i - 1) + px(i)) / 2
                    Color(1, 1, 1, 0.25)
                    Line(points=[xx, y0, xx, y0 + h], width=dp(0.8), dash_length=4, dash_offset=4)
                prev_day = day_idx

        # ── Label Y (nilai rupiah) ────────────────────────────────────────────
        for step in range(5):
            v  = mn + step * (mx - mn) / 4
            yy = y0 + step * h / 4
            if v >= 1_000_000:
                txt = f"{v/1_000_000:.1f}M"
            elif v >= 1000:
                txt = f"{int(v/1000)}K"
            else:
                txt = str(int(v))
            lbl = Label(
                text=txt,
                font_size=dp(8.5), color=C_GOLD,
                size=(dp(46), dp(14)),
                pos=(self.x + dp(2), yy - dp(7))
            )
            self.add_widget(lbl)

        # ── Label X (ID/urutan transaksi, max tampilkan ~8) ───────────────────
        step_x = max(1, n // 8)
        for i in range(0, n, step_x):
            lbl = Label(
                text=self.labels[i] if i < len(self.labels) else "",
                font_size=dp(8), color=(0.85, 0.85, 0.75, 1),
                size=(dp(36), dp(14)),
                pos=(px(i) - dp(18), y0 - dp(22))
            )
            self.add_widget(lbl)

        # ── Legenda warna hari ────────────────────────────────────────────────
        hari_unik = sorted(set(self.day_indices))
        if len(hari_unik) > 1:
            lx = x0 + dp(4)
            ly = y0 + h - dp(14)
            for rank, di in enumerate(hari_unik[:4]):          # max 4 hari di legenda
                col = _DAY_COLORS[di % 2]
                with self.canvas:
                    Color(*col)
                    Ellipse(pos=(lx, ly), size=(dp(7), dp(7)))
                lbl_leg = Label(
                    text=f"Hari {di + 1}",
                    font_size=dp(7.5), color=col,
                    size=(dp(36), dp(12)),
                    pos=(lx + dp(9), ly - dp(2))
                )
                self.add_widget(lbl_leg)
                lx += dp(52)


# ── Bottom Navigation Bar ────────────────────────────────────────────────────

class BottomNav(BoxLayout):
    def __init__(self, active_index=0, on_nav=None, **kwargs):
        super().__init__(size_hint_y=None, height=dp(52),
                         orientation="horizontal", **kwargs)
        self.on_nav_cb = on_nav
        icons   = ["🏠", "🛒", "📊"]
        screens = ["home", "penjualan", "dashboard"]

        with self.canvas.before:
            Color(*C_CARD)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._upd, size=self._upd)

        for i, (ic, sc) in enumerate(zip(icons, screens)):
            btn = Button(
                text=ic, font_size=dp(22),
                background_color=(0, 0, 0, 0),
                background_normal="",
                color=C_RED_BTN if i == active_index else C_DARK_GRN
            )
            btn.bind(on_press=lambda b, s=sc: self._nav(s))
            self.add_widget(btn)

    def _upd(self, *_):
        self._bg.pos  = self.pos
        self._bg.size = self.size

    def _nav(self, screen):
        if self.on_nav_cb:
            self.on_nav_cb(screen)


# ═══════════════════════════════════════════════════════════════════════════
#  LAYAR 1 – SPLASH / LOGIN
# ═══════════════════════════════════════════════════════════════════════════

class SplashScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = FloatLayout()

        # Background krem
        with root.canvas.before:
            Color(*C_BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *_: setattr(self._bg, "pos", root.pos),
                  size=lambda *_: setattr(self._bg, "size", root.size))

        # ── Konten tengah ──
        center = BoxLayout(
            orientation="vertical",
            size_hint=(0.8, None),
            height=dp(360),
            pos_hint={"center_x": 0.5, "center_y": 0.58},
            spacing=dp(6)
        )

        # Icon SYAJAMUR
        from kivy.resources import resource_find
        _icon_path = resource_find("ICON_DALAM_APLIKASI.png") or "ICON_DALAM_APLIKASI.png"
        icon = Image(
            source=_icon_path,
            size_hint_y=None, height=dp(100),
            size_hint_x=None, width=dp(100)
        )
        center.add_widget(icon)

        # Sub-judul
        sub = Label(
            text="SYAJAMUR\nVer 1.0.0\nDari Sariak Laweh Untuk Indonesia\nTeam Trex Pergo Sapo",
            font_size=dp(12),
            color=C_DARK_GRN,
            halign="center",
            size_hint_y=None, height=dp(58)
        )
        sub.bind(width=lambda *_: setattr(sub, "text_size", (sub.width, None)))
        center.add_widget(sub)

        center.add_widget(Widget(size_hint_y=None, height=dp(20)))

        # Tombol MASUK
        btn_masuk = RoundedButton(
            text="MASUK",
            bg_color=list(C_RED_BTN),
            size_hint_y=None, height=dp(48)
        )
        btn_masuk.bind(on_press=self._go_main)
        center.add_widget(btn_masuk)

        root.add_widget(center)
        self.add_widget(root)

    def _go_main(self, *_):
        self.manager.transition = SlideTransition(direction="left")
        self.manager.current = "kode_acak"


# ═══════════════════════════════════════════════════════════════════════════
#  LAYAR 1B – KODE ACAK
# ═══════════════════════════════════════════════════════════════════════════

class KodeAcakScreen(Screen):
    """Layar yang menampilkan 3 digit kode acak untuk diinput di halaman Masuk."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._build()

    def _build(self):
        root = FloatLayout()

        # Background krem
        with root.canvas.before:
            Color(*C_BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *_: setattr(self._bg, "pos", root.pos),
                  size=lambda *_: setattr(self._bg, "size", root.size))

        # ── Konten tengah ──
        center = BoxLayout(
            orientation="vertical",
            size_hint=(0.85, None),
            height=dp(420),
            pos_hint={"center_x": 0.5, "center_y": 0.55},
            spacing=dp(12)
        )

        # Header / judul layar
        header_box = BoxLayout(
            size_hint_y=None, height=dp(54),
            orientation="vertical", padding=[dp(8), dp(6)]
        )
        with header_box.canvas.before:
            Color(*C_DARK_GRN)
            hbg = Rectangle(pos=header_box.pos, size=header_box.size)
        header_box.bind(
            pos=lambda *_: setattr(hbg, "pos", header_box.pos),
            size=lambda *_: setattr(hbg, "size", header_box.size)
        )
        header_box.add_widget(Label(
            text="🔐  KODE ACAK",
            bold=True, font_size=dp(18),
            color=C_WHITE, size_hint_y=None, height=dp(30)
        ))
        header_box.add_widget(Label(
            text="Catat kode ini sebelum melanjutkan",
            font_size=dp(10), color=C_GOLD,
            size_hint_y=None, height=dp(18)
        ))
        center.add_widget(header_box)

        # Deskripsi
        desc = Label(
            text="Gunakan kode di bawah sebagai verifikasi\npada halaman MASUK.",
            font_size=dp(12), color=C_DARK_GRN,
            halign="center", size_hint_y=None, height=dp(40)
        )
        desc.bind(width=lambda *_: setattr(desc, "text_size", (desc.width, None)))
        center.add_widget(desc)

        center.add_widget(Widget(size_hint_y=None, height=dp(8)))

        # ── 3 Box digit ──────────────────────────────────────────────────────
        digits_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None, height=dp(100),
            spacing=dp(16), padding=[dp(10), 0]
        )

        for digit in _KODE_ACAK:
            # Box kartu untuk setiap digit
            digit_card = BoxLayout(
                orientation="vertical",
                size_hint=(1, 1),
                padding=[dp(6), dp(8)]
            )
            with digit_card.canvas.before:
                Color(*C_DARK_GRN)
                card_rect = RoundedRectangle(
                    pos=digit_card.pos, size=digit_card.size,
                    radius=[dp(12)]
                )
                # Garis emas di dalam box
                Color(*C_GOLD)
                inner_rect = RoundedRectangle(
                    pos=(digit_card.x + dp(3), digit_card.y + dp(3)),
                    size=(digit_card.width - dp(6), digit_card.height - dp(6)),
                    radius=[dp(9)]
                )

            def _upd_card(dc=digit_card, cr=card_rect, ir=inner_rect, *_):
                cr.pos = dc.pos
                cr.size = dc.size
                ir.pos = (dc.x + dp(3), dc.y + dp(3))
                ir.size = (dc.width - dp(6), dc.height - dp(6))

            digit_card.bind(pos=_upd_card, size=_upd_card)

            # Angka besar di tengah box
            digit_label = Label(
                text=str(digit),
                font_size=dp(48), bold=True,
                color=C_GOLD,
                halign="center", valign="middle"
            )
            digit_label.bind(size=lambda lbl, *_: setattr(
                lbl, "text_size", lbl.size))
            digit_card.add_widget(digit_label)
            digits_row.add_widget(digit_card)

        center.add_widget(digits_row)

        # Kode lengkap (teks kecil)
        kode_str = "  ".join(str(d) for d in _KODE_ACAK)
        center.add_widget(Widget(size_hint_y=None, height=dp(4)))
        kode_full = Label(
            text=f"Kode: [ {kode_str} ]",
            font_size=dp(14), bold=True,
            color=C_RED_BTN, halign="center",
            size_hint_y=None, height=dp(26)
        )
        kode_full.bind(width=lambda *_: setattr(
            kode_full, "text_size", (kode_full.width, None)))
        center.add_widget(kode_full)

        center.add_widget(Widget(size_hint_y=None, height=dp(8)))

        # ── Peringatan ───────────────────────────────────────────────────────
        warn_box = BoxLayout(
            size_hint_y=None, height=dp(48),
            padding=[dp(10), dp(6)]
        )
        with warn_box.canvas.before:
            Color(*C_CARD)
            warn_bg = RoundedRectangle(
                pos=warn_box.pos, size=warn_box.size, radius=[dp(8)])
        warn_box.bind(
            pos=lambda *_: setattr(warn_bg, "pos", warn_box.pos),
            size=lambda *_: setattr(warn_bg, "size", warn_box.size)
        )
        warn_label = Label(
            text="⚠️  Jika lupa kode, restart aplikasi untuk mendapatkan kode baru.",
            font_size=dp(10), color=C_TEXT_DRK, halign="center"
        )
        warn_label.bind(size=lambda lbl, *_: setattr(
            lbl, "text_size", lbl.size))
        warn_box.add_widget(warn_label)
        center.add_widget(warn_box)

        center.add_widget(Widget(size_hint_y=None, height=dp(6)))

        # Tombol Lanjutkan
        btn_lanjut = RoundedButton(
            text="LANJUTKAN  →",
            bg_color=list(C_OLIVE),
            size_hint_y=None, height=dp(50),
            font_size=dp(16)
        )
        btn_lanjut.bind(on_press=self._go_home)
        center.add_widget(btn_lanjut)

        root.add_widget(center)
        self.add_widget(root)

    def _go_home(self, *_):
        self.manager.transition = SlideTransition(direction="left")
        self.manager.current = "home"


# ═══════════════════════════════════════════════════════════════════════════
#  LAYAR 2 – HOME (MULAI / TENTANG KAMI)
# ═══════════════════════════════════════════════════════════════════════════

class HomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = FloatLayout()

        with root.canvas.before:
            Color(*C_BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *_: setattr(self._bg, "pos", root.pos),
                  size=lambda *_: setattr(self._bg, "size", root.size))

        center = BoxLayout(
            orientation="vertical",
            size_hint=(0.8, None),
            height=dp(560),
            pos_hint={"center_x": 0.5, "center_y": 0.52},
            spacing=dp(10)
        )

        # Icon SYAJAMUR
        from kivy.resources import resource_find as _rf
        _icon_path2 = _rf("ICON_DALAM_APLIKASI.png") or "ICON_DALAM_APLIKASI.png"
        icon = Image(
            source=_icon_path2,
            size_hint_y=None, height=dp(100),
            size_hint_x=None, width=dp(100)
        )
        center.add_widget(icon)

        sub = Label(
            text="SYAJAMUR\nVer 1.0.0\nDari Sariak Laweh Untuk Indonesia",
            font_size=dp(12), color=C_DARK_GRN, halign="center",
            size_hint_y=None, height=dp(58))
        sub.bind(width=lambda *_: setattr(sub, "text_size", (sub.width, None)))
        center.add_widget(sub)

        center.add_widget(Widget(size_hint_y=None, height=dp(8)))

        # Input Nama
        center.add_widget(Label(text="NAMA PENJUAL:", bold=True, color=C_DARK_GRN,
                                font_size=dp(12), size_hint_y=None, height=dp(24)))
        self._nama_input = StyledInput(hint_text="Masukkan nama Anda",
                                       size_hint_y=None, height=dp(40))
        center.add_widget(self._nama_input)

        center.add_widget(Widget(size_hint_y=None, height=dp(8)))

        # Input Kode Acak (verifikasi)
        center.add_widget(Label(text="KODE VERIFIKASI:", bold=True, color=C_RED_BTN,
                                font_size=dp(12), size_hint_y=None, height=dp(24)))
        kode_row = BoxLayout(orientation="horizontal",
                             size_hint_y=None, height=dp(40), spacing=dp(8))
        self._kode_inputs = []
        for i in range(3):
            ki = TextInput(
                hint_text="0",
                input_filter="int",
                multiline=False,
                # FIX: max_length tidak dikenal di Kivy 2.3.1 / Python 3.13
                # Diganti dengan bind manual di bawah
                background_color=C_WHITE,
                foreground_color=C_TEXT_DRK,
                cursor_color=C_RED_BTN,
                font_size=dp(18),
                halign="center",
                size_hint_y=None, height=dp(40),
                padding=[dp(8), dp(8)]
            )
            # Batasi maksimal 1 karakter secara manual
            ki.bind(text=lambda inst, val: setattr(inst, 'text', val[:1]) if len(val) > 1 else None)
            self._kode_inputs.append(ki)
            kode_row.add_widget(ki)
        center.add_widget(kode_row)

        # Petunjuk kode
        hint_kode = Label(
            text="💡 Lihat kode di halaman KODE ACAK sebelumnya",
            font_size=dp(10), color=C_GOLD, halign="center",
            size_hint_y=None, height=dp(20)
        )
        hint_kode.bind(width=lambda *_: setattr(
            hint_kode, "text_size", (hint_kode.width, None)))
        center.add_widget(hint_kode)

        center.add_widget(Widget(size_hint_y=None, height=dp(8)))
        btn_mulai = RoundedButton(
            text="MULAI", bg_color=list(C_OLIVE),
            size_hint_y=None, height=dp(50), font_size=dp(17))
        btn_mulai.bind(on_press=self._mulai)
        center.add_widget(btn_mulai)

        btn_tentang = RoundedButton(
            text="TENTANG KAMI", bg_color=list(C_RED_BTN),
            size_hint_y=None, height=dp(50), font_size=dp(17))
        btn_tentang.bind(on_press=self._tentang)
        center.add_widget(btn_tentang)

        center.add_widget(Widget(size_hint_y=None, height=dp(6)))

        # Team Credit
        team_label = Label(
            text="Team Trex Pergo Sapo",
            font_size=dp(10), color=C_DARK_GRN, halign="center",
            size_hint_y=None, height=dp(20))
        team_label.bind(width=lambda *_: setattr(team_label, "text_size", (team_label.width, None)))
        center.add_widget(team_label)

        root.add_widget(center)
        self.add_widget(root)

    def _mulai(self, *_):
        nama = self._nama_input.text.strip()
        if not nama:
            self._alert("Peringatan", "Silakan masukkan nama Anda!")
            return

        # Validasi kode acak
        kode_user = []
        for ki in self._kode_inputs:
            val = ki.text.strip()
            if not val.isdigit():
                self._alert("Kode Salah",
                            "Masukkan semua 3 digit kode verifikasi!\n"
                            "Lihat halaman KODE ACAK sebelumnya.")
                return
            kode_user.append(int(val))

        if kode_user != _KODE_ACAK:
            self._alert("Kode Salah ❌",
                        "Kode verifikasi tidak sesuai!\n\n"
                        "Kembali ke halaman KODE ACAK untuk\n"
                        "melihat kode yang benar, atau restart\n"
                        "aplikasi untuk mendapatkan kode baru.")
            # Kosongkan input kode
            for ki in self._kode_inputs:
                ki.text = ""
            return

        # Simpan nama ke data
        data = load_data()
        data["nama_penjual"] = nama
        save_data(data)

        # Pergi ke penjualan
        self._go("penjualan")

    def _go(self, screen):
        self.manager.transition = SlideTransition(direction="left")
        self.manager.current = screen

    def _alert(self, title, msg):
        content = popup_content(padding=dp(16), spacing=dp(10))
        content.add_widget(Label(text=msg, color=C_TEXT_DRK,
                                 font_size=dp(13), halign="center"))
        btn = RoundedButton(text="OK", bg_color=list(C_RED_BTN),
                            size_hint_y=None, height=dp(40))
        pop = Popup(title=title, content=content, size_hint=(0.8, 0.32))
        btn.bind(on_press=pop.dismiss)
        content.add_widget(btn)
        pop.open()

    def _tentang(self, *_):
        content = popup_content(padding=dp(16), spacing=dp(12))
        
        # Scrollable text area
        scroll = ScrollView(size_hint_y=0.85)
        text_label = Label(
            text="SYAJAMUR\nSistem Penjualan Jamur\n\nVer 1.0.0\n"
                 "Dari Sariak Laweh Untuk Indonesia\n\n"
                 "SYAJAMUR adalah aplikasi yang dirancang khusus untuk membantu petani jamur dalam mengelola keuangan usaha secara lebih terstruktur, sederhana, dan efisien. Kami memahami bahwa petani skala kecil hingga menengah sering menghadapi tantangan dalam mencatat pengeluaran dan pemasukan secara konsisten, yang berdampak pada sulitnya mengukur keuntungan dan perkembangan usaha. Melalui SYAJAMUR, kami menghadirkan solusi digital yang mudah digunakan untuk mencatat, memantau, dan menganalisis arus keuangan usaha budidaya jamur secara real-time.\n\n"
                 "Kami percaya bahwa pengelolaan keuangan yang baik adalah kunci keberlanjutan usaha. Oleh karena itu, SYAJAMUR tidak hanya menjadi alat pencatatan, tetapi juga mitra bagi petani dalam mengambil keputusan yang lebih tepat dan strategis. Dengan fitur yang dirancang sesuai kebutuhan lapangan, kami berkomitmen untuk mendukung pertumbuhan usaha petani jamur Indonesia agar lebih mandiri, produktif, dan berdaya saing di era digital.",
            color=C_TEXT_DRK, halign="left", font_size=dp(11),
            text_size=(dp(250), None), size_hint_y=None)
        text_label.bind(texture_size=text_label.setter('size'))
        scroll.add_widget(text_label)
        content.add_widget(scroll)
        
        # Button container
        btn_layout = BoxLayout(size_hint_y=0.15, spacing=dp(8))
        
        btn_back = RoundedButton(text="Kembali", bg_color=list(C_OLIVE),
                                 font_size=dp(14))
        btn_close = RoundedButton(text="Tutup", bg_color=list(C_RED_BTN),
                                  font_size=dp(14))
        
        pop = Popup(title="Tentang Kami", content=content,
                    size_hint=(0.9, 0.8))
        
        btn_back.bind(on_press=pop.dismiss)
        btn_close.bind(on_press=pop.dismiss)
        
        btn_layout.add_widget(btn_back)
        btn_layout.add_widget(btn_close)
        content.add_widget(btn_layout)
        pop.open()
    

# ═══════════════════════════════════════════════════════════════════════════
#  LAYAR 3 – PENJUALAN (Form + tombol ke Dashboard)
# ═══════════════════════════════════════════════════════════════════════════

class PenjualanScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.data = load_data()
        self._build()

    def _build(self):
        self.clear_widgets()
        root = BoxLayout(orientation="vertical")

        # Header merah dengan nama penjual
        header = BoxLayout(size_hint_y=None, height=dp(54), orientation="vertical",
                          padding=[dp(8), dp(4)])
        with header.canvas.before:
            Color(*C_RED_BTN)
            self._hbg = Rectangle(pos=header.pos, size=header.size)
        header.bind(pos=lambda *_: setattr(self._hbg, "pos", header.pos),
                    size=lambda *_: setattr(self._hbg, "size", header.size))
        
        # Load nama penjual
        data = load_data()
        nama_penjual = data.get("nama_penjual", "-")
        
        header.add_widget(Label(text="PENJUALAN", bold=True,
                                font_size=dp(16), color=C_WHITE, size_hint_y=None, height=dp(26)))
        self._nama_label = Label(text=f"👤 {nama_penjual}",
                                 font_size=dp(11), color=C_GOLD, size_hint_y=None, height=dp(18))
        header.add_widget(self._nama_label)
        root.add_widget(header)

        # Scroll form
        scroll = ScrollView(size_hint=(1, 1))
        form   = BoxLayout(
            orientation="vertical",
            padding=[dp(16), dp(14)],
            spacing=dp(8),
            size_hint_y=None)
        form.bind(minimum_height=form.setter("height"))

        with form.canvas.before:
            Color(*C_DARK_GRN)
            self._fbg = Rectangle(pos=form.pos, size=form.size)
        form.bind(pos=lambda *_: setattr(self._fbg, "pos", form.pos),
                  size=lambda *_: setattr(self._fbg, "size", form.size))

        # Waktu
        now = datetime.now().strftime("%d/%m/%Y %H:%M")
        form.add_widget(FieldLabel(text=f"WAKTU:  {now}", color=C_GOLD))

        # Field-field
        rows = [
            ("TRANSAKSI ID", "id", "tx-001"),
            ("HARGA/KG",      "harga", "20000"),
            ("JUMLAH/KG",     "jumlah", "10"),
        ]
        self._inputs = {}
        for lbl, key, hint in rows:
            row = BoxLayout(orientation="horizontal",
                            size_hint_y=None, height=dp(38), spacing=dp(6))
            lbl_w = BoxLayout(size_hint_x=0.45,
                              size_hint_y=None, height=dp(38))
            with lbl_w.canvas.before:
                Color(*C_OLIVE)
                lbl_w._rect = Rectangle(pos=lbl_w.pos, size=lbl_w.size)

            def _make_pos_cb(r):
                return lambda w, *_: setattr(r, "pos", w.pos)
            def _make_size_cb(r):
                return lambda w, *_: setattr(r, "size", w.size)
            lbl_w.bind(pos=_make_pos_cb(lbl_w._rect),
                       size=_make_size_cb(lbl_w._rect))
            lbl_w.add_widget(Label(text=lbl, font_size=dp(11),
                                   color=C_WHITE, bold=True))
            inp = StyledInput(hint_text=hint,
                              input_type="number" if key != "id" else "text")
            self._inputs[key] = inp
            row.add_widget(lbl_w)
            row.add_widget(inp)
            form.add_widget(row)

        # Catatan Khusus
        form.add_widget(FieldLabel(text="CATATAN KHUSUS", color=C_GOLD))
        self._catatan = TextInput(
            hint_text="Tulis catatan di sini...",
            background_color=C_WHITE,
            foreground_color=C_TEXT_DRK,
            font_size=dp(13),
            multiline=True,
            size_hint_y=None, height=dp(90),
            padding=[dp(8), dp(8)])
        form.add_widget(self._catatan)

        form.add_widget(Widget(size_hint_y=None, height=dp(10)))

        # ── FOTO BUKTI TRANSAKSI ──────────────────────────────────────────────
        form.add_widget(FieldLabel(text="📸  FOTO BUKTI TRANSAKSI", color=C_GOLD))

        # Preview box — tampilkan thumbnail atau placeholder
        self._foto_path = None
        self._preview_box = BoxLayout(size_hint_y=None, height=dp(150))
        with self._preview_box.canvas.before:
            Color(*C_CARD)
            self._prev_rect = Rectangle(pos=self._preview_box.pos,
                                        size=self._preview_box.size)
        self._preview_box.bind(
            pos=lambda *_: setattr(self._prev_rect, "pos", self._preview_box.pos),
            size=lambda *_: setattr(self._prev_rect, "size", self._preview_box.size))
        self._preview_lbl = Label(
            text="[ Belum ada foto ]",
            color=C_TEXT_DRK, font_size=dp(11),
            halign="center", valign="middle")
        self._preview_lbl.bind(size=self._preview_lbl.setter("text_size"))
        self._preview_box.add_widget(self._preview_lbl)
        form.add_widget(self._preview_box)

        form.add_widget(Widget(size_hint_y=None, height=dp(4)))

        # Baris tombol kamera + hapus foto
        kamera_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        btn_kamera = RoundedButton(
            text="📷  BUKA KAMERA", bg_color=list(C_OLIVE), font_size=dp(12))
        btn_kamera.bind(on_press=self._buka_kamera)
        btn_hapus_foto = RoundedButton(
            text="🗑 Hapus Foto", bg_color=list(C_RED_BTN),
            font_size=dp(12), size_hint_x=0.4)
        btn_hapus_foto.bind(on_press=self._hapus_foto)
        kamera_row.add_widget(btn_kamera)
        kamera_row.add_widget(btn_hapus_foto)
        form.add_widget(kamera_row)

        form.add_widget(Widget(size_hint_y=None, height=dp(12)))

        # ── TOMBOL AKSI (di bawah semua input) ───────────────────────────────
        btn_simpan = BorderedButton(
            text="💾  SIMPAN TRANSAKSI",
            bg_color=list(C_TEAL),
            border_color=[1, 1, 1, 0.9],
            size_hint_y=None, height=dp(56),
            font_size=dp(16))
        btn_simpan.bind(on_press=self._simpan)
        form.add_widget(btn_simpan)

        form.add_widget(Widget(size_hint_y=None, height=dp(8)))

        btn_dash = RoundedButton(
            text="DASHBOARD",
            bg_color=list(C_RED_BTN),
            size_hint_y=None, height=dp(46))
        btn_dash.bind(on_press=lambda *_: self._go("dashboard"))
        form.add_widget(btn_dash)

        form.add_widget(Widget(size_hint_y=None, height=dp(16)))
        scroll.add_widget(form)
        root.add_widget(scroll)
        self.add_widget(root)

    # ── KAMERA ────────────────────────────────────────────────────────────────

    def _buka_kamera(self, *_):
        """Buka kamera Android via Intent menggunakan FileProvider — aman di Android 7+."""
        try:
            try:
                from jnius import autoclass, cast
            except ImportError:
                from pyjnius import autoclass, cast
            Intent         = autoclass("android.content.Intent")
            MediaStore     = autoclass("android.provider.MediaStore")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity       = PythonActivity.mActivity

            # Gunakan getFilesDir() (internal app storage) — selalu bisa ditulis,
            # tidak perlu permission WRITE_EXTERNAL_STORAGE, dan didukung FileProvider
            # dengan tag <files-path> di provider_paths.xml
            files_dir = activity.getFilesDir().getAbsolutePath()

            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            fname = f"foto_bukti_{ts}.jpg"
            foto_dir = os.path.join(files_dir, "foto_bukti")
            os.makedirs(foto_dir, exist_ok=True)
            self._foto_tmp_path = os.path.join(foto_dir, fname)

            # Buat URI via FileProvider menggunakan path internal
            File         = autoclass("java.io.File")
            FileProvider = autoclass("androidx.core.content.FileProvider")
            foto_file    = File(self._foto_tmp_path)
            authority    = activity.getPackageName() + ".fileprovider"
            Uri_obj      = FileProvider.getUriForFile(activity, authority, foto_file)

            intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
            intent.putExtra(MediaStore.EXTRA_OUTPUT, cast("android.os.Parcelable", Uri_obj))
            intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)

            # Tangkap hasil via activity result callback
            # Unbind dulu kalau masih ada callback lama (cegah double-fire)
            try:
                from android.activity import unbind as activity_unbind
                activity_unbind(on_activity_result=self._on_kamera_result)
            except Exception:
                pass
            from android.activity import bind as activity_bind
            activity_bind(on_activity_result=self._on_kamera_result)
            activity.startActivityForResult(intent, 1001)

        except ImportError:
            # Bukan Android (PC/Colab) — gunakan Kivy Camera widget
            self._buka_kamera_kivy("Bukan Android")
        except Exception as e:
            # Android tapi ada error — tampilkan pesan dan fallback
            self._alert("⚠ Kamera Error",
                        f"Gagal membuka kamera:\n{type(e).__name__}: {e}")


    def _buka_kamera_kivy(self, err_info=""):
        """Fallback kamera untuk PC/Colab.
        - Jika webcam tersedia  → tampilkan Kivy Camera live.
        - Jika tidak tersedia   → mode input path file (cocok untuk Colab).
        """
        self._cam_widget = None
        cam_live_available = False

        # Coba inisialisasi Kivy Camera
        try:
            from kivy.uix.camera import Camera as KivyCamera
            test_cam = KivyCamera(play=True, index=0,
                                  size_hint=(1, 1), resolution=(640, 480))
            self._cam_widget = test_cam
            cam_live_available = True
        except Exception:
            self._cam_widget = None
            cam_live_available = False

        cam_content = popup_content(padding=dp(8), spacing=dp(8))

        if cam_live_available and self._cam_widget:
            # ── Mode kamera live (PC dengan webcam) ──────────────────────────
            cam_content.add_widget(self._cam_widget)
            cam_content.add_widget(Label(
                text="Arahkan ke objek lalu tekan Ambil Foto",
                color=C_TEXT_DRK, font_size=dp(10),
                size_hint_y=None, height=dp(24), halign="center"))

            btn_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            btn_ambil = RoundedButton(text="Ambil Foto", bg_color=list(C_OLIVE))
            btn_batal = RoundedButton(text="Batal", bg_color=list(C_RED_BTN),
                                      size_hint_x=0.38)
            btn_ambil.bind(on_press=self._capture_kivy)
            btn_batal.bind(on_press=lambda *_: self._tutup_kamera())
            btn_row.add_widget(btn_ambil)
            btn_row.add_widget(btn_batal)
            cam_content.add_widget(btn_row)

        else:
            # ── Mode Colab / server tanpa webcam: input path file ────────────
            info_lbl = Label(
                text="Kamera tidak tersedia di environment ini.\n"
                     "Masukkan path lengkap file foto (jpg/png):\n"
                     "Contoh Colab: /content/foto.jpg",
                color=C_TEXT_DRK, font_size=dp(11),
                size_hint_y=None, height=dp(70), halign="center")
            info_lbl.bind(width=lambda w, *a: setattr(w, "text_size", (w.width, None)))
            cam_content.add_widget(info_lbl)

            self._path_input = StyledInput(
                hint_text="/content/foto.jpg",
                size_hint_y=None, height=dp(40))
            cam_content.add_widget(self._path_input)

            cam_content.add_widget(Widget(size_hint_y=None, height=dp(6)))

            btn_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            btn_pakai = RoundedButton(text="Pakai Foto Ini", bg_color=list(C_OLIVE))
            btn_batal = RoundedButton(text="Batal", bg_color=list(C_RED_BTN),
                                      size_hint_x=0.38)
            btn_pakai.bind(on_press=self._capture_from_path)
            btn_batal.bind(on_press=lambda *_: self._tutup_kamera())
            btn_row.add_widget(btn_pakai)
            btn_row.add_widget(btn_batal)
            cam_content.add_widget(btn_row)

        self._cam_pop = Popup(
            title="Kamera - Foto Bukti Transaksi",
            content=cam_content, size_hint=(0.95, 0.80))
        self._cam_pop.open()

    def _capture_from_path(self, *_):
        """Pakai file foto yang diinput manual - mode Colab/PC tanpa webcam."""
        raw = getattr(self, "_path_input", None)
        path = raw.text.strip() if raw else ""
        if not path:
            self._alert("Path Kosong", "Masukkan path file foto terlebih dahulu.")
            return
        if not os.path.exists(path):
            self._alert("File Tidak Ditemukan", f"File tidak ada:\n{path}")
            return
        ext = os.path.splitext(path)[1].lower()
        if ext not in (".jpg", ".jpeg", ".png", ".bmp", ".webp"):
            self._alert("Format Tidak Didukung",
                        "Gunakan file jpg, jpeg, png, bmp, atau webp.")
            return
        self._foto_path = path
        self._update_preview(path)
        self._tutup_kamera()
        self._alert("Foto Dipilih", f"Foto bukti:\n{os.path.basename(path)}")

    def _capture_kivy(self, *_):
        """Ambil foto dari Kivy Camera widget - mode kamera live."""
        if not self._cam_widget:
            self._alert("Kamera Tidak Tersedia",
                        "Tidak ada kamera aktif.\nGunakan mode input path file.")
            self._tutup_kamera()
            return
        try:
            ts    = datetime.now().strftime("%Y%m%d_%H%M%S")
            fname = f"foto_bukti_{ts}.png"
            path  = None
            # Hanya coba direktori yang valid di non-Android
            for d in [os.path.join(os.getcwd(), "nota"),
                      tempfile.gettempdir()]:
                try:
                    os.makedirs(d, exist_ok=True)
                    path = os.path.join(d, fname)
                    break
                except Exception:
                    continue
            if path:
                self._cam_widget.export_to_png(path)
                self._foto_path = path
                self._update_preview(path)
                self._tutup_kamera()
                self._alert("Foto Diambil", f"Foto tersimpan:\n{path}")
            else:
                self._alert("Gagal", "Tidak bisa menyimpan foto ke disk.")
        except Exception as e:
            self._alert("Error Kamera", f"{type(e).__name__}: {e}")

    def _on_kamera_result(self, requestCode, resultCode, intent):
        """Callback setelah kamera Android selesai (Activity Result)."""
        # Unbind setelah diterima agar tidak terakumulasi di setiap buka kamera
        try:
            from android.activity import unbind as _unbind
            _unbind(on_activity_result=self._on_kamera_result)
        except Exception:
            pass
        RESULT_OK = -1
        if requestCode == 1001 and resultCode == RESULT_OK:
            path = getattr(self, "_foto_tmp_path", None)
            if path and os.path.exists(path):
                self._foto_path = path
                self._update_preview(path)
                self._alert("✅ Foto Diambil",
                            f"Foto bukti berhasil diambil:\n{os.path.basename(path)}")
            else:
                self._alert("⚠ Foto Tidak Ditemukan",
                            "Kamera selesai tapi file tidak ditemukan.")

    def _tutup_kamera(self):
        try:
            if hasattr(self, "_cam_widget") and self._cam_widget:
                self._cam_widget.play = False
        except Exception:
            pass
        if hasattr(self, "_cam_pop"):
            try:
                self._cam_pop.dismiss()
            except Exception:
                pass

    def _hapus_foto(self, *_):
        self._foto_path = None
        self._preview_box.clear_widgets()
        self._preview_lbl = Label(
            text="[ Belum ada foto ]",
            color=C_TEXT_DRK, font_size=dp(11),
            halign="center", valign="middle")
        self._preview_lbl.bind(size=self._preview_lbl.setter("text_size"))
        self._preview_box.add_widget(self._preview_lbl)

    def _update_preview(self, path):
        """Tampilkan thumbnail foto di preview box."""
        self._preview_box.clear_widgets()
        try:
            img_widget = Image(
                source=path, size_hint=(1, 1),
                allow_stretch=True, keep_ratio=True)
            self._preview_box.add_widget(img_widget)
        except Exception:
            lbl = Label(text=f"📷 {os.path.basename(path)}",
                        color=C_TEXT_DRK, font_size=dp(11), halign="center")
            lbl.bind(size=lbl.setter("text_size"))
            self._preview_box.add_widget(lbl)

    def _simpan(self, *_):
        try:
            tx_id  = self._inputs["id"].text.strip()   or "TX-AUTO"
            harga  = float(self._inputs["harga"].text  or 0)
            jumlah = float(self._inputs["jumlah"].text or 0)
        except ValueError:
            self._alert("Input tidak valid!", "Pastikan harga & jumlah berupa angka.")
            return

        if harga <= 0 or jumlah <= 0:
            self._alert("Input kosong!", "Harga dan Jumlah harus diisi.")
            return

        nama_penjual = self.data.get("nama_penjual", "-")
        tx = {
            "id":           tx_id,
            "harga_kg":     harga,
            "jumlah_kg":    jumlah,
            "catatan":      self._catatan.text,
            "waktu":        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "tanggal":      datetime.now().strftime("%d/%m"),
            "nama_penjual": nama_penjual,
            "foto_path":    self._foto_path or "",
        }
        self.data["transactions"].append(tx)
        save_data(self.data)

        # Reset form
        for inp in self._inputs.values():
            inp.text = ""
        self._catatan.text = ""
        self._hapus_foto()  # reset preview foto

        self._alert("✅ Berhasil!", f"Transaksi {tx_id} tersimpan.")

    def _alert(self, title, msg):
        content = popup_content(padding=dp(16), spacing=dp(10))
        content.add_widget(Label(text=msg, color=C_TEXT_DRK,
                                 font_size=dp(13), halign="center"))
        btn = RoundedButton(text="OK", bg_color=list(C_RED_BTN),
                            size_hint_y=None, height=dp(40))
        pop = Popup(title=title, content=content, size_hint=(0.8, 0.35))
        btn.bind(on_press=pop.dismiss)
        content.add_widget(btn)
        pop.open()

    def _go(self, screen):
        self.data = load_data()
        self.manager.transition = SlideTransition(direction="left")
        self.manager.current = screen

    def on_enter(self):
        self.data = load_data()
        self._nama_label.text = f"👤 {self.data.get('nama_penjual', '-')}"


# ═══════════════════════════════════════════════════════════════════════════
#  LAYAR 4 – DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════

class DashboardScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._cards = {}
        self._build()

    def _build(self):
        root = BoxLayout(orientation="vertical")

        # Header dengan nama penjual
        header = BoxLayout(size_hint_y=None, height=dp(54), orientation="vertical",
                          padding=[dp(8), dp(4)])
        with header.canvas.before:
            Color(*C_BG)
            self._hbg = Rectangle(pos=header.pos, size=header.size)
        header.bind(pos=lambda *_: setattr(self._hbg, "pos", header.pos),
                    size=lambda *_: setattr(self._hbg, "size", header.size))
        
        # Load nama penjual
        data = load_data()
        nama_penjual = data.get("nama_penjual", "-")
        
        header.add_widget(Label(text="DASHBOARD", bold=True,
                                font_size=dp(16), color=C_DARK_GRN, size_hint_y=None, height=dp(26)))
        self._nama_label = Label(text=f"👤 {nama_penjual}",
                                 font_size=dp(11), color=C_GOLD, size_hint_y=None, height=dp(18))
        header.add_widget(self._nama_label)
        root.add_widget(header)

        # Scroll konten
        scroll = ScrollView()
        body   = BoxLayout(
            orientation="vertical",
            padding=[dp(14), dp(10)],
            spacing=dp(10),
            size_hint_y=None)
        body.bind(minimum_height=body.setter("height"))

        with body.canvas.before:
            Color(*C_BG)
            self._bbg = Rectangle(pos=body.pos, size=body.size)
        body.bind(pos=lambda *_: setattr(self._bbg, "pos", body.pos),
                  size=lambda *_: setattr(self._bbg, "size", body.size))

        stat_defs = [
            ("total_income",  "TOTAL PENDAPATAN",          "Rp. 0"),
            ("total_kg",      "TOTAL Kg TERJUAL",          "0 Kg"),
            ("total_tx",      "TOTAL TRANSAKSI",           "0"),
            ("avg_price",     "RATA RATA HARGA PER Kg",    "Rp. 0"),
        ]
        for key, label, val in stat_defs:
            card = StatCard(label, val, size_hint_x=1)
            self._cards[key] = card
            body.add_widget(card)

        body.add_widget(Widget(size_hint_y=None, height=dp(6)))

        # Tombol History & Curva
        btn_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        btn_hist = RoundedButton(text="History Penjualan",
                                 bg_color=list(C_GOLD), font_size=dp(13))
        btn_hist.bind(on_press=self._show_history)
        btn_curva = RoundedButton(text="Curva",
                                  bg_color=list(C_DARK_GRN), font_size=dp(13))
        btn_curva.bind(on_press=lambda *_: self._go("curva"))
        btn_row.add_widget(btn_hist)
        btn_row.add_widget(btn_curva)
        body.add_widget(btn_row)

        body.add_widget(Widget(size_hint_y=None, height=dp(8)))

        # Tombol Reset History & Reset Dashboard
        btn_reset_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        btn_reset_hist = RoundedButton(text="Reset History",
                                       bg_color=list(C_RED_BTN), font_size=dp(13))
        btn_reset_hist.bind(on_press=self._confirm_reset_history)
        btn_reset_dash = RoundedButton(text="Reset Dashboard",
                                       bg_color=list(C_RED_BTN), font_size=dp(13))
        btn_reset_dash.bind(on_press=self._confirm_reset_dashboard)
        btn_reset_row.add_widget(btn_reset_hist)
        btn_reset_row.add_widget(btn_reset_dash)
        body.add_widget(btn_reset_row)

        body.add_widget(Widget(size_hint_y=None, height=dp(8)))

        # Tombol Kembali ke Penjualan
        btn_kembali = RoundedButton(text="Kembali ke Penjualan",
                                    bg_color=list(C_OLIVE), font_size=dp(13),
                                    size_hint_y=None, height=dp(44))
        btn_kembali.bind(on_press=lambda *_: self._go("penjualan"))
        body.add_widget(btn_kembali)

        scroll.add_widget(body)
        root.add_widget(scroll)

        self.add_widget(root)

    def on_enter(self):
        data = load_data()
        self._nama_label.text = f"👤 {data.get('nama_penjual', '-')}"
        inc, kg, tx, avg = get_stats(data)
        self._cards["total_income"].update(f"Rp. {int(inc):,}".replace(",", "."))
        self._cards["total_kg"].update(f"{kg:.1f} Kg")
        self._cards["total_tx"].update(str(tx))
        self._cards["avg_price"].update(f"Rp. {int(avg):,}".replace(",", "."))

    def _show_history(self, *_):
        data = load_data()
        txs  = data.get("transactions", [])
        if not txs:
            self._alert("History Kosong", "Belum ada transaksi tersimpan.")
            return

        # Simpan referensi popup agar bisa di-refresh setelah hapus
        self._history_popup_ref = None

        content = popup_content(padding=dp(10), spacing=dp(6))

        # ── Header info jumlah transaksi ─────────────────────────────────────
        info_label = Label(
            text=f"Total {len(txs)} transaksi  •  Tap [🗑] untuk hapus satu item",
            font_size=dp(11), color=C_DARK_GRN,
            size_hint_y=None, height=dp(22), halign="center"
        )
        info_label.bind(width=lambda w, *_: setattr(w, "text_size", (w.width, None)))
        content.add_widget(info_label)

        sv    = ScrollView(size_hint=(1, 1))
        inner = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        inner.bind(minimum_height=inner.setter("height"))

        # Tampilkan dari terbaru, semua transaksi
        for t in reversed(txs):
            total = t["harga_kg"] * t["jumlah_kg"]
            nama  = t.get("nama_penjual", "-")
            catatan = t.get("catatan", "").strip()

            # ── Card container untuk satu transaksi ──────────────────────────
            card_h = dp(148) if catatan else dp(118)
            card = BoxLayout(
                orientation="vertical",
                size_hint_y=None, height=card_h,
                padding=[dp(10), dp(8)], spacing=dp(4)
            )
            with card.canvas.before:
                Color(*C_DARK_GRN)
                card_bg = RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(8)])
            card.bind(
                pos=lambda w, *_, r=card_bg: setattr(r, "pos", w.pos),
                size=lambda w, *_, r=card_bg: setattr(r, "size", w.size)
            )

            # Baris 1: ID + tanggal (kuning emas)
            lbl_id = Label(
                text=f"[b]{t['id']}[/b]   📅 {t.get('tanggal', '-')}   👤 {nama}",
                markup=True, font_size=dp(13),
                color=C_GOLD,
                size_hint_y=None, height=dp(22),
                halign="left"
            )
            lbl_id.bind(width=lambda w, *_: setattr(w, "text_size", (w.width, None)))
            card.add_widget(lbl_id)

            # Baris 2: Detail kg × harga
            lbl_detail = Label(
                text=f"🍄  {t['jumlah_kg']} kg  ×  Rp {int(t['harga_kg']):,}".replace(",", "."),
                font_size=dp(14),
                color=C_WHITE,
                size_hint_y=None, height=dp(22),
                halign="left"
            )
            lbl_detail.bind(width=lambda w, *_: setattr(w, "text_size", (w.width, None)))
            card.add_widget(lbl_detail)

            # Baris 3: Total (hijau terang)
            lbl_total = Label(
                text=f"💰 Total:  Rp {int(total):,}".replace(",", "."),
                font_size=dp(15), bold=True,
                color=(0.6, 1.0, 0.4, 1),
                size_hint_y=None, height=dp(24),
                halign="left"
            )
            lbl_total.bind(width=lambda w, *_: setattr(w, "text_size", (w.width, None)))
            card.add_widget(lbl_total)

            # Baris 4 (opsional): Catatan
            if catatan:
                lbl_cat = Label(
                    text=f"💬 {catatan}",
                    font_size=dp(12),
                    color=(0.9, 0.85, 0.7, 1),
                    size_hint_y=None, height=dp(20),
                    halign="left"
                )
                lbl_cat.bind(width=lambda w, *_: setattr(w, "text_size", (w.width, None)))
                card.add_widget(lbl_cat)

            # Baris tombol: Export Nota + Hapus
            btn_row = BoxLayout(
                size_hint_y=None, height=dp(34),
                spacing=dp(8), padding=[0, dp(2)]
            )
            btn_export = RoundedButton(
                text="📋 Export Nota", bg_color=list(C_GOLD),
                font_size=dp(12), size_hint_x=0.65
            )
            btn_export.bind(on_press=lambda b, tx=t: self._export_nota(tx))

            btn_hapus = RoundedButton(
                text="🗑 Hapus", bg_color=list(C_RED_BTN),
                font_size=dp(12), size_hint_x=0.35
            )
            btn_hapus.bind(on_press=lambda b, tx=t: (
                self._confirm_hapus_satu(tx),
            ))

            btn_row.add_widget(btn_export)
            btn_row.add_widget(btn_hapus)
            card.add_widget(btn_row)

            inner.add_widget(card)

        sv.add_widget(inner)
        content.add_widget(sv)

        btn_tutup = RoundedButton(text="Tutup", bg_color=list(C_RED_BTN),
                                  size_hint_y=None, height=dp(42))
        pop = Popup(title="History Penjualan", content=content,
                    size_hint=(0.94, 0.82))
        btn_tutup.bind(on_press=pop.dismiss)
        content.add_widget(btn_tutup)

        self._history_popup_ref = pop
        pop.open()

    def _confirm_hapus_satu(self, tx):
        """Popup konfirmasi sebelum hapus satu transaksi."""
        total = tx["harga_kg"] * tx["jumlah_kg"]
        content = popup_content(padding=dp(16), spacing=dp(10))

        content.add_widget(Label(
            text=f"Hapus transaksi ini?\n\n"
                 f"[b]{tx['id']}[/b]  —  {tx.get('tanggal', '-')}\n"
                 f"{tx['jumlah_kg']} kg × Rp{int(tx['harga_kg']):,}\n"
                 f"Total: Rp{int(total):,}".replace(",", "."),
            markup=True, color=C_TEXT_DRK, font_size=dp(13),
            halign="center", size_hint_y=None, height=dp(90)
        ))

        btn_box = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        btn_yes = RoundedButton(text="Ya, Hapus", bg_color=list(C_RED_BTN),
                                font_size=dp(13))
        btn_no  = RoundedButton(text="Batal", bg_color=list(C_DARK_GRN),
                                font_size=dp(13))

        pop_konfirm = Popup(title="Konfirmasi Hapus", content=content,
                            size_hint=(0.82, 0.42))

        btn_yes.bind(on_press=lambda *_: (
            self._hapus_satu_transaksi(tx),
            pop_konfirm.dismiss()
        ))
        btn_no.bind(on_press=pop_konfirm.dismiss)

        btn_box.add_widget(btn_yes)
        btn_box.add_widget(btn_no)
        content.add_widget(btn_box)
        pop_konfirm.open()

    def _hapus_satu_transaksi(self, tx):
        """Hapus satu transaksi berdasarkan id + waktu, lalu refresh stats & history."""
        data = load_data()
        sebelum = len(data.get("transactions", []))

        # Filter keluar transaksi yang cocok (id + waktu sebagai key unik)
        data["transactions"] = [
            t for t in data.get("transactions", [])
            if not (t.get("id") == tx.get("id") and t.get("waktu") == tx.get("waktu"))
        ]
        sesudah = len(data["transactions"])
        save_data(data)

        # ── Update stat cards ─────────────────────────────────────────────────
        inc, kg, tx_count, avg = get_stats(data)
        self._cards["total_income"].update(f"Rp. {int(inc):,}".replace(",", "."))
        self._cards["total_kg"].update(f"{kg:.1f} Kg")
        self._cards["total_tx"].update(str(tx_count))
        self._cards["avg_price"].update(f"Rp. {int(avg):,}".replace(",", "."))

        # ── Tutup popup history lama & buka ulang yang sudah terupdate ────────
        if self._history_popup_ref:
            try:
                self._history_popup_ref.dismiss()
            except Exception:
                pass
            self._history_popup_ref = None

        dihapus = sebelum - sesudah
        if dihapus > 0:
            # Buka ulang history jika masih ada data
            Clock.schedule_once(lambda dt: self._show_history(), 0.15)
        else:
            self._alert("Info", "Transaksi tidak ditemukan.")

    def _simpan_ke_gallery_android(self, img_pil, filename):
        """Simpan gambar PIL ke Gallery Android menggunakan MediaStore (Android 10+ / API 29+).
        Return (True, path_string) jika berhasil, (False, error_string) jika gagal."""
        try:
            import io
            try:
                from jnius import autoclass, jarray, jbyte
            except ImportError:
                from pyjnius import autoclass, jarray, jbyte

            Build = autoclass("android.os.Build$VERSION")

            if Build.SDK_INT >= 29:
                # ── Android 10+ : pakai MediaStore ──────────────────────────
                ContentValues              = autoclass("android.content.ContentValues")
                MediaStore_Images_Media    = autoclass("android.provider.MediaStore$Images$Media")
                PythonActivity             = autoclass("org.kivy.android.PythonActivity")
                activity                   = PythonActivity.mActivity

                values = ContentValues()
                values.put("_display_name", filename)
                values.put("mime_type", "image/jpeg")
                values.put("relative_path", "Pictures/SYAJAMUR")
                values.put("is_pending", 1)

                resolver = activity.getContentResolver()
                uri = resolver.insert(MediaStore_Images_Media.EXTERNAL_CONTENT_URI, values)

                if uri is None:
                    return False, "MediaStore.insert() mengembalikan null"

                buf = io.BytesIO()
                img_pil.save(buf, "JPEG", quality=85)
                raw_bytes = buf.getvalue()

                # Konversi Python bytes → Java byte[] via bytearray (lebih efisien dari list)
                java_bytes = jarray(jbyte)(bytearray(raw_bytes))

                out_stream = resolver.openOutputStream(uri)
                out_stream.write(java_bytes)
                out_stream.flush()
                out_stream.close()

                values2 = ContentValues()
                values2.put("is_pending", 0)
                resolver.update(uri, values2, None, None)

                return True, f"Pictures/SYAJAMUR/{filename}"

            else:
                # ── Android ≤ 9 : tulis file biasa lalu scan ────────────────
                import tempfile
                save_dir = "/storage/emulated/0/Pictures/SYAJAMUR"
                os.makedirs(save_dir, exist_ok=True)
                fpath = os.path.join(save_dir, filename)
                img_pil.save(fpath, "JPEG", quality=95)

                # Trigger Media Scanner
                # PENTING: scanFile() butuh Java String[], bukan Python list biasa
                try:
                    from jnius import autoclass as _jac, jarray as _jarray
                except ImportError:
                    from pyjnius import autoclass as _jac, jarray as _jarray
                MediaScannerConnection = _jac("android.media.MediaScannerConnection")
                PythonActivity2        = _jac("org.kivy.android.PythonActivity")
                activity2              = PythonActivity2.mActivity
                JString                = _jac("java.lang.String")
                paths_arr              = _jarray(JString)([str(fpath)])
                MediaScannerConnection.scanFile(activity2, paths_arr, None, None)
                return True, fpath

        except Exception as e:
            return False, str(e)

    def _export_nota(self, transaction):
        """Export transaksi menjadi nota JPG dengan aspek rasio 1:1"""
        try:
            # Lazy import PIL agar tidak crash saat startup di Android
            try:
                from PIL import Image as PILImage, ImageDraw, ImageFont
            except ImportError as pil_err:
                self._alert("Pillow Tidak Tersedia",
                            f"Library Pillow tidak ditemukan:\n{pil_err}")
                return

            import tempfile
            from pathlib import Path
            from kivy.resources import resource_find as _rf
            data = load_data()
            nama_penjual = data.get("nama_penjual", "Nama Tidak Ditetapkan")
            
            # Buat gambar 512x512 (1:1 ratio)
            img = PILImage.new("RGB", (512, 512), color=(245, 234, 207))
            
            # Tambahkan pattern background dengan opacity 8%
            try:
                pattern_path = _rf("NOTA_PATTERN_ICON.png") or "NOTA_PATTERN_ICON.png"
                if os.path.exists(pattern_path):
                    pattern_img = PILImage.open(pattern_path).convert("RGBA")
                    # Resize pattern ke ukuran yang wajar untuk tiling
                    _resample = getattr(PILImage, "Resampling", None)
                    _lanczos = _resample.LANCZOS if _resample else PILImage.LANCZOS
                    pattern_img = pattern_img.resize((64, 64), _lanczos)
                    
                    # Set opacity ke 8% (alpha = 20 dari 255)
                    alpha = pattern_img.split()[3]  # Get alpha channel
                    alpha = alpha.point(lambda p: int(p * 0.08))  # 8% opacity
                    pattern_img.putalpha(alpha)
                    
                    # Tile pattern di seluruh image
                    for y in range(0, 512, 64):
                        for x in range(0, 512, 64):
                            img.paste(pattern_img, (x, y), pattern_img)
            except Exception as pattern_err:
                pass  # Jika pattern gagal, lanjutkan dengan background solid
            
            draw = ImageDraw.Draw(img)
            
            # Load font TrueType — cari dari berbagai lokasi (Android / Linux / fallback)
            def _load_font(size):
                candidates = [
                    # Android (Kivy/p4a biasanya bundel DejaVu)
                    "/system/fonts/DroidSans.ttf",
                    "/system/fonts/Roboto-Regular.ttf",
                    "/system/fonts/NotoSans-Regular.ttf",
                    # Linux / Colab
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
                ]
                for path in candidates:
                    if os.path.exists(path):
                        try:
                            return ImageFont.truetype(path, size)
                        except Exception:
                            continue
                # Terakhir: load_default() dengan size hint (Pillow >= 9.2.0)
                try:
                    return ImageFont.load_default(size=size)
                except TypeError:
                    return ImageFont.load_default()

            font_title  = _load_font(22)
            font_header = _load_font(20)
            font_text   = _load_font(17)
            font_label  = _load_font(16)
            
            y = 20
            
            # Header SYAJAMUR - center manual (font default ~6px/char)
            title_text = "SYAJAMUR - Sistem Penjualan Jamur"
            title_w    = len(title_text) * 6
            draw.text(((512 - title_w) // 2, y), title_text,
                      fill=(68, 79, 34), font=font_title)
            y += 30

            sub_text = "NOTA PENJUALAN"
            sub_w    = len(sub_text) * 6
            draw.text(((512 - sub_w) // 2, y), sub_text,
                      fill=(113, 50, 35), font=font_title)
            y += 40

            # Nama Penjual
            draw.text((20, y), f"Penjual : {nama_penjual}", fill=(46, 46, 36), font=font_text)
            y += 35

            # Garis pemisah
            draw.line([(20, y), (492, y)], fill=(120, 127, 40), width=2)
            y += 20

            # Tanggal & Waktu
            tx_time = transaction.get("waktu", "-")
            draw.text((20, y), f"Waktu   : {tx_time}", fill=(46, 46, 36), font=font_label)
            y += 30

            # ID Transaksi
            draw.text((20, y), f"Trx ID  : {transaction.get('id', '-')}", fill=(46, 46, 36), font=font_label)
            y += 30

            # Garis pemisah
            draw.line([(20, y), (492, y)], fill=(120, 127, 40), width=1)
            y += 20

            # Detail Transaksi
            jumlah = transaction.get("jumlah_kg", 0)
            harga  = transaction.get("harga_kg",  0)
            total  = jumlah * harga

            draw.text((20, y), f"Jumlah  : {jumlah} kg", fill=(46, 46, 36), font=font_label)
            y += 30
            draw.text((20, y),
                      f"Harga/kg: Rp{int(harga):,}".replace(",", "."),
                      fill=(46, 46, 36), font=font_label)
            y += 30

            # Garis pemisah tebal
            draw.line([(20, y), (492, y)], fill=(120, 127, 40), width=2)
            y += 20

            # Total
            draw.text((20, y),
                      f"TOTAL   : Rp{int(total):,}".replace(",", "."),
                      fill=(113, 50, 35), font=font_header)
            y += 45

            # Catatan jika ada
            catatan = transaction.get("catatan", "").strip()
            if catatan:
                draw.line([(20, y), (492, y)], fill=(120, 127, 40), width=1)
                y += 16
                draw.text((20, y), f"Catatan : {catatan[:60]}", fill=(46, 46, 36), font=font_label)
                y += 28

            # Footer
            draw.line([(20, y), (492, y)], fill=(120, 127, 40), width=2)
            y += 16
            footer   = "Terima kasih telah bertransaksi!"
            footer_w = len(footer) * 6
            draw.text(((512 - footer_w) // 2, y), footer,
                      fill=(68, 79, 34), font=font_label)
            y += 30

            # ── FOTO BUKTI (jika ada) ────────────────────────────────────────
            foto_path = transaction.get("foto_path", "").strip()
            if foto_path and os.path.exists(foto_path):
                try:
                    # Buat canvas lebih tinggi untuk foto: 512 x (512 + tinggi_foto)
                    foto_raw    = PILImage.open(foto_path).convert("RGB")
                    max_w, max_h = 472, 200          # max ukuran foto di nota
                    _resample2 = getattr(PILImage, "Resampling", None)
                    _lanczos2 = _resample2.LANCZOS if _resample2 else PILImage.LANCZOS
                    foto_raw.thumbnail((max_w, max_h), _lanczos2)

                    # Hitung posisi y setelah footer
                    foto_y = y + 10
                    new_h  = max(512, foto_y + foto_raw.height + 20)

                    # Buat gambar baru yang lebih tinggi
                    img_tall = PILImage.new("RGB", (512, new_h), color=(245, 234, 207))
                    img_tall.paste(img, (0, 0))           # salin isi lama
                    draw_tall = ImageDraw.Draw(img_tall)

                    draw_tall.line([(20, foto_y - 4), (492, foto_y - 4)],
                                   fill=(120, 127, 40), width=1)
                    label_bukti = "FOTO BUKTI TRANSAKSI"
                    lw = len(label_bukti) * 6
                    draw_tall.text(((512 - lw) // 2, foto_y),
                                   label_bukti, fill=(113, 50, 35), font=font_label)
                    foto_y += 18
                    x_offset = (512 - foto_raw.width) // 2
                    img_tall.paste(foto_raw, (x_offset, foto_y))
                    img = img_tall  # pakai gambar baru yang lebih tinggi
                except Exception:
                    pass  # jika foto gagal dimuat, nota tetap dicetak tanpa foto

            # ── Simpan file ──────────────────────────────────────────────────
            filename = (
                f"nota_{transaction.get('id', 'unknown')}_"
                f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            )

            saved      = False
            saved_path = ""
            last_err   = ""

            # ── Coba simpan via Android MediaStore / MediaScanner ────────────
            # (akan ImportError di Colab → langsung ke fallback)
            try:
                ok, info = self._simpan_ke_gallery_android(img, filename)
                if ok:
                    saved      = True
                    saved_path = info
            except Exception as e:
                last_err = f"Android MediaStore: {e}"

            # ── Fallback: simpan ke disk lokal (Colab / PC / debug) ──────────
            if not saved:
                try:
                    from kivy.app import App as _App
                    _app = _App.get_running_app()
                    _udd = _app.user_data_dir if _app else None
                except Exception:
                    _udd = None

                candidate_dirs = []
                if _udd:
                    candidate_dirs.append(os.path.join(_udd, "nota"))
                # /content/nota adalah path default Colab — prioritaskan
                candidate_dirs += [
                    "/content/nota",
                    os.path.join(os.getcwd(), "nota"),
                    tempfile.gettempdir(),
                ]

                for directory in candidate_dirs:
                    try:
                        os.makedirs(directory, exist_ok=True)
                        filepath = os.path.join(directory, filename)
                        img.save(filepath, "JPEG", quality=95)
                        saved      = True
                        saved_path = filepath
                        break
                    except Exception as err:
                        last_err = str(err)
                        continue

            if saved:
                # Di Colab: tampilkan path lengkap agar bisa di-download
                # lewat panel Files di sidebar Colab
                msg = f"Nota tersimpan:\n{saved_path}"
                if saved_path.startswith("/content"):
                    msg += "\n\nColab: buka panel Files (ikon folder)\nlalu download file tersebut."
                self._alert("Nota Berhasil", msg)
            else:
                self._alert(
                    "Gagal Simpan Nota",
                    f"Semua lokasi gagal.\nError:\n{last_err}"
                )

        except Exception as e:
            self._alert("Error", f"Gagal membuat nota:\n{type(e).__name__}: {e}")

    def _alert(self, title, msg):
        content = popup_content(padding=dp(16), spacing=dp(10))
        content.add_widget(Label(text=msg, color=C_TEXT_DRK,
                                 font_size=dp(13), halign="center"))
        btn = RoundedButton(text="OK", bg_color=list(C_RED_BTN),
                            size_hint_y=None, height=dp(40))
        pop = Popup(title=title, content=content, size_hint=(0.8, 0.32))
        btn.bind(on_press=pop.dismiss)
        content.add_widget(btn)
        pop.open()

    def _confirm_reset_history(self, *_):
        content = popup_content(padding=dp(16), spacing=dp(12))
        content.add_widget(Label(
            text="Apakah Anda yakin ingin menghapus semua history penjualan?",
            color=C_TEXT_DRK, font_size=dp(13), halign="center",
            size_hint_y=None, height=dp(50)))
        
        btn_box = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        btn_yes = RoundedButton(text="Hapus", bg_color=list(C_RED_BTN),
                                font_size=dp(12))
        btn_no = RoundedButton(text="Batal", bg_color=list(C_DARK_GRN),
                               font_size=dp(12))
        
        pop = Popup(title="Konfirmasi Reset History", content=content, 
                    size_hint=(0.85, 0.32))
        
        btn_yes.bind(on_press=lambda *_: (self._execute_reset_history(), pop.dismiss()))
        btn_no.bind(on_press=pop.dismiss)
        
        btn_box.add_widget(btn_yes)
        btn_box.add_widget(btn_no)
        content.add_widget(btn_box)
        pop.open()

    def _execute_reset_history(self, *_):
        data = load_data()
        data["transactions"] = []
        save_data(data)
        
        # Update cards
        self._cards["total_income"].update("Rp. 0")
        self._cards["total_kg"].update("0.0 Kg")
        self._cards["total_tx"].update("0")
        self._cards["avg_price"].update("Rp. 0")
        
        self._alert("✅ Berhasil!", "History penjualan telah dihapus.")

    def _confirm_reset_dashboard(self, *_):
        content = popup_content(padding=dp(16), spacing=dp(12))
        content.add_widget(Label(
            text="Apakah Anda yakin ingin mereset semua data dashboard?",
            color=C_TEXT_DRK, font_size=dp(13), halign="center",
            size_hint_y=None, height=dp(50)))
        
        btn_box = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        btn_yes = RoundedButton(text="Reset", bg_color=list(C_RED_BTN),
                                font_size=dp(12))
        btn_no = RoundedButton(text="Batal", bg_color=list(C_DARK_GRN),
                               font_size=dp(12))
        
        pop = Popup(title="Konfirmasi Reset Dashboard", content=content, 
                    size_hint=(0.85, 0.32))
        
        btn_yes.bind(on_press=lambda *_: (self._execute_reset_dashboard(), pop.dismiss()))
        btn_no.bind(on_press=pop.dismiss)
        
        btn_box.add_widget(btn_yes)
        btn_box.add_widget(btn_no)
        content.add_widget(btn_box)
        pop.open()

    def _execute_reset_dashboard(self, *_):
        data = load_data()
        data["transactions"] = []
        save_data(data)
        
        # Update cards
        self._cards["total_income"].update("Rp. 0")
        self._cards["total_kg"].update("0.0 Kg")
        self._cards["total_tx"].update("0")
        self._cards["avg_price"].update("Rp. 0")
        
        self._alert("✅ Berhasil!", "Dashboard telah direset.")

    def _go(self, screen):
        self.manager.transition = SlideTransition(direction="left")
        self.manager.current = screen


# ═══════════════════════════════════════════════════════════════════════════
#  LAYAR 5 – CURVA PENJUALAN HARIAN
# ═══════════════════════════════════════════════════════════════════════════

class CurvaScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._chart = None
        self._build()

    def _build(self):
        root = BoxLayout(orientation="vertical")

        # Header olive dengan nama penjual
        header = BoxLayout(size_hint_y=None, height=dp(48), orientation="vertical",
                          padding=[dp(8), dp(4)])
        with header.canvas.before:
            Color(*C_OLIVE)
            self._hbg = Rectangle(pos=header.pos, size=header.size)
        header.bind(pos=lambda *_: setattr(self._hbg, "pos", header.pos),
                    size=lambda *_: setattr(self._hbg, "size", header.size))
        
        # Load nama penjual
        data = load_data()
        nama_penjual = data.get("nama_penjual", "-")
        
        header.add_widget(Label(text="Curva Penjualan", bold=True,
                                font_size=dp(16), color=C_WHITE, size_hint_y=None, height=dp(24)))
        self._nama_label = Label(text=f"👤 {nama_penjual}",
                                 font_size=dp(10), color=C_GOLD, size_hint_y=None, height=dp(18))
        header.add_widget(self._nama_label)
        root.add_widget(header)

        body = BoxLayout(orientation="vertical", padding=[dp(12), dp(10)],
                         spacing=dp(8))
        with body.canvas.before:
            Color(*C_BG)
            self._bbg = Rectangle(pos=body.pos, size=body.size)
        body.bind(pos=lambda *_: setattr(self._bbg, "pos", body.pos),
                  size=lambda *_: setattr(self._bbg, "size", body.size))

        self._judul_label = Label(
            text="Kurva Per Transaksi",
            font_size=dp(13), bold=True,
            color=C_DARK_GRN, size_hint_y=None, height=dp(26),
            halign="left")
        body.add_widget(self._judul_label)

        self._chart = SalesChart(size_hint=(1, 1))
        body.add_widget(self._chart)

        body.add_widget(Widget(size_hint_y=None, height=dp(8)))

        # Tombol Kembali
        btn_nav = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        btn_dashboard = RoundedButton(text="Kembali ke Dashboard",
                                      bg_color=list(C_DARK_GRN), font_size=dp(13))
        btn_dashboard.bind(on_press=lambda *_: self._go("dashboard"))
        btn_penjualan = RoundedButton(text="Kembali ke Penjualan",
                                      bg_color=list(C_RED_BTN), font_size=dp(13))
        btn_penjualan.bind(on_press=lambda *_: self._go("penjualan"))
        btn_nav.add_widget(btn_dashboard)
        btn_nav.add_widget(btn_penjualan)
        body.add_widget(btn_nav)

        root.add_widget(body)

        self.add_widget(root)

    def on_enter(self):
        data = load_data()
        self._nama_label.text = f"👤 {data.get('nama_penjual', '-')}"
        txs = data.get("transactions", [])

        if not txs:
            # Data contoh jika belum ada transaksi
            contoh_values = []
            contoh_labels = []
            contoh_days   = []
            base = 80000
            for i in range(8):
                base += random.randint(-10000, 40000)
                contoh_values.append(max(0, base))
                contoh_labels.append(f"TX-{i+1:02d}")
                contoh_days.append(i // 3)   # ganti hari tiap 3 tx (contoh)
            self._judul_label.text = "Kurva Per Transaksi  (data contoh)"
            Clock.schedule_once(
                lambda dt: self._chart.set_data(contoh_values, contoh_labels, contoh_days), 0.1)
            return

        # ── Urutkan transaksi berdasarkan waktu ───────────────────────────────
        def _parse_waktu(t):
            try:
                return datetime.strptime(t["waktu"], "%Y-%m-%d %H:%M:%S")
            except Exception:
                return datetime.min

        sorted_txs = sorted(txs, key=_parse_waktu)

        # ── Buat indeks hari (0, 1, 2, ...) per transaksi ────────────────────
        values      = []
        labels      = []
        day_indices = []

        day_map   = {}   # tanggal → indeks hari
        day_count = 0

        for t in sorted_txs:
            try:
                dt  = _parse_waktu(t)
                tgl = dt.date()
            except Exception:
                tgl = None

            if tgl is not None:
                if tgl not in day_map:
                    day_map[tgl] = day_count
                    day_count += 1
                d_idx = day_map[tgl]
            else:
                d_idx = 0

            total = t["harga_kg"] * t["jumlah_kg"]
            values.append(total)
            labels.append(t.get("id", "-"))
            day_indices.append(d_idx)

        total_tx   = len(values)
        total_hari = day_count
        self._judul_label.text = (
            f"Kurva Per Transaksi  •  {total_tx} tx  •  {total_hari} hari"
        )

        Clock.schedule_once(
            lambda dt: self._chart.set_data(values, labels, day_indices), 0.1)

    def _go(self, screen):
        self.manager.transition = SlideTransition(direction="right")
        self.manager.current = screen


# ═══════════════════════════════════════════════════════════════════════════
#  APLIKASI UTAMA
# ═══════════════════════════════════════════════════════════════════════════

class SYAJAMURApp(App):
    def build(self):
        Window.clearcolor = C_BG

        sm = ScreenManager()
        sm.add_widget(SplashScreen(name="splash"))
        sm.add_widget(KodeAcakScreen(name="kode_acak"))
        sm.add_widget(HomeScreen(name="home"))
        sm.add_widget(PenjualanScreen(name="penjualan"))
        sm.add_widget(DashboardScreen(name="dashboard"))
        sm.add_widget(CurvaScreen(name="curva"))
        sm.current = "splash"
        return sm


if __name__ == "__main__":
    SYAJAMURApp().run()
