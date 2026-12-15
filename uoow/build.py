#!/usr/bin/env python3
"""UOOW - react Neto x Gkay (16:9). Renders video segments, mixes audio, muxes final."""
import json, re, subprocess, math, sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool

D = os.path.dirname(os.path.abspath(__file__))
os.chdir(D)
W, H, FPS = 1920, 1080, 30
FN = {'m': '500Medium', 'sb': '600SemiBold', 'b': '700Bold', 'eb': '800ExtraBold',
      'k': '900Black', 'ki': '900Black_Italic', 'ebi': '800ExtraBold_Italic'}
_fc = {}
def font(w, s):
    k = (w, s)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(f'fonts/Montserrat_{FN[w]}.ttf', s)
    return _fc[k]

TEAL = (31, 236, 206); PET = (18, 58, 55); DARK = (14, 8, 22); VINHO = (76, 19, 61)
WHITE = (255, 255, 255); RED = (235, 50, 66); YEL = (255, 194, 74); PINK = (255, 45, 135)
PURP = (155, 47, 201); ORANGE = (255, 122, 47); GREEN = (46, 204, 113)

def ease_out(x): x = max(0, min(1, x)); return 1 - (1 - x) ** 3
def ease_back(x):
    x = max(0, min(1, x)); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

# ------------------------------------------------------------------ data
NW = [w for w in json.load(open('narr.stt.json'))['words'] if w['type'] == 'word']
CW = [w for w in json.load(open('clip.stt.json'))['words'] if w['type'] == 'word']
norm = lambda s: re.sub(r'[^\wà-úÀ-Ú]', '', s.lower())
def at(phrase, after=0.0):
    t = [norm(x) for x in phrase.split()]
    for i in range(len(NW)):
        if NW[i]['start'] >= after and [norm(w['text']) for w in NW[i:i + len(t)]] == t:
            return NW[i]['start']
    raise KeyError(phrase)

BLEEP = [(37.58, 38.04), (51.30, 51.60)]   # clip-time ranges (palavrões)

SEQ = [
    ('N', 0.00, 25.92, 'n0'),
    ('C', 32.00, 38.10, 'teaser'),
    ('S', 0, 2.6, 'sting'),
    ('N', 25.92, 55.85, 'n1'),
    ('C', 0.00, 14.40, 'c1'),
    ('N', 55.85, 91.91, 'n2'),
    ('C', 14.40, 31.95, 'c2'),
    ('N', 91.91, 154.56, 'n3'),
    ('C', 31.95, 48.60, 'c3'),
    ('N', 154.56, 192.98, 'n4'),
    ('C', 48.60, 62.55, 'c4'),
    ('N', 192.98, 302.49, 'n5'),
    ('C', 62.55, 67.50, 'c5'),
    ('N', 302.49, 335.80, 'n6'),
    ('E', 0, 3.2, 'end'),
]
# frame-exact output placement
_t = 0.0; TL = []
for kind, a, b, name in SEQ:
    f0 = round(_t * FPS); _t += (b - a); f1 = round(_t * FPS)
    TL.append(dict(kind=kind, a=a, b=b, name=name, f0=f0, nf=f1 - f0, o0=f0 / FPS))
TOTAL_F = round(_t * FPS)

HEAD = {  # narr segment -> (kicker, title), optional switch times
    'n0': [(0, 'BBB 27', 'O PLANO DO NETO')],
    'n1': [(0, 'ANTES DE TUDO', 'QUEM É QUEM')],
    'n2': [(0, 'CONTRAPONTO #1', 'CADÊ O SIGILO?')],
    'n3': [(0, 'CONTRAPONTO #2', 'TRADUZINDO O INFLUENCIÊS')],
    'n4': [(0, 'CONTRAPONTO #3', 'OS 15 MILHÕES DO NETO')],
    'n5': [(0, 'CONTRAPONTO #4', 'O CALL CENTER DO NETO'), (at('Mas eu prometi'), 'BÔNUS', 'A ESTRATÉGIA DE VERDADE')],
    'n6': [(0, 'FIM DE PAPO', 'E AÍ, O QUE VOCÊ ACHA?')],
}
FREEZE = {'n0': 44.0, 'n1': 20.0, 'n2': 50.0, 'n3': 26.0, 'n4': 46.5, 'n5': 12.8, 'n6': 64.5}

