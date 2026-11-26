"""Loukmane Aissaoua Teleport - Android version (Kivy).

Talks to the desktop version: same discovery (UDP 50555) and same
transfer protocol (HTTP POST /upload on TCP 50556) from core.py.
"""
import os
import shutil
import threading

from kivy.app import App
from kivy.clock import Clock, mainthread
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.gridlayout import GridLayout
from kivy.utils import get_color_from_hex as hexc, platform

from core import APP_NAME, Teleport

ON_ANDROID = platform == "android"
if ON_ANDROID:
    from android import mActivity
    from jnius import autoclass
    from androidstorage4kivy import Chooser, SharedStorage

# ----------------------------------------------------------- night mode colors
BG, PANEL, FIELD = hexc("#14161c"), hexc("#1c1f27"), hexc("#222733")
BTN, FG, MUTED = hexc("#262b36"), hexc("#e8e8ec"), hexc("#9aa0ad")
GOLD, SELECT, DARK = hexc("#c9a227"), hexc("#2f3b57"), hexc("#14161c")

Window.clearcolor = BG
Window.softinput_mode = "below_target"


def asset(name):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", name)


def acquire_multicast_lock():
    """Android drops Wi-Fi broadcast packets unless an app holds this lock."""
    try:
        Context = autoclass("android.content.Context")
        wifi = mActivity.getApplicationContext().getSystemService(
            Context.WIFI_SERVICE)
        lock = wifi.createMulticastLock("teleport")
        lock.setReferenceCounted(False)
        lock.acquire()
        return lock
    except Exception:
        return None


class WhiteCard(BoxLayout):
    """White background behind the logo (the logo image is on white)."""
    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self._r = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, *a):
        self._r.pos, self._r.size = self.pos, self.size


def gold_button(text, **kw):
    return Button(text=text, background_normal="", background_color=GOLD,
                  color=DARK, bold=True, **kw)


def dark_button(text, **kw):
    return Button(text=text, background_normal="", background_color=BTN,
                  color=FG, **kw)


