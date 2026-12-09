# MONOEATER UPLOADER - quick-swap firmware for the M-VAVE FM-1.
# Pick a .fwsc from a folder and flash it over USB-MIDI, using fm1-base's fm1_install.py.
#
#   Keys: Up/Down or 1-9 select, Enter flash (press twice), Esc cancel arm,
#         F5 rescan + check device, Ctrl+O folder, Ctrl+T always on top.
#   pyw uploader.pyw            run
#   pyw uploader.pyw --demo     fake FM-1, to try the app without the synth
#   Monoeater-Uploader.exe      the packaged build (PyInstaller, see .github/workflows/build.yml)
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog

FROZEN = getattr(sys, "frozen", False)          # running as the packaged .exe
# settings and the firmwares folder live next to the .exe (or the script), never in the .exe's temp folder
HERE = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
BUNDLE = getattr(sys, "_MEIPASS", HERE)         # files packed into the .exe (the icon)
sys.path.insert(0, HERE)
import fm1_install as fi  # noqa: E402

CONFIG = os.path.join(HERE, "uploader.json")
DEMO = "--demo" in sys.argv

C = {"bg": "#101113", "panel": "#17181b", "row": "#17181b", "hover": "#1e2024", "sel": "#24262b",
     "line": "#2a2c31", "text": "#e9e6e1", "dim": "#8a8780", "faint": "#55534f",
     "accent": "#ff5a2e", "accent_dim": "#5a2a1d", "ok": "#7ddc8a", "warn": "#ffc24a", "err": "#ff4d5e"}
UI = "Segoe UI" if os.name == "nt" else "DejaVu Sans"
MONO = "Cascadia Mono" if os.name == "nt" else "DejaVu Sans Mono"


def os_tweaks():
    """crisp text on high-DPI screens; low CPU priority so audio apps keep theirs"""
    if os.name != "nt":
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    try:
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)   # BELOW_NORMAL
    except Exception:
        pass


def load_cfg():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except Exception:
        return {}


def save_cfg(cfg):
    try:
        with open(CONFIG, "w") as f:
            json.dump(cfg, f, indent=1)
    except Exception:
        pass


def scan(folder):
    out = []
    try:
        names = sorted(os.listdir(folder), key=lambda n: os.path.splitext(n)[0].lower())
    except OSError:
        return out
    for n in names:
        if not n.lower().endswith(".fwsc"):
            continue
        p = os.path.join(folder, n)
        try:
            st = os.stat(p)
            with open(p, "rb") as f:
                ident = fi.product_of(f.read(fi.BLOCKS * fi.BLK))
        except Exception:
            ident = "?"
        out.append({"path": p, "name": n[:-5], "ident": ident, "size": st.st_size, "mtime": st.st_mtime})
    return out


# ------------------------------------------------------------------ worker ---

class FakeUpdater:
    """--demo: walks through the same steps without a synth"""
    def find(self):
        time.sleep(0.4)
        return "FM-1_6700"

    def install(self, step, product):
        step("start", "FM-1_6700")
        for k in range(1, 40):
            step("check", k); time.sleep(0.03)
        step("loader"); time.sleep(1.2)
        for p in range(0, 101, 2):
            step("write", p); time.sleep(0.08)
        step("reboot"); time.sleep(1.5)
        step("done", product)
        return product


def worker_check(q):
    try:
        if DEMO:
            q.put(("device", FakeUpdater().find(), False)); return
        up = fi.Updater(fi.MidoBackend())
        dev = up.find()
        if not dev:
            q.put(("device", None, False)); return
        dev.link.close()
        q.put(("device", dev.id.text, dev.id.loader))
    except Exception as e:
        q.put(("device_err", str(e)))


def worker_flash(q, path):
    step = lambda k, a=None: q.put(("step", k, a))
    t0 = time.monotonic()
    try:
        if DEMO:
            product = fi.product_of(open(path, "rb").read())
            FakeUpdater().install(step, product)
        else:
            product, image, digest = fi.load_package(path, True)
            up = fi.Updater(fi.MidoBackend())
            dev = up.find()
            if not dev:
                raise fi.not_found(up)
            step("found", dev.id.text)
            up.install(dev, image, product, step, digest)
        q.put(("flashed", path, product, time.monotonic() - t0))
    except fi.InstallError as e:
        q.put(("failed", str(e)))
    except ImportError:
        q.put(("failed", "needs mido and python-rtmidi:  py -m pip install mido python-rtmidi"))
    except Exception as e:
        q.put(("failed", f"{type(e).__name__}: {e}"))


