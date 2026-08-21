#!/usr/bin/env python3
"""A little pixel-art chicken family, in its own resizable window.

Uses the "chicken_family" sprite sheet (egg / baby chick / adult color
variants) plus feedbag.png / speechbubble.png in assets/. Adult chickens
occasionally get hungry (shown by a speech bubble over their head) and
will path straight for the nearest seed on the ground; drag seed out of
the feed bag and drop it anywhere to feed them. Every 5th seed a chicken
eats, it lays an egg shortly after, which incubates, hatches into a baby
chick, and grows up into a randomly-colored adult -- so the flock slowly
grows and diversifies on its own.

Left-click (a quick click, not a drag) startles a chicken into a fast
scamper; drag to pick one up and move it. Right-click a chicken to
delete just that one, with a feather-burst animation. Right-click the
barn for a Shop / Save & Quit / Reset & Quit menu -- it's the only way
to close the app.

The window can be resized, but never smaller than the fenced pen itself;
growing it reveals more free-range grass around the pen.

Everything is drawn as items on a single shared canvas (no more
per-entity floating windows), so there's no window transparency to fake
and nothing platform-specific about how it renders.
"""
import json
import math
import os
import random
import tkinter as tk

SAVE_PATH = os.path.join(os.path.expanduser("~"), ".chicken_pet_save.json")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SHEET_PATH = os.path.join(SCRIPT_DIR, "assets", "chicken_family.png")
FEEDBAG_PATH = os.path.join(SCRIPT_DIR, "assets", "feedbag.png")
BUBBLE_PATH = os.path.join(SCRIPT_DIR, "assets", "speechbubble.png")
GRASS_PATH = os.path.join(SCRIPT_DIR, "assets", "grass.png")
FENCE_PATH = os.path.join(SCRIPT_DIR, "assets", "fence.png")
BARN_PATH = os.path.join(SCRIPT_DIR, "assets", "barn.png")

CELL = 16  # native pixel size of one sprite frame in the sheet
TICK_MS = 90

CANVAS_BG_COLOR = "#3b7d4f"  # grass tile's dominant color -- shown only for the
                              # instant before a newly-exposed resize area is tiled
INITIAL_WINDOW_MARGIN = (240, 180)  # extra width/height beyond the pen's own
                                     # footprint, so a strip of free-range grass is
                                     # visible on first launch (capped to the monitor)
RESIZE_DEBOUNCE_MS = 60  # settle time after the last <Configure> before re-tiling

MAX_POPULATION = 40

# (away-view row, front-view row) per adult color variant, and how big to
# draw it. The sheet draws each variant twice: once facing away from the
# camera (no face visible) and once facing the camera/side-on (face + beak
# visible). All three are just different color variants of the same
# full-grown chicken, picked at random on growth.
VARIANT_ROWS = {
    "adult_0": (0, 1),
    "adult_1": (2, 3),
    "adult_2": (4, 5),
}
ADULT_VARIANTS = ["adult_0", "adult_1", "adult_2"]
VARIANT_ZOOM = {"adult_0": 5, "adult_1": 5, "adult_2": 5}
GROWTH_TICKS = (150, 260)  # baby -> adult

# the baby chick is a single small standing sprite (no walk cycle of its
# own) -- row 2, columns 3 (forward-facing) and 4 (backward-facing), 1-indexed
BABY_ZOOM = 3
BABY_SPRITE_ROW = 1
BABY_FRONT_COL = 2
BABY_AWAY_COL = 3

# within each adult row, column 5 (away) / column 6 (front) is a distinct
# "scamper" pose; it's excluded from the normal walk cycle and instead
# tacked onto a 3-frame run cycle used for the startled fast-scamper
# reaction to a click
WALK_COLS = {"away": (4, 6), "front": (4, 5)}
SCAMPER_COL = {"away": 5, "front": 6}
PECK_COL = 7  # curled/pecking-down pose

EGG_ROW = 0
EGG_INCUBATION_TICKS = (150, 260)

# -- money eggs ----------------------------------------------------------
# a coin-flip's worth of laid eggs come out golden instead: they don't
# incubate or hatch, just sit (using a single recolored egg frame) until
# clicked for a cash payout, or MONEY_EGG_LIFETIME_TICKS passes and they
# vanish unclaimed
MONEY_EGG_CHANCE = 0.70
MONEY_PER_EGG = 5
MONEY_EGG_LIFETIME_TICKS = round(120_000 / TICK_MS)  # fixed 2 minutes, independent of a normal egg's incubation
MONEY_EGG_COL = 2  # which column of the egg sprite (0-3) gets recolored gold
EGG_MONEY_COLOR_MAP = {  # the egg's only 3 non-outline colors, remapped to a gold palette
    (255, 243, 164): (255, 215, 60),
    (232, 197, 131): (218, 165, 32),
    (176, 144, 102): (139, 101, 8),
}

MONEY_POPUP_SIZE = (56, 56)   # square, so the badge below reads as a clean circle
MONEY_POPUP_DURATION_TICKS = round(1500 / TICK_MS)  # ~1.5s rise-and-fade
MONEY_POPUP_RISE_TOTAL = 40   # px risen over the popup's whole lifetime
MONEY_POPUP_COLOR_START = (255, 210, 40)  # bright gold, blended toward the fallback bg over its lifetime
MONEY_POPUP_CIRCLE_RGB = (59, 43, 32)     # solid badge behind the text -- matches the money counter sign
MONEY_POPUP_OUTLINE_RGB = (26, 18, 12)
MONEY_POPUP_FONT = ("Arial", 14, "bold")

MONEY_COUNTER_FONT = ("Arial", 15, "bold")
MONEY_COUNTER_TEXT_COLOR = "#ffd85e"
MONEY_COUNTER_BG_COLOR = "#3b2b20"
MONEY_COUNTER_BORDER_COLOR = "#1a120c"

# -- barn menu (right-click the barn -- the only way to close the app) ---
# styled like the same little wood-sign look as the money counter
BARN_MENU_ITEMS = (("Shop", "shop"), ("Save & Quit", "save"), ("Reset & Quit", "reset"), ("Cancel", "cancel"))
BARN_MENU_W = 150
BARN_MENU_ITEM_H = 34
BARN_MENU_PAD = 6
BARN_MENU_FONT = ("Arial", 13, "bold")
BARN_MENU_TEXT_COLOR = MONEY_COUNTER_TEXT_COLOR
BARN_MENU_BG_COLOR = MONEY_COUNTER_BG_COLOR
BARN_MENU_BORDER_COLOR = MONEY_COUNTER_BORDER_COLOR
BARN_MENU_HOVER_COLOR = "#5a4330"

# -- shop (opened from the barn menu) -------------------------------------
# text-only for now, no hat/nametag sprites yet -- just spends money
SHOP_ITEMS = (
    ("Straw Hat", 20),
    ("Top Hat", 20),
    ("Party Hat", 20),
    ("Wizard Hat", 20),
    ("Cowboy Hat", 20),
    ("Nametag", 50),
)
SHOP_W = 220
SHOP_ITEM_H = 30
SHOP_TITLE_H = 34
SHOP_PAD = 6
SHOP_FONT = ("Arial", 12, "bold")
SHOP_TITLE_FONT = ("Arial", 15, "bold")
SHOP_AFFORD_COLOR = MONEY_COUNTER_TEXT_COLOR
SHOP_UNAFFORD_COLOR = "#c0524a"
SHOP_HOVER_COLOR = BARN_MENU_HOVER_COLOR

# row 2, columns 1/2 (1-indexed) are ground-shadow blobs, not hatching
# frames -- a small one sized for the chick, a bigger one for full adults
SHADOW_ROW = 1
SHADOW_SMALL_COL = 0
SHADOW_BIG_COL = 1
SHADOW_Y_OFFSET_NATIVE = 6  # native px to nudge the shadow down so it isn't fully hidden behind the character

WHITE_FEATHER_ROW = 5  # bottom-left chunk: pale feather-poof fragments
DEATH_HOLD = 4   # ticks each feather frame is held for
DEATH_LOOPS = 1  # how many times to cycle the feather burst before vanishing

ANIM_HOLD = 2  # ticks each walk/scamper frame is held for

WALK_SPEED = (2.2, 4.6)
SCAMPER_SPEED = (9.0, 16.0)
CLICK_MOVE_THRESHOLD = 6  # px of net movement below which a drag counts as a click

PECK_CHANCE = 0.05  # per-tick chance of a passing peck while idle
PECK_DURATION = 6   # ticks the peck pose is held for

# -- feeding -----------------------------------------------------------
# row 3 (1-indexed), columns 1-4: small scattered grain shapes, used both
# as droppable seeds and (mini) as the "hungry" icon in the speech bubble
SEED_ROW = 2
SEED_BBOX = (4, 4, 12, 12)  # native crop within each seed's 16x16 cell
SEED_COUNT = 4
SEED_ZOOM = 3           # ground (droppable/edible) seed size -- unchanged
SEED_ICON_ZOOM = 3      # seed icon shown inside the speech bubble
SEED_TIMEOUT_TICKS = round(120_000 / TICK_MS)  # placed seeds vanish after 2 minutes uneaten

FEEDBAG_BBOX = (44, 39, 72, 65)  # native crop within feedbag.png
BUBBLE_BBOX = (57, 22, 84, 45)   # native crop within speechbubble.png
FEEDBAG_ZOOM_NUM, FEEDBAG_ZOOM_DEN = 3, 1  # full chicken-sized bag
BUBBLE_ZOOM_NUM, BUBBLE_ZOOM_DEN = 2, 1    # a little larger than before
BUBBLE_ICON_OFFSET = (15, 3)     # where the seed icon sits inside the bubble art

HUNGER_CHANCE = 0.08  # per-reroll chance an adult goes hungry
HUNGER_COOLDOWN_TICKS = round(30_000 / TICK_MS)  # minimum gap after satisfying hunger before it can trigger again
SEEK_SPEED = 3.4      # steady speed while beelining for a claimed seed
EAT_DISTANCE = 8      # how close its peck point needs to get to the seed to count as "arrived"
MAX_TURN_DEGREES = 22  # max degrees the walking direction turns per tick while seeking
                        # food -- smooths out sudden direction changes (a new detour corner,
                        # a dragged seed) into a quick turn instead of an instant snap
FACE_DEADZONE = 0.15  # minimum horizontal component of the (unit) heading before the
                       # sprite's left/right facing flips -- keeps a mostly-vertical walk
                       # from flickering the sprite left/right off tiny noise
EAT_PECK_COUNT = 5
EAT_PECK_HOLD = 1     # ticks per half-peck (~11fps, close to the requested 10fps)
# the peck pose's beak/feet aren't centered in its frame -- measured from
# the actual sprite (bright beak-tip pixels), as a fraction of chicken size,
# offset toward the direction it's facing and down
PECK_ANCHOR_X_FRACTION = 0.34
PECK_ANCHOR_Y_FRACTION = 0.37

SEEDS_PER_HUNGER_EPISODE = 3  # seeds a chicken must eat to stop being hungry
HUNGER_EPISODES_PER_EGG = 1   # hunger episodes satisfied before it lays an egg

# -- home pen: barn + grass field + fence, spawned centered on screen -----
# a plain, tileable patch of grass picked from the grass.png tileset (16px
# native grid, same as CELL) -- one clean square with no decorative border
GRASS_TILE_COL, GRASS_TILE_ROW = 20, 5
GRASS_ZOOM = 2  # -> 32x32 per tile

# fence.png is a single "post + rail" graphic; these three native-pixel
# crops pull out the reusable pieces (a post, a straight horizontal rail
# segment, a straight vertical rail segment) so a perimeter of any size can
# be built by placing posts at corners/intervals and tiling rails between
FENCE_ZOOM = 2
FENCE_POST_BBOX = (42, 6, 54, 31)     # 12x25 native -> 24x50
FENCE_RAIL_H_BBOX = (54, 12, 64, 28)  # 10x16 native -> 20x32
FENCE_RAIL_V_BBOX = (46, 31, 50, 38)  # 4x7 native -> 8x14

BARN_ZOOM_NUM, BARN_ZOOM_DEN = 4, 5  # a touch smaller than barn.png's native res

# interior (walkable) size of the pen, wall-centerline to wall-centerline
PEN_INTERIOR_W = 1280
PEN_INTERIOR_H = 840
PEN_GAP_W = 220         # width of the opening in the bottom fence, centered
PEN_PAD = 40            # window padding around the interior so post/rail art isn't clipped
PEN_SCREEN_FRACTION = 0.94  # one-time startup safety scale: shrinks the whole pen
                             # layout proportionally only if the monitor itself is too
                             # small to fit it at full size (see World.__init__); the
                             # window is freely resizable afterward regardless
