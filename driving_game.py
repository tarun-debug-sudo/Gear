import math
import time
from dataclasses import dataclass

SKY = "#87ceeb"
ROAD = "#424242"
ROAD_ALT = "#484848"
GRASS = "#2e7d32"
GRASS_ALT = "#388e3c"
LINE = "#f9f9f9"
GEAR_RATIOS = {-1: 3.0, 0: 1.0, 1: 3.5, 2: 2.1, 3: 1.4, 4: 1.0, 5: 0.8}


@dataclass
class CarState:
    x: float = 0.0
    y: float = 0.0
    heading: float = 0.0
    speed: float = 0.0
    steering: float = 0.0


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def box_faces(center, size):
    cx, cy, cz = center
    sx, sy, sz = (value / 2.0 for value in size)
    x0, x1 = cx - sx, cx + sx
    y0, y1 = cy - sy, cy + sy
    z0, z1 = cz - sz, cz + sz
    return [
        [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
        [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
        [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)],
        [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
    ]


def oriented_box_faces(car, center, size):
    cosine = math.cos(car.heading)
    sine = math.sin(car.heading)

    def transform(point):
        lateral, forward, height = point
        return (
            car.x + cosine * lateral + sine * forward,
            car.y - sine * lateral + cosine * forward,
            height,
        )

    return [
        [transform(point) for point in face]
        for face in box_faces(center, size)
    ]


class GameApp:
    def __init__(self):
        import tkinter as tk

        self.tk = tk
        self.root = tk.Tk()
        self.root.title("3D Manual Driving Game")
        self.root.geometry("1000x760")
        self.root.configure(bg=SKY)
        bar = tk.Frame(self.root, bg="#1c1c26")
        bar.pack(side="top", fill="x")
        self.mode_button = tk.Button(
            bar, text="Switch Mode", command=self.toggle_mode, bg="#00838f", fg="white"
        )
        self.mode_button.pack(side="left", padx=6, pady=6)
        tk.Button(
            bar, text="Reset", command=self.reset_game, bg="#455a64", fg="white"
        ).pack(side="left", padx=6, pady=6)
        tk.Button(
            bar, text="Quit", command=self.quit_all, bg="#444444", fg="white"
        ).pack(side="left", padx=6, pady=6)
        self.status = tk.Label(
            self.root, bg="#101018", fg="#ffffff", anchor="w", font=("Arial", 11)
        )
        self.status.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(
            self.root, width=1000, height=700, bg=SKY, highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        self.car = CarState()
        self.mode = "arcade"
        self.gear = 1
        self.auto_gear = 1
        self.engine_rpm = 800
        self.distance = 0.0
        self.keys = set()
        self.mouse_pedals = set()
        self.message = ""
        self.message_until = 0.0
        self.focal = 500.0
        self.camera_distance = 350.0
        self.camera_height = 180.0
        self.horizon = 180.0
        self.pedals = {}
        self.create_pedals()
        self.bind_events()
        self.last_tick = time.monotonic()
        self.update_pedals()
        self.render_world()
        self.update_status()

    def bind_events(self):
        self.canvas.bind("<ButtonPress-1>", self.on_press)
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
            if key in ("m", "Tab"):
                self.toggle_mode()
            elif key == "Home":
                self.reset_game()
            elif self.mode == "manual":
                self.handle_gear_key(key)
        self.keys.add(key)

    def on_key_release(self, event):
        self.keys.discard(self.normalize_key(event))

    def key_down(self, *names):
        return any(name in self.keys for name in names)

    def handle_gear_key(self, key):
        if key in "12345":
            gear = int(key)
        elif key == "r":
            gear = -1
        elif key == "n":
            gear = 0
        else:
            return
        if key == "n" or self.pedal_active("clutch") or abs(self.car.speed) < 5.0:
            self.gear = gear
            self.notify(f"Manual gear {self.gear_text(gear)}")
        else:
            self.notify("Hold C or Shift for the clutch before shifting")

    def toggle_mode(self):
        self.mode = "manual" if self.mode == "arcade" else "arcade"
        self.mouse_pedals.clear()
        self.set_clutch_visible(self.mode == "manual")
        if self.mode == "manual":
            self.gear = 1
            self.notify("Manual: hold C/Shift for clutch, 1-5 gears, R reverse, N neutral")
        else:
            self.notify("Arcade mode: automatic transmission")
        self.update_pedals()

    def reset_game(self):
        self.car = CarState()
        self.distance = 0.0
        self.gear = 1
        self.auto_gear = 1
        self.engine_rpm = 800
        self.keys.clear()
        self.mouse_pedals.clear()
        self.notify("Car reset")

    def notify(self, text):
        self.message = text
        self.message_until = time.monotonic() + 3.0

    def pedal_active(self, name):
        if name in self.mouse_pedals:
            return True
        if name == "gas":
            return self.key_down("w", "Up")
        if name == "brake":
            return self.key_down("s", "Down")
        if name == "clutch":
            return self.key_down("c", "Shift_L", "Shift_R")
        return False

    def create_pedals(self):
        definitions = [
            ("gas", (700, 500, 780, 620), "GAS"),
            ("brake", (800, 500, 880, 620), "BRAKE"),
            ("clutch", (900, 500, 980, 620), "CLUTCH"),
        ]
        for name, rect, label in definitions:
            x0, y0, x1, y1 = rect
            base = self.canvas.create_polygon(
                x0, y0, x1, y0, x1, y1, x0, y1,
                fill="#37474f",
                outline="#90a4ae",
                width=2,
                tags="pedal",
            )
            pad = self.canvas.create_polygon(
                x0 + 10, y0 + 10, x1 - 10, y0 + 10, x1 - 10, y1 - 10, x0 + 10, y1 - 10,
                fill="#78909c",
                outline="#cfd8dc",
                width=2,
                tags="pedal",
            )
            text = self.canvas.create_text(
                (x0 + x1) / 2,
                y0 - 15,
                text=label,
                fill="#102a43",
                font=("Arial", 12, "bold"),
                tags="pedal",
            )
            self.pedals[name] = {"rect": rect, "base": base, "pad": pad, "label": text}
        self.set_clutch_visible(False)

    def set_clutch_visible(self, visible):
        state = "normal" if visible else "hidden"
        for key in ("base", "pad", "label"):
            self.canvas.itemconfigure(self.pedals["clutch"][key], state=state)

    def update_pedals(self):
        for name, items in self.pedals.items():
            active = self.pedal_active(name) and (name != "clutch" or self.mode == "manual")
            self.canvas.itemconfigure(
                items["pad"], fill="#ffca28" if active else "#78909c"
            )

    def pedal_hit(self, event):
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        for name, items in self.pedals.items():
            if name == "clutch" and self.mode == "arcade":
                continue
            x0, y0, x1, y1 = items["rect"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                return name
        return None

    def on_press(self, event):
        pedal = self.pedal_hit(event)
        if pedal:
            self.mouse_pedals.add(pedal)
            self.update_pedals()

    def on_release(self, event):
        if self.mouse_pedals:
            self.mouse_pedals.clear()
            self.update_pedals()

    def project(self, point):
        cosine = math.cos(self.car.heading)
        sine = math.sin(self.car.heading)
        forward_x, forward_y = sine, cosine
        right_x, right_y = cosine, -sine
        camera_x = self.car.x - forward_x * self.camera_distance
        camera_y = self.car.y - forward_y * self.camera_distance
        relative_x = point[0] - camera_x
        relative_y = point[1] - camera_y
        depth = relative_x * forward_x + relative_y * forward_y
        lateral = relative_x * right_x + relative_y * right_y
        vertical = point[2] - self.camera_height
        if depth <= 20.0:
            return 0.0, 0.0, depth
        screen_x = 500.0 + self.focal * lateral / depth
        screen_y = self.horizon - self.focal * vertical / depth
        return screen_x, screen_y, depth

    def add_world_polygon(self, commands, points, fill, outline="#212121", width=1):
        projected = [self.project(point) for point in points]
        if any(point[2] <= 20.0 for point in projected):
            return
        depth = sum(point[2] for point in projected) / len(projected)
        coordinates = [coordinate for point in projected for coordinate in point[:2]]
        commands.append((depth, coordinates, fill, outline, width))

    def render_world(self):
        self.canvas.delete("world")
        commands = []
        start_index = math.floor((self.car.y - 400.0) / 200.0)
        end_index = math.floor((self.car.y + 2400.0) / 200.0)
        for index in range(start_index, end_index + 1):
            y0 = index * 200.0
            y1 = y0 + 200.0
            grass_fill = GRASS if index % 2 == 0 else GRASS_ALT
            road_fill = ROAD if index % 2 == 0 else ROAD_ALT
            self.add_world_polygon(
                commands,
                [(-2000, y0, 0), (-300, y0, 0), (-300, y1, 0), (-2000, y1, 0)],
                grass_fill,
                grass_fill,
            )
            self.add_world_polygon(
                commands,
                [(300, y0, 0), (2000, y0, 0), (2000, y1, 0), (300, y1, 0)],
                grass_fill,
                grass_fill,
            )
            self.add_world_polygon(
                commands,
                [(-300, y0, 0), (300, y0, 0), (300, y1, 0), (-300, y1, 0)],
                road_fill,
                road_fill,
            )
            for x in (-280.0, 280.0):
                self.add_world_polygon(
                    commands,
                    [(x - 5, y0, 1), (x + 5, y0, 1), (x + 5, y1, 1), (x - 5, y1, 1)],
                    LINE,
                    LINE,
                )
            if index % 2 == 0:
                self.add_world_polygon(
                    commands,
                    [(-10, y0 + 20, 1), (10, y0 + 20, 1), (10, y1 - 20, 1), (-10, y1 - 20, 1)],
                    LINE,
                    LINE,
                )
        for index in range(start_index, end_index + 1):
            if index % 3 != 0:
                continue
            for side in (-1, 1):
                x = side * 450.0
                y = index * 200.0 + 100.0
                for face in box_faces((x, y, 40), (30, 30, 80)):
                    self.add_world_polygon(commands, face, "#6d4c41")
                for face in box_faces((x, y, 130), (90, 90, 100)):
                    self.add_world_polygon(commands, face, "#1b5e20")
        car_parts = [
            ((0, 0, 55), (180, 360, 70), "#c62828"),
            ((0, -20, 115), (150, 180, 70), "#90caf9"),
            ((95, 120, 35), (30, 70, 70), "#212121"),
            ((-95, 120, 35), (30, 70, 70), "#212121"),
            ((95, -120, 35), (30, 70, 70), "#212121"),
            ((-95, -120, 35), (30, 70, 70), "#212121"),
            ((55, 185, 60), (30, 10, 20), "#ffeb3b"),
            ((-55, 185, 60), (30, 10, 20), "#ffeb3b"),
            ((55, -185, 60), (30, 10, 20), "#b71c1c"),
            ((-55, -185, 60), (30, 10, 20), "#b71c1c"),
        ]
        for center, size, fill in car_parts:
            for face in oriented_box_faces(self.car, center, size):
                self.add_world_polygon(commands, face, fill)
        for _, coordinates, fill, outline, width in sorted(
            commands, key=lambda command: command[0], reverse=True
        ):
            self.canvas.create_polygon(
                *coordinates,
                fill=fill,
                outline=outline,
                width=width,
                tags="world",
            )

    def choose_auto_gear(self):
        if self.car.speed < -1.0:
            return -1
        speed = abs(self.car.speed)
        if speed < 1.0:
            return 0
        if speed < 60.0:
            return 1
        if speed < 110.0:
            return 2
        if speed < 170.0:
            return 3
        if speed < 230.0:
            return 4
        return 5

    def update_physics(self, elapsed):
        gas = self.pedal_active("gas")
        brake = self.pedal_active("brake")
        steer = int(self.key_down("d", "Right")) - int(self.key_down("a", "Left"))
        steering_factor = 1.0 - math.exp(-8.0 * elapsed)
        self.car.steering += (steer * 0.5 - self.car.steering) * steering_factor
        acceleration = 0.0
        if self.mode == "arcade":
            self.auto_gear = self.choose_auto_gear()
            if gas:
                acceleration += 150.0
            if brake:
                if self.car.speed > 2.0:
                    acceleration -= 240.0
                else:
                    acceleration -= 100.0
            acceleration -= self.car.speed * 0.35
            self.car.speed += acceleration * elapsed
            self.car.speed = clamp(self.car.speed, -100.0, 320.0)
            if abs(self.car.speed) < 0.5 and not gas and not brake:
                self.car.speed = 0.0
        else:
            clutch = self.pedal_active("clutch")
            if self.gear != 0 and not clutch and gas:
                direction = 1 if self.gear > 0 else -1
                acceleration = direction * 220.0 / max(1, abs(self.gear))
            if brake:
                if self.car.speed > 2.0:
                    acceleration -= 240.0
                elif self.car.speed < -2.0:
                    acceleration += 240.0
                else:
                    acceleration = 0.0
                    self.car.speed = 0.0
            acceleration -= self.car.speed * 0.35
            self.car.speed += acceleration * elapsed
            self.car.speed = clamp(self.car.speed, -120.0, 320.0)
            if abs(self.car.speed) < 0.5 and not gas:
                self.car.speed = 0.0
        if abs(self.car.x) > 300.0:
            self.car.speed *= max(0.0, 1.0 - 0.8 * elapsed)
        self.car.heading += (self.car.speed / 240.0) * math.tan(self.car.steering) * elapsed
        forward_x = math.sin(self.car.heading)
        forward_y = math.cos(self.car.heading)
        self.car.x += forward_x * self.car.speed * elapsed
        self.car.y += forward_y * self.car.speed * elapsed
        self.distance += abs(self.car.speed) * elapsed
        gear = self.auto_gear if self.mode == "arcade" else self.gear
        clutch = self.mode == "manual" and self.pedal_active("clutch")
        if clutch or gear == 0 or abs(self.car.speed) < 5.0:
            rpm = 800.0 + (5500.0 if gas else 0.0)
        else:
            ratio = GEAR_RATIOS.get(gear, 1.0)
            rpm = max(800.0, abs(self.car.speed) * ratio * 10.0 + (500.0 if gas else 0.0))
        self.engine_rpm = int(clamp(rpm, 0.0, 7500.0))

    def gear_text(self, gear):
        if gear == -1:
            return "R"
        if gear == 0:
            return "N"
        return str(gear)

    def update_status(self):
        if time.monotonic() < self.message_until:
            text = self.message
        else:
            gear = self.auto_gear if self.mode == "arcade" else self.gear
            speed_kmh = int(abs(self.car.speed) * 0.6)
            text = (
                f"{self.mode.upper()} | Gear {self.gear_text(gear)} | "
                f"{speed_kmh} km/h | {self.engine_rpm} RPM | {self.distance:.0f} m"
            )
            if self.mode == "manual":
                clutch = "IN" if self.pedal_active("clutch") else "OUT"
                text += f" | Clutch {clutch}"
            text += " | W/S gas/brake, A/D steer, M mode, Home reset"
        self.status.config(text=text)

    def animate(self):
        now = time.monotonic()
        elapsed = min(now - self.last_tick, 0.05)
        self.last_tick = now
        self.update_physics(elapsed)
        self.update_pedals()
        self.render_world()
        self.update_status()
        self.root.after(33, self.animate)

    def quit_all(self):
        self.root.destroy()

    def run(self):
        self.animate()
        self.root.mainloop()


def main():
    try:
        app = GameApp()
    except ImportError as error:
        raise SystemExit(f"Tkinter is required to run this program: {error}")
    app.run()


if __name__ == "__main__":
    main()
