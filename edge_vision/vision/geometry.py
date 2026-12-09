"""Pure geometry helpers (no OpenCV), so they are easy to unit test."""


def point_in_polygon(pt, poly):
    """Ray casting. pt = (x, y); poly = [(x, y), ...] with 3+ points."""
    x, y = pt
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y):
            x_cross = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x < x_cross:
                inside = not inside
        j = i
    return inside


def side(pt, a, b):
    """Which side of line a->b the point is on: +1, -1, or 0 (on the line)."""
    v = (b[0] - a[0]) * (pt[1] - a[1]) - (b[1] - a[1]) * (pt[0] - a[0])
    return (v > 0) - (v < 0)


def segments_intersect(p1, p2, a, b):
    """True if segment p1-p2 crosses segment a-b (touching counts)."""
    d1, d2 = side(p1, a, b), side(p2, a, b)
    d3, d4 = side(a, p1, p2), side(b, p1, p2)
    if d1 != d2 and d3 != d4:
        return True

    def on_seg(p, q, r):
        return min(p[0], r[0]) <= q[0] <= max(p[0], r[0]) and min(p[1], r[1]) <= q[1] <= max(p[1], r[1])

    return ((d1 == 0 and on_seg(a, p1, b)) or (d2 == 0 and on_seg(a, p2, b))
            or (d3 == 0 and on_seg(p1, a, p2)) or (d4 == 0 and on_seg(p1, b, p2)))


def crossed_stop_line(prev, cur, a, b, queue_side):
    """True only when a vehicle moves from the queue side of stop line a-b to the other side.

    Reversing back over the line, or moving along it, does not count.
    """
    if prev is None:
        return False
    return (side(prev, a, b) == queue_side and side(cur, a, b) == -queue_side
            and segments_intersect(prev, cur, a, b))


def polygon_centroid(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def is_real_vehicle_box(box, region, frame_area, min_area=0.0018, edge_px=2):
    """False for boxes that are almost never a toy vehicle on the road.

    box / region = (x1, y1, x2, y2) in pixels; region = the part of the frame YOLO looked at.
    - smaller than min_area (fraction of the frame): logos, road dashes, specks
    - touching the region edge: something cut off by the picture border (building, laptop)
    """
    x1, y1, x2, y2 = box
    if (x2 - x1) * (y2 - y1) < min_area * frame_area:
        return False
    if edge_px is not None and edge_px >= 0:
        rx1, ry1, rx2, ry2 = region
        if x1 <= rx1 + edge_px or y1 <= ry1 + edge_px or x2 >= rx2 - edge_px or y2 >= ry2 - edge_px:
            return False
    return True


def convex_hull(points):
    """Smallest convex polygon around the points (monotone chain), counter-clockwise."""
    pts = sorted(set((float(x), float(y)) for x, y in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def distance_to_polygon_edge(pt, poly):
    """Shortest distance from pt to the outline of poly."""
    best = float("inf")
    px, py = pt
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
        cx, cy = ax + t * dx, ay + t * dy
        best = min(best, ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5)
    return best


def on_any_polygon(pt, polys, margin=0.0):
    """True if pt is inside any polygon, or within margin pixels of one."""
    for poly in polys:
        if point_in_polygon(pt, poly):
            return True
        if margin > 0 and distance_to_polygon_edge(pt, poly) <= margin:
            return True
    return False
