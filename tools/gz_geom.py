"""gz_geom.py - where everything sits on the pages of Acousticz, Electricz and Ampz, in final screen pixels (1280 x 628).

The print painter (gz_paint.py), the Blender bake (gz_render.py) and the skin (gz_skin.py) all read this one file and the
plugin's own panel.py (parameters, pages, THEME), so the art, the hardware and the touch areas cannot drift apart.
The camera is orthographic and tilted TILT degrees: a rectangle on the panel stays a rectangle on the screen, a point of
the panel's top lands exactly where it is written here, and only things that stand up shift upwards.
"""
import math
import os

import panel

T = panel.THEME
W, H = 1280, 628
PPU = 100.0
TILT = 15.0
CT = math.cos(math.radians(TILT))
PANEL_Z = 0.42
CHEEK = 36
KNOB = (0.33, 0.37)               # skirt radius and height, in units (1 unit = PPU pixels)
CAP = 0.56
SWEEP = 270.0
HEADER_Y = 32
COL_TOP, COL_BOT = 64, 620
TAB_H = 26
ROW0, PITCH, CELL_H = 98, 129, 124
WIN_H = 42

PAGES = [t[0] for t in panel.TABS if t[0] != "BENT"]     # BENT is drawn by bent_board.py

# ---- PLAY of the guitars: eight chord pads for one hand, the strings for the other, no knobs --------------------
# Near life size on a 7 inch MPC (1280 pixels on 151 mm = 8.5 a millimetre): the six strings span 420 pixels, 49 mm; a real guitar's span
# 52 to 54 at the bridge (owner, 2026-12-22: "nearly scale to a real guitar", not the whole screen).
CHORD_FRAME = (44, COL_TOP, 352, COL_BOT)
PLAY_FRAME = (360, COL_TOP, 1236, COL_BOT)
STAGE = (374, 100, 1222, 604)              # 848 x 504: the picture of the guitar
STRING_GAP = 84                            # a sixth of the picture's height: gz_player.h finger() divides the touch strip in six
STRING_Y = [STAGE[1] + STRING_GAP * (k + 0.5) for k in range(6)]      # low E at the top: a stroke down the screen is a down stroke
STRING_X, STRING_W, STRING_H = STAGE[0], 806, 46             # nut end to bridge
NUT = STAGE[0] + 40                        # the open / muted marks stand left of the nut
FRET_W = 52                                # five frets of it
DOT_W, DOT_H = 40 + 5 * FRET_W, 54
NECK_END = NUT + 5 * FRET_W + 22           # where the fretboard stops
BRIDGE = STAGE[0] + STRING_W
TOUCH = (NECK_END + 4, STAGE[1], STAGE[2], STAGE[3])         # the strip you strum: 522 x 504, about 61 x 59 mm
PAD_X, PAD_Y, PAD_W, PAD_H, PAD_GAP = 56, 100, 138, 120, 8


def art(x, y):
    """A point of the guitar drawings, which are written on a 648 x 300 sheet (nut 34, board's end 306, bridge 612), on STAGE's picture."""
    at, to = (0, 34, 306, 612, 648), (0, NUT - STAGE[0], NECK_END - STAGE[0], BRIDGE - STAGE[0], STAGE[2] - STAGE[0])
    k = max(0, min(3, sum(x >= a for a in at) - 1))
    return to[k] + (x - at[k]) * (to[k + 1] - to[k]) / (at[k + 1] - at[k]), y * (STAGE[3] - STAGE[1]) / 300.0


ART = 1.6                                  # and how much thicker its lines are there

# ---- the sequencers ----------------------------------------------------------------------------------------------------
GRID_FRAME = (44, COL_TOP, 978, COL_BOT)
GRID_X, STEP_W = 140, 52                   # sixteen steps
SONG_X, SONG_W = 190, 97                   # eight steps
HEAD_Y, HEAD_H = 96, 14                    # the running light
ROWS_Y = 114

# ---- the picture pages (AMP, BODY): a dark stage on the left -------------------------------------------------------------
LEFT_FRAME = (44, COL_TOP, 462, COL_BOT)
SCENE = (58, 98, 448, 548)                 # 390 x 450
HEAD_PART = 150                            # AMP: the amp's part of it; the cabinet stands under it


