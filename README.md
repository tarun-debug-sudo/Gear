# Gear

A draggable, realistic involute gear-train simulation written in Python.

## RPM Clutch Challenge

`main.py` is a tkinter manual-shifting game with no car or road and a pure black background.

Run it with:

```
python main.py
```

On-screen controls:
- Drag the H-pattern gear stick or use the arrow keys to select `1`-`6`, `R`, or `N`
- Detailed analog RPM tachometer with bezel, redline arc, small limit labels, and RPM limiter
- Analog speedometer with smoothed needle movement and digital km/h readout
- **CLUTCH** pedal with press shadow/depression effect
- Top bar: **Reset** and **Quit**; **Start/Stop** is in the on-screen controls
- Analog shift light: green `SHIFT` near the redline, red `REDLINE` at the limit
- Retro cream-and-brown dashboard with gear/clutch readout and BAT/OIL/TEMP/TC warning lights
- On-screen MODE, Start/Stop, GAS, BRAKE, CLUTCH buttons and N/R/1-6 gear buttons
- ECO/NORMAL/SPORT mode badge on the dashboard
- Digital RPM readout plus throttle and clutch meter bars

Keyboard controls:
- `W`/`S`: throttle/brake
- `M`: cycle ECO/NORMAL/SPORT drive modes
- Arrow keys: shift through the H-pattern
- `C`, `Space`, or `Shift`: clutch
- `1`-`6`: forward gears
- `R`: reverse
- `N`: neutral
- `Home`: reset

Shift freely below the RPM limit; hold the clutch to shift at 7500 RPM. For quick upshifts, press **Right** for **2→3** and **4→5**, and **Down** for **3→4** and **5→6**. Press **Down** again from 4th for neutral. Higher gears allow higher speeds. The redline is 6500 RPM and the maximum is 7500 RPM.

## Drive modes

- **ECO:** softer torque, slower throttle response, earlier shift light, and a 140 km/h limit
- **NORMAL:** balanced torque, response, shift point, and top speed
- **SPORT:** sharper throttle, more torque, later shift light, and more grip
- No road or car exterior is rendered; all features stay on the dashboard

## Realistic physics

- Starts in neutral; hold the clutch to launch in first gear or reverse
- Engine torque curve, inertia, idle control, and RPM limiter
- Gradual clutch engagement and slip
- Gear ratios, final drive, drivetrain efficiency, drag, rolling resistance, and braking
- Traction control and smoothed drive force for efficient acceleration

## Efficient shifting

- Upshift between 5500 and 6500 RPM for an **Efficient shift!** acceleration bonus

## Time trial

- Score = efficient shifts × 100 + top speed × 10
- The timer runs only while the simulation is started
- **Stop** saves the best score; **Reset** clears the current run
