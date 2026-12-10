"""
vision_calc.py
--------------
Distance (cm) -> glasses number (diopter) calculations for the button-based tests.

NEAR test     : user moves closer, presses "Can't see" when the symbol blurs
                -> near_result(distance_cm, age)
DISTANCE test : user moves away, presses "Can't see" when the symbol blurs
                -> distance_result(distance_cm, letter_mm)

These are SCREENING ESTIMATES (typical error about +/- 1 D), not a prescription.
"""
import math
from collections import deque
from statistics import median

import config

NEAR_WORK_CM = 40.0                       # usual reading distance
NEAR_WORK_D = 100.0 / NEAR_WORK_CM        # = 2.5 D
DEFOCUS_PER_VA = 0.3                      # rough rule: decimal acuity ~ 0.3 / defocus (D)
MAX_TOLERANCE_D = 2.0


def round_quarter(x):
    """Glasses numbers come in 0.25 D steps."""
    return round(x * 4) / 4.0


def ceil_quarter(x):
    return math.ceil(x * 4 - 1e-9) / 4.0


# ---------------- Smoothing the measured distance ----------------
class DistanceSmoother:
    """Median of the last N frames so the distance does not jitter when a button is pressed."""

    def __init__(self, n=9):
        self.buf = deque(maxlen=n)

    def add(self, cm):
        if cm is not None and 5.0 < cm < 400.0:
            self.buf.append(cm)

    def value(self):
        return median(self.buf) if len(self.buf) >= 5 else None

    def clear(self):
        self.buf.clear()


# ---------------- Letter size / blur tolerance ----------------
def letter_arcmin(letter_mm, dist_cm):
    return 2.0 * math.degrees(math.atan(letter_mm / 2.0 / (dist_cm * 10.0))) * 60.0


def blur_tolerance(letter_mm, dist_cm, default_va):
    """How much defocus (D) the symbol tolerates before it can no longer be read.
    The E is 5 arcmin tall for acuity 1.0, so decimal acuity = 5 / letter_arcmin."""
    if letter_mm:
        va = min(5.0 / letter_arcmin(letter_mm, dist_cm), 1.0)
    else:
        va = default_va
    return min(DEFOCUS_PER_VA / max(va, 0.05), MAX_TOLERANCE_D)


# ---------------- NEAR test ----------------
def near_result(near_point_cm, age, clear=False):
    """
    near_point_cm : distance where the symbol started to blur (button pressed)
    age           : user's age in years
    clear         : True => user said "everything clear" (near point is even closer,
                    the camera cannot measure closer than this)
    """
    amp = 100.0 / near_point_cm                        # accommodation amplitude (D)
    exp_avg = max(18.5 - 0.30 * age, 0.0)              # Hofstetter average for this age
    exp_min = max(15.0 - 0.25 * age, 0.0)              # Hofstetter minimum for this age
    # Comfortable reading at 40 cm needs only 2/3 of the amplitude (1/3 kept in reserve)
    add = ceil_quarter(max(0.0, NEAR_WORK_D - (2.0 / 3.0) * amp))

    if add == 0 and amp >= exp_min:
        status = "Near vision is normal"
    elif add == 0:
        status = "Near vision is slightly below average for this age"
    elif add <= 1.0:
        status = "Near vision is mildly weak"
    elif add <= 2.0:
        status = "Near vision is weak"
    else:
        status = "Near vision is very weak"

    if clear:
        first = f"The symbol stayed clear down to {near_point_cm:.0f} cm (closest the camera can measure)."
        amp_line = (f"Focusing power: at least {amp:.1f} D "
                    f"(typical for age {age}: {exp_avg:.1f} D).")
    else:
        first = f"The symbol blurred at {near_point_cm:.0f} cm."
        amp_line = f"Focusing power: {amp:.1f} D (typical for age {age}: {exp_avg:.1f} D)."
    lines = [status + ".", first, amp_line]
    if add > 0:
        lines.append(f"Reading glasses needed: about +{add:.2f} D.")
    else:
        lines.append("Reading glasses are not needed.")

    return {"near_point_cm": near_point_cm, "amplitude_d": round(amp, 2),
            "expected_d": round(exp_avg, 2), "add_d": add,
            "status": status, "text": "\n".join(lines)}


