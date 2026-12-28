# Gear

A single-file Python gear-train simulation with involute tooth flanks, standard addendum and dedendum proportions, backlash, correct center distances, inverse tooth-count ratios, and meshing phase offsets.

## Run

```bash
python3 gear_train.py
```

No third-party packages are required. Tkinter must be available; it is included with most desktop Python installations and is provided by `python3-tk` on many Linux systems.

## Controls

- Drag a gear and release it near its dashed socket to snap it into mesh.
- **Assemble** animates all gears into their correct positions.
- **Disassemble** returns the gears to their scattered positions.
- **Start** runs the train after all three gears are seated.
- **Stop**, **Faster**, **Slower**, and **Quit** control playback.

The 8-tooth middle gear is an idler: it reverses direction while the 12-tooth driver and 16-tooth output rotate together.
