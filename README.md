# Gear

A draggable, realistic involute gear-train simulation written in Python.

## RPM Clutch Challenge

`main.py` is a tkinter manual-shifting game with no car or road and a pure black background.

Run it with:

```
python main.py
```

On-screen controls:
- Drag the H-pattern gear stick or use the arrow keys to select `1`-`5`, `R`, or `N`
- Analog RPM tachometer with small redline/maximum labels and an RPM limiter
- Analog speedometer
- **CLUTCH** pedal with press shadow/depression effect
- Top bar: **Reset**, **Quit**, and **Sound: On/Off**
- Analog shift light: green `SHIFT` near the redline, red `REDLINE` at the limit

Keyboard controls:
- `W`/`S`: throttle/brake
- Arrow keys: shift through the H-pattern
- `C` or `Shift`: clutch
- `1`-`5`: forward gears
- `R`: reverse
- `N`: neutral
- `Home`: reset

Shift freely below the RPM limit; hold the clutch to shift at 7500 RPM. For quick upshifts, press **Right** for **2→3** and **4→5**. Higher gears allow higher speeds. The redline is 6500 RPM and the maximum is 7500 RPM.

## Sound and efficient shifting

- Engine loop, clutch click, shift click, shift warning, and redline warning sounds
- Windows uses `winsound`; other platforms use system bell sounds for events
- Upshift between 5500 and 6500 RPM for an **Efficient shift!** acceleration bonus
