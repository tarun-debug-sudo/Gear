# Gear

A draggable, realistic involute gear-train simulation written in Python.

## RPM Clutch Challenge

`main.py` is a tkinter manual-shifting game with no car or road and a pure black background. The screen shows only the RPM/redline limits and an on-screen clutch control.

Run it with:

```
python main.py
```

On-screen controls:
- RPM bar with green safe range, red redline zone, and maximum RPM marker
- **CLUTCH** pedal, hold with the mouse
- Top bar: **Reset** and **Quit**

Keyboard controls:
- `W` or `Up`: throttle
- `C` or `Shift`: clutch
- `1`-`5`: forward gears
- `N`: neutral
- `Home`: reset

Hold the clutch before shifting above 1500 RPM. The redline is 6500 RPM and the maximum is 7500 RPM.