# ----------------------------------------------------------------- the app
class TeleportApp(App):
    title = APP_NAME

    def build(self):
        self.core = None
        self.lock = None
        self.pending_targets = []
        self.peer_buttons = {}
        self.root_box = BoxLayout(orientation="vertical")
        self.show_login()
        return self.root_box

    # ------------------------------------------------------------ login
    def show_login(self):
        r = self.root_box
        r.clear_widgets()
        r.padding = dp(24)
        r.spacing = dp(12)
        card = WhiteCard(size_hint_y=None, height=dp(170), padding=dp(8))
        card.add_widget(Image(source=asset("logo_login.png")))
        r.add_widget(card)
        r.add_widget(Label(text=APP_NAME, color=GOLD, bold=True, font_size="20sp",
                           size_hint_y=None, height=dp(40)))
        r.add_widget(Label(text="Share files on the same Wi-Fi", color=MUTED,
                           size_hint_y=None, height=dp(24)))
        self.name_in = TextInput(hint_text="Your name", multiline=False,
                                 size_hint_y=None, height=dp(46),
                                 background_color=FIELD, foreground_color=FG,
                                 hint_text_color=MUTED, cursor_color=GOLD,
                                 padding=[dp(12), dp(12)])
        r.add_widget(self.name_in)
        self.role_in = Spinner(text="Student", values=("Student", "Teacher"),
                               size_hint_y=None, height=dp(46),
                               background_normal="", background_color=FIELD,
                               color=FG)
        r.add_widget(self.role_in)
        b = gold_button("Start", size_hint_y=None, height=dp(50))
        b.bind(on_release=lambda *_: self.start_session())
        r.add_widget(b)
        r.add_widget(Label())  # spacer

    def start_session(self):
        name = self.name_in.text.strip()
        if not name:
            self.name_in.hint_text = "Please type your name!"
            return
        role = self.role_in.text
        if ON_ANDROID:
            self.lock = acquire_multicast_lock()
            save_dir = os.path.join(self.user_data_dir, "received")
            self.shared = SharedStorage()
            self.chooser = Chooser(self.chooser_callback)
            try:  # clean temp copies left from a previous run
                tmp = self.shared.get_cache_dir()
                if tmp and os.path.exists(tmp):
                    shutil.rmtree(tmp, ignore_errors=True)
            except Exception:
                pass
        else:
            save_dir = os.path.join(os.path.expanduser("~"), "Teleport Received")
        self.core = Teleport(name, role, save_dir, on_receive=self.on_receive)
        try:
            self.core.start()
        except OSError as e:
            self.name_in.text = ""
            self.name_in.hint_text = f"Network error: {e}"
            return
        self.role = role
        self.show_main()

    # ------------------------------------------------------------ main screen
    def show_main(self):
        r = self.root_box
        r.clear_widgets()
        r.padding = dp(12)
        r.spacing = dp(8)

        head = BoxLayout(size_hint_y=None, height=dp(72), spacing=dp(10))
        card = WhiteCard(size_hint_x=None, width=dp(72), padding=dp(4))
        card.add_widget(Image(source=asset("logo_small.png")))
        head.add_widget(card)
        txt = BoxLayout(orientation="vertical")
        txt.add_widget(Label(text=APP_NAME, color=GOLD, bold=True,
                             halign="left", valign="middle", font_size="16sp",
                             text_size=(dp(240), None)))
        self.addr = Label(text=f"Your address: {self.core.ip}", color=MUTED,
                          halign="left", valign="middle", font_size="12sp",
                          text_size=(dp(240), None))
        txt.add_widget(self.addr)
        head.add_widget(txt)
        r.add_widget(head)

        r.add_widget(Label(text="People on this Wi-Fi (tap to select)",
                           color=GOLD, size_hint_y=None, height=dp(24),
                           halign="left", text_size=(Window.width - dp(24), None)))
        sv = ScrollView()
        self.peer_list = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.peer_list.bind(minimum_height=self.peer_list.setter("height"))
        sv.add_widget(self.peer_list)
        r.add_widget(sv)

        b1 = gold_button("Send file(s) to selected", size_hint_y=None,
                         height=dp(48))
        b1.bind(on_release=lambda *_: self.send_selected())
        r.add_widget(b1)
        if self.role == "Teacher":
            b2 = dark_button("Send to ALL students", size_hint_y=None,
                             height=dp(48))
            b2.bind(on_release=lambda *_: self.send_all_students())
            r.add_widget(b2)

        self.bar = ProgressBar(max=100, size_hint_y=None, height=dp(10))
        r.add_widget(self.bar)

        self.log_label = Label(text="Ready.", color=FG, size_hint_y=None,
                               halign="left", valign="top",
                               text_size=(Window.width - dp(40), None))
        self.log_label.bind(texture_size=lambda w, s: setattr(w, "height", s[1]))
        lsv = ScrollView(size_hint_y=0.8)
        lsv.add_widget(self.log_label)
        self.log_scroll = lsv
        r.add_widget(lsv)

        Clock.schedule_interval(self.refresh_peers, 1.0)

    @mainthread
    def say(self, text):
        self.log_label.text += "\n" + text
        self.log_scroll.scroll_y = 0

    @mainthread
    def set_progress(self, pct):
        self.bar.value = pct

    def refresh_peers(self, dt):
        peers = {p["id"]: p for p in self.core.peers()}
        selected = {pid for pid, b in self.peer_buttons.items()
                    if b.state == "down"}
        self.peer_list.clear_widgets()
        self.peer_buttons = {}
        for pid, p in peers.items():
            b = ToggleButton(text=f"{p['name']}   ({p['role']})   {p['ip']}",
                             size_hint_y=None, height=dp(48),
                             background_normal="", background_down="",
                             background_color=SELECT if pid in selected else PANEL,
                             color=FG, state="down" if pid in selected else "normal")
            b.peer = p
            b.bind(state=lambda w, v: setattr(
                w, "background_color", SELECT if v == "down" else PANEL))
            self.peer_buttons[pid] = b
            self.peer_list.add_widget(b)
        self.addr.text = f"Your address: {self.core.ip}"

    # ------------------------------------------------------------ sending
    def send_selected(self):
        targets = [b.peer for b in self.peer_buttons.values()
                   if b.state == "down"]
        if not targets:
            self.say("Select at least one person first.")
            return
        self.pick_files(targets)

    def send_all_students(self):
        targets = [b.peer for b in self.peer_buttons.values()
                   if b.peer["role"] == "Student"]
        if not targets:
            self.say("No students found on the Wi-Fi yet.")
            return
        self.pick_files(targets)

    def pick_files(self, targets):
        self.pending_targets = targets
        if ON_ANDROID:
            self.chooser.choose_content("*/*")
        else:  # simple picker for testing on a PC
            fc = FileChooserListView(multiselect=True, path=os.path.expanduser("~"))
            box = BoxLayout(orientation="vertical")
            box.add_widget(fc)
            ok = gold_button("Send", size_hint_y=None, height=dp(44))
            box.add_widget(ok)
            pop = Popup(title="Choose file(s)", content=box, size_hint=(0.95, 0.9))

            def go(*_):
                pop.dismiss()
                if fc.selection:
                    self.start_worker(list(fc.selection))
            ok.bind(on_release=go)
            pop.open()

    def chooser_callback(self, uri_list):
        if uri_list:
            self.start_worker(list(uri_list))

    def start_worker(self, items):
        targets = list(self.pending_targets)
        threading.Thread(target=self.worker, args=(targets, items),
                         daemon=True).start()

    def worker(self, targets, items):
        paths = []
        for it in items:  # on Android 'it' is a content URI -> copy to a real file
            path = self.shared.copy_from_shared(it) if ON_ANDROID else it
            if path:
                paths.append(path)
        total = max(len(targets) * len(paths), 1)
        done = 0
        for peer in targets:
            for path in paths:
                fname = os.path.basename(path)
                self.say(f"Sending '{fname}' to {peer['name']}...")

                def prog(sent, size, base=done):
                    self.set_progress((base + sent / max(size, 1)) / total * 100)
                try:
                    self.core.send_file(peer, path, prog)
                    self.say(f"Sent '{fname}' to {peer['name']}")
                except Exception as e:
                    self.say(f"FAILED '{fname}' to {peer['name']}: {e}")
                done += 1
        self.set_progress(100)

    # ------------------------------------------------------------ receiving
    def on_receive(self, sender, filename, path):
        where = path
        if ON_ANDROID:
            try:
                shared = self.shared.copy_to_shared(path)  # -> Documents folder
                if shared:
                    os.remove(path)
                    where = "Documents/" + APP_NAME
            except Exception:
                pass
        self.say(f"Received '{filename}' from {sender}\n  saved in: {where}")

    def on_stop(self):
        if self.core:
            self.core.stop()
        if self.lock:
            try:
                self.lock.release()
            except Exception:
                pass


if __name__ == "__main__":
    TeleportApp().run()
