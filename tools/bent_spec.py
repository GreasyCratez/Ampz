"""bent_spec.py - Ampz's BENT page: the amplifier's own board after a circuit bender got to it (drawn by tools/bent_board.py,
the family's shared board; this file only says what is on this board).

The board: a preamp valve and its output pair, the supply's rectifier and two big capacitors, the coupling capacitor
between the first two stages, a loudspeaker lead. The bends:
  STARVE        the supply turned down: the tubes run cold and lopsided
  CROSSOVER     the output pair's bias pulled: a dead spot in the middle of every wave
  CHOKE         a wrong grid leak: loud notes shut the valve for a moment
  HOWL          the guitar put down in front of the cabinet: feedback, a few milliseconds late
  HUM           a dried-out supply capacitor: 60 cycles and the rectifier's 120
  LOOSE TUBE    a valve that rocks in its socket: crackle and drop-outs
  COUPLING CAP  2n2 (thin and spitting), 22n (stock), 220n (heavy, flubby)
  BEND          the switch that puts all of it in (down = the stock amp)
Rose solder mask (the shell pink of the panel, darkened), a preamp valve in the copper, REV GC-104.

Two Q-Link columns, read top to bottom: Starve, Crossover, Choke, Howl | Hum, Loose Tube, Coupling Cap, BEND.
"""
import bent_board as bb

bb.MASKS.setdefault("rosewater", dict(sub=(58, 20, 32), pour=(134, 58, 80), hi=(154, 72, 96), hi2=(192, 106, 130), hatch=(182, 96, 120),
                                      panel=(32, 11, 18), line=(250, 220, 228), dim=(246, 206, 218), edge=(40, 12, 22), bevel=(172, 88, 112)))
_mascot_mask = bb.mascot_mask


def _valve_mask(kind, x, y, s=1.0):
    """A nine-pin preamp valve: glass with its nipple, plates, mica, getter, pins."""
    if kind != "preamp valve":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    T = lambda px, py: (x + px * s, y + py * s)

    def box(x0, y0, x1, y1, r, fill=255):
        (a, b), (c, e) = T(x0, y0), T(x1, y1)
        d.rounded_rectangle([bb.P(a), bb.P(b), bb.P(c), bb.P(e)], radius=bb.P(r * s), fill=fill)

    box(76, 0, 84, 26, 4)                                                   # the nipple
    box(40, 16, 120, 196, 36)                                               # the glass
    box(46, 22, 114, 190, 30, 0)
    box(52, 50, 108, 57, 2)                                                 # mica plates
    box(52, 152, 108, 159, 2)
    for a in (58, 84):                                                      # two plates with ribs
        box(a, 60, a + 18, 149, 3)
        box(a + 7, 66, a + 11, 143, 2, 0)
    for a in (55, 80, 105):
        box(a - 1.5, 40, a + 1.5, 176, 1)
    box(62, 32, 98, 40, 4)                                                  # the getter ring
    box(68, 34.5, 92, 37.5, 1.5, 0)
    box(44, 190, 116, 202, 4)
    for k in range(5):
        box(51 + 13 * k, 200, 55 + 13 * k, 226, 2)
    return m, [], []


bb.mascot_mask = _valve_mask
COL_X = (36, 966)
ROW_Y = (36, 184, 332, 480)


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


bb.slot_box = _slot_box
bb.qlink_rects = lambda: ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD, RPAD = bb.SLOT_W + 14, -14
lpad = lambda k: (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H - 18)
rpad = lambda k: (COL_X[1] + RPAD, ROW_Y[k] + 18)
SUP = (412, 96)          # the supply's two capacitors (STARVE, HUM)
OUT = (430, 236)         # the output pair (CROSSOVER)
GRID = (420, 384)        # the first valve's grid leak (CHOKE)
SPK = (430, 508)         # the loudspeaker lead (HOWL)
REC = (842, 92)          # the rectifier (HUM)
SOCK = (844, 232)        # the rocking valve's socket (LOOSE)
CAP = (842, 384)         # the coupling capacitor


def parts(d, lyr):
    _ = lyr
    bb.electrolytic(d, SUP[0], SUP[1], 24, "47u")
    bb.electrolytic(d, SUP[0] + 66, SUP[1], 24, "47u")
    bb.silk_text(d, (SUP[0] - 26, SUP[1] - 48), "B+ 310 V", 13)
    for k in (0, 1):
        bb.pot(d, OUT[0] + 70 * k, OUT[1], 27, "")
        bb.silk_text(d, (OUT[0] - 12 + 70 * k, OUT[1] + 46), "V%d" % (3 + k), 13)
    bb.resistor(d, OUT[0] - 40, OUT[0] + 40, OUT[1] - 50)
    bb.silk_text(d, (OUT[0] + 50, OUT[1] - 58), "BIAS", 13)
    bb.resistor(d, GRID[0] - 34, GRID[0] + 46, GRID[1])
    bb.silk_text(d, (GRID[0] - 30, GRID[1] - 32), "1M", 13)
    bb.pot(d, GRID[0] + 96, GRID[1], 27, "")
    bb.silk_text(d, (GRID[0] + 88, GRID[1] + 46), "V1", 13)
    bb.motor(d, SPK[0] + 10, SPK[1], 34, "8 OHM")
    bb.electrolytic(d, REC[0] - 60, REC[1], 24, "47u")
    for k in range(4):
        bb.glass_diode(d, REC[0] + 20, REC[1] - 27 + 18 * k, (40, 40, 44), (200, 200, 204), 40, 11)
    bb.silk_text(d, (REC[0], REC[1] - 52), "RECT.", 13)
    bb.pot(d, SOCK[0], SOCK[1], 30, "")
    bb.silk_text(d, (SOCK[0] - 8, SOCK[1] + 48), "V2", 13)
    bb.body_contact(d, SOCK[0] - 62, SOCK[1] + 18, 10)


