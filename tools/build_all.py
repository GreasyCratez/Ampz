#!/usr/bin/env python3
"""Test, build and check this plugin with Akai's MPC Plugin SDK (1.2) and the GreasyCratez handbook.

    python tools/build_all.py           everything: tests, native + arm32 + arm64, skin, tile, host_sim, previews, zip
    python tools/build_all.py test      the plugin tests only
    python tools/build_all.py --level   also set every program's level again from measurements (tools/bank_levels.json)

The plates in tools/chassis/ are baked art (tools/gz_paint.py, then Blender: tools/gz_render.py and tools/gz_stacks.py);
this never runs Blender. The project lives in <sdk>/plugins/; set MPC_SDK to build it from anywhere else.
The files called gz_* are shared by Acousticz, Electricz and Ampz: change the master in the handbook, not the copy here.
"""
import os
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0, str(root / "tools"))
sdk = Path(os.environ.get("MPC_SDK", root.parents[1])).resolve()
hand = Path(os.environ.get("GC_HANDBOOK", sdk / "plugins/GreasyCratez-Handbook"))
py, ext = sys.executable, ".exe" if os.name == "nt" else ""
slug = json.loads(Path("plugin.json").read_text(encoding="utf-8"))["slug"] if "slug" in json.loads(Path("plugin.json").read_text(encoding="utf-8")) else root.name.lower()


def run(*args, log=None):
    args = [str(a) for a in args]
    print(">", " ".join(Path(a).name if os.sep in a or "/" in a else a for a in args), flush=True)
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode(errors="replace")
    if log:
        Path("build", log).write_text(out, encoding="utf-8")
    print("\n".join("   " + s for s in out.splitlines() if not s.startswith("Using zig"))[-6000:], flush=True)
    r.check_returncode()


def tests():
    sys.path.insert(0, str(sdk / "tools"))
    from build import find_zig
    for src in sorted(Path("tests").glob("*_test.cpp")):
        exe = root / "build" / (src.stem + ext)
        run(*find_zig(), "c++", "-std=c++17", "-O2", "-I", sdk / "framework", "-I", "tests", "-o", exe, src)
        # its parts do not depend on each other: run them side by side
        parts = [["basics"], ["hand"]] + [[p, str(k)] for p, n in (("programs", 4), ("random", 3)) for k in range(n)] if src.stem == "guitar_test" else [[]]
        with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as pool:
            done = list(pool.map(lambda a: subprocess.run([str(exe), *a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT), parts))
        out = "".join("== %s\n%s" % (" ".join(p), r.stdout.decode(errors="replace")) for p, r in zip(parts, done))
        Path("build", src.stem + ".log").write_text(out, encoding="utf-8")
        bad = [" ".join(p) for p, r in zip(parts, done) if r.returncode]
        print("   %d parts, failed: %s" % (len(parts), ", ".join(bad) or "none"), flush=True)
        if bad:
            sys.exit(out[-6000:])


def main():
    Path("build").mkdir(exist_ok=True)
    import panel
    instrument = json.loads(Path("plugin.json").read_text(encoding="utf-8")).get("kind", "instrument") == "instrument"
    if (hand / "shared/guitar/sync.py").exists():
        run(py, hand / "shared/guitar/sync.py", "--check")
    run(py, "tools/panel.py")
    run(py, "tools/bank.py")
    if "--level" in sys.argv:
        for _ in range(2):
            run(py, sdk / "tools/build.py", root, "--target", "native", log="native.log")
            run(py, "tools/bank.py", "--level", log="levels.log")
    tests()
    if "test" in sys.argv:
        return
    run(py, sdk / "tools/build.py", root, "--target", "native", log="native.log")
    shutil.rmtree("skins", ignore_errors=True)
    run(py, "tools/gz_skin.py", "build/params.json", "skins", "--preview", "docs/skin-preview", log="skin.log")
    if (hand / "tools/logo_check.py").exists():
        run(py, hand / "tools/logo_check.py", root)
    if instrument:
        run(py, sdk / "tools/make_tile.py", root, "--background", "build/tile_art.png", "--dim", "0.10", "--blur", "0", "--accent", panel.TILE_ACCENT,
            "--preview", "build/grid.png")
    run(py, sdk / "tools/build.py", root, log="sdk.log")
    lib = "build/native/" + slug + (".dll" if ext else ".dylib" if sys.platform == "darwin" else ".so")
    run(sdk / ".sdk-tools" / ("host_sim" + ext), lib, "test", "--wav", "build/test.wav", log="host.log")
    report = sdk / ".sdk-tools" / ("preset_report_check" + ext)
    if report.exists():
        run(report, lib, *(["--linked"] if instrument else []), log="preset.log")   # the pattern knobs of the guitars write their grids
    if not instrument and (hand / ("tools/level_check" + ext)).exists():
        run(hand / ("tools/level_check" + ext), lib, log="level.log")
    run(py, sdk / "tools/preview_ui.py", root, log="preview.log")
    run(py, sdk / "tools/package.py", root)
    version = json.loads(Path("plugin.json").read_text(encoding="utf-8"))["version"]
    with zipfile.ZipFile("dist/%s-%s-mpc.zip" % (slug, version)) as z:
        assert z.testzip() is None
        for arch in ("arm32", "arm64"):
            assert any(n.endswith("VST/%s-%s.so" % (slug, arch)) for n in z.namelist()), arch
    print(root.name + ": built and tested")


if __name__ == "__main__":
    main()
