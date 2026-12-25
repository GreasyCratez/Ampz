"""gz_skin.py - the skin of Acousticz, Electricz and Ampz: the live parts on top of the rendered panels.

    python tools/gz_skin.py build/params.json skins --preview docs/skin-preview

Needs only Pillow + NumPy; the 3D pictures in tools/chassis/ were rendered once (gz_render.py, gz_stacks.py) and are
checked in. Knobs: the plate holds the knob, one film strip its pointer line. Keys: cut from the plate and its lit twin.
PLAY: six strings that swing, a dot where every finger is, and an XY pad over the strings that is the strumming hand.
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

here = Path(__file__).resolve().parent
sdk = Path(os.getenv("MPC_SDK", here.parents[2]))
sys.path.insert(0, str(sdk / "tools"))
from gen_ui import (  # noqa: E402
    Obj, obj, entry, component_definition as comp, action, button_data, hit_button, HIT_IMAGE,
    knob_filmstrip_data, overlay_component, knob_overlay_data, menu_overlay_data, dump_json,
)
import gz_geom as G  # noqa: E402
import gz_paint  # noqa: E402  # prints the Greasy.wtf mark with gc_mark
import panel  # noqa: E402
from knob_indent_line import indent_line_strip  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("params", type=Path)
ap.add_argument("out", type=Path)
ap.add_argument("--preview", type=Path, required=True)
args = ap.parse_args()
for path in (args.out, args.preview):
    path.mkdir(parents=True, exist_ok=True)

P = json.loads(args.params.read_text(encoding="utf-8"))["params"]
assert len(P) == len(panel.params) and all(p["name"] == q[1] for p, q in zip(P, panel.params)), "tools/panel.py and %s disagree" % args.params
ID, T, CHASSIS = panel.ID, panel.THEME, Path(G.CHASSIS)
PTR = json.loads((CHASSIS / "pointer.json").read_text(encoding="utf-8"))
KNOB, FRAMES, SIZES = 72, 101, (28, 25, 22)
WARM, FOCUS = T["warm"], T["focus"]
VIB, DOT = 12, 7

# ---- what the previews show where the engine writes while it plays ------------------------------------------------------
SHOW = {}
if "d6" in ID:                                                   # a G chord, just brushed
    for s, fret in zip((6, 5, 4, 3, 2, 1), (3, 2, 0, 0, 0, 3)):
        SHOW[ID["d%d" % s]] = (fret + 1) / (DOT - 1.0)
        SHOW[ID["v%d" % s]] = (3 + s) / (VIB - 1.0)
    SHOW.update({ID["p1"]: 1.0, ID["neck"]: 0.0, ID["stepnow"]: 6 / 16.0, ID["songnow"]: 2 / 8.0})
if "glow" in ID:
    SHOW[ID["glow"]] = 4 / 7.0


def handle(i): return "Parameter %d" % i
def rect(*v): return " ".join(str(int(round(x))) for x in v)
def argb(c): return "ff%02x%02x%02x" % tuple(c[:3])
def norm(i): return SHOW.get(i, P[i]["default"])
def ttf(size): return gz_paint.font(size * 0.72, "bold", 1)


assets = {HIT_IMAGE: Image.new("RGBA", (8, 8), (0, 0, 0, 0))}
defs = {"knob overlay": overlay_component("KnobOverlay", knob_overlay_data(False), "ff1a1c1c")}
tabs, links, touch = [], [], []
ACTS = [action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", "knob overlay"),
        action("Enter Pressed", "Show Overlay", "Data", "knob overlay")]


def asset(name, make):
    if name not in assets:
        assets[name] = make()
        assert assets[name].height <= 8192, name
    return name


def frame_of(name, frames, v):
    im = assets[name]
    h = im.height // frames
    f = min(frames - 1, max(0, int(round(v * (frames - 1)))))
    return im.crop((0, f * h, im.width, (f + 1) * h)).convert("RGBA")


def value_label(col, size, just="left"):
    return obj(("version", 1), ("textStyle", obj(
        ("version", 1), ("font", obj(("version", 1), ("name", "Titillium Web"), ("style", "SemiBold"), ("height", float(size)))),
        ("colour", argb(col)), ("justification", just + " verticallyCentred"), ("case", "Original"))), ("type", "Value"), ("handleName", "Data"))


def picture(name, file, frames, i, x, y):
    """A film strip that shows a parameter; it takes no touch of its own."""
    im = assets[file]
    data = Obj([("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", file), ("numFrames", frames), ("handleName", "Data")])
    kids.append(entry(name, "Image", data, rect(x, y, im.width, im.height // frames), "No", "Show", "Always", remap=[("Data", handle(i))]))
    fg.alpha_composite(frame_of(file, frames, norm(i)), (int(x), int(y)))


def ink_at(x, y, w, h, col):
    """T["ink"], or its light twin where the panel is dark there (see gz_paint.ink)."""
    if "ink_light" not in T:
        return col
    c = np.asarray(bg.crop((x, y, x + w, y + h)).convert("RGB").resize((1, 1), Image.BOX), np.float32)[0, 0] / 255.0
    return T["ink_light"] if float(np.dot(c ** 2.2, (.2126, .7152, .0722))) < 0.16 else col


def words(name, i, x, y, w, h, size, col, just="left"):
    """A live value as plain text."""
    kids.append(entry(name, "Label", value_label(col, size, just), rect(x, y, w, h), "No", "Show", "Always", remap=[("Data", handle(i))]))
    s = P[i]["display"]
    for c in panel.params[i][7] or [s]:
        assert ttf(size).getlength(c) <= w, "%s too wide for %s" % (c, name)
    ax = x + w / 2.0 if just != "left" else x
    ImageDraw.Draw(fg).text((ax, y + h / 2.0), s, font=ttf(size), fill=col, anchor="mm" if just != "left" else "lm")


def pointer_strip():
    c = KNOB / 2.0
    return indent_line_strip(KNOB, FRAMES, (c, c + PTR["dy"]), (PTR["rx"], 0), (0, -PTR["ry"]), sweep=G.SWEEP, rho=(0.16, 0.95), width=0.19, depth=1.0,
                             paint=T["pointer"])


def widest(i):
    """Every text this read-out can show, as far as it is known here."""
    par = panel.params[i]
    return max([P[i]["display"]] + list(par[7] or []), key=ttf(28).getlength)


def cell(i, q):
    """One knob with its live value: the whole cell selects its Q-Link column, the knob's own box turns it."""
    x0, y0, x1, y1 = q
    w, h, p = x1 - x0, y1 - y0, G.parts(q)
    kx, ky = p["knob"]
    a, b, c, e = p["window"]
    room = c - a - 13
    size = next((s for s in SIZES if ttf(s).getlength(widest(i)) <= room), None)
    assert size, "value too wide: %s (%d of %d)" % (widest(i), ttf(22).getlength(widest(i)), room)
    file = asset("pointer.png", pointer_strip)
    key = "cell %d %d" % (w, size)
    if key not in defs:
        defs[key] = comp(ACTS, [
            entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "14ffffff"), ("outlineColour", argb(FOCUS)), ("backgroundInset", 1.0),
                                        ("outlineThickness", 2.0)), rect(0, 0, w, h), "No", "Show", "WhenFocussed"),
            entry("knob", "Knob", knob_filmstrip_data(file, FRAMES), rect(kx - x0 - KNOB / 2, ky - y0 - KNOB / 2, KNOB, KNOB), "No", "Show", "Always"),
            entry("value", "Label", value_label(WARM, size), rect(a - x0 + 9, b - y0, room, e - b), "No", "Show", "Always")], "00000000")
    kids.append(entry(P[i]["name"], key, obj(("version", 1), ("handleName", "Data")), rect(x0, y0, w, h), "Yes", "Hide", "Always", remap=[("Data", handle(i))]))
    touch.append((len(tabs), P[i]["name"], x0, y0, w, h))
    ImageDraw.Draw(fg).text((a + 9, (b + e) / 2.0), P[i]["display"], font=ttf(size), fill=WARM, anchor="lm")
    fg.alpha_composite(frame_of(file, FRAMES, norm(i)), (int(kx - KNOB / 2), int(ky - KNOB / 2)))


