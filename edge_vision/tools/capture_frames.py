"""Collect training photos of the diorama from the real camera, for labeling in Roboflow.

  python tools/capture_frames.py             # SPACE saves one photo
  python tools/capture_frames.py --every 2   # also auto-save every 2 seconds

Photos go to edge_vision/dataset_raw/ (git-ignored). Upload that folder to Roboflow,
label every vehicle (car / motorcycle / tricycle), add it to the dataset, retrain.

Tips for good photos (aim for 150-300):
  - Move the toys between shots: every lane, near and far, bunched up and alone.
  - Include the hard ones: truck (label it car), white bike, scooter, police car.
  - Some shots with a hand moving a toy, some in dimmer light, some empty roads.
Keys: SPACE save · A toggle auto-save · q quit
"""
import argparse
import os
import sys
import time

import cv2
from dotenv import load_dotenv

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
load_dotenv(os.path.join(ROOT, "..", ".env"))

ap = argparse.ArgumentParser()
ap.add_argument("--source", default=os.getenv("CAMERA_INDEX", "1"))
ap.add_argument("--every", type=float, default=0, help="auto-save every N seconds (0 = off)")
ap.add_argument("--out", default=os.path.join(ROOT, "dataset_raw"))
args = ap.parse_args()

os.makedirs(args.out, exist_ok=True)
src = int(args.source) if str(args.source).isdigit() else args.source
cap = cv2.VideoCapture(src, cv2.CAP_DSHOW) if isinstance(src, int) and sys.platform.startswith("win") \
    else cv2.VideoCapture(src)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

auto = args.every > 0
every = args.every or 2.0
last = 0.0
count = len([f for f in os.listdir(args.out) if f.endswith(".jpg")])

while True:
    ok, frame = cap.read()
    if not ok:
        print("No frame - check CAMERA_INDEX in .env")
        break
    key = cv2.waitKey(1) & 0xFF
    now = time.time()
    if key == ord(" ") or (auto and now - last >= every):
        name = os.path.join(args.out, time.strftime("diorama_%Y%m%d_%H%M%S") + f"_{count:04d}.jpg")
        cv2.imwrite(name, frame)
        count += 1
        last = now
    elif key in (ord("a"), ord("A")):
        auto = not auto
    elif key == ord("q"):
        break
    view = frame.copy()
    cv2.putText(view, f"saved {count}  auto={'ON' if auto else 'off'} ({every:g}s)  SPACE save  A auto  q quit",
                (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    cv2.imshow("capture_frames", view)

print(f"{count} photos in {args.out}")
cap.release()
cv2.destroyAllWindows()
