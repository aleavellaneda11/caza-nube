# Funciones compartidas: leer un anuncio de Meta, dominio, si es producto digital, idioma y destino
import re
from urllib.parse import urlparse

PROPIAS = set()
NO_DOM = ('amazon.', 'amzn.', 'mercadolibre', 'mercadolivre', 'ebay.', 'etsy.com', 'walmart.', 'temu.', 'aliexpress', 'shein.',
          'facebook.com', 'fb.me', 'fb.com', 'instagram.com', 'whatsapp.com', 'wa.me', 'm.me', 'messenger.com', 'apple.com', 'play.google',
          'youtube.com', 'youtu.be', 'tiktok.com', 'linktr.ee', 'bit.ly')
FUERTE = re.compile(r'\b(e-?books?|pdf|digital|downloads?|descarga|descargable|printables?|imprimibles?|courses?|curso|cursos|masterclass|workbooks?|'
                    r'templates?|plantillas?|instant access|instant download|acceso inmediato|acesso imediato|lifetime access|acceso de por vida|apostila|'
                    r'worksheets?|fichas|aulas|clases online|video lessons?|online program|programa online|app|webinar gratuito|mentoria|treinamento|'
                    r'hotmart|kiwify|audiobook|audiolibro|e-?guide|print at home)\b', re.I)
DEBIL = re.compile(r'\b(guides?|guía|guia|books?|libros?|livros?|journal|planners?|challenge|desaf[ií]o|protocolo|m[ée]todo|programs?|programa|'
                   r'training|patterns?|patrones|lessons?|cookbook|recetario|receitas|devotional|study|workbook)\b', re.I)
# físico que se puede pasar a digital (como Murphy = libro impreso, Criminal Perfecto = juego de cartas para parejas)
CONVERTIBLE = re.compile(r'\b(card games?|cards? for (couples|kids|families)|couples? (game|cards|deck)|conversation (cards|starters|game)|questions? (game|cards)|'
                         r'date night (game|box|cards|ideas)|deck|flash ?cards|activity (book|kit)|coloring book|puzzle book|story ?book|picture book|'
                         r'board game|scratch.?off|bucket list|journal|kit|box set|book (set|bundle)|\d+ books|encyclopedia|enciclopedia|'
                         r'juego de (cartas|parejas|mesa)|cartas para|jogo de (cartas|casal)|baralho|cuaderno|caderno|livro infantil|libro infantil)\b', re.I)
# físico que NO se convierte en digital (lo de siempre de e-commerce)
FISICO = re.compile(r'supplies last|\bsizes?\b|t-?shirt|hoodie|dress\b|leggings|jewel|necklace|bracelet|earrings|\btoys?\b|plush|collar|leash|harness|'
                    r'\bpads?\b|supplement|capsules|gummies|c[aá]psulas|serum|\bcream\b|crema|shampoo|skincare set|gadget|charger|mattress|pillow|'
                    r'blanket|tumbler|\bmug\b|candle|wall art|poster|furniture|sofa|lamp\b|shoes|sneakers|sandals|bra\b|underwear|vacuum|blender|'
                    r'air fryer\b(?! recipes)|massager|device|brace\b|insoles|socks|perfume|fragrance|wig\b|lashes|nails kit|knife|tool set', re.I)
# producto de Shopify que es físico y no se convierte (se mira el título y el tipo real del producto)
NO_CONVERTIBLE = re.compile(r'supplement|capsule|gumm|powder|\boil\b|serum|cream|\btea\b|drops|tincture|extract|vitamin|probiotic|collagen|amla|'
                            r'shilajit|patch|device|massager|brace|pillow|apparel|clothing|shirt|jewel|cosmetic|skincare|hair|beauty|pet supplies|toy', re.I)
FISICO_PISTA = re.compile(r'free shipping|envío gratis|envio gratis|frete gr[aá]tis|ships?\b|shipping|hardcover|paperback|printed|impreso|tapa dura|'
                          r'delivered to your door|in stock|order now|deck|cards|board game|box\b|kit\b', re.I)
RUIDO = re.compile(r'werewolf|\balpha\b|\bmate\b|romance novel|kindle unlimited|dentist|orthodont|lawyer|attorney|real estate|apartment|'
                   r'hiring|we.?re hiring|vacante|casino|\bbet\b|apuestas|crypto|forex signals|car dealer|insurance quote|webtoon|drama app|short drama|'
                   r'episodes? \d|chapter 1\b|novel app|reelshort|dramabox|storyreel|story ?reel|shortmax|goodshort|flextv|my drama', re.I)
