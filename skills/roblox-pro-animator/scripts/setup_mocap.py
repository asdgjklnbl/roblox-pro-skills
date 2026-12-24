#!/usr/bin/env python3
"""One-time setup of the video part (about 1 GB, all in the folder ProAnimator in your home folder; delete that folder to remove it).

  python setup_mocap.py            install or repair      python setup_mocap.py --check     only look
Makes a private Python environment, fetches the ready-made readers from their official sites (Google MediaPipe and OpenMMLab, Apache 2.0),
and checks every file's fingerprint.
"""
import hashlib, os, shutil, subprocess, sys, urllib.request, zipfile
if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "LIGHT")) and __name__ == "__main__": sys.exit("This is the light version for weak computers: it has no video reading. Make the video into an animation on a strong computer, or describe the move in words and write it as a spec.")
HERE = os.path.dirname(os.path.abspath(__file__)); HOME = os.environ.get("PROANIM_HOME") or os.path.join(os.path.expanduser("~"), "ProAnimator"); MODELS = os.path.join(HOME, "models"); WIN = os.name == "nt"
PY = os.path.join(HOME, "venv", "Scripts" if WIN else "bin", "python.exe" if WIN else "python"); MM = "https://download.openmmlab.com/mmpose/v1/projects/"; GG = "https://storage.googleapis.com/mediapipe-models/"
FILES = {
    "det.onnx": (MM+"rtmposev1/onnx_sdk/yolox_m_8xb8-300e_humanart-c2c7a14a.zip", "3dea6513388889f0fff4b77bf7a26013600321b9eb9ceb0e9a400a82572f5f23"),
    "rtmw.onnx": (MM+"rtmw/onnx_sdk/rtmw-dw-x-l_simcc-cocktail14_270e-384x288_20231122.zip", "bd033156e5104c4f5d2edfe0453e02661e30a2f3da453ec93c8764d561b83054"),
    "body.onnx": (MM+"rtmposev1/onnx_sdk/rtmpose-x_simcc-body7_pt-body7-halpe26_700e-384x288-7fb6e239_20230606.zip", "21bdaefd1a9b7934160987e754d8eca191bc44cccbfa3ba2ef71142c6dd05a9a"),
    "pose_heavy.task": (GG+"pose_landmarker/pose_landmarker_heavy/float16/1/pose_landmarker_heavy.task", "64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b"),
    "hand.task": (GG+"hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task", "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"),
}
NEED = ["numpy==2.5.5", "pillow==13.0.0", "opencv-contrib-python==5.1.0.95", "mediapipe==1.5.0", "onnxruntime-directml==1.24.4" if WIN else "onnxruntime"]      # the versions this was tested with


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def fetch(url, path):
    part = path+".part"; have = os.path.getsize(part) if os.path.isfile(part) else 0; q = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", **({"Range": f"bytes={have}-"} if have else {})})
    with urllib.request.urlopen(q, timeout=60) as r, open(part, "ab" if have and r.status == 206 else "wb") as f:
        done = f.tell(); total = done+int(r.headers.get("Content-Length") or 0); tell = 0
        while True:
            b = r.read(1 << 20)
            if not b: break
            f.write(b); done += len(b)
            if total and done*10//total > tell: tell = done*10//total; print(f"    {tell*10}%", end="\r", flush=True)
    return part


def model(name):
    url, want = FILES[name]; path = os.path.join(MODELS, name)
    if os.path.isfile(path) and sha(path) == want: return "ok"
    print("  getting", name, "from", url.split("/")[2], flush=True); got = fetch(url, path)
    if url.endswith(".zip"):
        with zipfile.ZipFile(got) as z:
            inner = [i for i in z.namelist() if i.endswith(".onnx")][0]
            with z.open(inner) as a, open(path+".new", "wb") as b: shutil.copyfileobj(a, b, 1 << 20)
        os.remove(got); got = path+".new"
    if sha(got) != want: os.remove(got); raise SystemExit(f"{name}: the downloaded file is not the expected one, so it was removed. Try again")
    os.replace(got, path); return "ok"


def ready():
    if not os.path.isfile(PY): return "no environment"
    r = subprocess.run([PY, "-c", "import numpy, PIL, cv2, mediapipe, onnxruntime"], capture_output=True, text=True); return "ok" if r.returncode == 0 else (r.stderr.strip().splitlines() or ["broken"])[-1]


def main():
    look = "--check" in sys.argv; print("folder:", HOME); state = ready(); print("environment:", state)
    if look: print("\n".join(f"{n}: {'ok' if os.path.isfile(os.path.join(MODELS, n)) else 'missing'}" for n in FILES)); return
    os.makedirs(MODELS, exist_ok=True)
    if state != "ok":
        uv = shutil.which("uv")
        if not os.path.isfile(PY): subprocess.run([uv, "venv", "--seed", os.path.join(HOME, "venv")] if uv else [sys.executable, "-m", "venv", os.path.join(HOME, "venv")], check=True)
        for need in (NEED, [n.split("==")[0] for n in NEED]):      # if these exact versions do not exist for this Python: the newest ones
            if subprocess.run([uv, "pip", "install", "--python", PY, *need] if uv else [PY, "-m", "pip", "install", "--disable-pip-version-check", *need]).returncode == 0: break
        state = ready()
        if state != "ok": sys.exit("the environment does not work: "+state)
    for n in FILES: print(f"{n}: {model(n)}")
    print("ready")


if __name__ == "__main__": main()