T_PRIM = at('Primeira', 250)
CARDS = {
 'n0': [(at('BBB 27'), 'BBB 27', 'Neto já escolheu a campeã', TEAL),
        (at('plano de votação'), 'PLANO DE VOTAÇÃO', 'pronto e "infalível"', YEL),
        (at('não funciona'), 'SÓ QUE NÃO FUNCIONA', 'desde mais ou menos 2005', RED)],
 'n1': [(at('De um lado'), 'CRAQUE NETO', 'ídolo do Corinthians • apresentador', TEAL),
        (at('Do outro lado'), 'GKAY', 'humorista • influenciadora', PINK),
        (at('Juntaram'), '1 CALÇADA + 1 DOGÃO', 'o que podia dar errado?', YEL)],
 'n2': [(at('elenco'), 'ELENCO DO BBB 27', 'escalado na calçada', TEAL),
        (at('sigilo'), 'REGRA Nº 1: SIGILO', 'ninguém pode saber', YEL),
        (at('das duas'), 'OU ERA SÓ PAPO...', 'conversa de calçada', PINK),
        (at('complicar'), '...OU COMPLICOU A PRODUÇÃO', 'nome vazou com câmera ligada', RED)],
 'n3': [(at('me liga'), '"NUNCA DIGO NUNCA"', '= me liga', TEAL),
        (at('valorizado'), '"OUTROS REALITIES ME LIGAM"', '= meu passe tá valorizado', YEL),
        (at('depende do cachê'), '"TEM UM MOMENTO"', '= depende do cachê', PINK),
        (at('entrar milionária'), 'ENTRA MILIONÁRIA...', '...e pode sair cancelada', RED),
        (at('fazendo conta'), 'ELA TÁ FAZENDO CONTA', 'e tá certíssima', TEAL)],
 'n4': [(at('Quinze milhões'), '15 MILHÕES', 'de seguidores', TEAL),
        (at('torcedor'), 'PÚBLICO DO NETO', 'torcedor de futebol', YEL),
        (at('madrugada'), 'VOTAR DE MADRUGADA?', 'no Gshow, pela Gkay', PINK),
        (at('Palmeiras'), 'SÓ SE FOSSE CONTRA', 'um jogador do Palmeiras', RED)],
 'n5': [(at('por telefone'), 'VOTO POR TELEFONE?', 'ficou lá atrás, com o orelhão', RED),
        (at('problema ainda maior'), 'ANUNCIOU O PLANO', 'em vídeo, pra todo mundo ver', YEL),
        (at('cortar esses'), 'VOTO EM MASSA', 'pode ser cortado', RED),
        (at('motivo da eliminação'), 'PLANO INFALÍVEL', '= motivo da eliminação', PINK),
        (at('não fazer nada'), 'MELHOR FAVOR PRA GKAY', 'torcer quieto', TEAL)],
 'n6': [(at('No fim das'), 'NINGUÉM CONFIRMOU NADA', 'mas rendeu entretenimento', TEAL)],
}
BLOCKS = {  # full-graphic layouts (narr-time ranges)
 'n3': [('certo', at('não é teoria'), at('fazendo conta') - 0.1)],
 'n5': [('voto', at('Hoje funciona'), at('problema ainda maior') - 0.2),
        ('estrat', at('Mas eu prometi'), at('não fazer nada') - 0.1)],
 'n6': [('cta', at('Agora eu quero'), 335.8)],
}
T_KAROL = at('Karol'); T_MANU = at('Manu')
T_REC = at('Recorde') if any(norm(w['text']) == 'recorde' for w in NW) else T_KAROL + 5
T_VU = at('voto único'); T_VT = at('voto da torcida'); T_SOZ = at('falando sozinho')
T_SEG = at('Segunda', 260); T_TER = at('Terceira', 270)
T_COM = at('Escreve') if any(norm(w['text']) == 'escreve' for w in NW) else 323.5
T_INSC = at('se inscreve'); T_SINO = at('sininho')

# ------------------------------------------------------------------ assets
def logo_alpha(path):
    im = Image.open(path).convert('RGBA')
    bg = Image.new('RGBA', im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
    g = np.array(bg.convert('L')).astype(np.float32)
    a = np.clip((255 - g) * 1.15, 0, 255).astype(np.uint8)
    m = Image.fromarray(a); bb = m.getbbox(); return m.crop(bb)

def colorize(mask, color=None, grad=False):
    w, h = mask.size
    if grad:
        stops = [YEL, ORANGE, PINK, PURP]
        yy, xx = np.mgrid[0:h, 0:w]
        t = np.clip((xx / w * 0.65 + yy / h * 0.35), 0, 1) * (len(stops) - 1)
        i = np.minimum(t.astype(int), len(stops) - 2); f = (t - i)[..., None]
        s = np.array(stops, np.float32)
        rgb = s[i] * (1 - f) + s[i + 1] * f
        arr = np.dstack([rgb.astype(np.uint8), np.array(mask)])
        return Image.fromarray(arr, 'RGBA')
    im = Image.new('RGBA', mask.size, color + (255,)); im.putalpha(mask); return im

LOGO_SQ = logo_alpha('logo_sq.png'); LOGO_H = logo_alpha('logo_h.webp')
def scale_to_h(im, h): return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)

def rrect(size, r, fill, outline=None, width=0):
    im = Image.new('RGBA', size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], r, fill=fill, outline=outline, width=width)
    return im

def brand_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W * 0.55) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)
    t = np.clip(d / 0.75, 0, 1)[..., None]
    c0 = np.array([84, 22, 66], np.float32); c1 = np.array(DARK, np.float32)
    rgb = c0 * (1 - t) + c1 * t
    return Image.fromarray(rgb.astype(np.uint8)).convert('RGBA')

