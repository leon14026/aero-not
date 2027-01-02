"""Measure how far the airfoil model is from wind tunnel tests, at small-aircraft speeds.

Usage: python scripts/measure_ranges.py FOLDER

FOLDER holds volume01.zip to volume06.zip from the UIUC Low-Speed Airfoil Test program. They carry
their own licence, so they are not stored in this repository. Download them from
https://m-selig.ae.illinois.edu/pd/pub/lsat/ (volume01.zip and so on).

Writes docs/validation.json, docs/VALIDATION.md and aeronot/tunnel.py. The ranges in aeronot/rules.py
come from there, and a test checks that they agree.
"""
import collections
import json
import pathlib
import re
import sys
import zipfile

import aerosandbox
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from aeronot import physics, rules  # noqa: E402

DRAG = {  # UIUC file: (volume, name in AeroSandbox). Chosen before any error was computed.
    "CLARKYB": (3, "clarky"), "SD7037B": (1, "sd7037"), "E387C": (3, "e387"), "N6409": (1, "naca6409"), "SD7062B": (3, "sd7062"),
    "S1223": (1, "s1223"), "RG15B": (1, "rg15"), "USNPS4": (3, "usnps4"), "SD8020": (1, "sd8020"),
}
LOWEST_RE = {"lift": 7.9e4, "drag": 9e4}  # the referee accepts 80,000 and up
CRUISE = (0.2, 0.7)   # share of the model's maximum lift where aircraft cruise
OTHER_NAMES = {       # UIUC's name: AeroSandbox's, where they are not the same letters
    "Clark-Y": "clarky", "CG Ultimate": "ultimate", "Falcon 56 Mk III": "falcon", "M6 (65%)": "m665", "M6 (85%)": "m685", "GEMINI": "geminism",
    "MA409": "ma409sm", "MB253515": "mb253515sm", "WASP": "waspsm", "CR-001": "cr001sm", "DH4009": "dh4009sm", "ESA": "esa40",
    "AG40d-02r": "ag40d-02r", "AG455ct-02r": "ag455ct-02r"}
WRONG_SHAPE = {"gm15sm"}  # AeroSandbox's copy has 2% of chord more camber than the wing that was tested. All others were within 1%
KNOWN = {f.stem for f in (pathlib.Path(aerosandbox.__file__).parent / "geometry/airfoil/airfoil_database").glob("*.dat")}


def texts(folder, volume, kind):
    """Every test in one volume, as text. The first three volumes are one long file each."""
    with zipfile.ZipFile(folder / f"volume{volume:02}.zip") as z:
        for name in sorted(z.namelist()):
            if re.search({"lift": r"LIFT\d+\.TXT|_(lft|lift)\.\w+$", "drag": r"DRAG\d+\.TXT"}[kind], name):
                yield from re.split(r"(?m)^(?=:{14}\s*\n\S+\s*\n:{14})", z.read(name).decode("latin-1"))


def runs(text):
    """(Reynolds number, table) for each run in one test."""
    for part in re.split(r"Average Reynolds #:", text)[1:]:
        if "alpha" not in part:
            continue
        head, body = part.split("alpha", 1)
        rows = []
        for line in body.splitlines()[1:]:
            if re.match(r"\s*-?\d*\.\d+\s+-?\d*\.\d+", line):
                rows.append([float(x) for x in re.findall(r"-?\d*\.\d+", line)])
            elif line.strip():
                break
        short = min(map(len, rows), default=0)
        yield float(re.search(r"[\d.]+", head)[0]), np.array([r[:short] for r in rows])


def name_of(test):
    """AeroSandbox's name for a tested airfoil, or None. Models of the same airfoil are marked (A), (B) and so on."""
    plain = re.sub(r"\s*(\([A-Z]\)|(-[23]0 )?[Ff][Pp]?0)$", "", test.strip())
    name = OTHER_NAMES.get(plain) or re.sub(r"[^a-z0-9]", "", plain.lower())
    return name if (name in KNOWN or re.fullmatch(r"naca\d{4}", name)) and name not in WRONG_SHAPE else None


def is_clean(comment):
    """A bare airfoil: no trip strips, tabs, coverings or open bays, and any flap at zero."""
    c = comment.strip().strip("'").lower()
    return (c.startswith("clean") or re.fullmatch(r"flap = 0 degs(: clean)?", c)) and not re.search(r"flap = (?!0)|open bay|covering|obechi|sealed|chord\)", c)


