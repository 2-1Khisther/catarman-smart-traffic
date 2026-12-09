"""Pre-label diorama photos with the current model, so in Roboflow you only FIX boxes.

  python tools/prelabel.py                         # dataset_raw/ -> dataset_prelabeled/
  python tools/prelabel.py --conf 0.2 --preview    # lower conf + save pictures with boxes drawn
  python tools/prelabel.py --src my_photos --out my_upload

Output folder (upload the whole folder to Roboflow, format "YOLO"):
  photo.jpg + photo.txt   one line per box: <class> <x_center> <y_center> <width> <height> (0..1)
  data.yaml, classes.txt  class names, so Roboflow knows 0=car 1=motorcycle 2=tricycle
  preview/                (with --preview) the same photos with the guessed boxes drawn

The guesses WILL have mistakes. In Roboflow check every photo:
  fix wrong classes, add missed toys, delete junk boxes. Empty photos are fine (no vehicles).
Label rules: truck = car, sidecar = tricycle, scooter / bikes = motorcycle.
"""
import argparse
import os
import shutil
import sys

import cv2
import yaml
from ultralytics import YOLO

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from vision.geometry import is_real_vehicle_box  # noqa: E402

CFG = yaml.safe_load(open(os.path.join(ROOT, "config.yaml"), encoding="utf-8"))["model"]
IMG_EXT = (".jpg", ".jpeg", ".png", ".bmp")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(ROOT, "dataset_raw"))
    ap.add_argument("--out", default=os.path.join(ROOT, "dataset_prelabeled"))
    ap.add_argument("--weights", default=os.path.join(ROOT, CFG["weights"]))
    ap.add_argument("--imgsz", type=int, default=CFG["imgsz"])
    ap.add_argument("--conf", type=float, default=CFG["conf"])
    ap.add_argument("--raw", action="store_true", help="keep every box (no size / edge filter)")
    ap.add_argument("--preview", action="store_true", help="also save photos with boxes drawn")
    args = ap.parse_args()

    if not os.path.isdir(args.src):
        sys.exit(f"No folder {args.src}. Take photos first:  python tools/capture_frames.py --every 2")
    photos = sorted(f for f in os.listdir(args.src) if f.lower().endswith(IMG_EXT))
    if not photos:
        sys.exit(f"No photos in {args.src}.")

    model = YOLO(args.weights)
    names = [model.names[i] for i in sorted(model.names)]
    os.makedirs(args.out, exist_ok=True)
    if args.preview:
        os.makedirs(os.path.join(args.out, "preview"), exist_ok=True)
    with open(os.path.join(args.out, "data.yaml"), "w", encoding="utf-8") as f:
        yaml.safe_dump({"nc": len(names), "names": names}, f, sort_keys=False)
    with open(os.path.join(args.out, "classes.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(names) + "\n")

    totals = {n: 0 for n in names}
    empty = 0
    for i, name in enumerate(photos, 1):
        path = os.path.join(args.src, name)
        img = cv2.imread(path)
        if img is None:
            print(f"skip (cannot read): {name}")
            continue
        h, w = img.shape[:2]
        res = model(img, imgsz=args.imgsz, conf=args.conf, verbose=False,
                    agnostic_nms=CFG.get("agnostic_nms", True))[0]
        if not args.raw and len(res.boxes):
            keep = [is_real_vehicle_box(b, (0, 0, w, h), w * h, CFG.get("min_box_area", 0.0018),
                                        2 if CFG.get("drop_edge_boxes", True) else -1)
                    for b in res.boxes.xyxy.tolist()]
            res = res[keep]

        lines = []
        for cls_i, (xc, yc, bw, bh) in zip(res.boxes.cls.int().tolist(), res.boxes.xywhn.tolist()):
            lines.append(f"{cls_i} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}")
            totals[names[cls_i]] += 1
        empty += not lines

        stem = os.path.splitext(name)[0]
        shutil.copy2(path, os.path.join(args.out, name))
        with open(os.path.join(args.out, stem + ".txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))
        if args.preview:
            cv2.imwrite(os.path.join(args.out, "preview", name), res.plot())
        print(f"[{i}/{len(photos)}] {name}: {len(lines)} boxes")

    print(f"\nDone: {len(photos)} photos -> {args.out}")
    print("Boxes guessed: " + ", ".join(f"{n} {c}" for n, c in totals.items()) + f"; photos with no boxes: {empty}")
    print("Next: upload that folder to Roboflow (YOLO format) and correct every photo.")


if __name__ == "__main__":
    main()
