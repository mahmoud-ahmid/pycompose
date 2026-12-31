"""Combined Android GPU game + UI demo (no WebView, no HTTP)."""
from pycompose import Button, Color, Event, GameApp, Label, Rect, Scene, Slider


class BounceDemo(Scene):
    def on_enter(self, app: GameApp) -> None:
        w, h = app.size()
        self.bx, self.by = w * 0.5, h * 0.35
        self.vx, self.vy = 260.0, 320.0
        self.radius = 36.0
        self.score = 0
        self.speed_mul = 1.0
        self.speed_slider = Slider(value=0.5, on_change=lambda v: setattr(self, "speed_mul", 0.3 + v * 2.0))
        self.reset_btn = Button("Reset", on_click=self._reset, bg=Color.RED, height=68.0)

    def _reset(self) -> None:
        self.score = 0
        self.vx, self.vy = 260.0, 320.0

    def on_event(self, app: GameApp, ev: Event) -> None:
        if self.speed_slider.handle_event(ev):
            return
        if self.reset_btn.handle_event(ev):
            return
        if ev.type == Event.TOUCH_DOWN:
            self.bx, self.by = ev.x, ev.y
            self.score += 1

    def update(self, app: GameApp, dt: float) -> None:
        w, h = app.size()
        self.speed_slider.layout(Rect(32.0, h - 180.0, w - 64.0, 44.0))
        self.reset_btn.layout(Rect(32.0, h - 110.0, w - 64.0, 68.0))
        self.bx += self.vx * self.speed_mul * dt
        self.by += self.vy * self.speed_mul * dt
        if self.bx < self.radius or self.bx > w - self.radius:
            self.vx = -self.vx
            self.bx = max(self.radius, min(w - self.radius, self.bx))
        if self.by < self.radius or self.by > h - 220.0:
            self.vy = -self.vy
            self.by = max(self.radius, min(h - 220.0, self.by))

    def draw(self, app: GameApp, eng) -> None:
        eng.color(*Color.CYAN)
        eng.fill_circle(self.bx, self.by, self.radius)
        self.speed_slider.draw(eng, None)
        self.reset_btn.draw(eng, None)


if __name__ == "__main__":
    GameApp("PyCompose 0.4.0a1 Bounce").run(scene=BounceDemo())
