"""
ui/app.py - the whole application UI (tkinter).

Flow:
  Home -> (for each eye) instructions -> Near test -> Distance test -> Result
The camera only MEASURES the distance, it never blocks the test.
The user presses SPACE ("Can't see") or ENTER ("Everything clear"), so no mouse is needed.
"""
import random
import time
import tkinter as tk
from collections import deque
from statistics import median
from tkinter import messagebox

import cv2
from PIL import Image, ImageTk

import config
import storage
import vision_calc as vc
from camera_tracker import FaceTracker
from optotype import draw_e, letter_px
from voice import Voice

BG, PRIMARY, DANGER, OK, GRAY, MUTED = "#f4f6fa", "#1f6feb", "#d1342f", "#1a7f37", "#57606a", "#57606a"
FONT = "Segoe UI"

STEPS = [("right", "near"), ("right", "distance"), ("left", "near"), ("left", "distance")]
EYE_NAME = {"right": "RIGHT EYE", "left": "LEFT EYE"}
KIND_NAME = {"near": "NEAR VISION", "distance": "DISTANCE VISION"}
TARGET_VA = {"near": config.NEAR_TARGET_VA, "distance": config.FAR_TARGET_VA}
VOICE_TEXT = {
    "right": "Right eye test. Cover your left eye.",
    "left": "Left eye test. Cover your right eye.",
    "near": "Sit at fifty centimetres. Move slowly closer. Press space when the symbol stays blurry.",
    "distance": "Sit at forty centimetres. Move slowly backwards. Press space when you cannot see the symbol.",
}


