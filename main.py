import io
import math
import struct
import time
import wave

IDLE_RPM = 800.0
MAX_RPM = 7500.0
REDLINE_RPM = 6500.0
SHIFT_RPM = 5500.0
MAX_SPEED_KMH = 240.0
BACKGROUND = "#000000"
GEAR_RATIOS = {-1: 3.0, 0: 1.0, 1: 3.5, 2: 2.1, 3: 1.4, 4: 1.0, 5: 0.8}
GEAR_RPM_FACTOR = 28.0
ARROW_GEAR_MOVES = {
    1: {"Right": 3, "Down": 2},
    2: {"Up": 1, "Right": 3},
    3: {"Left": 1, "Right": 5, "Down": 0},
    4: {"Up": 3, "Left": 2, "Right": 5},
    5: {"Left": 3, "Down": -1},
    -1: {"Up": 5, "Left": 4},
    0: {"Up": 3, "Down": 4, "Left": 1, "Right": 5},
}


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


class SoundManager:
    def __init__(self, root):
        self.root = root
        self.enabled = True
        self.engine_band = None
        self.engine_sounds = {}
        try:
            import winsound

            self.winsound = winsound
        except ImportError:
            self.winsound = None

    def toggle(self):
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop()
        else:
            self.engine_band = None
        return self.enabled

    def tone_wav(self, frequency, duration):
        sample_rate = 22050
        frame_count = int(sample_rate * duration)
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(sample_rate)
            frames = bytearray()
            for index in range(frame_count):
                time_value = index / sample_rate
                attack = min(1.0, index / (sample_rate * 0.01))
                release = min(1.0, (frame_count - index) / (sample_rate * 0.02))
                envelope = max(0.0, min(attack, release))
                sample = int(
                    12000
                    * envelope
                    * math.sin(2.0 * math.pi * frequency * time_value)
                )
                frames.extend(struct.pack("<h", sample))
            output.writeframes(bytes(frames))
        return buffer.getvalue()

    def engine_wav(self, band, frequency):
        if band in self.engine_sounds:
            return self.engine_sounds[band]
        sample_rate = 22050
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(sample_rate)
            frames = bytearray()
            for index in range(sample_rate):
                time_value = index / sample_rate
                modulation = 0.75 + 0.25 * math.sin(2.0 * math.pi * 4.0 * time_value)
                value = modulation * (
                    0.6 * math.sin(2.0 * math.pi * frequency * time_value)
                    + 0.3 * math.sin(2.0 * math.pi * frequency * 2.0 * time_value)
                    + 0.1 * math.sin(2.0 * math.pi * frequency * 3.0 * time_value)
                )
                frames.extend(struct.pack("<h", int(10000 * value)))
            output.writeframes(bytes(frames))
        self.engine_sounds[band] = buffer.getvalue()
        return self.engine_sounds[band]

    def play_tone(self, frequency=880, duration=0.08):
        if not self.enabled:
            return
        if self.winsound is None:
            self.root.bell()
            return
        self.winsound.PlaySound(
            self.tone_wav(frequency, duration),
            self.winsound.SND_MEMORY | self.winsound.SND_ASYNC,
        )

    def set_engine_rpm(self, rpm):
        if not self.enabled or self.winsound is None:
            return
        if rpm < 1500:
            band, frequency = 0, 45
        elif rpm < 3000:
            band, frequency = 1, 65
        elif rpm < 4500:
            band, frequency = 2, 85
        elif rpm < 6000:
            band, frequency = 3, 110
        else:
            band, frequency = 4, 140
        if band != self.engine_band:
            self.engine_band = band
            self.winsound.PlaySound(
                self.engine_wav(band, frequency),
                self.winsound.SND_MEMORY
                | self.winsound.SND_ASYNC
                | self.winsound.SND_LOOP,
            )

    def stop(self):
        self.engine_band = None
        if self.winsound is not None:
            self.winsound.PlaySound(None, self.winsound.SND_PURGE)


