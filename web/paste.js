// Bringing in a design made in a chat: the request to send there, and finding the design in whatever comes back.
// It reads text only. The solver still checks every number, and asks for what is missing.

const attempt = (text) => { try { const x = JSON.parse(text); return x && typeof x === "object" && !Array.isArray(x) ? x : null; } catch { return null; } };
const looksRight = (x) => x && ["wing", "tail", "parts", "cruise_speed_ms", "wing.span_m"].some((k) => k in x);

/** Every { ... } in a text, longest first, skipping brackets inside quotes. */
function blocks(text) {
  const out = [], open = [];
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) { if (c === "\\") i++; else if (c === '"' || c === "\n") quoted = false; }
    else if (c === '"' && open.length) quoted = true;
    else if (c === "{") open.push(i);
    else if (c === "}" && open.length) out.push(text.slice(open.pop(), i + 1));
  }
  return out.sort((a, b) => b.length - a.length);
}

/** The design in a pasted text: a chat's answer, a design file or a copied link. Null if there is none. */
export function findDesign(text, decode) {
  const link = /#design=([\w-]+)/.exec(text);
  if (link) { try { const x = attempt(decode(link[1])); if (x) return x; } catch { /* a damaged link */ } }
  const straight = text.replace(/[\u201c\u201d\u201e]/g, '"').replace(/\u00a0/g, " "); // phones like to curl quotes
  for (const source of [text, straight]) {
    for (const block of blocks(source)) {
      // Notes after // and a comma too many are common in a chat's JSON.
      const found = [attempt(block), attempt(block.replace(/(^|[\s,])\/\/[^\n"]*$/gm, "$1").replace(/,(\s*[}\]])/g, "$1"))].find(looksRight);
      if (found) return found;
    }
  }
  return null;
}
