# Gear

Two single-file Python/Tkinter demonstrations with no third-party dependencies:

- `gear_train.py`: a projected 3D inline engine with draggable involute timing gears and a gas pedal.
- `driving_game.py`: a 3D driving game with Arcade and Manual transmission modes.

## Run the driving game

```bash
python3 driving_game.py
```

## Game controls

- **W / Up**: gas
- **S / Down**: brake; in Arcade mode, hold at a stop to reverse
- **A / D** or **Left / Right**: steer
- **M** or **Tab**: switch between Arcade and Manual modes
- **Home**: reset the car
- **C** or **Shift**: clutch in Manual mode
- **1–5**: select a forward gear in Manual mode
- **R**: reverse gear in Manual mode
- **N**: neutral in Manual mode

The GAS, BRAKE, and CLUTCH pedals can also be held with the mouse. Manual gear changes require the clutch except at very low speed.

## Run the engine demo

```bash
python3 gear_train.py
```

Tkinter must be available; it is included with most desktop Python installations and is provided by `python3-tk` on many Linux systems.
