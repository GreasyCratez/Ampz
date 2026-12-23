"""Ampz's factory programs. python tools/bank.py [--level | --check]   (see gz_guitar_bank.py)"""
import panel
from gz_guitar_bank import P, main

PROGRAMS = [
    # ---- guitars
    P("Tangerine Stack", amp="Plexi", gain=55, cab="4x12 Vintage"),
    P("Tweed Edge", amp="Tweed", gain=52, cab="1x12 Tweed", air=18),
    P("Black Panel Clean", amp="Black Panel", gain=28, cab="2x12 Black", air=20, amps="Two"),
    P("Chime Jangle", amp="Chime", gain=48, cab="2x12 Chime", treble=62),
    P("Brit Crunch", amp="Brit Lead", gain=48, cab="4x12 Vintage", tight=12),
    P("Modern Wall", amp="Modern", gain=60, cab="4x12 Slant", tight=30, gate=14, bass=60, middle=36),
    P("Jazz Clean Wide", amp="Jazz Clean", gain=32, cab="2x12 Jazz", amps="Two", air=16),
    P("Tiny Tube Kitchen", amp="Tiny Tube", gain=60, cab="1x8 Practice", air=26),
    P("Plexi And Green", amp="Plexi", gain=62, cab="4x12 Green", bass=56),
    P("Two Boxes", amp="Plexi", gain=50, cab="4x12 Green", cabb="4x12 Vintage", blend=50, spread=100, micb=20),
    # ---- keys, bass, voices, drums
    P("Electric Piano Combo", amp="Tweed", gain=40, cab="1x15 Combo", amps="Two", air=24),
    P("Organ Rotor Slow", amp="Tiny Tube", gain=40, cab="Rotor", wild=14, amps="Two"),
    P("Organ Rotor Fast", amp="Tweed", gain=46, cab="Rotor", wild=84, amps="Two"),
    P("Bass Combo", amp="Black Panel", gain=40, cab="1x15 Combo", bass=62, thump=68, mic=46),
    P("Bass Grit Under", amp="Tweed", gain=70, cab="4x10 Tweed", mix=45, thump=60),
    P("Drum Smash", amp="Tiny Tube", gain=62, cab="1x12 Tweed", sag=90, air=46, mix=55),
    P("Break In A Drum", amp="Tweed", gain=44, cab="Oil Drum", wild=45, mix=60),
    P("Synth Through Chime", amp="Chime", gain=42, cab="2x12 Chime", amps="Two", air=22, presence=60),
    P("Voice On A Horn", amp="Tiny Tube", gain=34, cab="Gramophone", wild=30, lowcut=140),
    P("Amp Only", amp="Black Panel", gain=36, cabon="Off", highcut=9000),
    P("Cabinet Only", ampon="Off", cab="4x12 Green", amps="Two"),
    # ---- the odd ones
    P("Record Crate", amp="Tweed", gain=42, cab="Record Crate", wild=60),
    P("Old Record", amp="Tiny Tube", gain=36, cab="Gramophone", wild=78, amps="Two"),
    P("Pocket Radio", amp="Tiny Tube", gain=44, cab="Pocket Radio", wild=58),
    P("Bad Line", amp="Dying 9 Volt", gain=42, cab="Telephone", wild=60),
    P("Fish Tank", amp="Black Panel", gain=28, cab="Fish Tank", wild=70, amps="Two"),
    P("Slashed Cone", amp="Tweed", gain=58, cab="Torn Cone", wild=66),
    P("Glass Jug", amp="Chime", gain=38, cab="Glass Jug", wild=58),
    P("Toy Robot", amp="Dying 9 Volt", gain=46, cab="Toy Robot", wild=74),
    P("Tank Meets Radio", amp="Tweed", gain=40, cab="Fish Tank", cabb="Pocket Radio", blend=45, spread=100, wild=60, amps="Two"),
    P("Runaway", amp="Runaway", gain=78, cab="4x12 Slant", sag=88, gate=20),
    P("Dying Battery", amp="Dying 9 Volt", gain=60, cab="1x8 Practice", sag=90),
    # ---- bent
    P("Cold Tubes", amp="Tweed", gain=52, cab="4x10 Tweed", bend=1, starve=58, crossover=20),
    P("Choking Valve", amp="Plexi", gain=66, cab="4x12 Green", bend=1, choke=78, cap="220n"),
    P("Too Close To The Cab", amp="Brit Lead", gain=60, cab="4x12 Vintage", bend=1, howl=72),
    P("Loose Tube Radio", amp="Tiny Tube", gain=48, cab="Pocket Radio", bend=1, loose=62, hum=26, wild=50),
    P("Everything Is Wrong", amp="Runaway", gain=66, cab="Torn Cone", bend=1, starve=34, crossover=30, choke=42, howl=40, hum=22, loose=36, cap="2n2", wild=60),
]



def level():
    """Set every program's Level with the handbook's level_check (wet against untouched, a plucked part and a pad)."""
    import json
    import re
    import subprocess
    root = panel.root
    file = root / "tools/bank_levels.json"
    levels = json.loads(file.read_text()) if file.exists() else {}
    tool = root.parent / "GreasyCratez-Handbook/tools/level_check.exe"
    out = subprocess.run([str(tool), str(root / "build/native/ampz.dll")], capture_output=True, text=True).stdout
    known = {n for n, _ in PROGRAMS}
    for m in re.finditer(r"^(.+?)\s+pluck\s+([-+\d.]+) dB\s+pad\s+([-+\d.]+) dB", out, re.M):
        name, a, b = m[1].strip(), float(m[2]), float(m[3])
        if name in known:
            levels[name] = round(max(-24.0, min(12.0, levels.get(name, 0.0) - (0.7 * max(a, b) + 0.3 * min(a, b)))), 1)
            if abs(a - b) > 8.5:
                print("%-22s pluck %+.1f, pad %+.1f: too far apart to even out" % (name, a, b))
    file.write_text(json.dumps(levels, indent=1) + "\n")


if __name__ == "__main__":
    import sys
    if "--level" in sys.argv:
        level()
        sys.argv.remove("--level")
    main(panel.root, PROGRAMS, "level")