# ---- keys -----------------------------------------------------------------------------------------------------------------
def key_images(page, box, pic, kind):
    """The key off and on, cut from the page's plate and its lit twin; alike keys share one pair."""
    x, y, w, h = box
    base = "%s_%s_%s" % (page.lower(), pic, kind)
    cut = lambda im: lambda: im.crop((x, y, x + w, y + h)).convert("RGB")
    if pic == "rest":                                            # a rest is chosen too, but it should not shout
        return asset(base + ".png", cut(bg)), asset(base + "_on.png", lambda: Image.blend(cut(bg)(), cut(lit)(), 0.30))
    return asset(base + ".png", cut(bg)), asset(base + "_on.png", cut(lit))


def keys(page):
    for name, (box, pic, kind, pid, number, group) in G.keys(page).items():
        x, y, w, h = box
        i = ID[pid]
        off, on = key_images(page, box, pic, kind)
        down = norm(i) > 0.5 if group == 1 else int(round(norm(i) * (group - 1))) == number
        if down:
            fg.paste(assets[on], (x, y))
        k = 1 if group == 1 else number
        if kind == "pad":                                        # the chord's name is drawn over the key, so an unseen key on top takes the touch
            kids.append(entry(name + " key", "Button", button_data(on, off, k, group), rect(x, y, w, h), "No", "Show", "Always", remap=[("Data", handle(i))]))
            c = pid[1:]
            words(name + " root", ID["c%sr" % c], x + 8, y + 22, w - 16, 60, 60, T["pad_ink"], "horizontallyCentred")
            words(name + " type", ID["c%st" % c], x + 8, y + 76, w - 16, 34, 29, T["pad_ink"], "horizontallyCentred")
            kids.append(hit_button(name, k, group, rect(x, y, w, h), remap=[("Data", handle(i))]))
        else:
            kids.append(entry(name, "Button", button_data(on, off, k, group), rect(x, y, w, h), "No", "Show", "Always", remap=[("Data", handle(i))]))
        touch.append((len(tabs), P[i]["name"], x, y, w, h))


