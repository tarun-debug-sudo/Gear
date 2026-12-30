import math
import time

IDLE_RPM = 800.0
MAX_RPM = 7500.0
REDLINE_RPM = 6500.0
MAX_SPEED_KMH = 240.0
BACKGROUND = "#000000"
RETRO_PANEL = "#3e2723"
RETRO_PANEL_EDGE = "#8d6e63"
RETRO_FACE = "#f5e6c8"
RETRO_TEXT = "#3e2723"
RETRO_NEEDLE = "#d84315"
RETRO_BEZEL = "#a1887f"
RETRO_AMBER = "#ffb300"
GEAR_RATIOS = {-1: 3.0, 0: 1.0, 1: 3.5, 2: 2.1, 3: 1.4, 4: 1.0, 5: 0.8, 6: 0.75}
VEHICLE_MASS = 1200.0
WHEEL_RADIUS = 0.32
FINAL_DRIVE = 3.9
DRIVETRAIN_EFFICIENCY = 0.9
ENGINE_INERTIA = 0.18
CLUTCH_CAPACITY = 350.0
AIR_DENSITY = 1.2
DRAG_COEFFICIENT = 0.32
FRONTAL_AREA = 2.2
ROLLING_RESISTANCE = 150.0
BRAKE_FORCE = 10000.0
TRACTION_CONTROL = 0.85
TORQUE_CURVE = (
    (800.0, 80.0),
    (2000.0, 160.0),
    (4000.0, 220.0),
    (5500.0, 150.0),
    (6500.0, 100.0),
    (7500.0, 60.0),
)
ARROW_GEAR_MOVES = {
    1: {"Right": 3, "Down": 2},
    2: {"Up": 1, "Right": 3},
    3: {"Left": 1, "Right": 5, "Down": 4},
    4: {"Up": 3, "Left": 2, "Right": 5, "Down": 0},
    5: {"Left": 3, "Down": 6},
    6: {"Up": 5, "Left": 4, "Right": -1},
    -1: {"Up": 5, "Left": 6},
    0: {"Up": 3, "Down": 4, "Left": 1, "Right": 5},
}

DRIVE_MODES = {
    "ECO": {
        "torque_factor": 0.7,
        "throttle_rate": 3.0,
        "shift_rpm": 3000.0,
        "top_speed_kmh": 140.0,
        "engine_brake": 1.4,
        "grip": 0.9,
        "color": "#2e7d32",
    },
    "NORMAL": {
        "torque_factor": 1.0,
        "throttle_rate": 6.0,
        "shift_rpm": 5500.0,
        "top_speed_kmh": 240.0,
        "engine_brake": 1.0,
        "grip": 1.0,
        "color": RETRO_AMBER,
    },
    "SPORT": {
        "torque_factor": 1.25,
        "throttle_rate": 9.0,
        "shift_rpm": 6300.0,
        "top_speed_kmh": 240.0,
        "engine_brake": 0.8,
        "grip": 1.1,
        "color": RETRO_NEEDLE,
    },
}


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def approach(current, target, maximum_delta):
    return current + clamp(target - current, -maximum_delta, maximum_delta)


def engine_torque(rpm):
    if rpm <= TORQUE_CURVE[0][0]:
        return TORQUE_CURVE[0][1]
    for (low_rpm, low_torque), (high_rpm, high_torque) in zip(
        TORQUE_CURVE, TORQUE_CURVE[1:]
    ):
        if rpm <= high_rpm:
            fraction = (rpm - low_rpm) / (high_rpm - low_rpm)
            return low_torque + (high_torque - low_torque) * fraction
    return TORQUE_CURVE[-1][1]


def engine_braking_torque(rpm):
    return 20.0 + rpm * 0.01


