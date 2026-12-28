# Gear

A single-file Python simulation of a 3D inline engine with draggable timing gears, involute tooth flanks, backlash, correct center distances, inverse tooth-count ratios, and meshing phase offsets.

## Run

```bash
python3 gear_train.py
```

No third-party packages are required. Tkinter must be available; it is included with most desktop Python installations and is provided by `python3-tk` on many Linux systems.

## Controls

- Drag a timing gear and release it near its dashed socket to snap it into mesh.
- **Assemble** animates all gears into their correct positions.
- **Start** turns on the engine.
- Hold the **GAS** pedal to accelerate; release it to return to idle.
- **Disassemble**, **Faster**, **Slower**, **Stop**, and **Quit** control the simulation.

The engine renders projected 3D cylinder liners, piston boxes, connecting rods, crank pins, and a crankshaft. The 8-tooth middle timing gear is an idler: it reverses direction while the 12-tooth driver and 16-tooth output rotate together.
