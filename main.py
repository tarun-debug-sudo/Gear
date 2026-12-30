import datetime
import json
import math
import time

IDLE_RPM = 800.0
MAX_RPM = 7500.0
REDLINE_RPM = 7000.0
MAX_SPEED_KMH = 350.0
CAR_NAME = "BMW M5"
GEAR_RATIOS = {-1: 3.5, 0: 1.0, 1: 4.7, 2: 3.2, 3: 2.2, 4: 1.7, 5: 1.3, 6: 0.9}
VEHICLE_MASS = 1880.0
WHEEL_RADIUS = 0.35
FINAL_DRIVE = 3.07
DRIVETRAIN_EFFICIENCY = 0.9
ENGINE_INERTIA = 0.35
CLUTCH_CAPACITY = 900.0
AIR_DENSITY = 1.2
DRAG_COEFFICIENT = 0.32
FRONTAL_AREA = 2.2
ROLLING_RESISTANCE = 200.0
BRAKE_FORCE = 16000.0
TRACTION_CONTROL = 0.9
TORQUE_CURVE = (
    (800.0, 250.0), (2000.0, 600.0), (3000.0, 750.0), (4000.0, 750.0),
    (5000.0, 700.0), (6000.0, 600.0), (7000.0, 650.0), (7500.0, 600.0),
)
ARROW_GEAR_MOVES = {
    1: {"Right": 3, "Down": 2}, 2: {"Up": 1, "Right": 3},
    3: {"Left": 1, "Right": 5, "Down": 4},
    4: {"Up": 3, "Left": 2, "Right": 5, "Down": 0},
    5: {"Left": 3, "Down": 6}, 6: {"Up": 5, "Left": 4, "Right": -1},
    -1: {"Up": 5, "Left": 6}, 0: {"Up": 3, "Down": 4, "Left": 1, "Right": 5},
}
DRIVE_MODES = {
    "ECO": {"torque_factor": 0.7, "throttle_rate": 3.0, "shift_rpm": 3000.0,
            "top_speed_kmh": 140.0, "engine_brake": 1.4, "grip": 0.9, "color": "#2e7d32"},
    "NORMAL": {"torque_factor": 1.0, "throttle_rate": 6.0, "shift_rpm": 5500.0,
               "top_speed_kmh": 350.0, "engine_brake": 1.0, "grip": 1.0, "color": "#ffb300"},
    "SPORT": {"torque_factor": 1.25, "throttle_rate": 9.0, "shift_rpm": 6300.0,
              "top_speed_kmh": 350.0, "engine_brake": 0.8, "grip": 1.1, "color": "#d84315"},
    "ULTRA SPORT": {"torque_factor": 1.45, "throttle_rate": 12.0, "shift_rpm": 6800.0,
                    "top_speed_kmh": 350.0, "engine_brake": 0.65, "grip": 1.2, "color": "#b71c1c"},
}
THEMES = {
    "RETRO": {"background": "#000000", "panel": "#3e2723", "panel_edge": "#8d6e63",
              "face": "#f5e6c8", "text": "#3e2723", "needle": "#d84315", "bezel": "#a1887f",
              "amber": "#ffb300", "sky": "#87ceeb", "grass": "#2e7d32", "road": "#424242", "line": "#f9f9f9"},
    "MODERN": {"background": "#05070a", "panel": "#17202a", "panel_edge": "#546e7a",
               "face": "#eceff1", "text": "#102027", "needle": "#ff5722", "bezel": "#78909c",
               "amber": "#ffca28", "sky": "#101827", "grass": "#1b5e20", "road": "#263238", "line": "#cfd8dc"},
}
ACHIEVEMENT_NAMES = ("First Drive", "Efficient Shifter", "Speed Demon", "Nitro User",
                     "Rain Master", "Off-road Explorer", "Daily Champion", "Ghost Keeper")
PRESET_KEYS = ("mode", "units", "theme_name", "brightness", "four_wheel_drive", "rev_match",
               "skip_shift_prevention", "handbrake_turn", "weather", "surface", "headlights",
               "left_signal", "right_signal", "hazards", "wipers", "seatbelt", "door_ajar",
               "parking_brake", "windshield", "nitro")


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def approach(current, target, maximum_delta):
    return current + clamp(target - current, -maximum_delta, maximum_delta)


def engine_torque(rpm):
    if rpm <= TORQUE_CURVE[0][0]:
        return TORQUE_CURVE[0][1]
    for (low_rpm, low_torque), (high_rpm, high_torque) in zip(TORQUE_CURVE, TORQUE_CURVE[1:]):
        if rpm <= high_rpm:
            fraction = (rpm - low_rpm) / (high_rpm - low_rpm)
            return low_torque + (high_torque - low_torque) * fraction
    return TORQUE_CURVE[-1][1]


def engine_braking_torque(rpm):
    return 20.0 + rpm * 0.01


def format_time(seconds):
    return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"


def scale_color(color, factor):
    if not color.startswith("#") or len(color) != 7:
        return color
    red, green, blue = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    return "#{:02x}{:02x}{:02x}".format(int(red * factor), int(green * factor), int(blue * factor))


