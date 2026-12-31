"""GPU UI widgets: Widget, Column, Row, Card, Label, Button, ProgressBar, Slider, and UIApp."""

from __future__ import annotations

from typing import Callable, Optional

from .game import Color, RGBA, Rect
from .native import Event, NativeEngine


class Widget:
    def __init__(
        self,
        width: Optional[float] = None,
        height: Optional[float] = None,
        weight: float = 0.0,
        padding: float = 0.0,
        bg: Optional[RGBA] = None,
    ) -> None:
        self.pref_w = width
        self.pref_h = height
        self.weight = weight
        self.padding = padding
        self.bg = bg
        self.bounds = Rect(0.0, 0.0, 0.0, 0.0)

    def layout(self, rect: Rect) -> None:
        """Assign this widget's bounding rectangle (x, y, w, h)."""
        self.bounds = rect

    def handle_event(self, ev: Event) -> bool:
        """Handle a touch/system Event. Return True if consumed."""
        return False

    def draw(self, eng: NativeEngine, font_id: Optional[int]) -> None:
        """Draw this widget onto eng using font_id as pixel text size."""
        if self.bg:
            eng.color(*self.bg)
            eng.fill_rect(self.bounds.x, self.bounds.y, self.bounds.w, self.bounds.h)


class Column(Widget):
    def __init__(
        self,
        children: list[Widget],
        gap: float = 12.0,
        padding: float = 16.0,
        bg: Optional[RGBA] = None,
        weight: float = 1.0,
    ) -> None:
        super().__init__(padding=padding, bg=bg, weight=weight)
        self.children = children
        self.gap = gap

    def layout(self, rect: Rect) -> None:
        super().layout(rect)
        if not self.children:
            return
        inner_x = rect.x + self.padding
        inner_y = rect.y + self.padding
        inner_w = max(0.0, rect.w - self.padding * 2)
        inner_h = max(0.0, rect.h - self.padding * 2)
        total_gap = self.gap * (len(self.children) - 1)
        fixed_h = sum(c.pref_h for c in self.children if c.pref_h is not None)
        flex_sum = sum((c.weight if c.weight > 0 else 1.0) for c in self.children if c.pref_h is None)
        rem_h = max(0.0, inner_h - fixed_h - total_gap)

        cy = inner_y
        for c in self.children:
            ch = c.pref_h if c.pref_h is not None else rem_h * ((c.weight if c.weight > 0 else 1.0) / max(flex_sum, 1e-6))
            c.layout(Rect(inner_x, cy, inner_w, ch))
            cy += ch + self.gap

    def handle_event(self, ev: Event) -> bool:
        for c in reversed(self.children):
            if c.handle_event(ev):
                return True
        return False

    def draw(self, eng: NativeEngine, font_id: Optional[int]) -> None:
        super().draw(eng, font_id)
        for c in self.children:
            c.draw(eng, font_id)


class Row(Widget):
    def __init__(
        self,
        children: list[Widget],
        gap: float = 12.0,
        padding: float = 0.0,
        height: Optional[float] = None,
        bg: Optional[RGBA] = None,
        weight: float = 0.0,
    ) -> None:
        super().__init__(height=height, padding=padding, bg=bg, weight=weight)
        self.children = children
        self.gap = gap

    def layout(self, rect: Rect) -> None:
        super().layout(rect)
        if not self.children:
            return
        inner_x = rect.x + self.padding
        inner_y = rect.y + self.padding
        inner_w = max(0.0, rect.w - self.padding * 2)
        inner_h = max(0.0, rect.h - self.padding * 2)
        total_gap = self.gap * (len(self.children) - 1)
        fixed_w = sum(c.pref_w for c in self.children if c.pref_w is not None)
        flex_sum = sum((c.weight if c.weight > 0 else 1.0) for c in self.children if c.pref_w is None)
        rem_w = max(0.0, inner_w - fixed_w - total_gap)

        cx = inner_x
        for c in self.children:
            cw = c.pref_w if c.pref_w is not None else rem_w * ((c.weight if c.weight > 0 else 1.0) / max(flex_sum, 1e-6))
            c.layout(Rect(cx, inner_y, cw, inner_h))
            cx += cw + self.gap

    def handle_event(self, ev: Event) -> bool:
        for c in reversed(self.children):
            if c.handle_event(ev):
                return True
        return False

    def draw(self, eng: NativeEngine, font_id: Optional[int]) -> None:
        super().draw(eng, font_id)
        for c in self.children:
            c.draw(eng, font_id)


class Card(Column):
    def __init__(
        self,
        children: list[Widget],
        gap: float = 10.0,
        padding: float = 18.0,
        bg: RGBA = Color.SURFACE,
        height: Optional[float] = None,
        weight: float = 0.0,
    ) -> None:
        super().__init__(children=children, gap=gap, padding=padding, bg=bg, weight=weight)
        self.pref_h = height


class Label(Widget):
    def __init__(
        self,
        text: str,
        color: RGBA = Color.WHITE,
        height: float = 48.0,
    ) -> None:
        super().__init__(height=height)
        self.text = text
        self.color = color

    def draw(self, eng: NativeEngine, font_id: Optional[int]) -> None:
        super().draw(eng, font_id)
        if self.text:
            eng.color(*self.color)
            eng.draw_text(self.text, self.bounds.x, self.bounds.y + 8.0, float(font_id or 36))


