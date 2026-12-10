# AI-Based Mobile Vision Screening (v3.0)

A webcam-based eyesight screening test. The camera only **measures your distance**; you press a
key when the symbol blurs, and the app calculates your **glasses numbers (diopters)**.

> This is a screening tool, not a replacement for an eye exam. Results can be off by about 1 D.

## Install and run
1. Install Python 3.10+ (on Windows, keep the "tcl/tk" option ticked).
2. Open a terminal in this folder:
   ```
   pip install -r requirements.txt
   python main.py
   ```
3. Internet is needed the first time (the face model is downloaded into `models/`).

## One-time calibration (recommended)
- **Screen:** put a bank/ID card flat on the screen and drag the slider until the blue bar is exactly as long
  as the card's long edge (all such cards are 85.6 mm). This lets the app draw the symbol at its real size.
- **Camera distance:** sit exactly 50 cm from the camera (measure with a tape), face the camera, press
  "Calibrate camera". Check the live distance at 40 cm and 70 cm afterwards.
- Calibrate again if you change the camera resolution or the screen.

## Taking the test
1. Enter your age and press **START TEST**.
2. The screen tells you which eye to cover (right eye first, then left). Press **ENTER** when ready.
3. **Near test:** sit about **50 cm** away, move slowly **closer**. When the three prongs of the E first become
   blurry and stay blurry, press **SPACE** (Can't see). If it stays clear even very close, press **ENTER**.
4. **Distance test:** sit about **40 cm** away, move slowly **back**. When you can no longer make out the prongs,
   press **SPACE**. If it stays clear up to 150 cm, press **ENTER**.
5. The result screen shows the approximate glasses numbers for each eye. The report can be saved as TXT, and
   earlier results are under **Past Results**.

The app only accepts a button press after you have sat at the start distance, so accidental presses are ignored.
Keys are used so you never have to reach for the mouse (which would change your distance).

## How the numbers are calculated
- **Distance (short-sight):** the symbol keeps a constant angular size, so failing to read it is caused by blur.
  `M = 1 / distance(m) + tolerance`, where the tolerance depends on the symbol's real on-screen size
  (about 0.4 D at the target size). The glasses number is `-M`, rounded to 0.25 D.
  Example: failing at 100 cm gives about -1.25 to -1.50 D.
- **Near (reading):** `amplitude = 100 / near_point_cm` (D). Comfortable reading at 40 cm needs 2.5 D and
  only 2/3 of the amplitude should be used, so `add = 2.5 - (2/3) x amplitude` (reading glasses, +D).
  The amplitude is also compared with the average for the person's age (Hofstetter).

## Files
| File | Purpose |
|---|---|
| `main.py` | Starts the app |
| `config.py` | Constants and default settings |
| `vision_calc.py` | Distance -> glasses number calculations, on-screen instructions, report text |
| `camera_tracker.py` | Webcam + MediaPipe, measures the face distance |
| `optotype.py` | Draws the "E" symbol and computes its size |
| `storage.py` | Settings, SQLite results, TXT reports |
| `voice.py` | Optional voice prompts (pyttsx3) |
| `ui/app.py` | All screens |

## Limits
- Detects short-sightedness and age-related near weakness only (not long-sightedness or astigmatism).
- Closer than about 15-20 cm the camera cannot see the face; use **ENTER** in that case.
- Accuracy depends on calibration, lighting and how honestly the user judges the blur. For a thesis or
  demo, compare a few people's results with their optometrist prescriptions and report the difference.