# ---------------- DISTANCE test ----------------
def distance_result(fail_cm=None, letter_mm=None, max_cm=config.FAR_MAX_CM):
    """
    fail_cm   : distance where the symbol stopped being readable (button pressed).
                None => the user saw it clearly all the way to max_cm.
    letter_mm : real height of the symbol on screen at that moment (for the blur tolerance).
    Maths: the symbol keeps a constant angular size, so failing to read it is caused by blur.
           Short-sightedness M (D):  M = 1 / distance(m) + tolerance.
    """
    if fail_cm is None:
        tol = blur_tolerance(letter_mm, max_cm, config.FAR_TARGET_VA)
        bound = round_quarter(100.0 / max_cm + tol)
        return {"fail_cm": None, "diopter": 0.0, "severity": "Normal",
                "text": f"Distance vision is normal.\nThe symbol stayed clear up to {max_cm:.0f} cm "
                        f"(any short-sightedness is below about {bound:.2f} D)."}

    tol = blur_tolerance(letter_mm, fail_cm, config.FAR_TARGET_VA)
    m = 100.0 / fail_cm + tol
    d = -round_quarter(m)
    if m < 1.0:
        sev = "Mild short-sightedness"
    elif m < 3.0:
        sev = "Moderate short-sightedness"
    else:
        sev = "High short-sightedness (please see an eye doctor)"

    text = (f"{sev}.\n"
            f"The symbol stopped being readable at {fail_cm:.0f} cm.\n"
            f"Distance glasses needed: about {d:+.2f} D.")
    return {"fail_cm": fail_cm, "diopter": d, "severity": sev, "text": text}


# ---------------- Instructions shown on screen ----------------
EYE_PROMPTS = {
    "right": ("RIGHT EYE TEST\n\n"
              "Cover your LEFT eye with your hand or a card (do not press on the eye).\n"
              "Take off your glasses if you wear them.\n"
              "Look with your right eye only."),
    "left": ("LEFT EYE TEST\n\n"
             "Cover your RIGHT eye with your hand or a card (do not press on the eye).\n"
             "Take off your glasses if you wear them.\n"
             "Look with your left eye only."),
}

STEP_PROMPTS = {
    "near": "Sit about 50 cm from the screen. Slowly move CLOSER. When the three prongs of the E "
            "first become blurry and stay blurry, press SPACE (Can't see). "
            "If it stays clear even very close, press ENTER (Everything clear).",
    "distance": "Sit about 40 cm from the screen. Slowly move BACK. When you can no longer make out "
                "the three prongs of the E, press SPACE (Can't see). "
                "If it stays clear up to 150 cm, press ENTER (Everything clear).",
}


def summary_lines(right, left):
    """Short glasses-number summary, one line per eye."""
    out = []
    for name, r in (("Right eye", right), ("Left eye", left)):
        far = r["distance"]["diopter"]
        add = r["near"]["add_d"]
        far_txt = f"Distance glasses {far:+.2f} D" if far else "Distance: no glasses needed"
        add_txt = f"Reading add {add:+.2f} D" if add else "Reading: no add needed"
        out.append(f"{name}:  {far_txt}   |   {add_txt}")
    return out


def full_report(right, left):
    """right/left = {'near': near_result(...), 'distance': distance_result(...)}"""
    out = ["SUMMARY (approximate glasses numbers)"]
    out += summary_lines(right, left)
    out += ["", "DETAILS", ""]
    for name, r in (("RIGHT EYE", right), ("LEFT EYE", left)):
        out.append(f"=== {name} ===")
        out.append("Near vision:\n" + r["near"]["text"])
        out.append("")
        out.append("Distance vision:\n" + r["distance"]["text"])
        out.append("")
    out.append("This is a screening estimate only (it can be off by about 1 D). "
               "Please have your eyes examined by an optometrist/eye doctor for an exact prescription.")
    return "\n".join(out)


if __name__ == "__main__":
    r = {"near": near_result(40, 45), "distance": distance_result(100, letter_mm=1.8)}
    l = {"near": near_result(12, 20, clear=True), "distance": distance_result(None, letter_mm=2.7, max_cm=140)}
    print(full_report(r, l))