# ---- PLAY: strings, fingers, the strumming hand --------------------------------------------------------------------------------
def string_strip(s):
    """String s (6 = low E) in VIB states of swing: a wound or plain string, its blur, its shadow."""
    w, h, q = G.STRING_W, G.STRING_H, 3
    gauge = {6: 7.4, 5: 6.4, 4: 5.3, 3: 4.2, 2: 3.4, 1: 2.8}[s]
    wound = s >= 4 or (s == 3 and T.get("wound_g", False))
    tint = np.array(T["string"] if wound else (222, 224, 226), np.float32)
    yy = (np.arange(h * q) + 0.5)[:, None] / q - h / 2.0
    xx = (np.arange(w * q) + 0.5)[None, :] / q
    shape = np.sin(np.pi * np.clip(xx / w, 0, 1)) ** 0.8
    out = Image.new("RGBA", (w, h * VIB))
    for f in range(VIB):
        amp = 12.5 * (f / (VIB - 1.0)) ** 0.9 * shape
        spread = gauge / 2.0 + amp
        u = yy / spread
        body = np.clip((spread - np.abs(yy)) * q * 0.8, 0, 1)
        thin = gauge / 2.0 / spread                                  # the same metal over a wider place
        edge = 1.0 / np.sqrt(np.clip(1 - np.clip(u, -.985, .985) ** 2, 0.03, 1))      # it lingers where it turns round
        alpha = body * np.clip(np.where(amp < 0.3, 1.0, thin * 0.95 * edge + 0.10), 0, 1)
        light = 0.50 + 0.62 * np.exp(-((yy + gauge * 0.16) / (gauge * 0.24)) ** 2) - 0.25 * np.clip(yy / gauge, 0, 1)
        light = np.where(amp < 0.3, light, 0.80 + 0.12 * edge)
        if wound:
            light = light * (0.86 + 0.20 * np.sin((xx * 1.3 + yy * 0.35) * 2.2))
        rgb = np.clip(tint[None, None] * light[..., None], 0, 255)
        sh = np.exp(-np.clip(np.abs(yy - 10.0) - spread * 0.6, 0, None) ** 2 / 7.0) * 0.42 * np.clip(1.25 - amp / 13.5, .35, 1)
        a = alpha + sh * (1 - alpha)
        c = np.where(a[..., None] > 1e-4, rgb * alpha[..., None] / np.maximum(a, 1e-4)[..., None], 0)
        im = Image.fromarray(np.dstack([c, np.broadcast_to(a, c.shape[:2]) * 255]).astype(np.uint8), "RGBA").resize((w, h), Image.BOX)
        out.paste(im, (0, f * h))
    return out


