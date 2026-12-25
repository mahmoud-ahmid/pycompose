class TermuxGUIBackend:
    name = "termux-gui"

    def run(self, render_fn, click_fn, width=360, height=800, input_fn=None):
        import termuxgui as tg

        def hex_to_int(h):
            s = h.lstrip("#")
            if len(s) == 6:
                return int("FF" + s, 16)
            if len(s) == 8:
                return int(s[6:8] + s[0:6], 16)
            return 0xFFFFFFFF

        with tg.Connection() as conn:
            activity = tg.Activity(conn)
            widgets = {}

            def rebuild():
                frame = render_fn(width, height)
                root_layout = tg.LinearLayout(activity, vertical=True)
                containers = {None: root_layout}
                widgets.clear()

                for n in frame["nodes"]:
                    parent_view = containers.get(n["parent"], root_layout)
                    kind = n["kind"]
                    style = n["style"]
                    if kind in ("Column", "Row", "Card", "Box"):
                        layout = tg.LinearLayout(
                            activity,
                            parent=parent_view,
                            vertical=(kind != "Row"),
                        )
                        if style["bg_color"] != "#00000000":
                            layout.setbackgroundcolor(hex_to_int(style["bg_color"]))
                        containers[n["id"]] = layout
                    elif kind in ("Text", "Badge"):
                        tv = tg.TextView(activity, n["text"], parent=parent_view)
                        tv.settextsize(int(style["font_size"]))
                        tv.settextcolor(hex_to_int(style["text_color"]))
                        widgets[n["id"]] = tv
                    elif kind == "Button":
                        btn = tg.Button(activity, n["text"], parent=parent_view)
                        btn.setbackgroundcolor(hex_to_int(style["bg_color"]))
                        btn.settextcolor(hex_to_int(style["text_color"]))
                        widgets[n["id"]] = btn
                    elif kind == "TextInput":
                        et = tg.EditText(activity, n["text"], parent=parent_view)
                        et.settextcolor(hex_to_int(style["text_color"]))
                        widgets[n["id"]] = et

            rebuild()

            for ev in conn.events():
                if ev.type == tg.Event.destroy:
                    break
                if ev.type == tg.Event.click:
                    for nid, w in widgets.items():
                        if ev.value.get("id") == w.id:
                            if click_fn(nid):
                                frame = render_fn(width, height)
                                for p in frame["patches"]:
                                    if p["op"] == "update" and p["node"] and p["id"] in widgets:
                                        w_target = widgets[p["id"]]
                                        if hasattr(w_target, "settext"):
                                            w_target.settext(p["node"]["text"])
                            break
                elif ev.type == tg.Event.text and input_fn:
                    for nid, w in widgets.items():
                        if ev.value.get("id") == w.id:
                            input_fn(nid, ev.value.get("text", ""))
                            break