class GameApp:
    def __init__(self):
        import tkinter as tk
        self.tk = tk
        self.root = tk.Tk()
        self.root.title(f"{CAR_NAME} - Gear Dashboard")
        self.root.geometry("1000x1050")
        self.root.grid_columnconfigure(0, weight=1)
        self.theme_name, self.brightness = "RETRO", 1.0
        self.c = self.make_palette()
        self.road_c = THEMES[self.theme_name]
        self.city_ready = False
        self.mode, self.gear = "NORMAL", 0
        self.speed = self.distance = self.heading = self.steering = 0.0
        self.display_speed_kmh = 0.0
        self.engine_rpm = self.throttle_position = 0.0
        self.clutch_engagement = 1.0
        self.limiter_active = self.running = self.ignition = False
        self.animation_job = None
        self.keys = set()
        self.mouse_clutch = self.mouse_gas = self.mouse_brake = False
        self.mouse_handbrake = self.mouse_nitro = self.dragging_gear = False
        self.mouse_left = self.mouse_right = False
        self.message, self.message_until = "", 0.0
        self.efficient_shift_until, self.efficient_shifts = 0.0, 0
        self.top_speed_kmh = self.run_time = 0.0
        self.best_score = 0
        self.traction_control_active = False
        self.drive_force_smoothed = 0.0
        self.units = "KM/H"
        self.headlights = self.left_signal = self.right_signal = False
        self.hazards = self.wipers = False
        self.windshield = True
        self.weather, self.surface = "CLEAR", "ROAD"
        self.four_wheel_drive = self.rev_match = self.skip_shift_prevention = True
        self.handbrake_turn = self.door_ajar = self.parking_brake = False
        self.seatbelt = True
        self.nitro = 100.0
        self.photo_mode = self.options_open = False
        self.fullscreen = True
        self.achievements = []
        self.daily_challenge, self.daily_goal, self.daily_completed = False, None, False
        self.ghost_enabled = self.ghost_recording = False
        self.ghost_samples, self.ghost_last_record, self.ghost_delta = [], 0.0, 0.0
        self.clutch_rect = (850, 350, 950, 460)
        self.gear_positions, self.knob_x, self.knob_y = {}, 0.0, 0.0
        self.themed_buttons, self.control_buttons = [], {}
        self.top_bar = tk.Frame(self.root, bg=self.c["panel"])
        self.top_bar.grid(row=0, column=0, sticky="ew")
        tk.Label(self.top_bar, text=f"{CAR_NAME}  |  GEAR DASHBOARD", bg=self.c["panel"],
                 fg=self.c["amber"], font=("Arial", 12, "bold")).pack(side="left", padx=8, pady=6)
        self.make_button(self.top_bar, "Reset", self.reset_game, 8)
        self.make_button(self.top_bar, "Quit", self.quit_all, 8)
        self.controls = tk.Frame(self.root, bg=self.c["background"])
        self.controls.grid(row=1, column=0, sticky="ew")
        self.create_controls()
        self.options_frame = tk.Frame(self.root, bg=self.c["background"])
        self.options_frame.grid(row=2, column=0, sticky="ew")
        self.options_frame.grid_remove()
        self.create_options_panel()
        self.road_canvas = tk.Canvas(self.root, width=1000, height=250, bg=self.road_c["sky"], highlightthickness=0)
        self.road_canvas.grid(row=3, column=0, sticky="ew")
        self.canvas = tk.Canvas(self.root, width=1000, height=500, bg=self.c["background"], highlightthickness=0)
        self.canvas.grid(row=4, column=0, sticky="ew")
        self.status = tk.Label(self.root, bg=self.c["background"], fg=self.c["amber"], anchor="w", font=("Arial", 10))
        self.status.grid(row=5, column=0, sticky="ew")
        try:
            self.root.attributes("-fullscreen", True)
        except self.tk.TclError:
            self.fullscreen = False
        self.create_display()
        self.bind_events()
        self.refresh_controls()
        self.last_tick = time.monotonic()
        self.update_display()
        self.render_road()
        self.update_status()

    @property
    def mode_config(self):
        return DRIVE_MODES[self.mode]

    def make_palette(self):
        return {key: scale_color(value, self.brightness) for key, value in THEMES[self.theme_name].items()}

    def make_button(self, parent, text, command, width=8):
        button = self.tk.Button(parent, text=text, command=command, bg=self.c["bezel"], fg=self.c["text"],
                                activebackground=self.c["amber"], font=("Arial", 9, "bold"), width=width)
        button.pack(side="left", padx=2, pady=2)
        self.themed_buttons.append(button)
        return button

    def make_hold_button(self, parent, text, name, width=10):
        button = self.make_button(parent, text, lambda: None, width)
        button.bind("<ButtonPress-1>", lambda event, name=name: self.press_hold(name))
        return button

    def create_controls(self):
        row = self.tk.Frame(self.controls, bg=self.c["background"])
        row.pack(side="top", fill="x")
        self.control_buttons["mode"] = self.make_button(row, "MODE: NORMAL", self.cycle_mode, 14)
        self.control_buttons["running"] = self.make_button(row, "Start", self.toggle_running, 9)
        self.control_buttons["ignition"] = self.make_button(row, "Ignition: OFF", self.toggle_ignition, 13)
        self.control_buttons["units"] = self.make_button(row, "Units: km/h", self.toggle_units, 12)
        self.control_buttons["theme"] = self.make_button(row, "Theme: RETRO", self.cycle_theme, 13)
        self.control_buttons["brightness"] = self.make_button(row, "Bright: 100%", self.cycle_brightness, 12)
        self.control_buttons["photo"] = self.make_button(row, "Photo", self.toggle_photo_mode, 8)
        self.control_buttons["fullscreen"] = self.make_button(row, "Fullscreen: OFF", self.toggle_fullscreen, 13)
        self.control_buttons["options"] = self.make_button(row, "Options", self.toggle_options_panel, 9)
        pedal_row = self.tk.Frame(self.controls, bg=self.c["background"])
        pedal_row.pack(side="top", fill="x")
        self.make_hold_button(pedal_row, "GAS", "gas")
        self.make_hold_button(pedal_row, "BRAKE", "brake")
        self.make_hold_button(pedal_row, "CLUTCH", "clutch")
        self.make_hold_button(pedal_row, "HANDBRAKE", "handbrake", 12)
        self.make_hold_button(pedal_row, "NITRO", "nitro")
        self.make_hold_button(pedal_row, "LEFT", "left", 8)
        self.make_hold_button(pedal_row, "RIGHT", "right", 8)
        gear_row = self.tk.Frame(self.controls, bg=self.c["background"])
        gear_row.pack(side="top", fill="x")
        for label, gear in (("N", 0), ("R", -1), ("1", 1), ("2", 2), ("3", 3), ("4", 4), ("5", 5), ("6", 6)):
            self.make_button(gear_row, label, lambda gear=gear: self.request_gear(gear), 4)
        self.control_buttons["headlights"] = self.make_button(gear_row, "Lights", self.toggle_headlights, 8)
        self.control_buttons["left_signal"] = self.make_button(gear_row, "Left", self.toggle_left_signal, 7)
        self.control_buttons["right_signal"] = self.make_button(gear_row, "Right", self.toggle_right_signal, 8)
        self.control_buttons["hazards"] = self.make_button(gear_row, "Hazards", self.toggle_hazards, 9)
        self.control_buttons["wipers"] = self.make_button(gear_row, "Wipers", self.toggle_wipers, 8)
        self.control_buttons["windshield"] = self.make_button(gear_row, "Windshield: ON", self.toggle_windshield, 13)
        advanced_row = self.tk.Frame(self.controls, bg=self.c["background"])
        advanced_row.pack(side="top", fill="x")
        self.control_buttons["four_wheel_drive"] = self.make_button(advanced_row, "4WD: ON", self.toggle_four_wheel_drive, 9)
        self.control_buttons["weather"] = self.make_button(advanced_row, "Rain: OFF", self.toggle_rain, 10)
        self.control_buttons["surface"] = self.make_button(advanced_row, "Off-road: OFF", self.toggle_offroad, 12)
        self.control_buttons["rev_match"] = self.make_button(advanced_row, "Rev match: ON", self.toggle_rev_match, 12)
        self.control_buttons["skip_shift"] = self.make_button(advanced_row, "Skip guard: ON", self.toggle_skip_shift, 13)
        self.make_button(advanced_row, "Save", self.save_preset, 7)
        self.make_button(advanced_row, "Load", self.load_preset, 7)
        self.control_buttons["daily"] = self.make_button(advanced_row, "Daily", self.toggle_daily, 8)
        self.control_buttons["ghost"] = self.make_button(advanced_row, "Ghost", self.toggle_ghost, 8)

    def create_options_panel(self):
        row = self.tk.Frame(self.options_frame, bg=self.c["background"])
        row.pack(side="top", fill="x")
        self.control_buttons["seatbelt"] = self.make_button(row, "Seatbelt: ON", lambda: self.toggle_flag("seatbelt", "Seatbelt"), 12)
        self.control_buttons["door"] = self.make_button(row, "Door: CLOSED", lambda: self.toggle_flag("door_ajar", "Door"), 12)
        self.control_buttons["parking"] = self.make_button(row, "Parking brake: OFF", lambda: self.toggle_flag("parking_brake", "Parking brake"), 16)
        self.control_buttons["handbrake_turn"] = self.make_button(row, "Handbrake turn: OFF", self.toggle_handbrake_turn, 17)
        self.make_button(row, "Close", self.toggle_options_panel, 8)

    def refresh_controls(self):
        if not hasattr(self, "control_buttons"):
            return
        config = self.mode_config
        self.control_buttons["mode"].config(text=f"MODE: {self.mode}", bg=config["color"], fg="#000000" if self.mode == "NORMAL" else "#ffffff")
        self.control_buttons["running"].config(text="Stop" if self.running else "Start")
        self.control_buttons["ignition"].config(text=f"Ignition: {'ON' if self.ignition else 'OFF'}")
        self.control_buttons["units"].config(text=f"Units: {'km/h' if self.units == 'KM/H' else 'mph'}")
        self.control_buttons["theme"].config(text=f"Theme: {self.theme_name}")
        self.control_buttons["brightness"].config(text=f"Bright: {int(self.brightness * 100)}%")
        self.control_buttons["fullscreen"].config(text=f"Fullscreen: {'ON' if self.fullscreen else 'OFF'}")
        for key, label, value in (("headlights", "Lights", self.headlights), ("left_signal", "Left", self.left_signal),
                                  ("right_signal", "Right", self.right_signal), ("hazards", "Hazards", self.hazards),
                                  ("wipers", "Wipers", self.wipers), ("four_wheel_drive", "4WD", self.four_wheel_drive),
                                  ("rev_match", "Rev match", self.rev_match), ("skip_shift", "Skip guard", self.skip_shift_prevention),
                                  ("daily", "Daily", self.daily_challenge)):
            self.control_buttons[key].config(text=f"{label}: {'ON' if value else 'OFF'}")
        self.control_buttons["windshield"].config(text=f"Windshield: {'ON' if self.windshield else 'OFF'}")
        self.control_buttons["weather"].config(text=f"Rain: {'ON' if self.weather == 'RAIN' else 'OFF'}")
        self.control_buttons["surface"].config(text=f"Off-road: {'ON' if self.surface == 'OFFROAD' else 'OFF'}")
        self.control_buttons["ghost"].config(text=f"Ghost: {'REC' if self.ghost_recording else 'ON' if self.ghost_enabled else 'OFF'}")
        self.control_buttons["seatbelt"].config(text=f"Seatbelt: {'ON' if self.seatbelt else 'OFF'}")
        self.control_buttons["door"].config(text=f"Door: {'AJAR' if self.door_ajar else 'CLOSED'}")
        self.control_buttons["parking"].config(text=f"Parking brake: {'ON' if self.parking_brake else 'OFF'}")
        self.control_buttons["handbrake_turn"].config(text=f"Handbrake turn: {'ON' if self.handbrake_turn else 'OFF'}")

    def apply_theme(self):
        self.c = self.make_palette()
        self.road_c = THEMES[self.theme_name]
        self.city_ready = False
        self.root.configure(bg=self.c["background"])
        self.top_bar.configure(bg=self.c["panel"])
        self.controls.configure(bg=self.c["background"])
        self.options_frame.configure(bg=self.c["background"])
        self.road_canvas.configure(bg=self.road_c["sky"])
        self.canvas.configure(bg=self.c["background"])
        self.status.configure(bg=self.c["background"], fg=self.c["amber"])
        for button in self.themed_buttons:
            button.config(bg=self.c["bezel"], fg=self.c["text"])
        self.canvas.delete("static")
        self.create_display()
        self.refresh_controls()
        self.render_road()
        self.update_display()

    def cycle_mode(self):
        order = list(DRIVE_MODES)
        self.mode = order[(order.index(self.mode) + 1) % len(order)]
        self.refresh_controls()
        self.notify(f"Drive mode: {self.mode}")
        self.update_display()

    def cycle_theme(self):
        self.theme_name = "MODERN" if self.theme_name == "RETRO" else "RETRO"
        self.apply_theme()
        self.notify(f"Theme: {self.theme_name}")

    def cycle_brightness(self):
        values = (0.55, 0.75, 1.0)
        index = values.index(self.brightness) if self.brightness in values else 2
        self.brightness = values[(index + 1) % len(values)]
        self.apply_theme()
        self.notify(f"Dashboard brightness: {int(self.brightness * 100)}%")

    def toggle_units(self):
        self.units = "MPH" if self.units == "KM/H" else "KM/H"
        self.canvas.delete("static")
        self.create_display()
        self.refresh_controls()
        self.update_display()
        self.update_status()
        self.notify(f"Units: {'km/h' if self.units == 'KM/H' else 'mph'}")

    def speed_in_units(self, kmh):
        return kmh if self.units == "KM/H" else kmh / 1.609344

    def speed_unit(self):
        return "km/h" if self.units == "KM/H" else "mph"

    def speed_gauge_max(self):
        return MAX_SPEED_KMH if self.units == "KM/H" else MAX_SPEED_KMH / 1.609344

    def toggle_flag(self, name, label):
        value = not getattr(self, name)
        setattr(self, name, value)
        self.refresh_controls()
        self.notify(f"{label}: {'ON' if value else 'OFF'}")
        self.update_display()
        self.render_road()

    def toggle_headlights(self):
        self.toggle_flag("headlights", "Headlights")

    def toggle_left_signal(self):
        self.left_signal = not self.left_signal
        if self.left_signal:
            self.right_signal = self.hazards = False
        self.refresh_controls()
        self.notify(f"Left signal: {'ON' if self.left_signal else 'OFF'}")
        self.render_road()

    def toggle_right_signal(self):
        self.right_signal = not self.right_signal
        if self.right_signal:
            self.left_signal = self.hazards = False
        self.refresh_controls()
        self.notify(f"Right signal: {'ON' if self.right_signal else 'OFF'}")
        self.render_road()

    def toggle_hazards(self):
        self.hazards = not self.hazards
        if self.hazards:
            self.left_signal = self.right_signal = False
        self.refresh_controls()
        self.notify(f"Hazards: {'ON' if self.hazards else 'OFF'}")
        self.render_road()

    def toggle_wipers(self):
        self.toggle_flag("wipers", "Wipers")

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        try:
            self.root.attributes("-fullscreen", self.fullscreen)
        except self.tk.TclError:
            self.fullscreen = False
            self.notify("Fullscreen is unavailable")
        else:
            self.notify(f"Fullscreen: {'ON' if self.fullscreen else 'OFF'}")
        self.refresh_controls()

    def toggle_windshield(self):
        self.windshield = not self.windshield
        self.refresh_controls()
        self.notify(f"Windshield: {'ON' if self.windshield else 'OFF'}")
        self.render_road()

    def toggle_four_wheel_drive(self):
        self.toggle_flag("four_wheel_drive", "Four-wheel drive")

    def toggle_rev_match(self):
        self.toggle_flag("rev_match", "Rev match")

    def toggle_skip_shift(self):
        self.toggle_flag("skip_shift_prevention", "Skip-shift prevention")

    def toggle_handbrake_turn(self):
        self.toggle_flag("handbrake_turn", "Handbrake turn mode")

    def toggle_rain(self):
        self.weather = "CLEAR" if self.weather == "RAIN" else "RAIN"
        self.refresh_controls()
        self.notify(f"Weather: {self.weather}")
        self.render_road()

    def toggle_offroad(self):
        self.surface = "ROAD" if self.surface == "OFFROAD" else "OFFROAD"
        self.refresh_controls()
        self.notify(f"Surface: {self.surface}")
        self.render_road()

    def toggle_options_panel(self):
        if self.photo_mode:
            return
        self.options_open = not self.options_open
        self.options_frame.grid() if self.options_open else self.options_frame.grid_remove()
        self.notify("Options open" if self.options_open else "Options closed")

    def toggle_photo_mode(self):
        self.photo_mode = not self.photo_mode
        if self.photo_mode:
            self.top_bar.grid_remove()
            self.controls.grid_remove()
            self.options_frame.grid_remove()
            self.root.title(f"{CAR_NAME} - Photo Mode (P to exit)")
        else:
            self.top_bar.grid(row=0, column=0, sticky="ew")
            self.controls.grid(row=1, column=0, sticky="ew")
            if self.options_open:
                self.options_frame.grid(row=2, column=0, sticky="ew")
            self.root.title(f"{CAR_NAME} - Gear Dashboard")
        self.refresh_controls()
        self.update_status()
        self.notify("Photo mode" if self.photo_mode else "Photo mode off")

    def gauge_angle(self, value, maximum):
        return 135.0 + 270.0 * (value / maximum)

    def polar(self, cx, cy, radius, angle):
        radians = math.radians(angle)
        return cx + radius * math.cos(radians), cy + radius * math.sin(radians)

    def draw_gauge(self, cx, cy, radius, maximum, tick_step, label_step, redline=None, title="", unit_scale=1, bmw=False):
        face = "#101418" if bmw else self.c["face"]
        dial_text = "#f5f5f5" if bmw else self.c["text"]
        bezel = "#050507" if bmw else self.c["bezel"]
        edge = "#9aa3ad" if bmw else self.c["panel_edge"]
        self.canvas.create_oval(cx - radius - 8, cy - radius - 8, cx + radius + 8, cy + radius + 8,
                                fill=bezel, outline=edge, width=2, tags="static")
        self.canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                                fill=face, outline=edge, width=2, tags="static")
        value = 0.0
        while value <= maximum + 0.001:
            angle = self.gauge_angle(value, maximum)
            major = abs(value % label_step) < 0.001
            outer = self.polar(cx, cy, radius - 6, angle)
            inner = self.polar(cx, cy, radius - (22 if major else 14), angle)
            color = "#d32f2f" if redline is not None and value >= redline else dial_text
            self.canvas.create_line(inner[0], inner[1], outer[0], outer[1], fill=color,
                                    width=2 if major else 1, tags="static")
            if major:
                label_position = self.polar(cx, cy, radius - 38, angle)
                text = str(int(round(value / 1000))) if unit_scale == 1000 else str(int(value))
                self.canvas.create_text(label_position[0], label_position[1], text=text, fill=color,
                                        font=("Arial", 8 if unit_scale == 1000 else 9), tags="static")
            value += tick_step
        if redline is not None:
            redline_position = self.polar(cx, cy, radius - 52, self.gauge_angle(redline, maximum))
            self.canvas.create_text(redline_position[0], redline_position[1], text=f"{redline / 1000:.1f}",
                                    fill="#d32f2f", font=("Arial", 8), tags="static")
            maximum_position = self.polar(cx, cy, radius - 52, self.gauge_angle(maximum, maximum))
            self.canvas.create_text(maximum_position[0], maximum_position[1], text=f"{maximum / 1000:.1f}",
                                    fill="#b71c1c", font=("Arial", 8), tags="static")
            arc_points = []
            start_angle, end_angle = self.gauge_angle(redline, maximum), self.gauge_angle(maximum, maximum)
            for index in range(25):
                arc_points.extend(self.polar(cx, cy, radius - 10, start_angle + (end_angle - start_angle) * index / 24))
            self.canvas.create_line(*arc_points, fill="#d32f2f", width=4, tags="static")
        self.canvas.create_text(cx, cy + 55, text=title, fill=dial_text,
                                font=("Arial", 10, "bold"), tags="static")

    def draw_gear_pattern(self):
        left_x, center_x, right_x, reverse_x = 390, 500, 610, 650
        top_y, middle_y, bottom_y = 170, 240, 310
        self.gear_positions = {1: (left_x, top_y), 2: (left_x, bottom_y), 3: (center_x, top_y),
                               4: (center_x, bottom_y), 5: (right_x, top_y), 6: (right_x, bottom_y),
                               -1: (reverse_x, bottom_y), 0: (center_x, middle_y)}
        for x in (left_x, center_x, right_x):
            self.canvas.create_line(x, top_y, x, bottom_y, fill=self.c["panel_edge"], width=3, tags="static")
        self.canvas.create_line(left_x, middle_y, right_x, middle_y, fill=self.c["panel_edge"], width=3, tags="static")
        self.canvas.create_line(right_x, bottom_y, reverse_x, bottom_y, fill=self.c["panel_edge"], width=3, tags="static")
        for gear, position in self.gear_positions.items():
            if gear == 0:
                label_position = (position[0] + 30, position[1])
            elif position[1] == top_y:
                label_position = (position[0], position[1] - 22)
            else:
                label_position = (position[0], position[1] + 22)
            self.canvas.create_text(label_position[0], label_position[1], text=self.gear_text(gear),
                                    fill=self.c["text"], font=("Arial", 10, "bold"), tags="static")
        self.knob_x, self.knob_y = self.gear_positions[self.gear]

    def create_display(self):
        self.canvas.create_rectangle(10, 10, 990, 490, fill=self.c["panel"], outline=self.c["panel_edge"], width=2, tags="static")
        self.canvas.create_text(500, 43, text=CAR_NAME, fill=self.c["amber"], font=("Arial", 11, "bold"), tags="static")
        self.draw_gauge(210, 210, 115, MAX_RPM, 500, 1000, redline=REDLINE_RPM, title="RPM x1000", unit_scale=1000)
        self.draw_gauge(790, 210, 115, self.speed_gauge_max(), 25, 50, title="BMW SPEEDOMETER", unit_scale=1, bmw=True)
        self.canvas.create_text(790, 245, text="BMW", fill="#f5f5f5", font=("Arial", 12, "bold"), tags="static")
        self.draw_gear_pattern()
        self.canvas.create_text(900, 335, text="CLUTCH", fill=self.c["amber"], font=("Arial", 12, "bold"), tags="static")
        self.canvas.create_text(500, 475, text="DRAG OR USE ARROW KEYS TO SHIFT", fill=self.c["face"], font=("Arial", 9), tags="static")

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
            actions = {"Home": self.reset_game, "m": self.cycle_mode, "i": self.toggle_ignition,
                       "u": self.toggle_units, "t": self.cycle_theme, "p": self.toggle_photo_mode,
                       "o": self.toggle_options_panel, "l": self.toggle_headlights, "h": self.toggle_hazards,
                       "v": self.toggle_wipers, "g": self.toggle_ghost, "j": self.toggle_daily,
                       "f": self.toggle_fullscreen, "F11": self.toggle_fullscreen,
                       "k": self.toggle_windshield,
                       ",": self.toggle_left_signal, ".": self.toggle_right_signal}
            if key in actions:
                actions[key]()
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

    def handbrake_active(self):
        return self.mouse_handbrake or self.key_down("x")

    def press_hold(self, name):
        if name == "gas":
            self.mouse_gas = True
        elif name == "brake":
            self.mouse_brake = True
        elif name == "clutch":
            self.mouse_clutch = True
        elif name == "handbrake":
            self.mouse_handbrake = True
        elif name == "nitro":
            self.mouse_nitro = True
        elif name == "left":
            self.mouse_left = True
        elif name == "right":
            self.mouse_right = True
        self.update_display()
        self.render_road()

    def request_gear(self, target):
        if target == self.gear:
            self.knob_x, self.knob_y = self.gear_positions[target]
            return
        previous_gear = self.gear
        if self.skip_shift_prevention and previous_gear > 0 and target > 0 and abs(target - previous_gear) > 1:
            self.knob_x, self.knob_y = self.gear_positions[previous_gear]
            self.notify("Skip-shift prevented")
            return
        launching = previous_gear == 0 and target != 0 and abs(self.speed) < 1.0
        can_shift = (target == 0 or self.clutch_active() or (not launching and self.engine_rpm < MAX_RPM)
                     or (self.rev_match and previous_gear > target > 0))
        if can_shift:
            previous_rpm = self.engine_rpm
            rev_matched = self.rev_match and previous_gear > target > 0
            if rev_matched:
                target_rpm = self.wheel_rpm_for_gear(target)
                if target_rpm > self.engine_rpm:
                    self.engine_rpm = min(MAX_RPM - 100.0, target_rpm + 250.0)
            self.gear = target
            self.knob_x, self.knob_y = self.gear_positions[target]
            if previous_gear > 0 and target > previous_gear and self.mode_config["shift_rpm"] <= previous_rpm < REDLINE_RPM:
                self.efficient_shifts += 1
                self.efficient_shift_until = time.monotonic() + 2.0
                self.notify("Efficient shift!")
            elif rev_matched:
                self.notify("Rev-matched downshift")
            else:
                self.notify(f"Gear {self.gear_text(target)}")
        else:
            self.knob_x, self.knob_y = self.gear_positions[previous_gear]
            self.notify("Hold CLUTCH to launch" if launching else "Hold CLUTCH at the RPM limit before shifting")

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
        self.speed = self.distance = self.heading = self.steering = 0.0
        self.display_speed_kmh = 0.0
        self.engine_rpm = IDLE_RPM if self.ignition else 0.0
        self.throttle_position = 0.0
        self.clutch_engagement = 1.0
        self.limiter_active = False
        self.keys.clear()
        self.mouse_clutch = self.mouse_gas = self.mouse_brake = False
        self.mouse_handbrake = self.mouse_nitro = self.dragging_gear = False
        self.mouse_left = self.mouse_right = False
        self.efficient_shift_until, self.efficient_shifts = 0.0, 0
        self.top_speed_kmh = self.run_time = 0.0
        self.traction_control_active = False
        self.drive_force_smoothed = 0.0
        self.nitro = 100.0
        self.ghost_recording = False
        self.ghost_last_record = self.ghost_delta = 0.0
        self.daily_completed = False
        self.knob_x, self.knob_y = self.gear_positions[self.gear]
        self.notify("Reset")
        self.refresh_controls()
        self.update_display()
        self.render_road()
        self.update_status()

    def start_animation(self):
        if self.animation_job is None:
            self.last_tick = time.monotonic()
            self.animation_job = self.root.after(33, self.animate)

    def toggle_running(self):
        if self.running:
            self.running = False
            if self.animation_job is not None:
                self.root.after_cancel(self.animation_job)
                self.animation_job = None
            ghost_saved = self.ghost_recording and len(self.ghost_samples) > 1
            if ghost_saved:
                self.ghost_recording = False
                self.unlock_achievement("Ghost Keeper")
            final_score = self.efficient_shifts * 100 + int(self.top_speed_kmh) * 10
            self.best_score = max(self.best_score, final_score)
            message = f"Stopped - Score {final_score} | Best {self.best_score}"
            self.notify(message + (" | Ghost saved" if ghost_saved else ""))
        else:
            if not self.ignition:
                self.ignition = True
                self.engine_rpm = IDLE_RPM
            self.running = True
            self.start_animation()
            self.notify("Started")
        self.refresh_controls()
        self.update_status()

    def toggle_ignition(self):
        self.ignition = not self.ignition
        if self.ignition:
            self.engine_rpm = IDLE_RPM
            self.running = True
            self.start_animation()
            self.notify("Ignition on")
        else:
            self.running = False
            if self.animation_job is not None:
                self.root.after_cancel(self.animation_job)
                self.animation_job = None
            self.engine_rpm = self.throttle_position = 0.0
            self.notify("Ignition off")
        self.refresh_controls()
        self.update_display()
        self.update_status()

    def notify(self, text):
        self.message, self.message_until = text, time.monotonic() + 3.0

    def gear_text(self, gear):
        return "R" if gear == -1 else "N" if gear == 0 else str(gear)

    def on_press(self, event):
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        x0, y0, x1, y1 = self.clutch_rect
        if x0 <= x <= x1 and y0 <= y <= y1:
            self.mouse_clutch = True
        elif math.hypot(x - self.knob_x, y - self.knob_y) <= 45:
            self.dragging_gear = True
        self.update_display()

    def on_motion(self, event):
        if self.dragging_gear:
            self.knob_x, self.knob_y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
            self.update_display()

    def on_release(self, event):
        self.mouse_clutch = self.mouse_gas = self.mouse_brake = False
        self.mouse_handbrake = self.mouse_nitro = False
        self.mouse_left = self.mouse_right = False
        if self.dragging_gear:
            self.dragging_gear = False
            pointer_x = self.canvas.winfo_pointerx() - self.canvas.winfo_rootx()
            pointer_y = self.canvas.winfo_pointery() - self.canvas.winfo_rooty()
            x, y = self.canvas.canvasx(pointer_x), self.canvas.canvasy(pointer_y)
            nearest_gear, nearest_distance = self.gear, float("inf")
            for gear, position in self.gear_positions.items():
                distance = math.hypot(x - position[0], y - position[1])
                if distance < nearest_distance:
                    nearest_gear, nearest_distance = gear, distance
            if nearest_distance <= 65:
                self.request_gear(nearest_gear)
            self.knob_x, self.knob_y = self.gear_positions[self.gear]
        self.update_display()
        self.render_road()

    def wheel_rpm_for_gear(self, gear):
        if gear == 0:
            return 0.0
        ratio = abs(GEAR_RATIOS.get(gear, 1.0))
        return abs(self.speed) / WHEEL_RADIUS * ratio * FINAL_DRIVE * 60.0 / (2.0 * math.pi)

    def wheel_rpm(self):
        return self.wheel_rpm_for_gear(self.gear)

    def unlock_achievement(self, name):
        if name not in self.achievements:
            self.achievements.append(name)
            self.notify(f"Achievement: {name}")

    def make_daily_goal(self):
        seed = datetime.date.today().toordinal()
        return {"speed": 180 + seed % 4 * 20, "shifts": 2 + seed % 3}

    def daily_text(self):
        if not self.daily_challenge or not self.daily_goal:
            return ""
        goal = self.daily_goal
        state = "DONE" if self.daily_completed else "ACTIVE"
        return f"DAILY {state}: {goal['speed']} km/h + {goal['shifts']} efficient shifts"

    def toggle_daily(self):
        self.daily_challenge = not self.daily_challenge
        if self.daily_challenge:
            self.daily_goal = self.make_daily_goal()
            self.daily_completed = False
            self.reset_game()
            self.daily_challenge = True
            self.notify(f"Daily challenge: {self.daily_text()}")
        else:
            self.daily_goal = None
            self.daily_completed = False
            self.notify("Daily challenge off")
        self.refresh_controls()
        self.update_display()

    def toggle_ghost(self):
        self.ghost_enabled = not self.ghost_enabled
        if self.ghost_enabled:
            self.reset_game()
            if self.ghost_samples:
                self.ghost_recording = False
                self.notify("Ghost playback enabled")
            else:
                self.ghost_recording = True
                self.notify("Ghost recording started")
        else:
            self.ghost_recording = False
            self.notify("Ghost off")
        self.refresh_controls()
        self.update_display()
        self.render_road()

    def ghost_distance_at(self, seconds):
        if not self.ghost_samples:
            return 0.0
        for sample_time, sample_distance in self.ghost_samples:
            if sample_time >= seconds:
                return sample_distance
        return self.ghost_samples[-1][1]

    def preset_data(self):
        return {key: getattr(self, key) for key in PRESET_KEYS}

    def apply_preset(self, data):
        if data.get("mode") in DRIVE_MODES:
            self.mode = data["mode"]
        if data.get("units") in ("KM/H", "MPH"):
            self.units = data["units"]
        if data.get("theme_name") in THEMES:
            self.theme_name = data["theme_name"]
        if isinstance(data.get("brightness"), (int, float)):
            self.brightness = clamp(float(data["brightness"]), 0.55, 1.0)
        if data.get("weather") in ("CLEAR", "RAIN"):
            self.weather = data["weather"]
        if data.get("surface") in ("ROAD", "OFFROAD"):
            self.surface = data["surface"]
        for key in ("four_wheel_drive", "rev_match", "skip_shift_prevention", "handbrake_turn", "headlights",
                    "left_signal", "right_signal", "hazards", "wipers", "seatbelt", "door_ajar", "parking_brake", "windshield"):
            if isinstance(data.get(key), bool):
                setattr(self, key, data[key])
        if isinstance(data.get("nitro"), (int, float)):
            self.nitro = clamp(float(data["nitro"]), 0.0, 100.0)
        self.apply_theme()
        self.update_status()
        self.notify("Preset loaded")

    def save_preset(self):
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=(("Gear presets", "*.json"), ("All files", "*.*")))
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as preset_file:
                json.dump(self.preset_data(), preset_file, indent=2)
            self.notify("Preset saved")
        except OSError as error:
            self.notify(f"Save failed: {error}")

    def load_preset(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(filetypes=(("Gear presets", "*.json"), ("All files", "*.*")))
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as preset_file:
                data = json.load(preset_file)
            if not isinstance(data, dict):
                raise ValueError("Preset must be a JSON object")
            self.apply_preset(data)
        except (OSError, ValueError) as error:
            self.notify(f"Load failed: {error}")

    def update_physics(self, elapsed):
        previous_rpm = self.engine_rpm
        if not self.ignition:
            self.engine_rpm = approach(self.engine_rpm, 0.0, 3000.0 * elapsed)
            self.throttle_position = approach(self.throttle_position, 0.0, 4.0 * elapsed)
            self.speed = approach(self.speed, 0.0, 5.0 * elapsed)
            self.drive_force_smoothed = approach(self.drive_force_smoothed, 0.0, 20000.0 * elapsed)
            return
        self.run_time += elapsed
        mode = self.mode_config
        throttle_input = self.throttle_active()
        brake = self.brake_active()
        clutch_input = self.clutch_active()
        handbrake = self.handbrake_active()
        self.throttle_position = approach(self.throttle_position, 1.0 if throttle_input else 0.0, mode["throttle_rate"] * elapsed)
        target_engagement = 0.0 if clutch_input else 1.0
        engagement_rate = 5.0 if clutch_input else 2.5
        self.clutch_engagement = approach(self.clutch_engagement, target_engagement, engagement_rate * elapsed)
        self.limiter_active = self.engine_rpm >= MAX_RPM - 50.0
        steer = int(self.key_down("d") or self.mouse_right) - int(self.key_down("a") or self.mouse_left)
        steering_factor = 1.0 - math.exp(-8.0 * elapsed)
        self.steering += (steer * 0.5 - self.steering) * steering_factor
        nitro_requested = (self.mouse_nitro or self.key_down("b")) and self.nitro > 0.0 and self.gear != 0
        nitro_force = 0.0
        if nitro_requested:
            nitro_force = 5000.0
            self.nitro = max(0.0, self.nitro - 25.0 * elapsed)
            self.unlock_achievement("Nitro User")
        else:
            self.nitro = min(100.0, self.nitro + 2.0 * elapsed)
        ratio = abs(GEAR_RATIOS.get(self.gear, 1.0))
        direction = 1 if self.gear > 0 else -1 if self.gear < 0 else 0
        wheel_rpm = self.wheel_rpm()
        drive_force = 0.0
        if self.gear == 0 or self.clutch_engagement < 0.02:
            throttle_torque = 0.0 if self.limiter_active else engine_torque(self.engine_rpm) * self.throttle_position * mode["torque_factor"]
            idle_torque = clamp((IDLE_RPM - self.engine_rpm) * 2.0, 0.0, 150.0)
            friction_torque = 10.0 + self.engine_rpm * 0.005
            net_engine_torque = throttle_torque + idle_torque - friction_torque
            self.engine_rpm += net_engine_torque / ENGINE_INERTIA * 60.0 / (2.0 * math.pi) * elapsed
        elif self.clutch_engagement > 0.98 and wheel_rpm >= IDLE_RPM and abs(self.engine_rpm - wheel_rpm) < 150.0:
            self.engine_rpm = wheel_rpm
            if self.limiter_active:
                torque = 0.0
            elif self.throttle_position < 0.02:
                torque = -engine_braking_torque(self.engine_rpm) * mode["engine_brake"]
            else:
                torque = engine_torque(self.engine_rpm) * self.throttle_position * mode["torque_factor"]
            if time.monotonic() < self.efficient_shift_until and torque > 0.0:
                torque *= 1.2
            drive_force = direction * torque * ratio * FINAL_DRIVE * DRIVETRAIN_EFFICIENCY / WHEEL_RADIUS
        else:
            clutch_torque = CLUTCH_CAPACITY * self.clutch_engagement * math.tanh((self.engine_rpm - wheel_rpm) / 300.0)
            throttle_torque = 0.0 if self.limiter_active else engine_torque(self.engine_rpm) * self.throttle_position * mode["torque_factor"]
            idle_torque = clamp((IDLE_RPM - self.engine_rpm) * 2.0, 0.0, 150.0)
            friction_torque = 10.0 + self.engine_rpm * 0.005
            net_engine_torque = throttle_torque + idle_torque - clutch_torque - friction_torque
            self.engine_rpm += net_engine_torque / ENGINE_INERTIA * 60.0 / (2.0 * math.pi) * elapsed
            drive_force = direction * clutch_torque * ratio * FINAL_DRIVE * DRIVETRAIN_EFFICIENCY / WHEEL_RADIUS
            if time.monotonic() < self.efficient_shift_until and clutch_torque > 0.0:
                drive_force *= 1.2
        if nitro_force and direction:
            drive_force += direction * nitro_force
        grip = mode["grip"]
        if self.weather == "RAIN":
            grip *= 0.78
        if self.surface == "OFFROAD":
            grip *= 0.55
        if handbrake and self.handbrake_turn:
            grip *= 0.45
        grip *= 1.12 if self.four_wheel_drive else 0.9
        max_traction_force = grip * TRACTION_CONTROL * VEHICLE_MASS * 9.81
        self.traction_control_active = abs(drive_force) > max_traction_force
        if self.traction_control_active:
            drive_force = math.copysign(max_traction_force, drive_force)
        self.drive_force_smoothed = approach(self.drive_force_smoothed, drive_force, 20000.0 * elapsed)
        drive_force = self.drive_force_smoothed
        self.engine_rpm = clamp(self.engine_rpm, 0.0, MAX_RPM)
        self.limiter_active = self.engine_rpm >= MAX_RPM - 50.0
        speed = self.speed
        if abs(speed) > 0.05:
            drag_force = 0.5 * AIR_DENSITY * DRAG_COEFFICIENT * FRONTAL_AREA * speed * abs(speed)
            rolling_force = ROLLING_RESISTANCE
            if self.surface == "OFFROAD":
                rolling_force += 500.0
            if self.weather == "RAIN":
                rolling_force += 50.0
            rolling_force *= 1.0 if speed > 0.0 else -1.0
            speed += (drive_force - drag_force - rolling_force) / VEHICLE_MASS * elapsed
        else:
            speed += drive_force / VEHICLE_MASS * elapsed
        if brake or self.parking_brake:
            brake_force = BRAKE_FORCE if brake else BRAKE_FORCE * 0.75
            brake_delta = brake_force / VEHICLE_MASS * elapsed
            if speed > 0.0:
                speed = max(0.0, speed - brake_delta)
            elif speed < 0.0:
                speed = min(0.0, speed + brake_delta)
        if handbrake:
            brake_delta = BRAKE_FORCE * 0.45 / VEHICLE_MASS * elapsed
            if speed > 0.0:
                speed = max(0.0, speed - brake_delta)
            elif speed < 0.0:
                speed = min(0.0, speed + brake_delta)
        top_speed = mode["top_speed_kmh"]
        if self.surface == "OFFROAD":
            top_speed = min(top_speed, 120.0)
        self.speed = clamp(speed, -20.0, top_speed / 3.6)
        if abs(self.speed) > 1.0:
            turn_rate = (self.speed / 240.0) * math.tan(self.steering) * elapsed
            if handbrake and self.handbrake_turn:
                turn_rate *= 2.5
            self.heading = clamp(self.heading + turn_rate, -1.2, 1.2)
        self.distance += abs(self.speed) * elapsed
        current_speed_kmh = abs(self.speed) * 3.6
        self.top_speed_kmh = max(self.top_speed_kmh, current_speed_kmh)
        if abs(self.speed) < 0.05 and self.throttle_position < 0.05:
            self.speed = 0.0
        if current_speed_kmh >= 10.0:
            self.unlock_achievement("First Drive")
        if self.efficient_shifts >= 5:
            self.unlock_achievement("Efficient Shifter")
        if self.top_speed_kmh >= 250.0:
            self.unlock_achievement("Speed Demon")
        if self.weather == "RAIN" and current_speed_kmh >= 100.0:
            self.unlock_achievement("Rain Master")
        if self.surface == "OFFROAD" and current_speed_kmh >= 50.0:
            self.unlock_achievement("Off-road Explorer")
        if self.ghost_recording and self.run_time - self.ghost_last_record >= 0.1:
            self.ghost_samples.append((self.run_time, self.distance))
            self.ghost_last_record = self.run_time
        if self.ghost_enabled and self.ghost_samples and not self.ghost_recording:
            self.ghost_delta = self.distance - self.ghost_distance_at(self.run_time)
        if self.daily_challenge and self.daily_goal and not self.daily_completed:
            goal = self.daily_goal
            if self.top_speed_kmh >= goal["speed"] and self.efficient_shifts >= goal["shifts"]:
                self.daily_completed = True
                self.unlock_achievement("Daily Champion")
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
        self.canvas.create_line(shadow_tail[0], shadow_tail[1], shadow_tip[0], shadow_tip[1], fill="#000000", width=5, tags="dynamic")
        self.canvas.create_line(tail[0], tail[1], tip[0], tip[1], fill=color, width=3, tags="dynamic")
        self.canvas.create_oval(cx - 12, cy - 12, cx + 12, cy + 12, fill=self.c["bezel"], outline=self.c["line"], width=2, tags="dynamic")
        self.canvas.create_oval(cx - 6, cy - 6, cx + 6, cy + 6, fill=self.c["amber"], outline=self.c["text"], width=1, tags="dynamic")

    def draw_warning_light(self, x, y, label, active):
        oval_color = "#d32f2f" if active else self.c["panel_edge"]
        text_color = "#d32f2f" if active else self.c["text"]
        self.canvas.create_oval(x - 7, y - 7, x + 7, y + 7, fill=oval_color, outline=self.c["bezel"], tags="dynamic")
        self.canvas.create_text(x + 14, y, text=label, fill=text_color, anchor="w", font=("Arial", 9, "bold"), tags="dynamic")

    def update_display(self, elapsed=0.0):
        self.canvas.delete("dynamic")
        score = self.efficient_shifts * 100 + int(self.top_speed_kmh) * 10
        self.canvas.create_text(500, 22, text=f"SCORE {score} | TIME {format_time(self.run_time)} | BEST {self.best_score} | ACH {len(self.achievements)}/{len(ACHIEVEMENT_NAMES)}", fill=self.c["amber"], font=("Arial", 11, "bold"), tags="dynamic")
        now = datetime.datetime.now()
        self.canvas.create_text(500, 62, text=now.strftime("%H:%M:%S | %Y-%m-%d"), fill=self.c["face"], font=("Arial", 9), tags="dynamic")
        self.canvas.create_rectangle(450, 75, 550, 91, fill=self.mode_config["color"], outline="", tags="dynamic")
        self.canvas.create_text(500, 83, text=self.mode, fill="#000000" if self.mode == "NORMAL" else "#ffffff", font=("Arial", 9, "bold"), tags="dynamic")
        self.canvas.create_text(500, 112, text=f"GEAR {self.gear_text(self.gear)}", fill=self.c["amber"], font=("Arial", 20, "bold"), tags="dynamic")
        self.canvas.create_text(500, 135, text="MANUAL", fill=self.c["face"], font=("Arial", 9, "bold"), tags="dynamic")
        ghost_text = ""
        if self.ghost_enabled and self.ghost_samples and not self.ghost_recording:
            ghost_text = f"GHOST {self.ghost_delta:+.1f} m"
        elif self.ghost_recording:
            ghost_text = "GHOST RECORDING"
        if ghost_text:
            self.canvas.create_text(500, 153, text=ghost_text, fill=self.c["face"], font=("Arial", 8, "bold"), tags="dynamic")
        rpm_angle = self.gauge_angle(self.engine_rpm, MAX_RPM)
        rpm_color = "#d32f2f" if self.engine_rpm >= REDLINE_RPM else self.c["needle"]
        self.draw_needle(210, 210, 115, rpm_angle, rpm_color)
        self.canvas.create_text(210, 295, text=f"{int(self.engine_rpm)} RPM", fill=rpm_color, font=("Arial", 13, "bold"), tags="dynamic")
        self.canvas.create_rectangle(110, 325, 310, 340, fill=self.c["line"], outline=self.c["panel_edge"], width=1, tags="dynamic")
        self.canvas.create_rectangle(110, 325, 110 + 200 * self.throttle_position, 340, fill="#2e7d32", outline="", tags="dynamic")
        self.canvas.create_text(100, 332, text="THR", anchor="e", fill=self.c["text"], font=("Arial", 8, "bold"), tags="dynamic")
        if self.engine_rpm >= REDLINE_RPM:
            shift_text, shift_color = "REDLINE", "#ff5252"
        elif self.engine_rpm >= self.mode_config["shift_rpm"]:
            shift_text, shift_color = "SHIFT", "#4caf50"
        else:
            shift_text, shift_color = "", self.c["background"]
        self.canvas.create_text(210, 365, text=shift_text, fill=shift_color, font=("Arial", 14, "bold"), tags="dynamic")
        if time.monotonic() < self.efficient_shift_until:
            self.canvas.create_text(210, 390, text="EFFICIENT BOOST", fill=self.c["face"], font=("Arial", 10, "bold"), tags="dynamic")
        actual_speed_kmh = min(MAX_SPEED_KMH, abs(self.speed) * 3.6)
        self.display_speed_kmh = approach(self.display_speed_kmh, actual_speed_kmh, 120.0 * elapsed)
        speed_angle = self.gauge_angle(self.speed_in_units(self.display_speed_kmh), self.speed_gauge_max())
        self.draw_needle(790, 210, 115, speed_angle, "#ff1744")
        self.canvas.create_text(790, 295, text=f"{int(self.speed_in_units(actual_speed_kmh))} {self.speed_unit()}", fill="#f5f5f5", font=("Arial", 13, "bold"), tags="dynamic")
        self.canvas.create_rectangle(690, 325, 890, 340, fill=self.c["line"], outline=self.c["panel_edge"], width=1, tags="dynamic")
        self.canvas.create_rectangle(690, 325, 690 + 200 * (1.0 - self.clutch_engagement), 340, fill=self.c["amber"], outline="", tags="dynamic")
        self.canvas.create_text(680, 332, text="CLU", anchor="e", fill=self.c["text"], font=("Arial", 8, "bold"), tags="dynamic")
        lights = ((350, 355, "BAT", not self.ignition), (350, 385, "OIL", self.ignition and self.engine_rpm < IDLE_RPM - 100.0),
                  (350, 415, "TEMP", self.engine_rpm >= REDLINE_RPM), (500, 355, "TC", self.traction_control_active),
                  (500, 385, "SEAT", not self.seatbelt), (500, 415, "DOOR", self.door_ajar),
                  (650, 355, "PARK", self.parking_brake), (650, 385, "NITRO", self.mouse_nitro or self.key_down("b")))
        for x, y, label, active in lights:
            self.draw_warning_light(x, y, label, active)
        clutch_travel = 1.0 - self.clutch_engagement
        pressed = clutch_travel > 0.05
        x0, y0, x1, y1 = self.clutch_rect
        offset = 12.0 * clutch_travel
        self.canvas.create_oval(x0 - 12, y1 - 10 + offset, x1 + 12, y1 + 30 + offset, fill="#151515", outline="", tags="dynamic")
        self.canvas.create_polygon(x0, y0 + offset, x1, y0 + offset, x1, y1 + offset, x0, y1 + offset, fill=self.c["panel_edge"], outline=self.c["line"], width=3, tags="dynamic")
        self.canvas.create_polygon(x0 + 15, y0 + 15 + offset, x1 - 15, y0 + 15 + offset, x1 - 15, y1 - 15 + offset, x0 + 15, y1 - 15 + offset, fill=self.c["amber"] if pressed else self.c["bezel"], outline=self.c["text"], width=2, tags="dynamic")
        clutch_text = "IN" if self.clutch_active() else "OUT"
        self.canvas.create_text(900, 475, text=f"CLUTCH {clutch_text}", fill=self.c["face"], font=("Arial", 9), tags="dynamic")
        self.canvas.create_rectangle(350, 445, 650, 460, fill=self.c["line"], outline=self.c["panel_edge"], width=1, tags="dynamic")
        self.canvas.create_rectangle(350, 445, 350 + 300 * self.nitro / 100.0, 460, fill="#4fc3f7", outline="", tags="dynamic")
        self.canvas.create_text(350, 435, text=f"NITRO {int(self.nitro)}%", anchor="w", fill=self.c["text"], font=("Arial", 8, "bold"), tags="dynamic")
        self.canvas.create_oval(self.knob_x - 20, self.knob_y - 16, self.knob_x + 20, self.knob_y + 24, fill="#1c1c26", outline="", tags="dynamic")
        self.canvas.create_oval(self.knob_x - 18, self.knob_y - 18, self.knob_x + 18, self.knob_y + 18, fill=self.c["amber"], outline=self.c["text"], width=2, tags="dynamic")
        self.canvas.create_text(self.knob_x, self.knob_y, text=self.gear_text(self.gear), fill=self.c["text"], font=("Arial", 11, "bold"), tags="dynamic")
        footer = self.daily_text()
        if self.photo_mode:
            footer = "PHOTO MODE | Press P to exit"
        if footer:
            self.canvas.create_text(500, 487, text=footer, fill=self.c["amber"], font=("Arial", 8, "bold"), tags="dynamic")

    def render_road(self):
        canvas = self.road_canvas
        canvas.delete("road")
        c = self.road_c
        width, height, horizon = 1000, 250, 65
        center = 500 + clamp(self.heading * 100.0, -80.0, 80.0)
        if not self.city_ready:
            canvas.delete("city")
            canvas.create_rectangle(0, 0, width, height, fill=c["sky"], outline="", tags="city")
            canvas.create_rectangle(0, horizon, width, height, fill="#26332d", outline="", tags="city")
            self.draw_city(canvas, width, height, horizon, center)
            self.city_ready = True
        road_color = "#6d4c41" if self.surface == "OFFROAD" else c["road"]
        top_half, bottom_half = 30.0, 400.0
        canvas.create_polygon(center - top_half, horizon, center + top_half, horizon, center + bottom_half, height, center - bottom_half, height, fill=road_color, outline=c["line"], tags="road")
        for side in (-1, 1):
            canvas.create_polygon(
                center + side * top_half, horizon,
                center + side * (top_half + 24), horizon,
                center + side * (bottom_half + 42), height,
                center + side * bottom_half, height,
                fill="#59636b", outline="", tags="road"
            )
        if self.headlights:
            canvas.create_polygon(center - 100, height, center - 20, horizon, center + 20, horizon, center + 100, height, fill="#fff9c4", outline="", tags="road")
        for side in (-1, 1):
            canvas.create_line(center + side * top_half, horizon, center + side * bottom_half, height, fill=c["line"], width=3, tags="road")
        phase = (self.distance * 0.02) % 1.0
        for index in range(12):
            start = (index / 12.0 + phase) % 1.0
            end = min(1.0, start + 0.045)
            if end <= start:
                continue
            start_y = horizon + (height - horizon) * start
            end_y = horizon + (height - horizon) * end
            start_half = top_half + (bottom_half - top_half) * start
            end_half = top_half + (bottom_half - top_half) * end
            for lane in (-0.5, 0.0, 0.5):
                canvas.create_line(
                    center + lane * start_half, start_y,
                    center + lane * end_half, end_y,
                    fill=c["line"], width=max(1, int(1 + 3 * start)), tags="road"
                )
        self.draw_traffic(canvas, width, height, horizon, center)
        self.draw_player_car(canvas, width, height)
        if self.weather == "RAIN":
            tick = int(time.monotonic() * 12)
            for index in range(35):
                x, y = (index * 83 + tick * 17) % width, (index * 47 + tick * 31) % height
                canvas.create_line(x, y, x - 3, y + 12, fill="#90caf9", width=1, tags="road")
        if self.wipers:
            sweep = math.sin(time.monotonic() * 6.0) * 120.0
            canvas.create_line(250, height, 500 + sweep, horizon + 30, fill="#eceff1", width=4, tags="road")
            canvas.create_line(750, height, 500 - sweep, horizon + 30, fill="#eceff1", width=4, tags="road")
        blink = int(time.monotonic() * 2) % 2 == 0
        if blink:
            if self.left_signal or self.hazards:
                canvas.create_text(90, 210, text="<", fill=self.c["amber"], font=("Arial", 28, "bold"), tags="road")
            if self.right_signal or self.hazards:
                canvas.create_text(910, 210, text=">", fill=self.c["amber"], font=("Arial", 28, "bold"), tags="road")
        if self.ghost_enabled and self.ghost_samples:
            ghost_x = center + clamp(self.ghost_delta * 2.0, -150.0, 150.0)
            canvas.create_oval(ghost_x - 12, 210, ghost_x + 12, 234, outline="#b0bec5", width=2, tags="road")
            canvas.create_text(ghost_x, 200, text="GHOST", fill="#b0bec5", font=("Arial", 8, "bold"), tags="road")
        if self.windshield:
            self.draw_windshield(canvas, width, height)

    def draw_city(self, canvas, width, height, horizon, center):
        for index in range(18):
            x = index * 58 - 20
            building_height = 25 + (index * 37) % 55
            canvas.create_rectangle(x, horizon - building_height, x + 50, horizon, fill="#26333d", outline="#46535e", tags="city")
            for row in range(2):
                for column in range(3):
                    window_x = x + 7 + column * 14
                    window_y = horizon - building_height + 8 + row * 14
                    if window_y + 6 < horizon:
                        color = "#ffca28" if (index + row + column) % 4 == 0 else "#58717e"
                        canvas.create_rectangle(window_x, window_y, window_x + 5, window_y + 6, fill=color, outline="", tags="city")
        for side in (-1, 1):
            for index in reversed(range(5)):
                depth = 0.12 + index * 0.17
                base_y = horizon + (height - horizon) * depth
                road_half = 30 + 370 * depth
                inner_x = center + side * (road_half + 32)
                building_width = 48 + index * 24
                building_height = 45 + index * 28
                if side == 1:
                    x0, x1 = inner_x, inner_x + building_width
                else:
                    x0, x1 = inner_x - building_width, inner_x
                y0, y1 = base_y - building_height, base_y + 8
                color = ("#26343f", "#35424b", "#1f2a33")[index % 3]
                canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="#52616b", width=2, tags="city")
                canvas.create_rectangle(x0 + 5, y0 - 6, x1 - 5, y0, fill="#18232b", outline="#52616b", tags="city")
                columns = 3 if building_width > 65 else 2
                for row in range(3):
                    for column in range(columns):
                        window_x = x0 + 10 + column * (building_width - 20) / columns
                        window_y = y0 + 12 + row * 18
                        if window_x + 7 < x1 - 5 and window_y + 8 < y1 - 5:
                            window_color = "#ffca28" if (index + row + column + (side == 1)) % 4 == 0 else "#6f8794"
                            canvas.create_rectangle(window_x, window_y, window_x + 7, window_y + 8, fill=window_color, outline="", tags="city")
                if index % 2 == 0:
                    antenna_x = (x0 + x1) / 2
                    canvas.create_line(antenna_x, y0 - 6, antenna_x, y0 - 20, fill="#87949e", width=1, tags="city")

    def draw_traffic(self, canvas, width, height, horizon, center):
        for depth in (0.25, 0.5, 0.75):
            for side in (-1, 1):
                road_half = 30 + 370 * depth
                x = center + side * (road_half + 18)
                y = horizon + (height - horizon) * depth
                pole_height = 25 + 35 * depth
                canvas.create_line(x, y, x, y - pole_height, fill="#87949e", width=max(1, int(1 + 2 * depth)), tags="road")
                canvas.create_oval(x - 4, y - pole_height - 4, x + 4, y - pole_height + 4, fill="#ffca28", outline="#fff9c4", tags="road")
        depth = 0.32
        x = center + 30 + 370 * depth + 35
        y = horizon + (height - horizon) * depth
        canvas.create_line(x, y, x, y - 65, fill="#87949e", width=3, tags="road")
        canvas.create_rectangle(x - 7, y - 85, x + 7, y - 55, fill="#111111", outline="#87949e", tags="road")
        active = int(time.monotonic() / 4) % 3
        for index, color in enumerate(("#ff5252", "#ffca28", "#4caf50")):
            canvas.create_oval(x - 4, y - 81 + index * 8, x + 4, y - 73 + index * 8, fill=color if index == active else "#263238", outline="", tags="road")
        colors = ("#c62828", "#1565c0", "#f9a825", "#eceff1", "#6a1b9a")
        for index in range(5):
            direction = 1 if index % 2 == 0 else -1
            phase = (index * 0.19 + self.distance * 0.012 * direction + time.monotonic() * 0.025 * direction) % 1.0
            depth = 0.12 + phase * 0.78
            road_half = 30 + 370 * depth
            lane = -0.45 if direction == 1 else 0.45
            x = center + lane * road_half
            y = horizon + (height - horizon) * depth
            scale = 0.3 + depth * 0.7
            car_width, car_height = 42 * scale, 22 * scale
            color = colors[index]
            canvas.create_oval(x - car_width * 0.55, y + car_height * 0.25, x + car_width * 0.55, y + car_height * 0.65, fill="#111111", outline="", tags="road")
            canvas.create_rectangle(x - car_width / 2, y - car_height / 2, x + car_width / 2, y + car_height / 2, fill=color, outline="#111111", width=1, tags="road")
            canvas.create_polygon(
                x - car_width * 0.28, y - car_height * 0.45,
                x + car_width * 0.28, y - car_height * 0.45,
                x + car_width * 0.36, y + car_height * 0.05,
                x - car_width * 0.36, y + car_height * 0.05,
                fill=color, outline="#111111", tags="road"
            )
            canvas.create_polygon(
                x - car_width * 0.22, y - car_height * 0.35,
                x + car_width * 0.22, y - car_height * 0.35,
                x + car_width * 0.28, y - car_height * 0.05,
                x - car_width * 0.28, y - car_height * 0.05,
                fill="#8fb7c9", outline="", tags="road"
            )
            for wheel_side in (-1, 1):
                wheel_x = x + wheel_side * car_width * 0.42
                canvas.create_oval(wheel_x - 3 * scale, y + car_height * 0.25, wheel_x + 3 * scale, y + car_height * 0.55, fill="#111111", outline="", tags="road")
            light_color = "#ff5252" if direction == 1 else "#fff9c4"
            canvas.create_rectangle(x - car_width * 0.42, y + car_height * 0.35, x - car_width * 0.25, y + car_height * 0.48, fill=light_color, outline="", tags="road")
            canvas.create_rectangle(x + car_width * 0.25, y + car_height * 0.35, x + car_width * 0.42, y + car_height * 0.48, fill=light_color, outline="", tags="road")

    def draw_player_car(self, canvas, width, height):
        center_x = width / 2 + self.steering * 140
        center_y = height - 58
        angle = math.radians(clamp(self.steering * 55 + self.heading * 25, -35, 35))
        cosine, sine = math.cos(angle), math.sin(angle)

        def transform(x, y):
            return center_x + x * cosine - y * sine, center_y + x * sine + y * cosine

        def polygon(points, fill, outline="#111111", line_width=1):
            coordinates = [value for x, y in points for value in transform(x, y)]
            canvas.create_polygon(*coordinates, fill=fill, outline=outline, width=line_width, tags="road")

        canvas.create_oval(center_x - 55, center_y + 20, center_x + 55, center_y + 38, fill="#111111", outline="", tags="road")
        polygon([(-42, -32), (42, -32), (50, 28), (-50, 28)], "#c62828", "#7f1d1d", 2)
        polygon([(-28, -22), (28, -22), (34, 8), (-34, 8)], "#90caf9", "#212121")
        polygon([(-24, -18), (24, -18), (28, -2), (-28, -2)], "#263238")
        polygon([(-28, 12), (28, 12), (24, 23), (-24, 23)], "#263238")
        for side in (-1, 1):
            polygon([(side * 42 - 5, -20), (side * 42 + 5, -20), (side * 42 + 5, 18), (side * 42 - 5, 18)], "#111111", "#000000")
            polygon([(side * 28 - 6, -34), (side * 28 + 6, -34), (side * 28 + 6, -28), (side * 28 - 6, -28)], "#fff9c4", "#fff9c4")
            polygon([(side * 30 - 6, 25), (side * 30 + 6, 25), (side * 30 + 6, 31), (side * 30 - 6, 31)], "#ff5252", "#ff5252")

    def draw_windshield(self, canvas, width, height):
        frame = "#0b0e11"
        trim = "#46515a"
        glass = "#718894"
        canvas.create_polygon(
            42, 14, width - 42, 14, width - 92, height - 18, 92, height - 18,
            fill="", outline=trim, width=3, tags="road"
        )
        canvas.create_rectangle(0, 0, width, 14, fill=frame, outline="", tags="road")
        canvas.create_rectangle(0, height - 18, width, height, fill=frame, outline="", tags="road")
        canvas.create_polygon(0, 0, 48, 0, 108, height, 0, height, fill=frame, outline="", tags="road")
        canvas.create_polygon(width, 0, width - 48, 0, width - 108, height, width, height, fill=frame, outline="", tags="road")
        canvas.create_line(48, 14, 108, height - 18, fill="#65737d", width=2, tags="road")
        canvas.create_line(width - 48, 14, width - 108, height - 18, fill="#65737d", width=2, tags="road")
        canvas.create_polygon(65, 16, 300, 16, 282, 34, 78, 34, fill="#20262b", outline=trim, width=1, tags="road")
        canvas.create_polygon(width - 65, 16, width - 300, 16, width - 282, 34, width - 78, 34, fill="#20262b", outline=trim, width=1, tags="road")
        canvas.create_line(500, 14, 500, 31, fill=trim, width=4, tags="road")
        canvas.create_rectangle(455, 29, 545, 49, fill="#11171c", outline="#87949e", width=2, tags="road")
        canvas.create_rectangle(463, 33, 537, 44, fill="#354652", outline="", tags="road")
        canvas.create_text(500, 38, text="BMW", fill="#cfd8dc", font=("Arial", 7, "bold"), tags="road")
        canvas.create_line(145, 38, 100, 205, fill=glass, width=2, tags="road")
        canvas.create_line(174, 38, 129, 205, fill="#405661", width=1, tags="road")
        canvas.create_line(width - 145, 38, width - 100, 205, fill=glass, width=2, tags="road")
        canvas.create_line(width - 174, 38, width - 129, 205, fill="#405661", width=1, tags="road")
        canvas.create_polygon(90, height - 18, width - 90, height - 18, width - 130, height - 5, 130, height - 5, fill="#1b2126", outline=trim, width=1, tags="road")
        if not self.wipers:
            canvas.create_line(165, height - 25, 405, height - 45, fill="#080a0c", width=4, tags="road")
            canvas.create_line(width - 165, height - 25, width - 405, height - 45, fill="#080a0c", width=4, tags="road")
        if self.weather == "RAIN":
            for index in range(14):
                x = 120 + (index * 67) % 760
                y = 45 + (index * 37) % 150
                canvas.create_oval(x, y, x + 3, y + 7, fill="#9fc5d8", outline="", tags="road")

    def update_status(self):
        if self.photo_mode:
            text = "PHOTO MODE | Press P to exit"
        elif time.monotonic() < self.message_until:
            text = self.message
        else:
            clutch = "IN" if self.clutch_active() else "OUT"
            speed = int(self.speed_in_units(abs(self.speed) * 3.6))
            text = (f"{self.mode} | {self.gear_text(self.gear)} | {speed} {self.speed_unit()} | {int(self.engine_rpm)} RPM | "
                    f"Clutch {clutch} | Ignition {'ON' if self.ignition else 'OFF'} | {self.weather} | {self.surface} | "
                    "W/S gas/brake, A/D or LEFT/RIGHT steer, X handbrake, B nitro, I ignition, U units, L lights, H hazards, V wipers, "
                    "F/F11 fullscreen, K windshield, M mode, arrows/drag shift, Home reset")
        self.status.config(text=text)

    def animate(self):
        self.animation_job = None
        if not self.running:
            return
        now = time.monotonic()
        elapsed = min(now - self.last_tick, 0.05)
        self.last_tick = now
        self.update_physics(elapsed)
        self.update_display(elapsed)
        self.render_road()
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