def dot_strip():
    """Not played, open, or a fingertip at one of five frets."""
    q, w, h = 4, G.DOT_W, G.DOT_H
    out = Image.new("RGBA", (w, h * DOT))
    for f in range(DOT):
        im = Image.new("RGBA", (w * q, h * q), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        cy, nut = h / 2.0, G.NUT - G.STAGE[0]
        if f == 0:
            for a in (-1, 1):
                d.line([((15 - 8) * q, (cy - 8 * a) * q), ((15 + 8) * q, (cy + 8 * a) * q)], fill=T["mark"] + (150,), width=int(3.4 * q))
        elif f == 1:
            d.ellipse([(15 - 9) * q, (cy - 9) * q, (15 + 9) * q, (cy + 9) * q], outline=T["mark"] + (255,), width=int(3.4 * q))
        else:
            cx = nut + G.FRET_W * (f - 1.5)
            r = 18.5
            sh = Image.new("L", im.size, 0)
            ImageDraw.Draw(sh).ellipse([(cx - r + 1) * q, (cy - r + 3) * q, (cx + r + 3) * q, (cy + r + 5) * q], fill=150)
            im.paste((0, 0, 0, 255), (0, 0), sh.filter(ImageFilter.GaussianBlur(3 * q)))
            for k in range(20):
                t = k / 19.0
                rr = r * (1 - t * 0.9)
                c = tuple(int(a + (b - a) * t * 0.55) for a, b in zip(T["finger"], (255, 255, 255)))
                d.ellipse([(cx - rr - 2.6 * t) * q, (cy - rr - 3.0 * t) * q, (cx + rr - 2.6 * t) * q, (cy + rr - 3.0 * t) * q], fill=c + (255,))
        out.paste(im.resize((w, h), Image.LANCZOS), (0, f * h))
    return out


def neck_strip():
    """Which fret the first one drawn is, when the hand has moved up the neck."""
    w, h = 74, 28
    out = Image.new("RGBA", (w, h * 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    for f in range(1, 16):
        d.rounded_rectangle((0, f * h + 1, w - 1, f * h + h - 2), 6, fill=(14, 12, 12, 215))
        d.text((w / 2.0, f * h + h / 2.0 - 1), "fret %d" % (f + 1), font=gz_paint.font(21, "semi", 1), fill=WARM, anchor="mm")
    return out


def plectrum():
    q, n = 4, 88
    pts = []
    for k in range(120):
        a = k * math.tau / 120
        r = 30.0 * (1 + 0.17 * math.cos(3 * (a - math.pi / 2)))
        pts.append(((n / 2 + r * math.cos(a)) * q, (n / 2 - 1 + r * math.sin(a)) * q))
    im = Image.new("RGBA", (n * q, n * q), (0, 0, 0, 0))
    sh = Image.new("L", im.size, 0)
    ImageDraw.Draw(sh).polygon([(x + 4 * q, y + 7 * q) for x, y in pts], fill=140)
    im.paste((0, 0, 0, 255), (0, 0), sh.filter(ImageFilter.GaussianBlur(4 * q)))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    yy, xx = np.mgrid[0:n * q, 0:n * q] / float(n * q)
    rng = np.random.default_rng(8)
    blot = np.clip(gz_paint.noise(rng, n * q, n * q, 74, 100) * 2.2 + 0.4, 0, 1)
    c = np.array(T["pick"][0], np.float32) * (1 - blot[..., None]) + np.array(T["pick"][1], np.float32) * blot[..., None]
    c = c * (1.22 - 0.5 * yy[..., None]) + 46 * np.exp(-(((xx - .40) / .14) ** 2 + ((yy - .33) / .09) ** 2))[..., None]
    im.paste(Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)), (0, 0), m)
    return im.resize((n, n), Image.LANCZOS)


def play_stage():
    x0 = G.STAGE[0]
    dots = asset("fingers.png", dot_strip)
    for s in range(6, 0, -1):
        y = G.STRING_Y[6 - s]
        picture("string %d" % s, asset("string_%d.png" % s, lambda: string_strip(s)), VIB, ID["v%d" % s], G.STRING_X, y - G.STRING_H / 2)
    for s in range(6, 0, -1):
        picture("finger %d" % s, dots, DOT, ID["d%d" % s], x0, G.STRING_Y[6 - s] - G.DOT_H / 2)
    picture("neck place", asset("neck.png", neck_strip), 16, ID["neck"], G.NUT + 4, G.STAGE[3] - 32)
    a, b, c, e = G.TOUCH
    file = asset("plectrum.png", plectrum)
    kids.append(entry("strum here", "XYPad", obj(("version", 1), ("xPositionHandle", handle(ID["platex"])), ("yPositionHandle", handle(ID["plate"])), ("image", file)),
                      rect(a, b, c - a, e - b), "No", "Show", "Always"))
    touch.append((len(tabs), "strum here", a, b, c - a, e - b))
    im = assets[file]
    fg.alpha_composite(im, (int(a + norm(ID["platex"]) * (c - a) - im.width / 2), int(b + (1 - norm(ID["plate"])) * (e - b) - im.height / 2)))


# ---- the running light, the pictures of amps, cabinets and bodies ------------------------------------------------------------
def light_strip(n, w):
    h, q = G.HEAD_H, 3
    out = Image.new("RGBA", (n * w, h * (n + 1)), (0, 0, 0, 0))
    for f in range(n + 1):
        im = Image.new("RGBA", (n * w * q, h * q), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for k in range(n):
            on = k == f - 1
            cx = (k + .5) * w * q
            half = (w * .5 - 7) * q
            d.rounded_rectangle((cx - half, 4.5 * q, cx + half, (h - 4.5) * q), 2.5 * q, fill=T["key_on"] + (255,) if on else (92, 84, 80, 255))
            if on:
                d.rounded_rectangle((cx - half - 4 * q, 1.5 * q, cx + half + 4 * q, (h - 1.5) * q), 5 * q, outline=T["key_on"] + (110,), width=2 * q)
        out.paste(im.resize((n * w, h), Image.LANCZOS), (0, f * h))
    return out


def glow_strip():
    w, h = 390, G.HEAD_PART
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    g = np.exp(-(((xx - w / 2) / 150) ** 2 + ((yy - h * .55) / 60) ** 2))
    out = Image.new("RGBA", (w, h * 8), (0, 0, 0, 0))
    for f in range(8):
        a = np.clip(g * 74 * (f / 7.0) ** 1.2, 0, 255)
        out.paste(Image.fromarray(np.dstack([np.full_like(g, 255), np.full_like(g, 132), np.full_like(g, 44), a]).astype(np.uint8), "RGBA"), (0, f * h))
    return out


def frames_of(kind, n, size):
    """tools/chassis/<kind>_00.png ... one under the other; a second finish falls back on the first one's pictures."""
    def stack():
        out = Image.new("RGB", (size[0], size[1] * n))
        for k in range(n):
            im = Image.open(own if (own := CHASSIS / ("%s_%02d.png" % (kind, k))).exists() else Path(G.PICTURES) / own.name).convert("RGB")
            assert im.size == size, (kind, k, im.size)
            out.paste(im, (0, size[1] * k))
        return out
    return stack


def pictures(page):
    """panel.PICTURES: photographs that follow a parameter, laid over the plate: page -> [(parameter, file, how many, box)]."""
    for pid, file, n, (x, y, w, h) in getattr(panel, "PICTURES", {}).get(page, []):
        picture(file.split(".")[0], asset(file, frames_of(file.split(".")[0], n, (w, h))), n, ID[pid], x, y)


def scene(page):
    x, y = G.SCENE[:2]
    for pid, file, n, dy, h in panel.SCENE_PARAM.get(page, []):
        kind = file.split(".")[0]
        picture(kind, asset(file, frames_of(kind, n, (390, h))), n, ID[pid], x, y + dy)
        if kind == "heads" and "glow" in ID:
            picture("glow", asset("glow.png", glow_strip), 8, ID["glow"], x, y + dy)


# ---- page plumbing ---------------------------------------------------------------------------------------------------------
def qmap(groups):
    q = {13 + c - 4 * r: v for c, col in enumerate(groups) for r, v in enumerate(col)}
    return Obj(("Q-Link %d" % n, q.get(n, -1)) for n in range(1, 17))


def build_page(name):
    global bg, fg, kids, lit
    bg = Image.open(CHASSIS / ("plate_%s.png" % name.lower())).convert("RGBA")
    assert bg.size == (G.W, G.H)
    if G.keys(name):
        lit = Image.open(CHASSIS / ("plate_%s_on.png" % name.lower())).convert("RGBA")
    fg, kids = Image.new("RGBA", bg.size, (0, 0, 0, 0)), []
    keys(name)
    pictures(name)
    if name == "PLAY" and "d6" in ID:
        play_stage()
    if name == "PLAY" and "keymode" in ID:
        import gz_keybar
        gz_keybar.place(globals())
    if name in ("STRUM", "PICK"):
        picture("light", asset("light16.png", lambda: light_strip(16, G.STEP_W)), 17, ID["stepnow"], G.GRID_X, G.HEAD_Y)
    if name == "SONG":
        picture("light", asset("light8.png", lambda: light_strip(8, G.SONG_W)), 9, ID["songnow"], G.SONG_X, G.HEAD_Y)
        for r in range(8):
            y = G.ROWS_Y + 62 * r + 8
            words("row %d root" % (r + 1), ID["c%dr" % (r + 1)], 58, y, 44, 44, 34, ink_at(58, y, 44, 44, T["ink"]))
            words("row %d type" % (r + 1), ID["c%dt" % (r + 1)], 102, y + 2, 84, 42, 26, ink_at(102, y, 84, 42, T["soft"]))
    scene(name)
    groups, boxes = [], []
    for _, (fx0, _, fx1, _), col in G.columns(name):
        for i, q in col:
            cell(i, q)
        groups.append([i for i, _ in col])
        boxes.append(rect(fx0 + 3, G.ROW0 - 3, fx1 - fx0 - 6, G.PITCH * (len(col) - 1) + G.CELL_H + 6))
    if name == "PLAY" and not groups:                              # no knob on the page, but the Q-Links go on doing what KNOBS shows
        groups = [ids for _, ids in panel.pages["KNOBS"]]
    num = len(tabs)
    tab, fn, sub = panel.TABS[num]
    file = "page_%d.png" % num
    assets[file] = bg.convert("RGB")
    tabs.append(obj(("version", 1), ("tabName", tab), ("fnKeyIndex", fn), ("fnKeySubIndex", sub),
                    ("componentDefinition", comp([], kids, argb(T["panel"]), bg_image=file)), ("qlinkBoundsData", boxes)))
    links.append(obj(("Tab", fn + 1), ("SubTab", sub + 1), ("Bank Direction", "Column"), ("Q-Links", qmap(groups))))
    im = bg.copy()
    im.alpha_composite(fg)
    im.convert("RGB").save(args.preview / ("%d-%s.png" % (num + 1, name)))
    return im


for name in G.PAGES:
    shot = build_page(name)
    if name == G.PAGES[0]:
        shot.crop(panel.TILE_CROP if hasattr(panel, "TILE_CROP") else G.STAGE).convert("RGB").save(args.params.parent / "tile_art.png")

if panel.TABS[-1][0] == "BENT":                                   # the circuit-bent board (the family's bent_board.py)
    import bent_board
    import bent_spec
    index = {p["name"]: p["index"] for p in P}
    board = bent_board.render_page(bent_spec.SPEC)
    parts = bent_board.make_assets(bent_spec.SPEC)
    assets.update(parts)
    assets["page_%d.png" % len(tabs)] = board.convert("RGB")
    more, kids, boxes = bent_board.tui_page(bent_spec.SPEC, lambda n: handle(index[n]))
    defs.update(more)
    _, fn, sub = panel.TABS[-1]
    touch += [(len(tabs), c["param"], 0, 0, 0, 0) for c in bent_spec.SPEC["top"] + bent_spec.SPEC["bottom"]]
    links.append(obj(("Tab", fn + 1), ("SubTab", sub + 1), ("Bank Direction", "Column"),
                     ("Q-Links", qmap([[index[n] for n in col] for col in bent_spec.qlink_columns(bent_spec.SPEC)]))))
    bent_board.page_with_widgets(board, bent_spec.SPEC, parts, bent_spec.DEMO).convert("RGB").save(args.preview / ("%d-BENT.png" % (len(tabs) + 1)))
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", fn), ("fnKeySubIndex", sub),
                    ("componentDefinition", comp([], kids, "ff000000", bg_image="page_%d.png" % len(tabs))), ("qlinkBoundsData", boxes)))

