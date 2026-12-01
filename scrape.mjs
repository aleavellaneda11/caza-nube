// Lee la Biblioteca de Anuncios de Meta con Chrome (gratis, sin login) y guarda todo en meta/<id>.json
// Uso: node scrape.mjs page <page_id>  |  node scrape.mjs buscar "murphy's law"  |  node scrape.mjs dominio thecuriousbooks.com (= el "fal")
import puppeteer from 'puppeteer';
import fs from 'fs';
import { conexiones } from './extraer.mjs';
// en la nube: CUPO=ruta/al/cupo.mjs y CHROME=ruta/al/chrome
const { turno, liberar } = await import(process.env.CUPO || '/Users/aleavellaneda/meta-cupo/cupo.mjs');
const [modo, valor] = process.argv.slice(2);
const base = `https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=${process.env.COUNTRY || "ALL"}&is_targeted_country=false&media_type=all${process.env.IMPRESIONES ? '&sort_data[mode]=total_impressions&sort_data[direction]=desc' : ''}`;
const url = modo === 'page'
  ? `${base}&search_type=page&view_all_page_id=${valor}`
  : `${base}&search_type=${process.env.EXACTA ? "keyword_exact_phrase" : "keyword_unordered"}&q=${encodeURIComponent(valor)}`;
