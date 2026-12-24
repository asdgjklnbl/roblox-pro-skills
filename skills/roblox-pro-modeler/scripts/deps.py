"""Finds the helper libraries. They live in their own folder in the home directory, so nothing else on the computer changes.

manifold3d (Apache 2.0): exact solid cuts and joins.   fast_simplification (MIT): fewer triangles with the same shape.
`python forge.py setup` puts them there once. numpy and Pillow come along when they are missing."""
import importlib.util, os, subprocess, sys, sysconfig
from pathlib import Path

LIB = Path(os.environ.get("MODELER_LIB") or Path.home() / ".roblox-pro-modeler" / f"py{sys.version_info[0]}{sys.version_info[1]}-{sysconfig.get_platform()}")
HOME = str(LIB.parent)
if LIB.is_dir() and str(LIB) not in sys.path: sys.path.append(str(LIB))
# a weak computer (old laptop, little memory): an empty file named LIGHT in the skill's folder, or MODELER_LIGHT=1. Smaller pictures, fewer triangles, one thing at a time
LIGHT = (Path(__file__).resolve().parent.parent / "LIGHT").exists() or os.environ.get("MODELER_LIGHT") == "1"
def hands(n):
    """how many things at once: never more than the computer has processors"""
    return 1 if LIGHT else max(1, min(n, os.cpu_count() or 2))
NEED = {"numpy": "numpy", "PIL": "pillow", "manifold3d": "manifold3d", "fast_simplification": "fast-simplification"}


def _ready_pictures():
    """the light version brings pictures that are already drawn (assets/made): put them where the tools look for them"""
    import shutil
    src = Path(__file__).resolve().parent.parent / "assets" / "made"; to = Path(HOME) / "made"
    if not src.is_dir(): return
    to.mkdir(parents=True, exist_ok=True); n = 0
    for q in src.iterdir():
        if not (to / q.name).exists(): shutil.copyfile(q, to / q.name); n += 1
    print(f"ready pictures: {n} put in place")
def missing():
    return [pip for mod, pip in NEED.items() if importlib.util.find_spec(mod) is None]


def setup():
    _ready_pictures()
    todo = missing()
    if not todo: print("everything is ready"); return _fonts()
    LIB.mkdir(parents=True, exist_ok=True)
    deps = [] if "numpy" in todo else ["--no-deps"]
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--target", str(LIB), *deps, *todo])
    if r.returncode: print("pip could not install:", ", ".join(todo)); return 1
    if str(LIB) not in sys.path: sys.path.append(str(LIB))
    print("installed:", ", ".join(todo)); return _fonts()

def _fonts():
    """a computer without Roblox (Linux) has none of its fonts: fetch open ones, so that words and Arabic look right"""
    importlib.invalidate_caches(); import uipaint
    uipaint.fetch_fonts(); return 0
