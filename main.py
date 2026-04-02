import os
import math
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.image import Image
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.widget import Widget
from kivy.core.audio import SoundLoader
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.metrics import dp
import platform


# ============================================================
#  GLOBAL DATA STORE
#  candidates = { "Name": {"votes": int, "logo": str|None} }
# ============================================================

candidates = {}


# ============================================================
#  BEEP SOUND HELPER
#  - On Windows PC: loads from local path C:\Users\vurib\...
#  - On Android/iOS (phone): generates beep via pyjnius + AudioTrack
#  - Fallback: uses any .wav/.mp3 in same folder as script
# ============================================================

def load_beep_sound():
    """
    Try multiple strategies to load/generate a beep sound.
    Returns a sound object with a .play() method, or None.
    """

    # ── Strategy 1: Windows PC local file ──
    PC_BEEP_PATH = r"C:\Users\vurib\OneDrive\Documents\beep.wav"
    if os.path.exists(PC_BEEP_PATH):
        sound = SoundLoader.load(PC_BEEP_PATH)
        if sound:
            print(f"[Beep] Loaded from PC path: {PC_BEEP_PATH}")
            return sound

    # ── Strategy 2: beep.wav next to this script ──
    script_dir = os.path.dirname(os.path.abspath(__file__))
    local_beep = os.path.join(script_dir, "beep.wav")
    if os.path.exists(local_beep):
        sound = SoundLoader.load(local_beep)
        if sound:
            print(f"[Beep] Loaded local beep.wav: {local_beep}")
            return sound

    # ── Strategy 3: Android — generate beep via ToneGenerator (pyjnius) ──
    if platform.system() == "Linux" and "ANDROID_ARGUMENT" in os.environ:
        try:
            from jnius import autoclass
            ToneGenerator   = autoclass("android.media.ToneGenerator")
            AudioManager    = autoclass("android.media.AudioManager")

            class AndroidBeep:
                def __init__(self):
                    self._tg = ToneGenerator(
                        AudioManager.STREAM_MUSIC, 80   # volume 0-100
                    )
                def play(self):
                    # TONE_PROP_BEEP = 24  (~440 Hz beep, 200 ms)
                    self._tg.startTone(24, 200)

            print("[Beep] Using Android ToneGenerator")
            return AndroidBeep()
        except Exception as e:
            print(f"[Beep] Android ToneGenerator failed: {e}")

    # ── Strategy 4: iOS — generate beep via AudioToolbox (pyobjus) ──
    if platform.system() == "Darwin" and "KIVY_BUILD" in os.environ:
        try:
            from pyobjus import autoclass
            import ctypes
            AudioToolbox = ctypes.cdll.LoadLibrary(
                "/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox"
            )

            class IOSBeep:
                def play(self):
                    # System sound ID 1057 = generic short beep
                    AudioToolbox.AudioServicesPlaySystemSound(1057)

            print("[Beep] Using iOS AudioToolbox")
            return IOSBeep()
        except Exception as e:
            print(f"[Beep] iOS AudioToolbox failed: {e}")

    # ── Strategy 5: Pure-Python generated WAV via numpy/wave (cross-platform) ──
    try:
        import wave, struct, tempfile
        try:
            import numpy as np
            has_numpy = True
        except ImportError:
            has_numpy = False

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_path = tmp.name
        tmp.close()

        sample_rate = 22050
        duration    = 0.18          # seconds
        freq        = 880.0         # Hz  (A5 — crisp click-beep)
        n_samples   = int(sample_rate * duration)

        with wave.open(tmp_path, 'w') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)          # 16-bit
            wf.setframerate(sample_rate)

            if has_numpy:
                t      = np.linspace(0, duration, n_samples, endpoint=False)
                tone   = np.sin(2 * math.pi * freq * t)
                # Short attack + decay envelope
                env    = np.ones(n_samples)
                attack = int(sample_rate * 0.01)
                decay  = int(sample_rate * 0.05)
                env[:attack]  = np.linspace(0, 1, attack)
                env[-decay:]  = np.linspace(1, 0, decay)
                samples = (tone * env * 32000).astype(np.int16)
                wf.writeframes(samples.tobytes())
            else:
                frames = bytearray()
                for i in range(n_samples):
                    t   = i / sample_rate
                    # simple fade-out
                    amp = 32000 * max(0.0, 1.0 - t / duration)
                    val = int(amp * math.sin(2 * math.pi * freq * t))
                    val = max(-32768, min(32767, val))
                    frames += struct.pack('<h', val)
                wf.writeframes(bytes(frames))

        sound = SoundLoader.load(tmp_path)
        if sound:
            print(f"[Beep] Generated synthetic beep WAV: {tmp_path}")
            return sound
    except Exception as e:
        print(f"[Beep] WAV generation failed: {e}")

    print("[Beep] All strategies failed — no beep sound loaded.")
    return None