// semáforo de la IP: uno por vez entre Pesca, Espía y Primos, con pausas y espera si Meta frenó
const quien = `${process.cwd().split('/').pop()} ${modo} ${valor}`;
await turno(quien);
let liberado = false;
const soltar = (frenado, det) => { if (!liberado) { liberado = true; liberar(quien, frenado, det); } };
process.on('exit', () => soltar(false, 'salida'));
// NST=1 → abre el navegador por Nstbrowser (huella distinta; la IP solo cambia si el perfil tiene proxy). Key en ~/meta-cupo/.env (NST_KEY=…)
const nst = async () => {
  const key = (fs.readFileSync(`${process.env.HOME}/meta-cupo/.env`, 'utf8').match(/NST_KEY=(\S+)/) || [])[1];
  const cfg = { headless: true, autoClose: true, fingerprint: { name: 'pesca', platform: 'macos', kernel: 'chromekernel', kernelMilestone: '130' }, args: { '--lang': 'en-US' }, ...(process.env.NST_PROXY !== '1' ? {} : { builtinProxy: { type: 'residential', country: process.env.NST_COUNTRY || 'US', protocol: 'http', sessionDuration: 1 } }) };
  // Perfil fijo (NST_PERFIL en ~/meta-cupo/.env): guarda el caché entre scrapes → el código de Facebook no se vuelve a bajar por el proxy.
  const perfil = process.env.NST_PERFIL || (fs.readFileSync(`${process.env.HOME}/meta-cupo/.env`, 'utf8').match(/NST_PERFIL=(\S+)/) || [])[1];
  const pcfg = { headless: true, autoClose: true, clearCacheOnClose: false, skipProxyChecking: true, args: cfg.args, ...(cfg.builtinProxy ? { builtinProxy: cfg.builtinProxy } : {}) };
  const r = await (await fetch(perfil ? `http://localhost:8848/api/v2/connect/${perfil}?config=${encodeURIComponent(JSON.stringify(pcfg))}` : `http://localhost:8848/api/v2/connect?config=${encodeURIComponent(JSON.stringify(cfg))}`, { headers: { 'x-api-key': key } })).json();
  if (!r.data?.webSocketDebuggerUrl) throw new Error('Nstbrowser: ' + JSON.stringify(r).slice(0, 200));
  return puppeteer.connect({ browserWSEndpoint: r.data.webSocketDebuggerUrl, defaultViewport: null });
};
const browser = process.env.NST === '1' ? await nst() : await puppeteer.launch({
  executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: 'new', userDataDir: process.env.PERFIL || './perfil-chrome',
  args: ['--window-size=1400,2000', '--lang=en-US', ...(process.env.CHROME ? ['--no-sandbox'] : [])],
});
const page = await browser.newPage();
await page.setViewport({ width: 1400, height: 2000 });
// NST_MEDIR=1 → cuenta los MB que bajan por tipo (para saber cuánto gasta el proxy)
const medida = {};
if (process.env.NST_MEDIR === '1') { const cdp = await page.createCDPSession(); await cdp.send('Network.enable'); const tipo = {}; cdp.on('Network.responseReceived', e => { tipo[e.requestId] = e.type; }); cdp.on('Network.loadingFinished', e => { const t = tipo[e.requestId] || 'otro'; medida[t] = (medida[t] || 0) + e.encodedDataLength; }); }
const verMedida = () => { if (process.env.NST_MEDIR !== '1') return; const tot = Object.values(medida).reduce((a, b) => a + b, 0); fs.appendFileSync(`${process.env.HOME}/.meta-cupo/medida.txt`, `${new Date().toLocaleString('es-AR', { hour12: false })}\t${quien}\t${(tot / 1048576).toFixed(2)}\n`); console.log('\nMEDIDA total ' + (tot / 1048576).toFixed(2) + ' MB · ' + Object.entries(medida).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + ' ' + (v / 1048576).toFixed(2)).join(' · ')); };
// Con proxy (se paga por GB) no bajamos fotos/videos/fuentes: los datos vienen en el JSON de graphql.
if (process.env.NST === '1') { await page.setRequestInterception(true); page.on('request', q => { const h = new URL(q.url()).hostname; ['image', 'media', 'font'].includes(q.resourceType()) || (h.endsWith('fbcdn.net') && !h.startsWith('static.')) ? q.abort() : q.continue(); }); }   // los videos bajan como fetch desde video-*.fbcdn.net
const ads = new Map(); let total = null;
const meter = (txt) => {
  for (const c of conexiones(txt)) {
    if (c.count != null) total = c.count;
    for (const e of c.edges || []) for (const r of e.node.collated_results || []) ads.set(r.ad_archive_id, r);
  }
};
let frenado = false;
page.on('response', async (res) => {
  if (!res.url().includes('/api/graphql')) return;
  try { const t = await res.text(); if (t.includes('Rate limit exceeded')) frenado = true; meter(t); } catch {}
});
try { await page.goto(url, { waitUntil: 'networkidle2', timeout: 90000 }); } catch (e) { await browser.close(); soltar(true, 'no cargó'); console.log(`VACIO ${modo} ${valor}`); process.exit(2); }
meter(await page.content().catch(async () => { await new Promise(r => setTimeout(r, 4000)); return page.content().catch(() => ""); }));   // a veces Meta re-navega al cargar
const MAX = Number(process.env.MAX || (modo === 'buscar' ? 300 : 1e9));
const fin = Date.now() + Number(process.env.MINUTOS || 15) * 60000;
let quietos = 0, antes = 0;
while (quietos < 6 && ads.size < MAX && Date.now() < fin && !(frenado && quietos >= 2)) {
  await page.evaluate(() => window.scrollBy(0, document.body?.scrollHeight || 2000)).catch(() => {});
  await new Promise(r => setTimeout(r, Number(process.env.SCROLL_MS || 4000) * (0.8 + Math.random() * 0.5)));
  if (ads.size === antes) quietos++; else { quietos = 0; antes = ads.size; process.stdout.write(`\r${ads.size} grupos (total ${total})   `); }
}
verMedida();
await browser.close();
// vacío = Meta frenó la IP (o no hay nada): no pisar el archivo bueno
if (!ads.size) { soltar(true, 'vacío'); console.log(`VACIO ${modo} ${valor}`); process.exit(2); }
if (frenado && ads.size < (total || 0) && ads.size < MAX) console.error('RATELIMIT');
soltar(frenado && ads.size < (total || 0) && ads.size < MAX, `${ads.size} grupos de ${total}`);
fs.mkdirSync('meta', { recursive: true });
const nombre = process.env.NOMBRE ? process.env.NOMBRE : modo === 'page' ? valor : modo + (process.env.COUNTRY ? '_' + process.env.COUNTRY : '') + '_' + valor.replace(/\W+/g, '_');
const parcial = frenado && ads.size < (total || 0);
// si Meta frenó la paginación, no pisar lo bueno que ya teníamos: mezclar con el archivo anterior
if (parcial && fs.existsSync(`meta/${nombre}.json`)) {
  try { const viejo = JSON.parse(fs.readFileSync(`meta/${nombre}.json`)); for (const a of viejo.ads || []) if (!ads.has(a.ad_archive_id)) ads.set(a.ad_archive_id, a); } catch {}
}
fs.writeFileSync(`meta/${nombre}.json`, JSON.stringify({ fecha: new Date().toISOString(), url, total, parcial, ads: [...ads.values()] }));
console.log(`\n${frenado && ads.size < (total || 0) ? 'RATELIMIT ' : ''}${nombre}: ${ads.size} grupos · ${[...ads.values()].reduce((s, a) => s + (a.collation_count || 1), 0)} anuncios · Meta dice ${total}`);
process.exit(0);
