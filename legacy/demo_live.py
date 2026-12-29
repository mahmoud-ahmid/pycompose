from pycompose import State, Column, Row, Text, Button, run

count = State(0)

def app():
    with Column(gap=16, padding=20, width=360, height=800, bg_color="#0F172AFF"):
        Text("PyCompose Live", font_size=26, color="#38BDF8FF", width=320, height=44)
        Text(f"العدد الحالي: {count.value}", font_size=22, width=320, height=40)
        with Row(gap=12, width=320, height=52):
            Button("زيادة +1", on_click=lambda: count.set(count.value + 1), width=154, height=52, bg_color="#6366F1FF")
            Button("تصفير", on_click=lambda: count.set(0), width=154, height=52, bg_color="#DC2626FF")

if __name__ == "__main__":
    run(app)
