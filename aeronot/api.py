"""The one door the web page uses. Text in, JSON text out, same engine as the command line."""
import json

from . import airflow, analysis, flight, physics, referee, report, spec


def handle(kind, text):
    try:
        if kind == "outline":
            names = json.loads(text)
            return json.dumps({"ok": True, "outlines": {n: outline(n) for n in names}})
        if kind == "air":
            asked = json.loads(text)
            d = spec.parse(asked["design"])
            n = physics.analyse(d)
            where = asked.get("where") if asked.get("where") in airflow.STATIONS else "halfway out"
            air = None if referee.envelope(d, n) else airflow.pictures(d, n, where)
            return json.dumps({"ok": True, "air": air})
        d = spec.parse(json.loads(text))
        if kind == "fly":
            r = referee.check(d)
            if r["outside_model"]:
                return json.dumps({"ok": False, "questions": [], "problems": [
                    f"The solver cannot fly it: the design is outside what the model covers. Aeronaut says: {r['words']}. The checker shows why."]})
            return json.dumps({"ok": True, "model": flight.model(d, physics.analyse(d)), "words": r["words"], "verdict": r["verdict"],
                               "feel": flight.feel(r)})
        if kind == "analyze":
            r, n = referee.check(d), physics.analyse(d)
            if r["outside_model"] or n["cl_cruise"] >= n["cl_max"]:
                why = r["outside_model"] or ["It is already past its stall at the cruise speed. Fly faster, or give it more wing or less weight."]
                return json.dumps({"ok": False, "questions": [], "problems": why})
            return json.dumps({"ok": True, "words": r["words"], "verdict": r["verdict"], "analysis": referee.rounded(analysis.study(d, n))})
        if kind == "check":
            r = referee.check(d)
            loads = None if r["outside_model"] else physics.loads(d, physics.analyse(d))
            return json.dumps({"ok": True, "result": r, "report": report.render(r), "loads": referee.rounded(loads)})
        if kind == "stress":
            rows = referee.stress(d)
            return json.dumps({"ok": True, "report": report.render_stress(d["name"], rows),
                               "rows": [{"scenario": t, "verdict": r["verdict"], "certain": r["certain"], "words": r["words"], "outside_model": r["outside_model"],
                                         "checks": r["checks"]} for t, r in rows]})
    except json.JSONDecodeError as e:
        return json.dumps({"ok": False, "problems": [f"Not valid JSON: line {e.lineno}, {e.msg}."], "questions": []})
    except spec.SpecError as e:
        return json.dumps({"ok": False, "problems": e.problems, "questions": e.questions})
    raise ValueError(f"Unknown request: {kind}")


def outline(name):
    """Airfoil shape for drawing, as [x, y] points on a chord of 1. None if the name is unknown."""
    try:
        points = physics.airfoil(str(name).strip().lower()).coordinates
    except spec.SpecError:
        return None
    step = max(1, len(points) // 60)
    return [[round(float(x), 4), round(float(y), 4)] for x, y in points[::step]]
