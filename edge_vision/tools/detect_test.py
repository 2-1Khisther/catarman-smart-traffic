"""Live detection check. Uses the same model / imgsz / conf as vision_node (config.yaml).

  python tools/detect_test.py              # camera from CAMERA_INDEX in .env
  python tools/detect_test.py --conf 0.25  # try a different confidence
  python tools/detect_test.py --raw        # show every box, without the noise filter
Keys: q quit
"""
import argparse
import os
import sys

import cv2
import yaml
from dotenv import load_dotenv
from ultralytics import YOLO

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
load_dotenv(os.path.join(ROOT, "..", ".env"))
CFG = yaml.safe_load(open(os.path.join(ROOT, "config.yaml"), encoding="utf-8"))["model"]
sys.path.insert(0, ROOT)
from vision.geometry import is_real_vehicle_box  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--source", default=os.getenv("CAMERA_INDEX", "1"))
ap.add_argument("--imgsz", type=int, default=CFG["imgsz"])
ap.add_argument("--conf", type=float, default=CFG["conf"])
ap.add_argument("--raw", action="store_true", help="no filter: show every box the model outputs")
args = ap.parse_args()

src = int(args.source) if str(args.source).isdigit() else args.source
cap = cv2.VideoCapture(src, cv2.CAP_DSHOW) if isinstance(src, int) and sys.platform.startswith("win") \
    else cv2.VideoCapture(src)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
model = YOLO(os.path.join(ROOT, CFG["weights"]))
print(f"model={CFG['weights']} imgsz={args.imgsz} conf={args.conf}")

while True:
    ok, frame = cap.read()
    if not ok:
        print("No frame - check CAMERA_INDEX in .env")
        break
    res = model(frame, imgsz=args.imgsz, conf=args.conf, verbose=False,
                agnostic_nms=CFG.get("agnostic_nms", True))[0]
    if not args.raw and len(res.boxes):
        h, w = frame.shape[:2]
        keep = [is_real_vehicle_box(b, (0, 0, w, h), w * h, CFG.get("min_box_area", 0.0018),
                                    2 if CFG.get("drop_edge_boxes", True) else -1)
                for b in res.boxes.xyxy.tolist()]
        res = res[keep]
    view = res.plot()
    cv2.putText(view, f"{len(res.boxes)} vehicles  imgsz={args.imgsz} conf={args.conf}{'  RAW' if args.raw else ''}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
    cv2.imshow("detect_test (q to quit)", view)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break
cap.release()
cv2.destroyAllWindows()