# ============================================================
#  HELPER FUNCTIONS
# ============================================================

def make_button(text, bg_color, size_hint=(1, None), height=dp(52)):
    return Button(
        text=text,
        size_hint=size_hint,
        height=height,
        background_color=bg_color,
        background_normal='',
        font_size=dp(15),
        bold=True,
        color=(1, 1, 1, 1),
    )


def section_title(text, font_size=dp(20), color=(0.1, 0.4, 0.1, 1)):
    lbl = Label(
        text=text,
        font_size=font_size,
        bold=True,
        color=color,
        size_hint_y=None,
        height=dp(52),
        halign='center',
        valign='middle',
    )
    lbl.bind(size=lbl.setter('text_size'))
    return lbl


# ============================================================
#  SCREEN: HOME
# ============================================================

class HomeScreen(BoxLayout):

    def __init__(self, app, **kwargs):
        super().__init__(orientation='vertical', padding=dp(20),
                         spacing=dp(12), **kwargs)
        self.app = app
        self._build()

    def _build(self):
        self.clear_widgets()

        # ── MAIN HEADING: JGS CBSE (purple) ──
        jgs_label = Label(
            text="JGS CBSE",
            font_size=dp(26),
            bold=True,
            color=(0.50, 0.0, 0.75, 1),   # purple
            size_hint_y=None,
            height=dp(50),
            halign='center',
            valign='middle',
        )
        jgs_label.bind(size=jgs_label.setter('text_size'))
        self.add_widget(jgs_label)

        # ── SUB-HEADING: SCHOOL COUNCIL ──
        council_label = Label(
            text="SCHOOL COUNCIL",
            font_size=dp(18),
            bold=True,
            color=(0.20, 0.20, 0.20, 1),
            size_hint_y=None,
            height=dp(34),
            halign='center',
            valign='middle',
        )
        council_label.bind(size=council_label.setter('text_size'))
        self.add_widget(council_label)

        # ── EXISTING HEADING: ELECTION VOTING MACHINE ──
        self.add_widget(section_title(
            "🗳️  ELECTION VOTING MACHINE",
            font_size=dp(22),
            color=(0.05, 0.45, 0.05, 1),
        ))
        self.add_widget(Label(
            text="Transparent  ·  Fair  ·  Digital",
            font_size=dp(13),
            color=(0.45, 0.45, 0.45, 1),
            size_hint_y=None, height=dp(26),
            halign='center',
        ))

        specs = [
            ("➕  Add Candidate",    (0.20, 0.55, 0.20, 1), self.app.show_add_candidate),
            ("🗳️  Cast Vote",        (0.10, 0.45, 0.75, 1), self.app.show_vote),
            ("📋  Show Results",     (0.10, 0.60, 0.30, 1), self.app.show_results),
            ("📊  Vote Charts",       (0.55, 0.20, 0.70, 1), self.app.show_graph),
            ("🧹  Clear All Votes",  (0.80, 0.45, 0.05, 1), self.app.confirm_clear),
            ("❌  Exit",             (0.75, 0.15, 0.15, 1), self.app.stop),
        ]
        for label, color, callback in specs:
            btn = make_button(label, color)
            btn.bind(on_press=lambda x, cb=callback: cb())
            self.add_widget(btn)

        n = len(candidates)
        self.add_widget(Label(
            text=f"{n} candidate{'s' if n != 1 else ''} registered",
            font_size=dp(13),
            color=(0.5, 0.5, 0.5, 1),
            size_hint_y=None, height=dp(30),
        ))


