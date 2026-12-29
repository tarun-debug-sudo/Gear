import math
import time

IDLE_RPM = 800.0
MAX_RPM = 7500.0
REDLINE_RPM = 6500.0
GEAR_RATIOS = {1: 3.5, 2: 2.1, 3: 1.4, 4: 1.0, 5: 0.8}


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


class GameApp:
    def __init__(self):
        import tkinter as tk

        self.tk = tk
        self.root = tk.Tk()
        self.root.title("RPM Clutch Challenge")
        self.root.geometry("800x600")
        self.root.configure(bg="#000000")
        bar = tk.Frame(self.root, bg="#1c1c26")
        bar.pack(side="top", fill="x")
        tk.Label(
            bar,
            text="RPM Clutch Challenge",
            bg="#1c1c26",
            fg="white",
            font=("Arial", 12, "bold"),
        ).pack(side="left", padx=6, pady=6)
        tk.Button(
            bar, text="Reset", command=self.reset_game, bg="#455a64", fg="white"
        ).pack(side="left", padx=6, pady=6)
        tk.Button(
            bar, text="Quit", command=self.quit_all, bg="#444444", fg="white"
        ).pack(side="left", padx=6, pady=6)
        self.status = tk.Label(
            self.root, bg="#000000", fg="#ffffff", anchor="w", font=("Arial", 11)
        )
        self.status.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(
            self.root, width=800, height=500, bg="#000000", highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        self.gear = 1
        self.engine_rpm = IDLE_RPM
        self.keys = set()
        self.mouse_clutch = False
        self.message = ""
        self.message_until = 0.0
        self.clutch_items = {}
        self.create_display()
        self.bind_events()
        self.last_tick = time.monotonic()
        self.update_display()
        self.update_status()

    def create_display(self):
        self.rpm_x0 = 60
        self.rpm_x1 = 740
        self.rpm_y0 = 80
        self.rpm_y1 = 130
        redline_x = self.rpm_x0 + (REDLINE_RPM / MAX_RPM) * (
            self.rpm_x1 - self.rpm_x0
        )
        self.canvas.create_rectangle(
            self.rpm_x0,
            self.rpm_y0,
            self.rpm_x1,
            self.rpm_y1,
            fill="#37474f",
            outline="#90a4ae",
            width=2,
            tags="rpm_static",
        )
        self.canvas.create_rectangle(
            self.rpm_x0 + 2,
            self.rpm_y0 + 2,
            redline_x,
            self.rpm_y1 - 2,
            fill="#2e7d32",
            outline="",
            tags="rpm_static",
        )
        self.canvas.create_rectangle(
            redline_x,
            self.rpm_y0 + 2,
            self.rpm_x1 - 2,
            self.rpm_y1 - 2,
            fill="#b71c1c",
            outline="",
            tags="rpm_static",
        )
        self.canvas.create_text(
            self.rpm_x0,
            self.rpm_y0 - 20,
            text="0 RPM",
            fill="#cfd8dc",
            anchor="w",
            font=("Arial", 12, "bold"),
            tags="rpm_static",
        )
        self.canvas.create_text(
            redline_x,
            self.rpm_y0 - 20,
            text=f"REDLINE {int(REDLINE_RPM)}",
            fill="#ffca28",
            font=("Arial", 12, "bold"),
            tags="rpm_static",
        )
        self.canvas.create_text(
            self.rpm_x1,
            self.rpm_y0 - 20,
            text=f"MAX {int(MAX_RPM)}",
            fill="#ff8a80",
            anchor="e",
            font=("Arial", 12, "bold"),
            tags="rpm_static",
        )
        self.canvas.create_text(
            400,
            170,
            text="ENGINE RPM",
            fill="#cfd8dc",
            font=("Arial", 16, "bold"),
            tags="rpm_static",
        )
        rect = (590, 300, 740, 450)
        x0, y0, x1, y1 = rect
        base = self.canvas.create_polygon(
            x0, y0, x1, y0, x1, y1, x0, y1,
            fill="#37474f",
            outline="#90a4ae",
            width=3,
            tags="clutch",
        )
        pad = self.canvas.create_polygon(
            x0 + 15, y0 + 15, x1 - 15, y0 + 15, x1 - 15, y1 - 15, x0 + 15, y1 - 15,
            fill="#78909c",
            outline="#cfd8dc",
            width=2,
            tags="clutch",
        )
        label = self.canvas.create_text(
            (x0 + x1) / 2,
            y0 - 25,
            text="CLUTCH",
            fill="#ffffff",
            font=("Arial", 16, "bold"),
            tags="clutch",
        )
        self.clutch_items = {"rect": rect, "base": base, "pad": pad, "label": label}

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
            if key == "Home":
                self.reset_game()
            else:
                self.handle_gear_key(key)
        self.keys.add(key)

    def on_key_release(self, event):
        self.keys.discard(self.normalize_key(event))

    def key_down(self, *names):
        return any(name in self.keys for name in names)

    def clutch_active(self):
        return self.mouse_clutch or self.key_down("c", "Shift_L", "Shift_R")

    def throttle_active(self):
        return self.key_down("w", "Up")

    def handle_gear_key(self, key):
        if key in "12345":
            gear = int(key)
        elif key == "n":
            gear = 0
        else:
            return
        if key == "n" or self.clutch_active() or self.engine_rpm < 1500.0:
            self.gear = gear
            self.notify(f"Gear {self.gear_text(gear)}")
        else:
            self.notify("Hold CLUTCH before shifting")

    def reset_game(self):
        self.gear = 1
        self.engine_rpm = IDLE_RPM
        self.keys.clear()
        self.mouse_clutch = False
        self.notify("Reset")

    def notify(self, text):
        self.message = text
        self.message_until = time.monotonic() + 3.0

    def gear_text(self, gear):
        if gear == 0:
            return "N"
        return str(gear)

    def on_press(self, event):
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        x0, y0, x1, y1 = self.clutch_items["rect"]
        if x0 <= x <= x1 and y0 <= y <= y1:
            self.mouse_clutch = True
            self.update_display()

    def on_release(self, event):
        if self.mouse_clutch:
            self.mouse_clutch = False
            self.update_display()

    def update_physics(self, elapsed):
        previous_rpm = self.engine_rpm
        throttle = self.throttle_active()
        clutch = self.clutch_active()
        if clutch or self.gear == 0:
            target_rpm = IDLE_RPM + (5500.0 if throttle else 0.0)
            response = 6.0
        else:
            ratio = GEAR_RATIOS.get(self.gear, 1.0)
            target_rpm = IDLE_RPM + (
                (1800.0 + ratio * 900.0) if throttle else 0.0
            )
            response = 3.0
        self.engine_rpm += (target_rpm - self.engine_rpm) * (
            1.0 - math.exp(-response * elapsed)
        )
        self.engine_rpm = clamp(self.engine_rpm, 0.0, MAX_RPM)
        if previous_rpm < REDLINE_RPM <= self.engine_rpm:
            self.notify("REDLINE - shift up or press CLUTCH")
        if previous_rpm < MAX_RPM <= self.engine_rpm:
            self.notify("RPM LIMIT REACHED - shift up or press CLUTCH")

    def update_display(self):
        self.canvas.delete("rpm_dynamic")
        rpm = self.engine_rpm
        x = self.rpm_x0 + (rpm / MAX_RPM) * (self.rpm_x1 - self.rpm_x0)
        color = "#ffca28" if rpm >= REDLINE_RPM else "#ffffff"
        self.canvas.create_line(
            x,
            self.rpm_y0 - 5,
            x,
            self.rpm_y1 + 5,
            fill=color,
            width=3,
            tags="rpm_dynamic",
        )
        self.canvas.create_text(
            400,
            220,
            text=f"{int(rpm)} RPM",
            fill=color,
            font=("Arial", 36, "bold"),
            tags="rpm_dynamic",
        )
        self.canvas.create_text(
            400,
            270,
            text="REDLINE ZONE" if rpm >= REDLINE_RPM else "SAFE RPM",
            fill=color,
            font=("Arial", 16, "bold"),
            tags="rpm_dynamic",
        )
        active = self.clutch_active()
        self.canvas.itemconfigure(
            self.clutch_items["pad"], fill="#ffca28" if active else "#78909c"
        )

    def update_status(self):
        if time.monotonic() < self.message_until:
            text = self.message
        else:
            clutch = "IN" if self.clutch_active() else "OUT"
            text = (
                f"GEAR {self.gear_text(self.gear)} | "
                f"RPM LIMIT {int(REDLINE_RPM)}-{int(MAX_RPM)} | Clutch {clutch} | "
                "W throttle, C/Shift clutch, 1-5/N gears, Home reset"
            )
        self.status.config(text=text)

    def animate(self):
        now = time.monotonic()
        elapsed = min(now - self.last_tick, 0.05)
        self.last_tick = now
        self.update_physics(elapsed)
        self.update_display()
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
