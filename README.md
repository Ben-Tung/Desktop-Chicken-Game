# Desktop-Chicken-Game

Side project to have some desktop chickens!

A little pixel-art chicken family that lives on your desktop. Each chicken,
egg, seed, and prop is its own tiny borderless window, so they wander around
right on top of your desktop rather than inside a single game window.

## Running it

Requirements: Python 3 with Tkinter (this ships with most Python installs;
on some Linux distros it's a separate package, e.g. `sudo apt install
python3-tk`). No other dependencies -- everything at runtime is pure
standard library, no `pip install` needed.

```
python3 chicken_pet.py
```

Run it from inside this folder (or anywhere -- it locates its own `assets/`
folder next to the script either way).

## What it does

- Chickens wander, get hungry, and path toward food you drop for them.
- Drag seed out of the feed bag and drop it anywhere to feed a chicken.
- Well-fed chickens lay eggs, which hatch into chicks and grow up into
  randomly colored adults -- the flock grows and diversifies over time.
- About half of all eggs come out golden instead: click one before it
  disappears for a cash payout, shown as a counter above the barn.
- Drag a chicken to pick it up and move it; a quick click (not a drag)
  startles it into a fast scamper.
- Right-click (or middle-click, or Ctrl+click) any chicken to shoo the whole
  flock away and quit -- each one bursts into feathers before it goes.
- The flock lives in a fenced, grassy pen with a barn and feed bag, with a
  gap in the fence they can wander out of onto the rest of the desktop.

## Platform notes

Built and tested primarily on Linux and macOS. Neither platform gets true
per-pixel window transparency in practice (macOS's Tk `-transparent`
attribute turned out to be unreliable across Tk versions, and plain X11
doesn't have a standard equivalent), so every window falls back to a plain
neutral-colored box instead of a fully transparent one. Windows may get real
colorkey transparency via `-transparentcolor`, though this hasn't been
tested as thoroughly.

## Project layout

- `chicken_pet.py` -- the entire app.
- `assets/` -- the sprite sheets and images actually loaded at runtime
  (`chicken_family.png`, `grass.png`, `fence.png`, `barn.png`,
  `feedbag.png`, `speechbubble.png`).
- `my-chicken.desktop`, `my-chicken-icon.png` -- an example Linux desktop
  launcher; the `.desktop` file has a hardcoded path from its original
  machine, so update `Exec=`/`Icon=` to match wherever you place this
  folder before using it.
- Everything else (`Pixel-Art Animated Chicken/`, `room_g16_chicken_family/`,
  the barn source JPG) is earlier-iteration reference material -- older
  sprite packs and source art kept around from before the game settled on
  its current look, not used by `chicken_pet.py` itself.
