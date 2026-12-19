from __future__ import annotations

import math
import time
from dataclasses import dataclass

try:
    import tkinter as tk
except ImportError:
    tk = None

MAX_PITCH = 30.0
MAX_ROLL = 60.0
PITCH_SPEED = 18.0
ROLL_SPEED = 50.0

Point = tuple[float, float]


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


@dataclass
class Attitude:
    pitch: float = 0.0
    roll: float = 0.0

    def update(self, elapsed: float, pitch_input: int = 0, roll_input: int = 0) -> None:
        if elapsed <= 0:
            return
        self.pitch = clamp(
            self.pitch + pitch_input * PITCH_SPEED * elapsed,
            -MAX_PITCH,
            MAX_PITCH,
        )
        self.roll = clamp(
            self.roll + roll_input * ROLL_SPEED * elapsed,
            -MAX_ROLL,
            MAX_ROLL,
        )

    def reset(self) -> None:
        self.pitch = 0.0
        self.roll = 0.0


def rotate_point(point: Point, angle_degrees: float) -> Point:
    angle = math.radians(angle_degrees)
    cosine = math.cos(angle)
    sine = math.sin(angle)
    x, y = point
    return x * cosine - y * sine, x * sine + y * cosine


def circle_polygon(radius: float, segments: int = 180) -> list[Point]:
    return [
        (
            radius * math.cos(2 * math.pi * index / segments),
            radius * math.sin(2 * math.pi * index / segments),
        )
        for index in range(segments)
    ]


def clip_half_plane(points: list[Point], offset: float, keep_above: bool) -> list[Point]:
    if not points:
        return []

    def inside(point: Point) -> bool:
        if keep_above:
            return point[1] <= offset
        return point[1] >= offset

    def intersection(start: Point, end: Point) -> Point:
        delta_y = end[1] - start[1]
        if abs(delta_y) < 1e-12:
            return end[0], offset
        ratio = (offset - start[1]) / delta_y
        return start[0] + ratio * (end[0] - start[0]), offset

    result = []
    previous = points[-1]
    previous_inside = inside(previous)
    for current in points:
        current_inside = inside(current)
        if current_inside != previous_inside:
            result.append(intersection(previous, current))
        if current_inside:
            result.append(current)
        previous = current
        previous_inside = current_inside
    return result


def clip_segment_to_circle(start: Point, end: Point, radius: float) -> tuple[Point, Point] | None:
    delta_x = end[0] - start[0]
    delta_y = end[1] - start[1]
    quadratic = delta_x * delta_x + delta_y * delta_y
    if quadratic < 1e-12:
        return None
    linear = 2 * (start[0] * delta_x + start[1] * delta_y)
    constant = start[0] * start[0] + start[1] * start[1] - radius * radius
    discriminant = linear * linear - 4 * quadratic * constant
    if discriminant < 0:
        return None
    root = math.sqrt(max(0.0, discriminant))
    first = (-linear - root) / (2 * quadratic)
    second = (-linear + root) / (2 * quadratic)
    lower = max(0.0, min(first, second))
    upper = min(1.0, max(first, second))
    if lower > upper:
        return None
    return (
        (start[0] + lower * delta_x, start[1] + lower * delta_y),
        (start[0] + upper * delta_x, start[1] + upper * delta_y),
    )


def flatten(points: list[Point]) -> list[float]:
    return [coordinate for point in points for coordinate in point]


