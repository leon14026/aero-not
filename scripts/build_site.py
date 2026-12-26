"""Build the web page into dist/. Usage: python scripts/build_site.py

Everything the page needs is copied into dist/, so the live site depends on no
other server. The first run downloads Pyodide (about 340 MB) into .cache/ and
keeps the few packages the engine uses.
"""
import hashlib
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST, CACHE = ROOT / "dist", ROOT / ".cache"
PYODIDE = "314.0.8"
PYODIDE_SHA256 = "ce4ac9b450c22b1cee278ddda7c12ee5b83acb1f967d0675fff189be6739e574"
URL = f"https://github.com/pyodide/pyodide/releases/download/{PYODIDE}/pyodide-{PYODIDE}.tar.bz2"
RECIPES = "314-20260911"  # the pyodide-recipes release this Pyodide was built with, from its Makefile.envs
CORE = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"]
PACKAGES = ["numpy", "scipy", "casadi", "sortedcontainers"]  # what the engine really imports


def runtime():
    """The Pyodide files we ship, unpacked once and cached."""
    out = CACHE / f"pyodide-{PYODIDE}"
    if (out / "complete").exists():
        return out
    CACHE.mkdir(exist_ok=True)
    archive = CACHE / f"pyodide-{PYODIDE}.tar.bz2"
    if not archive.exists():
        print("Downloading Pyodide...")
        part = archive.with_suffix(".part")
        with urllib.request.urlopen(URL) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
        part.rename(archive)
    with open(archive, "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != PYODIDE_SHA256:
            sys.exit(f"{archive.name} does not match its expected checksum. Delete it and try again.")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    with tarfile.open(archive, "r|bz2") as t:  # one pass: jumping around in a bz2 file is slow
        for m in t:
            name = pathlib.PurePosixPath(m.name).name
            if m.isfile() and (name in CORE or name.endswith(".whl")):
                with t.extractfile(m) as src, open(out / name, "wb") as dst:
                    shutil.copyfileobj(src, dst)
    lock = json.loads((out / "pyodide-lock.json").read_text())["packages"]
    wanted, queue = set(CORE), list(PACKAGES)
    while queue:
        package = lock[queue.pop()]
        if package["file_name"] not in wanted:
            wanted.add(package["file_name"])
            queue += package["depends"]
    for f in out.iterdir():
        if f.name not in wanted:
            f.unlink()
    missing = wanted - {f.name for f in out.iterdir()}
    if missing:
        sys.exit(f"Missing from the Pyodide archive: {', '.join(sorted(missing))}")
    archive.unlink()
    (out / "complete").touch()
    return out


def licence_paths(names):
    """A package's own licence, and the paths of the licences of the code inside it."""
    texts = [n for n in names if re.search(r"(licen[cs]e|copying|notice)[^/]*$", n, re.I) and not n.endswith((".py", ".pyi"))]
    own = [n for n in texts if re.fullmatch(r"[^/]+\.dist-info/(licenses/)?[^/]+", n)]
    return own[0] if own else None, [n for n in texts if n not in own[:1]]


def licences():
    """Put the licence of everything the site serves in dist/licences, and list it on licences.html.

    The texts of the packages come out of the packages themselves, so they always match. The texts
    in web/licences belong to one version of Pyodide: the build stops if that version changes.
    """
    out = DIST / "licences"
    shutil.copy(ROOT / "LICENSE", out / "Aeronaut.txt")
    python = json.loads((DIST / "pyodide" / "pyodide-lock.json").read_text())["info"]["python"]
    rows, casadi = [], None
    for wheel in sorted([*(DIST / "pyodide").glob("*.whl"), *(DIST / "wheels").glob("*.whl")], key=lambda p: p.name.lower()):
        name, version = wheel.name.split("-")[:2]
        links = []
        with zipfile.ZipFile(wheel) as z:
            own, texts = licence_paths(z.namelist())
            if not own:
                sys.exit(f"{wheel.name} has no licence text of its own. Add one to web/licences and list it on web/licences.html.")
            seen = set()  # a package can hold the same text twice
            for path in [own, *texts]:
                text = z.read(path)
                if text in seen:
                    continue
                seen.add(text)
                inner = re.sub(rf"^[^/]+\.dist-info/(licenses/)?|^{re.escape(name)}/(include/licenses/)?", "", path)
                inner = re.sub(rf"^{re.escape(name)}/", "", inner)
                file = "LICENSE" if path == own else re.sub(r"[^A-Za-z0-9.]+", "-", inner).strip("-").removesuffix(".txt")
                file = f"{name}-{file}.txt"
                if (out / file).exists():
                    sys.exit(f"Two licence texts would both be saved as {file}.")
                (out / file).write_bytes(text)
                links.append(f'<a href="licences/{file}">{"licence" if path == own else html.escape(inner)}</a>')
        parts = f" Parts by others: {', '.join(links[1:])}." if links[1:] else ""
        rows.append(f"<li>{html.escape(name)} {html.escape(version)}: {links[0]}.{parts}</li>")
        if name == "casadi":
            casadi = version, wheel.name
    if b"GNU LESSER GENERAL PUBLIC LICENSE" not in (out / "casadi-LICENSE.txt").read_bytes():
        sys.exit("CasADi's licence is no longer the LGPL. Update web/licences.html.")
    page = (DIST / "licences.html").read_text()
    for key, value in {"PACKAGES": "\n".join(rows), "PYODIDE": PYODIDE, "PYTHON": python, "RECIPES": RECIPES,
                       "CASADI_FILE": casadi[1], "CASADI": casadi[0]}.items():
        page = page.replace(f"%{key}%", value)
    (DIST / "licences.html").write_text(page)
    linked = set(re.findall(r'href="licences/([^"]+)"', page))
    there = {p.name for p in out.iterdir()}
    if linked != there:
        sys.exit("licences.html and the licence texts do not match. "
                 f"Missing: {sorted(linked - there)}. Not listed: {sorted(there - linked)}.")


sys.path.insert(0, str(ROOT))
from aeronot import referee, spec  # noqa: E402


def main():
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(ROOT / "web", DIST)
    shutil.copytree(runtime(), DIST / "pyodide", ignore=shutil.ignore_patterns("complete"))
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--require-hashes",
                    "--only-binary=:all:", "-r", ROOT / "requirements-web.txt", "-d", DIST / "wheels"], check=True)
    licences()
    (DIST / "engine").mkdir()
    for f in sorted((ROOT / "aeronot").glob("*.py")):
        shutil.copy(f, DIST / "engine")
    shutil.copytree(ROOT / "examples", DIST / "examples")
    big = hashlib.sha256()  # changes only when Python or the solver does, so browsers can keep their copy
    for p in sorted([*(DIST / "pyodide").iterdir(), *(DIST / "wheels").iterdir()]):
        big.update(p.name.encode() + p.read_bytes())
    (DIST / "manifest.json").write_text(json.dumps({
        "big": big.hexdigest()[:16],
        "packages": PACKAGES,
        "wheels": sorted(p.name for p in (DIST / "wheels").iterdir()),
        "engine": sorted(p.name for p in (DIST / "engine").iterdir()),
        "examples": [{"file": p.name, "name": json.loads(p.read_text())["name"],
                      "label": referee.check(spec.load(p))["words"]}
                     for p in sorted((ROOT / "examples").glob("*.json"))]}, indent=1))
    size = sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file())
    print(f"Built dist/ ({size / 1e6:.0f} MB). Try it: python -m http.server -d dist 8000")


if __name__ == "__main__":
    main()