# ============================================================
#  SCREEN: ADD CANDIDATE
# ============================================================

class AddCandidateScreen(BoxLayout):

    def __init__(self, app, **kwargs):
        super().__init__(orientation='vertical', padding=dp(20),
                         spacing=dp(12), **kwargs)
        self.app = app
        self.logo_path = None
        self._build()

    def _build(self):
        self.add_widget(section_title("➕  Add Candidate"))

        self.add_widget(Label(
            text="Candidate Name:",
            size_hint_y=None, height=dp(30),
            halign='left', color=(0.2, 0.2, 0.2, 1),
        ))
        self.name_input = TextInput(
            hint_text="Enter full name",
            size_hint_y=None, height=dp(48),
            font_size=dp(16),
            multiline=False,
        )
        self.add_widget(self.name_input)

        logo_row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        self.logo_label = Label(
            text="No logo selected",
            color=(0.5, 0.5, 0.5, 1),
            font_size=dp(13),
        )
        pick_btn = Button(
            text="📁 Pick Logo",
            size_hint=(None, None),
            size=(dp(130), dp(48)),
            background_color=(0.3, 0.5, 0.8, 1),
            background_normal='',
            bold=True,
            color=(1, 1, 1, 1),
        )
        pick_btn.bind(on_press=self._open_logo_picker)
        logo_row.add_widget(self.logo_label)
        logo_row.add_widget(pick_btn)
        self.add_widget(logo_row)

        self.logo_preview = Image(
            source='',
            size_hint_y=None, height=dp(110),
            allow_stretch=True, keep_ratio=True,
        )
        self.add_widget(self.logo_preview)

        btn_row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        save_btn = make_button("✅ Save Candidate", (0.15, 0.60, 0.15, 1))
        save_btn.bind(on_press=self._save)
        back_btn = make_button("🔙 Back", (0.45, 0.45, 0.45, 1))
        back_btn.bind(on_press=lambda x: self.app.show_home())
        btn_row.add_widget(save_btn)
        btn_row.add_widget(back_btn)
        self.add_widget(btn_row)

        self.msg_label = Label(
            text='', font_size=dp(14),
            color=(0.8, 0.1, 0.1, 1),
            size_hint_y=None, height=dp(32),
        )
        self.add_widget(self.msg_label)

    def _open_logo_picker(self, *args):
        content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(10))
        fc = FileChooserIconView(
            filters=['*.png', '*.jpg', '*.jpeg'],
            path=os.path.expanduser('~'),
        )
        content.add_widget(fc)

        btn_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        select_btn = Button(text="Select",
                            background_color=(0.2, 0.6, 0.2, 1),
                            background_normal='')
        cancel_btn = Button(text="Cancel",
                            background_color=(0.6, 0.2, 0.2, 1),
                            background_normal='')
        btn_row.add_widget(select_btn)
        btn_row.add_widget(cancel_btn)
        content.add_widget(btn_row)

        popup = Popup(title="Select Logo Image",
                      content=content,
                      size_hint=(0.95, 0.85))

        def on_select(*a):
            if fc.selection:
                path = fc.selection[0]
                self.logo_path = path
                self.logo_label.text = os.path.basename(path)
                self.logo_preview.source = path
                self.logo_preview.reload()
            popup.dismiss()

        select_btn.bind(on_press=on_select)
        cancel_btn.bind(on_press=lambda x: popup.dismiss())
        popup.open()

    def _save(self, *args):
        name = self.name_input.text.strip()
        if not name:
            self.msg_label.color = (0.8, 0.1, 0.1, 1)
            self.msg_label.text = "⚠️  Please enter a candidate name."
            return
        if name in candidates:
            self.msg_label.color = (0.8, 0.1, 0.1, 1)
            self.msg_label.text = f"⚠️  '{name}' is already registered."
            return
        candidates[name] = {"votes": 0, "logo": self.logo_path}
        self.msg_label.color = (0.1, 0.6, 0.1, 1)
        self.msg_label.text = f"✅  '{name}' added! Add another or go back."
        self.name_input.text = ''
        self.logo_path = None
        self.logo_label.text = "No logo selected"
        self.logo_preview.source = ''


