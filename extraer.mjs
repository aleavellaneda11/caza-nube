// Saca cada objeto "search_results_connection" de un texto (HTML o respuesta graphql)
export function conexiones(txt) {
  const out = []; const key = '"search_results_connection":';
  let i = txt.indexOf(key);
  while (i >= 0) {
    let s = i + key.length, d = 0, inStr = false, esc = false, j = s;
    for (; j < txt.length; j++) {
      const c = txt[j];
      if (inStr) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '"') inStr = false; continue; }
      if (c === '"') inStr = true; else if (c === '{') d++; else if (c === '}') { d--; if (d === 0) break; }
    }
    try { out.push(JSON.parse(txt.slice(s, j + 1))); } catch (e) {}
    i = txt.indexOf(key, j);
  }
  return out;
}
