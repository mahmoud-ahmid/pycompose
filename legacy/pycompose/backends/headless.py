class HeadlessBackend:
    name = "headless"

    def run(self, render_fn, click_fn, width=360, height=800, input_fn=None):
        frame = render_fn(width, height)
        print(f"[PyCompose:{self.name}] version={frame['version']} nodes={len(frame['nodes'])} patches={len(frame['patches'])}")
        for n in frame["nodes"]:
            r = n["rect"]
            print(f"  #{n['id']} {n['kind']} ({n['text']}) @ ({r['x']:.0f},{r['y']:.0f}) {r['width']:.0f}x{r['height']:.0f}")
        return frame
