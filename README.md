# Gear

A single-file Python gear-train and car-assembly simulation with involute tooth flanks, standard addendum and dedendum proportions, backlash, correct center distances, inverse tooth-count ratios, and meshing phase offsets.

## Run

```bash
python3 gear_train.py
```

No third-party packages are required. Tkinter must be available; it is included with most desktop Python installations and is provided by `python3-tk` on many Linux systems.

## Controls

- Drag a gear and release it near its dashed socket to snap it into mesh.
- **Assemble** animates all gears into their correct positions.
- **Disassemble** returns the gears to their scattered positions.
- **Build Car** flies the body panels, lights, bumpers, and wheels into place around the gear train. **Remove Car** hides the assembly again.
- **Start** runs the gear train. After the car is assembled, it also runs the pistons, connecting rods, crankshaft, and wheels.
- **Stop**, **Faster**, **Slower**, and **Quit** control playback.

The 8-tooth middle gear is an idler: it reverses direction while the 12-tooth driver and 16-tooth output rotate together.