# ============================================================
#  SCREEN: CAST VOTE
# ============================================================

class VoteScreen(BoxLayout):

    def __init__(self, app, **kwargs):
        super().__init__(orientation='vertical', padding=dp(16),
                         spacing=dp(10), **kwargs)
        self.app = app
        self._build()

    def _build(self):
        self.add_widget(section_title("🗳️  Cast Your Vote"))

        if not candidates:
            self.add_widget(Label(
                text="No candidates registered yet.\nGo back and add candidates first.",
                halign='center', font_size=dp(15),
                color=(0.6, 0.1, 0.1, 1),
            ))
        else:
            scroll = ScrollView(size_hint=(1, 1))
            grid = GridLayout(cols=1, spacing=dp(10), padding=dp(6),
                              size_hint_y=None)
            grid.bind(minimum_height=grid.setter('height'))

            for name, data in candidates.items():
                row = BoxLayout(size_hint_y=None, height=dp(80), spacing=dp(10))

                logo_src = data["logo"] or ''
                logo_widget = Image(
                    source=logo_src,
                    size_hint=(None, 1),
                    width=dp(70),
                    allow_stretch=True,
                    keep_ratio=True,
                )
                btn = Button(
                    text=f"  🗳  Vote for  {name}",
                    background_color=(0.15, 0.50, 0.80, 1),
                    background_normal='',
                    font_size=dp(16),
                    bold=True,
                    halign='left',
                )
                btn.bind(on_press=lambda x, n=name: self._cast_vote(n))
                row.add_widget(logo_widget)
                row.add_widget(btn)
                grid.add_widget(row)

            scroll.add_widget(grid)
            self.add_widget(scroll)

        self.feedback = Label(
            text='', font_size=dp(15),
            color=(0.1, 0.6, 0.1, 1),
            size_hint_y=None, height=dp(36),
        )
        self.add_widget(self.feedback)

        back_btn = make_button("🔙 Back to Menu", (0.45, 0.45, 0.45, 1))
        back_btn.bind(on_press=lambda x: self.app.show_home())
        self.add_widget(back_btn)

    def _cast_vote(self, name):
        candidates[name]["votes"] += 1
        self.feedback.text = f"✅  Vote cast for  {name}!"

        # ── Play beep sound ──
        if self.app.sound:
            try:
                self.app.sound.stop()   # reset if already playing
                self.app.sound.play()
            except Exception as e:
                print(f"[Beep] Play error: {e}")

        Clock.schedule_once(lambda dt: setattr(self.feedback, 'text', ''), 1.5)


# ============================================================
#  SCREEN: RESULTS TABLE
# ============================================================

class ResultsScreen(BoxLayout):

    def __init__(self, app, **kwargs):
        super().__init__(orientation='vertical', padding=dp(16),
                         spacing=dp(8), **kwargs)
        self.app = app
        self._build()

    def _build(self):
        self.add_widget(section_title("📋  Election Results"))

        if not candidates:
            self.add_widget(Label(
                text="No candidates registered yet.",
                font_size=dp(15), color=(0.6, 0.1, 0.1, 1),
            ))
        else:
            total = sum(d["votes"] for d in candidates.values())
            max_v = max(d["votes"] for d in candidates.values())
            winners = {n for n, d in candidates.items() if d["votes"] == max_v}

            scroll = ScrollView(size_hint=(1, 1))
            grid = GridLayout(cols=3, spacing=dp(4), padding=dp(4),
                              size_hint_y=None)
            grid.bind(minimum_height=grid.setter('height'))

            for hdr in ("Candidate", "Votes", "Share"):
                grid.add_widget(Label(
                    text=hdr, bold=True, font_size=dp(15),
                    color=(0.1, 0.3, 0.1, 1),
                    size_hint_y=None, height=dp(36),
                ))

            for name, data in sorted(candidates.items(),
                                     key=lambda x: x[1]["votes"], reverse=True):
                v = data["votes"]
                pct = (v / total * 100) if total > 0 else 0.0
                is_winner = name in winners and max_v > 0
                clr = (0.05, 0.55, 0.05, 1) if is_winner else (0.2, 0.2, 0.2, 1)
                prefix = "🏆 " if is_winner else "    "

                for txt in (f"{prefix}{name}", str(v), f"{pct:.1f}%"):
                    grid.add_widget(Label(
                        text=txt, font_size=dp(14),
                        color=clr, bold=is_winner,
                        size_hint_y=None, height=dp(40),
                    ))

            scroll.add_widget(grid)
            self.add_widget(scroll)

            self.add_widget(Label(
                text=f"Total votes cast:  {total}",
                font_size=dp(14), color=(0.35, 0.35, 0.35, 1),
                size_hint_y=None, height=dp(32),
            ))

        back_btn = make_button("🔙 Back to Menu", (0.45, 0.45, 0.45, 1))
        back_btn.bind(on_press=lambda x: self.app.show_home())
        self.add_widget(back_btn)