class HorizonApp:
    def __init__(self, root) -> None:
        if tk is None:
            raise RuntimeError("Tkinter est requis pour afficher l’horizon artificiel.")
        self.root = root
        self.root.title("Horizon artificiel")
        self.root.geometry("960x720")
        self.root.minsize(640, 480)
        self.root.configure(background="#0b0f14")
        self.canvas = tk.Canvas(root, background="#0b0f14", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.attitude = Attitude()
        self.pressed: set[str] = set()
        self.last_frame = time.monotonic()
        self.running = True
        self.root.bind("<KeyPress>", self.on_key_press)
        self.root.bind("<KeyRelease>", self.on_key_release)
        self.root.bind("<FocusOut>", self.on_focus_out)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.canvas.bind("<Configure>", lambda _event: self.draw())
        self.canvas.focus_set()
        self.draw()
        self.frame()

    def on_key_press(self, event) -> str | None:
        if event.keysym == "Escape":
            self.close()
            return "break"
        if event.keysym in {"Up", "Down", "Left", "Right"}:
            self.pressed.add(event.keysym)
            return "break"
        if event.keysym in {"r", "R"}:
            self.attitude.reset()
            self.pressed.clear()
            self.draw()
            return "break"
        return None

    def on_key_release(self, event) -> str | None:
        if event.keysym in {"Up", "Down", "Left", "Right"}:
            self.pressed.discard(event.keysym)
            return "break"
        return None

    def on_focus_out(self, _event) -> None:
        self.pressed.clear()

    def close(self) -> None:
        self.running = False
        self.root.destroy()

    def frame(self) -> None:
        if not self.running:
            return
        now = time.monotonic()
        elapsed = min(now - self.last_frame, 0.05)
        self.last_frame = now
        pitch_input = int("Up" in self.pressed) - int("Down" in self.pressed)
        roll_input = int("Right" in self.pressed) - int("Left" in self.pressed)
        self.attitude.update(elapsed, pitch_input, roll_input)
        self.draw()
        self.root.after(16, self.frame)

    def place(self, point: Point, center: Point, roll_angle: float) -> Point:
        rotated = rotate_point(point, roll_angle)
        return center[0] + rotated[0], center[1] + rotated[1]

    def draw_local_line(
        self,
        start: Point,
        end: Point,
        center: Point,
        roll_angle: float,
        **options,
    ) -> None:
        points = [self.place(start, center, roll_angle), self.place(end, center, roll_angle)]
        self.canvas.create_line(flatten(points), **options)

    def draw(self) -> None:
        self.canvas.delete("all")
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width < 2 or height < 2:
            return
        center = width / 2, height * 0.45
        radius = min(width * 0.36, height * 0.34)
        scale_radius = radius + 20
        self.canvas.create_oval(
            center[0] - radius - 30,
            center[1] - radius - 30,
            center[0] + radius + 30,
            center[1] + radius + 30,
            fill="#1b222b",
            outline="#3a4654",
            width=2,
        )
        self.canvas.create_oval(
            center[0] - radius - 10,
            center[1] - radius - 10,
            center[0] + radius + 10,
            center[1] + radius + 10,
            fill="#0d1117",
            outline="#667386",
            width=2,
        )
        roll_angle = -self.attitude.roll
        pitch_offset = self.attitude.pitch * radius / 32
        circle = circle_polygon(radius)
        sky = clip_half_plane(circle, pitch_offset, keep_above=True)
        ground = clip_half_plane(circle, pitch_offset, keep_above=False)
        if len(ground) >= 3:
            points = [self.place(point, center, roll_angle) for point in ground]
            self.canvas.create_polygon(flatten(points), fill="#92552f", outline="")
        if len(sky) >= 3:
            points = [self.place(point, center, roll_angle) for point in sky]
            self.canvas.create_polygon(flatten(points), fill="#2f80c3", outline="")
        half_chord = math.sqrt(max(0.0, radius * radius - pitch_offset * pitch_offset))
        self.draw_local_line(
            (-half_chord, pitch_offset),
            (half_chord, pitch_offset),
            center,
            roll_angle,
            fill="#f4f7fb",
            width=3,
        )
        label_size = max(8, int(radius * 0.045))
        for mark in (-20, -10, 10, 20):
            y = (self.attitude.pitch - mark) * radius / 32
            half_width = radius * (0.28 if abs(mark) == 10 else 0.22)
            gap = radius * 0.07
            dash = (5, 4) if mark < 0 else None
            for start, end in (
                ((-half_width, y), (-gap, y)),
                ((gap, y), (half_width, y)),
            ):
                clipped = clip_segment_to_circle(start, end, radius * 0.96)
                if clipped is not None:
                    options = {
                        "fill": "#f4f7fb",
                        "width": 2,
                    }
                    if dash is not None:
                        options["dash"] = dash
                    self.draw_local_line(*clipped, center, roll_angle, **options)
            label = half_width + 14, y
            if math.hypot(*label) < radius - 14:
                x, y_screen = self.place(label, center, roll_angle)
                self.canvas.create_text(
                    x,
                    y_screen,
                    text=str(mark),
                    fill="#f4f7fb",
                    font=("Helvetica", label_size),
                )
        for angle in range(-60, 61, 10):
            radians = math.radians(-90 + angle)
            major = angle % 30 == 0
            inner_radius = scale_radius - (13 if major else 8)
            start = (
                center[0] + inner_radius * math.cos(radians),
                center[1] + inner_radius * math.sin(radians),
            )
            end = (
                center[0] + scale_radius * math.cos(radians),
                center[1] + scale_radius * math.sin(radians),
            )
            self.canvas.create_line(
                flatten([start, end]),
                fill="#d5dde7" if major else "#8390a2",
                width=2 if major else 1,
            )
        pointer_angle = math.radians(-90 + self.attitude.roll)
        pointer_start = (
            center[0] + (scale_radius - 14) * math.cos(pointer_angle),
            center[1] + (scale_radius - 14) * math.sin(pointer_angle),
        )
        pointer_end = (
            center[0] + (scale_radius + 7) * math.cos(pointer_angle),
            center[1] + (scale_radius + 7) * math.sin(pointer_angle),
        )
        self.canvas.create_line(
            flatten([pointer_start, pointer_end]),
            fill="#ffb000",
            width=4,
        )
        self.canvas.create_line(
            center[0],
            center[1] - scale_radius - 15,
            center[0],
            center[1] - scale_radius - 5,
            fill="#f4f7fb",
            width=2,
        )
        wing_y = center[1]
        for direction in (-1, 1):
            points = [
                (
                    center[0] + direction * radius * 0.32,
                    wing_y + radius * 0.035,
                ),
                (center[0] + direction * radius * 0.17, wing_y),
                (center[0] + direction * radius * 0.07, wing_y),
            ]
            self.canvas.create_line(flatten(points), fill="#111820", width=9, joint="curve")
            self.canvas.create_line(flatten(points), fill="#ffd166", width=4, joint="curve")
        self.canvas.create_oval(
            center[0] - 5,
            center[1] - 5,
            center[0] + 5,
            center[1] + 5,
            fill="#ffd166",
            outline="",
        )
        readout_y = center[1] + radius + 52
        readout_size = max(10, int(radius * 0.06))
        self.canvas.create_text(
            center[0],
            readout_y,
            text=(
                f"TANGAGE {self.attitude.pitch:+05.1f}°   "
                f"ROULIS {self.attitude.roll:+06.1f}°"
            ),
            fill="#d5dde7",
            font=("Helvetica", readout_size),
        )
        self.canvas.create_text(
            center[0],
            height - 22,
            text="↑/↓ TANGAGE   ←/→ ROULIS   R RÉINITIALISER   ÉCHAP QUITTER",
            fill="#8390a2",
            font=("Helvetica", 10),
        )


def main() -> None:
    if tk is None:
        raise SystemExit("Tkinter est requis. Installez le support Tkinter de Python 3.")
    root = tk.Tk()
    HorizonApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
