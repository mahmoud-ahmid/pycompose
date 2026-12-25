import json


class Engine:
    """Pure-Python compatible fallback matching the Rust PyO3 + Taffy Engine API.
    Used automatically when the host Python cannot load libpython3.14.so
    (for example PyStudio python3.14t free-threaded builds or other Python versions).
    """

    def __init__(self):
        self.nodes = {}
        self.order = []
        self.children = {}
        self.root_id = None
        self.next_id = 1
        self.prev_snapshot = {}
        self.frame_version = 0

    def has_gpu_backend(self):
        return False

    def engine_name(self):
        return "pure-python-fallback"

    def begin_frame(self):
        self.prev_snapshot = dict(self.nodes)
        self.nodes.clear()
        self.order.clear()
        self.children.clear()
        self.root_id = None
        self.next_id = 1

    def add_node(
        self,
        kind,
        text="",
        parent=None,
        flex_direction="column",
        gap=8.0,
        padding=0.0,
        width=None,
        height=None,
        bg_color="#00000000",
        text_color="#FFFFFFFF",
        corner_radius=0.0,
        font_size=16.0,
    ):
        nid = self.next_id
        self.next_id += 1
        if self.root_id is None:
            self.root_id = nid
        self.nodes[nid] = {
            "id": nid,
            "kind": kind,
            "text": text,
            "parent": parent,
            "style": {
                "flex_direction": flex_direction.lower(),
                "gap": float(gap),
                "padding": float(padding),
                "width": float(width) if width is not None else None,
                "height": float(height) if height is not None else None,
                "bg_color": bg_color,
                "text_color": text_color,
                "corner_radius": float(corner_radius),
                "font_size": float(font_size),
            },
            "rect": {"x": 0.0, "y": 0.0, "width": 0.0, "height": 0.0},
        }
        self.order.append(nid)
        if parent is not None:
            self.children.setdefault(parent, []).append(nid)
        return nid

    def _layout_node(self, nid, x, y, avail_w, avail_h):
        node = self.nodes[nid]
        st = node["style"]
        pad = st["padding"]
        gap = st["gap"]
        kids = self.children.get(nid, [])
        is_row = st["flex_direction"] == "row"

        w = st["width"] if st["width"] is not None else avail_w
        h = st["height"] if st["height"] is not None else avail_h
        node["rect"] = {"x": x, "y": y, "width": w, "height": h}

        cx = x + pad
        cy = y + pad
        inner_w = max(0.0, w - 2.0 * pad)
        inner_h = max(0.0, h - 2.0 * pad)

        for kid in kids:
            self._layout_node(kid, cx, cy, inner_w, inner_h)
            kr = self.nodes[kid]["rect"]
            if is_row:
                cx += kr["width"] + gap
            else:
                cy += kr["height"] + gap

    def commit_layout(self, viewport_w, viewport_h):
        if self.root_id is None:
            return json.dumps({"version": 0, "nodes": [], "patches": []})

        self._layout_node(self.root_id, 0.0, 0.0, float(viewport_w), float(viewport_h))

        patches = []
        for nid in self.order:
            cur = self.nodes[nid]
            prev = self.prev_snapshot.get(nid)
            if prev is None:
                patches.append({"op": "add", "id": nid, "node": cur})
            elif prev != cur:
                patches.append({"op": "update", "id": nid, "node": cur})
        for old_id in self.prev_snapshot:
            if old_id not in self.nodes:
                patches.append({"op": "remove", "id": old_id, "node": None})

        self.frame_version += 1
        ordered = [self.nodes[nid] for nid in self.order]
        return json.dumps({
            "version": self.frame_version,
            "nodes": ordered,
            "patches": patches,
        })
