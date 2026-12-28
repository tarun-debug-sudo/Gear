import math
import time
from dataclasses import dataclass

BACKGROUND = "#101018"
PRESSURE_ANGLE = math.radians(20.0)
SHAPE_OFFSET = math.pi / 2.0
ASSEMBLY_Y = -30.0
SNAP_RADIUS = 45.0
SCATTERED = [(-320.0, 170.0), (310.0, 170.0), (0.0, -160.0)]


@dataclass(frozen=True)
class GearSpec:
    name: str
    teeth: int
    module: float
    fill: str
    outline: str
    hub: str

    @property
    def pitch_radius(self):
        return self.module * self.teeth / 2.0

    @property
    def tip_radius(self):
        return self.pitch_radius + self.module

    @property
    def root_radius(self):
        return self.pitch_radius - 1.25 * self.module

    @property
    def base_radius(self):
        return self.pitch_radius * math.cos(PRESSURE_ANGLE)


SPECS = (
    GearSpec("gear12", 12, 13.0, "#c0392b", "#5b1008", "#7a241a"),
    GearSpec("gear8", 8, 13.0, "#16a085", "#063d31", "#0e6b57"),
    GearSpec("gear16", 16, 13.0, "#d4a017", "#5c430a", "#8a6b12"),
)


def polar(radius, angle):
    return radius * math.cos(angle), radius * math.sin(angle)


def circle(radius, steps=120):
    return [polar(radius, math.tau * index / steps) for index in range(steps)]


def distance(first, second):
    return math.hypot(first[0] - second[0], first[1] - second[1])


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def involute(angle):
    return math.tan(angle) - angle


def tooth_half_angle(spec, radius):
    backlash = 0.04 * spec.module
    pitch_half_angle = math.pi / (2.0 * spec.teeth) - backlash / (2.0 * spec.pitch_radius)
    if radius <= spec.base_radius:
        return pitch_half_angle + involute(PRESSURE_ANGLE)
    local_pressure = math.acos(clamp(spec.base_radius / radius, -1.0, 1.0))
    return pitch_half_angle + involute(PRESSURE_ANGLE) - involute(local_pressure)


def tooth_polygon(spec, center_angle):
    start_radius = max(spec.root_radius, spec.base_radius)
    radii = [
        start_radius + (spec.tip_radius - start_radius) * index / 12.0
        for index in range(13)
    ]
    start_half_angle = tooth_half_angle(spec, start_radius)
    tip_half_angle = tooth_half_angle(spec, spec.tip_radius)
    points = []
    if start_radius > spec.root_radius + 0.000001:
        points.append(polar(spec.root_radius, center_angle - start_half_angle))
    points.extend(
        polar(radius, center_angle - tooth_half_angle(spec, radius))
        for radius in radii
    )
    for index in range(1, 5):
        angle = center_angle - tip_half_angle + 2.0 * tip_half_angle * index / 4.0
        points.append(polar(spec.tip_radius, angle))
    points.extend(
        polar(radius, center_angle + tooth_half_angle(spec, radius))
        for radius in reversed(radii[:-1])
    )
    if start_radius > spec.root_radius + 0.000001:
        points.append(polar(spec.root_radius, center_angle + start_half_angle))
    return points


def assembled_centers(specs):
    first_radius = specs[0].pitch_radius
    middle_radius = specs[1].pitch_radius
    last_radius = specs[2].pitch_radius
    return [
        (-(first_radius + middle_radius), ASSEMBLY_Y),
        (0.0, ASSEMBLY_Y),
        (middle_radius + last_radius, ASSEMBLY_Y),
    ]


def mesh_angle(driver_angle, driver, driven, driver_center, driven_center):
    center_angle = math.degrees(
        math.atan2(
            driven_center[1] - driver_center[1],
            driven_center[0] - driver_center[0],
        )
    )
    ratio = driver.teeth / driven.teeth
    driven_pitch = 360.0 / driven.teeth
    return center_angle + 180.0 - driven_pitch / 2.0 + ratio * (center_angle - driver_angle)


