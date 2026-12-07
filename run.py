"""One command to rebuild everything: python3 run.py

Simulates the marketplace, checks the data, runs the analysis and the what-if
scenarios, then tells you where to look. Takes about 15 seconds.
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ("Simulating 8 weeks of the marketplace", "src/simulate.py"),
    ("Checking the simulated data for errors", "tests/check_invariants.py"),
    ("Running the SQL metrics, experiment readout and charts", "src/analyze.py"),
    ("Running the split-shift vs hiring scenarios (about 10 s)", "src/scenarios.py"),
]


def preflight():
    if sys.version_info < (3, 9):
        sys.exit(f"Python 3.9 or newer is needed; this is {sys.version.split()[0]}. "
                 "Install a newer Python from https://www.python.org/downloads/")
    missing = []
    for module in ("numpy", "pandas", "matplotlib"):
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    if missing:
        sys.exit(f"Missing packages: {', '.join(missing)}.\n"
                 f"Install them with:\n    {Path(sys.executable).name} -m pip install -r requirements.txt")


def main():
    preflight()
    start = time.time()
    for i, (label, script) in enumerate(STEPS, 1):
        print(f"\n[{i}/{len(STEPS)}] {label} ...", flush=True)
        t = time.time()
        result = subprocess.run([sys.executable, str(ROOT / script)], cwd=ROOT)
        if result.returncode != 0:
            sys.exit(f"\nStep {i} failed ({script}). The message above says why; nothing after it was run.")
        print(f"      done in {time.time() - t:.0f}s")
    print(f"\nAll done in {time.time() - start:.0f}s. Now open:\n"
          f"  README.md                 the case study (explains every chart)\n"
          f"  reports/results.md        every metric table\n"
          f"  reports/scenarios.md      split shifts vs hiring\n"
          f"  reports/figures/          the 7 charts\n"
          f"  docs/PRD.md               the recommendation")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped. Earlier results are left as they were; run python3 run.py again to rebuild.")