PERIOD = 640
def waves_img(alpha=0.55):
    ww = W + PERIOD; im = Image.new('RGBA', (ww, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    specs = [(YEL, 1, 120, 0.0, 6), (ORANGE, 1, 95, 1.3, 5), (PINK, 2, 80, 2.1, 5), (PURP, 1, 70, 3.0, 4), (TEAL, 2, 55, 4.2, 3)]
    for col, k, amp, ph, wd in specs:
        pts = [(x, H * 0.5 + amp * math.sin(2 * math.pi * k * x / PERIOD + ph) * (0.6 + 0.4 * math.sin(2 * math.pi * x / (PERIOD * 1) + ph)))
               for x in range(0, ww + 4, 4)]
        d.line(pts, fill=col + (255,), width=wd)
    glow = im.filter(ImageFilter.GaussianBlur(10))
    out = Image.alpha_composite(glow, im)
    a = np.array(out); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8)
    return Image.fromarray(a)

def text_size(txt, f):
    b = f.getbbox(txt); return b[2] - b[0], b[3] - b[1], b

def draw_text_stroke(d, xy, txt, f, fill, stroke=0, sfill=(0, 0, 0)):
    d.text(xy, txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)

def header_img(kicker, title):
    fk = font('b', 30); ft = font('eb', 56)
    kw, kh, _ = text_size(kicker, fk); tw, th, _ = text_size(title, ft)
    w = max(kw + 44, tw + 56); im = Image.new('RGBA', (w + 10, 170), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, kw + 40, 50], fill=PET + (235,))
    d.text((20, 25), kicker, font=fk, fill=TEAL, anchor='lm')
    d.rectangle([0, 56, tw + 52, 140], fill=PET + (235,))
    d.text((26, 98), title, font=ft, fill=WHITE, anchor='lm')
    return im