def lift_runs(folder):
    """(airfoil, Reynolds number, measured / model) for every clean run that went far enough to stall."""
    for volume in range(1, 7):
        for text in texts(folder, volume, "lift"):
            test, comment = (re.search(rf"(?m)^{k}:(.*)$", text) for k in ("Airfoil", "Comment"))
            name = name_of(test[1]) if test else None
            if not name or not comment or not is_clean(comment[1]):
                continue
            for reynolds, t in runs(text):
                if reynolds < LOWEST_RE["lift"]:
                    continue
                t = t[:int(np.argmax(t[:, 0])) + 1]  # the way up only: the way back down shows a different, lower lift
                top = int(np.argmax(t[:, 1]))
                if top < len(t) - 1:
                    yield name, reynolds, float(t[top, 1] / physics.clmax_2d(name, reynolds))


def drag_points(folder):
    for file, (volume, name) in DRAG.items():
        text = next(t for t in texts(folder, volume, "drag") if f"\n{file}.DRG" in t[:60])
        for reynolds, t in runs(text):
            if reynolds >= LOWEST_RE["drag"]:
                top = physics.clmax_2d(name, reynolds)
                yield from ((name, reynolds, cd / physics.profile_cd(name, reynolds, cl))
                            for cl, cd in t[:, 1:3] if CRUISE[0] <= cl / top <= CRUISE[1])


def is_low(row):
    return row[1] < rules.RE_LOW


def spread(rows, ends, what):
    a, m, b = np.percentile([x[2] for x in rows], [ends[0], 50, ends[1]])
    return {what: len(rows), "airfoils": len({x[0] for x in rows}), "low": round(float(a), 3), "middle": round(float(m), 3), "high": round(float(b), 3)}


def left_out(rows):
    """How often a range set by the other airfoils holds for one that was left out."""
    inside = 0
    for name in {x[0] for x in rows}:
        low, high = np.percentile([x[2] for x in rows if x[0] != name], [2.5, 97.5])
        inside += sum(low <= x[2] <= high for x in rows if x[0] == name)
    return round(100 * inside / len(rows))