class App:
    def __init__(self, root):
        self.root = root
        self.s = storage.load_settings()
        self.voice = Voice(self.s["voice_enabled"], self.s["voice_rate"])
        self.tracker = None
        self.smoother = vc.DistanceSmoother(9)
        self.eye_buf = deque(maxlen=30)
        self.page = None
        self.tick_id = None
        self.photo = None
        self.cur_d = self.last_d = None
        self.last_face = 0.0
        self.cur_eye = None
        self.test_name = ""
        self.flash_text, self.flash_until = "", 0.0

        self.name_var = tk.StringVar()
        self.age_var = tk.StringVar()
        self.cam_var = tk.IntVar(value=self.s["camera_index"])
        self.voice_var = tk.BooleanVar(value=self.s["voice_enabled"])
        self.mirror_var = tk.BooleanVar(value=self.s["mirror_view"])

        # Screen pixels-per-mm: if not calibrated, estimate it from the OS DPI
        self.px_per_mm = self.s["px_per_mm"] or root.winfo_fpixels("1m")

        root.title(f"{config.APP_TITLE} v{config.APP_VERSION}")
        root.geometry("1150x760")
        root.minsize(980, 680)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.body = tk.Frame(root, bg=BG)
        self.body.pack(fill="both", expand=True)
        self.show_home()

    # ------------------------------------------------------------ helpers
    def clear(self):
        if self.tick_id:
            self.root.after_cancel(self.tick_id)
            self.tick_id = None
        self.page = None
        self.root.unbind("<space>")
        self.root.unbind("<Return>")
        for w in self.body.winfo_children():
            w.destroy()

    def lbl(self, parent, text, size=14, bold=False, fg="#1b1f24", **kw):
        return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"),
                        bg=parent["bg"], fg=fg, **kw)

    def btn(self, parent, text, cmd, color=PRIMARY, size=14, **kw):
        return tk.Button(parent, text=text, command=cmd, font=(FONT, size, "bold"), bg=color,
                         fg="white", activebackground=color, activeforeground="white",
                         relief="flat", padx=18, pady=10, cursor="hand2", **kw)

    def make_preview(self, parent):
        box = tk.Frame(parent, width=320, height=180, bg="black")
        box.pack_propagate(False)
        box.pack()
        self.preview = tk.Label(box, bg="black")
        self.preview.pack(fill="both", expand=True)

    def flash(self, text, seconds=3.0):
        self.flash_text, self.flash_until = text, time.time() + seconds

    def apply_options(self):
        try:
            self.s["camera_index"] = int(self.cam_var.get())
        except (tk.TclError, ValueError):
            self.s["camera_index"] = 0
        self.s["voice_enabled"] = bool(self.voice_var.get())
        self.s["mirror_view"] = bool(self.mirror_var.get())
        self.voice.enabled = self.s["voice_enabled"]
        storage.save_settings(self.s)

    def release_camera(self):
        if self.tracker:
            self.tracker.close()
            self.tracker = None

    def ensure_camera(self):
        idx = self.s["camera_index"]
        if self.tracker and self.tracker.index == idx:
            self.tracker.mirror = self.s["mirror_view"]
            self.tracker.focal_px = self.s["focal_px"]
            return True
        self.release_camera()
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            storage.ensure_model()
            self.tracker = FaceTracker(idx, self.s["frame_width"], self.s["frame_height"],
                                       self.s["mirror_view"], self.s["focal_px"])
            return True
        except Exception as e:
            messagebox.showerror(
                "Camera / model problem",
                f"{e}\n\nPlease check:\n- Is the camera being used by another app?\n"
                f"- Is the camera number correct?\n- Internet is needed the first time (to download the face model).")
            return False
        finally:
            self.root.config(cursor="")

    # ------------------------------------------------------------ Home
    def show_home(self):
        self.clear()
        self.release_camera()
        f = tk.Frame(self.body, bg=BG)
        f.pack(expand=True)
        self.lbl(f, config.APP_TITLE, 28, True, PRIMARY).pack(pady=(0, 4))
        self.lbl(f, "A quick eyesight screening test (not a replacement for an eye exam)",
                 12, fg=MUTED).pack(pady=(0, 22))

        form = tk.Frame(f, bg=BG)
        form.pack(pady=6)
        self.lbl(form, "Name (optional):", 14).grid(row=0, column=0, sticky="e", padx=6, pady=6)
        tk.Entry(form, textvariable=self.name_var, font=(FONT, 14), width=22).grid(row=0, column=1)
        self.lbl(form, "Age (years):", 14).grid(row=1, column=0, sticky="e", padx=6, pady=6)
        tk.Entry(form, textvariable=self.age_var, font=(FONT, 14), width=8).grid(row=1, column=1, sticky="w")

        opts = tk.Frame(f, bg=BG)
        opts.pack(pady=10)
        self.lbl(opts, "Camera no.:", 12).pack(side="left")
        tk.Spinbox(opts, from_=0, to=5, textvariable=self.cam_var, width=3, font=(FONT, 12)).pack(side="left", padx=(4, 16))
        tk.Checkbutton(opts, text="Voice", variable=self.voice_var, bg=BG, font=(FONT, 12)).pack(side="left", padx=6)
        tk.Checkbutton(opts, text="Mirror view", variable=self.mirror_var, bg=BG, font=(FONT, 12)).pack(side="left", padx=6)

        self.btn(f, "START TEST", self.begin_test, OK, 16).pack(pady=(18, 8), ipadx=20)
        row = tk.Frame(f, bg=BG)
        row.pack(pady=6)
        self.btn(row, "Calibration", self.open_calib, PRIMARY, 12).pack(side="left", padx=6)
        self.btn(row, "Past Results", self.show_history, PRIMARY, 12).pack(side="left", padx=6)
        self.btn(row, "Quit", self.on_close, GRAY, 12).pack(side="left", padx=6)
        self.lbl(f, "During the test:  SPACE = Can't see      ENTER = Everything clear",
                 12, True).pack(pady=(18, 2))
        self.lbl(f, "Tip: for better accuracy, do the Calibration once before your first test.",
                 11, fg=MUTED).pack()

    # ------------------------------------------------------------ Test flow
    def begin_test(self):
        try:
            age = int(self.age_var.get())
        except ValueError:
            age = None
        if age is None or not (config.MIN_AGE <= age <= config.MAX_AGE):
            messagebox.showwarning("Age", f"Please enter an age between {config.MIN_AGE} and {config.MAX_AGE}.")
            return
        self.apply_options()
        if not self.ensure_camera():
            return
        self.test_age = age
        self.test_name = self.name_var.get().strip()
        self.queue = list(STEPS)
        self.results = {"right": {}, "left": {}}
        self.cur_eye = None
        self.next_step()

    def next_step(self):
        if not self.queue:
            self.finish_test()
            return
        self.eye, self.kind = self.queue.pop(0)
        if self.eye != self.cur_eye:
            self.cur_eye = self.eye
            self.show_eye_prompt()
        else:
            self.show_test()

    def show_eye_prompt(self):
        self.clear()
        f = tk.Frame(self.body, bg=BG)
        f.pack(expand=True)
        self.lbl(f, EYE_NAME[self.eye], 30, True, PRIMARY).pack(pady=(0, 20))
        self.lbl(f, vc.EYE_PROMPTS[self.eye], 18, wraplength=800, justify="center").pack(pady=10)
        self.btn(f, "I'm ready  (press ENTER)", self.show_test, OK, 16).pack(pady=24, ipadx=20)
        self.root.bind("<Return>", lambda _e: self.show_test())
        self.root.bind("<space>", lambda _e: self.show_test())
        self.voice.say(VOICE_TEXT[self.eye])

    def show_test(self):
        self.clear()
        self.page = "test"
        self.smoother.clear()
        self.cur_d = self.last_d = None
        self.last_face = 0.0
        self.min_seen, self.max_seen = 9999.0, 0.0
        self.armed = False                       # becomes True once the user sits at the start distance
        self.letter_mm = 0.0
        self.orient, self.orient_t = 0, time.time()
        self.flash_text, self.flash_until = "", 0.0

        top = tk.Frame(self.body, bg=BG)
        top.pack(fill="x", padx=20, pady=(12, 0))
        self.lbl(top, f"{EYE_NAME[self.eye]}  -  {KIND_NAME[self.kind]}", 18, True, PRIMARY).pack(anchor="w")
        self.lbl(top, vc.STEP_PROMPTS[self.kind], 13, fg=MUTED, wraplength=1080,
                 justify="left").pack(anchor="w", pady=(2, 6))

        mid = tk.Frame(self.body, bg=BG)
        mid.pack(fill="both", expand=True, padx=20, pady=6)
        left = tk.Frame(mid, bg=BG)
        left.pack(side="left", fill="y")
        self.make_preview(left)
        self.dist_lbl = self.lbl(left, "Distance: --", 22, True)
        self.dist_lbl.pack(pady=(12, 4))
        self.status_lbl = self.lbl(left, "", 14, True, wraplength=320, justify="left")
        self.status_lbl.pack(pady=4)
        self.hint_lbl = self.lbl(left, "", 12, fg=DANGER, wraplength=320, justify="left")
        self.hint_lbl.pack()
        self.canvas = tk.Canvas(mid, bg="white", highlightthickness=1, highlightbackground="#c9d1d9")
        self.canvas.pack(side="right", fill="both", expand=True, padx=(16, 0))

        bar = tk.Frame(self.body, bg=BG)
        bar.pack(pady=12)
        self.btn(bar, "CAN'T SEE  (SPACE)", self.cant_see, DANGER, 16).pack(side="left", padx=10, ipadx=14)
        self.btn(bar, "Everything clear  (ENTER)", self.all_clear, OK, 16).pack(side="left", padx=10, ipadx=14)
        self.btn(bar, "Stop test", self.abort_test, GRAY, 12).pack(side="left", padx=10)
        self.root.bind("<space>", lambda _e: self.cant_see())
        self.root.bind("<Return>", lambda _e: self.all_clear())

        self.voice.say(VOICE_TEXT[self.kind])
        self.tick()

    def abort_test(self):
        if messagebox.askyesno("Stop test", "Do you want to stop the test?"):
            self.show_home()

    def cant_see(self):
        if self.page != "test":
            return
        d = self.cur_d
        if d is None and self.last_d and time.time() - self.last_face < 3.0:
            d = self.last_d            # face was just lost (normal when very close to the camera)
        if d is None:
            self.flash("Face not detected. Look at the camera, then press SPACE again.")
            return
        if not self.armed:
            self.flash(f"First sit about {config.START_CM[self.kind]} cm from the screen, then start moving.")
            return
        if self.kind == "near":
            res = vc.near_result(d, self.test_age)
        else:
            res = vc.distance_result(d, letter_mm=self.letter_mm)
        self.results[self.eye][self.kind] = res
        self.next_step()

    def all_clear(self):
        if self.page != "test":
            return
        if not self.armed:
            self.flash(f"First sit about {config.START_CM[self.kind]} cm from the screen, then start moving.")
            return
        if self.kind == "near":
            if self.min_seen > 30:
                self.flash("Move closer first (under 30 cm). If it is still clear, press ENTER.")
                return
            res = vc.near_result(max(self.min_seen, 8.0), self.test_age, clear=True)
        else:
            need = 0.75 * config.FAR_MAX_CM
            if self.max_seen < need:
                self.flash(f"Move back to at least {need:.0f} cm first. If it is still clear, press ENTER.")
                return
            mm = letter_px(self.max_seen, self.px_per_mm, config.FAR_TARGET_VA) / self.px_per_mm
            res = vc.distance_result(None, letter_mm=mm, max_cm=self.max_seen)
        self.results[self.eye][self.kind] = res
        self.next_step()

    def finish_test(self):
        r, l = self.results["right"], self.results["left"]
        report = vc.full_report(r, l)

        def one(x):
            return f"near add {x['near']['add_d']:+.2f} / distance {x['distance']['diopter']:+.2f}"

        summary = f"R: {one(r)} | L: {one(l)}"
        storage.save_result(self.test_name, self.test_age, summary, report)
        self.show_result(r, l, report)

    def show_result(self, r, l, report):
        self.clear()
        self.release_camera()
        self.voice.say("Test complete.")
        self.lbl(self.body, "RESULT", 26, True, PRIMARY).pack(pady=(14, 4))
        box = tk.Frame(self.body, bg="#e8f1ff", padx=20, pady=10)
        box.pack(fill="x", padx=30, pady=6)
        self.lbl(box, "Approximate glasses numbers", 14, True, PRIMARY).pack(anchor="w")
        for line in vc.summary_lines(r, l):
            self.lbl(box, line, 16, True).pack(anchor="w", pady=2)
        txt = tk.Text(self.body, font=(FONT, 12), wrap="word", height=14, padx=14, pady=8)
        txt.insert("1.0", report)
        txt.config(state="disabled")
        txt.pack(fill="both", expand=True, padx=30, pady=6)
        bar = tk.Frame(self.body, bg=BG)
        bar.pack(pady=10)
        self.btn(bar, "Save report (TXT)", lambda: self.export(report), PRIMARY, 13).pack(side="left", padx=8)
        self.btn(bar, "Home", self.show_home, GRAY, 13).pack(side="left", padx=8)

    def export(self, report):
        path = storage.export_report(report, self.test_name)
        messagebox.showinfo("Saved", f"Report saved to:\n{path}")

    # ------------------------------------------------------------ Camera loop
    def tick(self):
        self.tick_id = None
        if self.page not in ("test", "calib") or not self.tracker:
            return
        try:
            frame, info = self.tracker.read()
        except Exception:
            frame, info = None, None
        now = time.time()
        if info:
            self.smoother.add(info["distance_cm"])
            self.eye_buf.append(info["eye_px"])
            self.last_face = now
        recent = now - self.last_face < 0.8
        if not recent:
            self.eye_buf.clear()
        d = self.smoother.value()
        self.cur_d = d if (recent and d) else None
        if self.cur_d:
            self.last_d = self.cur_d
        if frame is not None:
            self.show_preview(frame, info)
        if self.page == "test":
            self.update_test()
        else:
            self.update_calib()
        self.tick_id = self.root.after(30, self.tick)

    def show_preview(self, frame, info):
        small = cv2.resize(frame, (320, 180))
        if info:
            sx, sy = 320.0 / frame.shape[1], 180.0 / frame.shape[0]
            (x1, y1), (x2, y2) = info["pts"]
            p1, p2 = (int(x1 * sx), int(y1 * sy)), (int(x2 * sx), int(y2 * sy))
            cv2.line(small, p1, p2, (0, 255, 0), 1)
            cv2.circle(small, p1, 3, (0, 255, 0), -1)
            cv2.circle(small, p2, 3, (0, 255, 0), -1)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        self.photo = ImageTk.PhotoImage(Image.fromarray(rgb))
        self.preview.configure(image=self.photo)

    def update_test(self):
        d = self.cur_d
        lo, hi = config.START_ZONE[self.kind]
        if d:
            self.min_seen = min(self.min_seen, d)
            self.max_seen = max(self.max_seen, d)
            self.dist_lbl.config(text=f"Distance: {d:.0f} cm")
            if lo <= d <= hi:
                self.armed = True
        else:
            self.dist_lbl.config(text="Face not detected")

        if not self.armed:
            self.status_lbl.config(text=f"Step 1: sit about {config.START_CM[self.kind]} cm from the screen",
                                   fg=DANGER)
        else:
            way = "closer" if self.kind == "near" else "back"
            self.status_lbl.config(text=f"Step 2: move slowly {way}", fg=OK)

        hint = ""
        if self.kind == "near" and not d and self.last_d and self.last_d < 30:
            hint = ("The camera cannot see your face this close. If the symbol is still clear, "
                    "press ENTER (Everything clear).")
        elif self.kind == "distance" and d and d >= config.FAR_MAX_CM:
            hint = f"You reached {config.FAR_MAX_CM:.0f} cm. If the symbol is still clear, press ENTER."
        if time.time() < self.flash_until:
            hint = self.flash_text
        self.hint_lbl.config(text=hint)

        now = time.time()
        if now - self.orient_t > 2.5:                # the E changes direction now and then
            self.orient, self.orient_t = random.randrange(4), now
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        ref = d or self.last_d or float(config.START_CM[self.kind])
        size = letter_px(ref, self.px_per_mm, TARGET_VA[self.kind])
        self.letter_mm = size / self.px_per_mm
        draw_e(c, w / 2.0, h / 2.0, size, self.orient)

    # ------------------------------------------------------------ Calibration
    def open_calib(self):
        self.apply_options()
        if self.ensure_camera():
            self.show_calib()

    def show_calib(self):
        self.clear()
        self.page = "calib"
        self.smoother.clear()
        self.eye_buf.clear()
        self.cur_d = self.last_d = None
        self.last_face = 0.0

        self.lbl(self.body, "CALIBRATION", 24, True, PRIMARY).pack(pady=(12, 2))
        self.lbl(self.body, "Do this once. It makes the results more accurate.", 12, fg=MUTED).pack()
        mid = tk.Frame(self.body, bg=BG)
        mid.pack(fill="both", expand=True, padx=20, pady=10)

        left = tk.Frame(mid, bg=BG)
        left.pack(side="left", fill="y")
        self.make_preview(left)
        self.cal_live = self.lbl(left, "Distance: --", 18, True)
        self.cal_live.pack(pady=10)

        right = tk.Frame(mid, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=20)

        a = tk.LabelFrame(right, text=" 1) Screen calibration (bank / ID card) ", bg=BG,
                          font=(FONT, 12, "bold"), padx=10, pady=8)
        a.pack(fill="x", pady=6)
        self.lbl(a, "Hold a bank/ID card flat against the screen with its long edge along the blue bar. "
                    "Drag the slider until the bar is exactly as long as the card.",
                 11, fg=MUTED, wraplength=640, justify="left").pack(anchor="w")
        self.card_cv = tk.Canvas(a, width=720, height=60, bg="white", highlightthickness=1)
        self.card_cv.pack(pady=6)
        start = int(config.CREDIT_CARD_WIDTH_MM * self.px_per_mm)
        self.card_w = tk.IntVar(value=min(max(start, 150), 700))
        tk.Scale(a, from_=150, to=700, orient="horizontal", length=560, variable=self.card_w,
                 command=lambda _v: self.redraw_card()).pack()
        self.redraw_card()
        self.btn(a, "Save screen calibration", self.save_screen_cal, PRIMARY, 11).pack(pady=4)

        b = tk.LabelFrame(right, text=" 2) Camera distance calibration ", bg=BG,
                          font=(FONT, 12, "bold"), padx=10, pady=8)
        b.pack(fill="x", pady=6)
        self.lbl(b, "Measure exactly 50 cm from the camera with a tape/ruler and sit there, "
                    "face the camera, then press the button.",
                 11, fg=MUTED, wraplength=640, justify="left").pack(anchor="w")
        row = tk.Frame(b, bg=BG)
        row.pack(pady=6)
        self.cal_dist_var = tk.StringVar(value="50")
        self.lbl(row, "Real distance (cm):", 12).pack(side="left")
        tk.Entry(row, textvariable=self.cal_dist_var, width=6, font=(FONT, 12)).pack(side="left", padx=8)
        self.btn(row, "Calibrate camera", self.calibrate_camera, PRIMARY, 11).pack(side="left")
        self.lbl(b, "Afterwards check at 40 cm and 70 cm: the live distance should match within about 3 cm.",
                 11, fg=MUTED, wraplength=640, justify="left").pack(anchor="w")

        self.btn(self.body, "Back to Home", self.show_home, GRAY, 13).pack(pady=8)
        self.tick()          # start the camera preview / live distance

    def redraw_card(self):
        w = self.card_w.get()
        c = self.card_cv
        c.delete("all")
        c.create_line(10, 30, 10 + w, 30, fill=PRIMARY, width=6)
        c.create_line(10, 14, 10, 46, fill=PRIMARY, width=3)
        c.create_line(10 + w, 14, 10 + w, 46, fill=PRIMARY, width=3)

    def save_screen_cal(self):
        self.px_per_mm = self.card_w.get() / config.CREDIT_CARD_WIDTH_MM
        self.s["px_per_mm"] = self.px_per_mm
        storage.save_settings(self.s)
        messagebox.showinfo("Saved", f"Screen calibration saved ({self.px_per_mm:.2f} pixels per mm).")

    def calibrate_camera(self):
        try:
            dist = float(self.cal_dist_var.get())
        except ValueError:
            messagebox.showwarning("Distance", "Please enter the distance in cm as a number.")
            return
        if not 20 <= dist <= 300:
            messagebox.showwarning("Distance", "The distance must be between 20 and 300 cm.")
            return
        if len(self.eye_buf) < 10:
            messagebox.showinfo("Face not detected", "Face the camera so your face is detected, then try again.")
            return
        f = median(self.eye_buf) * dist * 10.0 / config.EYE_OUTER_WIDTH_MM
        self.s["focal_px"] = f
        self.tracker.focal_px = f
        storage.save_settings(self.s)
        self.smoother.clear()
        messagebox.showinfo("Saved", "Camera calibration saved. Now check the live distance against a ruler.")

    def update_calib(self):
        if self.cur_d:
            self.cal_live.config(text=f"Distance: {self.cur_d:.0f} cm")
        else:
            self.cal_live.config(text="Face not detected")

    # ------------------------------------------------------------ History
    def show_history(self):
        self.clear()
        self.release_camera()
        self.lbl(self.body, "PAST RESULTS", 24, True, PRIMARY).pack(pady=(14, 6))
        mid = tk.Frame(self.body, bg=BG)
        mid.pack(fill="both", expand=True, padx=20, pady=6)
        rows = storage.list_results()
        lb = tk.Listbox(mid, font=(FONT, 12), width=44, exportselection=False)
        lb.pack(side="left", fill="y")
        for _rid, created, name, age, _summary, _rep in rows:
            lb.insert("end", f"{created} | {name or '-'} | age {age}")
        txt = tk.Text(mid, font=(FONT, 12), wrap="word", padx=10, pady=8)
        txt.pack(side="left", fill="both", expand=True, padx=(12, 0))
        txt.insert("1.0", "Select a result." if rows else "No results saved yet.")
        txt.config(state="disabled")

        def on_select(_e):
            sel = lb.curselection()
            if not sel:
                return
            txt.config(state="normal")
            txt.delete("1.0", "end")
            txt.insert("1.0", rows[sel[0]][5])
            txt.config(state="disabled")

        lb.bind("<<ListboxSelect>>", on_select)
        self.btn(self.body, "Back to Home", self.show_home, GRAY, 13).pack(pady=10)

    # ------------------------------------------------------------ Exit
    def on_close(self):
        try:
            self.apply_options()
        except Exception:
            pass
        self.voice.close()
        self.release_camera()
        self.root.destroy()
