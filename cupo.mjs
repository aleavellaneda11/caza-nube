// Semáforo ÚNICO para todo lo que le pega a la Biblioteca de Meta desde esta IP (Pesca, Espía, Primos, cazar, detalles).
// - De a uno: candado en ~/.meta-cupo/lock (si un proceso murió, el candado vence a los 40 min).
// - Pausa mínima entre scrapes (PAUSA_S, con algo de azar) y tope por hora (TOPE_HORA).
// - Si Meta frena ("Rate limit exceeded" o vacío), TODOS esperan: 15 → 30 → 60 min (backoff), y se resetea al primer scrape sano.
// - Cada scrape queda anotado en ~/.meta-cupo/log.txt para calibrar los números con datos reales.
import fs from 'fs';
import os from 'os';
const DIR = `${os.homedir()}/.meta-cupo`;
fs.mkdirSync(DIR, { recursive: true });
const LOCK = `${DIR}/lock`, EST = `${DIR}/estado.json`, LOG = `${DIR}/log.txt`;
const PAUSA_S = Number(process.env.PAUSA_S || 60);
const TOPE_HORA = Number(process.env.TOPE_HORA || 30);
const BACKOFF_MIN = process.env.BACKOFF_CORTO === '1' || process.env.NST_PROXY === '1' ? [1, 2, 5] : [15, 30, 60];   // con proxy cada scrape sale por otra IP: no hace falta esperar tanto
const dormir = ms => new Promise(r => setTimeout(r, ms));
const leer = () => { try { return JSON.parse(fs.readFileSync(EST)); } catch { return { ultimo: 0, frenado_hasta: 0, frenos: 0, hechos: [] }; } };
const anotar = t => fs.appendFileSync(LOG, `${new Date().toLocaleString('es-AR', { hour12: false })} · ${t}\n`);

export async function turno(quien) {
  // 1) candado: uno por vez en toda la Mac
  for (;;) {
    try { fs.mkdirSync(LOCK); break; } catch {}
    try { if (Date.now() - fs.statSync(LOCK).mtimeMs > 40 * 60000) fs.rmdirSync(LOCK); } catch {}
    await dormir(5000);
  }
  // 2) respetar pausa, freno y tope por hora
  for (;;) {
    const e = leer(), ahora = Date.now();
    const hora = (e.hechos || []).filter(t => ahora - t < 3600000);
    const espera = Math.max(
      e.ultimo + PAUSA_S * 1000 * (0.8 + Math.random() * 0.4) - ahora,
      e.frenado_hasta - ahora,
      hora.length >= TOPE_HORA ? hora[0] + 3600000 - ahora : 0, 0);
    if (espera <= 0) break;
    if (espera > 120000) anotar(`${quien}: espero ${Math.round(espera / 60000)} min`);
    fs.utimesSync(LOCK, new Date(), new Date());   // que el candado no venza mientras espero
    await dormir(Math.min(espera, 60000));
  }
}

// frenado = Meta cortó (RATELIMIT o vacío). Devuelve nada; el próximo turno() ya sabe cuánto esperar.
export function liberar(quien, frenado, detalle = '') {
  const e = leer(), ahora = Date.now();
  e.ultimo = ahora;
  e.hechos = [...(e.hechos || []).filter(t => ahora - t < 3600000), ahora];
  if (frenado) {
    const min = BACKOFF_MIN[Math.min(e.frenos || 0, BACKOFF_MIN.length - 1)];
    e.frenos = (e.frenos || 0) + 1; e.frenado_hasta = ahora + min * 60000;
    anotar(`${quien}: FRENADO ${detalle} → todos esperan ${min} min`);
  } else { e.frenos = 0; anotar(`${quien}: ok ${detalle}`); }
  fs.writeFileSync(EST, JSON.stringify(e));
  try { fs.rmdirSync(LOCK); } catch {}
}