def main(folder):
    lift, drag = list(lift_runs(folder)), list(drag_points(folder))
    names = sorted({x[0] for x in lift} | {x[0] for x in drag})
    camber = {n: 100 * float(physics.airfoil(n).max_camber()) for n in names}
    usual = [x for x in lift if camber[x[0]] < rules.CAMBER_FROM + 0.1]
    curved = [x for x in lift if camber[x[0]] >= rules.CAMBER_FROM + 0.1]
    sides = (("below", True), ("above", False))
    out = {"measured_over_model": {
        "max_lift": {**spread(usual, (2.5, 97.5), "runs"), "left_out_pct": left_out(usual)},
        "max_lift_high_camber": {k: spread([x for x in curved if is_low(x) == low], (0, 100), "runs") for k, low in sides},
        "friction_drag": {k: spread([x for x in drag if is_low(x) == low], (5, 95), "points") for k, low in sides}}}
    (ROOT / "docs/validation.json").write_text(json.dumps(out, indent=1) + "\n")

    def own(name, low):
        r = [x[2] for x in lift if x[0] == name and is_low(x) == low]
        return tuple(round(float(x), 3) for x in (min(r), np.mean(r), max(r))) if r else (None,) * 3

    table = {n: (own(n, True), own(n, False), round(max(x[1] for x in lift if x[0] == n))) for n in names if any(x[0] == n for x in lift)}

    def percent(r):
        return round((np.mean(r) - 1) * 100) if r else None

    drags = {n: tuple(percent([x[2] for x in drag if x[0] == n and is_low(x) == low]) for _, low in sides) for n in sorted(n for _, n in DRAG.values())}
    (ROOT / "aeronot/tunnel.py").write_text("\n".join([
        '"""Wind tunnel tests compared with the airfoil model. Written by scripts/measure_ranges.py, so do not edit it by hand.', "",
        "The measurements were produced under the UIUC Low-Speed Airfoil Test program, https://m-selig.ae.illinois.edu/pd.html.",
        'They are not copied here: these are only our comparisons with them."""', "",
        "# Maximum lift, measured / model: (lowest, average, highest) below Re 125,000, the same above it, and the fastest test's Reynolds number.",
        "LIFT = {", *[f'    "{n}": {v},' for n, v in table.items()], "}", "",
        "# Friction drag in cruise, % more than the model, below and above Re 125,000.",
        "DRAG = {", *[f'    "{n}": {v},' for n, v in drags.items()], "}", ""]))

    show = lambda x: "-" if x is None else f"{x:+d}%"
    as_pct = lambda r: show(None if r[1] is None else round((r[1] - 1) * 100))
    m = out["measured_over_model"]
    a, c = m["max_lift"], m["max_lift_high_camber"]
    text = [
        "# How accurate is the airfoil model?", "",
        "Real wind tunnel results compared with the model, at the speeds and sizes small aircraft fly. "
        "Made by `scripts/measure_ranges.py`.", "",
        "Source: UIUC Low-Speed Airfoil Tests, volumes 1 to 6 (M. S. Selig and colleagues, University of Illinois), "
        "https://m-selig.ae.illinois.edu/pd.html. The measurements were produced under the UIUC Low-Speed Airfoil Test "
        "program and are not copied here; only our comparison is.", "",
        "**Which tests are used.** For lift: every airfoil in those volumes that Aeronaut also knows, tested bare, at Re 79,000 or more, "
        "in runs that went far enough to stall. Where the tested shape was published (volumes 1 to 3) it was compared with ours, and one airfoil (GM15) was left out because they differ. "
        "For drag: nine airfoils, chosen before any error was worked out.", "",
        "## Measured ranges", "", "Measured value divided by model value:", "",
        "| | Low | Middle | High | Based on |", "|---|---|---|---|---|",
        f"| Maximum lift, camber up to 6% of the chord | {a['low']:.2f} | {a['middle']:.2f} | {a['high']:.2f} | {a['runs']} runs, {a['airfoils']} airfoils |"]
    for side, words in (("below", f"Re below {rules.RE_LOW:,.0f}"), ("above", f"Re above {rules.RE_LOW:,.0f}")):
        text.append(f"| Maximum lift, more camber, {words} | {c[side]['low']:.2f} | {c[side]['middle']:.2f} | {c[side]['high']:.2f} | {c[side]['runs']} runs, {c[side]['airfoils']} airfoils |")
    for side, words in (("below", f"Re below {rules.RE_LOW:,.0f}"), ("above", f"Re above {rules.RE_LOW:,.0f}")):
        g = m["friction_drag"][side]
        text.append(f"| Friction drag, {words} | {g['low']:.2f} | {g['middle']:.2f} | {g['high']:.2f} | {g['points']} points, {g['airfoils']} airfoils |")
    text += [
        "", "The first row is the middle 95% of runs, the next two the worst and best run, and drag the middle 90% of points at lift levels typical of cruise. "
        "`aeronot/rules.py` rounds these.", "",
        f"**Does it hold for an airfoil that was not used?** We left each airfoil out in turn and set the range from the others: {a['left_out_pct']}% of its runs fell inside.", "",
        f"An airfoil in the table below uses its own result, {100 * rules.AIRFOIL_REPEAT:.0f}% either way or its own spread if that is wider. "
        "When UIUC tested the same airfoil again, with another model or in another year, 54 of 57 results were within that. "
        f"Between Re {rules.RE_LOW:,.0f} and {rules.RE_HIGH:,.0f} Aeronaut blends from one column to the other. Past the fastest test it goes back to the general range.", "",
        "## What this does not cover", "",
        "- **Rough or badly built wings.** These are smooth, accurate wing sections. In the same volumes, 80 runs with a rough strip near the front edge had 3% less lift "
        "than the bare wing in the middle case, and 20% less in the worst one. Film coverings, balsa sheet and open bays made little difference.",
        "- Whole wings. Those are in [WHOLE_AIRCRAFT.md](WHOLE_AIRCRAFT.md).",
        "- High-lift airfoils are only four, and drag only nine. An unusual airfoil can fall outside the range.", "",
        "## Each airfoil", "",
        "**How to read it:** +10% means the real airfoil had 10% more than the model said. For lift, a minus sign is the dangerous direction. For drag, a plus sign is.", "",
        f"| Airfoil | Max lift, below Re {rules.RE_LOW:,.0f} | Max lift, above | Fastest lift test, Re | Friction drag, below | Friction drag, above |",
        "|---|---|---|---|---|---|"]
    blank = ((None,) * 3, (None,) * 3, None)
    for n in names:
        low, high, top = table.get(n, blank)
        d = drags.get(n, (None, None))
        text.append(f"| {n} | {as_pct(low)} | {as_pct(high)} | {f'{round(top, -3):,}' if top else '-'} | {show(d[0])} | {show(d[1])} |")
    (ROOT / "docs/VALIDATION.md").write_text("\n".join(text) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