def format_time(seconds):
    minutes = int(seconds // 60)
    remaining = int(seconds % 60)
    return f"{minutes:02d}:{remaining:02d}"


class GameApp:
    def __init__(self):
        import tkinter as tk

        self.tk = tk
        self.root = tk.Tk()
        self.root.title("RPM Clutch Challenge")
        self.root.geometry("1000x900")
        self.root.configure(bg=BACKGROUND)
        bar = tk.Frame(self.root, bg=RETRO_PANEL)
        bar.pack(side="top", fill="x")
        tk.Label(
            bar,
            text="RPM Clutch Challenge",
            bg=RETRO_PANEL,
            fg=RETRO_FACE,
            font=("Arial", 12, "bold"),
        ).pack(side="left", padx=6, pady=6)
        tk.Button(
            bar, text="Reset", command=self.reset_game, bg=RETRO_BEZEL, fg=RETRO_TEXT
        ).pack(side="left", padx=6, pady=6)
        tk.Button(
            bar, text="Quit", command=self.quit_all, bg="#6d4c41", fg=RETRO_FACE
        ).pack(side="left", padx=6, pady=6)
        self.create_controls()
        self.status = tk.Label(
            self.root, bg=BACKGROUND, fg=RETRO_AMBER, anchor="w", font=("Arial", 11)
        )
        self.status.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(
            self.root, width=1000, height=720, bg=BACKGROUND, highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        self.mode = "NORMAL"
        self.gear = 0
        self.speed = 0.0
        self.display_speed_kmh = 0.0
        self.engine_rpm = IDLE_RPM
        self.throttle_position = 0.0
        self.clutch_engagement = 1.0
        self.limiter_active = False
        self.running = False
        self.animation_job = None
        self.keys = set()
        self.mouse_clutch = False
        self.mouse_gas = False
        self.mouse_brake = False
        self.dragging_gear = False
        self.message = ""
        self.message_until = 0.0
        self.efficient_shift_until = 0.0
        self.efficient_shifts = 0
        self.top_speed_kmh = 0.0
        self.run_time = 0.0
        self.best_score = 0
        self.traction_control_active = False
        self.drive_force_smoothed = 0.0
        self.clutch_rect = (800, 480, 930, 650)
        self.gear_positions = {}
        self.knob_x = 0.0
        self.knob_y = 0.0
        self.create_display()
        self.bind_events()
        self.last_tick = time.monotonic()
        self.update_display()
        self.update_status()

    @property
    def mode_config(self):
        return DRIVE_MODES[self.mode]

    def cycle_mode(self):
        order = list(DRIVE_MODES)
        self.mode = order[(order.index(self.mode) + 1) % len(order)]
        config = self.mode_config
        self.mode_button.config(
            text=f"MODE: {self.mode}",
            bg=config["color"],
            fg="#000000" if self.mode == "NORMAL" else "#ffffff",
        )
        self.notify(f"Drive mode: {self.mode}")
        self.update_display()
        self.update_status()

    def gauge_angle(self, value, maximum):
        return 135.0 + 270.0 * (value / maximum)

    def polar(self, cx, cy, radius, angle):
        radians = math.radians(angle)
        return cx + radius * math.cos(radians), cy + radius * math.sin(radians)

    def draw_gauge(
        self,
        cx,
        cy,
        radius,
        maximum,
        tick_step,
        label_step,
        redline=None,
        title="",
        unit_scale=1,
    ):
        self.canvas.create_oval(
            cx - radius - 8,
            cy - radius - 8,
            cx + radius + 8,
            cy + radius + 8,
            fill=RETRO_BEZEL,
            outline="#d7ccc8",
            width=2,
            tags="static",
        )
        self.canvas.create_oval(
            cx - radius,
            cy - radius,
            cx + radius,
            cy + radius,
            fill=RETRO_FACE,
            outline=RETRO_PANEL_EDGE,
            width=2,
            tags="static",
        )
        value = 0
        while value <= maximum:
            angle = self.gauge_angle(value, maximum)
            major = value % label_step == 0
            outer = self.polar(cx, cy, radius - 6, angle)
            inner = self.polar(cx, cy, radius - (22 if major else 14), angle)
            color = (
                "#d32f2f"
                if redline is not None and value >= redline
                else RETRO_TEXT
            )
            self.canvas.create_line(
                inner[0],
                inner[1],
                outer[0],
                outer[1],
                fill=color,
                width=2 if major else 1,
                tags="static",
            )
            if major:
                label_position = self.polar(cx, cy, radius - 40, angle)
                text = (
                    str(int(round(value / 1000)))
                    if unit_scale == 1000
                    else str(int(value))
                )
                self.canvas.create_text(
                    label_position[0],
                    label_position[1],
                    text=text,
                    fill=color,
                    font=("Arial", 8 if unit_scale == 1000 else 9),
                    tags="static",
                )
            value += tick_step
        if redline is not None:
            redline_position = self.polar(
                cx, cy, radius - 58, self.gauge_angle(redline, maximum)
            )
            self.canvas.create_text(
                redline_position[0],
                redline_position[1],
                text=f"{redline / 1000:.1f}",
                fill="#d32f2f",
                font=("Arial", 8),
                tags="static",
            )
            maximum_position = self.polar(
                cx, cy, radius - 58, self.gauge_angle(maximum, maximum)
            )
            self.canvas.create_text(
                maximum_position[0],
                maximum_position[1],
                text=f"{maximum / 1000:.1f}",
                fill="#b71c1c",
                font=("Arial", 8),
                tags="static",
            )
            arc_points = []
            arc_steps = 24
            start_angle = self.gauge_angle(redline, maximum)
            end_angle = self.gauge_angle(maximum, maximum)
            for index in range(arc_steps + 1):
                angle = start_angle + (end_angle - start_angle) * index / arc_steps
                arc_points.extend(self.polar(cx, cy, radius - 10, angle))
            self.canvas.create_line(
                *arc_points,
                fill="#d32f2f",
                width=4,
                tags="static",
            )
        self.canvas.create_text(
            cx,
            cy + 65,
            text=title,
            fill=RETRO_TEXT,
            font=("Arial", 10, "bold"),
            tags="static",
        )

    def draw_gear_pattern(self):
        left_x, center_x, right_x, reverse_x = 180, 300, 420, 540
        top_y, middle_y, bottom_y = 470, 550, 630
        self.gear_positions = {
            1: (left_x, top_y),
            2: (left_x, bottom_y),
            3: (center_x, top_y),
            4: (center_x, bottom_y),
            5: (right_x, top_y),
            6: (right_x, bottom_y),
            -1: (reverse_x, bottom_y),
            0: (center_x, middle_y),
        }
        for x in (left_x, center_x, right_x):
            self.canvas.create_line(
                x, top_y, x, bottom_y, fill=RETRO_PANEL_EDGE, width=3, tags="static"
            )
        self.canvas.create_line(
            left_x,
            middle_y,
            right_x,
            middle_y,
            fill=RETRO_PANEL_EDGE,
            width=3,
            tags="static",
        )
        self.canvas.create_line(
            right_x,
            bottom_y,
            reverse_x,
            bottom_y,
            fill=RETRO_PANEL_EDGE,
            width=3,
            tags="static",
        )
        for gear, position in self.gear_positions.items():
            if gear == 0:
                label_position = (position[0] + 35, position[1])
            elif position[1] == top_y:
                label_position = (position[0], position[1] - 25)
            else:
                label_position = (position[0], position[1] + 25)
            self.canvas.create_text(
                label_position[0],
                label_position[1],
                text=self.gear_text(gear),
                fill=RETRO_TEXT,
                font=("Arial", 10, "bold"),
                tags="static",
            )
        self.knob_x, self.knob_y = self.gear_positions[self.gear]

    def create_display(self):
        self.canvas.create_rectangle(
            20,
            55,
            980,
            690,
            fill=RETRO_PANEL,
            outline=RETRO_PANEL_EDGE,
            width=2,
            tags="static",
        )
        self.draw_gauge(
            250,
            230,
            160,
            MAX_RPM,
            500,
            1000,
            redline=REDLINE_RPM,
            title="RPM x1000",
            unit_scale=1000,
        )
        self.draw_gauge(
            750,
            230,
            160,
            MAX_SPEED_KMH,
            20,
            40,
            title="km/h",
            unit_scale=1,
        )
        self.draw_gear_pattern()
        self.canvas.create_text(
            865,
            455,
            text="CLUTCH",
            fill=RETRO_AMBER,
            font=("Arial", 14, "bold"),
            tags="static",
        )
        self.canvas.create_text(
            360,
            680,
            text="DRAG OR USE ARROW KEYS TO SHIFT",
            fill=RETRO_FACE,
            font=("Arial", 10),
            tags="static",
        )

    def create_controls(self):
        import tkinter as tk

        controls = tk.Frame(self.root, bg=BACKGROUND)
        controls.pack(side="top", fill="x", padx=6, pady=4)
        main_row = tk.Frame(controls, bg=BACKGROUND)
        main_row.pack(side="top", fill="x")
        self.mode_button = tk.Button(
            main_row,
            text="MODE: NORMAL",
            command=self.cycle_mode,
            bg=DRIVE_MODES["NORMAL"]["color"],
            fg="#000000",
            activebackground=RETRO_AMBER,
            font=("Arial", 10, "bold"),
            width=16,
        )
        self.mode_button.pack(side="left", padx=4, pady=2)
        self.start_stop_button = tk.Button(
            main_row,
            text="Start",
            command=self.toggle_running,
            bg=RETRO_NEEDLE,
            fg=RETRO_FACE,
            activebackground="#bf360c",
            font=("Arial", 10, "bold"),
            width=12,
        )
        self.start_stop_button.pack(side="left", padx=4, pady=2)
        pedal_row = tk.Frame(controls, bg=BACKGROUND)
        pedal_row.pack(side="top", fill="x")
        for label, name in (("GAS", "gas"), ("BRAKE", "brake"), ("CLUTCH", "clutch")):
            button = tk.Button(
                pedal_row,
                text=label,
                width=10,
                bg=RETRO_BEZEL,
                fg=RETRO_TEXT,
                activebackground=RETRO_AMBER,
                font=("Arial", 10, "bold"),
            )
            button.pack(side="left", padx=4, pady=2)
            button.bind(
                "<ButtonPress-1>", lambda event, name=name: self.press_hold(name)
            )
        gear_row = tk.Frame(controls, bg=BACKGROUND)
        gear_row.pack(side="top", fill="x")
        gear_buttons = (
            ("N", 0),
            ("R", -1),
            ("1", 1),
            ("2", 2),
            ("3", 3),
            ("4", 4),
            ("5", 5),
            ("6", 6),
        )
        for label, gear in gear_buttons:
            button = tk.Button(
                gear_row,
                text=label,
                width=4,
                bg=RETRO_BEZEL,
                fg=RETRO_TEXT,
                activebackground=RETRO_AMBER,
                font=("Arial", 10, "bold"),
                command=lambda gear=gear: self.request_gear(gear),
            )
            button.pack(side="left", padx=2, pady=2)

    def press_hold(self, name):
        if name == "gas":
            self.mouse_gas = True
        elif name == "brake":
            self.mouse_brake = True
        elif name == "clutch":
            self.mouse_clutch = True
        self.update_display()

    def bind_events(self):
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_motion)
        self.root.bind_all("<ButtonRelease-1>", self.on_release)
        self.root.bind_all("<KeyPress>", self.on_key_press)
        self.root.bind_all("<KeyRelease>", self.on_key_release)
        self.root.focus_set()

    def normalize_key(self, event):
        key = event.keysym
        return key.lower() if len(key) == 1 else key

    def on_key_press(self, event):
        key = self.normalize_key(event)
        if key not in self.keys:
            if key == "Home":
                self.reset_game()
            elif key == "m":
                self.cycle_mode()
            else:
                self.handle_gear_key(key)
        self.keys.add(key)

    def on_key_release(self, event):
        self.keys.discard(self.normalize_key(event))

    def key_down(self, *names):
        return any(name in self.keys for name in names)

    def clutch_active(self):
        return self.mouse_clutch or self.key_down("c", "space", "Shift_L", "Shift_R")

    def throttle_active(self):
        return self.mouse_gas or self.key_down("w")

    def brake_active(self):
        return self.mouse_brake or self.key_down("s")

    def request_gear(self, target):
        if target == self.gear:
            self.knob_x, self.knob_y = self.gear_positions[target]
            return
        previous_gear = self.gear
        launching = previous_gear == 0 and target != 0 and abs(self.speed) < 1.0
        can_shift = (
            target == 0
            or self.clutch_active()
            or (not launching and self.engine_rpm < MAX_RPM)
        )
        if can_shift:
            previous_rpm = self.engine_rpm
            self.gear = target
            self.knob_x, self.knob_y = self.gear_positions[target]
            if (
                previous_gear > 0
                and target > previous_gear
                and self.mode_config["shift_rpm"] <= previous_rpm < REDLINE_RPM
            ):
                self.efficient_shifts += 1
                self.efficient_shift_until = time.monotonic() + 2.0
                self.notify("Efficient shift!")
            else:
                self.notify(f"Gear {self.gear_text(target)}")
        else:
            self.knob_x, self.knob_y = self.gear_positions[self.gear]
            if launching:
                self.notify("Hold CLUTCH to launch")
            else:
                self.notify("Hold CLUTCH at the RPM limit before shifting")

    def handle_gear_key(self, key):
        if key in ("Left", "Right", "Up", "Down"):
            moves = ARROW_GEAR_MOVES.get(self.gear, {})
            if key in moves:
                self.request_gear(moves[key])
            return
        if key in "123456":
            target = int(key)
        elif key == "r":
            target = -1
        elif key == "n":
            target = 0
        else:
            return
        self.request_gear(target)

    def reset_game(self):
        self.gear = 0
        self.speed = 0.0
        self.display_speed_kmh = 0.0
        self.engine_rpm = IDLE_RPM
        self.throttle_position = 0.0
        self.clutch_engagement = 1.0
        self.limiter_active = False
        self.keys.clear()
        self.mouse_clutch = False
        self.mouse_gas = False
        self.mouse_brake = False
        self.dragging_gear = False
        self.efficient_shift_until = 0.0
        self.efficient_shifts = 0
        self.top_speed_kmh = 0.0
        self.run_time = 0.0
        self.traction_control_active = False
        self.drive_force_smoothed = 0.0
        self.knob_x, self.knob_y = self.gear_positions[self.gear]
        self.notify("Reset")
        self.update_display()
        self.update_status()

    def toggle_running(self):
        if self.running:
            self.running = False
            if self.animation_job is not None:
                self.root.after_cancel(self.animation_job)
                self.animation_job = None
            self.start_stop_button.config(text="Start")
            final_score = self.efficient_shifts * 100 + int(self.top_speed_kmh) * 10
            if final_score > self.best_score:
                self.best_score = final_score
            self.notify(f"Stopped - Score {final_score} | Best {self.best_score}")
        else:
            self.running = True
            self.last_tick = time.monotonic()
            self.start_stop_button.config(text="Stop")
            self.notify("Started")
            self.animation_job = self.root.after(33, self.animate)
        self.update_status()

    def notify(self, text):
        self.message = text
        self.message_until = time.monotonic() + 3.0

    def gear_text(self, gear):
        if gear == -1:
            return "R"
        if gear == 0:
            return "N"
        return str(gear)

    def on_press(self, event):
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        x0, y0, x1, y1 = self.clutch_rect
        if x0 <= x <= x1 and y0 <= y <= y1:
            self.mouse_clutch = True
        elif math.hypot(x - self.knob_x, y - self.knob_y) <= 50:
            self.dragging_gear = True
        self.update_display()

    def on_motion(self, event):
        if self.dragging_gear:
            self.knob_x = self.canvas.canvasx(event.x)
            self.knob_y = self.canvas.canvasy(event.y)
            self.update_display()

    def on_release(self, event):
        self.mouse_clutch = False
        self.mouse_gas = False
        self.mouse_brake = False
        if self.dragging_gear:
            self.dragging_gear = False
            pointer_x = self.canvas.winfo_pointerx() - self.canvas.winfo_rootx()
            pointer_y = self.canvas.winfo_pointery() - self.canvas.winfo_rooty()
            x = self.canvas.canvasx(pointer_x)
            y = self.canvas.canvasy(pointer_y)
            nearest_gear = self.gear
            nearest_distance = float("inf")
            for gear, position in self.gear_positions.items():
                distance = math.hypot(x - position[0], y - position[1])
                if distance < nearest_distance:
                    nearest_gear = gear
                    nearest_distance = distance
            if nearest_distance <= 75:
                self.request_gear(nearest_gear)
            self.knob_x, self.knob_y = self.gear_positions[self.gear]
        self.update_display()

    def wheel_rpm(self):
        if self.gear == 0:
            return 0.0
        ratio = abs(GEAR_RATIOS.get(self.gear, 1.0))
        wheel_angular_speed = abs(self.speed) / WHEEL_RADIUS
        return wheel_angular_speed * ratio * FINAL_DRIVE * 60.0 / (2.0 * math.pi)

    def update_physics(self, elapsed):
        previous_rpm = self.engine_rpm
        self.run_time += elapsed
        mode = self.mode_config
        throttle_input = self.throttle_active()
        brake = self.brake_active()
        clutch_input = self.clutch_active()
        self.throttle_position = approach(
            self.throttle_position,
            1.0 if throttle_input else 0.0,
            mode["throttle_rate"] * elapsed,
        )
        target_engagement = 0.0 if clutch_input else 1.0
        engagement_rate = 5.0 if clutch_input else 2.5
        self.clutch_engagement = approach(
            self.clutch_engagement, target_engagement, engagement_rate * elapsed
        )
        self.limiter_active = self.engine_rpm >= MAX_RPM - 50.0
        ratio = abs(GEAR_RATIOS.get(self.gear, 1.0))
        direction = 1 if self.gear > 0 else -1 if self.gear < 0 else 0
        wheel_rpm = self.wheel_rpm()
        drive_force = 0.0

        if self.gear == 0 or self.clutch_engagement < 0.02:
            if self.limiter_active:
                throttle_torque = 0.0
            else:
                throttle_torque = (
                    engine_torque(self.engine_rpm)
                    * self.throttle_position
                    * mode["torque_factor"]
                )
            idle_torque = clamp((IDLE_RPM - self.engine_rpm) * 2.0, 0.0, 150.0)
            friction_torque = 10.0 + self.engine_rpm * 0.005
            net_engine_torque = throttle_torque + idle_torque - friction_torque
            self.engine_rpm += (
                net_engine_torque
                / ENGINE_INERTIA
                * 60.0
                / (2.0 * math.pi)
                * elapsed
            )
        elif (
            self.clutch_engagement > 0.98
            and wheel_rpm >= IDLE_RPM
            and abs(self.engine_rpm - wheel_rpm) < 150.0
        ):
            self.engine_rpm = wheel_rpm
            if self.limiter_active:
                torque = 0.0
            elif self.throttle_position < 0.02:
                torque = (
                    -engine_braking_torque(self.engine_rpm) * mode["engine_brake"]
                )
            else:
                torque = (
                    engine_torque(self.engine_rpm)
                    * self.throttle_position
                    * mode["torque_factor"]
                )
            if time.monotonic() < self.efficient_shift_until and torque > 0.0:
                torque *= 1.2
            drive_force = (
                direction
                * torque
                * ratio
                * FINAL_DRIVE
                * DRIVETRAIN_EFFICIENCY
                / WHEEL_RADIUS
            )
        else:
            clutch_torque = (
                CLUTCH_CAPACITY
                * self.clutch_engagement
                * math.tanh((self.engine_rpm - wheel_rpm) / 300.0)
            )
            if self.limiter_active:
                throttle_torque = 0.0
            else:
                throttle_torque = (
                    engine_torque(self.engine_rpm)
                    * self.throttle_position
                    * mode["torque_factor"]
                )
            idle_torque = clamp((IDLE_RPM - self.engine_rpm) * 2.0, 0.0, 150.0)
            friction_torque = 10.0 + self.engine_rpm * 0.005
            net_engine_torque = (
                throttle_torque + idle_torque - clutch_torque - friction_torque
            )
            self.engine_rpm += (
                net_engine_torque
                / ENGINE_INERTIA
                * 60.0
                / (2.0 * math.pi)
                * elapsed
            )
            drive_force = (
                direction
                * clutch_torque
                * ratio
                * FINAL_DRIVE
                * DRIVETRAIN_EFFICIENCY
                / WHEEL_RADIUS
            )
            if time.monotonic() < self.efficient_shift_until and clutch_torque > 0.0:
                drive_force *= 1.2

        max_traction_force = (
            mode["grip"] * TRACTION_CONTROL * VEHICLE_MASS * 9.81
        )
        self.traction_control_active = abs(drive_force) > max_traction_force
        if self.traction_control_active:
            drive_force = math.copysign(max_traction_force, drive_force)
        self.drive_force_smoothed = approach(
            self.drive_force_smoothed, drive_force, 20000.0 * elapsed
        )
        drive_force = self.drive_force_smoothed

        self.engine_rpm = clamp(self.engine_rpm, 0.0, MAX_RPM)
        self.limiter_active = self.engine_rpm >= MAX_RPM - 50.0
        speed = self.speed
        if abs(speed) > 0.05:
            drag_force = (
                0.5
                * AIR_DENSITY
                * DRAG_COEFFICIENT
                * FRONTAL_AREA
                * speed
                * abs(speed)
            )
            rolling_force = ROLLING_RESISTANCE * (1.0 if speed > 0.0 else -1.0)
            speed += (drive_force - drag_force - rolling_force) / VEHICLE_MASS * elapsed
        else:
            speed += drive_force / VEHICLE_MASS * elapsed
        if brake:
            brake_delta = BRAKE_FORCE / VEHICLE_MASS * elapsed
            if speed > 0.0:
                speed = max(0.0, speed - brake_delta)
            elif speed < 0.0:
                speed = min(0.0, speed + brake_delta)
        self.speed = clamp(speed, -20.0, mode["top_speed_kmh"] / 3.6)
        current_speed_kmh = abs(self.speed) * 3.6
        if current_speed_kmh > self.top_speed_kmh:
            self.top_speed_kmh = current_speed_kmh
        if abs(self.speed) < 0.05 and self.throttle_position < 0.05:
            self.speed = 0.0
        if previous_rpm < mode["shift_rpm"] <= self.engine_rpm:
            self.notify("SHIFT NOW")
        if previous_rpm < REDLINE_RPM <= self.engine_rpm:
            self.notify("REDLINE - shift up or press CLUTCH")
        if previous_rpm < MAX_RPM <= self.engine_rpm:
            self.notify("RPM LIMIT REACHED - shift up or press CLUTCH")

    def draw_needle(self, cx, cy, radius, angle, color):
        tip = self.polar(cx, cy, radius - 25, angle)
        tail = self.polar(cx, cy, 20, angle + 180.0)
        shadow_tip = self.polar(cx + 3, cy + 3, radius - 25, angle)
        shadow_tail = self.polar(cx + 3, cy + 3, 20, angle + 180.0)
        self.canvas.create_line(
            shadow_tail[0],
            shadow_tail[1],
            shadow_tip[0],
            shadow_tip[1],
            fill="#000000",
            width=5,
            tags="dynamic",
        )
        self.canvas.create_line(
            tail[0], tail[1], tip[0], tip[1], fill=color, width=3, tags="dynamic"
        )
        self.canvas.create_oval(
            cx - 12,
            cy - 12,
            cx + 12,
            cy + 12,
            fill=RETRO_BEZEL,
            outline="#d7ccc8",
            width=2,
            tags="dynamic",
        )
        self.canvas.create_oval(
            cx - 6,
            cy - 6,
            cx + 6,
            cy + 6,
            fill=RETRO_AMBER,
            outline=RETRO_TEXT,
            width=1,
            tags="dynamic",
        )

    def draw_warning_light(self, x, y, label, active):
        oval_color = "#d32f2f" if active else RETRO_PANEL_EDGE
        text_color = "#d32f2f" if active else RETRO_TEXT
        self.canvas.create_oval(
            x - 7,
            y - 7,
            x + 7,
            y + 7,
            fill=oval_color,
            outline=RETRO_BEZEL,
            width=1,
            tags="dynamic",
        )
        self.canvas.create_text(
            x + 14,
            y,
            text=label,
            fill=text_color,
            anchor="w",
            font=("Arial", 9, "bold"),
            tags="dynamic",
        )

    def update_display(self, elapsed=0.0):
        self.canvas.delete("dynamic")
        score = self.efficient_shifts * 100 + int(self.top_speed_kmh) * 10
        self.canvas.create_text(
            500,
            30,
            text=f"SCORE {score} | TIME {format_time(self.run_time)} | BEST {self.best_score}",
            fill=RETRO_AMBER,
            font=("Arial", 12, "bold"),
            tags="dynamic",
        )
        self.canvas.create_rectangle(
            450,
            55,
            550,
            70,
            fill=self.mode_config["color"],
            outline="",
            tags="dynamic",
        )
        self.canvas.create_text(
            500,
            62,
            text=self.mode,
            fill="#000000" if self.mode == "NORMAL" else "#ffffff",
            font=("Arial", 9, "bold"),
            tags="dynamic",
        )
        self.draw_warning_light(460, 80, "BAT", not self.running)
        self.draw_warning_light(460, 110, "OIL", self.engine_rpm < IDLE_RPM - 100.0)
        self.draw_warning_light(460, 140, "TEMP", self.engine_rpm >= REDLINE_RPM)
        self.draw_warning_light(460, 170, "TC", self.traction_control_active)
        self.canvas.create_text(
            650,
            420,
            text=f"GEAR {self.gear_text(self.gear)}",
            fill=RETRO_AMBER,
            font=("Arial", 24, "bold"),
            tags="dynamic",
        )
        self.canvas.create_text(
            650,
            450,
            text="MANUAL",
            fill=RETRO_FACE,
            font=("Arial", 10, "bold"),
            tags="dynamic",
        )
        clutch_text = "IN" if self.clutch_active() else "OUT"
        self.canvas.create_text(
            650,
            475,
            text=f"CLUTCH {clutch_text}",
            fill=RETRO_FACE,
            font=("Arial", 10),
            tags="dynamic",
        )
        rpm_angle = self.gauge_angle(self.engine_rpm, MAX_RPM)
        rpm_color = "#d32f2f" if self.engine_rpm >= REDLINE_RPM else RETRO_NEEDLE
        self.draw_needle(250, 230, 160, rpm_angle, rpm_color)
        self.canvas.create_text(
            250,
            320,
            text=f"{int(self.engine_rpm)} RPM",
            fill=rpm_color,
            font=("Arial", 14, "bold"),
            tags="dynamic",
        )
        self.canvas.create_rectangle(
            150,
            350,
            350,
            365,
            fill="#d7ccc8",
            outline=RETRO_PANEL_EDGE,
            width=1,
            tags="dynamic",
        )
        self.canvas.create_rectangle(
            150,
            350,
            150 + 200 * self.throttle_position,
            365,
            fill="#2e7d32",
            outline="",
            tags="dynamic",
        )
        self.canvas.create_text(
            140,
            357,
            text="THR",
            anchor="e",
            fill=RETRO_TEXT,
            font=("Arial", 8, "bold"),
            tags="dynamic",
        )
        if self.engine_rpm >= REDLINE_RPM:
            shift_text, shift_color = "REDLINE", "#ff5252"
        elif self.engine_rpm >= self.mode_config["shift_rpm"]:
            shift_text, shift_color = "SHIFT", "#4caf50"
        else:
            shift_text, shift_color = "", BACKGROUND
        self.canvas.create_text(
            250,
            410,
            text=shift_text,
            fill=shift_color,
            font=("Arial", 14, "bold"),
            tags="dynamic",
        )
        if time.monotonic() < self.efficient_shift_until:
            self.canvas.create_text(
                250,
                435,
                text="EFFICIENT BOOST",
                fill=RETRO_FACE,
                font=("Arial", 10, "bold"),
                tags="dynamic",
            )
        actual_speed_kmh = min(MAX_SPEED_KMH, abs(self.speed) * 3.6)
        self.display_speed_kmh = approach(
            self.display_speed_kmh, actual_speed_kmh, 120.0 * elapsed
        )
        speed_angle = self.gauge_angle(self.display_speed_kmh, MAX_SPEED_KMH)
        self.draw_needle(750, 230, 160, speed_angle, RETRO_NEEDLE)
        self.canvas.create_text(
            750,
            320,
            text=f"{int(actual_speed_kmh)} km/h",
            fill=RETRO_TEXT,
            font=("Arial", 14, "bold"),
            tags="dynamic",
        )
        self.canvas.create_rectangle(
            650,
            350,
            850,
            365,
            fill="#d7ccc8",
            outline=RETRO_PANEL_EDGE,
            width=1,
            tags="dynamic",
        )
        self.canvas.create_rectangle(
            650,
            350,
            650 + 200 * (1.0 - self.clutch_engagement),
            365,
            fill=RETRO_AMBER,
            outline="",
            tags="dynamic",
        )
        self.canvas.create_text(
            640,
            357,
            text="CLU",
            anchor="e",
            fill=RETRO_TEXT,
            font=("Arial", 8, "bold"),
            tags="dynamic",
        )
        clutch_travel = 1.0 - self.clutch_engagement
        pressed = clutch_travel > 0.05
        x0, y0, x1, y1 = self.clutch_rect
        offset = 12.0 * clutch_travel
        shadow_color = "#1c1c26" if pressed else "#151515"
        self.canvas.create_oval(
            x0 - 12,
            y1 - 10 + offset,
            x1 + 12,
            y1 + 30 + offset,
            fill=shadow_color,
            outline="",
            tags="dynamic",
        )
        self.canvas.create_polygon(
            x0,
            y0 + offset,
            x1,
            y0 + offset,
            x1,
            y1 + offset,
            x0,
            y1 + offset,
            fill="#6d4c41",
            outline="#d7ccc8",
            width=3,
            tags="dynamic",
        )
        self.canvas.create_polygon(
            x0 + 15,
            y0 + 15 + offset,
            x1 - 15,
            y0 + 15 + offset,
            x1 - 15,
            y1 - 15 + offset,
            x0 + 15,
            y1 - 15 + offset,
            fill=RETRO_AMBER if pressed else RETRO_BEZEL,
            outline=RETRO_TEXT,
            width=2,
            tags="dynamic",
        )
        self.canvas.create_oval(
            self.knob_x - 20,
            self.knob_y - 16,
            self.knob_x + 20,
            self.knob_y + 24,
            fill="#1c1c26",
            outline="",
            tags="dynamic",
        )
        self.canvas.create_oval(
            self.knob_x - 18,
            self.knob_y - 18,
            self.knob_x + 18,
            self.knob_y + 18,
            fill=RETRO_AMBER,
            outline=RETRO_TEXT,
            width=2,
            tags="dynamic",
        )

    def update_status(self):
        if time.monotonic() < self.message_until:
            text = self.message
        else:
            clutch = "IN" if self.clutch_active() else "OUT"
            speed_kmh = int(abs(self.speed) * 3.6)
            text = (
                f"MODE {self.mode} | GEAR {self.gear_text(self.gear)} | {speed_kmh} km/h | "
                f"{int(self.engine_rpm)} RPM | Clutch {clutch} | "
                "W/S throttle/brake, C/Space/Shift clutch, M mode, arrows/drag shift, 1-6/R/N, Home reset"
            )
        self.status.config(text=text)

    def animate(self):
        if not self.running:
            return
        now = time.monotonic()
        elapsed = min(now - self.last_tick, 0.05)
        self.last_tick = now
        self.update_physics(elapsed)
        self.update_display(elapsed)
        self.update_status()
        self.animation_job = self.root.after(33, self.animate)

    def quit_all(self):
        self.running = False
        if self.animation_job is not None:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    try:
        app = GameApp()
    except ImportError as error:
        raise SystemExit(f"Tkinter is required to run this program: {error}")
    app.run()


if __name__ == "__main__":
    main()