# ============================================================
#  PIE CHART WIDGET
# ============================================================

SLICE_COLORS = [
    (0.22, 0.60, 0.87, 1),
    (0.96, 0.49, 0.20, 1),
    (0.30, 0.75, 0.40, 1),
    (0.86, 0.27, 0.27, 1),
    (0.62, 0.40, 0.78, 1),
    (0.95, 0.80, 0.15, 1),
    (0.20, 0.73, 0.73, 1),
    (0.95, 0.55, 0.68, 1),
    (0.55, 0.35, 0.20, 1),
    (0.50, 0.50, 0.50, 1),
]


class PieChartWidget(Widget):

    MARGIN   = dp(6)
    LBL_PAD  = dp(3)

    def __init__(self, data, **kwargs):
        super().__init__(**kwargs)
        self._data      = data
        self._drawn     = []
        self._anim_idx  = 0
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_interval(self._reveal_next, 0.5)

    def _reveal_next(self, dt):
        if self._anim_idx < len(self._data):
            self._drawn.append(self._data[self._anim_idx])
            self._anim_idx += 1
            self._redraw()
        else:
            return False

    def _make_label_texture(self, text, font_size=dp(11)):
        lbl = Label(
            text=text,
            font_size=font_size,
            halign='center', valign='middle',
            color=(0.08, 0.08, 0.08, 1),
        )
        lbl.texture_update()
        return lbl.texture, lbl.texture_size

    def _clamp_rect(self, lx, ly, tw, th):
        half_w = tw / 2 + self.MARGIN
        half_h = th / 2 + self.MARGIN
        lx = max(self.x + half_w, min(self.x + self.width  - half_w, lx))
        ly = max(self.y + half_h, min(self.y + self.height - half_h, ly))
        return lx, ly

    def _draw_label(self, lx, ly, tex, tw, th, bg_alpha=0.88):
        p = self.LBL_PAD
        with self.canvas:
            Color(1, 1, 1, bg_alpha)
            Rectangle(pos=(lx - tw/2 - p, ly - th/2 - p),
                      size=(tw + p*2, th + p*2))
            Color(0.08, 0.08, 0.08, 1)
            Rectangle(texture=tex,
                      pos=(lx - tw/2, ly - th/2),
                      size=(tw, th))

    def _redraw(self, *args):
        self.canvas.clear()

        with self.canvas:
            Color(0.96, 0.96, 0.96, 1)
            Rectangle(pos=self.pos, size=self.size)

        if not self._drawn:
            return

        total = sum(v for _, v, _ in self._drawn)

        short = min(self.width, self.height)
        label_band = short * 0.28
        radius     = (short / 2) - label_band
        radius     = max(radius, dp(40))

        cx = self.x + self.width  / 2
        cy = self.y + self.height / 2

        if total == 0:
            with self.canvas:
                Color(0.78, 0.78, 0.78, 1)
                Ellipse(pos=(cx - radius, cy - radius),
                        size=(radius*2, radius*2))
            tex, (tw, th) = self._make_label_texture("No votes yet")
            self._draw_label(cx, cy, tex, tw, th)
            return

        start_angle = 90.0

        for name, votes, color in self._drawn:
            sweep = (votes / total) * 360.0
            if sweep < 0.3:
                start_angle -= sweep
                continue

            mid_deg   = start_angle - sweep / 2
            mid_rad   = math.radians(mid_deg)
            pct       = votes / total * 100
            lbl_text  = f"{name}\n{votes}v  {pct:.1f}%"

            with self.canvas:
                Color(*color)
                Ellipse(pos=(cx - radius, cy - radius),
                        size=(radius*2, radius*2),
                        angle_start=start_angle - sweep,
                        angle_end=start_angle)

            tex, (tw, th) = self._make_label_texture(lbl_text)

            if sweep >= 54:
                ir = radius * 0.62
                lx = cx + ir * math.cos(mid_rad)
                ly = cy + ir * math.sin(mid_rad)
                lx, ly = self._clamp_rect(lx, ly, tw, th)
                p = self.LBL_PAD
                with self.canvas:
                    Color(color[0]*0.6, color[1]*0.6, color[2]*0.6, 0.75)
                    Rectangle(pos=(lx - tw/2 - p, ly - th/2 - p),
                              size=(tw + p*2, th + p*2))
                    Color(1, 1, 1, 1)
                    Rectangle(texture=tex,
                              pos=(lx - tw/2, ly - th/2),
                              size=(tw, th))
            else:
                tip_r  = radius * 1.04
                line_r = radius + label_band * 0.55

                tx = cx + tip_r  * math.cos(mid_rad)
                ty = cy + tip_r  * math.sin(mid_rad)
                lx = cx + line_r * math.cos(mid_rad)
                ly = cy + line_r * math.sin(mid_rad)
                lx, ly = self._clamp_rect(lx, ly, tw, th)

                with self.canvas:
                    Color(0.3, 0.3, 0.3, 1)
                    Line(points=[tx, ty, lx, ly], width=1.2)

                self._draw_label(lx, ly, tex, tw, th)

            start_angle -= sweep

        hole_r = radius * 0.30
        with self.canvas:
            Color(0.96, 0.96, 0.96, 1)
            Ellipse(pos=(cx - hole_r, cy - hole_r),
                    size=(hole_r*2, hole_r*2))


