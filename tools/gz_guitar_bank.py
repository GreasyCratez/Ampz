"""gz_guitar_bank.py - factory programs for Acousticz, Electricz and Ampz: checking, levelling, writing.

A program is a name and what differs from the defaults (choices by name). tools/bank.py of each plugin holds the list.
--level plays every program through the built plugin (host_sim, the way that program is meant to be played), measures
it and stores a Volume in tools/bank_levels.json so they come out about equally loud; run it again after a rebuild.
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import gz_contract as C


def P(name, **v):
    return name, v


# one held chord after another; for the note modes a few single notes and a chord
CHORDS = "0:36:100:1.9,2:37:100:1.9,4:38:100:1.9"
SINGLE = "0:52:100:0.9,1:59:100:0.9,2:64:100:0.9,3:67:100:0.9,4:52:100:1.8,4.02:59:95:1.8,4.04:64:95:1.8,4.06:68:95:1.8"
LEAD = "0:64:105:0.7,0.75:67:105:0.7,1.5:69:105:0.7,2.25:72:105:1.4,3.75:67:105:0.7,4.5:64:105:1.4"


def measure(sim, plugin, number, values, effect=None):
    play = values.get("play", "Pattern")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "x.wav"
        cmd = [str(sim), str(plugin), "render", "--program", str(number), "--out", str(out), "--seconds", "6", "--bpm", "100"]
        cmd += ["--input", effect] if effect else ["--notes", LEAD if play == "Lead" else SINGLE if play == "Notes" else CHORDS]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with wave.open(str(out)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2) / 32768.0
            fs = w.getframerate()
    # loudness the ear agrees with better than plain level: a gentle low cut and presence lift, loudest three seconds' worth of blocks
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1.0 / fs)[:, None]
    g = f ** 2 / (f ** 2 + 60.0 ** 2) * np.sqrt((1 + (f / 1500.0) ** 2 * 2.5) / (1 + (f / 1500.0) ** 2)) * 0.95
    y = np.fft.irfft(X * g, len(x), axis=0)
    n = int(0.4 * fs)
    blocks = np.sort(np.array([(y[i:i + n] ** 2).mean() for i in range(0, len(y) - n, n // 2)]))[::-1]
    loud = 10 * math.log10(blocks[: max(1, len(blocks) // 2)].mean() + 1e-12)
    r = (x ** 2).mean(0) + 1e-12
    return loud, float(np.abs(x).max()), 10 * math.log10(r[0] / r[1])


def main(root, programs, volume_id, target=-17.0, peak=0.70, lo=-30.0, hi=5.5, effect=None):
    file = root / "tools/bank_levels.json"
    levels = json.loads(file.read_text()) if file.exists() else {}
    base = next(p for p in C.params if p[0] == volume_id)[2]
    C.write_bank(root, programs, levels, volume_id)
    if "--level" not in sys.argv and "--check" not in sys.argv:
        return
    sdk = Path(os.environ.get("MPC_SDK", root.parents[1]))
    sim = sdk / ".sdk-tools" / ("host_sim.exe" if os.name == "nt" else "host_sim")
    slug = root.name.lower()
    plugin = next(p for p in (root / "build/native").iterdir() if p.stem == slug and p.suffix in (".dll", ".dylib", ".so"))
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda k: measure(sim, plugin, k, programs[k][1], effect), range(len(programs))))
    worst = 0
    for (name, v), (loud, top, side) in zip(programs, got):
        now = levels.get(name, v.get(volume_id, base))
        step = min(target - loud, 20 * math.log10(peak / max(top, 1e-6)))
        print("%-22s %6.1f dB  peak %.2f  L-R %+.1f  %s %5.1f -> %5.1f%s" % (name, loud, top, side, volume_id, now, max(lo, min(hi, now + step)),
                                                                         "" if abs(side) < 2.5 else "   <- one-sided"))
        worst = max(worst, abs(step))
        if "--level" in sys.argv:
            levels[name] = round(max(lo, min(hi, now + step)), 1)
    print("furthest from its place: %.1f dB" % worst)
    if "--level" in sys.argv:
        file.write_text(json.dumps(levels, indent=1) + "\n")
        C.write_bank(root, programs, levels, volume_id)
