"""Train and save the app's Random Forest detectors ahead of time, so the demo never trains on the spot.
   python docs/pretrain.py      (default sharpness of every place, plus every sharpness for RVCE)"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from solarscope import data as D
from solarscope.engine import train_detector
from solarscope.experiments import GSDS

if __name__ == "__main__":
    for src, scenes in D.available(demos=True).items():
        native = scenes[0].gsd
        first = next((i for i, g in enumerate(GSDS) if g >= native - 0.011), 0)
        for g in (GSDS[first:] if src == "rvce" else [GSDS[first]]):
            t = time.time()
            train_detector(src, "Random Forest", max(g, native))
            print(f"{src} @ {max(g, native):.2f} m: {time.time() - t:.0f} s", flush=True)