def card_img(title, sub, col, w=680):
    ft = font('eb', 40); fs = font('sb', 28)
    # shrink title if too wide
    s = 40
    while text_size(title, ft)[0] > w - 70 and s > 26:
        s -= 2; ft = font('eb', s)
    h = 122 if sub else 86
    im = Image.new('RGBA', (w + 16, h + 16), (0, 0, 0, 0))
    sh = rrect((w, h), 14, (0, 0, 0, 140)).filter(ImageFilter.GaussianBlur(6))
    im.alpha_composite(sh, (8, 10))
    im.alpha_composite(rrect((w, h), 14, PET + (240,)), (0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, 14, h - 1], 7, fill=col + (255,))
    d.text((38, 44 if sub else h // 2), title, font=ft, fill=WHITE, anchor='lm')
    if sub: d.text((38, 92), sub, font=fs, fill=col, anchor='lm')
    return im

# ------------------------------------------------------------------ captions
def build_groups(words, maxw=4, maxc=24):
    gs = []; cur = []
    for w in words:
        cur.append(w)
        txt = ' '.join(x['text'] for x in cur)
        if len(cur) >= maxw or len(txt) >= maxc or w['text'][-1] in '.,?!:;':
            gs.append(cur); cur = []
    if cur: gs.append(cur)
    out = []
    for i, g in enumerate(gs):
        s = g[0]['start']; e = g[-1]['end']
        nxt = gs[i + 1][0]['start'] if i + 1 < len(gs) else e + 0.5
        out.append(dict(words=g, s=s, e=min(nxt, e + 0.6)))
    return out

NG = build_groups(NW)
CG = build_groups(CW, maxw=5, maxc=30)
_cap = {}
def cap_clean(t):
    t = t.upper()
    return t

def caption_img(g, idx, hl, size=62, bleep=None):
    key = (id(g), idx, size)
    if key in _cap: return _cap[key]
    f = font('k', size)
    toks = []
    for w in g['words']:
        tx = cap_clean(w['text'])
        if bleep and bleep(w): tx = '#&%*!' + (tx[-1] if tx[-1] in '.,?!' else '')
        toks.append(tx)
    sp = text_size(' ', f)[0] + 14
    widths = [text_size(t, f)[0] for t in toks]
    tw = sum(widths) + sp * (len(toks) - 1)
    im = Image.new('RGBA', (tw + 60, size + 60), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x = 30
    for i, t in enumerate(toks):
        col = hl if i == idx else WHITE
        d.text((x + 4, 34), t, font=f, fill=(0, 0, 0, 160), stroke_width=8, stroke_fill=(0, 0, 0, 160))
        d.text((x, 30), t, font=f, fill=col, stroke_width=7, stroke_fill=(10, 6, 16))
        x += widths[i] + sp
    _cap[key] = im
    return im

def find_group(groups, t):
    for g in groups:
        if g['s'] - 0.05 <= t < g['e']:
            idx = 0
            for i, w in enumerate(g['words']):
                if t >= w['start'] - 0.03: idx = i
            return g, idx
    return None, None

# ------------------------------------------------------------------ renderers
BG = None; WAV = None
def init_assets():
    global BG, WAV, BUG, LOGO_W, LOGO_SQ_G, LOGO_H_W
    BG = brand_bg(); WAV = waves_img(0.30)
    LOGO_W = scale_to_h(colorize(LOGO_H, WHITE), 46)
    LOGO_H_W = colorize(LOGO_H, WHITE)
    LOGO_SQ_G = colorize(LOGO_SQ, grad=True)
    lg = scale_to_h(colorize(LOGO_H, WHITE), 58)
    BUG = rrect((540, 118), 59, PET + (255,))
    BUG.alpha_composite(lg, ((540 - lg.width) // 2, (118 - lg.height) // 2))

def bg_frame(t, wav_alpha=1.0):
    fr = BG.copy()
    off = int((t * 38) % PERIOD)
    fr.alpha_composite(WAV.crop((off, 0, off + W, H)), (0, 60))
    return fr

def paste_center(fr, im, cx, cy, scale=1.0, alpha=1.0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if alpha < 1.0:
        a = np.array(im); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8); im = Image.fromarray(a)
    fr.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def paste_a(fr, im, x, y, alpha=1.0):
    if alpha <= 0: return
    if alpha < 1.0:
        a = np.array(im); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8); im = Image.fromarray(a)
    fr.alpha_composite(im, (int(x), int(y)))

def window_img(src, t_local, dur):
    # src: PIL RGB full res 2560x1440; crop top area (hide watermark), slow zoom
    z = 1.22 + 0.10 * (t_local / max(dur, 1))
    sw, sh = src.size; cw, ch = sw / z, sh / z
    x0 = (sw - cw) / 2 - sw * 0.04; y0 = sh * 0.01
    x0 = max(0, x0)
    crop = src.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((1040, 585), Image.BILINEAR)
    return crop

def pause_chip():
    im = rrect((210, 54), 27, (0, 0, 0, 170)); d = ImageDraw.Draw(im)
    d.rectangle([24, 16, 31, 38], fill=WHITE); d.rectangle([38, 16, 45, 38], fill=WHITE)
    d.text((60, 27), 'PAUSADO', font=font('eb', 24), fill=WHITE, anchor='lm')
    return im

def draw_captions(fr, groups, t, y=955, hl=TEAL, size=62, bleep=None, hlfn=None):
    g, idx = find_group(groups, t)
    if g is None: return
    h = hlfn(g['words'][idx]) if hlfn else hl
    im = caption_img(g, idx, h, size, bleep)
    k = ease_back((t - g['s'] + 0.05) / 0.12)
    paste_center(fr, im, W / 2, y, scale=0.85 + 0.15 * k)

# ---- full-graphic blocks
def panel(fr, x, y, w, h, col, title, k):
    if k <= 0: return
    off = (1 - ease_out(k)) * 60
    p = rrect((w, h), 22, PET + (235,), outline=col + (255,), width=4)
    d = ImageDraw.Draw(p)
    d.rounded_rectangle([0, 0, w - 1, 92], 22, fill=col + (255,)); d.rectangle([0, 60, w - 1, 92], fill=col + (255,))
    d.text((w // 2, 47), title, font=font('k', 46), fill=DARK, anchor='mm')
    paste_a(fr, p, x, y + off, alpha=min(1, k * 1.5))

def line_item(fr, x, y, txt, col, k, size=38, sub=None):
    if k <= 0: return
    off = (1 - ease_out(k)) * 40
    d = ImageDraw.Draw(fr)
    a = int(255 * min(1, k * 1.6))
    d.ellipse([x + off, y - 9, x + 18 + off, y + 9], fill=col + (a,))
    d.text((x + 36 + off, y), txt, font=font('eb', size), fill=WHITE + (a,), anchor='lm')
    if sub: d.text((x + 36 + off, y + 44), sub, font=font('sb', 28), fill=col + (a,), anchor='lm')

def block_certo(fr, t, t0):
    d = ImageDraw.Draw(fr)
    k0 = (t - t0) / 0.4
    panel(fr, 110, 170, 800, 560, TEAL, 'DEU CERTO', k0)
    panel(fr, 1010, 170, 800, 560, RED, 'DEU ERRADO', (t - T_KAROL + 0.6) / 0.4)
    line_item(fr, 160, 330, 'MANU GAVASSI', TEAL, (t - T_MANU) / 0.35, sub='BBB 20 • saiu maior do que entrou')
    line_item(fr, 160, 460, 'BOCA ROSA', TEAL, (t - T_MANU - 1.2) / 0.35, sub='BBB 20 • virou império')
    line_item(fr, 1060, 330, 'KAROL CONKÁ', RED, (t - T_KAROL) / 0.35, sub='BBB 21')
    k = (t - (T_KAROL + 2.0)) / 0.35
    if k > 0:
        im = Image.new('RGBA', (700, 200), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
        dd.text((350, 80), '99,17%', font=font('k', 130), fill=RED, anchor='mm', stroke_width=4, stroke_fill=WHITE)
        dd.text((350, 175), 'RECORDE DE REJEIÇÃO', font=font('eb', 34), fill=WHITE, anchor='mm')
        paste_center(fr, im, 1410, 560, scale=0.6 + 0.4 * ease_back(k))

def block_voto(fr, t, t0):
    d = ImageDraw.Draw(fr)
    k = ease_out((t - t0) / 0.4)
    d.text((W / 2, 150 - (1 - k) * 30), 'COMO SE VOTA HOJE NO BBB', font=font('k', 64), fill=WHITE + (int(255 * k),), anchor='mm')
    panel(fr, 130, 240, 790, 470, TEAL, 'VOTO ÚNICO', (t - T_VU + 0.3) / 0.4)
    panel(fr, 1000, 240, 790, 470, YEL, 'VOTO DA TORCIDA', (t - T_VT + 0.3) / 0.4)
    line_item(fr, 180, 420, 'CONTA COM CPF', TEAL, (t - T_VU - 0.6) / 0.35)
    line_item(fr, 180, 530, '1 VOTO POR PESSOA', TEAL, (t - T_VU - 2.5) / 0.35)
    line_item(fr, 1050, 420, 'DÁ PRA REPETIR', YEL, (t - T_VT - 0.8) / 0.35)
    line_item(fr, 1050, 530, 'VERIFICAÇÃO ANTI-ROBÔ', YEL, (t - T_VT - 2.4) / 0.35)
    ks = (t - T_SOZ) / 0.25
    if ks > 0:
        im = Image.new('RGBA', (900, 200), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
        dd.rounded_rectangle([10, 10, 890, 190], 20, outline=RED, width=12, fill=(30, 0, 8, 200))
        dd.text((450, 100), 'CALL CENTER? NÃO ROLA', font=font('k', 62), fill=RED, anchor='mm')
        im = im.rotate(-8, expand=True, resample=Image.BICUBIC)
        paste_center(fr, im, W / 2, 480, scale=1.6 - 0.6 * ease_out(ks))

def block_estrat(fr, t, t0):
    d = ImageDraw.Draw(fr)
    k = ease_out((t - t0) / 0.4)
    d.text((W / 2, 170 - (1 - k) * 30), '3 ESTRATÉGIAS PRA GKAY GANHAR', font=font('k', 66), fill=WHITE + (int(255 * k),), anchor='mm')
    items = [(T_PRIM, 'SER ELA MESMA, MAS COM FREIO', 'humor sim, humilhação não', TEAL),
             (T_SEG, 'NÃO JOGAR PRA CÂMERA', 'o público tem faro', YEL),
             (T_TER, 'DEIXAR A TORCIDA NASCER SOZINHA', 'não se compra com call center', PINK)]
    for i, (ti, tt, ss, col) in enumerate(items):
        kk = (t - ti) / 0.4
        if kk <= 0: continue
        y = 290 + i * 190; off = (1 - ease_out(kk)) * 120
        p = rrect((1380, 160), 24, PET + (240,)); pd = ImageDraw.Draw(p)
        pd.rounded_rectangle([0, 0, 160, 159], 24, fill=col + (255,)); pd.rectangle([120, 0, 160, 159], fill=col + (255,))
        pd.text((80, 80), str(i + 1), font=font('k', 96), fill=DARK, anchor='mm')
        pd.text((200, 58), tt, font=font('k', 50), fill=WHITE, anchor='lm')
        pd.text((200, 116), ss, font=font('sb', 32), fill=col, anchor='lm')
        paste_a(fr, p, 270 + off, y, alpha=min(1, kk * 1.5))

def block_cta(fr, t, t0):
    d = ImageDraw.Draw(fr)
    k = ease_back((t - t0) / 0.45)
    im = Image.new('RGBA', (1700, 260), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
    dd.text((850, 70), 'A GKAY AGUENTARIA O BBB', font=font('k', 84), fill=WHITE, anchor='mm')
    dd.text((850, 180), 'OU PEDIRIA PRA SAIR NA XEPA?', font=font('k', 70), fill=TEAL, anchor='mm')
    paste_center(fr, im, W / 2, 260, scale=max(0.01, 0.7 + 0.3 * k), alpha=min(1, max(0, (t - t0) / 0.3)))
    kc = (t - T_COM) / 0.35
    if kc > 0:
        bob = math.sin(t * 6) * 10
        p = rrect((620, 110), 55, PINK + (255,)); pd = ImageDraw.Draw(p)
        pd.text((310, 55), 'COMENTA AQUI', font=font('k', 50), fill=WHITE, anchor='mm')
        paste_center(fr, p, 560, 560 + bob, scale=0.6 + 0.4 * ease_back(kc))
        dd = ImageDraw.Draw(fr)
        ax, ay = 560, 650 + bob
        dd.polygon([(ax - 40, ay), (ax + 40, ay), (ax, ay + 50)], fill=PINK)
    ks = (t - T_INSC) / 0.35
    if ks > 0:
        subbed = t >= T_INSC + 1.1
        col = (90, 90, 96) if subbed else (230, 33, 23)
        p = rrect((560, 110), 55, col + (255,)); pd = ImageDraw.Draw(p)
        pd.text((280, 55), 'INSCRITO' if subbed else 'INSCREVA-SE', font=font('k', 48), fill=WHITE, anchor='mm')
        sc = 0.6 + 0.4 * ease_back(ks)
        if T_INSC + 1.0 < t < T_INSC + 1.25: sc *= 0.92
        paste_center(fr, p, 1330, 560, scale=sc)
        kb = (t - T_SINO) / 0.3
        if kb > 0:
            bell = Image.new('RGBA', (130, 130), (0, 0, 0, 0)); bd = ImageDraw.Draw(bell)
            bd.ellipse([0, 0, 129, 129], fill=YEL)
            bd.pieslice([30, 22, 100, 100], 180, 360, fill=DARK); bd.rectangle([30, 60, 100, 88], fill=DARK)
            bd.rectangle([22, 86, 108, 96], fill=DARK); bd.ellipse([55, 96, 75, 112], fill=DARK)
            ang = math.sin((t - T_SINO) * 25) * 18 * max(0, 1 - (t - T_SINO) / 1.5)
            bell = bell.rotate(ang, resample=Image.BICUBIC)
            paste_center(fr, bell, 1700, 560, scale=0.5 + 0.5 * ease_back(kb))
    # comment mock
    kk = (t - (T_COM + 0.6)) / 0.4
    if kk > 0:
        p = rrect((900, 150), 20, (255, 255, 255, 240)); pd = ImageDraw.Draw(p)
        pd.ellipse([24, 30, 104, 110], fill=TEAL)
        pd.text((128, 50), '@voce', font=font('b', 28), fill=(90, 90, 90), anchor='lm')
        pd.text((128, 98), 'Saía na primeira semana kkkkk', font=font('sb', 34), fill=(20, 20, 20), anchor='lm')
        paste_a(fr, p, 110 + (1 - ease_out(kk)) * -60, 700, alpha=min(1, kk * 1.5))

BLOCK_FN = {'certo': block_certo, 'voto': block_voto, 'estrat': block_estrat, 'cta': block_cta}

def render_N(seg, emit):
    name = seg['name']; a = seg['a']
    src = Image.open(f'ff/z_{name}.png').convert('RGB')
    heads = {}; chip = pause_chip()
    border = rrect((1052, 597), 26, None, outline=TEAL + (255,), width=6)
    mask = Image.new('L', (1040, 585), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, 1039, 584], 20, fill=255)
    cards = [(c[0], card_img(c[1], c[2], c[3])) for c in CARDS.get(name, [])]
    blocks = BLOCKS.get(name, [])
    dur = seg['b'] - seg['a']
    for i in range(seg['nf']):
        tl = i / FPS; t = a + tl
        fr = bg_frame(seg['o0'] + tl)
        blk = next((b for b in blocks if b[1] <= t < b[2]), None)
        # header
        hd = [h for h in HEAD[name] if h[0] <= t][-1]
        if blk is None:
            hk = (hd[1], hd[2])
            if hk not in heads: heads[hk] = header_img(*hk)
            kh = ease_out((t - max(a, hd[0])) / 0.35)
            paste_a(fr, heads[hk], 90 - (1 - kh) * 80, 40, alpha=kh)
            # window
            kw = ease_back(tl / 0.45)
            win = window_img(src, tl, dur).convert('RGBA'); win.putalpha(mask)
            ww = Image.new('RGBA', (1052, 597), (0, 0, 0, 0)); ww.alpha_composite(win, (6, 6)); ww.alpha_composite(border)
            ww.alpha_composite(chip, (12, 14))
            paste_center(fr, ww, 90 + 526, 205 + 298, scale=0.85 + 0.15 * kw)
            # cards (since last block end)
            last_end = max([b[2] for b in blocks if b[2] <= t] + [a - 1])
            vis = [(ct, im) for ct, im in cards if last_end <= ct <= t][-4:]
            for j, (ct, im) in enumerate(vis):
                kc = (t - ct) / 0.35
                x = 1160 + (1 - ease_back(kc)) * 400
                paste_a(fr, im, x, 205 + j * 146, alpha=min(1, kc * 2))
            paste_a(fr, LOGO_W, W - 90 - LOGO_W.width, 62)
        else:
            BLOCK_FN[blk[0]](fr, t, blk[1])
            paste_a(fr, LOGO_W, W - 90 - LOGO_W.width, 40)
        draw_captions(fr, NG, t)
        # flash on entry
        if tl < 0.12:
            paste_a(fr, Image.new('RGBA', (W, H), (255, 255, 255, 255)), 0, 0, alpha=(1 - tl / 0.12) * 0.7)
        emit(fr)

def clip_reader(a, b):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{a:.3f}', '-i', 'clip.mp4', '-t', f'{b - a + 0.5:.3f}',
                          '-vf', f'scale={W}:{H}:flags=lanczos,fps={FPS}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         stdout=subprocess.PIPE)
    last = None
    while True:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            while True: yield last
        last = Image.frombytes('RGB', (W, H), buf); yield last

SPK_COL = {}
def render_C(seg, emit):
    rd = clip_reader(seg['a'], seg['b'])
    spk = {}
    for w in CW: spk[id(w)] = w.get('speaker_id')
    def hlfn(w): return TEAL if w.get('speaker_id') == 'speaker_0' else PINK
    def bl(w): return any(w['start'] < e and w['end'] > s for s, e in BLEEP)
    chip = rrect((420, 56), 28, (0, 0, 0, 170)); cd = ImageDraw.Draw(chip)
    cd.polygon([(24, 16), (24, 40), (44, 28)], fill=RED)
    cd.text((58, 28), 'VÍDEO ORIGINAL', font=font('eb', 26), fill=WHITE, anchor='lm')
    for i in range(seg['nf']):
        tl = i / FPS; t = seg['a'] + tl
        fr = next(rd).convert('RGBA')
        if tl < 0.25:  # punch-in
            z = 1 + 0.06 * (1 - ease_out(tl / 0.25))
            fr = fr.resize((int(W * z), int(H * z)), Image.BILINEAR).crop((int((W * z - W) / 2), int((H * z - H) / 2), int((W * z - W) / 2) + W, int((H * z - H) / 2) + H))
        fr.alpha_composite(BUG, (1352, 914))
        paste_a(fr, chip, W - 60 - 420, 40)
        draw_captions(fr, CG, t, y=850, size=52, bleep=bl, hlfn=hlfn)
        # bleep icon
        if any(s - 0.05 <= t <= e + 0.15 for s, e in BLEEP):
            st = Image.new('RGBA', (260, 120), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
            sd.rounded_rectangle([0, 0, 259, 119], 24, fill=RED); sd.text((130, 60), 'PIII!', font=font('k', 64), fill=WHITE, anchor='mm')
            paste_center(fr, st.rotate(6, expand=True, resample=Image.BICUBIC), W / 2, 700)
        if tl < 0.1:
            paste_a(fr, Image.new('RGBA', (W, H), (255, 255, 255, 255)), 0, 0, alpha=(1 - tl / 0.1) * 0.6)
        emit(fr)

def render_S(seg, emit, end=False):
    lg = scale_to_h(LOGO_SQ_G, 420)
    lgw = scale_to_h(colorize(LOGO_H, WHITE), 150)
    for i in range(seg['nf']):
        tl = i / FPS
        fr = bg_frame(seg['o0'] + tl * 6)
        if not end:
            k = ease_back(tl / 0.5)
            paste_center(fr, lg, W / 2, H / 2 - 40, scale=max(0.01, 0.4 + 0.6 * k), alpha=min(1, tl / 0.2))
            ks = (tl - 0.7) / 0.4
            if ks > 0:
                d = ImageDraw.Draw(fr)
                d.text((W / 2, H / 2 + 250), 'Conteúdo certo, no momento certo!', font=font('sb', 44), fill=WHITE + (int(255 * min(1, ks)),), anchor='mm')
            if tl > seg['nf'] / FPS - 0.2:
                paste_a(fr, Image.new('RGBA', (W, H), (255, 255, 255, 255)), 0, 0, alpha=(tl - (seg['nf'] / FPS - 0.2)) / 0.2 * 0.8)
        else:
            k = ease_back(tl / 0.5)
            paste_center(fr, lgw, W / 2, H / 2 - 80, scale=max(0.01, 0.5 + 0.5 * k), alpha=min(1, tl / 0.2))
            ks = (tl - 0.5) / 0.4
            if ks > 0:
                p = rrect((620, 110), 55, (230, 33, 23, 255)); pd = ImageDraw.Draw(p)
                pd.text((310, 55), 'INSCREVA-SE', font=font('k', 50), fill=WHITE, anchor='mm')
                paste_center(fr, p, W / 2, H / 2 + 120, scale=0.6 + 0.4 * ease_back(ks))
            fo = (tl - (seg['nf'] / FPS - 0.6)) / 0.6
            if fo > 0: paste_a(fr, Image.new('RGBA', (W, H), (0, 0, 0, 255)), 0, 0, alpha=min(1, fo))
        emit(fr)

def render_seg(idx):
    init_assets()
    seg = TL[idx]; out = f'seg/s{idx:02d}.mp4'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
                          '-g', '60', out], stdin=subprocess.PIPE)
    n = [0]
    def emit(fr):
        p.stdin.write(fr.convert('RGB').tobytes()); n[0] += 1
    k = seg['kind']
    if k == 'N': render_N(seg, emit)
    elif k == 'C': render_C(seg, emit)
    elif k == 'S': render_S(seg, emit)
    elif k == 'E': render_S(seg, emit, end=True)
    p.stdin.close(); p.wait()
    return idx, n[0], seg['nf']

# ------------------------------------------------------------------ audio
SR = 48000
def load(path, extra=None):
    af = ['-af', extra] if extra else []
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, *af, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                         stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

def mix_audio():
    N = int(TOTAL_F / FPS * SR) + SR
    out = np.zeros((N, 2), np.float32)
    narr = load('narr.mp3', 'loudnorm=I=-16:TP=-1.5:LRA=11')
    clip = load('clip.mp4', 'highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11')
    # bleeps on clip audio
    for s, e in BLEEP:
        i0, i1 = int(s * SR) - 600, int(e * SR) + 600
        n = i1 - i0; tt = np.arange(n) / SR
        env = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / 240.0)
        clip[i0:i1] = (0.28 * np.sin(2 * np.pi * 1000 * tt) * env)[:, None]
    music_gain = np.zeros(N, np.float32)
    def put(sig, o, g=1.0):
        i0 = int(round(o * SR)); i1 = min(N, i0 + len(sig))
        if i1 > i0: out[i0:i1] += sig[:i1 - i0] * g
    sfx = {k: load(f'snd/{k}.mp3', 'loudnorm=I=-16:TP=-1.5') for k in
           ['whoosh', 'whoosh2', 'pop', 'ding', 'scratch', 'tape', 'boom', 'crowd', 'ooh', 'phone', 'ring', 'cash', 'buzzer', 'sting', 'camera', 'typing']}
    def fx(name, o, g=0.5): put(sfx[name], o, g)
    for i, seg in enumerate(TL):
        o0 = seg['f0'] / FPS; dur = seg['nf'] / FPS
        i0 = int(o0 * SR); i1 = min(N, int((o0 + dur) * SR))
        if seg['kind'] == 'N':
            s = narr[int(seg['a'] * SR):int(seg['a'] * SR) + (i1 - i0)]
            put(s, o0, 1.0); music_gain[i0:i1] = 0.17
            if i > 0 and TL[i - 1]['kind'] == 'C': fx('scratch', o0 - 0.05, 0.45)
            # cards / blocks sfx
            for ct, *_ in CARDS.get(seg['name'], []):
                if seg['a'] <= ct < seg['b']: fx('pop', o0 + ct - seg['a'], 0.55)
            for bn, b0, b1 in BLOCKS.get(seg['name'], []):
                fx('whoosh2', o0 + b0 - seg['a'] - 0.15, 0.5)
                if b1 < seg['b'] - 0.5: fx('whoosh', o0 + b1 - seg['a'] - 0.1, 0.4)
        elif seg['kind'] == 'C':
            s = clip[int(seg['a'] * SR):int(seg['a'] * SR) + (i1 - i0)]
            fade = np.minimum(1, np.arange(len(s)) / (0.03 * SR))[:, None]
            put(s * fade, o0, 1.0); music_gain[i0:i1] = 0.045
            fx('whoosh', o0 - 0.2, 0.5)
        elif seg['kind'] == 'S':
            music_gain[i0:i1] = 0.10; fx('sting', o0, 0.9)
        elif seg['kind'] == 'E':
            ramp = np.linspace(0.30, 0.0, i1 - i0); music_gain[i0:i1] = ramp
    # narration-time event sfx
    def ot(tn):
        for seg in TL:
            if seg['kind'] == 'N' and seg['a'] <= tn < seg['b']: return seg['f0'] / FPS + tn - seg['a']
    for t, n, g in [(at('não funciona'), 'buzzer', 0.35), (at('depende do cachê') + 0.5, 'cash', 0.45),
                    (T_KAROL + 2.0, 'boom', 0.55), (T_KAROL + 2.3, 'ooh', 0.35),
                    (at('Palmeiras') + 1.6, 'crowd', 0.35), (at('por telefone'), 'ring', 0.35),
                    (T_SOZ - 0.2, 'phone', 0.30), (T_SOZ + 0.6, 'buzzer', 0.40),
                    (T_PRIM, 'ding', 0.45), (T_SEG, 'ding', 0.45), (T_TER, 'ding', 0.45),
                    (T_INSC + 1.0, 'pop', 0.6), (T_SINO, 'ding', 0.5), (at('Juntaram') + 0.2, 'camera', 0.4)]:
        o = ot(t)
        if o is not None: fx(n, o, g)
    # music bed: A -> B -> A, crossfaded
    mA = load('snd/musA.mp3', 'loudnorm=I=-16:TP=-1.5'); mB = load('snd/musB.mp3', 'loudnorm=I=-16:TP=-1.5')
    def xf(a, b, s=2.0):
        n = int(s * SR); r = np.linspace(0, 1, n)[:, None]
        return np.concatenate([a[:-n], a[-n:] * (1 - r) + b[:n] * r, b[n:]])
    mus = xf(xf(mA, mB), mA)
    while len(mus) < N: mus = xf(mus, mA)
    mus = mus[:N]
    # smooth gain
    k = int(0.25 * SR); ker = np.ones(k, np.float32) / k
    g = np.convolve(music_gain, ker, mode='same')
    out += mus * g[:, None]
    out = out[:int(TOTAL_F / FPS * SR)]
    out.astype(np.float32).tofile('mix.f32')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', 'mix.f32',
                    '-af', 'loudnorm=I=-14:TP=-1.0:LRA=11', '-ar', str(SR), 'mix.wav'], check=True)

def prep_freezes():
    os.makedirs('ff', exist_ok=True)
    for n, t in FREEZE.items():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', 'clip.mp4', '-frames:v', '1', f'ff/z_{n}.png'], check=True)

if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'all'
    os.makedirs('seg', exist_ok=True)
    print('total', TOTAL_F / FPS, 's', [(s['name'], round(s['o0'], 2)) for s in TL])
    if what in ('all', 'video'):
        prep_freezes()
        only = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else list(range(len(TL)))
        order = sorted(only, key=lambda i: -TL[i]['nf'])
        with Pool(4) as pool:
            for r in pool.imap_unordered(render_seg, order): print('done', r, flush=True)
    if what in ('all', 'audio'):
        mix_audio(); print('audio ok')
    if what in ('all', 'mux'):
        with open('seg/list.txt', 'w') as f:
            for i in range(len(TL)): f.write(f"file 's{i:02d}.mp4'\n")
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'seg/list.txt', '-i', 'mix.wav',
                        '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart',
                        '-shortest', 'UOOW_Neto_Gkay_BBB27.mp4'], check=True)
        print('final ok')