PLATAFORMAS = [  # (patrón en link o html, nombre)
    (r'hotmart|pay\.hotmart|go\.hotmart', 'Hotmart'), (r'kiwify', 'Kiwify'), (r'eduzz|sun\.eduzz', 'Eduzz'), (r'monetizze', 'Monetizze'),
    (r'clickbank|hop\.clickbank|\.hop\.', 'ClickBank'), (r'digistore24', 'Digistore24'), (r'buygoods', 'BuyGoods'),
    (r'gumroad', 'Gumroad'), (r'stan\.store', 'Stan'), (r'payhip', 'Payhip'), (r'kajabi', 'Kajabi'), (r'teachable', 'Teachable'),
    (r'thinkific', 'Thinkific'), (r'systeme\.io', 'Systeme.io'), (r'lovable\.app', 'Lovable'), (r'impultienda', 'Impultienda'),
    (r'cartpanda', 'CartPanda'), (r'perfectpay', 'PerfectPay'), (r'braip', 'Braip'), (r'ticto', 'Ticto'), (r'lastlink', 'Lastlink'),
    (r'samcart', 'SamCart'), (r'thrivecart', 'ThriveCart'), (r'clickfunnels|myclickfunnels', 'ClickFunnels'), (r'gohighlevel|leadconnector', 'GoHighLevel'),
    (r'/products/|myshopify|cdn\.shopify', 'Shopify'), (r'woocommerce|wp-content', 'WordPress'),
]

def snap(a):
    s = a.get('snapshot') or {}
    cards = s.get('cards') or []
    link = s.get('link_url') or next((c.get('link_url') for c in cards if c.get('link_url')), '') or ''
    body = (s.get('body') or {}).get('text') or ''
    if '{{' in body or not body: body = next((c.get('body') for c in cards if c.get('body')), body) or ''
    return s, link, body

def dominio(link):
    d = urlparse(link or '').netloc.lower().removeprefix('www.').split(':')[0]
    return '' if not d or '.' not in d or any(x in d for x in NO_DOM) or d in PROPIAS else d

def texto(s, link, body): return ' '.join([body, s.get('title') or '', s.get('link_description') or '', link or ''])

# quiz-funnels que ya recorrimos hasta un paywall de suscripción (quiz.mjs): son app/plan digital aunque el anuncio no diga "ebook"
def _quizzes_ok():
    import glob as _g, json as _j, os as _o
    ok = set()
    for f in _g.glob(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), 'quizzes', '*.json')):
        try:
            q = _j.load(open(f))
            if q.get('fin') == 'paywall' and q.get('precios'): ok.add(q['dom'])
        except Exception: pass
    return ok
QUIZ_OK = _quizzes_ok()

def es_producto(s, link, body):
    # digital, o físico que se puede hacer digital (libro, juego de cartas, journal, kit). Nada de ropa, suplementos ni gadgets.
    txt = texto(s, link, body)
    if RUIDO.search(txt): return False
    if dominio(link) in QUIZ_OK: return True
    if FUERTE.search(txt) or plataforma(link) in ('Hotmart', 'Kiwify', 'Eduzz', 'Monetizze', 'ClickBank', 'Digistore24', 'Gumroad', 'Stan', 'Payhip', 'Kajabi', 'Teachable', 'Thinkific', 'Systeme.io'): return True
    if FISICO.search(txt): return False
    return bool(DEBIL.search(txt) or CONVERTIBLE.search(txt))
es_digital = es_producto

def tipo(s, link, body):
    txt = texto(s, link, body)
    if FUERTE.search(txt) and not FISICO_PISTA.search(txt): return 'Digital'
    return 'Físico → digital' if FISICO_PISTA.search(txt) or CONVERTIBLE.search(txt) else 'Digital'

def es_whatsapp(a, s, link):
    # anuncios que mandan a WhatsApp (click-to-WhatsApp o link a wa.me): afuera
    t = ' '.join([s.get('cta_type') or '', s.get('cta_text') or '', link or '', ' '.join(a.get('publisher_platform') or []) if False else ''])
    return bool(re.search(r'whatsapp|wa\.me|wa\.link', t, re.I))

def oferta(link):
    # la oferta = el producto en Shopify (/products/x) o el dominio entero (los links de tracking cambian en cada anuncio)
    u = urlparse(link or ''); d = u.netloc.lower().removeprefix('www.')
    m = re.search(r'/products/([^/?#]+)', u.path)
    return f'{d}/products/{m.group(1)}' if m else d

def plataforma(txt):
    for p, n in PLATAFORMAS:
        if re.search(p, txt or '', re.I): return n
    return ''

def idioma(t):
    t = ' ' + re.sub(r'[^\wáéíóúãõçñü ]', ' ', (t or '').lower()) + ' '
    c = {'Inglés': sum(t.count(w) for w in (' the ', ' your ', ' and ', ' you ', ' this ', ' with ')),
         'Español': sum(t.count(w) for w in (' tu ', ' que ', ' los ', ' para ', ' con ', ' una ', ' está ')),
         'Portugués': sum(t.count(w) for w in (' você ', ' seu ', ' não ', ' uma ', ' com ', ' sua ', ' está ')),
         'Francés': sum(t.count(w) for w in (' vous ', ' votre ', ' les ', ' est ', ' avec ', ' pour ')),
         'Alemán': sum(t.count(w) for w in (' und ', ' der ', ' die ', ' das ', ' ist ', ' mit ', ' sie ')),
         'Italiano': sum(t.count(w) for w in (' il ', ' della ', ' che ', ' per ', ' una ', ' sono ', ' tuo '))}
    k = max(c, key=c.get)
    return k if c[k] >= 2 else 'Otro'