class Button(Widget):
    def __init__(
        self,
        text: str,
        on_click: Optional[Callable[[], None]] = None,
        bg: RGBA = Color.BLUE,
        pressed_bg: RGBA = Color.CYAN,
        text_color: RGBA = Color.WHITE,
        height: float = 72.0,
        weight: float = 1.0,
    ) -> None:
        super().__init__(height=height, bg=bg, weight=weight)
        self.text = text
        self.on_click = on_click
        self.normal_bg = bg
        self.pressed_bg = pressed_bg
        self.text_color = text_color
        self._pressed_id: Optional[int] = None

    def handle_event(self, ev: Event) -> bool:
        if ev.type == Event.TOUCH_DOWN and self.bounds.contains(ev.x, ev.y):
            self._pressed_id = ev.id
            return True
        if ev.type == Event.TOUCH_UP and ev.id == self._pressed_id:
            self._pressed_id = None
            if self.bounds.contains(ev.x, ev.y) and self.on_click:
                self.on_click()
            return True
        return False

    def draw(self, eng: NativeEngine, font_id: Optional[int]) -> None:
        eng.color(*(self.pressed_bg if self._pressed_id is not None else self.normal_bg))
        eng.fill_rect(self.bounds.x, self.bounds.y, self.bounds.w, self.bounds.h)
        if self.text:
            eng.color(*self.text_color)
            eng.draw_text(self.text, self.bounds.x + 20.0, self.bounds.y + self.bounds.h * 0.25, float(font_id or 36))


class ProgressBar(Widget):
    def __init__(self, value: float = 0.5, height: float = 20.0, fg: RGBA = Color.GREEN, bg: RGBA = Color.DARK_BG) -> None:
        super().__init__(height=height, bg=bg)
        self.value = max(0.0, min(1.0, value))
        self.fg = fg

    def draw(self, eng: NativeEngine, font_id: Optional[int]) -> None:
        super().draw(eng, font_id)
        eng.color(*self.fg)
        eng.fill_rect(self.bounds.x, self.bounds.y, self.bounds.w * self.value, self.bounds.h)


class Slider(Widget):
    def __init__(
        self,
        value: float = 0.5,
        on_change: Optional[Callable[[float], None]] = None,
        height: float = 44.0,
        track_color: RGBA = Color.DARK_BG,
        fill_color: RGBA = Color.BLUE,
        thumb_color: RGBA = Color.WHITE,
    ) -> None:
        super().__init__(height=height)
        self.value = max(0.0, min(1.0, value))
        self.on_change = on_change
        self.track_color = track_color
        self.fill_color = fill_color
        self.thumb_color = thumb_color
        self._drag_id: Optional[int] = None

    def _update_from_x(self, px: float) -> None:
        v = (px - self.bounds.x) / max(self.bounds.w, 1.0)
        self.value = max(0.0, min(1.0, v))
        if self.on_change:
            self.on_change(self.value)

    def handle_event(self, ev: Event) -> bool:
        if ev.type == Event.TOUCH_DOWN and self.bounds.contains(ev.x, ev.y):
            self._drag_id = ev.id
            self._update_from_x(ev.x)
            return True
        if ev.type == Event.TOUCH_MOVE and ev.id == self._drag_id:
            self._update_from_x(ev.x)
            return True
        if ev.type == Event.TOUCH_UP and ev.id == self._drag_id:
            self._drag_id = None
            return True
        return False

    def draw(self, eng: NativeEngine, font_id: Optional[int]) -> None:
        cy = self.bounds.y + self.bounds.h * 0.5
        eng.color(*self.track_color)
        eng.fill_rect(self.bounds.x, cy - 5.0, self.bounds.w, 10.0)
        eng.color(*self.fill_color)
        eng.fill_rect(self.bounds.x, cy - 5.0, self.bounds.w * self.value, 10.0)
        eng.color(*self.thumb_color)
        eng.fill_circle(self.bounds.x + self.bounds.w * self.value, cy, 16.0)


class UIApp:
    def __init__(
        self,
        root: Widget,
        title: str = "PyCompose App",
        font_path: Optional[str] = None,
        font_size: int = 28,
        bg: RGBA = Color.DARK_BG,
    ) -> None:
        self.engine = NativeEngine()
        self.root = root
        self.title = title
        self.font_path = font_path
        self.font_size = font_size
        self.bg = bg
        self.font_id: Optional[int] = None

    def run(self) -> None:
        self.engine.init(title=self.title, fullscreen=True)
        self.font_id = int(self.font_size)
        w, h = self.engine.size()
        self.root.layout(Rect(0.0, 0.0, float(w), float(h)))
        running = True
        try:
            while running:
                for ev in self.engine.poll_events():
                    if ev.type == Event.QUIT:
                        running = False
                    elif ev.type == Event.RESIZE:
                        self.root.layout(Rect(0.0, 0.0, ev.x, ev.y))
                    else:
                        self.root.handle_event(ev)
                self.engine.clear(*self.bg)
                self.root.draw(self.engine, self.font_id)
                self.engine.present()
        finally:
            self.engine.quit()