# --------------------------------------------------------------------- UI ---

class Row(tk.Frame):
    def __init__(self, app, i, fw):
        super().__init__(app.list, bg=C["row"], cursor="hand2")
        self.app, self.i, self.fw = app, i, fw
        self.bar = tk.Frame(self, bg=C["row"], width=3)
        self.bar.pack(side="left", fill="y")
        key = str(i + 1) if i < 9 else ""
        self.key = tk.Label(self, text=key, width=2, font=(MONO, 10), bg=C["row"], fg=C["faint"])
        self.key.pack(side="left", padx=(10, 6))
        self.up = tk.Label(self, text="UPLOAD", width=9, font=(UI, 9, "bold"), bg=C["accent_dim"], fg=C["text"],
                           pady=6, cursor="hand2")
        self.up.pack(side="right", padx=(0, 12))
        self.up.bind("<Button-1>", lambda e: app.row_upload(self.i))
        self.up.bind("<Enter>", lambda e: self.paint_up(hover=True))
        self.up.bind("<Leave>", lambda e: self.paint_up())
        self.tag = tk.Label(self, text="", font=(UI, 8, "bold"), bg=C["row"], fg=C["ok"])
        self.tag.pack(side="right", padx=10)
        body = tk.Frame(self, bg=C["row"])
        body.pack(side="left", fill="x", expand=True, pady=7)
        self.name = tk.Label(body, text=fw["name"], font=(UI, 12, "bold"), bg=C["row"], fg=C["text"], anchor="w")
        self.name.pack(fill="x")
        when = time.strftime("%d %b", time.localtime(fw["mtime"]))
        self.meta = tk.Label(body, text=f"{fw['ident']}  ·  {fw['size'] // 1024} KB  ·  {when}",
                             font=(MONO, 8), bg=C["row"], fg=C["dim"], anchor="w")
        self.meta.pack(fill="x")
        self.parts = [self, self.key, body, self.name, self.meta, self.tag]
        for w in self.parts:
            w.bind("<Button-1>", lambda e: app.select(self.i))
            w.bind("<Enter>", lambda e: self.paint(hover=True))
            w.bind("<Leave>", lambda e: self.paint())

    def paint(self, hover=False):
        sel = self.app.sel == self.i
        bg = C["sel"] if sel else C["hover"] if hover else C["row"]
        for w in self.parts:
            w.configure(bg=bg)
        self.bar.configure(bg=C["accent"] if sel else bg)
        self.key.configure(fg=C["accent"] if sel else C["faint"])
        on = self.app.cfg.get("last") == self.fw["path"]
        self.tag.configure(text="ON FM-1" if on else "")
        self.paint_up()

    def paint_up(self, hover=False):
        a, me = self.app, self.app.sel == self.i
        if a.busy:
            self.up.configure(text="…" if me else "UPLOAD", bg=C["sel"] if me else C["panel"],
                              fg=C["accent"] if me else C["faint"], cursor="arrow")
        elif a.armed and me:
            self.up.configure(text="CONFIRM", bg=C["accent"], fg="#140804", cursor="hand2")
        else:
            self.up.configure(text="UPLOAD", bg="#7a3420" if hover else C["accent_dim"], fg=C["text"], cursor="hand2")


