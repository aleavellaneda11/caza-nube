# Una máquina de GitHub: busca su parte de frases.txt en la Biblioteca de Meta, junta las ofertas de producto,
# les hace el fal a las que más se repiten y guarda el resultado ENCRIPTADO (solo se abre con la llave privada de la Mac mini).
# Uso: python3 nube_job.py <parte> <de_cuantas> <horas>
import json, os, random, re, secrets, subprocess, sys, time
from comun import snap, dominio, es_producto, es_whatsapp, oferta, tipo, idioma
parte, total, horas = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
FIN = time.time() + horas * 3600
FAL_DESDE = FIN - 0.35 * horas * 3600          # el último 35 % del tiempo es para el fal
def limpio(q): return re.sub(r'\W+', '_', q, flags=re.ASCII)
def scrape(modo, q, **env):
    try:
        r = subprocess.run(['node', 'scrape.mjs', modo, q], env=dict(os.environ, **env), capture_output=True, text=True, timeout=1200)
        return (r.stdout.strip().splitlines() or [r.stderr.strip()[-150:] or '?'])[-1]
    except subprocess.TimeoutExpired: return 'timeout'
def ads_de(f):
    try: d = json.load(open(f)); return d.get('ads') or [], d.get('total')
    except Exception: return [], None

frases = [f for f in open('frases.txt', encoding='utf-8').read().splitlines() if f.strip()]
random.Random(time.strftime('%Y%m%d%H')).shuffle(frases)     # cada corrida, otro orden
mias = frases[parte::total]
res = {'parte': parte, 'inicio': time.strftime('%Y-%m-%d %H:%M'), 'busquedas': 0, 'frenos': 0, 'buscadas': [], 'dominios': {}}
BASE = f"resultados/{time.strftime('%Y%m%d_%H%M')}_p{parte}"

def guardar_res():
    # encriptar: llave AES al azar (Python, no depende de la versión de openssl), encriptada con la pública
    os.makedirs('resultados', exist_ok=True)
    open('res.json', 'w').write(json.dumps(res, ensure_ascii=False))
    open('k.txt', 'w').write(secrets.token_hex(32))
    try:
        subprocess.run(['openssl', 'enc', '-aes-256-cbc', '-pbkdf2', '-salt', '-in', 'res.json', '-out', BASE + '.enc', '-pass', 'file:k.txt'], check=True)
        subprocess.run(['openssl', 'pkeyutl', '-encrypt', '-pubin', '-inkey', 'publica.pem', '-in', 'k.txt', '-out', BASE + '.key'], check=True)
    finally:
        os.remove('res.json'); os.remove('k.txt')

def cazar():
  for q in mias:
      if time.time() > FAL_DESDE: break
      ult = scrape('buscar', q, MINUTOS='3', MAX='220')
      res['busquedas'] += 1; res['buscadas'].append(q)
      if ult.startswith(('VACIO', 'RATELIMIT')): res['frenos'] += 1
      print(time.strftime('%H:%M'), q, '→', ult[:100], flush=True)
      ads, _ = ads_de(f'meta/buscar_{limpio(q)}.json')
      vistos = {}
      for a in ads:
          s, link, body = snap(a); d = dominio(link)
          if not d or es_whatsapp(a, s, link) or not es_producto(s, link, body): continue
          i = vistos.setdefault(oferta(link), {'vistos': 0, 'landing': link.split('?')[0], 'pagina': a.get('page_name') or s.get('page_name') or '',
                                               'titulo': s.get('title') or '', 'tipo': tipo(s, link, body), 'idioma': idioma(body)})
          i['vistos'] += a.get('collation_count') or 1
      for o, i in vistos.items():
          g = res['dominios'].setdefault(o, {**i, 'vistos': 0, 'frases': []})
          g['vistos'] += i['vistos']; g['frases'].append(q)

  # fal a las que más se repiten
  cola = sorted([o for o, g in res['dominios'].items() if g['vistos'] >= 3 or len(g['frases']) >= 2], key=lambda o: -res['dominios'][o]['vistos'])
  for o in cola:
      if time.time() > FIN: break
      d = o.split('/')[0]
      ult = scrape('dominio', d, MINUTOS='1', MAX='30')
      ads, tot = ads_de(f'meta/dominio_{limpio(d)}.json')
      if not ads: continue
      propios = sum(1 for a in ads if dominio(snap(a)[1]) == d)
      res['dominios'][o]['fal_total'] = int((tot or len(ads)) * propios / len(ads))
      print(time.strftime('%H:%M'), 'fal', d, '→', res['dominios'][o]['fal_total'], flush=True)

try: cazar()
finally: guardar_res()
print(f"FIN parte {parte}: {res['busquedas']} búsquedas · {res['frenos']} frenos · {len(res['dominios'])} ofertas · {len([1 for g in res['dominios'].values() if g.get('fal_total', 0) >= 100])} con 100+", flush=True)