BARN_TOP_INSET = 110    # gap between the top fence wall and the barn's back edge --
                         # this is the walkway a chicken can pass through "behind" the barn
BARN_BAG_GAP = 20       # horizontal gap between the barn and the feed bag beside it


def _crop_zoom(sheet, col, row, zoom, master):
    size = CELL * zoom
    dst = tk.PhotoImage(width=size, height=size, master=master)
    x0, y0 = col * CELL, row * CELL
    dst.tk.call(
        dst, "copy", sheet, "-from", x0, y0, x0 + CELL, y0 + CELL, "-zoom", zoom, zoom
    )
    return dst


def _crop_region(sheet, bbox, zoom, denom, master):
    x0, y0, x1, y1 = bbox
    w = (x1 - x0) * zoom // denom
    h = (y1 - y0) * zoom // denom
    dst = tk.PhotoImage(width=w, height=h, master=master)
    if denom > 1:
        dst.tk.call(
            dst, "copy", sheet, "-from", x0, y0, x1, y1,
            "-zoom", zoom, zoom, "-subsample", denom, denom,
        )
    else:
        dst.tk.call(dst, "copy", sheet, "-from", x0, y0, x1, y1, "-zoom", zoom, zoom)
    return dst


def _flip_h(src, master):
    w, h = src.width(), src.height()
    dst = tk.PhotoImage(width=w, height=h, master=master)
    for y in range(h):
        for x in range(w):
            r, g, b = src.get(x, y)
            dx = w - 1 - x
            dst.put(f"#{r:02x}{g:02x}{b:02x}", to=(dx, y))
            if src.transparency_get(x, y):
                dst.transparency_set(dx, y, True)
    return dst


def _recolor(src, color_map, master):
    """Copy of src with colors swapped per color_map (RGB tuple -> RGB
    tuple); pixels whose color isn't in the map, and transparent pixels,
    are left as-is."""
    w, h = src.width(), src.height()
    dst = tk.PhotoImage(width=w, height=h, master=master)
    for y in range(h):
        for x in range(w):
            if src.transparency_get(x, y):
                continue
            rgb = src.get(x, y)
            nr, ng, nb = color_map.get(rgb, rgb)
            dst.put(f"#{nr:02x}{ng:02x}{nb:02x}", to=(x, y))
    return dst


def _tile_fill(canvas, img, x0, y0, x1, y1, tags=None):
    """Repeat img (anchored nw) to cover the [x0,y0)-[x1,y1) region."""
    w, h = img.width(), img.height()
    y = y0
    while y < y1:
        x = x0
        while x < x1:
            canvas.create_image(x, y, anchor="nw", image=img, tags=tags)
            x += w
        y += h


def _tile_h(canvas, img, x0, x1, cy):
    """Repeat img left-to-right, vertically centered on cy, covering [x0,x1)."""
    w = img.width()
    x = x0
    while x < x1:
        canvas.create_image(x, cy, anchor="w", image=img)
        x += w


def _tile_v(canvas, img, y0, y1, cx):
    """Repeat img top-to-bottom, horizontally centered on cx, covering [y0,y1)."""
    h = img.height()
    y = y0
    while y < y1:
        canvas.create_image(cx, y, anchor="n", image=img)
        y += h