class App:
    def __init__(self, root):
        self.root, self.q = root, queue.Queue()
        self.cfg = load_cfg()
        self.folder = self.cfg.get("folder") or os.path.join(HERE, "firmwares")
        os.makedirs(self.folder, exist_ok=True) if self.folder.startswith(HERE) else None
        self.fws, self.rows, self.sel = [], [], 0
        self.busy = self.armed = False
        self.arm_job = None
        self.folder_mtime = None
        self.t_start = 0

        root.title("Monoeater Uploader" + ("  [demo]" if DEMO else ""))
        try:
            root.iconbitmap(os.path.join(BUNDLE, "assets", "icon.ico"))
        except Exception:
            pass
        root.configure(bg=C["bg"])
        root.geometry(self.cfg.get("geom", "440x600"))
        root.update_idletasks()
        root.minsize(360, 380)
        root.attributes("-topmost", bool(self.cfg.get("top")))
        self.build()
        self.rescan(force=True)
        self.check_device()
        root.bind("<Up>", lambda e: self.select(self.sel - 1))
        root.bind("<Down>", lambda e: self.select(self.sel + 1))
        root.bind("<Return>", lambda e: self.press_flash())
        root.bind("<KP_Enter>", lambda e: self.press_flash())
        root.bind("<Escape>", lambda e: self.disarm())
        root.bind("<F5>", lambda e: (self.rescan(force=True), self.check_device()))
        root.bind("<Control-o>", lambda e: self.pick_folder())
        root.bind("<Control-t>", lambda e: self.toggle_top())
        for n in range(1, 10):
            root.bind(str(n), lambda e, n=n: self.select(n - 1))
        root.bind("<FocusIn>", lambda e: self.rescan())
        root.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-e.delta // 120, "units"))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.poll()

    # -- layout
    def build(self):
        r = self.root
        top = tk.Frame(r, bg=C["bg"])
        top.pack(fill="x", padx=18, pady=(16, 6))
        title = tk.Frame(top, bg=C["bg"])
        title.pack(side="left")
        tk.Label(title, text="MONOEATER", font=(UI, 8, "bold"), bg=C["bg"], fg=C["accent"]).pack(anchor="w")
        tk.Label(title, text="Uploader", font=(UI, 18, "bold"), bg=C["bg"], fg=C["text"]).pack(anchor="w")
        right = tk.Frame(top, bg=C["bg"])
        right.pack(side="right", anchor="n", pady=(4, 0))
        self.pin = self.chip(right, "PIN", self.toggle_top)
        self.pin.pack(side="right", padx=(6, 0))
        self.dev = self.chip(right, "○  checking…", self.check_device)
        self.dev.pack(side="right")
        self.paint_pin()

        fr = tk.Frame(r, bg=C["bg"])
        fr.pack(fill="x", padx=18, pady=(4, 8))
        self.folder_lbl = tk.Label(fr, text="", font=(MONO, 8), bg=C["bg"], fg=C["dim"], anchor="w")
        self.folder_lbl.pack(side="left", fill="x", expand=True)
        self.chip(fr, "FOLDER", self.pick_folder).pack(side="right")

        bot = tk.Frame(r, bg=C["bg"])
        bot.pack(side="bottom", fill="x", padx=18, pady=(12, 16))   # packed before the list: always visible
        self.btn = tk.Label(bot, text="", font=(UI, 13, "bold"), bg=C["accent_dim"], fg=C["text"],
                            pady=12, cursor="hand2")
        self.btn.pack(fill="x")
        self.btn.bind("<Button-1>", lambda e: self.press_flash())
        self.bar = tk.Canvas(bot, height=4, bg=C["line"], highlightthickness=0, bd=0)
        self.bar.pack(fill="x", pady=(10, 6))
        self.fill = self.bar.create_rectangle(0, 0, 0, 4, fill=C["accent"], width=0)
        self.status = tk.Label(bot, text="", font=(MONO, 9), bg=C["bg"], fg=C["dim"], anchor="w")
        self.status.pack(fill="x")
        self.hint = tk.Label(bot, text="↑↓ / 1-9 select    ⏎⏎ or UPLOAD ×2 flash    F5 refresh    Ctrl+T pin",
                             font=(UI, 8), bg=C["bg"], fg=C["faint"], anchor="w")
        self.hint.pack(fill="x", pady=(2, 0))
        wrap = tk.Frame(r, bg=C["line"])
        wrap.pack(fill="both", expand=True, padx=18)
        self.canvas = tk.Canvas(wrap, bg=C["panel"], highlightthickness=0, bd=0, height=1)
        self.canvas.pack(fill="both", expand=True, padx=1, pady=1)
        self.list = tk.Frame(self.canvas, bg=C["panel"])
        self.win = self.canvas.create_window(0, 0, window=self.list, anchor="nw")
        self.list.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win, width=e.width))
        self.empty = tk.Label(self.canvas, text="", font=(UI, 10), bg=C["panel"], fg=C["dim"], justify="center")

        self.paint_btn()
        self.set_status("ready" + ("  (demo: no synth needed)" if DEMO else ""))

    def chip(self, parent, text, cmd):
        w = tk.Label(parent, text=text, font=(UI, 8, "bold"), bg=C["panel"], fg=C["dim"],
                     padx=9, pady=4, cursor="hand2")
        w.bind("<Button-1>", lambda e: cmd())
        w.bind("<Enter>", lambda e: w.configure(bg=C["hover"]))
        w.bind("<Leave>", lambda e: w.configure(bg=C["panel"]))
        return w

    # -- list
    def rescan(self, force=False):
        try:
            m = os.stat(self.folder).st_mtime
        except OSError:
            m = None
        if not force and m == self.folder_mtime:
            return
        self.folder_mtime = m
        cur = self.fws[self.sel]["path"] if self.fws and self.sel < len(self.fws) else self.cfg.get("last")
        count = len(self.fws)
        self.fws = scan(self.folder)
        for row in self.rows:
            row.destroy()
        self.rows = [Row(self, i, fw) for i, fw in enumerate(self.fws)]
        for row in self.rows:
            row.pack(fill="x", pady=(0, 1))
        paths = [f["path"] for f in self.fws]
        self.sel = paths.index(cur) if cur in paths else 0
        self.folder_lbl.configure(text=self.short(self.folder))
        if self.fws:
            self.empty.place_forget()
        else:
            self.empty.configure(text="No .fwsc files here.\nDrop firmwares into this folder\nor choose another one.")
            self.empty.place(relx=0.5, rely=0.45, anchor="center")
        if force or len(self.fws) != count:
            self.fit_window()
        self.select(self.sel)

    def work_area(self):
        """(top, bottom) of the screen space not covered by the taskbar"""
        r = self.root
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            rect = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):   # SPI_GETWORKAREA
                return rect.top, rect.bottom
        return 0, r.winfo_screenheight()

    def fit_window(self):
        """make the window tall enough for the whole list, at most the screen's height; keep the width"""
        r = self.root
        r.update_idletasks()
        list_h = self.list.winfo_reqheight() if self.fws else 160
        want = r.winfo_reqheight() - self.canvas.winfo_reqheight() + list_h + 4
        top, bottom = self.work_area()
        chrome = 40                                   # title bar and borders
        h = max(380, min(want, bottom - top - chrome))
        x, y = r.winfo_x(), r.winfo_y()
        if y + h + chrome > bottom:
            y = max(top, bottom - h - chrome)
        r.geometry(f"{max(r.winfo_width(), 360)}x{h}+{x}+{y}")

    def short(self, p, n=52):
        return p if len(p) <= n else "…" + p[-(n - 1):]

    def select(self, i):
        if self.busy or not self.fws:
            self.paint_btn(); return
        self.sel = max(0, min(i, len(self.fws) - 1))
        self.disarm(repaint=False)
        for row in self.rows:
            row.paint()
        row = self.rows[self.sel]
        self.root.update_idletasks()
        h = max(1, self.list.winfo_height())
        y0, y1 = row.winfo_y() / h, (row.winfo_y() + row.winfo_height()) / h
        v0, v1 = self.canvas.yview()
        if y0 < v0:
            self.canvas.yview_moveto(y0)
        elif y1 > v1:
            self.canvas.yview_moveto(y1 - (v1 - v0))
        self.paint_btn()

    # -- flashing
    def row_upload(self, i):
        """row button: first click arms that firmware, second click (within 2.5 s) flashes it"""
        if self.busy:
            return
        if not (self.armed and self.sel == i):
            self.select(i)
        self.press_flash()

    def press_flash(self):
        if self.busy or not self.fws:
            return
        if not self.armed:
            self.armed = True
            self.paint_btn()
            self.arm_job = self.root.after(2500, self.disarm)
            return
        self.disarm(repaint=False)
        fw = self.fws[self.sel]
        self.busy, self.t_start, self.phase = True, time.monotonic(), "connecting"
        self.set_progress(0.01)
        self.set_status(f"connecting to the FM-1…", C["dim"])
        self.paint_btn()
        threading.Thread(target=worker_flash, args=(self.q, fw["path"]), daemon=True).start()

    def disarm(self, repaint=True):
        if self.arm_job:
            self.root.after_cancel(self.arm_job)
            self.arm_job = None
        self.armed = False
        if repaint:
            self.paint_btn()

    def paint_btn(self):
        for row in self.rows:
            row.paint_up()
        if self.busy:
            self.btn.configure(text=f"FLASHING  {self.fws[self.sel]['name']}", bg=C["sel"], fg=C["accent"])
        elif not self.fws:
            self.btn.configure(text="NO FIRMWARE", bg=C["panel"], fg=C["faint"])
        elif self.armed:
            self.btn.configure(text=f"PRESS AGAIN → {self.fws[self.sel]['name']}", bg=C["accent"], fg="#140804")
        else:
            self.btn.configure(text=f"FLASH  {self.fws[self.sel]['name']}", bg=C["accent_dim"], fg=C["text"])

    def set_progress(self, f):
        w = self.bar.winfo_width() or 400
        self.bar.coords(self.fill, 0, 0, int(w * max(0.0, min(1.0, f))), 4)

    def set_status(self, s, color=None):
        self.status.configure(text=s, fg=color or C["dim"])

    def on_step(self, k, a):
        el = f"{time.monotonic() - self.t_start:4.0f}s"
        if k == "found":
            self.set_device(a, False)
        elif k == "start":
            self.set_status(f"{el}  starting update on {a}"); self.set_progress(0.03)
        elif k == "check":
            self.set_status(f"{el}  checking package ({a})"); self.set_progress(0.03 + min(a, 60) / 60 * 0.07)
        elif k == "loader":
            self.set_status(f"{el}  switching to update mode…"); self.set_progress(0.12)
            self.set_device("update mode", True)
        elif k == "write":
            self.set_status(f"{el}  writing {a:3d}%   — don't unplug"); self.set_progress(0.15 + a / 100 * 0.75)
        elif k == "reboot":
            self.set_status(f"{el}  restarting…"); self.set_progress(0.93)

    # -- device
    def check_device(self):
        if self.busy:
            return
        self.dev.configure(text="○  checking…", fg=C["dim"])
        threading.Thread(target=worker_check, args=(self.q,), daemon=True).start()

    def set_device(self, ident, loader):
        if ident is None:
            self.dev.configure(text="○  FM-1 not found", fg=C["faint"])
        elif loader:
            self.dev.configure(text=f"●  {ident}", fg=C["warn"])
        else:
            self.dev.configure(text=f"●  {ident}", fg=C["ok"])

    # -- misc
    def pick_folder(self):
        if self.busy:
            return
        d = filedialog.askdirectory(initialdir=self.folder, title="Firmware folder")
        if d:
            self.folder = os.path.normpath(d)
            self.cfg["folder"] = self.folder
            save_cfg(self.cfg)
            self.rescan(force=True)

    def toggle_top(self):
        self.cfg["top"] = not self.cfg.get("top")
        self.root.attributes("-topmost", self.cfg["top"])
        self.paint_pin()
        save_cfg(self.cfg)

    def paint_pin(self):
        on = self.cfg.get("top")
        self.pin.configure(text="PINNED" if on else "PIN", fg=C["accent"] if on else C["dim"])

    def close(self):
        if self.busy:
            self.set_status("still writing: wait for it to finish", C["warn"]); return
        self.cfg["geom"] = self.root.geometry()
        save_cfg(self.cfg)
        self.root.destroy()

    def poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                kind = m[0]
                if kind == "step":
                    self.on_step(m[1], m[2])
                elif kind == "device":
                    self.set_device(m[1], m[2])
                elif kind == "device_err":
                    self.dev.configure(text="○  MIDI error", fg=C["err"])
                    self.set_status(m[1], C["err"])
                elif kind == "flashed":
                    _, path, product, secs = m
                    self.busy = False
                    self.cfg["last"] = path
                    save_cfg(self.cfg)
                    self.set_progress(1)
                    self.set_device(product, False)
                    self.set_status(f"done in {secs:.0f}s — FM-1 runs {os.path.basename(path)[:-5]}", C["ok"])
                    for row in self.rows:
                        row.paint()
                    self.paint_btn()
                elif kind == "failed":
                    self.busy = False
                    self.set_progress(0)
                    self.set_status(m[1].splitlines()[0], C["err"])
                    self.paint_btn()
                    self.check_device()
        except queue.Empty:
            pass
        self.root.after(80 if self.busy else 250, self.poll)


def selftest():
    """--selftest: check the packaged build can load its window and MIDI parts; report in selftest.txt"""
    lines, ok = [f"frozen={FROZEN} here={HERE}"], True
    try:
        import mido
        mido.set_backend("mido.backends.rtmidi")
        lines.append(f"mido backend {mido.backend.name}, inputs {mido.get_input_names()}")
    except Exception as e:
        ok = False
        lines.append(f"MIDI FAILED: {type(e).__name__}: {e}")
    try:
        r = tk.Tk(); r.withdraw(); r.update(); r.destroy()
        lines.append(f"tk {tk.TkVersion} ok")
    except Exception as e:
        ok = False
        lines.append(f"TK FAILED: {type(e).__name__}: {e}")
    lines.append("OK" if ok else "FAILED")
    with open(os.path.join(HERE, "selftest.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    os_tweaks()
    root = tk.Tk()
    App(root)
    root.mainloop()