def on_tape(d, lyr):
    _ = lyr
    for x, w, label in ((CAP[0] - 62, 24, "2n2"), (CAP[0] - 4, 34, "22n"), (CAP[0] + 58, 46, "220n")):
        bb.film_box(d, x - w // 2, CAP[1] - 12, w, 22, "")
        bb.silk_text(d, (x, CAP[1] + 22), label, 14, fill=bb.INK, anchor="ma")


PRODUCT = "Ampz"
DEMO = {"Starve": (0.45, "45 %"), "Crossover": (0.0, "0 %"), "Choke": (0.3, "30 %"), "Howl": (0.6, "60 %"), "Hum": (0.2, "20 %"), "Loose Tube": (0.0, "0 %"),
        "Coupling Cap": (1, ""), "Bend": (1, "")}


def _k(name, pad, to, dx):
    return dict(kind="knob", param=name, name=name, pad_dx=dx, to=to, path=bb.route_hv(pad, to))


SPEC = dict(
    mask="rosewater", title="AMPZ", rev="REV GC-104", mascot=("preamp valve", 556, 150, 1.36), seed=104,
    top=[_k("Starve", lpad(0), (SUP[0], SUP[1] + 26), LPAD), _k("Crossover", lpad(1), (OUT[0], OUT[1] + 28), LPAD),
         _k("Choke", lpad(2), (GRID[0] - 34, GRID[1] + 4), LPAD), _k("Howl", lpad(3), (SPK[0] - 20, SPK[1] + 30), LPAD)],
    bottom=[_k("Hum", rpad(0), (REC[0] + 40, REC[1] - 8), RPAD), _k("Loose Tube", rpad(1), (SOCK[0] + 28, SOCK[1] - 6), RPAD),
            dict(kind="seg", param="Coupling Cap", name="Coupling Cap", options=["2n2", "22n", "220n"]),
            dict(kind="toggle", param="Bend", name="BEND")],
    traces=[
        [(SUP[0] + 66, SUP[1] + 24), (SUP[0] + 66, 156), (OUT[0] + 70, 170), (OUT[0] + 70, OUT[1] - 28)],
        [(OUT[0] + 70, OUT[1] + 28), (OUT[0] + 70, 320), (GRID[0] + 96, 336), (GRID[0] + 96, GRID[1] - 28)],
        [(GRID[0] + 96, GRID[1] + 28), (GRID[0] + 96, SPK[1]), (SPK[0] + 46, SPK[1])],
        [(REC[0] - 60, REC[1] + 24), (REC[0] - 60, 170), (SOCK[0], 180), (SOCK[0], SOCK[1] - 30)],
        [(SOCK[0], SOCK[1] + 30), (SOCK[0], 320), (CAP[0] - 4, 336), (CAP[0] - 4, CAP[1] - 16)],
    ],
    parts=parts,
    tape=[(CAP[0] + 2, CAP[1] + 6, 196, 60, 0.8, 41)],
    on_tape=on_tape,
    wires=[
        ((SUP[0] + 90, SUP[1]), (560, 40), (690, 40), (REC[0] - 84, REC[1]), (226, 60, 60)),
        ((OUT[0] - 40, OUT[1] - 50), (380, 170), (400, 150), (SUP[0] - 14, SUP[1] + 22), (240, 240, 236)),
        ((SPK[0] + 44, SPK[1] - 10), (640, 420), (560, 440), (GRID[0] + 46, GRID[1]), (60, 160, 236)),
    ],
    leads=[],
    glue=[(SUP[0] + 34, SUP[1] + 20, 24, 10), (SPK[0] + 6, SPK[1] + 34, 26, 10)],
    kapton=[(CAP[0] + 4, 456, 66, 13, 3, 23)],
    notes=[
        (516, 74, "half the volts", 17, -2),
        (526, 268, "no bias!", 17, 2),
        (352, 422, "grid chokes", 17, -2),
        (486, 520, "too close to the cab", 17, -3),
        (712, 144, "dried out", 17, 2),
        (706, 270, "wiggle it", 17, -3),
        (742, 430, "pick a cap", 17, 2, bb.PAINT_RED),
        (884, 530, "flip it", 19, -4),
    ],
    arrows=[[(928, 554), (940, 553), (954, 546)]],
    skulls=[(520, 40, 9)],
    stars=[(700, 40), (742, 474)],
    tag=(780, 496),
    legend=(566, 574),
)
