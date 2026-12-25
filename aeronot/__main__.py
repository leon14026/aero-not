"""Command line: python -m aeronot check|stress design.json [--json]"""
import argparse
import json
import sys

from .spec import SpecError, load


def main(argv=None):
    p = argparse.ArgumentParser(prog="aeronot", description="Design referee for small fixed-wing aircraft.")
    p.add_argument("command", choices=["check", "stress"])
    p.add_argument("design", help="path to a design .json file")
    p.add_argument("--json", action="store_true", help="print full results as JSON")
    a = p.parse_args(argv)
    try:
        d = load(a.design)
        from . import referee, report  # slow import, so bad files fail fast
        if a.command == "check":
            r = referee.check(d)
            print(json.dumps(r, indent=2) if a.json else report.render(r))
        else:
            rows = referee.stress(d)
            print(json.dumps([{"scenario": t, **r} for t, r in rows], indent=2) if a.json
                  else report.render_stress(d["name"], rows))
    except FileNotFoundError:
        print(f"No design file at {a.design}")
        return 2
    except SpecError as e:
        print("NOT CHECKED: the design file needs work.\n")
        for x in e.problems:
            print(f"- Fix: {x}")
        for x in e.questions:
            print(f"- Ask: {x}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