# ============================================================
#  COLOUR SWATCH HELPER
# ============================================================

class ColorSwatch(Widget):

    def __init__(self, color, size_px=dp(16), **kwargs):
        super().__init__(size_hint=(None, None),
                         size=(size_px, size_px), **kwargs)
        self._color = color
        self.bind(pos=self._paint, size=self._paint)

    def _paint(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*self._color)
            Rectangle(pos=self.pos, size=self.size)


# ============================================================
#  BAR CHART WIDGET
# ============================================================

class BarChartWidget(Widget):

    BAR_H    = dp(36)
    BAR_GAP  = dp(14)
    LEFT_PAD = dp(10)
    RIGHT_PAD= dp(10)

    def __init__(self, data, **kwargs):
        super().__init__(**kwargs)
        self._data      = data
        self._progress  = [0.0] * len(data)
        self.bind(pos=self._redraw, size=self._redraw)
        for i in range(len(data)):
            Clock.schedule_once(lambda dt, idx=i: self._start_bar(idx),
                                i * 0.25)

    def _start_bar(self, idx):
        Clock.schedule_interval(
            lambda dt: self._grow_bar(idx, dt), 1 / 30
        )

    def _grow_bar(self, idx, dt):
        self._progress[idx] = min(1.0, self._progress[idx] + dt / 0.5)
        self._redraw()
        if self._progress[idx] >= 1.0:
            return False

    def _redraw(self, *_):
        self.canvas.clear()

        with self.canvas:
            Color(0.96, 0.96, 0.96, 1)
            Rectangle(pos=self.pos, size=self.size)

        if not self._data:
            return

        total   = sum(v for _, v, _ in self._data)
        max_v   = max(v for _, v, _ in self._data) or 1
        n       = len(self._data)

        draw_w  = self.width  - self.LEFT_PAD - self.RIGHT_PAD
        draw_h  = self.height

        stack_h = n * self.BAR_H + (n - 1) * self.BAR_GAP
        top_y   = self.y + (draw_h + stack_h) / 2

        for i, (name, votes, color) in enumerate(self._data):
            bar_y  = top_y - i * (self.BAR_H + self.BAR_GAP) - self.BAR_H
            max_bar_w = draw_w * 0.62
            bar_w  = max_bar_w * (votes / max_v) * self._progress[i]
            bar_x  = self.x + self.LEFT_PAD

            with self.canvas:
                Color(*color)
                Rectangle(pos=(bar_x, bar_y), size=(max(bar_w, 0), self.BAR_H))

            with self.canvas:
                Color(0, 0, 0, 0.12)
                Line(rectangle=(bar_x, bar_y,
                                max(bar_w, 1), self.BAR_H), width=1)

            name_tex, (nw, nh) = self._lbl_texture(
                name, dp(12), color=(0.15, 0.15, 0.15, 1)
            )
            name_x = bar_x - nw - dp(4)
            name_x = max(self.x + dp(2), name_x)
            name_cy = bar_y + self.BAR_H / 2
            with self.canvas:
                Color(1, 1, 1, 1)
                Rectangle(texture=name_tex,
                          pos=(name_x, name_cy - nh / 2),
                          size=(nw, nh))

            if self._progress[i] >= 1.0:
                pct = (votes / total * 100) if total > 0 else 0.0
                val_text = f" {votes}v  {pct:.1f}%"
                val_tex, (vw, vh) = self._lbl_texture(
                    val_text, dp(12), color=(0.2, 0.2, 0.2, 1)
                )
                val_x = bar_x + bar_w + dp(4)
                val_x = min(val_x, self.x + self.width - vw - dp(2))
                with self.canvas:
                    Color(0.96, 0.96, 0.96, 0.9)
                    Rectangle(pos=(val_x, name_cy - vh / 2), size=(vw, vh))
                    Color(0.2, 0.2, 0.2, 1)
                    Rectangle(texture=val_tex,
                              pos=(val_x, name_cy - vh / 2),
                              size=(vw, vh))

        with self.canvas:
            Color(0.55, 0.55, 0.55, 1)
            Line(points=[self.x + self.LEFT_PAD,
                         self.y + dp(4),
                         self.x + self.LEFT_PAD,
                         self.y + self.height - dp(4)],
                 width=1.2)

    @staticmethod
    def _lbl_texture(text, font_size, color=(0.1, 0.1, 0.1, 1)):
        lbl = Label(text=text, font_size=font_size,
                    color=color, halign='left', valign='middle')
        lbl.texture_update()
        return lbl.texture, lbl.texture_size


