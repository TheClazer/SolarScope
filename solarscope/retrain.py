"""Train the Bengaluru detector again after its labels changed:  python -m solarscope.retrain"""
import shutil

from . import experiments as E
from . import train_shape
from .engine import CACHE, train_detector


def main():
    olds = [E.CACHE / "rvce_0.30.pkl", CACHE / "rvce_RandomForest_0.30.pkl", CACHE / "rvce_shape_0.30.pkl"]
    for p in olds:
        if p.exists():
            shutil.move(p, p.with_suffix(".before.pkl"))
    try:
        train_detector("rvce", "Random Forest", 0.30)
        train_shape.main("rvce")
    except BaseException:                                  # never leave the app without a working detector
        for p in olds:
            b = p.with_suffix(".before.pkl")
            if b.exists():
                shutil.copy(b, p)
        raise


if __name__ == "__main__":
    main()
