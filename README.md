# Desktop-Chicken-Game

Side project to have some desktop chickens!

A little pixel-art chicken family, in its own resizable window. Every
chicken, egg, seed, and prop is a plain item on one shared canvas -- no more
separate floating windows per entity. The window can be resized, but never
smaller than the fenced pen itself; growing it reveals more free-range grass
around the pen.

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
- Right-click (or middle-click, or Ctrl+click) a chicken to delete just that
  one, with a feather-burst animation.
- Right-click the barn for a Shop / Save & Quit / Reset & Quit menu -- it's
  the only way to close the app. Save keeps your chicken count and money for
  next launch; Reset wipes it for a fresh start.
- The shop (opened from the barn menu) sells a few cosmetic hats and a
  nametag; affordable items show in gold, unaffordable ones in red.
- The flock lives in a fenced, grassy pen with a barn and feed bag, with a
  gap in the fence they can wander out of onto the free-range grass beyond
  it. Shrink the window and a chicken caught outside gets teleported back
  inside the fence.

## Platform notes

Everything is drawn as items on a single shared canvas with a normal, opaque
background, so there's nothing platform-specific about how it renders --
unlike an earlier version of this app, which gave each entity its own
transparent floating window and had to work around per-platform window
transparency quirks. Built and tested primarily on Linux and macOS; should
work identically on Windows.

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