# ============================================================
#  SHARED LEGEND BUILDER
# ============================================================

def build_legend(candidates_sorted, color_map, total):
    leg_height = min(dp(28) * len(candidates_sorted) + dp(12), dp(120))
    scroll = ScrollView(size_hint=(1, None), height=leg_height)
    grid = GridLayout(cols=1, spacing=dp(2), padding=(dp(12), dp(4)),
                      size_hint_y=None)
    grid.bind(minimum_height=grid.setter('height'))

    for name, info in candidates_sorted:
        v   = info["votes"]
        pct = (v / total * 100) if total > 0 else 0.0
        row = BoxLayout(orientation='horizontal',
                        size_hint_y=None, height=dp(26), spacing=dp(8))
        row.add_widget(ColorSwatch(color_map[name], size_px=dp(16)))
        row.add_widget(Label(
            text=f"  {name}  —  {v} vote{'s' if v != 1 else ''}  ({pct:.1f}%)",
            font_size=dp(13), color=(0.15, 0.15, 0.15, 1),
            halign='left', valign='middle', size_hint_x=1,
        ))
        grid.add_widget(row)

    scroll.add_widget(grid)
    return scroll


# ============================================================
#  SCREEN: GRAPHS
# ============================================================

class GraphScreen(BoxLayout):

    def __init__(self, app, **kwargs):
        super().__init__(orientation='vertical', padding=dp(10),
                         spacing=dp(6), **kwargs)
        self.app  = app
        self._mode = 'pie'

        with self.canvas.before:
            Color(0.97, 0.97, 0.97, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_bg, size=self._update_bg)

        self._build()

    def _update_bg(self, *_):
        self._bg.pos  = self.pos
        self._bg.size = self.size

    def _build(self):
        self.clear_widgets()

        title_text = ("🥧  Pie Chart" if self._mode == 'pie'
                      else "📊  Bar Chart")
        self.add_widget(section_title(title_text, color=(0.10, 0.35, 0.10, 1)))

        btn_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        toggle_label = ("Switch to Bar Chart 📊"
                        if self._mode == 'pie' else "Switch to Pie Chart 🥧")
        toggle_btn = make_button(toggle_label, (0.25, 0.45, 0.70, 1),
                                 size_hint=(1, None), height=dp(46))
        toggle_btn.bind(on_press=self._toggle)
        back_btn = make_button("🔙 Menu", (0.35, 0.35, 0.35, 1),
                               size_hint=(None, None), height=dp(46))
        back_btn.width = dp(110)
        back_btn.size_hint_x = None
        back_btn.bind(on_press=lambda x: self.app.show_home())
        btn_row.add_widget(toggle_btn)
        btn_row.add_widget(back_btn)
        self.add_widget(btn_row)

        if not candidates:
            self.add_widget(Label(
                text="No candidates registered yet.",
                font_size=dp(15), color=(0.6, 0.1, 0.1, 1),
            ))
            return

        total = sum(d["votes"] for d in candidates.values())

        data = [
            (name, info["votes"], SLICE_COLORS[i % len(SLICE_COLORS)])
            for i, (name, info) in enumerate(candidates.items())
        ]
        color_map = {name: clr for name, _, clr in data}

        if self._mode == 'pie':
            chart = PieChartWidget(data=data, size_hint=(1, 1))
        else:
            chart = BarChartWidget(data=data, size_hint=(1, 1))
        self.add_widget(chart)

        sorted_cands = sorted(candidates.items(),
                               key=lambda x: x[1]["votes"], reverse=True)
        self.add_widget(build_legend(sorted_cands, color_map, total))

        self.add_widget(Label(
            text=f"Total votes cast:  {total}",
            font_size=dp(13), color=(0.4, 0.4, 0.4, 1),
            size_hint_y=None, height=dp(24), halign='center',
        ))

    def _toggle(self, *_):
        self._mode = 'bar' if self._mode == 'pie' else 'pie'
        self._build()


