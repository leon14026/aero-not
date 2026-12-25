"""Measure how far the airfoil model is from wind tunnel tests, at small-aircraft speeds.

Usage: python scripts/measure_ranges.py FOLDER

FOLDER holds these files from the UIUC Low-Speed Airfoil Test program. They carry
their own licence, so they are not stored in this repository. Download them from
https://m-selig.ae.illinois.edu/pd/pub/lsat/vol1/ and .../vol3/ (see AIRFOILS below).

Writes docs/validation.json and docs/VALIDATION.md. The ranges in aeronot/rules.py
come from there, and a test checks that the two agree.
"""
import json
import pathlib
import re
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from aeronot import physics, rules  # noqa: E402

AIRFOILS = {  # UIUC file: (volume, name in AeroSandbox). Chosen before any error was computed.
    "CLARKYB": (3, "clarky"), "SD7037B": (1, "sd7037"), "E387C": (3, "e387"), "N6409": (1, "naca6409"),
    "SD7062B": (3, "sd7062"), "S1223": (1, "s1223"), "RG15B": (1, "rg15"), "USNPS4": (3, "usnps4"),
    "SD8020": (1, "sd8020"),  # drag only: its lift file was not used
}
LOWEST_RE = 9e4       # the tests near 60,000 are below what the referee accepts
CRUISE = (0.2, 0.7)   # share of the model's maximum lift where aircraft cruise


def blocks(path, columns):
    """Yield (Reynolds number, table) for each run in a UIUC file."""
    for part in re.split(r"Average Reynolds #:", path.read_text())[1:]:
        head, body = part.split("alpha", 1)
        re_number, rows = (int(x) for x in re.findall(r"\d+", head)[:2])
        numbers = re.findall(r"-?\d*\.?\d+", body.split("Tabulated")[0].split("\n", 1)[1])
        yield re_number, np.array(numbers[:rows * columns], float).reshape(rows, columns)


def main(folder):
    lift, drag = [], []
    for file, (_, name) in AIRFOILS.items():
        path = folder / f"{file}.LFT"
        if path.exists():
            for re_number, t in blocks(path, 3):
                rising = t[:int(np.argmax(np.diff(t[:, 0]) < 0)) + 1] if (np.diff(t[:, 0]) < 0).any() else t
                lift.append((name, re_number, rising[:, 1].max() / physics.clmax_2d(name, re_number)))
        for re_number, t in blocks(folder / f"{file}.DRG", 7):
            top = physics.clmax_2d(name, re_number)
            drag += [(name, re_number, cd / physics.profile_cd(name, re_number, cl))
                     for cl, cd in t[:, 1:3] if CRUISE[0] <= cl / top <= CRUISE[1]]
    lift = [x for x in lift if x[1] >= LOWEST_RE]
    drag = [x for x in drag if x[1] >= LOWEST_RE]

    def group(rows, low, percentiles):
        r = np.array([x[2] for x in rows if (x[1] < rules.RE_LOW) == low])
        a, m, b = np.percentile(r, [percentiles[0], 50, percentiles[1]])
        return {"runs" if percentiles == (0, 100) else "points": len(r),
                "low": round(float(a), 3), "middle": round(float(m), 3), "high": round(float(b), 3)}

    out = {"measured_over_model": {
        "max_lift": {"below": group(lift, True, (0, 100)), "above": group(lift, False, (0, 100))},
        "friction_drag": {"below": group(drag, True, (5, 95)), "above": group(drag, False, (5, 95))}}}
    (ROOT / "docs/validation.json").write_text(json.dumps(out, indent=1) + "\n")

    def cell(rows, name, low):
        r = [x[2] for x in rows if x[0] == name and (x[1] < rules.RE_LOW) == low]
        return f"{(np.mean(r) - 1) * 100:+.0f}%" if r else "-"

    m = out["measured_over_model"]
    text = [
        "# How accurate is the airfoil model?", "",
        "Real wind tunnel results compared with the model, at the speeds and sizes small aircraft fly. "
        "Made by `scripts/measure_ranges.py`.", "",
        "Source: UIUC Low-Speed Airfoil Tests, volumes 1 and 3 (M. S. Selig and colleagues, University of Illinois), "
        "https://m-selig.ae.illinois.edu/pd.html. The measurements were produced under the UIUC Low-Speed Airfoil Test "
        "program and are not copied here; only our comparison is.", "",
        "**How to read it:** +10% means the real airfoil had 10% more than the model said. "
        "For lift, a minus sign is the dangerous direction. For drag, a plus sign is.", "",
        f"| Airfoil | Max lift, below Re {rules.RE_LOW:,.0f} | Max lift, above | Friction drag, below | Friction drag, above |",
        "|---|---|---|---|---|"]
    text += [f"| {n} | {cell(lift, n, True)} | {cell(lift, n, False)} | {cell(drag, n, True)} | {cell(drag, n, False)} |"
             for _, n in AIRFOILS.values()]
    text += ["", "## Measured ranges", "", "Measured value divided by model value:", "",
             "| | Low | Middle | High | Based on |", "|---|---|---|---|---|"]
    for key, title, rows in (("max_lift", "Maximum lift", "runs"), ("friction_drag", "Friction drag", "points")):
        for side, words in (("below", f"Re below {rules.RE_LOW:,.0f}"), ("above", f"Re above {rules.RE_LOW:,.0f}")):
            g = m[key][side]
            text.append(f"| {title}, {words} | {g['low']:.2f} | {g['middle']:.2f} | {g['high']:.2f} | {g[rows]} {rows} |")
    text += ["", "Maximum lift uses the worst and best run. Friction drag uses the middle 90% of points, at lift levels "
             f"typical of cruise. `aeronot/rules.py` rounds these outwards a little, and blends from one row to the other "
             f"between Re {rules.RE_LOW:,.0f} and {rules.RE_HIGH:,.0f}.", "",
             "## What this does not cover", "",
             "- These are smooth, accurate wing sections. A rough or badly built wing will do worse.",
             "- They are airfoils, not whole wings or aircraft. The extra ranges for a finite wing, stability, trim and "
             "fuselage drag are still marked ASSUMED in `aeronot/rules.py`.",
             "- Eight airfoils for lift and nine for drag is a small sample. An unusual airfoil can fall outside it.", ""]
    (ROOT / "docs/VALIDATION.md").write_text("\n".join(text))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
