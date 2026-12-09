"""Load / save the regions of interest marked with tools/roi_tool.py.

rois.json stores points as fractions of the frame (0..1), so it works at any resolution:
{
  "frame_size": [1280, 720],
  "approaches": {
    "N": {"queue": [[x, y], ...], "stopline": [[x1, y1], [x2, y2]]},
    "E": ..., "S": ..., "W": ...
  }
}
"""
import json

from .geometry import convex_hull, on_any_polygon, polygon_centroid, side

APPROACHES = ("N", "E", "S", "W")


def load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    missing = [a for a in APPROACHES if a not in data.get("approaches", {})]
    if missing:
        raise ValueError(f"{path} is missing approaches {missing}. Run tools/roi_tool.py again.")
    return data


def save(path, approaches, frame_size):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"frame_size": list(frame_size), "approaches": approaches}, f, indent=2)


class RoiSet:
    """ROIs converted to pixels for one frame size, ready for the vision loop."""

    def __init__(self, data, width, height, crop_margin=0.08):
        self.width, self.height = width, height
        self.approaches = {}
        all_pts = []
        for name in APPROACHES:
            a = data["approaches"][name]
            queue = [(x * width, y * height) for x, y in a["queue"]]
            p, q = [(x * width, y * height) for x, y in a["stopline"]]
            # The queue side is wherever the middle of the queue polygon sits.
            q_side = side(polygon_centroid(queue), p, q) or 1
            self.approaches[name] = {"queue": queue, "stopline": (p, q), "queue_side": q_side}
            all_pts += queue + [p, q]
        self.crop = self._square_crop(all_pts, crop_margin)
        self.road = self._road_polygons()

    def _square_crop(self, pts, margin):
        """Square box around all marked points, so YOLO only looks at the intersection."""
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        half = max(max(xs) - min(xs), max(ys) - min(ys)) / 2 + margin * self.width
        x1, y1 = max(0, int(cx - half)), max(0, int(cy - half))
        x2, y2 = min(self.width, int(cx + half)), min(self.height, int(cy + half))
        return x1, y1, x2, y2

    def _road_polygons(self):
        """Whole road area worked out from the marked lanes: each road (both lanes) + the junction.

        The marked waiting lane is the right-hand half of its road, and its stop line runs from the
        curb to the centre line (the end nearer the junction middle). Shifting the lane across by
        (centre end - curb end) gives the other half, so no extra clicking is needed.
        """
        lines = [a["stopline"] for a in self.approaches.values()]
        mx = sum(p[0] + q[0] for p, q in lines) / (2 * len(lines))
        my = sum(p[1] + q[1] for p, q in lines) / (2 * len(lines))

        def d2(pt):
            return (pt[0] - mx) ** 2 + (pt[1] - my) ** 2

        polys, junction = [], []
        for a in self.approaches.values():
            p, q = a["stopline"]
            curb, centre = (p, q) if d2(p) > d2(q) else (q, p)
            vx, vy = centre[0] - curb[0], centre[1] - curb[1]
            polys.append(convex_hull(a["queue"] + [(x + vx, y + vy) for x, y in a["queue"]]))
            junction += [p, q, (p[0] + vx, p[1] + vy), (q[0] + vx, q[1] + vy)]
        return polys + [convex_hull(junction)]

    def on_road(self, pt, margin=0.02):
        """True if pt (e.g. a box centre) is on a road. margin = fraction of frame width of slack."""
        return on_any_polygon(pt, self.road, margin * self.width)