# ---- checks ---------------------------------------------------------------------------------------------------------------
for a in range(len(touch)):
    for b in range(a + 1, len(touch)):
        ta, na, ax, ay, aw, ah = touch[a]
        tb, nb, bx, by, bw, bh = touch[b]
        if ta == tb and ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
            sys.exit("touch areas overlap on page %d: %s / %s" % (ta + 1, na, nb))
placed = {n for _, n, *_ in touch} | {"Strings Across", "Strings Along"}
missing = [p[1] for p in panel.params[:panel.SOUND] if p[1] not in placed]
assert not missing, "not on any page: %s" % missing

total = 0
for name, im in assets.items():
    im.save(args.out / name, optimize=True)
    if not name.startswith("page_"):
        total += im.width * im.height * 4
print("skin: %d images, film strips and pictures unpack to %.1f MB (pages %.1f MB)" % (len(assets), total / 1e6, len(tabs) * G.W * G.H * 4 / 1e6))

strings = [obj(("key", handle(p["index"])), ("value", p["choices"])) for p in P if p["choices"] and panel.params[p["index"]][6] == "choice"]
info = obj(("version", 1), ("type", "CompleteDescription"))
tui = obj(("version", 1), ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                                       ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs.items()]))),
          ("replacementStrings", strings), ("info", info), ("tabs", tabs))
q = obj(("version", 4), ("info", info), ("Screen Mode Q-Links", obj(("version", 4), ("map", links))),
        ("Program Mode Q-Links", qmap([[ID[k] for k in col] for col in panel.PROGRAM_KNOBS])))
for fn, data in (("TUI", obj(("pageData", tui))), ("Q-Links", q)):
    (args.out / (fn + ".json")).write_text(dump_json(data) + "\n", encoding="utf-8")