class GameApp:
    def __init__(self):
        import tkinter as tk

        self.tk = tk
        self.root = tk.Tk()
        self.root.title("RPM Clutch Challenge")
        self.root.geometry("1000x760")
        self.root.configure(bg=BACKGROUND)
        self.sound = SoundManager(self.root)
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
        self.sound_button = tk.Button(
            bar, text="Sound: On", command=self.toggle_sound, bg="#00838f", fg="white"
        )
        self.sound_button.pack(side="left", padx=6, pady=6)
        self.status = tk.Label(
            self.root, bg=BACKGROUND, fg="#ffffff", anchor="w", font=("Arial", 11)
        )
        self.status.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(
            self.root, width=1000, height=700, bg=BACKGROUND, highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        self.gear = 1
        self.speed = 0.0
        self.engine_rpm = IDLE_RPM
        self.keys = set()
        self.mouse_clutch = False
        self.dragging_gear = False
        self.message = ""
        self.message_until = 0.0
        self.efficient_shift_until = 0.0
        self.previous_clutch = False
        self.clutch_rect = (800, 480, 930, 650)
        self.gear_positions = {}
        self.knob_x = 0.0
        self.knob_y = 0.0
        self.create_display()
        self.bind_events()
        self.last_tick = time.monotonic()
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
            cx - radius,
            cy - radius,
            cx + radius,
            cy + radius,
            fill=BACKGROUND,
            outline="#90a4ae",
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
                "#ff5252"
                if redline is not None and value >= redline
                else "#cfd8dc"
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
                fill="#ff5252",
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
                fill="#ff8a80",
                font=("Arial", 8),
                tags="static",
            )
        self.canvas.create_text(
            cx,
            cy + 65,
            text=title,
            fill="#cfd8dc",
            font=("Arial", 10, "bold"),
            tags="static",
        )

    def draw_gear_pattern(self):
        left_x, center_x, right_x = 180, 300, 420
        top_y, middle_y, bottom_y = 470, 550, 630
        self.gear_positions = {
            1: (left_x, top_y),
            2: (left_x, bottom_y),
            3: (center_x, top_y),
            4: (center_x, bottom_y),
            5: (right_x, top_y),
            -1: (right_x, bottom_y),
            0: (center_x, middle_y),
        }
        for x in (left_x, center_x, right_x):
            self.canvas.create_line(
                x, top_y, x, bottom_y, fill="#37474f", width=3, tags="static"
            )
        self.canvas.create_line(
            left_x,
            middle_y,
            right_x,
            middle_y,
            fill="#37474f",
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
                fill="#cfd8dc",
                font=("Arial", 10, "bold"),
                tags="static",
            )
        self.knob_x, self.knob_y = self.gear_positions[self.gear]

    def create_display(self):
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
            fill="#ffffff",
            font=("Arial", 14, "bold"),
            tags="static",
        )
        self.canvas.create_text(
            300,
            680,
            text="DRAG OR USE ARROW KEYS TO SHIFT",
            fill="#cfd8dc",
            font=("Arial", 10),
            tags="static",
        )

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
        return self.key_down("w")

    def brake_active(self):
        return self.key_down("s")

    def request_gear(self, target):
        if target == self.gear:
            self.knob_x, self.knob_y = self.gear_positions[target]
            return
        if target == 0 or self.clutch_active() or self.engine_rpm < MAX_RPM:
            previous_gear = self.gear
            previous_rpm = self.engine_rpm
            self.gear = target
            self.knob_x, self.knob_y = self.gear_positions[target]
            self.sound.play_tone(660, 0.06)
            if (
                previous_gear > 0
                and target > previous_gear
                and SHIFT_RPM <= previous_rpm < REDLINE_RPM
            ):
                self.efficient_shift_until = time.monotonic() + 2.0
                self.notify("Efficient shift!")
            else:
                self.notify(f"Gear {self.gear_text(target)}")
        else:
            self.knob_x, self.knob_y = self.gear_positions[self.gear]
            self.sound.play_tone(300, 0.12)
            self.notify("Hold CLUTCH at the RPM limit before shifting")

    def handle_gear_key(self, key):
        if key in ("Left", "Right", "Up", "Down"):
            moves = ARROW_GEAR_MOVES.get(self.gear, {})
            if key in moves:
                self.request_gear(moves[key])
            return
        if key in "12345":
            target = int(key)
        elif key == "r":
            target = -1
        elif key == "n":
            target = 0
        else:
            return
        self.request_gear(target)

    def reset_game(self):
        self.gear = 1
        self.speed = 0.0
        self.engine_rpm = IDLE_RPM
        self.keys.clear()
        self.mouse_clutch = False
        self.dragging_gear = False
        self.efficient_shift_until = 0.0
        self.previous_clutch = False
        self.knob_x, self.knob_y = self.gear_positions[self.gear]
        self.notify("Reset")

    def toggle_sound(self):
        enabled = self.sound.toggle()
        self.sound_button.config(text=f"Sound: {'On' if enabled else 'Off'}")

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
        if self.mouse_clutch:
            self.mouse_clutch = False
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

    def update_physics(self, elapsed):
        previous_rpm = self.engine_rpm
        throttle = self.throttle_active()
        brake = self.brake_active()
        clutch = self.clutch_active()
        if clutch != self.previous_clutch:
            self.sound.play_tone(440 if clutch else 520, 0.04)
            self.previous_clutch = clutch
        ratio = GEAR_RATIOS.get(self.gear, 1.0)
        if clutch or self.gear == 0:
            target_rpm = IDLE_RPM + (6500.0 if throttle else 0.0)
            response = 6.0
        else:
            target_rpm = max(
                IDLE_RPM,
                abs(self.speed) * ratio * GEAR_RPM_FACTOR
                + (300.0 if throttle else 0.0),
            )
            response = 4.0
        self.engine_rpm += (target_rpm - self.engine_rpm) * (
            1.0 - math.exp(-response * elapsed)
        )
        self.engine_rpm = clamp(self.engine_rpm, 0.0, MAX_RPM)
        self.sound.set_engine_rpm(self.engine_rpm)
        acceleration = 0.0
        if throttle and self.gear != 0 and not clutch and self.engine_rpm < MAX_RPM:
            direction = 1 if self.gear > 0 else -1
            acceleration = direction * (30.0 + ratio * 10.0)
            if time.monotonic() < self.efficient_shift_until:
                acceleration *= 1.25
        if brake:
            if self.speed > 2.0:
                self.speed -= 120.0 * elapsed
            elif self.speed < -2.0:
                self.speed += 120.0 * elapsed
            else:
                self.speed = 0.0
        elif not throttle:
            coast = 15.0 if clutch or self.gear == 0 else 8.0
            if self.speed > 0.0:
                self.speed = max(0.0, self.speed - coast * elapsed)
            elif self.speed < 0.0:
                self.speed = min(0.0, self.speed + coast * elapsed)
        self.speed += acceleration * elapsed
        self.speed = clamp(self.speed, -80.0, MAX_SPEED_KMH)
        if abs(self.speed) < 0.5 and not throttle:
            self.speed = 0.0
        if previous_rpm < SHIFT_RPM <= self.engine_rpm:
            self.sound.play_tone(880, 0.08)
            self.notify("SHIFT NOW")
        if previous_rpm < REDLINE_RPM <= self.engine_rpm:
            self.sound.play_tone(1200, 0.15)
            self.notify("REDLINE - shift up or press CLUTCH")
        if previous_rpm < MAX_RPM <= self.engine_rpm:
            self.sound.play_tone(1200, 0.20)
            self.notify("RPM LIMIT REACHED - shift up or press CLUTCH")

    def draw_needle(self, cx, cy, radius, angle, color):
        tip = self.polar(cx, cy, radius - 25, angle)
        tail = self.polar(cx, cy, 20, angle + 180.0)
        self.canvas.create_line(
            tail[0], tail[1], tip[0], tip[1], fill=color, width=3, tags="dynamic"
        )
        self.canvas.create_oval(
            cx - 10,
            cy - 10,
            cx + 10,
            cy + 10,
            fill="#37474f",
            outline="#cfd8dc",
            width=2,
            tags="dynamic",
        )

    def update_display(self):
        self.canvas.delete("dynamic")
        rpm_angle = self.gauge_angle(self.engine_rpm, MAX_RPM)
        rpm_color = "#ff5252" if self.engine_rpm >= REDLINE_RPM else "#ffffff"
        self.draw_needle(250, 230, 160, rpm_angle, rpm_color)
        if self.engine_rpm >= REDLINE_RPM:
            shift_text, shift_color = "REDLINE", "#ff5252"
        elif self.engine_rpm >= SHIFT_RPM:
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
                fill="#90caf9",
                font=("Arial", 10, "bold"),
                tags="dynamic",
            )
        speed_kmh = min(MAX_SPEED_KMH, abs(self.speed))
        speed_angle = self.gauge_angle(speed_kmh, MAX_SPEED_KMH)
        self.draw_needle(750, 230, 160, speed_angle, "#90caf9")
        pressed = self.clutch_active()
        x0, y0, x1, y1 = self.clutch_rect
        offset = 10 if pressed else 0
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
            fill="#37474f",
            outline="#90a4ae",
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
            fill="#ffca28" if pressed else "#78909c",
            outline="#cfd8dc",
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
            fill="#ffca28",
            outline="#ffffff",
            width=2,
            tags="dynamic",
        )

    def update_status(self):
        if time.monotonic() < self.message_until:
            text = self.message
        else:
            clutch = "IN" if self.clutch_active() else "OUT"
            speed_kmh = int(abs(self.speed))
            text = (
                f"GEAR {self.gear_text(self.gear)} | {speed_kmh} km/h | "
                f"{int(self.engine_rpm)} RPM | Clutch {clutch} | "
                "W/S throttle/brake, C/Shift clutch, arrows/drag shift, 1-5/R/N, Home reset"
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
        self.sound.stop()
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