def has_scene(page):
    return page in panel.SCENES


def columns_x(page):
    """(x of the first column, column width, gap)."""
    if page in ("STRUM", "PICK", "SONG"):
        return (986, 250, 8)
    return (470, 250, 8) if has_scene(page) else (44, 292, 8)


def cell_rect(page, c, r):
    x0, w, gap = columns_x(page)
    x = x0 + (w + gap) * c
    return (x + 5, ROW0 + PITCH * r, x + w - 5, ROW0 + PITCH * r + CELL_H)


def parts(cell):
    x0, y0, x1, y1 = cell
    return dict(knob=(x0 + 50, y0 + 66), name=(x0 + 104, y0 + 36), window=(x0 + 100, y0 + 56, x1 - 9, y0 + 56 + WIN_H))


def columns(page):
    x0, w, gap = columns_x(page)
    return [(cap, (x0 + (w + gap) * c, COL_TOP, x0 + (w + gap) * c + w, COL_BOT), [(i, cell_rect(page, c, r)) for r, i in enumerate(ids)])
            for c, (cap, ids) in enumerate(panel.pages[page])]


def short(i, page=""):
    pid, name = panel.params[i][:2]
    return (name if page == "KNOBS" else panel.SHORT.get(pid, name)).upper()      # KNOBS mixes pages: whole names there


def cells(page):
    return [(i, q, short(i, page)) for _, _, col in columns(page) for i, q in col]


def notes(page):
    x0, w, gap = columns_x(page)
    out = []
    for c, title, paragraphs in panel.NOTES.get(page, []):
        x = x0 + (w + gap) * c
        out.append(((x, COL_TOP, x + w, COL_BOT), title, x + 18, COL_TOP + 62, w - 34, paragraphs))
    return out


# ---- keys: name -> (box, picture, kind, parameter id, button number, buttons in the group) --------------------------------
STROKES = ["rest", "down", "up", "chuck", "bass", "pinch"]


def keys(page):
    out = {}
    if page == "PLAY":
        for k in range(8):
            x, y = PAD_X + (PAD_W + PAD_GAP) * (k % 2), PAD_Y + (PAD_H + PAD_GAP) * (k // 2)
            out["pad%d" % (k + 1)] = ((x, y, PAD_W, PAD_H), "num%d" % (k + 1), "pad", "p%d" % (k + 1), 0, 1)
    if page == "STRUM":
        for r, icon in enumerate(STROKES):
            for k in range(16):
                out["%s%d" % (icon, k)] = ((GRID_X + STEP_W * k, ROWS_Y + 70 * r, STEP_W, 70), icon, "a" if k // 4 % 2 == 0 else "b", "s%02d" % (k + 1), r, 6)
        for k in range(16):
            out["accent%d" % k] = ((GRID_X + STEP_W * k, ROWS_Y + 430, STEP_W, 70), "accent", "a" if k // 4 % 2 == 0 else "b", "a%02d" % (k + 1), 0, 1)
    if page == "PICK":
        for r in range(6):
            for k in range(16):
                out["s%dk%d" % (6 - r, k)] = ((GRID_X + STEP_W * k, ROWS_Y + 83 * r, STEP_W, 83), "pick%d" % (6 - r), "a" if k // 4 % 2 == 0 else "b",
                                              "n%d%02d" % (6 - r, k + 1), 0, 1)
    if page == "SONG":
        for r in range(8):
            for k in range(8):
                out["c%dk%d" % (r + 1, k)] = ((SONG_X + SONG_W * k, ROWS_Y + 62 * r, SONG_W, 62), "num%d" % (r + 1), "a" if k % 2 == 0 else "b",
                                              "l%d" % (k + 1), r, 8)
    return out


def cap(box):
    x, y, w, h = box
    return (x + 3, y + 3, x + w - 3, y + h - 6)


# a second finish of the same panel (GZ_LOOK=name, see THEMES in panel.py) keeps its plates in its own folder
LOOK = os.environ.get("GZ_LOOK", "")
PICTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chassis")
CHASSIS = PICTURES + ("-" + LOOK if LOOK else "")