def load_assets(root):
    sheet = tk.PhotoImage(file=SHEET_PATH, master=root)
    assets = {}

    # baby: one small standing pose per facing, no animation
    baby_front = _crop_zoom(sheet, BABY_FRONT_COL, BABY_SPRITE_ROW, BABY_ZOOM, root)
    assets[("baby", "front", "left")] = [baby_front]
    assets[("baby", "front", "right")] = [_flip_h(baby_front, root)]
    baby_away = _crop_zoom(sheet, BABY_AWAY_COL, BABY_SPRITE_ROW, BABY_ZOOM, root)
    assets[("baby", "away", "left")] = [baby_away]
    assets[("baby", "away", "right")] = [_flip_h(baby_away, root)]
    assets[("feather", "baby")] = [
        _crop_zoom(sheet, c, WHITE_FEATHER_ROW, BABY_ZOOM, root) for c in range(4)
    ]

    for variant, (away_row, front_row) in VARIANT_ROWS.items():
        zoom = VARIANT_ZOOM[variant]
        for view_name, row in (("away", away_row), ("front", front_row)):
            walk_cols = WALK_COLS[view_name]
            walk_left = [_crop_zoom(sheet, c, row, zoom, root) for c in walk_cols]
            assets[(variant, view_name, "left")] = walk_left
            assets[(variant, view_name, "right")] = [_flip_h(f, root) for f in walk_left]

            scamper_frame = _crop_zoom(sheet, SCAMPER_COL[view_name], row, zoom, root)
            scamper_left = walk_left + [scamper_frame]  # 3 frames: walk, walk, scamper
            assets[(variant, f"scamper_{view_name}", "left")] = scamper_left
            assets[(variant, f"scamper_{view_name}", "right")] = [_flip_h(f, root) for f in scamper_left]

            peck_left = _crop_zoom(sheet, PECK_COL, row, zoom, root)
            peck_right = _flip_h(peck_left, root)
            assets[(variant, f"peck_{view_name}", "left")] = [peck_left]
            assets[(variant, f"peck_{view_name}", "right")] = [peck_right]

        assets[("feather", variant)] = [
            _crop_zoom(sheet, c, WHITE_FEATHER_ROW, zoom, root) for c in range(4)
        ]

    assets["egg"] = [_crop_zoom(sheet, c, EGG_ROW, BABY_ZOOM, root) for c in range(4)]
    assets["egg_money"] = _recolor(assets["egg"][MONEY_EGG_COL], EGG_MONEY_COLOR_MAP, root)

    assets["shadow_small"] = _crop_zoom(sheet, SHADOW_SMALL_COL, SHADOW_ROW, BABY_ZOOM, root)
    assets["shadow_big"] = _crop_zoom(
        sheet, SHADOW_BIG_COL, SHADOW_ROW, VARIANT_ZOOM["adult_0"], root
    )

    # seeds: ground-sized droppable grains, plus tiny icon versions for the bubble
    seed_frames, seed_icons = [], []
    for c in range(SEED_COUNT):
        bbox = (c * CELL + SEED_BBOX[0], SEED_ROW * CELL + SEED_BBOX[1],
                 c * CELL + SEED_BBOX[2], SEED_ROW * CELL + SEED_BBOX[3])
        seed_frames.append(_crop_region(sheet, bbox, SEED_ZOOM, 1, root))
        seed_icons.append(_crop_region(sheet, bbox, SEED_ICON_ZOOM, 1, root))
    assets["seed"] = seed_frames

    # feed bag, full chicken-sized
    feedbag_sheet = tk.PhotoImage(file=FEEDBAG_PATH, master=root)
    assets["feedbag"] = _crop_region(feedbag_sheet, FEEDBAG_BBOX, FEEDBAG_ZOOM_NUM, FEEDBAG_ZOOM_DEN, root)

    # speech bubble with a seed icon stamped inside -- the "hungry" indicator.
    # built in both facings so its leading line/tail always points back
    # toward the chicken's actual head instead of staying fixed one way
    bubble_sheet = tk.PhotoImage(file=BUBBLE_PATH, master=root)
    bubble = _crop_region(bubble_sheet, BUBBLE_BBOX, BUBBLE_ZOOM_NUM, BUBBLE_ZOOM_DEN, root)
    composed = tk.PhotoImage(width=bubble.width(), height=bubble.height(), master=root)
    composed.tk.call(composed, "copy", bubble, "-to", 0, 0)
    ox, oy = BUBBLE_ICON_OFFSET
    composed.tk.call(composed, "copy", seed_icons[0], "-to", ox, oy)
    assets["bubble_left"] = composed
    assets["bubble_right"] = _flip_h(composed, root)

    # home pen: grass tile, fence pieces, barn
    grass_sheet = tk.PhotoImage(file=GRASS_PATH, master=root)
    assets["grass"] = _crop_zoom(grass_sheet, GRASS_TILE_COL, GRASS_TILE_ROW, GRASS_ZOOM, root)

    fence_sheet = tk.PhotoImage(file=FENCE_PATH, master=root)
    assets["fence_post"] = _crop_region(fence_sheet, FENCE_POST_BBOX, FENCE_ZOOM, 1, root)
    assets["fence_rail_h"] = _crop_region(fence_sheet, FENCE_RAIL_H_BBOX, FENCE_ZOOM, 1, root)
    assets["fence_rail_v"] = _crop_region(fence_sheet, FENCE_RAIL_V_BBOX, FENCE_ZOOM, 1, root)

    barn_sheet = tk.PhotoImage(file=BARN_PATH, master=root)
    barn = _crop_region(
        barn_sheet, (0, 0, barn_sheet.width(), barn_sheet.height()), BARN_ZOOM_NUM, BARN_ZOOM_DEN, root
    )
    assets["barn"] = barn

    return assets


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _hex_to_rgb(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    r, g, b = (round(c) for c in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def _blend_rgb(c0, c1, t):
    return tuple(c0[i] + (c1[i] - c0[i]) * t for i in range(3))


def _merge_close_rects(rects, gap):
    """Union together any rects that sit closer than `gap` apart (on both
    axes) -- so a corner chosen to dodge one obstacle can never land inside
    a neighboring obstacle's clearance zone, which would otherwise wedge a
    chicken trying to thread a space narrower than its own body."""
    merged = [list(r) for r in rects]
    changed = True
    while changed:
        changed = False
        for i in range(len(merged)):
            a = merged[i]
            for j in range(i + 1, len(merged)):
                b = merged[j]
                if a[0] - gap < b[2] and b[0] - gap < a[2] and a[1] - gap < b[3] and b[1] - gap < a[3]:
                    merged[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    del merged[j]
                    changed = True
                    break
            if changed:
                break
    return merged


def _segment_intersects_rect(x0, y0, x1, y1, rx0, ry0, rx1, ry1):
    """Liang-Barsky line-clipping test: does the segment (x0,y0)-(x1,y1)
    pass through the axis-aligned rectangle at all (including starting or
    ending inside it)?"""
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - rx0), (dx, rx1 - x0), (-dy, y0 - ry0), (dy, ry1 - y0)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return True


def _zoom_for(variant):
    return BABY_ZOOM if variant == "baby" else VARIANT_ZOOM[variant]




class World:
    def __init__(self, root, canvas):
        self.root = root
        self.canvas = canvas
        self.assets = load_assets(root)

        # the pen's interior is a fixed physical size (PEN_INTERIOR_W/H),
        # only ever shrunk once at startup as a safety fallback if the
        # monitor itself is too small to fit it -- unlike the window, which
        # can be freely resized afterward, this layout never changes again
        # once the app is running (see Pen)
        monitor_w = root.winfo_screenwidth()
        monitor_h = root.winfo_screenheight()
        max_chicken = CELL * max(VARIANT_ZOOM.values())
        full_w = PEN_INTERIOR_W + 2 * PEN_PAD
        full_h = PEN_INTERIOR_H + 2 * PEN_PAD
        avail_w = (monitor_w - max_chicken) * PEN_SCREEN_FRACTION
        avail_h = (monitor_h - max_chicken) * PEN_SCREEN_FRACTION
        scale = min(1.0, avail_w / full_w, avail_h / full_h)
        self.interior_w = PEN_INTERIOR_W * scale
        self.interior_h = PEN_INTERIOR_H * scale
        self.gap_w = PEN_GAP_W * scale

        # current live size of the canvas (window content area), canvas-local,
        # updated as the window is resized
        self.canvas_w = 0
        self.canvas_h = 0
        self.grass_rect = None  # (x0,y0,x1,y1) region currently grass-tiled -- only ever grows

        # the window's last-known on-screen position. Resizing from the top
        # or left edge moves the WHOLE window (the WM keeps the opposite
        # edge fixed and slides this one out), which would otherwise drag
        # every canvas-local-anchored item along with it. Tracking this lets
        # _apply_resize measure exactly how far the window moved and shift
        # all content the opposite way to compensate, so the pen visually
        # stays put no matter which edge is dragged
        self._last_root_x = None
        self._last_root_y = None

        self.population = []
        self.seeds = []
        self.feedbag = None
        self.shutting_down = False
        self.pen = None
        self.pen_bounds = None   # (left, top, right, bottom) canvas-local wall centerlines
        self.pen_gap = None      # (gap_left, gap_right) canvas-local x-range of the bottom opening
        self.obstacles = []      # list of (left, top, right, bottom) solid rects -- barn, feed bag
        self._merged_obstacles_cache = {}  # size -> (obstacles count when cached, merged rects)
        self.money = 0
        self.popups = []
        self._resize_after_id = None

    def _on_configure(self, event):
        # Two different costs here: keeping the pen visually anchored has
        # to happen on EVERY <Configure> (there can be dozens per second
        # during a live drag) or growing/shrinking from the left/top would
        # visibly lag behind the mouse and then snap into place once the
        # drag settled -- unlike the right/bottom edges, which need no
        # compensation at all and were always smooth. Re-tiling grass and
        # teleporting stray entities are comparatively expensive and don't
        # need to happen every single intermediate frame, so those stay
        # debounced until the size actually settles.
        self._sync_position()
        if self._resize_after_id is not None:
            try:
                self.root.after_cancel(self._resize_after_id)
            except Exception:
                pass
        self._resize_after_id = self.root.after(RESIZE_DEBOUNCE_MS, self._finish_resize)

    def _sync_position(self):
        new_w, new_h = self.canvas.winfo_width(), self.canvas.winfo_height()
        root_x, root_y = self.root.winfo_x(), self.root.winfo_y()

        # compensate for the window itself having moved on screen -- this
        # is what keeps the pen visually fixed regardless of which edge got
        # dragged, instead of being anchored to whichever corner happens to
        # sit at canvas-local (0,0). A plain window move (no size change)
        # is left alone; only a real resize gets compensated
        size_changed = new_w != self.canvas_w or new_h != self.canvas_h
        if size_changed and self._last_root_x is not None:
            dx = self._last_root_x - root_x
            dy = self._last_root_y - root_y
            if dx or dy:
                self._shift_everything(dx, dy)
        self._last_root_x, self._last_root_y = root_x, root_y
        self.canvas_w, self.canvas_h = new_w, new_h

        # safety net: growing from one edge and then shrinking back from a
        # *different* edge is two independent drags, so the screen-fixed
        # compensation above (which only tracks net window movement) can
        # legitimately leave the pen partially or fully outside the visible
        # canvas. minsize guarantees the pen's own footprint always fits --
        # only its position might not -- so clamp it back into view rather
        # than let it get stranded off-screen. Done every frame too, so it
        # never visibly pokes past the edge even mid-drag
        if self.pen is not None and self.pen_bounds is not None:
            fl, ft, fr, fb = self.pen_bounds
            pen_x0, pen_y0 = fl - PEN_PAD, ft - PEN_PAD
            pen_x1, pen_y1 = pen_x0 + self.pen.win_w, pen_y0 + self.pen.win_h
            clamp_dx = clamp_dy = 0
            if pen_x0 < 0:
                clamp_dx = -pen_x0
            elif pen_x1 > new_w:
                clamp_dx = new_w - pen_x1
            if pen_y0 < 0:
                clamp_dy = -pen_y0
            elif pen_y1 > new_h:
                clamp_dy = new_h - pen_y1
            if clamp_dx or clamp_dy:
                self._shift_everything(clamp_dx, clamp_dy)

    def _finish_resize(self):
        self._resize_after_id = None
        new_w, new_h = self.canvas_w, self.canvas_h  # already current, via _sync_position

        # extend grass tiling to cover the now-visible canvas -- only the
        # newly-exposed strips (on whichever side(s) actually grew), never
        # a full re-tile. grass_rect only ever grows to a superset of
        # itself: re-exposing an area the window already reached once (by
        # shrinking back out again) needs no work, those tiles were never
        # removed, just temporarily off-canvas
        self._extend_grass(0, 0, new_w, new_h)

        # anything now outside the visible canvas -- on any of the four
        # sides, since a shrink after growing from the top/left can push
        # content to negative coordinates just as easily as past the
        # right/bottom edge -- gets teleported back inside the fence
        for entity in list(self.population):
            if isinstance(entity, Chicken):
                if not entity.dying and self._out_of_bounds(entity.x, entity.y, entity.size, new_w, new_h):
                    entity.teleport_into_pen()
            elif isinstance(entity, Egg):
                size = CELL * BABY_ZOOM
                if not entity.collected and self._out_of_bounds(entity.x, entity.y, size, new_w, new_h):
                    entity.x, entity.y = _random_pen_spot(self, size)
                    self.canvas.coords(entity.sprite_item, entity.x, entity.y)
        for seed in list(self.seeds):
            if not seed.eaten and self._out_of_bounds(seed.x, seed.y, seed.size, new_w, new_h):
                x, y = _random_pen_spot(self, seed.size)
                seed.move_to(x, y)

    @staticmethod
    def _out_of_bounds(x, y, size, canvas_w, canvas_h):
        return x < 0 or y < 0 or x + size > canvas_w or y + size > canvas_h

    def _extend_grass(self, x0, y0, x1, y1):
        """Grow self.grass_rect (the region currently grass-tiled) to cover
        [x0,y0)-[x1,y1) too, tiling only whatever strip(s) weren't already
        covered. Handles growth on any side (or several at once), unlike a
        simple bottom-right-only high-water mark -- necessary now that
        _shift_everything can reveal new area on the left/top just as
        easily as the right/bottom."""
        grass = self.assets["grass"]
        if self.grass_rect is None:
            _tile_fill(self.canvas, grass, x0, y0, x1, y1, tags="grass")
            self.grass_rect = (x0, y0, x1, y1)
            self.canvas.tag_lower("grass")
            return

        gx0, gy0, gx1, gy1 = self.grass_rect
        tx0, ty0, tx1, ty1 = min(x0, gx0), min(y0, gy0), max(x1, gx1), max(y1, gy1)
        grew = False
        if ty0 < gy0:
            _tile_fill(self.canvas, grass, gx0, ty0, gx1, gy0, tags="grass")
            gy0 = ty0
            grew = True
        if ty1 > gy1:
            _tile_fill(self.canvas, grass, gx0, gy1, gx1, ty1, tags="grass")
            gy1 = ty1
            grew = True
        if tx0 < gx0:
            _tile_fill(self.canvas, grass, tx0, gy0, gx0, gy1, tags="grass")
            gx0 = tx0
            grew = True
        if tx1 > gx1:
            _tile_fill(self.canvas, grass, gx1, gy0, tx1, gy1, tags="grass")
            gx1 = tx1
            grew = True
        self.grass_rect = (gx0, gy0, gx1, gy1)
        if grew:
            # freshly-created tiles land on top of the stacking order by
            # default -- push the whole "grass" group back under everything
            self.canvas.tag_lower("grass")

    def _shift_everything(self, dx, dy):
        """Translate every canvas item and every entity's tracked position
        by (dx, dy) -- a pure rigid-body shift used to compensate for the
        window itself having moved during a resize, so the pen appears not
        to move at all."""
        self.canvas.move("all", dx, dy)
        for entity in self.population:
            entity.x += dx
            entity.y += dy
        for seed in self.seeds:
            seed.x += dx
            seed.y += dy
        for popup in self.popups:
            popup.x += dx
            popup.y += dy
        if self.feedbag is not None:
            self.feedbag.x += dx
            self.feedbag.y += dy
        self.obstacles = [(ox0 + dx, oy0 + dy, ox1 + dx, oy1 + dy) for ox0, oy0, ox1, oy1 in self.obstacles]
        # obstacle coordinates just changed (same count, so the count-keyed
        # cache in merged_obstacles() wouldn't otherwise notice) -- drop it
        self._merged_obstacles_cache = {}
        if self.pen_bounds is not None:
            fl, ft, fr, fb = self.pen_bounds
            self.pen_bounds = (fl + dx, ft + dy, fr + dx, fb + dy)
        if self.pen_gap is not None:
            gx0, gx1 = self.pen_gap
            self.pen_gap = (gx0 + dx, gx1 + dx)
        if self.grass_rect is not None:
            gx0, gy0, gx1, gy1 = self.grass_rect
            self.grass_rect = (gx0 + dx, gy0 + dy, gx1 + dx, gy1 + dy)
        if self.pen is not None:
            bx0, by0, bx1, by1 = self.pen.barn_rect
            self.pen.barn_rect = (bx0 + dx, by0 + dy, bx1 + dx, by1 + dy)
            for popup in (self.pen._menu, self.pen._shop):
                if popup is not None:
                    px0, py0, px1, py1 = popup.bbox
                    popup.bbox = (px0 + dx, py0 + dy, px1 + dx, py1 + dy)

    def merged_obstacles(self, size):
        """_merge_close_rects(self.obstacles, size), cached per chicken size.
        self.obstacles only ever grows (barn + feed bag, added once at
        startup, never removed), so a plain count check is enough to know
        the cached merge is still valid -- avoids redoing this (up to 3x
        per tick per hungry chicken, between _move/_hunger_tick/
        _steer_toward) when nothing has actually changed."""
        cached = self._merged_obstacles_cache.get(size)
        if cached is not None and cached[0] == len(self.obstacles):
            return cached[1]
        merged = _merge_close_rects(self.obstacles, size)
        self._merged_obstacles_cache[size] = (len(self.obstacles), merged)
        return merged

    def spawn_chicken(self, variant, x, y):
        c = Chicken(self, variant, x, y)
        self.population.append(c)
        return c

    def spawn_egg(self, x, y, is_money=False):
        e = Egg(self, x, y, is_money=is_money)
        self.population.append(e)
        return e

    def add_money(self, amount, cx, cy):
        self.money += amount
        if self.pen is not None:
            self.pen.update_money(self.money)
        popup = MoneyPopup(self, amount, cx, cy)
        self.popups.append(popup)

    def spawn_seed(self, variant, x, y):
        s = Seed(self, variant, x, y)
        self.seeds.append(s)
        return s

    def remove(self, entity):
        if entity in self.population:
            self.population.remove(entity)

    def remove_seed(self, seed):
        if seed in self.seeds:
            self.seeds.remove(seed)

    def remove_popup(self, popup):
        if popup in self.popups:
            self.popups.remove(popup)

    def quit_all(self):
        if self.shutting_down:
            return
        self.shutting_down = True
        for entity in list(self.population):
            if isinstance(entity, Chicken):
                entity.start_death()
            else:
                self.canvas.delete(entity.sprite_item)
                self.remove(entity)
        for seed in list(self.seeds):
            self.canvas.delete(seed.sprite_item)
        self.seeds.clear()
        for popup in list(self.popups):
            self.canvas.delete(popup.circle_item, popup.text_item)
        self.popups.clear()
        if self.feedbag is not None:
            self.canvas.delete(self.feedbag.sprite_item)
            self.feedbag = None
        self._maybe_finish_shutdown()

    def _maybe_finish_shutdown(self):
        if self.shutting_down and not self.population:
            self.root.destroy()

    def save_and_quit(self):
        # only the chicken count and money are kept -- no positions, no
        # in-progress eggs/incubation; next launch just spawns that many
        # chickens fresh (see _load_save/main)
        data = {
            "chicken_count": sum(1 for e in self.population if isinstance(e, Chicken)),
            "money": self.money,
        }
        try:
            with open(SAVE_PATH, "w") as f:
                json.dump(data, f)
        except OSError:
            pass  # best-effort -- don't block quitting over a save failure
        self.quit_all()

    def reset_and_quit(self):
        try:
            os.remove(SAVE_PATH)
        except OSError:
            pass  # no save file to remove, or couldn't -- next launch is a fresh install either way
        self.quit_all()


class Egg:
    def __init__(self, world, x, y, is_money=False):
        self.world = world
        self.is_money = is_money
        self.x, self.y = x, y
        self.canvas = world.canvas
        self.sprite_item = self.canvas.create_image(x, y, anchor="nw")

        self.age = 0
        self.collected = False
        if is_money:
            # no incubation stages -- just sits there, static, waiting to
            # be clicked, until its fixed lifetime runs out
            self.canvas.tag_bind(self.sprite_item, "<Button-1>", self.on_click)
            self.canvas.itemconfig(self.sprite_item, image=self.world.assets["egg_money"])
        else:
            self.incubation = random.randint(*EGG_INCUBATION_TICKS)
            self.draw()
        self.tick()

    def draw(self):
        frac = self.age / self.incubation
        idx = _clamp(int(frac * 4), 0, 3)
        frame = self.world.assets["egg"][idx]
        self.canvas.itemconfig(self.sprite_item, image=frame)

    def on_click(self, event):
        if self.collected:
            return
        self.collected = True
        self.world.remove(self)
        self.canvas.delete(self.sprite_item)
        size = CELL * BABY_ZOOM
        self.world.add_money(MONEY_PER_EGG, self.x + size / 2, self.y + size / 2)

    def tick(self):
        if self.collected:
            return
        self.age += 1
        if self.is_money:
            if self.age >= MONEY_EGG_LIFETIME_TICKS:
                self.world.remove(self)
                self.canvas.delete(self.sprite_item)
                return
            self.world.root.after(TICK_MS, self.tick)
            return

        if self.age >= self.incubation:
            self.world.spawn_chicken("baby", self.x, self.y)
            self.world.remove(self)
            self.canvas.delete(self.sprite_item)
            return

        self.draw()
        self.world.root.after(TICK_MS, self.tick)


class MoneyPopup:
    """A little "+$5" on a solid circular badge that rises and fades out
    where a money egg was collected. Plain floating text with nothing
    behind it turned out to be too easy to miss; a solid badge shape reads
    clearly regardless. "Fades out" is simulated by blending the badge and
    text colors toward the canvas's own flat background color over its
    short lifetime, rather than a true alpha fade -- simple, and the popup
    only ever sits over flat grass, never arbitrary content, so a real
    alpha blend wouldn't look any different. It also re-raises itself
    every tick, like every other moving entity, so an actively-moving
    chicken nearby can't end up stacked on top of it for the rest of its
    short life."""

    def __init__(self, world, amount, cx, cy):
        self.world = world
        self.canvas = world.canvas
        w, h = MONEY_POPUP_SIZE
        bg = self.canvas.cget("bg")
        self.bg_rgb = _hex_to_rgb(bg) if bg.startswith("#") else (0xd9, 0xd9, 0xd9)

        self.x = cx - w / 2
        self.y = cy - h / 2
        pad = 2
        self.circle_item = self.canvas.create_oval(
            self.x + pad, self.y + pad, self.x + w - pad, self.y + h - pad,
            fill=_rgb_to_hex(MONEY_POPUP_CIRCLE_RGB), outline=_rgb_to_hex(MONEY_POPUP_OUTLINE_RGB), width=2,
        )
        self.text_item = self.canvas.create_text(
            self.x + w / 2, self.y + h / 2, text=f"+${amount}", font=MONEY_POPUP_FONT,
            fill=_rgb_to_hex(MONEY_POPUP_COLOR_START),
        )
        self.canvas.tag_raise(self.circle_item)
        self.canvas.tag_raise(self.text_item)

        self.age = 0
        self.rise_per_tick = MONEY_POPUP_RISE_TOTAL / MONEY_POPUP_DURATION_TICKS
        self.tick()

    def tick(self):
        self.age += 1
        if self.age >= MONEY_POPUP_DURATION_TICKS:
            self.world.remove_popup(self)
            self.canvas.delete(self.circle_item, self.text_item)
            return

        self.y -= self.rise_per_tick
        frac = self.age / MONEY_POPUP_DURATION_TICKS
        text_color = _blend_rgb(MONEY_POPUP_COLOR_START, self.bg_rgb, frac)
        circle_color = _blend_rgb(MONEY_POPUP_CIRCLE_RGB, self.bg_rgb, frac)
        outline_color = _blend_rgb(MONEY_POPUP_OUTLINE_RGB, self.bg_rgb, frac)
        self.canvas.itemconfig(self.text_item, fill=_rgb_to_hex(text_color))
        self.canvas.itemconfig(self.circle_item, fill=_rgb_to_hex(circle_color), outline=_rgb_to_hex(outline_color))
        w, h = MONEY_POPUP_SIZE
        pad = 2
        self.canvas.coords(self.circle_item, self.x + pad, self.y + pad, self.x + w - pad, self.y + h - pad)
        self.canvas.coords(self.text_item, self.x + w / 2, self.y + h / 2)
        self.canvas.tag_raise(self.circle_item)
        self.canvas.tag_raise(self.text_item)
        self.world.root.after(TICK_MS, self.tick)


class Seed:
    def __init__(self, world, variant, x, y):
        self.world = world
        self.variant = variant
        img = world.assets["seed"][variant]
        self.size = img.width()
        self.x, self.y = x, y
        self.canvas = world.canvas
        self.sprite_item = self.canvas.create_image(x, y, anchor="nw", image=img)
        self.canvas.tag_bind(self.sprite_item, "<ButtonPress-1>", self.on_press)
        self.canvas.tag_bind(self.sprite_item, "<B1-Motion>", self.on_drag)

        self.placed = False
        self.age = 0
        self.eaten = False
        self.claimed_by = None

    def move_to(self, x, y):
        self.x, self.y = x, y
        self.canvas.coords(self.sprite_item, x, y)
        self.canvas.tag_raise(self.sprite_item)

    def place(self):
        self.placed = True
        self.age = 0
        self.tick()

    def on_press(self, event):
        self._drag_off = (self.canvas.canvasx(event.x) - self.x, self.canvas.canvasy(event.y) - self.y)

    def on_drag(self, event):
        ox, oy = self._drag_off
        self.move_to(self.canvas.canvasx(event.x) - ox, self.canvas.canvasy(event.y) - oy)

    def tick(self):
        if self.eaten:
            return
        if self.claimed_by is None:
            self.age += 1
            if self.age >= SEED_TIMEOUT_TICKS:
                self.world.remove_seed(self)
                self.canvas.delete(self.sprite_item)
                return
        self.world.root.after(TICK_MS, self.tick)


class FeedBag:
    def __init__(self, world, x, y):
        self.world = world
        img = world.assets["feedbag"]
        self.w, self.h = img.width(), img.height()
        self.x, self.y = x, y
        self.canvas = world.canvas
        self.sprite_item = self.canvas.create_image(x, y, anchor="nw", image=img)
        self.canvas.tag_bind(self.sprite_item, "<ButtonPress-1>", self.on_press)
        self.canvas.tag_bind(self.sprite_item, "<B1-Motion>", self.on_drag)
        self.canvas.tag_bind(self.sprite_item, "<ButtonRelease-1>", self.on_release)

        self.carrying = None

    def on_press(self, event):
        variant = random.randrange(SEED_COUNT)
        size = self.world.assets["seed"][variant].width()
        x = self.canvas.canvasx(event.x) - size // 2
        y = self.canvas.canvasy(event.y) - size // 2
        self.carrying = self.world.spawn_seed(variant, x, y)

    def on_drag(self, event):
        if self.carrying is None:
            return
        half = self.carrying.size // 2
        self.carrying.move_to(self.canvas.canvasx(event.x) - half, self.canvas.canvasy(event.y) - half)

    def on_release(self, event):
        if self.carrying is not None:
            self.carrying.place()
            self.carrying = None


class Pen:
    """The home base: a grassy, fenced yard with a barn, positioned at a
    fixed (offset_x, offset_y) within the shared world canvas -- chosen by
    main() to center the pen in the window's initial size.

    The fence blocks chickens from wandering through its walls except for a
    gap in the bottom edge, which opens onto the free-range grass beyond it
    (revealed as the app window is grown -- see World._apply_resize, which
    also keeps the pen visually fixed in place regardless of which edge of
    the window is dragged). Drawn directly onto world.canvas, before any
    chicken/seed/feedbag items, so it naturally stacks underneath them.
    """

    def __init__(self, world, offset_x, offset_y):
        self.world = world
        self.canvas = world.canvas
        assets = world.assets
        interior_w, interior_h, gap_w = world.interior_w, world.interior_h, world.gap_w

        win_w = interior_w + 2 * PEN_PAD
        win_h = interior_h + 2 * PEN_PAD

        # interior wall centerlines, in canvas-local coordinates
        x0, y0 = offset_x + PEN_PAD, offset_y + PEN_PAD
        x1, y1 = x0 + interior_w, y0 + interior_h
        gap_x0 = (x0 + x1) / 2 - gap_w / 2
        gap_x1 = (x0 + x1) / 2 + gap_w / 2

        self._menu = None  # open BarnMenu popup, if any (right-click the barn)
        self._shop = None  # open ShopMenu popup, if any (opened from the barn menu)

        # barn + feed bag sit side by side near the back of the pen, with a
        # walkway between them and the top fence wall (BARN_TOP_INSET deep)
        barn = assets["barn"]
        bag_img = assets["feedbag"]
        barn_w, barn_h = barn.width(), barn.height()
        bag_w, bag_h = bag_img.width(), bag_img.height()

        group_w = barn_w + BARN_BAG_GAP + bag_w
        barn_x0 = (x0 + x1) / 2 - group_w / 2
        barn_y0 = y0 + BARN_TOP_INSET
        bag_x0 = barn_x0 + barn_w + BARN_BAG_GAP
        bag_y0 = barn_y0 + barn_h - bag_h  # bottom-align with the barn

        self.barn_item = self.canvas.create_image(barn_x0, barn_y0, anchor="nw", image=barn)
        # the barn is the only thing that can close the app -- right-click
        # (or the Button-2/Ctrl-click equivalents) pops up a Save/Reset
        # menu. Bound to just this canvas item, not the whole canvas, so
        # right-clicking the grass or fence around it does nothing
        for seq in ("<Button-3>", "<Button-2>", "<Control-Button-1>"):
            self.canvas.tag_bind(self.barn_item, seq, self._on_barn_right_click)

        # money counter: a little sign floating just above the barn's roof,
        # the most visible spot in the pen
        money_cx = barn_x0 + barn_w / 2
        money_cy = barn_y0 - 18
        self.canvas.create_rectangle(
            money_cx - 36, money_cy - 13, money_cx + 36, money_cy + 13,
            fill=MONEY_COUNTER_BG_COLOR, outline=MONEY_COUNTER_BORDER_COLOR, width=2,
        )
        self.money_text_item = self.canvas.create_text(
            money_cx, money_cy, text="$0", font=MONEY_COUNTER_FONT, fill=MONEY_COUNTER_TEXT_COLOR,
        )

        self._draw_fence(x0, y0, x1, y1, gap_x0, gap_x1)

        # canvas-local wall centerlines + gap, for chicken movement collision
        world.pen_bounds = (x0, y0, x1, y1)
        world.pen_gap = (gap_x0, gap_x1)

        self.barn_rect = (barn_x0, barn_y0, barn_x0 + barn_w, barn_y0 + barn_h)
        world.obstacles.append(self.barn_rect)

        # canvas-local position for main() to place the actual FeedBag entity at
        self.feedbag_pos = (bag_x0, bag_y0)

        # the pen's own fixed footprint (unaffected by later window resizes)
        self.win_w, self.win_h = win_w, win_h

    def _draw_fence(self, x0, y0, x1, y1, gap_x0, gap_x1):
        post = self.world.assets["fence_post"]
        rail_h = self.world.assets["fence_rail_h"]
        rail_v = self.world.assets["fence_rail_v"]
        mid_x = (x0 + x1) / 2
        mid_y = (y0 + y1) / 2

        def post_at(x, y):
            self.canvas.create_image(x, y, anchor="center", image=post)

        # top edge: corner posts + one middle post, rail filling both spans
        _tile_h(self.canvas, rail_h, x0, x1, y0)
        post_at(x0, y0)
        post_at(mid_x, y0)
        post_at(x1, y0)

        # left / right edges: corner posts + one middle post each
        for x in (x0, x1):
            _tile_v(self.canvas, rail_v, y0, y1, x)
            post_at(x, y0)
            post_at(x, mid_y)
            post_at(x, y1)

        # bottom edge: solid on either side of the gap, open in the middle
        _tile_h(self.canvas, rail_h, x0, gap_x0, y1)
        _tile_h(self.canvas, rail_h, gap_x1, x1, y1)
        post_at(x0, y1)
        post_at((x0 + gap_x0) / 2, y1)
        post_at(gap_x0, y1)
        post_at(gap_x1, y1)
        post_at((gap_x1 + x1) / 2, y1)
        post_at(x1, y1)

    def update_money(self, amount):
        self.canvas.itemconfig(self.money_text_item, text=f"${amount}")

    def _on_barn_right_click(self, event):
        if self.world.shutting_down or self._menu is not None or self._shop is not None:
            return
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        self._menu = BarnMenu(self.world, x, y, self._clear_menu, self._open_shop)

    def _clear_menu(self):
        self._menu = None

    def _open_shop(self, screen_x, screen_y):
        if self._shop is not None:
            return
        self._shop = ShopMenu(self.world, screen_x, screen_y, self._clear_shop)

    def _clear_shop(self):
        self._shop = None


class BarnMenu:
    """Small pixel-art-styled popup (same wood-sign look as the money
    counter) offering Shop / Save & Quit / Reset & Quit / Cancel -- opened
    by right-clicking the barn, the only way to close the app. Dismissed
    by any of its own options, Escape, or clicking anywhere outside it."""

    def __init__(self, world, screen_x, screen_y, on_dismiss, on_shop):
        self.world = world
        self.canvas = world.canvas
        self.on_dismiss = on_dismiss
        self.on_shop = on_shop
        self.done = False
        self.tag = f"barnmenu{id(self)}"
        self._outside_binding = None
        self._escape_binding = None

        w = BARN_MENU_W
        h = BARN_MENU_PAD * 2 + BARN_MENU_ITEM_H * len(BARN_MENU_ITEMS)
        self.canvas.create_rectangle(
            1, 1, w - 1, h - 1, fill=BARN_MENU_BG_COLOR, outline=BARN_MENU_BORDER_COLOR, width=2, tags=self.tag,
        )

        for i, (label, action) in enumerate(BARN_MENU_ITEMS):
            y0 = BARN_MENU_PAD + i * BARN_MENU_ITEM_H
            y1 = y0 + BARN_MENU_ITEM_H
            hit = self.canvas.create_rectangle(3, y0, w - 3, y1, fill="", outline="", tags=self.tag)
            text = self.canvas.create_text(
                w / 2, (y0 + y1) / 2, text=label, font=BARN_MENU_FONT, fill=BARN_MENU_TEXT_COLOR, tags=self.tag,
            )
            for item in (hit, text):
                self.canvas.tag_bind(item, "<Enter>", lambda e, r=hit: self.canvas.itemconfig(r, fill=BARN_MENU_HOVER_COLOR))
                self.canvas.tag_bind(item, "<Leave>", lambda e, r=hit: self.canvas.itemconfig(r, fill=""))
                self.canvas.tag_bind(item, "<Button-1>", lambda e, a=action: self._choose(a))

        x = _clamp(screen_x, 0, world.canvas_w - w)
        y = _clamp(screen_y, 0, world.canvas_h - h)
        self.origin_x, self.origin_y = x, y  # reused as the shop popup's own position, if chosen
        self.canvas.move(self.tag, x, y)
        self.canvas.tag_raise(self.tag)
        self.bbox = (x, y, x + w, y + h)
        # clicking anywhere outside the popup (or Escape) dismisses it, same
        # as Cancel -- armed after a short delay so the very click that
        # opened this menu can't immediately dismiss it too
        world.root.after(50, self._arm_dismiss)

    def _arm_dismiss(self):
        if self.done:
            return
        self._outside_binding = self.canvas.bind("<Button-1>", self._on_outside_click, add="+")
        self._escape_binding = self.world.root.bind("<Escape>", lambda e: self._choose("cancel"), add="+")

    def _on_outside_click(self, event):
        x0, y0, x1, y1 = self.bbox
        ex, ey = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        if not (x0 <= ex <= x1 and y0 <= ey <= y1):
            self._choose("cancel")

    def _choose(self, action):
        if self.done:
            return
        self.done = True
        self.canvas.delete(self.tag)
        if self._outside_binding is not None:
            self.canvas.unbind("<Button-1>", self._outside_binding)
        if self._escape_binding is not None:
            self.world.root.unbind("<Escape>", self._escape_binding)
        self.on_dismiss()
        # deferred via after_idle rather than called directly: save/reset
        # both end in quit_all(), which (with no chickens left to play a
        # death animation first) can destroy the whole app synchronously
        # -- doing that while still unwinding this very callback, dispatched
        # for a canvas item we just deleted above, risks corrupting Tcl's
        # internal state. Deferring lets this callback return to the event
        # loop first, same as any other "item destroys itself" pattern.
        if action == "save":
            self.world.root.after_idle(self.world.save_and_quit)
        elif action == "reset":
            self.world.root.after_idle(self.world.reset_and_quit)
        elif action == "shop":
            self.on_shop(self.origin_x, self.origin_y)


class ShopMenu:
    """Small pixel-art-styled popup (same wood-sign look as the barn menu)
    listing cosmetic items to buy with money -- text-only for now, no
    hat/nametag sprites yet, just spends money. Opened from the barn
    menu's Shop option. Affordable items are gold, unaffordable ones are
    dimmed red; clicking an unaffordable item does nothing."""

    def __init__(self, world, screen_x, screen_y, on_dismiss):
        self.world = world
        self.canvas = world.canvas
        self.on_dismiss = on_dismiss
        self.done = False
        self.tag = f"shopmenu{id(self)}"
        self._outside_binding = None
        self._escape_binding = None

        w = SHOP_W
        h = SHOP_PAD * 2 + SHOP_TITLE_H + (len(SHOP_ITEMS) + 1) * SHOP_ITEM_H
        self.canvas.create_rectangle(
            1, 1, w - 1, h - 1, fill=BARN_MENU_BG_COLOR, outline=BARN_MENU_BORDER_COLOR, width=2, tags=self.tag,
        )
        self.canvas.create_text(
            w / 2, SHOP_PAD + SHOP_TITLE_H / 2, text="Shop", font=SHOP_TITLE_FONT, fill=BARN_MENU_TEXT_COLOR,
            tags=self.tag,
        )
        self.canvas.create_line(
            SHOP_PAD, SHOP_PAD + SHOP_TITLE_H, w - SHOP_PAD, SHOP_PAD + SHOP_TITLE_H, fill=BARN_MENU_BORDER_COLOR,
            tags=self.tag,
        )

        self.rows = []  # (name_item, price_item, price) per row, for refreshing affordability colors
        y = SHOP_PAD + SHOP_TITLE_H
        for name, price in SHOP_ITEMS:
            y0, y1 = y, y + SHOP_ITEM_H
            hit = self.canvas.create_rectangle(3, y0, w - 3, y1, fill="", outline="", tags=self.tag)
            name_item = self.canvas.create_text(12, (y0 + y1) / 2, text=name, font=SHOP_FONT, anchor="w", tags=self.tag)
            price_item = self.canvas.create_text(
                w - 12, (y0 + y1) / 2, text=f"${price}", font=SHOP_FONT, anchor="e", tags=self.tag,
            )
            for it in (hit, name_item, price_item):
                self.canvas.tag_bind(it, "<Enter>", lambda e, r=hit: self.canvas.itemconfig(r, fill=SHOP_HOVER_COLOR))
                self.canvas.tag_bind(it, "<Leave>", lambda e, r=hit: self.canvas.itemconfig(r, fill=""))
                self.canvas.tag_bind(it, "<Button-1>", lambda e, pr=price: self._buy(pr))
            self.rows.append((name_item, price_item, price))
            y = y1

        y0, y1 = y, y + SHOP_ITEM_H
        exit_hit = self.canvas.create_rectangle(3, y0, w - 3, y1, fill="", outline="", tags=self.tag)
        exit_text = self.canvas.create_text(
            w / 2, (y0 + y1) / 2, text="Exit", font=SHOP_FONT, fill=BARN_MENU_TEXT_COLOR, tags=self.tag,
        )
        for it in (exit_hit, exit_text):
            self.canvas.tag_bind(it, "<Enter>", lambda e: self.canvas.itemconfig(exit_hit, fill=SHOP_HOVER_COLOR))
            self.canvas.tag_bind(it, "<Leave>", lambda e: self.canvas.itemconfig(exit_hit, fill=""))
            self.canvas.tag_bind(it, "<Button-1>", lambda e: self._close())

        self._refresh_colors()

        x = _clamp(screen_x, 0, world.canvas_w - w)
        y_pos = _clamp(screen_y, 0, world.canvas_h - h)
        self.canvas.move(self.tag, x, y_pos)
        self.canvas.tag_raise(self.tag)
        self.bbox = (x, y_pos, x + w, y_pos + h)
        world.root.after(50, self._arm_dismiss)

    def _arm_dismiss(self):
        if self.done:
            return
        self._outside_binding = self.canvas.bind("<Button-1>", self._on_outside_click, add="+")
        self._escape_binding = self.world.root.bind("<Escape>", lambda e: self._close(), add="+")

    def _on_outside_click(self, event):
        x0, y0, x1, y1 = self.bbox
        ex, ey = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        if not (x0 <= ex <= x1 and y0 <= ey <= y1):
            self._close()

    def _refresh_colors(self):
        for name_item, price_item, price in self.rows:
            color = SHOP_AFFORD_COLOR if self.world.money >= price else SHOP_UNAFFORD_COLOR
            self.canvas.itemconfig(name_item, fill=color)
            self.canvas.itemconfig(price_item, fill=color)

    def _buy(self, price):
        if self.done or self.world.money < price:
            return
        self.world.money -= price
        if self.world.pen is not None:
            self.world.pen.update_money(self.world.money)
        self._refresh_colors()

    def _close(self):
        if self.done:
            return
        self.done = True
        self.canvas.delete(self.tag)
        if self._outside_binding is not None:
            self.canvas.unbind("<Button-1>", self._outside_binding)
        if self._escape_binding is not None:
            self.world.root.unbind("<Escape>", self._escape_binding)
        self.on_dismiss()


class Chicken:
    def __init__(self, world, variant, x, y):
        self.world = world
        self.variant = variant
        self.x, self.y = x, y
        self.size = CELL * _zoom_for(variant)

        self.side = random.choice(["left", "right"])
        self.vx = 0.0
        self.vy = 0.0
        self.state = "idle"  # idle, walk, scamper, lay, eating, dragged
        self.state_ticks = 0
        self.growth_ticks = random.randint(*GROWTH_TICKS) if variant == "baby" else None
        self.anim_index = 0
        self.anim_hold = 0
        self.peck_ticks = 0
        self.dragging = False
        self.dying = False
        self.death_frame = 0
        self.death_hold = 0
        self._after_id = None  # pending root.after id for the next tick() call

        self.hungry = False
        self.hunger_cooldown = 0
        self.target_seed = None
        self.approach_side = "left"
        self.detour_point = None  # cached go-around waypoint, so the choice
                                   # of which side to detour doesn't flip-flop
                                   # tick to tick when start/target are near-symmetric
        self.inside_pen = None    # sticky inside/outside-the-fence classification (see _steer_toward)
        self.heading_angle = None  # smoothed walking-direction angle (radians) while seeking food (see _hunger_tick)
        self.episode_seeds_eaten = 0
        self.hunger_episodes = 0
        self.eat_peck_count = 0
        self.eat_hold = 0
        self.bubble_item = None

        self.canvas = world.canvas
        self.shadow_item = self.canvas.create_image(self.x, self.y, anchor="nw")
        self.sprite_item = self.canvas.create_image(self.x, self.y, anchor="nw")
        self._update_shadow()

        self.canvas.tag_bind(self.sprite_item, "<ButtonPress-1>", self.on_press)
        self.canvas.tag_bind(self.sprite_item, "<B1-Motion>", self.on_drag)
        self.canvas.tag_bind(self.sprite_item, "<ButtonRelease-1>", self.on_release)
        # right-click (or the Button-2/Ctrl-click equivalents) deletes just
        # this one chicken, with its feather-burst death animation -- it no
        # longer closes the app (only right-clicking the barn does that)
        for seq in ("<Button-3>", "<Button-2>", "<Control-Button-1>"):
            self.canvas.tag_bind(self.sprite_item, seq, self.on_right_click)

        self.pick_new_behavior()
        self.tick()

    # -- input -------------------------------------------------------
    def on_press(self, event):
        self.dragging = True
        self.state = "dragged"
        self._drag_off = (self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        self._drag_start_pos = (self.x, self.y)
        if self.target_seed is not None:
            self.target_seed.claimed_by = None
            self.target_seed = None

    def on_drag(self, event):
        if not self.dragging:
            return
        ox, oy = self._drag_off
        start_x, start_y = self._drag_start_pos
        self.x = start_x + (self.canvas.canvasx(event.x) - ox)
        self.y = start_y + (self.canvas.canvasy(event.y) - oy)
        self.canvas.coords(self.sprite_item, self.x, self.y)
        self._update_shadow()
        self.canvas.tag_raise(self.shadow_item)
        self.canvas.tag_raise(self.sprite_item)

    def on_release(self, event):
        self.dragging = False
        sx, sy = self._drag_start_pos
        moved = math.hypot(self.x - sx, self.y - sy)
        # baby chicks have no scamper art yet -- they just settle back down
        if moved < CLICK_MOVE_THRESHOLD and self.variant != "baby":
            self._start_scamper()
        else:
            self.pick_new_behavior()

    def on_right_click(self, event):
        if self.dying or self.world.shutting_down:
            return
        self.start_death()

    def _start_scamper(self):
        self.state = "scamper"
        theta = random.uniform(0, 360)
        speed = random.uniform(*SCAMPER_SPEED)
        self.vx = speed * math.cos(math.radians(theta))
        self.vy = speed * math.sin(math.radians(theta))
        if self.vx != 0:
            self.side = "left" if self.vx > 0 else "right"
        self.state_ticks = random.randint(15, 30)
        self.anim_index = 0
        self.anim_hold = 0
        self.peck_ticks = 0

    # -- behavior state machine --------------------------------------
    def pick_new_behavior(self):
        if self.variant == "baby":
            # no walk cycle of its own yet -- just stands there until it grows up
            self.state = "idle"
            self.vx = self.vy = 0.0
            self.state_ticks = random.randint(15, 40)
            self.anim_index = 0
            self.anim_hold = 0
            self.peck_ticks = 0
            return

        if not self.hungry and self.hunger_cooldown <= 0 and random.random() < HUNGER_CHANCE:
            self.hungry = True

        self._pick_wander()

    def _pick_wander(self):
        if random.random() < 0.35:
            self.state = "walk"
            theta = random.uniform(0, 360)
            speed = random.uniform(*WALK_SPEED)
            self.vx = speed * math.cos(math.radians(theta))
            self.vy = speed * math.sin(math.radians(theta))
            if self.vx != 0:
                self.side = "left" if self.vx > 0 else "right"
            self.state_ticks = random.randint(20, 60)
        else:
            self.state = "idle"
            self.vx = self.vy = 0.0
            self.state_ticks = random.randint(15, 40)
        self.anim_index = 0
        self.anim_hold = 0
        self.peck_ticks = 0

    def _move(self):
        old_x, old_y = self.x, self.y
        self.x += self.vx
        self.y += self.vy
        bottom = self.world.canvas_h - self.size
        right = self.world.canvas_w - self.size
        if self.x <= 0:
            self.x = 0
            self.vx = abs(self.vx)
        elif self.x >= right:
            self.x = right
            self.vx = -abs(self.vx)
        if self.y <= 0:
            self.y = 0
            self.vy = abs(self.vy)
        elif self.y >= bottom:
            self.y = bottom
            self.vy = -abs(self.vy)

        if self.world.pen_bounds is not None:
            self._clamp_to_pen(old_x, old_y)
        # obstacles placed closer together than a chicken's own body (the
        # barn and feed bag, by design) are merged into one combined solid
        # for collision -- otherwise a chicken nosing into that narrow gap
        # can get wedged in the crack, with each obstacle's own resolution
        # shoving it back toward the other one forever
        for rect in self.world.merged_obstacles(self.size):
            self._resolve_obstacle(rect)

        if self.vx != 0:
            self.side = "left" if self.vx > 0 else "right"
        self.canvas.coords(self.sprite_item, self.x, self.y)
        self._update_shadow()
        self.canvas.tag_raise(self.shadow_item)
        self.canvas.tag_raise(self.sprite_item)

    def _resolve_obstacle(self, rect):
        # generic solid-rectangle collision: if the tentative move landed
        # inside an obstacle, push back out along whichever axis has the
        # shallower overlap (the natural resolution regardless of which
        # direction the chicken approached from) and kill that velocity
        # component so it doesn't keep pressing into it
        ox0, oy0, ox1, oy1 = rect
        size = self.size
        bx0, by0, bx1, by1 = self.x, self.y, self.x + size, self.y + size
        if bx1 <= ox0 or bx0 >= ox1 or by1 <= oy0 or by0 >= oy1:
            return
        pen_x = min(bx1, ox1) - max(bx0, ox0)
        pen_y = min(by1, oy1) - max(by0, oy0)
        bcx, bcy = bx0 + size / 2, by0 + size / 2
        ocx, ocy = (ox0 + ox1) / 2, (oy0 + oy1) / 2
        if pen_x < pen_y:
            if bcx < ocx:
                self.x = ox0 - size
                self.vx = -abs(self.vx)
            else:
                self.x = ox1
                self.vx = abs(self.vx)
        else:
            if bcy < ocy:
                self.y = oy0 - size
                self.vy = -abs(self.vy)
            else:
                self.y = oy1
                self.vy = abs(self.vy)

    def _clamp_to_pen(self, old_x, old_y):
        # the fence is a solid rectangle wall except for a gap in the
        # bottom edge -- block any move that would cross a solid wall
        # segment, letting the chicken pass freely through the gap
        fl, ft, fr, fb = self.world.pen_bounds
        gx0, gx1 = self.world.pen_gap
        size = self.size

        # left / right walls run the full height of the pen
        if ft < self.y + size and self.y < fb:
            if self.x < fl < self.x + size:
                if old_x >= fl:  # was inside, trying to exit through the wall
                    self.x = fl
                    self.vx = abs(self.vx)
                else:  # was outside, trying to enter through the wall
                    self.x = fl - size
                    self.vx = -abs(self.vx)
            elif self.x < fr < self.x + size:
                if old_x + size <= fr:  # was inside, trying to exit through the wall
                    self.x = fr - size
                    self.vx = -abs(self.vx)
                else:  # was outside, trying to enter through the wall
                    self.x = fr
                    self.vx = abs(self.vx)

        # top wall is solid across the full width; bottom wall is solid
        # except where it crosses the gap (checked using the chicken's
        # horizontal center, so it just needs to line itself up with the
        # opening rather than fitting its whole body through it)
        cx = self.x + size / 2
        if fl < self.x + size and self.x < fr:
            if self.y < ft < self.y + size:
                if old_y >= ft:  # was inside, trying to exit through the wall
                    self.y = ft
                    self.vy = abs(self.vy)
                else:  # was outside, trying to enter through the wall
                    self.y = ft - size
                    self.vy = -abs(self.vy)
            elif self.y < fb < self.y + size and not (gx0 <= cx <= gx1):
                if old_y + size <= fb:  # was inside, trying to exit through the wall
                    self.y = fb - size
                    self.vy = -abs(self.vy)
                else:  # was outside, trying to enter through the wall
                    self.y = fb
                    self.vy = abs(self.vy)

    def _grow_up(self):
        old_size = self.size
        self.variant = random.choice(ADULT_VARIANTS)
        self.size = CELL * VARIANT_ZOOM[self.variant]
        # keep it centered on the same spot instead of jumping to a corner
        self.x -= (self.size - old_size) / 2
        self.y -= (self.size - old_size) / 2
        self.x = _clamp(self.x, 0, self.world.canvas_w - self.size)
        self.y = _clamp(self.y, 0, self.world.canvas_h - self.size)
        self.canvas.coords(self.sprite_item, self.x, self.y)
        self.growth_ticks = None
        self._update_shadow()

    def _update_shadow(self):
        shadow = self.world.assets["shadow_small" if self.variant == "baby" else "shadow_big"]
        self.canvas.itemconfig(self.shadow_item, image=shadow)
        # nudge it down so it peeks out below the character instead of
        # being fully covered by it (the shadow art sits right under the
        # character's own footprint in the sheet)
        offset = SHADOW_Y_OFFSET_NATIVE * _zoom_for(self.variant)
        self.canvas.coords(self.shadow_item, self.x, self.y + offset)

    def teleport_into_pen(self):
        """Called when the window has been shrunk out from under this
        chicken (it was out on the free-range grass beyond the fence, which
        no longer exists at the new size) -- drop it back inside the pen,
        same reset on_press already does when a chicken is picked up, so it
        doesn't try to path back out to wherever it used to be."""
        self.x, self.y = _random_pen_spot(self.world, self.size)
        self.canvas.coords(self.sprite_item, self.x, self.y)
        self._update_shadow()
        if self.target_seed is not None:
            self.target_seed.claimed_by = None
            self.target_seed = None
        self.detour_point = None
        self.heading_angle = None

    # -- feeding -------------------------------------------------------
    def _acquire_target_seed(self):
        if self.target_seed is not None:
            if self.target_seed.eaten or self.target_seed not in self.world.seeds:
                self.target_seed = None
            else:
                return self.target_seed
        best, best_d = None, None
        cx, cy = self.x + self.size / 2, self.y + self.size / 2
        for s in self.world.seeds:
            if not s.placed or s.eaten or s.claimed_by is not None:
                continue
            d = math.hypot(s.x + s.size / 2 - cx, s.y + s.size / 2 - cy)
            if best_d is None or d < best_d:
                best, best_d = s, d
        if best is not None:
            best.claimed_by = self
            self.target_seed = best
            self.detour_point = None
            self.heading_angle = None
            # decide which side we'll approach from ONCE, up front. If
            # this were recomputed every tick from the live side, it can
            # start oscillating when the seed sits nearly straight above
            # or below the chicken -- the peck-point target itself would
            # flip from one side of the seed to the other every time the
            # chicken drifted a pixel past center, so it would never
            # settle inside the arrival radius.
            cx, cy = self.x + self.size / 2, self.y + self.size / 2
            seed_cx = best.x + best.size / 2
            self.approach_side = "left" if seed_cx >= cx else "right"
        return best

    def _hunger_tick(self):
        seed = self._acquire_target_seed()
        if seed is None:
            # nothing to eat yet -- keep wandering normally, bubble stays up
            if self.state == "walk":
                self._move()
            if self.growth_ticks is not None:
                self.growth_ticks -= 1
                if self.growth_ticks <= 0:
                    self._grow_up()
            self.state_ticks -= 1
            if self.state_ticks <= 0:
                self._pick_wander()
            return

        # steer toward wherever the chicken's *peck point* needs to be
        # (not the seed's own position) so arrival already has the beak
        # lined up on the seed -- no snapping needed once it gets there
        sign = 1 if self.approach_side == "left" else -1
        seed_cx, seed_cy = seed.x + seed.size / 2, seed.y + seed.size / 2
        target_cx = seed_cx - self.size * PECK_ANCHOR_X_FRACTION * sign
        target_cy = seed_cy - self.size * PECK_ANCHOR_Y_FRACTION
        pb = self.world.pen_bounds
        if pb is not None:
            fl, ft, fr, fb = pb
            gx0, gx1 = self.world.pen_gap

            # the peck-anchor offset (it shifts the approach point up and
            # to one side so the beak lines up with the seed) can push the
            # adjusted point across a wall line on its own, on either
            # axis, even though the seed itself is clearly on one
            # particular side of it -- which would otherwise send the
            # chicken trying to enter through a solid wall segment, or
            # (just as bad) treat a genuinely outside seed as reachable in
            # a straight line because the adjusted point happened to land
            # back inside. Keep each axis on whichever side the seed's own
            # (unadjusted) position says it should actually be on
            if (seed_cx <= fl) != (target_cx <= fl):
                target_cx = seed_cx
            if (seed_cx >= fr) != (target_cx >= fr):
                target_cx = seed_cx
            if (seed_cy <= ft) != (target_cy <= ft):
                target_cy = seed_cy
            if (seed_cy >= fb) != (target_cy >= fb):
                target_cy = seed_cy

            # every wall blocks by the chicken's actual edge, not its
            # center -- so a target whose center reads as comfortably clear
            # of a wall can still be geometrically unreachable if it's
            # within about half a chicken's width/height of it, since the
            # body would have to cross the wall to bring the center that
            # close. Push it further clear, from whichever side of each
            # wall the seed is actually on, so arriving there is actually
            # possible. The bottom wall's inside-approach is skipped when
            # the target's x already lines up with the gate, since
            # crossing through there is the one legitimate way past it
            clearance = self.size / 2 - EAT_DISTANCE + 6
            if seed_cx >= fl:
                target_cx = max(target_cx, fl + clearance)
            else:
                target_cx = min(target_cx, fl - clearance)
            if seed_cx <= fr:
                target_cx = min(target_cx, fr - clearance)
            else:
                target_cx = max(target_cx, fr + clearance)
            if seed_cy >= ft:
                target_cy = max(target_cy, ft + clearance)
            else:
                target_cy = min(target_cy, ft - clearance)
            if seed_cy <= fb:
                if not (gx0 <= target_cx <= gx1):
                    target_cy = min(target_cy, fb - clearance)
            else:
                target_cy = max(target_cy, fb + clearance)

        # same idea, for the barn/feed bag: a seed dropped close enough to
        # one of them can have its peck-anchor-adjusted approach point land
        # inside the obstacle's own footprint (or just outside it, but
        # still within the chicken's own half-size of it) even though the
        # seed itself doesn't. The obstacle's hard collision blocks by the
        # chicken's actual edge, not its center, so a target within about
        # half a chicken's width/height of the obstacle can be
        # geometrically unreachable -- the body would have to overlap the
        # obstacle to bring the center that close, which collision won't
        # allow, leaving it endlessly a few pixels short. Push the target
        # straight out to the nearest edge of that clearance zone, same
        # principle as the fence clearance above
        clearance = self.size / 2 - EAT_DISTANCE + 6
        for ox0, oy0, ox1, oy1 in self.world.merged_obstacles(self.size):
            cx0, cy0, cx1, cy1 = ox0 - clearance, oy0 - clearance, ox1 + clearance, oy1 + clearance
            if not (cx0 <= target_cx <= cx1 and cy0 <= target_cy <= cy1):
                continue
            d_left, d_right = target_cx - cx0, cx1 - target_cx
            d_top, d_bottom = target_cy - cy0, cy1 - target_cy
            nearest = min(d_left, d_right, d_top, d_bottom)
            if nearest == d_left:
                target_cx = cx0
            elif nearest == d_right:
                target_cx = cx1
            elif nearest == d_top:
                target_cy = cy0
            else:
                target_cy = cy1

        cx, cy = self.x + self.size / 2, self.y + self.size / 2
        dist = math.hypot(target_cx - cx, target_cy - cy)
        if dist <= EAT_DISTANCE:
            self._start_eating(seed)
            return

        # head toward the real target, unless something solid (the fence,
        # the barn, the feed bag) sits directly between here and there --
        # re-evaluated fresh every tick, so it stays correct even as the
        # chicken (or a dragged seed) moves
        steer_x, steer_y = self._steer_toward(cx, cy, target_cx, target_cy)
        sdx, sdy = steer_x - cx, steer_y - cy
        sdist = math.hypot(sdx, sdy) or 0.01
        desired_angle = math.atan2(sdy, sdx)

        # ease the walking direction toward whatever it should be this tick
        # instead of snapping straight to it -- steer_toward's target can
        # jump abruptly (a new detour corner gets picked, the gate-crossing
        # waypoint changes, a dragged seed moves), and turning instantly to
        # face a brand new direction reads as the chicken teleporting its
        # heading rather than turning.
        #
        # Turning is done by capping the ANGLE change per tick, not by
        # linearly blending the (x, y) velocity components toward the
        # desired ones -- blending components doesn't actually bound the
        # turn: for a close-to-reversal direction change, two opposing unit
        # vectors nearly cancel, so the blended result has a tiny magnitude
        # right before normalization, and which way that tiny vector points
        # is numerically unstable. That's exactly the case (a sudden
        # near-reversal) most needing a smooth turn, and it's where plain
        # component blending was still producing a visible snap
        if self.heading_angle is None:
            self.heading_angle = desired_angle
        else:
            diff = (desired_angle - self.heading_angle + math.pi) % (2 * math.pi) - math.pi
            max_turn = math.radians(MAX_TURN_DEGREES)
            diff = max(-max_turn, min(max_turn, diff))
            self.heading_angle += diff
        hx, hy = math.cos(self.heading_angle), math.sin(self.heading_angle)

        prev_side = self.side
        self.state = "walk"
        self.vx = SEEK_SPEED * hx
        self.vy = SEEK_SPEED * hy
        self._move()
        # _move() may have just bounced self.vx/vy off a wall or obstacle
        # (hard collision responds by reversing them directly, bypassing
        # this smoothing entirely). Resync the smoothed heading to match
        # what actually happened -- otherwise next tick keeps turning from
        # the pre-bounce heading as if the bounce never happened, steering
        # straight back into whatever it just bounced off of and bouncing
        # again, which is the repeated "wobbling against the corner" look
        if self.vx != 0 or self.vy != 0:
            self.heading_angle = math.atan2(self.vy, self.vx)
            hx = math.cos(self.heading_angle)
        # face whichever way the (smoothed) heading actually points, with a
        # dead zone around straight-up/down so a heading that's mostly
        # vertical doesn't flicker the sprite left/right off tiny noise --
        # this reflects the real walking direction at every point along a
        # detour, rather than a side committed to back when the seed was
        # first spotted, which can easily be wrong by the time a winding
        # route (through the gate, around the barn) actually arrives.
        # _move() just unconditionally set self.side from the raw (tiny,
        # unsmoothed) vx sign -- restore it when inside the dead zone,
        # since otherwise that flip already happened and this dead zone
        # would only ever add flips on top of it, never prevent one
        if hx > FACE_DEADZONE:
            self.side = "left"
        elif hx < -FACE_DEADZONE:
            self.side = "right"
        else:
            self.side = prev_side

    def _steer_toward(self, sx, sy, tx, ty):
        """Point to actually head toward on the way to (tx,ty): the target
        itself if the direct line is clear, or a waypoint around whichever
        obstacle -- the pen fence, the barn, the feed bag -- is in the way.
        """
        pb = self.world.pen_bounds
        if pb is not None:
            fl, ft, fr, fb = pb
            gx0, gx1 = self.world.pen_gap
            # the gap-crossing branch below and the pen-as-obstacle branch
            # further down pull in totally different directions, and both
            # key off this same inside/outside call -- right at the gap, a
            # couple px of ordinary per-tick jitter is enough to cross the
            # strict boundary back and forth, which would otherwise flip
            # between those two strategies every single tick forever, each
            # one undoing the other's progress. Hysteresis fixes it: once
            # classified inside, require moving clearly past the wall (not
            # just a hair over the line) before switching to outside
            margin = self.size / 2 + 10
            raw_inside = fl <= sx <= fr and ft <= sy <= fb
            if self.inside_pen is None:
                self.inside_pen = raw_inside
            elif self.inside_pen:
                self.inside_pen = (fl - margin <= sx <= fr + margin and ft - margin <= sy <= fb + margin)
            else:
                self.inside_pen = raw_inside
            s_inside = self.inside_pen
            t_inside = fl <= tx <= fr and ft <= ty <= fb
            if s_inside != t_inside:
                # opposite sides of the fence -- head for the gap first,
                # aiming a healthy margin past the wall line rather than
                # exactly on it. Landing exactly at fb leaves the "inside"
                # test riding right on its own boundary, and if the real
                # target then also needs lateral movement past the left or
                # right wall's x threshold, that wall's still-live check
                # (it only cares about y-overlap, not gap x-alignment) can
                # wedge the chicken in the corner, fighting the bottom-wall
                # check the entire time neither one lets it through.
                # Aim the crossing point at whichever part of the gap is
                # closest to the target's own x (clamped to a safe span
                # within it) rather than always the dead center -- if the
                # target's already near one edge of the gate, beelining
                # through the middle first is a needless detour
                margin = self.size / 2 + 10
                gap_y = fb + margin if s_inside else fb - margin
                gap_x = _clamp(tx, gx0 + margin, gx1 - margin) if gx1 - gx0 > 2 * margin else (gx0 + gx1) / 2
                self.detour_point = None
                return (gap_x, gap_y)
            if not s_inside:
                # both outside the fence, e.g. a seed dropped beside the
                # pen -- getting to a target that isn't a clear line away
                # means going around the fence like any other obstacle.
                # Route around the actual solid wall segments (leaving the
                # gate's own opening out of it) rather than the fence's
                # full bounding rectangle -- otherwise two points that sit
                # right next to each other just outside the gate, with
                # nothing physically between them, still read as "blocked"
                # because the rectangle doesn't know it has an opening,
                # sending the chicken on a pointless detour up and over.
                #
                # Handled as its own dedicated step rather than folded into
                # the generic per-obstacle loop below, for two reasons: (1)
                # the wall segments touch corner to corner all the way
                # around, so running them through the shared close-rects
                # merge would weld the whole perimeter back into one solid
                # block, erasing the gate again; (2) the generic loop offers
                # all 4 corners of whichever segment it's routing around,
                # including the ones that face back INTO the pen -- fine
                # for a free-standing prop like the barn, but heading to an
                # "inward" corner here asks an outside chicken to dip back
                # across the wall line, which instantly flips it back to
                # "inside" and starts the whole detour over
                pad = self.size / 2 + 6
                wall_pad = 2
                wall_segments = (
                    (fl - wall_pad, ft, fl + wall_pad, fb),        # left wall
                    (fr - wall_pad, ft, fr + wall_pad, fb),        # right wall
                    (fl, ft - wall_pad, fr, ft + wall_pad),        # top wall
                    (fl, fb - wall_pad, gx0, fb + wall_pad),       # bottom, left of gate
                    (gx1, fb - wall_pad, fr, fb + wall_pad),       # bottom, right of gate
                )

                def _blocked_by_fence(x0, y0, x1, y1):
                    # deliberately checked against the RAW wall geometry,
                    # not padded -- these segments are thin lines a chicken
                    # is very often standing close beside (right by the
                    # gate, hugging the fence), and padding them the same
                    # generous amount as a free-standing prop would count
                    # an endpoint that's merely near the wall, not crossing
                    # it, as "blocked", sending it on a detour to reach a
                    # target it could already walk straight to
                    return any(
                        _segment_intersects_rect(x0, y0, x1, y1, wx0, wy0, wx1, wy1)
                        for wx0, wy0, wx1, wy1 in wall_segments
                    )

                if _blocked_by_fence(sx, sy, tx, ty):
                    if self.detour_point is not None:
                        if math.hypot(self.detour_point[0] - sx, self.detour_point[1] - sy) > 14:
                            return self.detour_point
                        self.detour_point = None
                    nudge = 24
                    outward_corners = (
                        (fl - pad - nudge, ft - pad - nudge),
                        (fr + pad + nudge, ft - pad - nudge),
                        (fl - pad - nudge, fb + pad + nudge),
                        (fr + pad + nudge, fb + pad + nudge),
                    )
                    candidates = []
                    for corner_x, corner_y in outward_corners:
                        if math.hypot(corner_x - sx, corner_y - sy) < 20:
                            continue
                        d = math.hypot(corner_x - sx, corner_y - sy) + math.hypot(tx - corner_x, ty - corner_y)
                        candidates.append((d, corner_x, corner_y))
                    candidates.sort(key=lambda c: c[0])
                    chosen = None
                    for d, corner_x, corner_y in candidates:
                        if not _blocked_by_fence(corner_x, corner_y, tx, ty):
                            chosen = (corner_x, corner_y)
                            break
                    if chosen is None and candidates:
                        chosen = (candidates[0][1], candidates[0][2])
                    if chosen is not None:
                        self.detour_point = chosen
                        return chosen

        # once a go-around corner has been chosen, keep heading for it
        # until actually reached instead of recomputing "best corner"
        # fresh every tick -- when the chicken and its target sit nearly
        # symmetric around the obstacle, two corners can be almost equally
        # good, and re-deciding every tick flip-flops between them, which
        # would otherwise stall the chicken in place beside the obstacle
        if self.detour_point is not None:
            if math.hypot(self.detour_point[0] - sx, self.detour_point[1] - sy) > 14:
                return self.detour_point
            self.detour_point = None

        # remaining obstacles: the barn and feed bag (the fence itself was
        # already handled above, as a dedicated step)
        pad = self.size / 2 + 6
        for ox0, oy0, ox1, oy1 in self.world.merged_obstacles(self.size):
            ix0, iy0, ix1, iy1 = ox0 - pad, oy0 - pad, ox1 + pad, oy1 + pad
            # whether a detour is needed at all is decided against the RAW
            # box, same reasoning as the corner validation below -- checking
            # the padded one here would trigger a detour for food merely
            # placed close to the obstacle (within the body-clearance
            # buffer) even when the direct line never actually crosses it
            if not _segment_intersects_rect(sx, sy, tx, ty, ox0, oy0, ox1, oy1):
                continue
            # route via whichever corner of the obstacle's clearance box
            # makes for the shortest go-around -- nudged a few px further
            # out so arriving there sits unambiguously outside the box
            # (a waypoint placed exactly on the boundary would leave the
            # next tick's "is it still blocked" line check balanced on a
            # floating-point knife edge, which can flip pick-a-corner
            # back and forth between two corners forever). Also skip any
            # corner we're already essentially standing at, so a
            # boundary-touching intersection test right beside the
            # obstacle can't just reselect the same spot and freeze the
            # chicken there
            nudge = 24
            corners = (
                (ix0 - nudge, iy0 - nudge), (ix1 + nudge, iy0 - nudge),
                (ix0 - nudge, iy1 + nudge), (ix1 + nudge, iy1 + nudge),
            )
            candidates = []
            for corner_x, corner_y in corners:
                if math.hypot(corner_x - sx, corner_y - sy) < 20:
                    continue
                d = math.hypot(corner_x - sx, corner_y - sy) + math.hypot(tx - corner_x, ty - corner_y)
                candidates.append((d, corner_x, corner_y))
            candidates.sort(key=lambda c: c[0])
            # the cheapest corner to reach isn't necessarily a useful one --
            # a corner on the same side of the box we're already on doesn't
            # make any real progress around it. Prefer the cheapest corner
            # that actually leaves a clear line to the target from there;
            # fall back to just the cheapest if none do.
            #
            # Validated against the RAW (unpadded) box, deliberately --
            # when food is dropped close enough to the obstacle that the
            # target itself falls inside the padded clearance zone (not
            # behind the obstacle, just near it), every corner's line to
            # it would "intersect" the padded box by definition (an
            # endpoint inside the box always counts), so none would ever
            # validate and the fallback below would end up choosing
            # whichever corner is nominally cheapest with no regard for
            # whether it's actually a sensible way around -- which is
            # exactly what flip-flops once the chicken's position shifts
            # slightly and a different corner becomes marginally cheaper
            for d, corner_x, corner_y in candidates:
                if not _segment_intersects_rect(corner_x, corner_y, tx, ty, ox0, oy0, ox1, oy1):
                    chosen = (corner_x, corner_y)
                    break
            else:
                chosen = None
            if chosen is None and candidates:
                chosen = (candidates[0][1], candidates[0][2])
            if chosen is not None:
                self.detour_point = chosen
                return chosen
        return (tx, ty)

    def _start_eating(self, seed):
        self.state = "eating"
        self.vx = self.vy = 0.0
        self.eat_peck_count = 0
        self.eat_hold = 0
        # face the seed deterministically, rather than trusting whatever
        # self.side happened to be left at from the last walking tick --
        # _hunger_tick returns as soon as it detects arrival, before it
        # ever reaches its own end-of-tick facing update, so self.side
        # would otherwise be up to one tick stale (or, if the final
        # approach heading was near-vertical, could carry over an even
        # older value via the FACE_DEADZONE branch). approach_side already
        # encodes which side of the seed the chicken is meant to end up
        # on, which is exactly what should determine which way it faces
        # to peck at it.
        self.side = self.approach_side

    def _eating_tick(self):
        self.eat_hold += 1
        if self.eat_hold >= EAT_PECK_HOLD:
            self.eat_hold = 0
            self.eat_peck_count += 1
            if self.eat_peck_count >= EAT_PECK_COUNT * 2:
                self._finish_eating()

    def _finish_eating(self):
        seed = self.target_seed
        if seed is not None:
            seed.eaten = True
            self.world.remove_seed(seed)
            self.canvas.delete(seed.sprite_item)
        self.target_seed = None
        self.episode_seeds_eaten += 1
        if self.episode_seeds_eaten < SEEDS_PER_HUNGER_EPISODE:
            # still hungry -- go find the next seed for this episode
            self.state = "idle"
            return

        self.episode_seeds_eaten = 0
        self.hungry = False
        self.hunger_cooldown = HUNGER_COOLDOWN_TICKS
        self.hunger_episodes += 1
        if self.hunger_episodes % HUNGER_EPISODES_PER_EGG == 0 and len(self.world.population) < MAX_POPULATION:
            self.state = "lay"
            self.vx = self.vy = 0.0
            self.state_ticks = random.randint(15, 25)
            self.anim_index = 0
            self.anim_hold = 0
        else:
            self.pick_new_behavior()

    def _sync_bubble(self):
        show = self.hungry and self.state != "eating" and not self.dying
        if show:
            bubble_img = self.world.assets["bubble_right" if self.side == "left" else "bubble_left"]
            if self.bubble_item is None:
                self._bubble_w, self._bubble_h = bubble_img.width(), bubble_img.height()
                self.bubble_item = self.canvas.create_image(0, 0, anchor="nw", image=bubble_img)
            else:
                self.canvas.itemconfig(self.bubble_item, image=bubble_img)
            bx = self.x + self.size / 2 - self._bubble_w / 2
            by = self.y - self._bubble_h + 6
            self.canvas.coords(self.bubble_item, bx, by)
            self.canvas.tag_raise(self.bubble_item)
        elif self.bubble_item is not None:
            self.canvas.delete(self.bubble_item)
            self.bubble_item = None

    # -- drawing -------------------------------------------------------
    def draw(self):
        animating = False
        if self.dragging:
            view_name = "front"
        elif self.state == "lay":
            view_name = "peck_away"
        elif self.state == "eating":
            view_name = "peck_front" if (self.eat_peck_count % 2 == 0) else "front"
        elif self.state == "walk":
            view_name = "away" if self.vy < 0 else "front"
            animating = True
        elif self.state == "scamper":
            view_name = "scamper_away" if self.vy < 0 else "scamper_front"
            animating = True
        elif self.variant == "baby":
            view_name = "front"
        else:
            # idle: mostly a static stand, with an occasional passing peck
            if self.peck_ticks > 0:
                self.peck_ticks -= 1
                view_name = "peck_front"
            else:
                if random.random() < PECK_CHANCE:
                    self.peck_ticks = PECK_DURATION
                view_name = "front"

        frames = self.world.assets[(self.variant, view_name, self.side)]
        if animating:
            self.anim_hold += 1
            if self.anim_hold >= ANIM_HOLD:
                self.anim_hold = 0
                self.anim_index = (self.anim_index + 1) % len(frames)
        else:
            self.anim_hold = 0
            self.anim_index = 0
        frame = frames[self.anim_index % len(frames)]
        self.canvas.itemconfig(self.sprite_item, image=frame)
        self._sync_bubble()

    def start_death(self):
        # cancel whatever tick was already scheduled from the normal
        # walk/eat/etc loop before forcing an immediate one below --
        # otherwise that stale callback fires later on top of the death
        # sequence's own chain, double-advancing the feather animation and
        # potentially touching this window again after it's destroyed
        if self._after_id is not None:
            try:
                self.world.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        self.dying = True
        self.dragging = False
        if self.bubble_item is not None:
            self.canvas.delete(self.bubble_item)
            self.bubble_item = None
        if self.target_seed is not None:
            self.target_seed.claimed_by = None
            self.target_seed = None
        self.death_frame = 0
        self.death_hold = 0
        self.tick()

    def _death_tick(self):
        frames = self.world.assets[("feather", self.variant)]
        self.canvas.itemconfig(self.sprite_item, image=frames[self.death_frame % len(frames)])
        self.death_hold += 1
        if self.death_hold >= DEATH_HOLD:
            self.death_hold = 0
            self.death_frame += 1
            if self.death_frame >= len(frames) * DEATH_LOOPS:
                self.canvas.delete(self.sprite_item, self.shadow_item)
                self.world.remove(self)
                self.world._maybe_finish_shutdown()
                return
        self._after_id = self.world.root.after(TICK_MS, self.tick)

    def _scamper_tick(self):
        # a startled scamper always runs its full course, even if the
        # chicken was hungry and mid-pursuit of food -- it resumes the
        # hunt afterward instead of being cut off instantly
        self._move()
        if self.growth_ticks is not None:
            self.growth_ticks -= 1
            if self.growth_ticks <= 0:
                self._grow_up()
        self.state_ticks -= 1
        if self.state_ticks <= 0:
            if self.hungry:
                # let the hunger branch reclaim control and pick a fresh
                # target next tick, rather than resuming a random wander
                self.state = "idle"
            else:
                self.pick_new_behavior()

    def tick(self):
        if self.dying:
            self._death_tick()
            return

        if not self.dragging:
            if self.state == "eating":
                self._eating_tick()
            elif self.state == "scamper":
                self._scamper_tick()
            elif self.hungry:
                self._hunger_tick()
            else:
                if self.state == "walk":
                    self._move()

                if self.growth_ticks is not None:
                    self.growth_ticks -= 1
                    if self.growth_ticks <= 0:
                        self._grow_up()

                if self.hunger_cooldown > 0:
                    self.hunger_cooldown -= 1

                self.state_ticks -= 1
                if self.state_ticks <= 0:
                    if self.state == "lay":
                        ex = self.x + (self.size - CELL * BABY_ZOOM) / 2
                        ey = self.y + (self.size - CELL * BABY_ZOOM) / 2
                        is_money = random.random() < MONEY_EGG_CHANCE
                        self.world.spawn_egg(ex, ey, is_money=is_money)
                    self.pick_new_behavior()

        self.draw()
        self._after_id = self.world.root.after(TICK_MS, self.tick)


def _load_save():
    """(chicken_count, money) from SAVE_PATH, or the fresh-install default
    (1 chicken, $0) if there's no save file (including right after a
    Reset, which deletes it) or it can't be read."""
    try:
        with open(SAVE_PATH) as f:
            data = json.load(f)
        count = _clamp(int(data["chicken_count"]), 0, MAX_POPULATION)
        money = max(0, int(data["money"]))
        return count, money
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return 1, 0


def _random_pen_spot(world, size):
    """A random spot inside the pen for an entity of the given size, nudged
    away from the barn/feed bag footprint where possible (not load-bearing:
    any overlap just gets pushed clear the first time that entity moves, or
    -- for a chicken -- the next time it takes a step)."""
    fl, ft, fr, fb = world.pen_bounds
    x, y = fl, ft
    for _try in range(8):
        x = random.uniform(fl, fr - size)
        y = random.uniform(ft, fb - size)
        if not any(
            x < ox1 and x + size > ox0 and y < oy1 and y + size > oy0
            for ox0, oy0, ox1, oy1 in world.obstacles
        ):
            break
    return x, y


def _spawn_start_chickens(world, count, adult_size):
    fl, ft, fr, fb = world.pen_bounds
    if count == 1:
        # matches the original single-chicken fresh-install spot exactly:
        # centered inside the pen, on the open grass below the barn
        x = _clamp((fl + fr) / 2 - adult_size / 2, fl, fr - adult_size)
        y = _clamp(fb - 90 - adult_size / 2, ft, fb - adult_size)
        world.spawn_chicken(random.choice(ADULT_VARIANTS), x, y)
        return
    # a saved count other than 1 (or 0) has no single "natural" spot --
    # scatter them randomly inside the pen instead
    for _ in range(count):
        x, y = _random_pen_spot(world, adult_size)
        world.spawn_chicken(random.choice(ADULT_VARIANTS), x, y)


def main():
    root = tk.Tk()
    root.withdraw()  # avoid flashing a default-sized window before geometry is set below
    root.title("Chicken Pet")

    canvas = tk.Canvas(root, highlightthickness=0, bg=CANVAS_BG_COLOR)
    canvas.pack(fill="both", expand=True)

    world = World(root, canvas)

    # the window can never shrink smaller than the pen's own footprint; it
    # starts a bit larger than that so a strip of free-range grass is
    # visible from the first launch, capped against the monitor size. The
    # pen's footprint only depends on world.interior_w/h (a fixed, one-time
    # layout decision -- see World.__init__), so this can all be computed
    # before the Pen itself exists
    pen_w = world.interior_w + 2 * PEN_PAD
    pen_h = world.interior_h + 2 * PEN_PAD
    root.minsize(int(pen_w), int(pen_h))
    monitor_w, monitor_h = root.winfo_screenwidth(), root.winfo_screenheight()
    margin_w, margin_h = INITIAL_WINDOW_MARGIN
    initial_w = max(pen_w, min(pen_w + margin_w, monitor_w * 0.95))
    initial_h = max(pen_h, min(pen_h + margin_h, monitor_h * 0.95))
    win_x = (monitor_w - initial_w) / 2
    win_y = (monitor_h - initial_h) / 2
    root.geometry(f"{int(initial_w)}x{int(initial_h)}+{int(win_x)}+{int(win_y)}")
    # set canvas_w/h synchronously rather than waiting for the <Configure>
    # event this geometry request will trigger -- chickens spawn (and take
    # their first tick) below, before the event loop has even started to
    # deliver that event
    world.canvas_w, world.canvas_h = initial_w, initial_h

    # home pen: centered in the window's initial size, created first so it
    # stacks underneath every chicken/seed/feedbag item spawned after it
    offset_x = (initial_w - pen_w) / 2
    offset_y = (initial_h - pen_h) / 2
    world.pen = Pen(world, offset_x, offset_y)
    world._extend_grass(0, 0, initial_w, initial_h)

    # feed bag: placed beside the barn by the Pen itself -- set up before
    # spawning chickens so a saved count > 1 can be scattered clear of it
    bag_img = world.assets["feedbag"]
    bag_x, bag_y = world.pen.feedbag_pos
    world.feedbag = FeedBag(world, bag_x, bag_y)
    world.obstacles.append((bag_x, bag_y, bag_x + bag_img.width(), bag_y + bag_img.height()))

    chicken_count, money = _load_save()
    adult_size = CELL * VARIANT_ZOOM[ADULT_VARIANTS[0]]
    _spawn_start_chickens(world, chicken_count, adult_size)

    world.money = money
    world.pen.update_money(world.money)

    canvas.bind("<Configure>", world._on_configure)
    # the window's native close control (titlebar X, Alt+F4, taskbar close,
    # ...) would otherwise just tear the whole app down via Tk's own
    # default WM_DELETE_WINDOW handling -- no save, same as a crash. Route
    # it through the same save-then-quit path as the barn menu's "Save &
    # Quit" instead, so closing the window normally never silently loses
    # progress
    root.protocol("WM_DELETE_WINDOW", world.save_and_quit)
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
