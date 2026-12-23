"""Ampz: the ordered parameter list (ids and order are permanent once released) and the pages it sits on.

    python tools/panel.py        writes src/gp_params.h and refreshes plugin.json
"""
import json
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tools"))
import gz_contract as C  # noqa: E402
import gz_amp_panel as AP  # noqa: E402
from gz_contract import add, choice, col, page, params, pages, ref, whole  # noqa: E402,F401

NAME, VERSION, UID = "Ampz", "0.1.0", "Ampz"
DESCRIPTION = (
    "Guitar amplifiers and loudspeaker cabinets for any sound on the MPC. Ten tube and transistor amps modelled from "
    "their circuits, ten classic cabinets and ten that never should have been one: Record Crate, Oil Drum, Gramophone, "
    "Fish Tank, Toy Robot. Two cabinets at once with a blend, one amp or two in stereo, a gate, dry mix, and a BENT "
    "page of circuit bends."
)

page("RIG")
add("level", "Level", 0, -24, 12, "dB", dec=1, hidden=True)        # parameter 0: nudged by the MPC on every load
AP.amp(3, 6, 45)
page("RIG")
col("INPUT")
add("input", "Input", 0, -18, 18, "dB", dec=1)
add("gate", "Gate", 0)
add("tight", "Tight", 0)
add("edge", "Edge", 0)
col("CABINET B")
choice("cabb", "Cabinet B", AP.CABS, 10)
add("blend", "Blend", 0)
add("micb", "Mic Place B", 40)
add("spread", "Spread", 50)
col("BOX")
choice("cabon", "Cabinets", ["Off", "On"], 1)
add("thump", "Thump", 50)
add("lowcut", "Low Cut", 20, 20, 500, "Hz", "log")
add("highcut", "High Cut", 20000, 1000, 20000, "Hz", "log")
col("OUTPUT")
choice("ampon", "Amp Power", ["Off", "On"], 1)
choice("amps", "Amps", ["One", "Two"], 0)
add("mix", "Mix", 100)
ref("level")
BENDS = len(params)
for id, name in (("starve", "Starve"), ("crossover", "Crossover"), ("choke", "Choke"), ("howl", "Howl"), ("hum", "Hum"), ("loose", "Loose Tube")):
    add(id, name, 0, hidden=True)
choice("cap", "Coupling Cap", ["2n2", "22n", "220n"], 1, hidden=True)
C.toggle("bend", "Bend")
SOUND = len(params)
whole("glow", "Glow", 0, 0, 7, hidden=True)
pages["AMP"], pages["RIG"] = pages["AMP"], pages.pop("RIG")
ID = C.finish()
TABS = [("AMP", 0, 0), ("RIG", 1, 0), ("BENT", 2, 0)]

# ---- the look (the owner's reference photo, 2026-12-22): shell pink and white, cream tolex, chrome: Electricz's matching amp ------
THEME = dict(                                                       # an orange combo: vinyl, walnut sides, black piping and knobs, ivory plates
    ground="vinyl", panel=(246, 112, 24), ink=(26, 14, 8), soft=(66, 26, 6), rule=(40, 20, 10), frame=(44, 22, 10),
    tab=(244, 238, 222), tabtext=(34, 20, 12), accent=(250, 244, 228), warm=(255, 236, 206), focus=(255, 255, 255),
    knob=(26, 25, 26), knob_cap=(38, 36, 37), collar=(200, 202, 206), pointer=(250, 246, 234), bezel=(22, 20, 20), bezel_metal=0.0, screw=(206, 208, 212),
    cheek=((70, 38, 20), (112, 66, 36), (150, 94, 54)), cheek_coat=0.35, piping=(18, 17, 18), panel_rough=0.5, panel_coat=0.15, exposure=0.80,
    key_a=(244, 238, 222), key_b=(230, 220, 200), key_pad=(244, 238, 222), key_on=(255, 190, 90), key_ink=(34, 20, 12), key_soft=(170, 150, 130), key_on_ink=(40, 18, 4),
    key_pad_on=(255, 190, 90), pad_ink=(34, 20, 12),
)
SUBTITLE = {"AMP": "ten amps, ten great cabinets, ten odd ones", "RIG": "what goes in, and what comes out"}
SHORT = {"cab": "Cabinet", "mic": "Mic", "micb": "Mic", "cabb": "Cabinet", "ampon": "Amp Power"}
SCENES = {"AMP": ("THE STACK", ["Amp on the shelf, cabinet below.", "Wild: the odd ones get odder."])}
NOTES = {}
SCENE_PARAM = {"AMP": [("amp", "heads.png", 10, 0, 150), ("cab", "cabs.png", 21, 150, 300)]}
PROGRAM_KNOBS = [["amp", "gain", "master", "sag"], ["bass", "middle", "treble", "presence"], ["cab", "mic", "air", "wild"], ["cabb", "blend", "mix", "level"]]
TILE_CROP = (58, 98, 448, 548)
# the MPC Sample's six knobs: permanent, like the order of the parameters
KNOBS = [("gain", "Gain"), ("cab", "Cabinet"), ("mix", "Mix")]
SHIFT = [("amp", "Amp"), ("treble", "Treble"), ("wild", "Wild")]


if __name__ == "__main__":
    C.write(root, VERSION, UID, DESCRIPTION, SOUND, "constexpr int kBends = %d;                  // the BENT page starts here" % BENDS)
    p = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
    p["shortName"] = "AMPZ"
    p["knobs"] = [{"parameter": ID[a], "label": b} for a, b in KNOBS]
    p["shiftKnobs"] = [{"parameter": ID[a], "label": b} for a, b in SHIFT]
    (root / "plugin.json").write_text(json.dumps(p, indent=2) + "\n", encoding="utf-8")
    print("panel: %d parameters" % len(params))
