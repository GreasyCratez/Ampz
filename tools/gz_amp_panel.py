"""gz_amp_panel.py - the AMP page that Electricz and Ampz share. The names follow src/gz_amp.h (tests compare them)."""
from gz_contract import add, choice, col, page

AMPS = ["Tweed", "Black Panel", "Chime", "Plexi", "Brit Lead", "Modern", "Jazz Clean", "Tiny Tube", "Dying 9 Volt", "Runaway"]
CABS = ["1x8 Practice", "1x12 Tweed", "4x10 Tweed", "2x12 Black", "2x12 Chime", "4x12 Green", "4x12 Vintage", "4x12 Slant", "2x12 Jazz",
        "1x15 Combo", "Record Crate", "Oil Drum", "Gramophone", "Pocket Radio", "Telephone", "Fish Tank", "Rotor", "Torn Cone", "Glass Jug",
        "Toy Robot", "Direct"]


def amp(which=0, cabinet=5, gain=50):
    page("AMP")
    col("AMP")
    choice("amp", "Amp", AMPS, which)
    add("gain", "Gain", gain)
    add("master", "Master", 45)
    add("sag", "Sag", 50)
    col("TONE")
    add("bass", "Bass", 50)
    add("middle", "Middle", 50)
    add("treble", "Treble", 55)
    add("presence", "Presence", 50)
    col("CABINET")
    choice("cab", "Cabinet", CABS, cabinet)
    add("mic", "Mic Place", 35)
    add("air", "Air", 12)
    add("wild", "Wild", 50)
