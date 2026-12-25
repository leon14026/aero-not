// Runs the Python engine off the main thread, so the page never freezes.
import { loadPyodide } from "./pyodide/pyodide.mjs";

const say = (percent, text) => postMessage({ kind: "progress", percent, text });
const get = async (url) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`Could not load ${url} (${r.status})`);
  return r;
};

// The big files (Python and the solver) hardly ever change, but GitHub Pages only lets a browser keep them for ten minutes,
// and every new version of the site makes them look new. So keep our own copy, named after what is in them.
async function keepBigFiles(base, name) {
  let box = null;
  try {
    for (const old of await caches.keys()) if (old.startsWith("aeronaut-") && old !== name) await caches.delete(old);
    box = await caches.open(name);
  } catch { /* private window or storage switched off: download as usual */ }
  const plain = self.fetch.bind(self);
  let told = box ? (await box.keys().catch(() => [])).length > 0 : false; // say so only when it is the whole download
  self.fetch = async (what, how) => {
    const url = new URL(what instanceof Request ? what.url : what, base).href;
    if (!url.startsWith(base + "pyodide/") && !url.startsWith(base + "wheels/")) return plain(what, how);
    const kept = box && await box.match(url).catch(() => null);
    if (kept) return kept;
    if (!told) { told = true; postMessage({ kind: "downloading" }); }
    const r = await plain(what, how);
    if (box && r.status === 200) box.put(url, r.clone()).catch(() => { /* no room: try again next time */ });
    return r;
  };
}

const ready = (async () => {
  const base = new URL(".", import.meta.url).href;
  const manifest = await (await get("manifest.json")).json();
  await keepBigFiles(base, "aeronaut-" + manifest.big);
  say(10, "Loading Python");
  const py = await loadPyodide({ indexURL: base + "pyodide/" });
  say(35, "Loading the maths packages");
  await py.loadPackage(manifest.packages, { messageCallback() {} });
  say(65, "Loading the aerodynamics");
  const site = py.runPython("import site; site.getsitepackages()[0]");
  const wheels = await Promise.all(manifest.wheels.map(async (n) => (await get("wheels/" + n)).arrayBuffer()));
  for (const w of wheels) py.unpackArchive(new Uint8Array(w), "whl", { extractDir: site });
  py.FS.mkdirTree(site + "/aeronot");
  await Promise.all(manifest.engine.map(async (n) =>
    py.FS.writeFile(`${site}/aeronot/${n}`, await (await get("engine/" + n)).text())));
  say(80, "Starting the solver");
  return py.runPython("import importlib; importlib.invalidate_caches()\nfrom aeronot.api import handle\nhandle");
})();

ready.then(() => postMessage({ kind: "ready" }), (e) => postMessage({ kind: "broken", text: String(e.message || e) }));

onmessage = async ({ data }) => {
  try {
    const handle = await ready;
    postMessage({ kind: "answer", id: data.id, answer: JSON.parse(handle(data.kind, data.text)) });
  } catch (e) {
    postMessage({ kind: "answer", id: data.id, crash: String(e.message || e).trim().split("\n").pop() });
  }
};
