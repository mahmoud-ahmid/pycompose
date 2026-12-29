from pycompose import State, Column, Row, Text, Button, render, click

count = State(0)

def app():
    with Column(gap=16, padding=20, width=360, height=800, bg_color="#0F172AFF"):
        Text(f"العدد: {count.value}", font_size=24, width=320, height=44)
        with Row(gap=12, width=320, height=48):
            Button("زيادة +1", on_click=lambda: count.set(count.value + 1), width=154, height=48)
            Button("تصفير", on_click=lambda: count.set(0), width=154, height=48, bg_color="#DC2626FF")

f1 = render(app)
print("FRAME 1 -> patches:", len(f1["patches"]))
for n in f1["nodes"]:
    print(f"  #{n['id']} {n['kind']} ({n['text']}) @ x={n['rect']['x']:.0f} y={n['rect']['y']:.0f} {n['rect']['width']:.0f}x{n['rect']['height']:.0f}")

click(4)
f2 = render(app)
print("FRAME 2 -> patches:", len(f2["patches"]))
for p in f2["patches"]:
    print(f"  PATCH {p['op']} #{p['id']} -> {p['node']['text'] if p['node'] else ''}")
