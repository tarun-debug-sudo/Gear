# Gear

A manual-shifting driving game written in Python with tkinter. The BMW M5 dashboard includes a city road with buildings, traffic, a turnable player car, a detailed windshield, analog gauges, a BMW-style speedometer, on-screen controls, and optional driving assists. It starts in fullscreen when the platform supports it.

## Run

```
python main.py
```

Tkinter is required. The car is a BMW M5 profile with a 7000 RPM redline, 7500 RPM limiter, six forward gears, reverse, and a 350 km/h maximum in NORMAL, SPORT, and ULTRA SPORT. ECO is limited to 140 km/h.

## Controls

- `W`/`S`: throttle/brake
- `A`/`D` or the on-screen `LEFT`/`RIGHT` buttons: steer and turn the player car
- `C`, `Space`, or `Shift`: clutch
- Arrow keys or dragging the gear knob: H-pattern shifting
- `1`-`6`: forward gears; `R`: reverse; `N`: neutral
- `X`: handbrake; `B`: nitro while held
- `I`: ignition start/stop
- `M`: cycle ECO/NORMAL/SPORT/ULTRA SPORT
- `U`: switch km/h and mph
- `F` or `F11`: toggle fullscreen (enabled at startup)
- `K`: toggle the windshield
- `L`: headlights; `,`/`.` : left/right turn signals
- `H`: hazard lights; `V`: windshield wipers
- `T`: switch RETRO/MODERN dashboard theme
- `P`: photo mode; press `P` again to exit
- `O`: open the options panel
- `J`: daily challenge; `G`: ghost recording/playback
- `Home`: reset the current run

The screen also provides Start/Stop, Ignition, Units, Theme, Brightness, Photo, Fullscreen, Options, GAS, BRAKE, CLUTCH, HANDBRAKE, NITRO, LEFT/RIGHT steering, gear, light, signal, hazard, wiper, windshield, 4WD, rain, off-road, rev-match, skip-shift, save, load, daily, and ghost buttons. The options panel contains seatbelt, door-ajar, parking-brake, and handbrake-turn controls.

## Dashboard and road features

- City buildings with lit windows, sidewalks, streetlights, traffic lights, and moving traffic cars
- Cached static city artwork for faster rendering; only dynamic road, traffic, and dashboard items redraw each frame
- Visible BMW player car that rotates and shifts with A/D or on-screen steering
- Analog RPM gauge and BMW-style speedometer with digital readouts and a shift light
- km/h and mph displays
- Startup fullscreen with F/F11 toggling and a detailed windshield with A-pillars, mirror, reflections, wiper rests, rain droplets, and animated wipers
- Ignition-controlled engine start and stop
- Headlights, blinking turn signals, hazard lights, and rain
- Live clock and date
- Battery, oil, temperature, traction-control, seatbelt, door, parking-brake, and nitro warnings
- Adjustable dashboard brightness and RETRO/MODERN themes
- Photo mode for a clean dashboard/road view

## Driving features

- BMW M5-inspired mass, torque curve, gear ratios, final drive, clutch capacity, brakes, drag, and rolling resistance
- Gradual clutch engagement and slip, engine inertia, idle control, and RPM limiting
- ECO/NORMAL/SPORT/ULTRA SPORT torque, throttle, engine-braking, grip, and speed characteristics
- Rev-match downshifting and optional skip-shift prevention
- Nitrous boost with a finite rechargeable nitro meter
- Handbrake braking and optional handbrake-turn handling
- Optional four-wheel drive
- Rain and off-road grip/rolling-resistance effects; off-road speed is limited to 120 km/h

## Challenges and presets

- Achievement tracking for first drive, efficient shifting, speed, nitro, rain, off-road, daily challenges, and ghost runs
- Date-seeded daily speed and efficient-shift goals
- Ghost recording and playback with distance-delta display
- JSON save/load driving presets through file dialogs
- Score = efficient shifts × 100 + top speed × 10; Stop saves the best score