class GearApp:
    def __init__(self):
        import tkinter as tk
        import turtle
        from turtle import Shape

        self.tk = tk
        self.turtle = turtle
        self.Shape = Shape
        self.screen = turtle.Screen()
        self.screen.title("Realistic Drag-and-Drop Gear Train")
        self.screen.bgcolor(BACKGROUND)
        self.screen.setup(width=1000, height=700)
        self.screen.tracer(0)
        self.canvas = self.screen.getcanvas()
        self.centers = assembled_centers(SPECS)
        self.positions = [list(point) for point in SCATTERED]
        self.targets = [list(point) for point in SCATTERED]
        self.assembled = [False] * len(SPECS)
        self.all_assembled = False
        self.master_angle = 0.0
        self.angles = self.compute_angles()
        self.speed = 45.0
        self.running = False
        self.drag_index = None
        self.drag_offset = (0.0, 0.0)
        self.last_tick = time.monotonic()
        self.gears = []
        self.target_items = []
        self.create_target_markers()
        self.create_gears()
        self.create_controls()
        self.bind_mouse()
        self.update_assembly_state()
        self.apply_kinematics()

    def compute_angles(self):
        angles = [self.master_angle]
        for index in range(len(SPECS) - 1):
            angles.append(
                mesh_angle(
                    angles[-1],
                    SPECS[index],
                    SPECS[index + 1],
                    self.centers[index],
                    self.centers[index + 1],
                )
            )
        return angles

    def create_target_markers(self):
        for spec, (x, y) in zip(SPECS, self.centers):
            canvas_x = x
            canvas_y = -y
            radius = spec.tip_radius + 8.0
            oval = self.canvas.create_oval(
                canvas_x - radius,
                canvas_y - radius,
                canvas_x + radius,
                canvas_y + radius,
                outline="#46617a",
                width=2,
                dash=(5, 4),
            )
            label = self.canvas.create_text(
                canvas_x,
                canvas_y + radius + 16.0,
                text=f"{spec.teeth}T socket",
                fill="#8294a6",
                font=("Arial", 10),
            )
            self.target_items.append((oval, label))

    def create_gears(self):
        for index, spec in enumerate(SPECS):
            shape = self.Shape("compound")
            shape.addcomponent(circle(spec.root_radius), spec.fill, spec.outline)
            shape.addcomponent(
                circle(spec.root_radius * 0.78), BACKGROUND, spec.outline
            )
            hub_radius = max(spec.root_radius * 0.25, 12.0)
            spoke_count = 5 if spec.root_radius > 45.0 else 4
            for spoke_index in range(spoke_count):
                angle = SHAPE_OFFSET + math.tau * spoke_index / spoke_count
                inner_half_angle = math.radians(8.0)
                outer_half_angle = math.radians(4.0)
                spoke = [
                    polar(hub_radius * 0.85, angle - inner_half_angle),
                    polar(spec.root_radius * 0.84, angle - outer_half_angle),
                    polar(spec.root_radius * 0.84, angle + outer_half_angle),
                    polar(hub_radius * 0.85, angle + inner_half_angle),
                ]
                shape.addcomponent(spoke, spec.fill, spec.outline)
            shape.addcomponent(circle(hub_radius, 60), spec.hub, spec.outline)
            shape.addcomponent(
                circle(max(4.0, hub_radius * 0.35), 40), BACKGROUND, spec.outline
            )
            for tooth_index in range(spec.teeth):
                angle = SHAPE_OFFSET + math.tau * tooth_index / spec.teeth
                shape.addcomponent(
                    tooth_polygon(spec, angle), spec.fill, spec.outline
                )
            self.screen.register_shape(spec.name, shape)
            gear = self.turtle.Turtle(shape=spec.name)
            gear.penup()
            gear.speed(0)
            gear.goto(self.positions[index])
            gear.setheading(self.angles[index])
            self.gears.append(gear)

    def create_controls(self):
        bar = self.tk.Frame(self.canvas.master, bg="#1c1c26")
        bar.place(x=10, y=10)
        controls = [
            ("Start", self.start, "#2E7D32"),
            ("Stop", self.stop, "#C62828"),
            ("Assemble", self.assemble, "#1565C0"),
            ("Disassemble", self.disassemble, "#6A1B9A"),
            ("Faster", self.faster, "#455A64"),
            ("Slower", self.slower, "#455A64"),
            ("Quit", self.quit_all, "#444444"),
        ]
        for label, command, color in controls:
            button = self.tk.Button(
                bar,
                text=label,
                command=command,
                bg=color,
                fg="white",
                font=("Arial", 11, "bold"),
                activebackground="#888888",
                relief=self.tk.FLAT,
                padx=12,
                pady=4,
            )
            button.pack(side=self.tk.LEFT, padx=4, pady=4)
            if label == "Start":
                self.start_button = button
        self.status = self.tk.Label(
            self.canvas.master,
            bg=BACKGROUND,
            fg="#d8d8e0",
            anchor="w",
            font=("Arial", 10),
        )
        self.status.place(x=12, y=662, width=970, height=24)

    def bind_mouse(self):
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)

    def event_position(self, event):
        return (
            self.canvas.canvasx(event.x),
            -self.canvas.canvasy(event.y),
        )

    def on_press(self, event):
        point = self.event_position(event)
        selected = None
        for index, spec in enumerate(SPECS):
            current_distance = distance(point, self.positions[index])
            if current_distance <= spec.tip_radius:
                score = current_distance / spec.tip_radius
                if selected is None or score < selected[0]:
                    selected = score, index
        if selected is None:
            return
        self.drag_index = selected[1]
        self.running = False
        gear_position = self.positions[self.drag_index]
        self.drag_offset = (
            gear_position[0] - point[0],
            gear_position[1] - point[1],
        )
        self.highlight_target(self.drag_index, True)
        self.update_status()

    def on_drag(self, event):
        if self.drag_index is None:
            return
        point = self.event_position(event)
        spec = SPECS[self.drag_index]
        x = clamp(
            point[0] + self.drag_offset[0],
            -500.0 + spec.tip_radius + 10.0,
            500.0 - spec.tip_radius - 10.0,
        )
        y = clamp(
            point[1] + self.drag_offset[1],
            -350.0 + spec.tip_radius + 45.0,
            350.0 - spec.tip_radius - 65.0,
        )
        self.positions[self.drag_index] = [x, y]
        near_target = distance((x, y), self.centers[self.drag_index]) <= SNAP_RADIUS
        self.highlight_target(self.drag_index, near_target)
        self.apply_kinematics()
        self.screen.update()

    def on_release(self, event):
        if self.drag_index is None:
            return
        self.on_drag(event)
        index = self.drag_index
        if distance(self.positions[index], self.centers[index]) <= SNAP_RADIUS:
            self.positions[index] = list(self.centers[index])
            self.targets[index] = list(self.centers[index])
        else:
            self.targets[index] = list(self.positions[index])
        self.drag_index = None
        self.reset_target_highlights()
        self.update_assembly_state()
        self.apply_kinematics()
        self.screen.update()
        self.update_status()

    def highlight_target(self, selected, active):
        for index, (oval, label) in enumerate(self.target_items):
            highlighted = index == selected and active
            self.canvas.itemconfigure(
                oval,
                outline="#57d98e" if highlighted else "#46617a",
                width=3 if highlighted else 2,
            )
            self.canvas.itemconfigure(
                label, fill="#57d98e" if highlighted else "#8294a6"
            )

    def reset_target_highlights(self):
        for oval, label in self.target_items:
            self.canvas.itemconfigure(oval, outline="#46617a", width=2)
            self.canvas.itemconfigure(label, fill="#8294a6")

    def update_assembly_state(self):
        self.assembled = [
            distance(position, center) <= 2.0
            for position, center in zip(self.positions, self.centers)
        ]
        self.all_assembled = all(self.assembled)
        if not self.all_assembled:
            self.running = False
        if hasattr(self, "start_button"):
            self.start_button.config(
                state=self.tk.NORMAL if self.all_assembled else self.tk.DISABLED
            )
        self.update_status()

    def update_status(self):
        if not hasattr(self, "status"):
            return
        if self.drag_index is not None:
            text = (
                f"Dragging {SPECS[self.drag_index].teeth}T gear - "
                "release near the highlighted socket"
            )
        elif self.all_assembled:
            state = "Running" if self.running else "Ready"
            text = (
                f"{state} - 12T -> 8T -> 16T - "
                f"speed {self.speed:.0f} deg/s"
            )
        else:
            text = (
                f"{sum(self.assembled)}/3 gears seated - drag gears into dashed "
                f"sockets or press Assemble - speed {self.speed:.0f} deg/s"
            )
        self.status.config(text=text)

    def apply_kinematics(self):
        self.angles = self.compute_angles()
        for gear, angle, position in zip(self.gears, self.angles, self.positions):
            gear.setheading(angle)
            gear.goto(position)

    def animate(self):
        now = time.monotonic()
        elapsed = min(now - self.last_tick, 0.05)
        self.last_tick = now
        if self.running and self.all_assembled and self.drag_index is None:
            self.master_angle = (self.master_angle + self.speed * elapsed) % 360.0
        if self.drag_index is None:
            factor = 1.0 - math.exp(-12.0 * elapsed)
            for index in range(len(SPECS)):
                dx = self.targets[index][0] - self.positions[index][0]
                dy = self.targets[index][1] - self.positions[index][1]
                if abs(dx) + abs(dy) < 0.05:
                    self.positions[index] = list(self.targets[index])
                else:
                    self.positions[index][0] += dx * factor
                    self.positions[index][1] += dy * factor
        self.update_assembly_state()
        self.apply_kinematics()
        self.screen.update()
        self.screen.ontimer(self.animate, 20)

    def start(self):
        if self.all_assembled:
            self.running = True
            self.last_tick = time.monotonic()
            self.update_status()

    def stop(self):
        self.running = False
        self.update_status()

    def assemble(self):
        self.running = False
        self.targets = [list(point) for point in self.centers]
        self.update_status()

    def disassemble(self):
        self.running = False
        self.targets = [list(point) for point in SCATTERED]
        self.update_status()

    def faster(self):
        self.speed = min(self.speed * 1.25, 720.0)
        self.update_status()

    def slower(self):
        self.speed = max(self.speed / 1.25, 5.0)
        self.update_status()

    def quit_all(self):
        self.screen.bye()

    def run(self):
        self.animate()
        self.screen.mainloop()


def main():
    try:
        app = GearApp()
    except ImportError as error:
        raise SystemExit(f"Tkinter is required to run this program: {error}")
    app.run()


if __name__ == "__main__":
    main()