# ============================================================
#  MAIN APP CLASS
# ============================================================

class EVMApp(App):

    def build(self):
        self.title = "Election Voting Machine"

        # ── Load beep sound (cross-platform) ──
        self.sound = load_beep_sound()

        self.root_layout = BoxLayout()
        self.show_home()
        return self.root_layout

    def _set_screen(self, screen):
        self.root_layout.clear_widgets()
        self.root_layout.add_widget(screen)

    def show_home(self):
        self._set_screen(HomeScreen(app=self))

    def show_add_candidate(self):
        self._set_screen(AddCandidateScreen(app=self))

    def show_vote(self):
        self._set_screen(VoteScreen(app=self))

    def show_results(self):
        self._set_screen(ResultsScreen(app=self))

    def show_graph(self):
        self._set_screen(GraphScreen(app=self))

    def confirm_clear(self):
        content = BoxLayout(orientation='vertical',
                            padding=dp(16), spacing=dp(12))
        content.add_widget(Label(
            text="Clear ALL votes?\nThis cannot be undone.",
            halign='center', font_size=dp(15),
        ))
        btn_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        yes = Button(text="Yes, Clear",
                     background_color=(0.8, 0.2, 0.2, 1),
                     background_normal='')
        no  = Button(text="Cancel",
                     background_color=(0.3, 0.6, 0.3, 1),
                     background_normal='')
        btn_row.add_widget(yes)
        btn_row.add_widget(no)
        content.add_widget(btn_row)

        popup = Popup(title="Confirm Clear", content=content,
                      size_hint=(0.8, 0.38))

        def do_clear(*a):
            for k in candidates:
                candidates[k]["votes"] = 0
            popup.dismiss()
            self.show_home()

        yes.bind(on_press=do_clear)
        no.bind(on_press=lambda x: popup.dismiss())
        popup.open()


# ── Entry point ───────────────────────────────────────────

if __name__ == '__main__':
    EVMApp().run()